"use client";
import { useState } from "react";
import { X } from "lucide-react";
import { api } from "../../lib/api";

export function finishedPhrase(activeTimeMs: number): string {
  const minutes = Math.max(1, Math.round(activeTimeMs / 60_000));
  return `You finished this in ${minutes} min`;
}

// After a full read, make the learning visible (#228): "more of this topic?"
// with a one-tap correction. Shown once per read: dismissing or answering
// hides it for the rest of the visit. Without a named topic the answer rates
// the article instead.
export function GotItToast({
  digestId,
  contentItemId,
  topic,
  activeTimeMs,
  onRated,
  onClose,
}: {
  digestId?: string;
  contentItemId: string;
  topic?: string;
  /** Called once an article rating is saved. */
  onRated?: (rating: number) => void;
  activeTimeMs: number;
  onClose: () => void;
}) {
  const [done, setDone] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  const subject = topic ?? "like this";
  const adjust = async (action: "boost" | "suppress") => {
    const rating = action === "boost" ? 1 : -1;
    setFailed(false);
    try {
      if (topic) await api.feedback.adjustInterests(topic, action);
      else await api.feedback.interaction({ content_item_id: contentItemId, ...(digestId && { digest_id: digestId }), explicit_rating: rating });
    } catch {
      setFailed(true);
      return;
    }
    if (!topic) onRated?.(rating);
    setDone(`Got it: ${action === "boost" ? "more" : "less"} ${subject}.`);
    setTimeout(onClose, 2500);
  };

  return (
    <div
      role="status"
      className="fixed bottom-6 left-1/2 z-50 w-[min(92vw,28rem)] -translate-x-1/2 rounded-xl border border-stone-200 bg-white px-4 py-3 text-sm shadow-lg dark:border-stone-700 dark:bg-stone-900"
    >
      {done ? (
        <p>{done}</p>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <p className="flex-1">
            {finishedPhrase(activeTimeMs)}. More {topic ? <em>{topic}</em> : "like this"}?
            {failed && " That didn't save. Try again."}
          </p>
          <button
            type="button"
            onClick={() => adjust("boost")}
            className="min-h-11 rounded bg-stone-900 px-4 text-white dark:bg-stone-100 dark:text-stone-900"
          >
            More
          </button>
          <button
            type="button"
            onClick={() => adjust("suppress")}
            className="min-h-11 rounded border border-stone-300 px-4 dark:border-white/20"
          >
            Less
          </button>
          <button type="button" onClick={onClose} aria-label="Dismiss" className="flex h-11 w-9 items-center justify-center text-stone-400">
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      )}
    </div>
  );
}
