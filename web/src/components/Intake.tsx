import { useState } from "react";
import type { Sample, ScoreInput } from "../types";

interface Props {
  samples: Sample[];
  busy: boolean;
  onSubmit: (input: ScoreInput) => void;
}

type ResumeSource = "paste" | "upload";

export function Intake({ samples, busy, onSubmit }: Props) {
  const [jd, setJd] = useState("");
  const [source, setSource] = useState<ResumeSource>("paste");
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");

  const jdSamples = samples.filter((s) => s.kind === "jd");
  const resumeSamples = samples.filter((s) => s.kind === "resume");
  const hasResume = source === "upload" ? file !== null : text.trim().length > 0;
  const ready = jd.trim().length > 0 && hasResume && !busy;

  const submit = () => {
    const resume: ScoreInput["resume"] = source === "upload" && file ? { kind: "file", file } : { kind: "text", text };
    onSubmit({ jd, name, resume });
  };

  const loadSample = (list: Sample[], id: string, apply: (text: string) => void) => {
    const sample = list.find((s) => s.id === id);
    if (sample) apply(sample.text);
  };

  return (
    <form
      className="intake"
      onSubmit={(e) => {
        e.preventDefault();
        if (ready) submit();
      }}
    >
      <h2 className="eyebrow">Case intake</h2>

      <label className="field">
        <span className="field-head">
          <span>Job description</span>
          <select
            aria-label="Load a sample job description"
            value=""
            onChange={(e) => loadSample(jdSamples, e.target.value, setJd)}
          >
            <option value="">Load sample</option>
            {jdSamples.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
        </span>
        <textarea
          rows={9}
          value={jd}
          onChange={(e) => setJd(e.target.value)}
          placeholder="Paste the job description, or a requirement JSON from the hiring plan tool."
        />
      </label>

      <div className="field">
        <span className="field-head">
          <span>Resume</span>
          <select
            aria-label="Load a sample resume"
            value=""
            onChange={(e) => {
              setSource("paste");
              loadSample(resumeSamples, e.target.value, setText);
            }}
          >
            <option value="">Load sample</option>
            {resumeSamples.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
        </span>
        <div className="tabs" role="tablist">
          {(["paste", "upload"] as const).map((s) => (
            <button
              key={s}
              type="button"
              role="tab"
              aria-selected={source === s}
              className={source === s ? "tab on" : "tab"}
              onClick={() => setSource(s)}
            >
              {s === "paste" ? "Paste text" : "Upload file"}
            </button>
          ))}
        </div>
        {source === "paste" ? (
          <textarea
            rows={9}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste the resume text."
            aria-label="Resume text"
          />
        ) : (
          <label className="drop">
            <input type="file" accept=".pdf,.docx,.txt" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            <span>{file ? file.name : "Choose a PDF, DOCX or TXT file"}</span>
          </label>
        )}
      </div>

      <label className="field">
        <span className="field-head">
          <span>Candidate name to remove</span>
          <span className="hint">optional</span>
        </span>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="The model never sees it" />
      </label>

      <button className="primary" type="submit" disabled={!ready}>
        {busy ? "Scoring" : "Score this resume"}
      </button>
    </form>
  );
}
