/** Sleek 4-stage visual pipeline stepper shared by Client & Admin views. */

const STEPS = [
  { key: "draft", label: "Brief draft" },
  { key: "in_review", label: "In review" },
  { key: "revision", label: "Feedback & scope" },
  { key: "approved", label: "Approved PDF" },
];

export default function StatusProgress({ status }) {
  const activeIdx =
    status === "approved"
      ? 3
      : status === "changes_requested"
      ? 2
      : status === "in_review"
      ? 1
      : 0;

  return (
    <ol className={`aa-stepper aa-stepper-${status}`} aria-label="Proposal progress">
      {STEPS.map((step, idx) => {
        const isDone = idx < activeIdx || (status === "approved" && idx === 3);
        const isCurrent = idx === activeIdx && status !== "approved";
        const isWarn = status === "changes_requested" && idx === 2;
        const stateClass = isDone
          ? "is-done"
          : isWarn
          ? "is-warn"
          : isCurrent
          ? "is-current"
          : "is-pending";

        return (
          <li key={step.key} className={`aa-step-node ${stateClass}`}>
            <span className="aa-step-dot" aria-hidden="true">
              {isDone ? "✓" : idx + 1}
            </span>
            <span className="aa-step-label">
              {step.key === "revision" && status === "changes_requested"
                ? "Changes requested"
                : step.label}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

