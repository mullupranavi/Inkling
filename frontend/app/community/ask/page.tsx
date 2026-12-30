import Link from "next/link";
import { redirect } from "next/navigation";
import { AskFlow } from "@/components/AskFlow";
import { tryApi } from "@/lib/api";
import { getMe, tryAuth } from "@/lib/session";
import type { CompanySummary, Options } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: "Ask a question · Inkling" };

export default async function AskPage({ searchParams }: { searchParams: Promise<{ title?: string; company?: string }> }) {
  const me = await getMe();
  if (!me) redirect("/signup");
  if (!me.onboarded) redirect("/onboarding");
  const sp = await searchParams;
  const [options, companies] = await Promise.all([tryApi<Options>("/options", 0), tryAuth<CompanySummary[]>("/companies")]);

  return (
    <div className="mx-auto max-w-2xl pt-10 sm:pt-14">
      <Link href="/community" className="link-underline text-sm font-semibold">Back to Ask Community</Link>
      <h1 className="mt-4 text-[clamp(2.2rem,6vw,3.6rem)] font-extrabold leading-[0.95] tracking-[-0.035em]">Ask a question</h1>
      {!me.verified ? (
        <p className="sheet mt-6 p-6 font-serif text-lg leading-7">
          Only verified students and alumni can ask. Finish verification on <Link href="/me" className="link-underline font-display font-semibold">your profile</Link>.
        </p>
      ) : !options ? (
        <p className="sheet mt-6 p-6 font-serif text-lg">The server isn&apos;t reachable. Refresh in a moment.</p>
      ) : (
        <section className="sheet mt-6 p-6 sm:p-8">
          <AskFlow me={me} options={options} companies={(companies ?? []).sort((a, b) => a.name.localeCompare(b.name))}
            initial={{ title: sp.title?.slice(0, 200), company: sp.company ? Number(sp.company) : undefined }} />
        </section>
      )}
    </div>
  );
}
