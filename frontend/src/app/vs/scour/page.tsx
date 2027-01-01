import { ComparisonPage, WEIRLING_PRICING } from "../../../components/marketing/ComparisonPage";

export const metadata = {
  title: "Scour and Weirling compared",
  description: "Compare a discovery feed based on interests with a timed digest built from subscriptions.",
  alternates: { canonical: "/vs/scour" },
};

export default function Scour() {
  return <ComparisonPage data={{
    competitor: "Scour",
    intro: "Scour searches for articles that match interests you describe. Weirling starts with the sources you follow and helps you decide what fits today.",
    rows: [
      {dimension: "Start", competitor: "Describe your interests and pick sources", weirling: "Paste a feed, import OPML or choose a starter pack"},
      {dimension: "Read", competitor: "Personalized feed, weekly email or RSS output", weirling: "Estimated full-read budget, web reader and optional email"},
      {dimension: "Pricing", competitor: "Free or Premium at $12/month or $100/year", weirling: WEIRLING_PRICING},
    ],
    differsBecause: ["Group repeat coverage, then see which longer stories were left out.", "Choose a daily or weekly email, or stay in the app."],
    fairnote: "Scour is a good fit for topic discovery or reading the results in an existing RSS app. Premium adds scheduling controls.",
    checked: "December 31, 2026",
    sources: [{ label: "Scour features and pricing", url: "https://scour.ing/" }],
  }} />;
}
