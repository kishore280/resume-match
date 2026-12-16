import { useEffect, useMemo, useRef } from "react";
import { findRanges, splitRedactions, toPieces } from "../highlight";

interface Props {
  text: string;
  quotes: string[];
  active: string | null;
}

export function ResumeView({ text, quotes, active }: Props) {
  const pieces = useMemo(() => toPieces(text, findRanges(text, quotes)), [text, quotes]);
  const activeRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    activeRef.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [active]);

  return (
    <aside className="resume" aria-label="The resume as the model saw it">
      <h2 className="eyebrow">What the model saw</h2>
      <p className="resume-note">Black bars are details removed before any model call. Click a quote to find it here.</p>
      <pre>
        {pieces.map((p, i) => {
          const inner = splitRedactions(p.text).map((part, j) =>
            part.redacted ? (
              <span className="redacted" key={j} title={part.text}>
                {part.text}
              </span>
            ) : (
              part.text
            ),
          );
          if (!p.quote) return <span key={i}>{inner}</span>;
          const isActive = p.quote === active;
          return (
            <mark key={i} className={isActive ? "on" : undefined} ref={isActive ? activeRef : undefined}>
              {inner}
            </mark>
          );
        })}
      </pre>
    </aside>
  );
}
