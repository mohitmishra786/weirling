"use client";
/**
 * In-app Reader view.
 *
 * Why this exists: the ranking engine's behavioral half (reading_depth,
 * temporal_context, suggestion, novelty) depends on *real* reading telemetry.
 * Foreign tabs give us no scroll/visibility signal — so when the full text is
 * available we render it in-app where we can capture genuine scroll depth and
 * active time.
 *
 * Content rendering: full_text from trafilatura may be plain text OR contain
 * inline HTML (links, emphasis, figures). We render it safely inside a
 * .prose-reader container styled by globals.css. The container is scoped so
 * only article HTML is affected, never the app chrome.
 */
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { Play } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { useReadingTelemetry } from "../../../../lib/useReadingTelemetry";
import { api } from "../../../../lib/api";
import { sanitizeHtml } from "../../../../lib/sanitize";
import type { ContentItemFull, Digest } from "../../../../lib/types";
import { FeedbackBar } from "../../../../components/digest/FeedbackBar";
import { adjustableTopics } from "../../../../components/digest/ContentCard";
import { SummaryPanel } from "../../../../components/reader/SummaryPanel";
import { articleToHtml, isVideo } from "../../../../lib/article";
import { NoTextFallback } from "../../../../components/reader/NoTextFallback";
import { GotItToast } from "../../../../components/reader/GotItToast";

export default function ReaderPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params.id;
  const [item, setItem] = useState<ContentItemFull | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Typography/theme controls (UX-05), persisted per browser.
  const [fontStep, setFontStep] = useState(1); // 0 small · 1 normal · 2 large
  const [theme, setTheme] = useState<"light" | "sepia" | "dark">("light");
  const [savedQuick, setSavedQuick] = useState(false);
  const [ratedQuick, setRatedQuick] = useState<number | null>(null);
  // Bumped when the article is rated elsewhere, so the buttons reload it.
  const [ratingVersion, setRatingVersion] = useState(0);
  const [edition, setEdition] = useState<Digest | null>(null);

  const { snapshot, sentinelRef } = useReadingTelemetry({
    contentItemId: id,
    readingTimeMinutes: item?.reading_time_minutes ?? null,
    // Scroll depth only counts once the article body is rendered (#193).
    ready: Boolean(item?.full_text),
  });
  // Post-read toast (#228): derived from reachedEnd, shown once per read.
  const [toastClosed, setToastClosed] = useState(false);

  useEffect(() => {
    if (!id) return;
    let active = true;
    api.content.get(id)
      .then(result => { if (active) setItem(result); })
      .catch(e => { if (active) setError(e.message || "Failed to load article"); });
    const origin = new URLSearchParams(window.location.search).get("edition");
    if (origin && /^[0-9a-f-]{36}$/i.test(origin)) {
      api.digest.get(origin).then(d => {
        if (active && d.items.some(row => row.content_item_id === id)) setEdition(d);
      }).catch(() => {});
    }
    return () => { active = false; };
  }, [id]);

  useEffect(() => {
    const savedFont = window.localStorage.getItem("reader-font-step");
    // Number(null) is 0, which gave everyone the small size by default.
    const storedFont = savedFont === null ? 1 : Number(savedFont);
    const storedTheme = window.localStorage.getItem("reader-theme");
    queueMicrotask(() => {
      if (storedFont >= 0 && storedFont <= 2) setFontStep(storedFont);
      if (storedTheme === "sepia" || storedTheme === "dark") setTheme(storedTheme);
    });
  }, []);

  const adjustFont = (step: number) => {
    const next = Math.max(0, Math.min(2, step));
    setFontStep(next);
    window.localStorage.setItem("reader-font-step", String(next));
  };

  const cycleTheme = () => {
    const order = ["light", "sepia", "dark"] as const;
    const next = order[(order.indexOf(theme) + 1) % order.length];
    setTheme(next);
    window.localStorage.setItem("reader-theme", next);
  };

  const [actionError, setActionError] = useState(false);
  const quickAction = async (rating?: number) => {
    if (!item) return;
    setActionError(false);
    try {
      await api.feedback.interaction({content_item_id: item.id, digest_id: edition?.id,
        ...(rating === undefined ? {saved: true} : {explicit_rating: rating})});
      if (rating === undefined) setSavedQuick(true);
      else {
        setRatedQuick(rating);
        setRatingVersion(v => v + 1);
      }
    } catch { setActionError(true); }
  };

  const order = edition?.items ?? [];
  const place = order.findIndex(row => row.content_item_id === id);
  const previousId = order[place - 1]?.content_item_id;
  const next = place >= 0 ? order[place + 1] : undefined;
  const nextId = next?.content_item_id;
  const nextMinutes = next?.signal_breakdown.edition_minutes ?? next?.content?.reading_time_minutes;
  const readLink = (target: string) => `/read/${target}?edition=${edition?.id}`;
  const backLink = edition && `/digest?id=${edition.id}#story-${id}`;
  const stepItem = (dir: 1 | -1) => {
    const target = dir === 1 ? nextId : previousId;
    if (target) router.push(readLink(target));
  };

  // Keyboard shortcuts (UX-05): j/k next/prev digest item, o original,
  // s save, u helpful, d not helpful. Skips when typing in a form control.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      switch (e.key) {
        case "j":
          stepItem(1);
          break;
        case "k":
          stepItem(-1);
          break;
        case "o":
          if (item) window.open(item.url, "_blank", "noopener,noreferrer");
          break;
        case "s":
          void quickAction();
          break;
        case "u":
          void quickAction(1);
          break;
        case "d":
          void quickAction(-1);
          break;
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, item, edition]);

  const progressPct = Math.round(snapshot.readingProgressPct * 100);

  // Scoped reading-surface styles per theme + font step (UX-05).
  // Colours come from the surface class (#316); the default follows the OS.
  const surface =
    theme === "dark" ? "reader-surface-dark" : theme === "sepia" ? "reader-surface-sepia" : "";
  const fontSizes = [
    "text-[16px] lg:text-[17px]",
    "text-[18px] lg:text-[20px]",
    "text-[21px] lg:text-[23px]",
  ];

  const fullText = item?.full_text;
  const title = item?.title ?? "";
  // Sanitized before it reaches dangerouslySetInnerHTML (audit 06-7): ingested
  // article HTML can carry <script>/onerror/javascript: payloads.
  const articleHtml = useMemo(
    () => (fullText ? sanitizeHtml(articleToHtml(fullText, title)) : ""),
    [fullText, title],
  );

  if (error) {
    return (
      <div className="py-16 text-center">
        <p className="text-red-600 dark:text-red-300">{error}</p>
        <button
          onClick={() => backLink ? router.push(backLink) : router.back()}
          className="btn-secondary mt-4"
        >
          ← Back
        </button>
      </div>
    );
  }

  if (!item) {
    return (
      <div className="flex items-center justify-center py-24">
        <div className="skeleton h-6 w-32 rounded" />
      </div>
    );
  }

  const navigation = backLink && (
    <nav aria-label="Digest" className="mt-8 grid grid-cols-2 gap-3">
      {previousId ? (
        <Link href={readLink(previousId)} className="btn-secondary min-h-12">
          ← Previous
        </Link>
      ) : (
        <span />
      )}
      {nextId ? (
        <Link href={readLink(nextId)} className="btn-primary min-h-12">
          Next{typeof nextMinutes === "number" && ` · ${nextMinutes} min`} →
        </Link>
      ) : (
        <Link href={backLink} className="btn-secondary min-h-12">
          Back to digest
        </Link>
      )}
    </nav>
  );

  // No body to show: either none was extracted, or this instance's display
  // policy withholds page-extracted text (#177). Offer the summary + original.
  if (!item.full_text) {
    return <>
      {backLink && <Link href={backLink} className="inline-flex min-h-11 items-center underline">← Back to edition</Link>}
      <NoTextFallback item={item} digestId={edition?.id} />
      {navigation}
    </>;
  }

  const minutesLeft = item.reading_time_minutes
    ? Math.max(0, Math.ceil(item.reading_time_minutes * (1 - progressPct / 100)))
    : null;

  const controls = (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      <span className="text-stone-500 dark:text-stone-400">Text</span>
      <button onClick={() => adjustFont(fontStep - 1)} className="btn-secondary min-h-11 min-w-11 px-2 py-1 sm:min-h-9 sm:min-w-9" aria-label="A− Smaller text">
        A−
      </button>
      <button onClick={() => adjustFont(fontStep + 1)} className="btn-secondary min-h-11 min-w-11 px-2 py-1 sm:min-h-9 sm:min-w-9" aria-label="A+ Larger text">
        A+
      </button>
      <button onClick={cycleTheme} className="btn-secondary min-h-11 px-3 py-1 capitalize sm:min-h-9" title="Change the reading surface">
        {/* "light" is the app's own (dark) surface since #159 */}
        {theme === "light" ? "Default" : theme}
      </button>
    </div>
  );

  const video = isVideo(item.url);

  return (
    // Laptop and up: the article at a readable measure plus a sticky side
    // panel (summary, controls, progress, source). Phones and tablets: one
    // column, with the summary under the title.
    <div className="grid gap-x-10 pb-6 lg:grid-cols-[minmax(0,1fr)_minmax(20rem,32%)] xl:gap-x-14">
      {/* Sticky reading-progress bar — prism gradient reflects genuine progress */}
      <div className="fixed left-0 right-0 top-0 z-50 h-1 bg-transparent">
        <div
          className="reading-progress h-full transition-[width] duration-300"
          style={{ width: `${progressPct}%` }}
        />
      </div>

      <article className="mx-auto w-full min-w-0 max-w-[60rem] lg:mx-0">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <button
            onClick={() => backLink ? router.push(backLink) : router.back()}
            className="-ml-2 min-h-11 px-2 text-base text-stone-500 transition-colors hover:text-stone-900 dark:text-stone-400 dark:hover:text-stone-100"
          >
            ← Back
          </button>
          {/* Typography / theme controls (UX-05); in the side panel on laptops */}
          <div className="lg:hidden">{controls}</div>
        </div>

        {/* Article header */}
        <header className="mb-6 border-b border-stone-200 pb-6 sm:mb-8 dark:border-white/10">
          <h1 className={`text-balance break-words font-serif text-[1.75rem] font-bold leading-tight tracking-tight sm:text-3xl md:text-4xl ${fontSizes[fontStep] === fontSizes[0] ? "md:text-3xl" : ""}`}>
            {item.title}
          </h1>

          <div className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-stone-500 dark:text-stone-400">
            {item.author && (
              <span className="font-medium text-stone-700 dark:text-stone-300">{item.author}</span>
            )}
            {(video || item.reading_time_minutes) && (
              <>
                {item.author && <span className="text-stone-300">·</span>}
                <span>{video ? "Video" : `${item.reading_time_minutes} min read`}</span>
              </>
            )}
            {item.published_at && (
              <>
                <span className="text-stone-300">·</span>
                <span>{new Date(item.published_at).toLocaleDateString()}</span>
              </>
            )}
          </div>

          {video && (
            <a href={item.url} target="_blank" rel="noopener noreferrer" className="btn-primary mt-5 min-h-11 px-5">
              <Play className="h-4 w-4" aria-hidden="true" />
              Watch the video
            </a>
          )}

          {/* First thing under the title on phones; side panel on laptops */}
          <SummaryPanel item={item} className="mt-5 lg:hidden" />
        </header>

        {/* Article body — rendered HTML in a scoped, typographically-styled container */}
        <div
          className={`prose-reader ${surface} ${fontSizes[fontStep]} ${theme === "dark" ? "prose-dark" : ""} rounded-lg transition-colors`}
          style={theme === "sepia" ? { boxShadow: "0 0 0 8px rgba(244,236,216,0.6)" } : undefined}
          dangerouslySetInnerHTML={{ __html: articleHtml }}
        />

        {/* Reached-end sentinel — intersecting floors completion at 0.95 */}
        <div ref={sentinelRef} aria-hidden style={{ height: 1 }} />
        {snapshot.reachedEnd && !toastClosed && (
          <GotItToast
            digestId={edition?.id}
            contentItemId={item.id}
            topic={adjustableTopics(item)?.[0]}
            activeTimeMs={snapshot.activeTimeMs}
            onRated={(rating) => {
              setRatedQuick(rating);
              setRatingVersion((v) => v + 1);
            }}
            onClose={() => setToastClosed(true)}
          />
        )}

        {/* Footer */}
        <footer className="mt-12 border-t border-stone-200 pt-6 dark:border-white/10">
          <a
            href={item.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-11 items-center break-all text-base font-medium text-prism-600 hover:text-prism-700 dark:text-prism-300 dark:hover:text-prism-200"
          >
            View original at {safeHostname(item.url)} →
          </a>
          <div className="mt-6">
            <FeedbackBar
              digestId={edition?.id}
              key={ratingVersion}
              contentItemId={item.id}
              topics={adjustableTopics(item)}
            />
            {actionError && <p role="alert">Could not save. Try again.</p>}
            {(savedQuick || ratedQuick !== null) && (
              <p className="mt-2 text-xs text-emerald-600" role="status">
                {savedQuick && ratedQuick === null && "Saved"}
                {ratedQuick === 1 && "Rated helpful: more like this"}
                {ratedQuick === -1 && "Rated not helpful: less like this"}
                {savedQuick && ratedQuick !== null && " · Saved"}
              </p>
            )}
          </div>
          {navigation}
        </footer>
      </article>

      <aside className="hidden lg:block" aria-label="About this article">
        <div className="sticky top-20 max-h-[calc(100vh-6rem)] space-y-4 overflow-y-auto pb-2 pt-1">
          <SummaryPanel item={item} />
          <section className="card space-y-3 p-4 text-sm">
            <div>
              <div className="mb-1.5 flex justify-between text-xs text-stone-500 dark:text-stone-400">
                <span>{progressPct}% read</span>
                {minutesLeft !== null && <span>{minutesLeft ? `${minutesLeft} min left` : "Done"}</span>}
              </div>
              <div className="h-1.5 overflow-hidden rounded-full bg-stone-200 dark:bg-white/10" aria-hidden>
                <div className="reading-progress h-full" style={{ width: `${progressPct}%` }} />
              </div>
            </div>
            {controls}
            <a
              href={item.url}
              target="_blank"
              rel="noopener noreferrer"
              className="block truncate py-1.5 font-medium text-prism-600 hover:text-prism-700 dark:text-prism-300 dark:hover:text-prism-200"
            >
              View original at {safeHostname(item.url)} →
            </a>
          </section>
          <p className="px-1 text-xs leading-relaxed text-stone-500 dark:text-stone-400">
            Keys: j/k next and previous · o original · s save · u helpful · d not helpful
          </p>
        </div>
      </aside>
    </div>
  );
}

function safeHostname(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return "source";
  }
}
