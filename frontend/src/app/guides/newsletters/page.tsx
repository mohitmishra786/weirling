import Image from "next/image";
import { MarketingShell } from "../../../components/marketing/MarketingShell";

export const metadata = {
  title: "Forward a newsletter to Weirling from Gmail or Outlook",
  description: "Check inbound mail, test a personal newsletter address and forward just one sender.",
  alternates: { canonical: "/guides/newsletters" },
};

export default function NewsletterGuide() {
  return <MarketingShell><article className="prose-reader">
    <h1>Try forwarding one newsletter</h1>
    <p>Choose an issue you’re allowed to forward. Keep private correspondence and paid content out of the test. Your newsletter address belongs to you. Keep it out of screenshots and public lists.</p>
    <h2>1. Test the destination</h2>
    <p>Verify your account email first. Open <a href="/preferences">Preferences</a> and find Newsletters. If inbound mail is unavailable, stop here and check with your instance owner. Otherwise choose “Send a test”. Wait for “Received” before copying the address.</p>
    <Image className="my-4 rounded-xl" src="/guide-newsletters.png" width={542} height={210} alt="Example newsletter address with the successful test result in Preferences" />
    <p className="text-sm">Illustration with a simulated delivery. Your own test must arrive before you enable forwarding.</p>
    <h2>2. Forward one issue manually</h2>
    <p>Look for it in <a href="/feed">Feed</a>. Check the sender, text and links. A successful address test checks delivery to Weirling. Forwarding and the publisher’s format can still affect the actual issue.</p>
    <h2>3. Limit automation to one sender</h2>
    <p><strong>Gmail on the web.</strong> In Settings, open all settings and find Forwarding. Add the address and complete Google’s confirmation if you can retrieve it. Keep global forwarding off. Create a filter matching the exact sender and choose “Forward it to”. If confirmation is unavailable, continue manually.</p>
    <p><strong>Outlook on the web.</strong> Under Settings → Mail → Rules, add a rule with a From condition for the sender and a Forward to action for your address. Work accounts may block external forwarding. Respect your organization’s policy.</p>
    <h2>Check or stop</h2>
    <p>Compare the next issue with your inbox. If it is missing, check verification, the destination and the sender filter. Allow one minute between tests. Delete the filter or disable the rule to stop. Changing digest delivery alone won’t stop incoming mail.</p>
    <p><a href="https://support.google.com/mail/answer/10957">Gmail forwarding help</a> · <a href="https://support.microsoft.com/en-us/outlook/mail/manage-email-messages-by-using-rules-in-outlook">Outlook rules</a> · <a href="/sample">Try a sample edition</a></p>
  </article></MarketingShell>;
}
