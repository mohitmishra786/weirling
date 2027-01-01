"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ThumbsUp, ThumbsDown, Check } from "lucide-react";
import { api } from "../../lib/api";

interface FeedbackBarProps {
  contentItemId: string;
  digestId?: string;
  initialSaved?: boolean;
  initialRating?: number | null;
  /** Item topic labels; enables the More/Less like-this quick actions (UX-06). */
  topics?: string[];
  onFeedback?: () => void;
}

const REASONS = [
  { value: "too_basic", label: "Too basic" },
  { value: "already_knew", label: "Already knew this" },
  { value: "off_topic", label: "Off-topic" },
  { value: "wrong_depth", label: "Wrong depth" },
  { value: "clickbait", label: "Clickbait" },
];

export function FeedbackBar({ contentItemId, initialSaved, initialRating, digestId, topics, onFeedback }: FeedbackBarProps) {
  const [rated, setRated] = useState<number | null>(initialRating ?? null);
  const [confirmedUseful, setConfirmedUseful] = useState(false);
  const [showReasons, setShowReasons] = useState(false);
  const [saved, setSaved] = useState(initialSaved ?? false);
  const changed = useRef(false);
  const [quickAdjusted, setQuickAdjusted] = useState<string | null>(null);

  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const submit = async (task: () => Promise<void>) => {
    changed.current = true;
    setPending(true);
    setFailed(false);
    try { await task(); }
    catch { setFailed(true); }
    finally { setPending(false); }
  };

  const topTopic = topics && topics.length > 0 ? topics[0] : null;

  const quickAdjust = async (action: "boost" | "suppress") => {
    if (!topTopic) return;
    await api.feedback.adjustInterests(topTopic, action);
    setQuickAdjusted(action);
  };

  useEffect(() => {
    let active = true;
    if (initialSaved !== undefined) return;
    api.feedback
      .getInteraction(contentItemId)
      .then((interaction) => {
        if (active && !changed.current && interaction) {
          setSaved(interaction.saved);
          if (interaction.explicit_rating !== null) setRated(interaction.explicit_rating);
        }
      })
      .catch(() => {});
    return () => { active = false; };
  }, [contentItemId, initialSaved]);

  const rate = async (rating: number) => {
    await api.feedback.interaction({ content_item_id: contentItemId, digest_id: digestId, explicit_rating: rating });
    setRated(rating);
    setConfirmedUseful(rating === 1 && Boolean(digestId));
    setShowReasons(rating === -1);
    onFeedback?.();
  };

  const rateWithReason = async (reason: string) => {
    await api.feedback.interaction({
      content_item_id: contentItemId,
      explicit_rating: -1,
      explicit_rating_reason: reason,
    });
    setShowReasons(false);
  };

  const save = async () => {
    const start = performance.now();
    await api.feedback.interaction({ content_item_id: contentItemId, saved: true });
    setSaved(true);
    performance.measure?.("weirling-save-confirmed", { start });
  };

  return (
    <fieldset disabled={pending} aria-label="Story actions" className="flex min-w-0 flex-wrap items-center gap-1.5 [&>button]:whitespace-nowrap">
      {failed && <span className="basis-full text-sm" role="alert">Could not save. Try the action again.</span>}
      <button
        onClick={() => submit(() => rate(1))}
        title="Helpful"
        aria-label="Helpful"
        aria-pressed={rated === 1}
        className={`flex h-11 w-11 items-center sm:h-9 sm:w-9 justify-center rounded-md border text-sm transition-colors ${
          rated === 1
            ? "state-positive"
            : "border-stone-200 text-stone-600 hover:bg-stone-50 dark:border-stone-700 dark:text-stone-300 dark:hover:bg-stone-800"
        }`}
      >
        <ThumbsUp className="h-4 w-4" aria-hidden="true" />
      </button>
      <button
        onClick={() => submit(() => rate(-1))}
        title="Not helpful"
        aria-label="Not helpful"
        aria-pressed={rated === -1}
        className={`flex h-11 w-11 items-center sm:h-9 sm:w-9 justify-center rounded-md border text-sm transition-colors ${
          rated === -1
            ? "state-negative"
            : "border-stone-200 text-stone-600 hover:bg-stone-50 dark:border-stone-700 dark:text-stone-300 dark:hover:bg-stone-800"
        }`}
      >
        <ThumbsDown className="h-4 w-4" aria-hidden="true" />
      </button>
      <button
        onClick={() => submit(save)}
        title="Save for later"
        aria-label="Save for later"
        className={`flex h-11 items-center gap-1 rounded-md border px-3 text-sm sm:h-9 font-medium transition-colors ${
          saved
            ? "state-accent"
            : "border-stone-200 text-stone-600 hover:bg-stone-50 dark:border-stone-700 dark:text-stone-300 dark:hover:bg-stone-800"
        }`}
      >
        {saved ? (
          <>
            <Check className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Saved</span>
          </>
        ) : (
          "Save"
        )}
      </button>

      {topTopic && (
        <>
          <button
            onClick={() => submit(() => quickAdjust("boost"))}
            title={`More like this (${topTopic})`}
            className={`flex h-11 items-center gap-1 rounded-md border px-3 text-sm sm:h-9 font-medium transition-colors ${
              quickAdjusted === "boost"
                ? "state-positive"
                : "border-stone-200 text-stone-600 hover:bg-stone-50 dark:border-stone-700 dark:text-stone-300 dark:hover:bg-stone-800"
            }`}
          >
            More like this
          </button>
          <button
            onClick={() => submit(() => quickAdjust("suppress"))}
            title={`Less like this (${topTopic})`}
            className={`flex h-11 items-center gap-1 rounded-md border px-3 text-sm sm:h-9 font-medium transition-colors ${
              quickAdjusted === "suppress"
                ? "state-negative"
                : "border-stone-200 text-stone-600 hover:bg-stone-50 dark:border-stone-700 dark:text-stone-300 dark:hover:bg-stone-800"
            }`}
          >
            Less like this
          </button>
        </>
      )}

      {confirmedUseful && (
        <p role="status" className="basis-full py-2 text-sm">
          Marked helpful. <Link className="underline" href="/preferences">Choose when to get your next edition</Link>
        </p>
      )}
      {showReasons && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs text-stone-500 dark:text-stone-400">Why?</span>
          {REASONS.map((r) => (
            <button
              key={r.value}
              onClick={() => submit(() => rateWithReason(r.value))}
              className="rounded-full border border-stone-200 bg-stone-50 min-h-9 px-3 py-1 text-sm transition-colors hover:border-stone-300 dark:border-white/10 dark:bg-white/[0.03] dark:hover:border-white/30"
            >
              {r.label}
            </button>
          ))}
        </div>
      )}
    </fieldset>
  );
}
