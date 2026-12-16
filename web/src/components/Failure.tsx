import type { Row } from "../progress";
import { summarize } from "../progress";
import { StepList } from "./Progress";

interface Props {
  message: string;
  rows: Row[];
  onRetry: () => void;
}

export function Failure({ message, rows, onRetry }: Props) {
  return (
    <section className="failure" role="alert">
      <h2 className="eyebrow">Stopped. {summarize(rows)}</h2>
      <p className="failure-message">{message}</p>
      <p className="failure-kept">Nothing was scored. Your job description and resume are still in the form.</p>
      <StepList rows={rows} />
      <button type="button" className="retry" onClick={onRetry}>
        Try again
      </button>
    </section>
  );
}
