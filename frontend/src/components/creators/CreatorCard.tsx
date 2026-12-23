"use client";
import { useState } from "react";
import Link from "next/link";
import type { FollowedCreator } from "../../lib/types";
import { api } from "../../lib/api";

const dayFormat = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short" });

interface CreatorCardProps {
  creator: FollowedCreator;
  onRemoved: (id: string) => void;
}

export function CreatorCard({ creator, onRemoved }: CreatorCardProps) {
  const [error, setError] = useState("");
  const id = creator.creator_id;

  const remove = async () => {
    if (!id || !confirm(`Remove ${creator.name}?`)) return;
    try {
      await api.creators.delete(id);
      onRemoved(id);
    } catch (err: unknown) {
      setError(err instanceof Error && err.message ? err.message : "Couldn't remove this creator. Try again.");
    }
  };

  return (
    <article className="card min-w-0 p-4 sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <h2 className="min-w-0 !font-serif text-xl font-semibold not-italic leading-snug [overflow-wrap:anywhere]">
          {creator.name}
        </h2>
        {id && (
          <button type="button" onClick={remove} className="-mr-2 -mt-2 min-h-11 px-2 text-sm text-stone-400 hover:text-rose-300">
            Remove
          </button>
        )}
      </div>
      <ul className="mt-2 flex flex-wrap gap-2" aria-label={`Where ${creator.name} publishes`}>
        {creator.platforms.map((p) => (
          <li key={`${p.platform}-${p.url}`}>
            <a
              href={p.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-9 items-center rounded-full border border-white/15 px-3 text-sm text-stone-300 hover:border-white/30 hover:text-white"
            >
              {p.display_label}
            </a>
          </li>
        ))}
      </ul>
      {creator.latest.length > 0 ? (
        <ul className="mt-3 divide-y divide-white/10 border-t border-white/10" aria-label="Latest posts">
          {creator.latest.map((post) => (
            <li key={post.id}>
              <Link
                href={`/read/${post.id}`}
                className="flex min-h-12 items-baseline justify-between gap-4 py-3 text-base leading-snug text-stone-200 hover:text-prism-200"
              >
                <span className="min-w-0 [overflow-wrap:anywhere]">{post.title}</span>
                {post.published_at && (
                  <time dateTime={post.published_at} className="shrink-0 text-sm tabular-nums text-stone-400">
                    {dayFormat.format(new Date(post.published_at))}
                  </time>
                )}
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 border-t border-white/10 pt-3 text-sm text-stone-400">
          {id ? "No posts yet. New ones are checked every hour." : "No posts yet."}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-2 text-sm text-rose-300">
          {error}
        </p>
      )}
    </article>
  );
}
