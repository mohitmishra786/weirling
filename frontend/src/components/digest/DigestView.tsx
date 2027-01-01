"use client";
import { useEffect, useState, useRef } from "react";
import Link from "next/link";
import { X } from "lucide-react";
import type { Digest, DigestItem } from "../../lib/types";
import { DigestSection } from "./DigestSection";
import { KindFilter, type KindChoice } from "../KindFilter";
import { api } from "../../lib/api";
import { readSetting, saveSetting } from "../../lib/storage";
import { EmergingTopics } from "./EmergingTopics";
import { VsNewestCard } from "./VsNewestCard";
import { Top5Question } from "./Top5Question";

const SECTION_ORDER = ["lead", "creator", "deep_reads", "more", "discovery"];

interface Prompt {
  id: string;
  prompt_text: string;
  prompt_type: string;
  answered: boolean;
  dismissed: boolean;
  answer: string | null;
}

function FeedbackPrompts({ digestId }: { digestId: string }) {
  const [prompts, setPrompts] = useState<Prompt[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});

  useEffect(() => {
    api.digest.prompts(digestId).then(setPrompts).catch(() => {});
  }, [digestId]);

  const submit = async (promptId: string) => {
    const answer = answers[promptId]?.trim();
    if (!answer) return;
    try {
      await api.digest.answerPrompt(digestId, promptId, answer);
      setPrompts((prev) =>
        prev.map((p) => (p.id === promptId ? { ...p, answered: true, answer } : p)),
      );
    } catch {}
  };

  const dismiss = async (promptId: string) => {
    try {
      await api.digest.dismissPrompt(digestId, promptId);
      // Only hide after the server confirms — a failed POST must not swallow
      // the prompt silently (CodeRabbit).
      setPrompts((prev) => prev.map((p) => (p.id === promptId ? { ...p, dismissed: true } : p)));
    } catch {}
  };

  const unanswered = prompts.filter((p) => !p.answered && !p.dismissed);
  if (unanswered.length === 0) return null;

  return (
    <div className="rounded-xl border border-prism-200 bg-prism-50 p-5 dark:border-prism-800 dark:bg-prism-900/30">
      <p className="mb-3 text-sm font-semibold text-prism-800 dark:text-prism-200">
        Help us calibrate your feed
      </p>
      {unanswered.map((p) => (
        <div key={p.id} className="mb-3 last:mb-0">
          <p className="mb-2 text-sm text-stone-700 dark:text-stone-200">{p.prompt_text}</p>
          <div className="flex gap-2">
            <input
              type="text"
              value={answers[p.id] || ""}
              onChange={(e) => setAnswers((prev) => ({ ...prev, [p.id]: e.target.value }))}
              onKeyDown={(e) => e.key === "Enter" && submit(p.id)}
              aria-label={p.prompt_text}
              placeholder="Your answer…"
              className="input flex-1"
            />
            <button onClick={() => submit(p.id)} className="btn-primary">
              Send
            </button>
            <button
              onClick={() => dismiss(p.id)}
              aria-label={`Dismiss prompt: ${p.prompt_text}`}
              className="text-stone-400 transition-colors hover:text-stone-700 dark:hover:text-white"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}

interface DigestViewProps {
  digest: Digest;
  userCreatedAt?: string;
}

const BANNER_KEY = "first-digest-banner-dismissed";

function FirstDigestBanner({ onDismiss }: { onDismiss: () => void }) {
  return (
    <div className="mb-8 overflow-hidden rounded-xl border border-prism-200 bg-gradient-to-br from-prism-50 to-cyan-50 p-5 dark:border-prism-800 dark:from-prism-900/30 dark:to-transparent">
      <div className="flex items-start justify-between">
        <p className="mb-2 text-sm font-semibold text-prism-800 dark:text-prism-200">
          Your first digest
        </p>
        <button
          onClick={onDismiss}
          className="-mr-3 -mt-3 flex h-11 w-11 shrink-0 items-center justify-center text-stone-400 transition-colors hover:text-stone-700 dark:hover:text-white"
          aria-label="Dismiss"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      <p className="text-sm leading-relaxed text-prism-900/80 dark:text-stone-300">
        Start with one story. Open <em>“Why this?”</em> to see what shaped its rank,
        or rate it to guide future editions. You can{" "}
        <Link className="underline" href="/preferences">change reading time and email delivery</Link> anytime.
      </p>
    </div>
  );
}

export function DigestView({ digest, userCreatedAt }: DigestViewProps) {
  const [showFirstDigest, setShowFirstDigest] = useState(false);
  const [kind, setKind] = useState<KindChoice>("all");

  const counts: Record<KindChoice, number> = { all: 0, article: 0, video: 0, paper: 0 };
  for (const { content } of digest.items) {
    if (!content) continue;
    counts.all += 1;
    counts[content.kind ?? "article"] += 1;
  }
  // A new digest may hold none of the kind picked before.
  const shown = counts[kind] > 0 ? kind : "all";
  const mixed = [counts.article, counts.video, counts.paper].filter((n) => n > 0).length > 1;
  const grouped = SECTION_ORDER.reduce<Record<string, DigestItem[]>>((acc, s) => {
    acc[s] = digest.items.filter(
      (i) => i.section === s && (shown === "all" || (i.content?.kind ?? "article") === shown),
    );
    return acc;
  }, {});

  const [isNewUser, setIsNewUser] = useState(false);
  const cards = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!cards.current || typeof IntersectionObserver === "undefined") return;
    const visible = new Set<string>();
    const sent = new Set<string>();
    function report() {
      if (document.visibilityState !== "visible") return;
      const ids = [...visible].filter(id => !sent.has(id));
      if (!ids.length) return;
      ids.forEach(id => sent.add(id));
      api.digest.expose(digest.id, ids).catch(() => ids.forEach(id => sent.delete(id)));
    }
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        const id = (entry.target as HTMLElement).dataset.story!;
        if (entry.isIntersecting && entry.intersectionRatio >= 0.15) visible.add(id);
        else visible.delete(id);
      }
      report();
    }, { threshold: 0.15 });
    cards.current.querySelectorAll("[data-story]").forEach(node => observer.observe(node));
    document.addEventListener("visibilitychange", report);
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", report);
    };
  }, [digest.id, shown]);
  const coverage = digest.coverage;
  useEffect(() => {
    if (digest.items.length) performance.mark?.("weirling-edition-ready");
    const target = window.location.hash.slice(1);
    if (!target.startsWith("story-")) return;
    const card = document.getElementById(target);
    card?.focus({preventScroll: true});
    card?.scrollIntoView?.({block: "center"});
  }, [digest.id, digest.items.length]);

  const estimatedMinutes = digest.items.reduce((sum, { content, signal_breakdown }) => {
    const estimate = signal_breakdown?.edition_minutes;
    const minutes = typeof estimate === "number" ? estimate : content?.reading_time_minutes;
    return sum + (minutes && minutes > 0 ? minutes : 5);
  }, 0);
  // Older unread items compete with new ones every day; only the quiet-day
  // edition is made of nothing else, and the builder says so.
  const quietDay = digest.items.some((i) =>
    String(i.signal_breakdown?.fallback_reason ?? "").startsWith("Your sources were quiet"),
  );

  useEffect(() => {
    if (userCreatedAt) {
      queueMicrotask(() => {
        setShowFirstDigest(readSetting(BANNER_KEY) !== "1");
        setIsNewUser(Date.now() - new Date(userCreatedAt).getTime() < 14 * 24 * 60 * 60 * 1000);
      });
    }
  }, [userCreatedAt]);

  return (
    <div className="animate-fade-in">
      <header className="mb-6 border-b border-stone-200 pb-4 sm:mb-8 sm:pb-6 dark:border-white/10">
        <div className="eyebrow text-prism-700 dark:text-prism-300">Your Edition</div>
        <h1 className="mt-1 font-playfair text-3xl font-bold sm:text-4xl tracking-tight text-stone-900 dark:text-stone-100">
          Your Digest
        </h1>
        <p className="mt-2 text-sm text-stone-500 dark:text-stone-400">
          {new Date(digest.generated_at).toLocaleDateString("en-US", {
            weekday: "long",
            year: "numeric",
            month: "long",
            day: "numeric",
          })}{" "}
          · {digest.total_items} {digest.total_items === 1 ? "item" : "items"}
          {estimatedMinutes > 0 && <> · About {estimatedMinutes} min to read</>}
        </p>
        {coverage && <details className="mt-2 text-sm">
          <summary className="cursor-pointer py-2 font-semibold">What did I miss?{coverage.budget && ` · ${coverage.budget} min budget`}</summary>
          <p>{coverage.considered} candidates considered · {coverage.selected} chosen · {coverage.grouped} repeat reports grouped · {coverage.over_budget} followed stories longer than the budget · {coverage.other} other omissions from ranking and limits.</p>
          {coverage.reasons && coverage.other > 0 && <p className="my-2">
            Of those other omissions, {coverage.reasons.relevance ?? 0} had weaker topic matches,
            {" "}{coverage.reasons.shortlist ?? 0} missed the shortlist and {coverage.reasons.layout ?? 0} didn’t fit the final mix.
          </p>}
          {coverage.outside.map(story => <Link key={story.id} className="block py-2 underline" href={`/read/${story.id}`}>
            {story.title}{story.minutes && ` · ${story.minutes} min`}
          </Link>)}
          <Link className="underline" href="/feed">Browse your full feed</Link>
          {coverage.failed > 0 && <Link className="ml-3 underline" href="/sources">{coverage.failed} sources with errors at build time · Check feeds</Link>}
        </details>}
      </header>

      {/* Articles first on every screen; the extras sit beside them on wide
          screens and after them on phones, so a reader never scrolls past
          questions to reach today's reading. */}
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_20rem] xl:gap-10 2xl:grid-cols-[minmax(0,1fr)_24rem]">
        <div ref={cards} className="min-w-0">
          {isNewUser && showFirstDigest && (
            <FirstDigestBanner
              onDismiss={() => {
                saveSetting(BANNER_KEY, "1");
                setShowFirstDigest(false);
              }}
            />
          )}

          {digest.items.length === 0 && (
            <p role="status">
              {coverage?.over_budget ? (
                <>Some stories exceeded your time budget. <Link className="underline" href="/preferences">Adjust your reading time</Link></>
              ) : (
                <>No stories were selected. <Link className="underline" href="/sources">Check your sources</Link></>
              )}
              {" "}or <Link className="underline" href="/feed">browse your feed</Link>.
            </p>
          )}

          {quietDay && (
            <div
              role="status"
              className="mb-6 rounded-lg border border-stone-200 bg-stone-50 px-4 py-3 text-sm text-stone-600 dark:border-white/10 dark:bg-white/[0.03] dark:text-stone-300"
            >
              Your sources were quiet today, so this edition catches you up on unread
              items from the last two weeks.
            </div>
          )}

          {mixed && <KindFilter value={shown} onChange={setKind} counts={counts} />}

          {SECTION_ORDER.map((section) => (
            <DigestSection key={section} name={section} items={grouped[section] || []} />
          ))}

          {digest.items.length > 0 && <p className="my-6 text-center font-serif text-xl">End of this edition</p>}
          {digest.ask_top5 && <Top5Question digestId={digest.id} />}
        </div>

        <aside className="min-w-0 space-y-6 lg:sticky lg:top-24 lg:max-h-[calc(100vh-7rem)] lg:self-start lg:overflow-y-auto">
          <EmergingTopics />
          <VsNewestCard />
          <FeedbackPrompts digestId={digest.id} />
        </aside>
      </div>
    </div>
  );
}
