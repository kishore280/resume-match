import { EventSourceParserStream } from "eventsource-parser/stream";
import type { Health, Sample, ScoreEvent, ScoreInput } from "./types";

export class ApiError extends Error {}

const BASE: string = import.meta.env.VITE_API_URL ?? "";

async function failure(res: Response): Promise<ApiError> {
  const body: unknown = await res.json().catch(() => null);
  const detail =
    typeof body === "object" && body !== null && "detail" in body && typeof body.detail === "string"
      ? body.detail
      : `The server answered ${res.status}.`;
  return new ApiError(detail);
}

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw await failure(res);
  return res.json();
}

export const fetchHealth = () => getJson<Health>("/api/health");
export const fetchSamples = () => getJson<Sample[]>("/api/samples");

function isScoreEvent(value: unknown): value is ScoreEvent {
  return (
    typeof value === "object" &&
    value !== null &&
    "type" in value &&
    (value.type === "step" || value.type === "report" || value.type === "error")
  );
}

export async function* scoreStream(input: ScoreInput, signal: AbortSignal): AsyncGenerator<ScoreEvent> {
  const body = new FormData();
  body.set("jd", input.jd);
  body.set("name", input.name);
  if (input.resume.kind === "file") body.set("resume_file", input.resume.file);
  else body.set("resume_text", input.resume.text);

  const res = await fetch(`${BASE}/api/score`, { method: "POST", body, signal });
  if (!res.ok || !res.body) throw await failure(res);

  const messages = res.body.pipeThrough(new TextDecoderStream()).pipeThrough(new EventSourceParserStream());
  for await (const message of messages) {
    const event: unknown = JSON.parse(message.data);
    if (!isScoreEvent(event)) throw new ApiError("The server sent a message this page does not understand.");
    yield event;
  }
}
