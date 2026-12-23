"use client";
import { useEffect, useId, useState } from "react";
import { ChevronDown } from "lucide-react";
import type { ContentItemFull } from "../../lib/types";
import { summaryLabel } from "../SummaryLabel";
import { SummaryText } from "../SummaryText";

const STORAGE_KEY = "reader-summary-open";

/** The article's summary, opened and closed by its heading. The choice is
    remembered, so a reader who prefers the full text is not asked again. */
export function SummaryPanel({ item, className = "" }: { item: ContentItemFull; className?: string }) {
  const [open, setOpen] = useState(true);
  const bodyId = useId();

  useEffect(() => {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored === "0") queueMicrotask(() => setOpen(false));
  }, []);

  const text = item.summary_detailed || item.summary_brief;
  if (!text) return null;

  const label = summaryLabel(item.summary_source, Boolean(item.transcript_url));
  const toggle = () => {
    const next = !open;
    setOpen(next);
    window.localStorage.setItem(STORAGE_KEY, next ? "1" : "0");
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
