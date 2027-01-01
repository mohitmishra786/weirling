import { AccessLink } from "./Access";
import Link from "next/link";
import { Logo } from "../ui/Logo";

// Static, text-rich shell for the indexable marketing/comparison routes (audit
// 11-3). Server component (no "use client"), so it's SSG + crawlable.
export function MarketingShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-stone-50 text-stone-900 dark:bg-stone-950 dark:text-stone-100">
      <header className="border-b border-stone-200 dark:border-stone-800">
        <div className="mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-3 px-4 py-4">
          <Logo />
          <nav className="flex gap-4 text-sm text-stone-600 dark:text-stone-400">
            <Link href="/how-it-works" className="hover:text-prism-700 dark:hover:text-prism-200">
              How it works
            </Link>
            <AccessLink className="hover:text-prism-700 dark:hover:text-prism-200" />
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-12">{children}</main>
      <footer className="border-t border-stone-200 px-4 py-8 text-center text-sm text-stone-600 dark:border-stone-800 dark:text-stone-400">
        <p>
          <a href="/sample" className="underline">Try the sample</a> · <a href="/vs" className="underline">Compare readers</a> ·{" "}
          <a href="/guides/feedly" className="underline">Move from Feedly</a> ·{" "}
          <a
            href="https://github.com/mohitmishra786/weirling"
            className="underline hover:text-prism-700 dark:hover:text-prism-200"
          >
            Source on GitHub
          </a>
          {" · "}
          <a href="/privacy#cookies" className="underline hover:text-prism-700 dark:hover:text-prism-200">
            Privacy &amp; cookies
          </a>
          {" · "}
          <a href="/terms" className="underline hover:text-prism-700 dark:hover:text-prism-200">
            Terms
          </a>
          {" · "}
          <a href="/subprocessors" className="underline hover:text-prism-700 dark:hover:text-prism-200">
            Subprocessors
          </a>
        </p>
      </footer>
    </div>
  );
}
