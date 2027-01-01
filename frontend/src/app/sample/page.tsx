import { AccessLink } from "../../components/marketing/Access";
import { SampleEdition } from "../../components/marketing/SampleEdition";
import { Logo } from "../../components/ui/Logo";

export const metadata = {
  title: "Try a sample RSS digest",
  description: "Choose a reading budget, try the reader and see which stories were left out. No account required.",
  alternates: { canonical: "/sample" },
};

export default function SamplePage() {
  return <main className="min-h-screen bg-black px-3 pb-12 text-white">
    <header className="mx-auto flex max-w-5xl items-center justify-between py-5">
      <Logo /><AccessLink className="rounded-full bg-white px-5 py-3 text-sm font-semibold text-black" />
    </header>
    <h1 className="sr-only">Try a sample edition</h1>
    <SampleEdition />
  </main>;
}
