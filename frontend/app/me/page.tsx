import Link from "next/link";
import { redirect } from "next/navigation";
import { logout } from "@/app/actions";
import { AlumniVerify, TelegramLink } from "@/components/AccountWidgets";
import { ProfileEditor } from "@/components/ProfileEditor";
import { tryApi } from "@/lib/api";
import { getMe, tryAuth } from "@/lib/session";
import type { CompanySummary, Options } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: "Your profile · Inkling" };

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border-t-2 border-ink/80 pt-5">
      <h2 className="mb-4 text-2xl font-extrabold tracking-[-0.02em]">{title}</h2>
      {children}
    </section>
  );
}

export default async function ProfilePage() {
  const me = await getMe();
  if (!me) redirect("/login");
  if (!me.onboarded) redirect("/onboarding");
  const [options, companies] = await Promise.all([tryApi<Options>("/options", 0), tryAuth<CompanySummary[]>("/companies")]);
  const isAlumni = me.profile?.type === "alumni";

  return (
    <div className="grid gap-10 pt-10 sm:pt-14 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)] lg:gap-14">
      <aside className="h-fit space-y-6 lg:sticky lg:top-6">
        <div className="sheet p-6">
          <p className="text-[2rem] font-extrabold leading-tight tracking-[-0.03em]">{me.name}</p>
          {me.badge && (
            <p className="mt-2 inline-flex items-center gap-2 rounded-full border-2 border-ink bg-paper px-3 py-1 font-bold">
              {me.badge}

            </p>
          )}
          {!!me.profile?.badges.length && (
            <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Badges earned">
              {me.profile.badges.map((b) => <li key={b} className="rounded-full bg-ink px-2.5 text-sm font-bold leading-6 text-white">{b}</li>)}
            </ul>
          )}
          <p className="mt-3 text-sm text-ink-soft">{me.college}. Your email is never shown to others.</p>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div className="rounded-[14px] border-2 border-ink bg-white p-4">
            <p className="text-[3.4rem] font-extrabold leading-none tabular-nums text-pulse" style={{ fontStretch: "75%" }}>{me.streak}</p>
            <p className="mt-1 font-bold">day streak</p>
            <p className="text-sm text-ink-soft">{me.streak ? "Open the digest daily to keep it." : "Open today's digest to start."}</p>
          </div>
          <div className="rounded-[14px] border-2 border-ink bg-white p-4">
            <p className="text-[3.4rem] font-extrabold leading-none tabular-nums" style={{ fontStretch: "75%" }}>{me.best_streak}</p>
            <p className="mt-1 font-bold">best streak</p>
          </div>
        </div>

        {me.followed_companies.length > 0 && (
          <div>
            <p className="mb-2 font-bold">Companies you follow</p>
            <ul className="flex flex-wrap gap-2">
              {me.followed_companies.map((c) => (
                <li key={c.id}>
                  <Link href={`/companies/${c.slug}`} className="inline-block rounded-md border-2 border-ink bg-white px-2.5 py-1 text-sm font-bold hover:bg-paper">{c.name}</Link>
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="flex flex-wrap gap-3">
          <Link href="/quiz" className="rounded-full border-2 border-ink bg-white px-4 py-2 font-bold hover:bg-paper">Take this week&apos;s quiz</Link>
          {me.role === "admin" && (
            <Link href="/admin" className="rounded-full border-2 border-ink bg-white px-4 py-2 font-bold hover:bg-paper">Admin</Link>
          )}
          <form action={logout}>
            <button className="rounded-full border-2 border-ink bg-white px-4 py-2 font-bold hover:bg-paper">Log out</button>
          </form>
        </div>
      </aside>

      <div className="space-y-10">
        {isAlumni && !me.profile?.badges.includes("Verified alumni") && (
          <Section title="Get a Verified alumni badge">
            <AlumniVerify me={me} />
          </Section>
        )}
        <Section title="Telegram">
          <TelegramLink me={me} />
        </Section>
        <Section title="Settings">
          {options ? <ProfileEditor me={me} options={options} companies={companies ?? []} mode="settings" /> : <p>Settings can&apos;t load right now.</p>}
        </Section>
      </div>
    </div>
  );
}
