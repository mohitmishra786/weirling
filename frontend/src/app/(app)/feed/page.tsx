"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../../lib/api";
import type { FeedItem } from "../../../lib/types";
import { ContentCard } from "../../../components/digest/ContentCard";
import { KindFilter, type KindChoice } from "../../../components/KindFilter";

const PAGE_SIZE = 20;

export default function FeedPage() {
  const [items, setItems] = useState<FeedItem[]>([]);
  const [kind, setKind] = useState<KindChoice>("all");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [hasMore, setHasMore] = useState(true);
  // A slow answer for the previous filter must not replace the current one.
  const latest = useRef(0);

  const loadItems = useCallback(async (p: number, choice: KindChoice) => {
    const call = ++latest.current;
    setLoading(true);
    setFailed(false);
    try {
      const newItems = await api.content.feed(p, PAGE_SIZE, choice === "all" ? undefined : choice);
      if (call !== latest.current) return;
      setHasMore(newItems.length === PAGE_SIZE);
      setItems((prev) => (p === 1 ? newItems : [...prev, ...newItems]));
      setPage(p);
    } catch {
      if (call !== latest.current) return;
      setFailed(true);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    queueMicrotask(() => {
      void loadItems(1, "all");
    });
  }, [loadItems]);

  const choose = (choice: KindChoice) => {
    if (choice === kind) return;
    setKind(choice);
    setItems([]);
    void loadItems(1, choice);
  };

  return (
    <div>
      <header className="mb-6">
        <div className="eyebrow text-prism-700 dark:text-prism-300">Everything</div>
        <h1 className="mt-1 font-playfair text-3xl font-bold tracking-tight">Full Feed</h1>
        <p className="mt-1 text-sm text-stone-500 dark:text-stone-400">
          All ingested items, ranked by personal relevance.
        </p>
      </header>

      <KindFilter value={kind} onChange={choose} />

      <div className="card-grid">
        {items.map((item) => (
          <ContentCard
            key={item.content.id}
            content={item.content}
            prsScore={item.prs_score}
            signalBreakdown={item.signal_breakdown}
          />
        ))}
      </div>

      {loading && (
        <div className="card-grid mt-4">
          {[1, 2].map((i) => (
            <div key={i} className="card p-5">
              <div className="skeleton mb-3 h-5 w-3/4 rounded" />
              <div className="skeleton h-3 w-full rounded" />
            </div>
          ))}
        </div>
      )}

      {!loading && failed && (
        <p role="alert" className="mt-6 text-center text-sm text-stone-400">
          Couldn’t load your feed. Check your connection and try again.
        </p>
      )}

      {!loading && !failed && items.length === 0 && (
        <p role="status" className="py-12 text-center text-sm text-stone-400">
          Nothing here yet.
        </p>
      )}

      {!loading && (failed || (hasMore && items.length > 0)) && (
        <div className="mt-6 text-center">
          <button onClick={() => void loadItems(items.length > 0 ? page + 1 : 1, kind)} className="btn-secondary">
            {failed ? "Try again" : "Load more"}
          </button>
        </div>
      )}
    </div>
  );
}
