import Link from "next/link";
import { CompanyChips } from "@/components/CompanyBits";
import { RankStrip } from "@/components/RankStrip";
import { TranslatableSummary } from "@/components/TranslatableSummary";
import { CategoryTag, ForYou, SourceLine, StoryRow } from "@/components/StoryBits";
import { tryApi, type CategoryCount, type Digest, type Status } from "@/lib/api";
import { getMe, tryAuth } from "@/lib/session";
import { styleFor } from "@/lib/categories";
import { longDate, timeAgo } from "@/lib/format";

export const dynamic = "force-dynamic";

function Offline() {
  return (
    <section className="sheet mt-10 max-w-xl p-6">
      <h2 className="text-2xl font-bold">The news server isn&apos;t reachable</h2>
      <p className="mt-2 font-serif text-lg leading-7">
        Start the backend on port 8000 (or set <code className="font-display font-semibold">API_URL</code>), then refresh
        this page.
      </p>
    </section>
  );
}

function EmptyDigest() {
  return (
    <section className="sheet mt-10 max-w-xl p-6">
      <h2 className="text-2xl font-bold">No stories yet</h2>
      <p className="mt-2 font-serif text-lg leading-7">
        The news engine fetches every 6 hours. Run <code className="font-display font-semibold">python -m app.jobs.run_pipeline</code>{" "}
        to fetch now, or <code className="font-display font-semibold">python -m app.seed --demo</code> for sample stories.
      </p>
    </section>
  );
}

export default async function TodayPage() {
  const [digest, categories, status, me] = await Promise.all([
    tryAuth<Digest>("/digest/today"),
    tryApi<CategoryCount[]>("/categories"),
    tryApi<Status>("/status"),
    getMe(),
  ]);
  if (!digest) return <Offline />;

  const [lead, ...rest] = digest.stories;

  return (
    <>
      {me && !me.onboarded && (
        <div className="mt-8 flex flex-wrap items-center gap-4 rounded-[14px] border-2 border-ink bg-hl-dsa px-5 py-3.5">
          <p className="font-semibold">Pick your topics and we&apos;ll put the stories you care about first.</p>
          <Link href="/onboarding" className="link-underline font-bold">Finish setting up</Link>
        </div>
      )}
      {/* Masthead: the date is the headline; the strip below is today's ranking. */}
      <section className="pt-10 sm:pt-14">
        <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
          <h1
            className="text-[clamp(2.6rem,9vw,6.2rem)] font-extrabold leading-[0.88] tracking-[-0.045em]"
            style={{ fontStretch: "75%" }}
          >
            {longDate(digest.date)}
          </h1>
          <div className="max-w-[36rem] pb-1.5 text-[0.95rem] leading-6 text-ink-soft">
            <p>
              <span className="font-bold text-ink">{digest.stories.length} stories</span> worth your next five minutes,
              {digest.personalized ? " picked for the topics you follow." : " ranked for students."}
            </p>
            {status?.last_run_at && (
              <p>
                Checked {status.sources_enabled} sources {timeAgo(status.last_run_at)}
                {status.duplicates_merged_today > 0 && `, merged ${status.duplicates_merged_today} ${status.duplicates_merged_today === 1 ? "repeat" : "repeats"}`}.
              </p>
            )}
          </div>
        </div>
        <RankStrip stories={digest.stories} />
      </section>

      {!lead ? (
        <EmptyDigest />
      ) : (
        <>
          {/* The lead story gets the one "sheet of paper" treatment on the page. */}
          <article id="story-1" className="sheet relative mt-8 scroll-mt-6 p-6 sm:p-10">
            <div className="flex flex-wrap items-center gap-3">
              <span className="tag border-ink bg-ink text-white">Top story</span>
              <CategoryTag category={lead.category} />
              {lead.for_you && <ForYou />}
            </div>
            <h2 className="mt-5 max-w-[22ch] text-[clamp(1.9rem,4.6vw,3.3rem)] font-extrabold leading-[1.02] tracking-[-0.03em]">
              <Link href={`/stories/${lead.id}`} className="hover:text-ink-soft">
                {lead.title}
              </Link>
            </h2>
            <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] lg:gap-12">
              <TranslatableSummary story={lead} size="lg" preferred={me?.language} enabled={!!status?.ai_enabled} />
              <div className="space-y-5 lg:border-l-2 lg:border-ink/15 lg:pl-8">
                <CompanyChips companies={lead.companies} />
                <SourceLine story={lead} />
                <div className="flex flex-wrap gap-3">
                  <a
                    href={lead.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="rounded-full border-2 border-ink bg-pulse px-4 py-2 font-bold text-white shadow-[3px_3px_0_0_#13203B] transition-transform hover:-translate-y-0.5"
                  >
                    Read the original
                  </a>
                  <Link href={`/stories/${lead.id}`} className="rounded-full border-2 border-ink bg-white px-4 py-2 font-bold hover:bg-paper">
                    See all sources
                  </Link>
                </div>
              </div>
            </div>
          </article>

          <section className="mt-12" aria-label="The rest of today's stories">
            <div className="grid gap-x-12 md:grid-cols-2">
              {rest.map((s, i) => (
                <StoryRow key={s.id} story={s} rank={i + 2} translate={!!status?.ai_enabled} />
              ))}
            </div>
          </section>
        </>
      )}

      {!me && lead && (
        <section className="mt-14 grid gap-6 rounded-[14px] border-2 border-ink bg-ink p-6 text-white sm:p-8 md:grid-cols-[1fr_auto] md:items-center">
          <div>
            <h2 className="text-[1.8rem] font-extrabold leading-tight tracking-[-0.02em]">Make it yours</h2>
            <p className="mt-1 max-w-[52ch] font-serif text-lg leading-7 text-white/80">
              Sign up free, from any college, to get a digest picked for your topics, a learn card with every story, the
              weekly quiz and a daily streak.
            </p>
          </div>
          <Link href="/signup" className="justify-self-start rounded-full border-2 border-white bg-pulse px-5 py-2.5 font-bold text-white">
            Sign up free
          </Link>
        </section>
      )}

      {categories && (
        <section className="mt-14">
          <h2 className="text-2xl font-extrabold tracking-[-0.02em]">More this week, by topic</h2>
          <ul className="mt-4 flex flex-wrap gap-2.5">
            {categories.map((c) => (
              <li key={c.category}>
                <Link
                  href={`/browse?category=${encodeURIComponent(c.category)}`}
                  className="group flex items-center gap-2 rounded-full border-2 border-ink bg-white py-1.5 pl-1.5 pr-4 font-semibold transition-transform hover:-translate-y-0.5"
                >
                  <span className={`grid h-7 min-w-7 place-items-center rounded-full px-1.5 text-sm font-extrabold ${styleFor(c.category).hl}`}>
                    {c.count}
                  </span>
                  {c.category}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
