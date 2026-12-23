"use client";
import type { ContentKind } from "../lib/types";

export type KindChoice = ContentKind | "all";

const CHOICES: { value: KindChoice; label: string }[] = [
  { value: "all", label: "All" },
  { value: "article", label: "Articles" },
  { value: "video", label: "Videos" },
  { value: "paper", label: "Papers" },
];

interface KindFilterProps {
  value: KindChoice;
  onChange: (value: KindChoice) => void;
  /** Shown beside each label; a kind with none can't be picked. */
  counts?: Record<KindChoice, number>;
}

/** Shows only articles, videos or papers. */
export function KindFilter({ value, onChange, counts }: KindFilterProps) {
  return (
    <div role="group" aria-label="Show" className="mb-6 flex flex-wrap gap-2">
      {CHOICES.map((choice) => {
        const active = choice.value === value;
        return (
          <button
            key={choice.value}
            type="button"
            aria-pressed={active}
            disabled={!active && counts?.[choice.value] === 0}
            onClick={() => onChange(choice.value)}
            className={`min-h-11 rounded-full border px-4 text-sm font-medium transition-colors disabled:opacity-40 ${
              active
                ? "border-white bg-white text-black"
                : "border-white/15 text-white/75 enabled:hover:bg-white/10 enabled:hover:text-white"
            }`}
          >
            {choice.label}
            {counts ? ` ${counts[choice.value]}` : ""}
          </button>
        );
      })}
    </div>
  );
}
