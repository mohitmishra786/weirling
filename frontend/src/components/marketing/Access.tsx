"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";

type Registration = Awaited<ReturnType<typeof api.auth.registration>>;

export function accessFor(state?: Registration | null) {
  // Still loading, and what search engines index: true on any instance.
  if (state === undefined) return { href: "/register", label: "Create account" };
  if (!state) return { href: "/register", label: "Check access" };
  if (state.demo_mode) return { href: "/login", label: "Try demo" };
  if (state.open) {
    if (state.first_account) return { href: "/register", label: "Set up Weirling" };
    return { href: "/register", label: state.hosted ? "Start free" : "Create account" };
  }
  if (state.full) return { href: "/waitlist", label: "Join the waiting list" };
  if (state.invite_required)
    return { href: state.hosted ? "/waitlist" : "/register", label: state.hosted ? "Request an invite" : "Use invite code" };
  return { href: "/login", label: "Sign in" };
}

// Coalesce simultaneous header, pricing and footer reads. Never cache access across visits.
let pending: Promise<Registration> | undefined;
export function useRegistration() {
  const [state, setState] = useState<Registration | null>();
  useEffect(() => {
    let active = true;
    pending ??= api.auth.registration().finally(() => { pending = undefined; });
    pending.then(value => { if (active) setState(value); }, () => { if (active) setState(null); });
    return () => { active = false; };
  }, []);
  return state;
}

export function AccessLink({ className }: { className?: string }) {
  const action = accessFor(useRegistration());
  return <a className={className} href={action.href}>{action.label}</a>;
}

export function InviteInstructions() {
  const state = useRegistration();
  if (!state) return <a href="/register">Check registration availability</a>;
  if (state.full) return (
    <>
      <p>Every place in the free beta is taken right now. <a className="underline" href="mailto:hello@weirling.com?subject=Weirling%20waiting%20list">Email hello@weirling.com</a> and we’ll write back when one opens.</p>
      <p className="mt-4"><a className="underline" href="/register">I have an invite code</a></p>
    </>
  );
  if (!state.invite_required || state.demo_mode) return <AccessLink />;
  return (
    <>
      {state.hosted ? (
        <p>Hosted access is by invitation. <a className="underline" href="mailto:hello@weirling.com?subject=Weirling%20beta%20invitation">Request a code by email</a> at hello@weirling.com. Please leave passwords and your subscriptions out of the message.</p>
      ) : <p>Ask the owner of this instance for a code.</p>}
      <p className="mt-4"><a className="underline" href="/register">I have an invite code</a></p>
    </>
  );
}

export function ReaderStudy() {
  const state = useRegistration();
  const [pack, setPack] = useState("");
  useEffect(() => {
    const code = new URLSearchParams(window.location.search).get("pack");
    if (code && /^pack-[1-5]$/.test(code)) queueMicrotask(() => setPack(code));
  }, []);
  if (!state?.hosted || state.demo_mode || !(state.open || state.invite_required)) return null;
  return <section className="mt-8">
    <h2>Help test a ten-minute edition</h2>
    <p>We’re looking for readers who use RSS or newsletters. Try two ways of choosing stories over two weeks, tell us what you missed and give a short daily rating. An optional walkthrough starts with your usual reader.</p>
    <p>Participation is voluntary. Request details before deciding. Please leave feed URLs and private messages out of the email.</p>
    <a href={`mailto:hello@weirling.com?subject=${encodeURIComponent("Reader study " + pack)}`}>Ask about the reader study</a>
  </section>;
}
