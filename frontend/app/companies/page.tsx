import Link from "next/link";
import { FollowButton, SignalPill } from "@/components/CompanyBits";
import { timeAgo } from "@/lib/format";
import { getMe, tryAuth } from "@/lib/session";
import type { CompanySummary } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: "Company radar · Inkling" };

function Row({ c, loggedIn }: { c: CompanySummary; loggedIn: boolean }) {
  return (
    <li className="flex items-start gap-4 border-t-2 border-ink/80 py-4">
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
          <Link href={`/companies/${c.slug}`} className="text-[1.3rem] font-extrabold tracking-[-0.015em] hover:text-ink-soft">
            {c.name}
          </Link>
          <SignalPill signal={c.latest_signal} />
        </div>
        <p className="mt-0.5 font-serif text-[1.02rem] leading-6 text-ink-soft">{c.description}</p>
        <p className="mt-1.5 text-sm text-ink-soft">
          {c.news_30d > 0 ? (
            <span className="font-semibold text-ink">{c.news_30d} {c.news_30d === 1 ? "story" : "stories"} this month</span>
          ) : (
            <span>No news this month</span>
          )}
          {c.latest_signal && c.latest_signal_at && <span>, latest update {timeAgo(c.latest_signal_at)}</span>}
          {c.has_roadmap && <span>. Has a prep roadmap</span>}
          {c.followers > 0 && <span>. {c.followers} following</span>}
        </p>
      </div>
      <FollowButton id={c.id} name={c.name} following={c.following} loggedIn={loggedIn} />
    </li>
  );
}

export default async function CompaniesPage({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const { q } = await searchParams;
  const query = q?.trim().slice(0, 60);
  const [companies, me] = await Promise.all([
    tryAuth<CompanySummary[]>(`/companies${query ? `?q=${encodeURIComponent(query)}` : ""}`),
    getMe(),
  ]);
  const following = companies?.filter((c) => c.following) ?? [];
  const rest = companies?.filter((c) => !c.following) ?? [];
  const busiest = [...rest].filter((c) => c.latest_signal).slice(0, 3);

  return (
    <div className="pt-10 sm:pt-14">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <h1 className="text-[clamp(2.4rem,7vw,4.6rem)] font-extrabold leading-[0.9] tracking-[-0.04em]" style={{ fontStretch: "75%" }}>
            Company radar
          </h1>
          <p className="mt-3 max-w-[48ch] font-serif text-xl leading-8 text-ink-soft">
            News, hiring and internship updates for the companies that recruit from campus, plus prep roadmaps written by
            alumni who work there.
          </p>
        </div>
        <form action="/companies" className="flex w-full gap-2 sm:w-auto">
          <label htmlFor="cq" className="sr-only">Find a company</label>
          <input
            id="cq"
            name="q"
            defaultValue={query}
            placeholder="Find a company"
            className="w-full min-w-0 rounded-full border-2 border-ink bg-white px-4 py-2 font-semibold placeholder:font-normal placeholder:text-ink-faint sm:w-64"
          />
          <button className="rounded-full border-2 border-ink bg-ink px-4 py-2 font-bold text-white hover:bg-ink-soft">Search</button>
        </form>
      </div>

      {!companies ? (
        <p className="sheet mt-8 max-w-xl p-6 font-serif text-lg">The server isn&apos;t reachable. Refresh in a moment.</p>
      ) : companies.length === 0 ? (
        <div className="sheet mt-8 max-w-xl p-6">
          <h2 className="text-xl font-bold">No company matches “{query}”</h2>
          <p className="mt-1 font-serif text-lg">
            Ask an admin to add it, or <Link href="/companies" className="link-underline font-display font-semibold">see all companies</Link>.
          </p>
        </div>
      ) : (
        <>
          {!query && busiest.length > 0 && (
            <section className="mt-10 grid gap-4 md:grid-cols-3" aria-label="Recent hiring news">
              {busiest.map((c) => (
                <Link
                  key={c.id}
                  href={`/companies/${c.slug}`}
                  className="group rounded-[14px] border-2 border-ink bg-white p-5 transition-transform hover:-translate-y-0.5"
                >
                  <SignalPill signal={c.latest_signal} />
                  <p className="mt-2 text-[1.6rem] font-extrabold leading-tight tracking-[-0.02em]">{c.name}</p>
                  <p className="text-sm text-ink-soft">
                    {c.latest_signal_at && `Updated ${timeAgo(c.latest_signal_at)}`}
                  </p>
                </Link>
              ))}
            </section>
          )}
          <div className="mt-10 grid gap-x-12 gap-y-10 lg:grid-cols-2">
            {following.length > 0 && (
              <section className="lg:col-span-2">
                <h2 className="mb-2 text-2xl font-extrabold tracking-[-0.02em]">Following</h2>
                <ul className="grid gap-x-12 lg:grid-cols-2">
                  {following.map((c) => <Row key={c.id} c={c} loggedIn={!!me} />)}
                </ul>
              </section>
            )}
            <section className="lg:col-span-2">
              {following.length > 0 && <h2 className="mb-2 text-2xl font-extrabold tracking-[-0.02em]">All companies</h2>}
              <ul className="grid gap-x-12 lg:grid-cols-2">
                {rest.map((c) => <Row key={c.id} c={c} loggedIn={!!me} />)}
              </ul>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
