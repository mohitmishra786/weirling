import type { Metadata } from "next";
import { ComparisonPage, WEIRLING_PRICING } from "../../../components/marketing/ComparisonPage";

export const metadata: Metadata = {
  title: "Weirling and NewsBlur daily briefings compared",
  description: "Compare NewsBlur’s Intelligence Trainer and Daily Briefing with Weirling’s timed editions, source grouping and per-story explanations.",
  alternates: { canonical: "/vs/newsblur" },
};

export default function VsNewsBlur() {
  return (
    <ComparisonPage
      data={{
        competitor: "NewsBlur",
        intro: "Both readers support self-hosting and use reading behavior. NewsBlur combines a trainable classifier with a customizable Daily Briefing. Weirling lets you set an estimated full-reading budget.",
        rows: [
          { dimension: "Personalization", competitor: "Train authors, titles and tags. Daily Briefing also considers engagement and how often you read each feed.", weirling: "Topic matches, explicit feedback and signals such as completion and active time" },
          { dimension: "Briefing", competitor: "Choose a style and sections, including infrequent publishers and clustered stories", weirling: "Set a time limit, inspect the reason behind a pick and recover longer reads" },
          { dimension: "Pricing", competitor: "Free reader and paid options including Archive at $99/year", weirling: WEIRLING_PRICING },
          { dimension: "Self-hosting", competitor: "Yes (open source, Docker)", weirling: "Yes (Docker Compose, MIT)" },
        ],
        differsBecause: [
          "Try five minutes and see which stories still fit.",
          "Expand the explanation to inspect the signals behind a specific ranking.",
        ],
        fairnote: "NewsBlur is a strong option for readers who want direct classifier controls and custom briefing sections.",
        checked: "December 31, 2026",
        sources: [
          { label: "NewsBlur Daily Briefing", url: "https://newsblur.com/features/daily-briefing" },
          { label: "NewsBlur pricing", url: "https://newsblur.com/pricing" },
        ],
      }}
    />
  );
}
