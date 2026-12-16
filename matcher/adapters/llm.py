import json
import os
from typing import Callable, TypeVar

import anthropic
import instructor
import openai
from dotenv import find_dotenv, load_dotenv
from instructor.core import InstructorError
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)
Extract = Callable[[type[T], str, str, str], T]

TIMEOUT_S = 90
TRANSPORT_RETRIES = 4
VALIDATION_RETRIES = 2
MAX_TOKENS = 8192  # reasoning models spend part of this on thinking


class LLMError(Exception):
    pass


def _explain(e: Exception) -> str:
    sdk_errors = (openai.OpenAIError, anthropic.AnthropicError)
    if isinstance(e, InstructorError) and isinstance(e.__cause__, sdk_errors):
        e = e.__cause__
    if isinstance(e, (openai.AuthenticationError, openai.PermissionDeniedError, anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        return "The API key was rejected. Check LLM_API_KEY."
    if isinstance(e, (openai.RateLimitError, anthropic.RateLimitError)):
        return "The model is rate-limited. Wait a minute or pick another model."
    if isinstance(e, (openai.APITimeoutError, anthropic.APITimeoutError)):
        return f"The model did not answer within {TIMEOUT_S}s."
    if isinstance(e, (openai.APIConnectionError, anthropic.APIConnectionError)):
        return "Could not reach the model server. Check LLM_BASE_URL and your network."
    if isinstance(e, InstructorError):
        return f"The model did not return valid data after {VALIDATION_RETRIES} retries: {str(e)[:300]}"
    if isinstance(e, (openai.APIStatusError, anthropic.APIStatusError)):
        return f"The model server returned {e.status_code}: {str(e.message)[:300]}"
    raise e


def _extractor(client: instructor.Instructor, **sampling) -> Extract:
    def extract(schema: type[T], system: str, user: str, model: str) -> T:
        try:
            return client.chat.completions.create(
                model=model,
                response_model=schema,
                max_retries=VALIDATION_RETRIES,
                max_tokens=MAX_TOKENS,
                **sampling,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            )
        except (openai.OpenAIError, anthropic.AnthropicError, InstructorError) as e:
            raise LLMError(_explain(e)) from e

    return extract


def make_extractor(
    provider: str, api_key: str, base_url: str = "", http_client=None, extra_body: dict | None = None
) -> Extract:
    """`openai` covers any OpenAI-compatible server: OpenRouter, Ollama, LM Studio, vLLM, OpenAI itself."""
    if provider == "anthropic":
        sdk = anthropic.Anthropic(api_key=api_key, base_url=base_url or None, timeout=TIMEOUT_S, max_retries=TRANSPORT_RETRIES, http_client=http_client)
        return _extractor(instructor.from_anthropic(sdk, mode=instructor.Mode.TOOLS))
    if provider == "openai":
        sdk = openai.OpenAI(api_key=api_key or "none", base_url=base_url or None, timeout=TIMEOUT_S, max_retries=TRANSPORT_RETRIES, http_client=http_client)
        sampling = {"temperature": 0, **({"extra_body": extra_body} if extra_body else {})}
        return _extractor(instructor.from_openai(sdk, mode=instructor.Mode.MD_JSON), **sampling)
    raise LLMError(f"Unknown LLM_PROVIDER '{provider}'. Use 'anthropic' or 'openai'.")


def _extra_body() -> dict | None:
    raw = os.environ.get("LLM_EXTRA_BODY", "")
    if not raw:
        return None
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as e:
        raise LLMError(f"LLM_EXTRA_BODY is not valid JSON: {e}") from e
    if not isinstance(value, dict):
        raise LLMError("LLM_EXTRA_BODY must be a JSON object.")
    return value


def from_env() -> tuple[Extract, dict[str, str]]:
    """Returns (extract, {"fast": model, "strong": model}). Fails with a clear message when unset.

    Reads a .env file in the working directory. Real environment variables win over the file.
    """
    load_dotenv(find_dotenv(usecwd=True))
    provider = os.environ.get("LLM_PROVIDER", "anthropic").lower()
    key = os.environ.get("LLM_API_KEY") or os.environ.get("ANTHROPIC_API_KEY" if provider == "anthropic" else "OPENAI_API_KEY", "")
    base = os.environ.get("LLM_BASE_URL", "")
    both = os.environ.get("LLM_MODEL", "")
    fast = os.environ.get("LLM_MODEL_FAST", both)
    strong = os.environ.get("LLM_MODEL_STRONG", both)
    if not (fast and strong):
        raise LLMError("Set LLM_MODEL (or LLM_MODEL_FAST and LLM_MODEL_STRONG) to a model your key can use.")
    local = base.startswith(("http://localhost", "http://127.0.0.1"))
    if not key and not local:
        raise LLMError("No API key found. Set LLM_API_KEY, or point LLM_BASE_URL at a local model server.")
    return make_extractor(provider, key, base, extra_body=_extra_body()), {"fast": fast, "strong": strong}
