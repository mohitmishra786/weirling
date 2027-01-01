import { MarketingShell } from "../../components/marketing/MarketingShell";

export const metadata = {
  title: "Compare RSS readers and newsletter digests",
  description: "Pick a reader by how you find stories, how much time you have and where you read.",
  alternates: { canonical: "/vs" },
};

const choices = [
  ["Feedly", "Track topics or prioritize the subscriptions you already have"],
  ["Inoreader", "Set up rules and filters or learn from reading habits"],
  ["NewsBlur", "Customize briefing sections or set a reading budget"],
  ["Folo", "Browse a timeline or choose a short edition"],
  ["Readless", "Compare newsletter summaries and delivery options"],
  ["Scour", "Discover new sources or finish a reading list"],
];

export default function Compare() {
  return <MarketingShell><article className="prose-reader">
    <h1>Which reader fits your routine?</h1>
    <p><a href="/sample">Try a ten-minute edition</a> with example stories before moving your subscriptions.</p>
    <ul className="my-6 divide-y divide-stone-300 dark:divide-stone-700">
      {choices.map(([name, task]) => <li key={name}>
        <a className="block py-4" href={`/vs/${name.toLowerCase()}`}>
          <strong>Weirling vs {name} →</strong><br />{task}
        </a>
      </li>)}
    </ul>
    <h2>Bring a few sources first</h2>
    <p><a href="/guides/feedly">Import an OPML file</a> or <a href="/guides/newsletters">test newsletter forwarding</a>.</p>
  </article></MarketingShell>;
}
