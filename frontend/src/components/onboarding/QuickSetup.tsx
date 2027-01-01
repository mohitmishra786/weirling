"use client";

import { useEffect, useState } from "react";
import { api, ApiError } from "../../lib/api";
import { StarterPackPicker, subscribePacks } from "../sources/StarterPackPicker";
import { OnboardingWizard } from "./OnboardingWizard";
import { ImportPanel } from "./ImportPanel";
import { detectedTimezone } from "./digestPrefs";

export function QuickSetup({onDone}: {onDone: () => void}) {
  const [advanced, setAdvanced] = useState(false);
  const [ready, setReady] = useState(false);
  const [existing, setExisting] = useState(0);
  const [url, setUrl] = useState("");
  const [packs, setPacks] = useState<string[]>([]);
  const [minutes, setMinutes] = useState(10);
  const [schedule, setSchedule] = useState("in_app_only");
  const [time, setTime] = useState("");
  const [zone] = useState(detectedTimezone);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.sources.list().then(rows => {
      if (active) setExisting(n => Math.max(n, rows.filter(row => row.is_active).length));
    }).catch(() => { if (active) setError("Could not check existing feeds. Refresh to retry."); });
    return () => { active = false; };
  }, []);

  async function next() {
    setBusy(true);
    setError("");
    try {
      if (!ready) {
        if (url.trim()) {
          await api.sources.add(url.trim());
          setExisting(n => n + 1);
          setUrl("");
        }
        if (packs.length) {
          const count = await subscribePacks(packs);
          if (!count && !existing && !url.trim()) {
            const active = (await api.sources.list()).filter(row => row.is_active).length;
            if (!active) throw new Error("No active feeds found. Choose another pack or add a feed");
            setExisting(active);
          } else {
            setExisting(n => n + count);
          }
          setPacks([]);
        }
        setReady(true);
        return;
      }
      await api.preferences.update({
        digest_minutes: minutes || null, digest_frequency: schedule, timezone: zone,
        ...(time && schedule !== "in_app_only" ? {digest_time_morning: time + ":00"} : {send_time_auto: true}),
      });
      try {
        await api.onboarding.complete({interest_text: "", sample_ratings: [], source_opml: null});
      } catch (err) {
        if (!(err instanceof ApiError && err.status === 409)) throw err;
      }
      await api.onboarding.startFirstDigest();
      onDone();
    } catch (err) {
      setError((err instanceof Error ? err.message : "Setup interrupted") + ". Retry to continue.");
    } finally { setBusy(false); }
  }

  if (advanced) return <OnboardingWizard onDone={onDone} />;
  return (
    <form className="mx-auto my-8 max-w-xl space-y-5" onSubmit={e => { e.preventDefault(); void next(); }}>
      <p className="text-sm">Welcome to Weirling · Step {ready ? 2 : 1} of 2</p>
      <h1 className="font-serif text-3xl">{ready ? "How much time do you have?" : "Bring one source"}</h1>
      <fieldset disabled={busy} className="min-w-0 space-y-5">
        {ready ? <>
          <p>Estimates cover full reads. Anything that doesn’t fit stays in your feed.</p>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Minutes per edition">
            {[5,10,20,45,0].map(n => <button key={n} type="button" onClick={() => setMinutes(n)}
              aria-pressed={minutes === n} className={minutes === n ? "btn-primary" : "btn-secondary"}>
              {n ? n + " min" : "Unlimited"}
            </button>)}
          </div>
          <label className="block">Delivery
            <select className="input mt-2 w-full" value={schedule} onChange={e => setSchedule(e.target.value)}>
              <option value="in_app_only">Read in the app</option>
              <option value="daily">Daily email</option>
              <option value="weekly">Weekly email</option>
            </select>
          </label>
          {schedule !== "in_app_only" && <>
            <label className="block">Optional delivery time ({zone})
              <input type="time" className="input mt-2" value={time} onChange={e => setTime(e.target.value)} />
            </label>
            <p className="text-sm">Leave blank to adapt to your reading habits. Verify your address before email delivery.</p>
          </>}
          <button type="button" className="underline" onClick={() => setReady(false)}>Back to sources</button>
        </> : <>
          {existing > 0 && <p role="status">You have sources ready. Continue with them or add more.</p>}
          <label className="block">Feed or website URL
            <input className="input mt-2 w-full" type="url" placeholder="https://example.org/feed.xml"
              value={url} onChange={e => setUrl(e.target.value)} />
          </label>
          <details><summary className="cursor-pointer py-3">Import OPML from another reader</summary>
            <ImportPanel onImported={feeds => setExisting(n => n + feeds)} />
          </details>
          <details><summary className="cursor-pointer py-3">Choose a starter pack</summary>
            <StarterPackPicker selected={packs} onChange={setPacks} />
          </details>
          <button type="button" className="underline" onClick={() => setAdvanced(true)}>Set up topics, newsletters and creators instead</button>
        </>}
        <div>
          <button className="btn-primary" disabled={!ready && !existing && !url.trim() && !packs.length}>
            {busy ? "Saving…" : ready ? "Build my edition" : "Continue"}
          </button>
        </div>
      </fieldset>
      {error && <p role="alert" className="text-red-700 dark:text-red-300">{error}</p>}
    </form>
  );
}
