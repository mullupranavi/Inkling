import { redirect } from "next/navigation";
import { ProfileEditor } from "@/components/ProfileEditor";
import { tryApi } from "@/lib/api";
import { getMe, tryAuth } from "@/lib/session";
import type { CompanySummary, Options } from "@/lib/types";

export const metadata = { title: "Set up your digest · Inkling" };

export default async function OnboardingPage() {
  const me = await getMe();
  if (!me) redirect("/login");
  const [options, companies] = await Promise.all([tryApi<Options>("/options", 0), tryAuth<CompanySummary[]>("/companies")]);
  if (!options) return <p className="sheet mt-10 max-w-xl p-6 font-serif text-lg">The server isn&apos;t reachable. Refresh in a moment.</p>;
  return (
    <div className="mx-auto max-w-2xl pt-10 sm:pt-14">
      <p className="font-serif text-xl text-ink-soft">Hi {me.name.split(" ")[0]}, four quick questions.</p>
      <section className="sheet mt-5 p-6 sm:p-9">
        <ProfileEditor me={me} options={options} companies={companies ?? []} mode="wizard" />
      </section>
    </div>
  );
}
