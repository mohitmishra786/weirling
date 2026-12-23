"use client";
import { useEffect } from "react";
import { useReportWebVitals } from "next/web-vitals";
import { PageSpeed, pageRoute } from "../lib/pageSpeed";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const ENDPOINT = `${API_BASE}/api/v1/metrics/page-speed`;

const speed = new PageSpeed();
// Stable reference: the hook would report everything again for a new one.
const record = (metric: { name: string; value: number }) => speed.record(metric.name, metric.value);

/** Reports how fast the page loaded and responded. Renders nothing. */
export function PageSpeedReporter() {
  useReportWebVitals(record);

  useEffect(() => {
    // Timings describe the page that was opened, not where the reader went next.
    const route = pageRoute(window.location.pathname);
    const device = window.matchMedia("(max-width: 1023px)").matches ? "phone" : "desktop";
    let apiSent = false;
    const send = () => {
      if (document.visibilityState !== "hidden") return;
      const calls = apiSent
        ? []
        : performance
            .getEntriesByType("resource")
            .filter((entry) => entry.name.startsWith(`${API_BASE}/api/`) && entry.name !== ENDPOINT)
            .map((entry) => entry.duration);
      apiSent ||= calls.length > 0;
      const measurements = speed.take(calls);
      if (measurements.length === 0) return;
      navigator.sendBeacon?.(ENDPOINT, JSON.stringify({ route, device, measurements }));
    };
    // On window, so the final values, reported by listeners on document during
    // this same event, are in. Sending later could lose them: a closing page
    // runs no more timers.
    window.addEventListener("visibilitychange", send);
    return () => window.removeEventListener("visibilitychange", send);
  }, []);

  return null;
}
