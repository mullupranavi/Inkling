import Link from "next/link";
import { notFound } from "next/navigation";
import { FollowButton, SignalPill } from "@/components/CompanyBits";
import { SIGNAL } from "@/lib/signals";
import { CategoryTag } from "@/components/StoryBits";
import { timeAgo } from "@/lib/format";
import { getMe, tryAuth } from "@/lib/session";
import type { CompanyDetail, QuestionPage } from "@/lib/types";
import { QuestionRow } from "@/components/CommunityBits";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const c = await tryAuth<CompanyDetail>(`/companies/${encodeURIComponent(slug)}`);
  return { title: c ? `${c.name} · Company radar · Inkling` : "Company radar · Inkling" };
}

export default async function CompanyPage({ params, searchParams }: { params: Promise<{ slug: string }>; searchParams: Promise<{ only?: string }> }) {
  const [{ slug }, { only }] = await Promise.all([params, searchParams]);
  const [company, me, questions] = await Promise.all([
    tryAuth<CompanyDetail>(`/companies/${encodeURIComponent(slug)}`),
    getMe(),
    tryAuth<QuestionPage>(`/questions?company=${encodeURIComponent(slug)}&limit=5`),
  ]);
  if (!company) notFound();

  const filter = only && only in SIGNAL ? (only as keyof typeof SIGNAL) : null;
  const linkFor = (st: CompanyDetail["stories"][number]) => st.companies?.find((c) => c.id === company.id);
  const stories = filter ? company.stories.filter((s) => linkFor(s)?.signal === filter) : company.stories;

  return (
    <div className="pt-10 sm:pt-14">
      <Link href="/companies" className="link-underline text-sm font-semibold">All companies</Link>

      <header className="mt-5 flex flex-wrap items-end justify-between gap-6">
        <div>
          <h1 className="text-[clamp(2.8rem,9vw,6rem)] font-extrabold leading-[0.88] tracking-[-0.045em]" style={{ fontStretch: "75%" }}>
            {company.name}
          </h1>
          <p className="mt-3 max-w-[50ch] font-serif text-xl leading-8 text-ink-soft">{company.description}</p>
        </div>
        <div className="flex items-center gap-4">
          {company.followers > 0 && (
            <p className="text-sm text-ink-soft">
              <span className="font-bold text-ink">{company.followers}</span> following
            </p>
          )}
          <FollowButton id={company.id} name={company.name} following={company.following} loggedIn={!!me} size="lg" />
        </div>
      </header>

      {/* Last 30 days at a glance; each counter filters the news list. */}
      <nav aria-label="Filter updates" className="mt-8 grid grid-cols-3 gap-3 sm:max-w-2xl">
        {(Object.keys(SIGNAL) as (keyof typeof SIGNAL)[]).map((k) => {
          const active = filter === k;
          return (
            <Link
              key={k}
              href={active ? `/companies/${company.slug}` : `/companies/${company.slug}?only=${k}`}
              aria-current={active ? "true" : undefined}
              className={`rounded-[14px] border-2 border-ink p-3.5 transition-transform hover:-translate-y-0.5 sm:p-4 ${active ? "shadow-[4px_4px_0_0_#13203B]" : ""}`}
              style={{ background: company.signal_counts[k] || active ? SIGNAL[k].hex : "#fff" }}
            >
              <p className="text-[2.6rem] font-extrabold leading-none tabular-nums" style={{ fontStretch: "75%" }}>{company.signal_counts[k]}</p>
              <p className="mt-1 text-sm font-bold leading-tight">{SIGNAL[k].plural}</p>
            </Link>
          );
        })}
      </nav>
      <p className="mt-2 text-sm text-ink-soft">In the last 30 days. Tap one to filter the news.</p>

      <div className="mt-10 grid gap-12 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <section aria-labelledby="news-h">
          <h2 id="news-h" className="text-2xl font-extrabold tracking-[-0.02em]">
            {filter ? SIGNAL[filter].plural : `${company.name} in the news`}
          </h2>
          {stories.length === 0 ? (
            <p className="mt-4 font-serif text-lg leading-7 text-ink-soft">
              {filter
                ? `No ${SIGNAL[filter].plural.toLowerCase()} in the last month.`
                : `No stories have mentioned ${company.name} yet. They appear here as soon as one does.`}
            </p>
          ) : (
            <ul className="mt-3">
              {stories.map((s) => (
                <li key={s.id} className="border-t-2 border-ink/80 py-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <SignalPill signal={linkFor(s)?.signal ?? null} />
                    <CategoryTag category={s.category} />
                    <span className="text-sm text-ink-soft">{timeAgo(s.published_at)}</span>
                  </div>
                  <h3 className="mt-2 text-[1.2rem] font-bold leading-snug tracking-[-0.01em]">
                    <Link href={`/stories/${s.id}`} className="hover:text-ink-soft">{s.title}</Link>
                  </h3>
                  {s.summary && <p className="mt-1.5 max-w-[62ch] font-serif text-[1.02rem] leading-7 text-ink/90">{s.summary}</p>}
                </li>
              ))}
            </ul>
          )}
        </section>

        <div className="h-fit space-y-10 lg:sticky lg:top-6">
        <section aria-labelledby="road-h">
          <div className="sheet p-6 sm:p-7">
            <div className="flex items-baseline justify-between gap-3">
              <h2 id="road-h" className="text-2xl font-extrabold tracking-[-0.02em]">Prep roadmap</h2>
              {company.can_edit_roadmap && (
                <Link href={`/companies/${company.slug}/roadmap`} className="link-underline shrink-0 text-sm font-bold">
                  {company.roadmap.length ? "Edit" : "Write it"}
                </Link>
              )}
            </div>
            {company.roadmap.length === 0 ? (
              <p className="mt-3 font-serif text-lg leading-7 text-ink-soft">
                Nobody has written one yet. Verified alumni who work at {company.name} can add the rounds, what each one
                tests and how to prepare.
              </p>
            ) : (
              <>
                <ol className="relative mt-5 space-y-6 before:absolute before:bottom-2 before:left-[15px] before:top-2 before:w-0.5 before:bg-ink/25">
                  {company.roadmap.map((st, i) => (
                    <li key={i} className="relative grid grid-cols-[2rem_1fr] gap-3">
                      <span className="z-10 grid h-8 w-8 place-items-center rounded-full border-2 border-ink bg-white text-sm font-extrabold">
                        {i + 1}
                      </span>
                      <div>
                        <p className="pt-0.5 text-[1.1rem] font-extrabold leading-snug">{st.title}</p>
                        <p className="mt-1 whitespace-pre-line font-serif text-[1.02rem] leading-7">{st.detail}</p>
                      </div>
                    </li>
                  ))}
                </ol>
                <p className="mt-6 border-t-2 border-ink/15 pt-3 text-sm text-ink-soft">
                  {company.roadmap_author ? (
                    <>Written by <span className="font-bold text-ink">{company.roadmap_author.name}</span>{company.roadmap_author.badge && ` (${company.roadmap_author.badge})`}</>
                  ) : (
                    "Written by the Inkling team"
                  )}
                  {company.roadmap_updated_at && `, updated ${timeAgo(company.roadmap_updated_at)}`}.
                  {" "}Interview formats change; treat this as a guide, not a guarantee.
                </p>
              </>
            )}
          </div>
        </section>

        <section aria-labelledby="qa-h">
          <div className="flex items-baseline justify-between gap-3">
            <h2 id="qa-h" className="text-2xl font-extrabold tracking-[-0.02em]">Ask seniors and alumni</h2>
            {questions && questions.total > 5 && (
              <Link href={`/community?company=${company.slug}`} className="link-underline shrink-0 text-sm font-bold">All {questions.total}</Link>
            )}
          </div>
          {questions && questions.items.length > 0 ? (
            <ul className="mt-2">{questions.items.map((q) => <QuestionRow key={q.id} q={q} />)}</ul>
          ) : (
            <p className="mt-2 font-serif text-lg leading-7 text-ink-soft">No questions about {company.name} yet.</p>
          )}
          <Link href={`/community/ask?company=${company.id}`} className="mt-4 inline-block rounded-full border-2 border-ink bg-white px-4 py-2 font-bold hover:bg-paper">
            Ask about {company.name}
          </Link>
        </section>
        </div>
      </div>
    </div>
  );
}
