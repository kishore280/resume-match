"""Model access through the Claude Code CLI, so the evaluation needs no API key and no quota.

Each call runs `claude -p` in an empty folder with no tools, no user settings and the official --json-schema flag.
"""

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from pydantic import BaseModel, ValidationError

from matcher.adapters.llm import LLMError

MODELS = {"fast": "claude-haiku-5-5", "strong": "claude-sonnet-5-5"}
WORKDIR = Path(tempfile.gettempdir()) / "claude_cli_eval"
TIMEOUT_S = 300
JSON_ONLY = "\n\nReturn only one JSON object that matches the schema. No prose, no headings, no code fences."


def executable() -> str:
    """The real claude.exe. The claude.CMD shim on Windows runs through cmd.exe, which breaks multi-line arguments."""
    found = shutil.which("claude")
    if found is None:
        raise LLMError("The claude command was not found on PATH.")
    if found.lower().endswith(".cmd"):
        direct = Path(found).parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
        if direct.exists():
            return str(direct)
    return found


def _json_from(data: dict) -> object:
    if data.get("structured_output") is not None:
        return data["structured_output"]
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", (data.get("result") or "").strip())
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start : end + 1]) if 0 <= start < end else None


def extract(schema: type[BaseModel], system: str, user: str, model: str) -> BaseModel:
    WORKDIR.mkdir(exist_ok=True)
    command = [
        executable(), "-p", "--model", model, "--output-format", "json", "--tools", "", "--no-session-persistence",
        "--setting-sources", "project", "--disable-slash-commands",
        "--system-prompt", system + JSON_ONLY, "--json-schema", json.dumps(schema.model_json_schema()),
    ]
    prompt = user
    for _ in range(2):
        try:
            done = subprocess.run(command, input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=WORKDIR, timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired as e:
            raise LLMError(f"The Claude CLI did not answer within {TIMEOUT_S}s.") from e
        if done.returncode != 0:
            raise LLMError(f"The Claude CLI failed: {(done.stderr or done.stdout)[:300]}")
        try:
            return schema.model_validate(_json_from(json.loads(done.stdout)))
        except (ValidationError, json.JSONDecodeError) as e:
            prompt = f"{user}\n\nYour last reply was invalid: {str(e)[:500]}\nReturn corrected JSON only."
    raise LLMError(f"The model did not return valid {schema.__name__} data after a retry.")
