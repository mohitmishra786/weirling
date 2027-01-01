import Image from "next/image";
import { MarketingShell } from "../../../components/marketing/MarketingShell";
import { AccessLink } from "../../../components/marketing/Access";

export const metadata = {
  title: "Move your Feedly subscriptions to Weirling with OPML",
  description: "Find the Feedly web export, import your public feeds and check which subscriptions arrived.",
  alternates: { canonical: "/guides/feedly" },
};

export default function FeedlyGuide() {
  return <MarketingShell><article className="prose-reader">
    <h1>Bring your Feedly subscriptions</h1>
    <p>Keep Feedly open until you’ve checked your first edition. An OPML file is a list of feeds. It can contain sensitive addresses, so keep it private.</p>
    <h2>1. Export on the web</h2>
    <p>Sign in to Feedly on a computer. Open the <a href="https://feedly.com/i/opml">OPML export page</a> and download your file. Feedly exports public feeds. AI Feeds, Reddit feeds, Boards and Read Later articles stay behind.</p>
    <h2>2. Choose the file during setup</h2>
    <p>Open <a href="/digest">Digest</a> in your new Weirling account. Choose “Import OPML from another reader”. Select your .opml or .xml file and wait for the result. Large imports show progress. HTML and CSV are for saved articles.</p>
    <Image className="my-4 rounded-xl" src="/guide-feedly.png" width={576} height={407} alt="Setup with the OPML file chooser expanded" />
    <h2>3. Check what arrived</h2>
    <p>Compare the result with <a href="/sources">Sources</a>. Existing subscriptions can reduce the number added. If a feed is missing, paste its public feed URL individually. When a publisher changes feeds, check the source for errors before retrying.</p>
    <p>Choose ten minutes and open your first edition. Try <a href="/feed">Feed</a> for longer stories or quiet sources before assuming an import failed.</p>
    <p><AccessLink /> · <a href="/sample">Try a sample</a> · <a href="/vs/feedly">Compare readers</a></p>
    <p><a href="https://docs.feedly.com/docs/import-and-export-sources-with-opml">Feedly’s export guide</a> · Checked 31 December 2026</p>
  </article></MarketingShell>;
}
