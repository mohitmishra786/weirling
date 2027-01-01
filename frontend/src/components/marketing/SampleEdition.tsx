"use client";

import { useRef, useState } from "react";

const stories = [
  {
    source: "Field Notes", minutes: 4, title: "The fastest query was the one we stopped running",
    brief: "A reading app replaced a request per article with one list of saved items. Bookmarks stopped flickering on slow connections.",
    why: "You follow database performance and saved a story from Field Notes.",
    body: "The list appeared before the answers arrived. For a moment a saved story looked unsaved. The team moved that lookup into the list request. Testing a save made during loading revealed a second bug. An older response could undo a newer choice.",
  },
  {
    source: "Small Systems", minutes: 3, title: "What a quiet feed can tell you",
    brief: "Comparing a publication’s silence with its usual schedule helped distinguish a broken feed from a quiet week.",
    why: "Small Systems is one of your favorite sources.",
    body: "A monthly publication can disappear for weeks. A daily one that falls silent for five days deserves a closer look. Showing the last successful check beside the latest post helped readers decide when to investigate.",
  },
  {
    source: "Interface Letters", minutes: 3, title: "Make the next step easy to find",
    brief: "A return link helped readers reopen an interrupted edition at the exact article they had left.",
    why: "You chose reading interfaces during setup.",
    body: "On a phone, pressing Back took readers to the top of a long list. Some gave up before they found their place. The return link now includes the title and position of the last story.",
  },
  {
    source: "Storage Weekly", minutes: 9, title: "How a large index moves without downtime",
    brief: "A migration diary covers the backfill and the checks that made the final switch safe.",
    why: "You follow database migrations.",
    body: "Old entries stayed stable but recent edits kept changing. The team replayed the changes against both copies in small batches. When the two agreed for a full traffic cycle they switched reads first.",
  },
  {
    source: "Packet Journal", minutes: 6, title: "Tracing a request across three services",
    brief: "A team tracks queue delays before tuning its database.",
    why: "You follow service reliability.",
    body: "Each individual service was quick. The wait between services was expensive. Timestamps for queue entry and worker start made the next experiment clear.",
  },
  {
    source: "Sunday Workshop", minutes: 8, title: "A field guide to offline reading",
    brief: "What to keep on the device when a good connection is the exception.",
    why: "You chose reading interfaces during setup.",
    body: "A list of titles took seconds to refresh. The full articles had to be there before the train reached the tunnel. The reader now tells you which stories are ready offline.",
  },
];

export function samplePicks(budget: number) {
  let remaining = budget;
  return stories.filter(story => {
    if (story.minutes > remaining) return false;
    remaining -= story.minutes;
    return true;
  });
}

type Story = typeof stories[number];
type View = "Edition" | "Email" | "Saved";
const control = "min-h-11 rounded-md px-3 text-sm font-semibold hover:underline focus-visible:outline-2";
const selected = "bg-[#20251f] text-white";

export function SampleEdition() {
  const [budget, setBudget] = useState(10);
  const [view, setView] = useState<View>("Edition");
  const [saved, setSaved] = useState<Story[]>([]);
  const [finished, setFinished] = useState<Story[]>([]);
  const [useful, setUseful] = useState<Story[]>([]);
  const [active, setActive] = useState<Story>();
  const panel = useRef<HTMLDialogElement>(null);
  const picks = samplePicks(budget);
  const minutes = picks.reduce((sum, s) => sum + s.minutes, 0);
  const completed = picks.filter(s => finished.includes(s)).length;
  const omitted = stories.filter(s => !picks.includes(s));
  const displayed = view === "Saved" ? saved : picks;
  const mail = view === "Email";
  const save = (s: Story) => (
    <button type="button" className={control} aria-pressed={saved.includes(s)}
      onClick={() => setSaved(list => list.includes(s) ? list.filter(x => x !== s) : [...list, s])}>
      {saved.includes(s) ? "✓ Saved" : "Save"}
    </button>
  );
  function open(s: Story) {
    setActive(s);
    panel.current?.showModal();
  }

  return (
    <section aria-label="Interactive sample edition" className="mx-auto max-w-5xl rounded-xl bg-[#fcfaf5] p-4 text-[#22251e] sm:p-8 [color-scheme:light] [&_h2]:text-[#22251e] [&_h3]:text-[#22251e]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#99988b] pb-3">
        <span className="font-mono text-xs uppercase tracking-widest text-[#91401e]">Fictional sample</span>
        <div role="group" aria-label="Sample views">
          {(["Edition", "Email", "Saved"] as const).map(v =>
            <button key={v} type="button" aria-pressed={view === v} className={control + (view === v ? " " + selected : "")}
              onClick={() => setView(v)}>{v}{v === "Saved" ? " " + saved.length : ""}</button>)}
        </div>
      </div>
      <div className="my-5 flex flex-wrap items-center justify-between gap-3">
        <div aria-live="polite">
          <h2 className="font-serif text-3xl tracking-tight sm:text-4xl">{view === "Saved" ? "Saved for later" : "Your morning read"}</h2>
          {view !== "Saved" && <p className="text-sm text-[#656154]">{picks.length} {picks.length === 1 ? "story" : "stories"} · About {minutes} min to read in full</p>}
        </div>
        {view !== "Saved" && <div role="group" aria-label="Reading time" className="rounded-lg bg-[#efede5] p-1">
          {[5, 10, 20].map(t => <button type="button" key={t} aria-pressed={t === budget} onClick={() => setBudget(t)}
            className={control + (t === budget ? " " + selected : "")}>{t} min</button>)}
        </div>}
      </div>
      <div className={view === "Edition" ? "grid gap-7 md:grid-cols-[2fr_1fr]" : "mx-auto max-w-xl"}>
        <div className="border-t-2 border-[#22251e]">
          {mail && <p className="py-3 font-semibold">Weirling · {picks.length} picks for your {budget} minutes</p>}
          {!displayed.length && <p className="py-5">Save a story in Edition to keep it here during this visit.</p>}
          {displayed.map((s, i) => <article key={s.source} className="border-b border-[#d5d2c6] py-5">
            <div className="flex justify-between text-sm font-medium text-[#215544]">
              <span>{s.source}{s === stories[0] && " · 2 sources"}</span>
              <span>{finished.includes(s) && "✓ Finished · "}{s.minutes} min</span>
            </div>
            <h3 className={"mt-2 font-serif leading-tight tracking-tight " + (i === 0 && !mail ? "text-3xl sm:text-4xl" : "text-2xl")}>{s.title}</h3>
            {(!mail || i < 2) && <>
              <p className="my-3 text-base">{s.brief}</p>
              <p className="border-l-2 border-[#98421d] pl-3 text-sm"><strong>Why this?</strong> {s.why}</p>
            </>}
            <div className="mt-3 flex gap-2">
              <button className={control + " " + selected} onClick={() => open(s)}>{mail ? "Read in Weirling" : "Read"} →</button>
              {save(s)}
            </div>
          </article>)}
          {view !== "Edition" && <button className={control} onClick={() => setView("Edition")}>Back to edition</button>}
        </div>
        {view === "Edition" && <aside className="self-start rounded-lg bg-[#f0ede3] p-5">
          <p className="font-serif text-2xl" role="status">{completed === picks.length ? "You’re caught up." : completed + " of " + picks.length + " finished"}</p>
          <progress className="my-3 block h-2 w-full accent-[#215544]" aria-label="Stories finished" value={completed} max={picks.length} />
          <p className="text-sm">7 posts · 6 distinct stories<br/>1 feed needs attention</p>
          <details className="mt-3 text-sm">
            <summary className="cursor-pointer py-3 font-semibold text-[#91401e] underline">What did I miss?</summary>
            <p>Two posts covered the first story. Paper Trail timed out and is outside this count.</p>
            <h3 className="mt-5 font-semibold">Outside your time budget</h3>
            {omitted.map(s => <div className="mt-3 border-t border-[#d5d2c6] pt-3" key={s.source}>
              <button className="min-h-11 text-left underline" onClick={() => open(s)}>{s.title} · {s.minutes} min</button>
              {save(s)}
            </div>)}
          </details>
        </aside>}
      </div>
      <p className="mt-4 text-xs text-[#656154]">Fictional stories and reading history. Nothing here affects your account. Reload to reset.</p>
      <dialog ref={panel} aria-labelledby="sample-title" className="fixed inset-0 m-auto max-h-[90dvh] w-[min(92vw,38rem)] overflow-auto rounded-xl bg-[#fcfaf5] p-6 text-[#22251e] backdrop:bg-black/60">
        {active && <>
          <form method="dialog" className="text-right"><button className={control}>Close ×</button></form>
          <p className="mb-2 text-sm">{active.source} · Sample excerpt</p>
          <h3 className="font-serif text-3xl" id="sample-title">{active.title}</h3>
          <p className="my-5 font-serif text-xl leading-relaxed">{active.body}</p>
          <button className={control + " " + selected} onClick={() => {
            setFinished(list => list.includes(active) ? list : [...list, active]);
            panel.current?.close();
          }}>Finish &amp; return</button>
          <button className={control} aria-pressed={useful.includes(active)} onClick={() =>
            setUseful(list => list.includes(active) ? list.filter(x => x !== active) : [...list, active])
          }>{useful.includes(active) ? "✓ Useful" : "Useful"}</button>
        </>}
      </dialog>
    </section>
  );
}
