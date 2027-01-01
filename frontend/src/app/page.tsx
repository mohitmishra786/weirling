"use client";
import { accessFor, useRegistration } from "../components/marketing/Access";
import { useEffect, useState } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import dynamic from "next/dynamic";
import { hasSession } from "../lib/api";
import { Logo } from "../components/ui/Logo";

const SampleEdition = dynamic(() => import("../components/marketing/SampleEdition").then(mod => mod.SampleEdition));

export default function RootPage() {
  const router = useRouter();
  const state = useRegistration();
  const access = accessFor(state);
  useEffect(() => {
    let current = true;
    hasSession().then(signedIn => { if (current && signedIn) router.replace("/digest"); });
    return () => { current = false; };
  }, [router]);

  return <main className="min-h-screen bg-black text-white">
    <div className="landing-intro">
      <header className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4 px-5 py-5">
        <Logo />
        <nav className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm sm:gap-5">
          <a href="/how-it-works">How it works</a>
          <a href="/vs">Compare</a>
          <a className="hidden sm:inline" href={SELF_HOST_URL}>Self-host</a>
          <a href="/login">Sign in</a>
        </nav>
      </header>
      <div className="mx-auto max-w-5xl px-5 pb-10 pt-6 sm:py-14">
        <h1 className="font-playfair text-5xl italic tracking-tight sm:text-7xl">Your feeds, in ten minutes.</h1>
        <p className="my-5 max-w-2xl text-lg text-stone-200">An RSS reader that turns the blogs, Substacks, YouTube channels and papers you follow into one short daily digest. You choose how long to read. It explains each pick and keeps the rest in your feed.</p>
        <div className="flex flex-col items-start gap-5 sm:flex-row sm:items-center">
          <a href={access.href} className="rounded-full bg-[#b45309] px-5 py-3 font-medium">{access.label}</a>
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
            <a href="#sample" className="underline">Try a sample edition</a>
            {state?.hosted && (state.invite_required || state.full) && <a href="/register" className="underline">I have a code</a>}
          </div>
        </div>
        {state?.hosted && state.open && <p className="mt-4 text-sm text-stone-300">Free while in beta. No card, no invite code.</p>}
      </div>
    </div>
    <div id="sample" className="mx-auto max-w-5xl px-3"><SampleEdition /></div>
    <LandingSections />
  </main>;
}

const SELF_HOST_URL = "https://mohitmishra786.github.io/weirling/DEPLOYMENT/";

// Below the hero (#146): who it's for, a real digest, what it costs, the
// honest limits and common questions. Copy avoids the PRODUCT_STRATEGY "claims to avoid": no
// proven-better claims, no "every platform", no paywall bypass.
function LandingSections() {
  const state = useRegistration();
  const access = accessFor(state);
  const steps = [
    {
      title: "Bring everything you follow",
      body: "Import your feeds and add the writers you follow on Substack, YouTube, Medium, Bluesky, Mastodon and GitHub.",
    },
    {
      title: "It reads all of it",
      body: "Overnight, Weirling fetches and de-duplicates it, groups stories that several sources cover into one card, and summarizes what's worth your time.",
    },
    {
      title: "You get one short digest",
      body: "Each morning: the few items you're most likely to finish, ranked by how you actually read, with a plain reason for every pick.",
    },
  ];
  return (
    <div className="bg-black text-white">
      <section className="mx-auto max-w-5xl px-6 py-24" aria-labelledby="how-heading">
        <p className="text-xs font-semibold uppercase tracking-widest text-[#f08a24]">
          For people drowning in newsletters and feeds
        </p>
        <h2 id="how-heading" className="mt-3 font-playfair text-4xl italic sm:text-5xl">
          Read less. Keep what matters.
        </h2>
        <ol className="mt-12 grid gap-8 sm:grid-cols-3">
          {steps.map((step, i) => (
            <li key={step.title} className="rounded-2xl border border-white/10 bg-white/[0.03] p-6">
              <span className="font-playfair text-3xl italic text-[#f08a24]">{i + 1}</span>
              <h3 className="mt-3 text-lg font-semibold">{step.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-white/70">{step.body}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="mx-auto max-w-5xl px-6 pb-24" aria-labelledby="video-heading">
        <h2 id="video-heading" className="font-playfair text-4xl italic sm:text-5xl">
          See it in 40 seconds
        </h2>
        <DemoVideo />
      </section>

      <section className="mx-auto max-w-5xl px-6 pb-24" aria-labelledby="example-heading">
        <h2 id="example-heading" className="font-playfair text-4xl italic sm:text-5xl">
          A real digest, with its reasons
        </h2>
        <p className="mt-4 max-w-2xl text-white/70">
          From the demo account: ranked items with summaries, and the &ldquo;Why this?&rdquo;
          panel showing which signals put each one there. It learns from what you open,
          finish, skip and rate. You can see and edit what it has learned.
        </p>
        <div className="mt-10 grid gap-6 md:grid-cols-2 [&>*]:min-w-0">
          <Image
            src="/landing/example-digest.png"
            alt="A Weirling digest: ranked articles with AI summaries and scores"
            width={1280}
            height={800}
            sizes="(min-width: 768px) 488px, 92vw"
            className="h-auto w-full rounded-2xl border border-white/10"
          />
          <Image
            src="/landing/example-why.png"
            alt="The Why this? panel: the share of each reading signal behind an item's rank"
            width={1280}
            height={800}
            sizes="(min-width: 768px) 488px, 92vw"
            className="h-auto w-full rounded-2xl border border-white/10"
          />
        </div>
      </section>

      <section id="pricing" className="mx-auto max-w-5xl px-6 pb-24" aria-labelledby="pricing-heading">
        <h2 id="pricing-heading" className="font-playfair text-4xl italic sm:text-5xl">
          Free while in beta
        </h2>
        <p className="mt-4 max-w-2xl text-white/70">
          Everything on weirling.com is included and no card is needed. Paid plans may come later.
          We&apos;ll email you before anything changes, and you can export your data at any time.
        </p>
        <div className="mt-10 grid gap-6 md:grid-cols-2">
          {/* The limits are HOSTED_PLAN_QUOTAS in compose.vps.yml. */}
          <PlanCard
            name="weirling.com"
            price="Free"
            note="While in beta"
            points={[
              "Up to 300 feeds and 50 creators",
              "60 AI summaries a day",
              "Daily, twice-daily or weekly digest",
              "Nothing to install",
            ]}
            highlight
          />
          <PlanCard
            name="Self-hosted"
            price="Free"
            note="MIT licensed, on your server"
            points={["Every feature, no limits", "Your own LLM key, or local models", "One Docker Compose file"]}
            href={SELF_HOST_URL}
            cta="Self-host it"
          />
        </div>
      </section>

      <section className="mx-auto max-w-5xl px-6 pb-24" aria-labelledby="honest-heading">
        <h2 id="honest-heading" className="font-playfair text-3xl italic">
          What it won&apos;t do
        </h2>
        <ul className="mt-6 grid gap-4 text-sm text-white/70 md:grid-cols-3">
          <li className="rounded-2xl border border-white/10 p-5">
            X, LinkedIn and Reddit have no public feeds, so they aren&apos;t supported. We say so
            instead of failing quietly.
          </li>
          <li className="rounded-2xl border border-white/10 p-5">
            No paywall tricks. You get the feed text, a summary and a link to the original.
          </li>
          <li className="rounded-2xl border border-white/10 p-5">
            No ads or sale of your reading data. See our privacy notice for performance monitoring.
          </li>
        </ul>
        <div className="mt-12 flex flex-wrap items-center gap-6">
          <a
            href={access.href}
            className="bg-[#b45309] hover:bg-[#9a4207] text-white text-sm font-medium px-7 py-3 rounded-full"
          >
            {access.label}
          </a>
          <a href={SELF_HOST_URL} className="text-sm text-white/80 underline-offset-4 hover:underline">
            Self-host instead
          </a>
        </div>
      </section>

      <section className="mx-auto max-w-5xl px-6 pb-24" aria-labelledby="questions-heading">
        <h2 id="questions-heading" className="font-playfair text-4xl italic sm:text-5xl">
          Questions
        </h2>
        <dl className="mt-8 grid gap-8 md:grid-cols-2">
          <div>
            <dt className="font-semibold">Do I need to know what RSS is?</dt>
            <dd className="mt-2 text-sm leading-relaxed text-white/70">
              No. Type what you&apos;re interested in and pick from ready-made lists of sources, or paste the
              address of a site you like. Weirling finds its feed.
            </dd>
          </div>
          <div>
            <dt className="font-semibold">I already use Feedly or another reader. Can I switch?</dt>
            <dd className="mt-2 text-sm leading-relaxed text-white/70">
              Yes. Export your list as an OPML file and import it. The{" "}
              <a className="underline" href="/guides/feedly">Feedly guide</a> shows each step, and{" "}
              <a className="underline" href="/vs">the comparisons</a> cover six other readers.
            </dd>
          </div>
          <div>
            <dt className="font-semibold">What about newsletters?</dt>
            <dd className="mt-2 text-sm leading-relaxed text-white/70">
              Substack and other newsletters that publish a feed work like any source.{" "}
              {state?.newsletter_configured ? (
                <>For the rest, <a className="underline" href="/guides/newsletters">forward them by email</a>.</>
              ) : (
                "Forwarding newsletters by email isn't available on weirling.com yet."
              )}
            </dd>
          </div>
          <div>
            <dt className="font-semibold">How does it decide what I see?</dt>
            <dd className="mt-2 text-sm leading-relaxed text-white/70">
              It starts from the topics you choose, then learns from what you open, finish and rate.{" "}
              <a className="underline" href="/how-it-works">How the ranking works</a>.
            </dd>
          </div>
        </dl>
      </section>

      <footer className="border-t border-white/10">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4 px-6 py-8 text-sm text-white/60">
          <Logo />
          <nav aria-label="Footer" className="flex flex-wrap gap-x-3 gap-y-1">
            {[
              ["/how-it-works", "How it works"],
              ["/vs", "Compare"],
              ["/guides/feedly", "Move from Feedly"],
              ["/privacy", "Privacy"],
              ["/terms", "Terms"],
              ["https://github.com/mohitmishra786/weirling", "GitHub"],
            ].map(([href, label]) => (
              <a key={href} href={href} className="inline-block px-2 py-2 hover:text-white">
                {label}
              </a>
            ))}
          </nav>
        </div>
      </footer>
    </div>
  );
}

// #213: the product in use, narrated, captions burned in (works muted). The
// poster is a lazy image and the video loads only on click, so the section
// costs nothing on page load.
function DemoVideo() {
  const [playing, setPlaying] = useState(false);
  if (playing) {
    return (
      <video
        className="mt-8 w-full rounded-2xl border border-white/10"
        controls
        autoPlay
        playsInline
        width={1920}
        height={1080}
        src="/landing/weirling-demo.mp4"
      >
        A 40-second tour of Weirling: the digest, the reasons behind each pick, and what it learns.
      </video>
    );
  }
  return (
    <button
      type="button"
      onClick={() => setPlaying(true)}
      className="group relative mt-8 block w-full overflow-hidden rounded-2xl border border-white/10"
      aria-label="Play the 40-second Weirling tour"
    >
      <Image
        src="/landing/weirling-demo.jpg"
        alt=""
        width={1280}
        height={720}
        sizes="(min-width: 1024px) 976px, 100vw"
        className="w-full"
      />
      <span className="absolute inset-0 flex items-center justify-center">
        <span className="flex h-20 w-20 items-center justify-center rounded-full bg-[#b45309] shadow-lg shadow-black/40 transition-transform group-hover:scale-105">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="#fff" aria-hidden="true">
            <path d="M8 5v14l11-7z" />
          </svg>
        </span>
      </span>
    </button>
  );
}

function PlanCard({
  name,
  price,
  note,
  points,
  highlight = false,
  href,
  cta,
}: {
  name: string;
  price: string;
  note: string;
  points: string[];
  highlight?: boolean;
  href?: string;
  cta?: string;
}) {
  const access = accessFor(useRegistration());
  return (
    <div
      className={`flex flex-col rounded-2xl border p-6 ${
        highlight ? "border-[#b45309] bg-[#b45309]/10" : "border-white/10 bg-white/[0.03]"
      }`}
    >
      <h3 className="text-lg font-semibold">{name}</h3>
      <p className="mt-3">
        <span className="font-playfair text-4xl italic">{price}</span>
      </p>
      <p className="text-sm text-white/60">{note}</p>
      <ul className="mt-5 flex-1 space-y-2 text-sm text-white/80">
        {points.map((pt) => (
          <li key={pt}>{pt}</li>
        ))}
      </ul>
      <a
        href={href ?? access.href}
        className={`mt-6 rounded-full px-5 py-2.5 text-center text-sm font-medium ${
          highlight ? "bg-[#b45309] text-white hover:bg-[#9a4207]" : "bg-white text-black hover:bg-white/90"
        }`}
      >
        {cta ?? access.label}
      </a>
    </div>
  );
}
