import { summaryParts } from "../lib/summary";

/** A summary as an opening paragraph and a list of key points. */
export function SummaryText({ text, className = "" }: { text: string; className?: string }) {
  const { lead, points } = summaryParts(text);
  return (
    <div className={`space-y-3 text-pretty [overflow-wrap:anywhere] ${className}`}>
      {lead && <p>{lead}</p>}
      {points.length > 0 && (
        <ul className="list-disc space-y-2 pl-5 marker:text-prism-400">
          {points.map((point) => (
            <li key={point} className="pl-0.5">
              {point}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
