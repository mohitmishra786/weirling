"use client";
import { useId, useSyncExternalStore } from "react";
import { ChevronDown } from "lucide-react";
import type { ContentItemFull } from "../../lib/types";
import { readSetting, saveSetting } from "../../lib/storage";
import { summaryLabel } from "../SummaryLabel";
import { SummaryText } from "../SummaryText";

const STORAGE_KEY = "reader-summary-open";

// One store for both panels of the page (phone and side panel), so closing
// one closes the other.
const listeners = new Set<() => void>();
let chosen: boolean | null = null;
const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) chosen = null; // read the saved choice again next time
  };
};
const isOpen = () => chosen ?? readSetting(STORAGE_KEY) !== "0";

/** The article's summary, opened and closed by its heading. The choice is
    remembered, so a reader who prefers the full text is not asked again. */
export function SummaryPanel({ item, className = "" }: { item: ContentItemFull; className?: string }) {
  const open = useSyncExternalStore(subscribe, isOpen, () => true);
  const bodyId = useId();

  const text = item.summary_detailed || item.summary_brief;
  if (!text) return null;

  const label = summaryLabel(item.summary_source, Boolean(item.transcript_url));
  const toggle = () => {
    chosen = !open;
    saveSetting(STORAGE_KEY, chosen ? "1" : "0");
    listeners.forEach((notify) => notify());
  };

  return (
    <section className={`card overflow-hidden ${className}`}>
      <h2 className="!font-sans text-base font-semibold not-italic tracking-normal">
        <button
          type="button"
          onClick={toggle}
          aria-expanded={open}
          aria-controls={bodyId}
          className="flex min-h-12 w-full items-center justify-between gap-3 px-4 py-2 text-left hover:bg-white/[0.04] sm:px-5"
        >
          <span title={label?.title}>{label?.text ?? "Summary"}</span>
          <ChevronDown
            className={`h-5 w-5 shrink-0 text-stone-400 transition-transform ${open ? "rotate-180" : ""}`}
            aria-hidden="true"
          />
        </button>
      </h2>
      <div id={bodyId} hidden={!open} className="border-t border-white/10 px-4 py-4 sm:px-5">
        <SummaryText text={text} className="text-[1.0625rem] leading-relaxed text-stone-200" />
      </div>
    </section>
  );
}
