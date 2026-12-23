"use client";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import type { PlatformCapabilities } from "../../lib/types";

interface AddCreatorFormProps {
  onAdded: () => void;
}

export function AddCreatorForm({ onAdded }: AddCreatorFormProps) {
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [warning, setWarning] = useState("");
  const [capabilities, setCapabilities] = useState<PlatformCapabilities | null>(null);

  useEffect(() => {
    api.creators.capabilities().then(setCapabilities).catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setWarning("");
    try {
      const result = await api.creators.add(input.trim());
      if (result.warning) setWarning(result.warning);
      onAdded();
      setInput("");
    } catch (err: unknown) {
      setError(err instanceof Error && err.message ? err.message : "Couldn't add this creator. Try again.");
    } finally {
      setLoading(false);
    }
  };

  const labels = (tier: string) =>
    Object.values(capabilities ?? {})
      .filter((c) => c.tracking_tier === tier)
      .map((c) => c.display_label)
      .join(", ");
  const works = labels("fully_tracked");
  const bridged = labels("best_effort");
  const closed = labels("unsupported");

  return (
    <form onSubmit={handleSubmit} className="mb-8">
      <label htmlFor="creator-url" className="mb-1.5 block text-base font-medium">
        Add a creator
      </label>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          id="creator-url"
          type="text"
          inputMode="url"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Link to their blog, channel, podcast or profile…"
          required
          className="input min-h-11 flex-1"
        />
        <button type="submit" disabled={loading} className="btn-primary min-h-11 whitespace-nowrap px-6">
          {loading ? "Finding their feed…" : "Add"}
        </button>
      </div>

      {works && (
        <details className="mt-1 text-sm text-stone-400">
          <summary className="flex min-h-11 w-fit cursor-pointer items-center underline underline-offset-2">
            Which sites work?
          </summary>
          <p>Works with {works}.</p>
          {bridged && <p className="mt-1">Through a bridge that can stop working: {bridged}.</p>}
          {closed && (
            <p className="mt-1">
              {closed} don&apos;t let readers follow posts. Add the same person&apos;s blog, newsletter, YouTube,
              Bluesky or Mastodon instead.
            </p>
          )}
        </details>
      )}

      {error && (
        <p role="alert" className="mt-3 text-base text-rose-300">
          {error}
        </p>
      )}
      {warning && (
        <p role="status" className="mt-3 text-base text-amber-300">
          {warning}
        </p>
      )}
    </form>
  );
}
