"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { api } from "../../../lib/api";
import type { FollowedCreator } from "../../../lib/types";
import { AddCreatorForm } from "../../../components/creators/AddCreatorForm";
import { CreatorCard } from "../../../components/creators/CreatorCard";

export default function CreatorsPage() {
  const [creators, setCreators] = useState<FollowedCreator[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [filter, setFilter] = useState("");

  // Only the newest reload counts: an older, slower answer lacks the last add.
  const latest = useRef(0);
  const load = useCallback(() => {
    const mine = ++latest.current;
    api.creators
      .following()
      .then((found) => {
        if (mine !== latest.current) return;
        setCreators(found);
        setFailed(false);
      })
      .catch(() => mine === latest.current && setFailed(true));
  }, []);
  useEffect(load, [load]);

  const wanted = filter.trim().toLowerCase();
  const shown = (creators ?? []).filter((c) => c.name.toLowerCase().includes(wanted));

  return (
    <div>
      <header className="mb-6">
        <div className="eyebrow text-prism-700 dark:text-prism-300">People</div>
        <h1 className="mt-1 font-playfair text-3xl font-bold tracking-tight">Creators</h1>
        <p className="mt-1 max-w-prose text-base text-stone-500 dark:text-stone-400">
          The people and channels behind your sources, with their latest posts. Company blogs and news sites stay
          under{" "}
          <Link href="/sources" className="underline underline-offset-2">
            Sources
          </Link>
          .
        </p>
      </header>
      <AddCreatorForm onAdded={load} />

      {failed && (
        <div role="alert" className="card mb-4 flex flex-wrap items-center justify-between gap-3 p-4">
          <p>Couldn&apos;t load your creators.</p>
          <button type="button" onClick={load} className="btn-secondary min-h-11">
            Try again
          </button>
        </div>
      )}

      {creators === null && !failed && (
        <div className="card-grid" aria-hidden>
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="card p-5">
              <div className="skeleton mb-3 h-5 w-1/2 rounded" />
              <div className="skeleton h-4 w-full rounded" />
            </div>
          ))}
        </div>
      )}

      {creators?.length === 0 && (
        <div className="card p-6 text-center">
          <h2 className="text-xl font-bold">No creators yet</h2>
          <p className="mx-auto mt-2 max-w-prose text-base text-stone-400">
            Add someone above, or follow a blog or YouTube channel in{" "}
            <Link href="/sources" className="underline underline-offset-2">
              Sources
            </Link>
            . They will appear here by themselves.
          </p>
        </div>
      )}

      {creators && creators.length > 0 && (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-base text-stone-400" role="status">
              {shown.length} {shown.length === 1 ? "creator" : "creators"}
            </p>
            {(creators.length > 8 || filter) && (
              <input
                type="search"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                aria-label="Find a creator"
                placeholder="Find a creator…"
                className="input w-full sm:w-72"
              />
            )}
          </div>
          <div className="card-grid">
            {shown.map((c) => (
              <CreatorCard
                key={c.creator_id ?? c.platforms[0]?.source_id ?? c.name}
                creator={c}
                onRemoved={load}
              />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
