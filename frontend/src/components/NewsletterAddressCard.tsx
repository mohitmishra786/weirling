"use client";
import { useEffect, useState } from "react";
import { api } from "../lib/api";

const POLL_MS = 3000;
const GIVE_UP_MS = 90_000;

export function elapsedSeconds(sentAt: string, receivedAt: string): number {
  return Math.max(0, Math.round((Date.parse(receivedAt) - Date.parse(sentAt)) / 1000));
}

// The user's personal newsletter address (#151): copy it, set up forwarding,
// and send a test that confirms mail reaches Weirling end to end.
export function NewsletterAddressCard() {
  const [info, setInfo] = useState<{ address: string; inbound_configured: boolean; email_verified: boolean } | null>(null);
  const [copied, setCopied] = useState(false);
  const [test, setTest] = useState<"idle" | "sending" | "waiting" | "received" | "timeout" | "error">("idle");
  const [lastArrival, setLastArrival] = useState("");
  const [detail, setDetail] = useState("");

  useEffect(() => {
    let active = true;
    api.newsletter.address().then(async data => {
      if (!active) return;
      setInfo(data);
      if (data.email_verified && data.inbound_configured) {
        const last = await api.newsletter.testStatus();
        if (active && last?.received_at) setLastArrival(last.received_at);
      }
    }).catch(() => {});
    return () => { active = false; };
  }, []);

  if (!info) return null;

  const copy = async () => {
    await navigator.clipboard?.writeText(info.address).catch(() => {});
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const sendTest = async () => {
    setTest("sending");
    setDetail("");
    try {
      await api.newsletter.sendTest();
    } catch (e) {
      setTest("error");
      setDetail(e instanceof Error ? e.message : "Couldn't send the test.");
      return;
    }
    setTest("waiting");
    const started = Date.now();
    while (Date.now() - started < GIVE_UP_MS) {
      await new Promise((r) => setTimeout(r, POLL_MS));
      const s = await api.newsletter.testStatus().catch(() => null);
      if (s?.status === "received" && s.sent_at && s.received_at) {
        setLastArrival(s.received_at);
        setTest("received");
        setDetail(`Arrived in ${elapsedSeconds(s.sent_at, s.received_at)} s.`);
        return;
      }
    }
    setTest("timeout");
  };

  return (
    <div className="rounded-lg border border-stone-200 p-4 text-sm dark:border-white/10">
      <p className="font-medium">Your newsletter address</p>
      <div className="mt-2 flex items-center gap-2">
        <code className="flex-1 truncate rounded bg-stone-100 px-2 py-1 dark:bg-stone-800">{info.address}</code>
        <button type="button" onClick={copy} className="rounded border border-stone-300 px-2 py-1 dark:border-white/20">
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <p className="mt-2 text-stone-500 dark:text-stone-400">
        Subscribe new newsletters with this address, or forward the ones you already get.
      </p>
      <details className="mt-2 text-stone-500 dark:text-stone-400">
        <summary>Forward automatically from Gmail or Outlook</summary>
        <ul className="mt-1 list-disc space-y-1 pl-5">
          <li>
            Gmail: Settings → Forwarding and POP/IMAP → Add a forwarding address, then confirm the destination. Create a
            filter for just one newsletter sender with &ldquo;Forward it to&rdquo; this address.
          </li>
          <li>
            Outlook: Settings → Mail → Rules → Add new rule, condition &ldquo;From&rdquo; the
            newsletter senders, action &ldquo;Forward to&rdquo; this address.
          </li>
        </ul>
      </details>
      {lastArrival && test === "idle" && <p className="mt-3">Last test received {new Date(lastArrival).toLocaleString()}</p>}
      {!info.email_verified && (
        <p className="mt-2 text-amber-700 dark:text-amber-300">Confirm your email before forwarding newsletters. Messages sent before confirmation are discarded.</p>
      )}
      {info.inbound_configured ? (
        <div className="mt-3 flex items-center gap-2">
          <button
            type="button"
            disabled={!info.email_verified || test === "sending" || test === "waiting"}
            onClick={sendTest}
            className="rounded border border-stone-300 px-3 py-1 disabled:opacity-50 dark:border-white/20"
          >
            Send a test
          </button>
          <span role="status" className="text-stone-500 dark:text-stone-400">
            {test === "sending" && "Sending…"}
            {test === "waiting" && "Waiting for it to arrive…"}
            {test === "received" && `Received. Your address works. ${detail}`}
            {test === "timeout" && "Not received yet. Check the instance's inbound mail setup."}
            {test === "error" && detail}
          </span>
        </div>
      ) : (
        <p className="mt-3 text-stone-500 dark:text-stone-400">
          Inbound newsletters aren&apos;t set up on this instance yet (NEWSLETTER_DOMAIN and an
          inbound provider; see the deployment docs).
        </p>
      )}
    </div>
  );
}
