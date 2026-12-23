// Labels who wrote a summary: readers should know when it is AI text (#177),
// and when it is a quick excerpt because no model ran (#261).
const LABELS: Record<string, { text: string; title: string }> = {
  llm: { text: "AI summary", title: "Written by an AI model from the article. It can contain mistakes." },
  extractive: {
    text: "Quick summary",
    title: "Sentences taken from the article itself (the ones closest to its title), picked without an AI model.",
  },
};

export function summaryLabel(source?: string | null, fromTranscript = false) {
  const base = source ? LABELS[source] : undefined;
  if (!base) return null;
  // Episodes summarized from their own published transcript (#252).
  return fromTranscript
    ? { text: `${base.text} · transcript`, title: `${base.title} Based on the episode's published transcript.` }
    : base;
}

export function SummaryLabel({ source, fromTranscript = false }: { source?: string | null; fromTranscript?: boolean }) {
  const label = summaryLabel(source, fromTranscript);
  if (!label) return null;
  return (
    <span
      className="inline-block rounded bg-stone-800 px-1.5 py-0.5 align-middle font-sans text-xs font-medium not-italic text-stone-300"
      title={label.title}
    >
      {label.text}
    </span>
  );
}
