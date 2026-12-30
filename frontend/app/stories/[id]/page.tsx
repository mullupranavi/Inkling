import Link from "next/link";
import { notFound } from "next/navigation";
import { CompanyChips } from "@/components/CompanyBits";
import { LearnPanel } from "@/components/LearnPanel";
import { CategoryTag } from "@/components/StoryBits";
import { TranslatableSummary } from "@/components/TranslatableSummary";
import type { LearnCard } from "@/lib/types";
import { tryApi, type SourceLink, type Status, type StoryDetail } from "@/lib/api";
import { styleFor } from "@/lib/categories";
import { compact, host, timeAgo } from "@/lib/format";

export const dynamic = "force-dynamic";

const SOURCE_KIND: Record<SourceLink["source_type"], string> = {
  hn: "Hacker News",
  reddit: "Reddit",
  rss: "Blog / news",
  github: "GitHub",
};

/** One honest bar per ranking signal, so students can see why a story is where it is. */
function RankBar({ label, hint, value, color }: { label: string; hint: string; value: number; color: string }) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <span className="font-bold">{label}</span>
        <span className="text-sm font-semibold tabular-nums">{pct}/100</span>
      </div>
      <div className="mt-1.5 h-3.5 rounded-full border-2 border-ink bg-white" role="meter" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
        <div className="h-full rounded-full" style={{ width: `${pct}%`, background: color }} />
      </div>
      <p className="mt-1 text-sm text-ink-soft">{hint}</p>
    </div>
  );
}

export default async function StoryPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  const [story, learn, status] = await Promise.all([
    tryApi<StoryDetail>(`/stories/${id}`, 0),
    tryApi<LearnCard>(`/stories/${id}/learn?level=beginner`, 0),
    tryApi<Status>("/status", 0),
  ]);
  if (!story) notFound();
  const hl = styleFor(story.category).hex;

  return (
    <article className="pt-10">
      <Link href="/" className="link-underline text-sm font-semibold">
        Back to today
      </Link>
      <div className="mt-6 flex flex-wrap items-center gap-3">
        <CategoryTag category={story.category} href={story.category ? `/browse?category=${encodeURIComponent(story.category)}` : undefined} />
        <span className="text-sm text-ink-soft">First seen {timeAgo(story.created_at)}</span>
      </div>
      <h1 className="mt-4 max-w-[24ch] text-[clamp(2rem,5vw,3.6rem)] font-extrabold leading-[1.02] tracking-[-0.035em]">
        {story.title}
      </h1>

      <div className="mt-8 grid gap-10 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="space-y-6">
          <section className="sheet p-6 sm:p-8">
            <h2 className="text-lg font-extrabold">In short</h2>
            <div className="mt-2">
              <TranslatableSummary story={story} size="lg" enabled={!!status?.ai_enabled} />
            </div>
            {story.companies && story.companies.length > 0 && (
              <div className="mt-4"><CompanyChips companies={story.companies} /></div>
            )}
            <a
              href={story.url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-6 inline-block rounded-full border-2 border-ink bg-pulse px-4 py-2 font-bold text-white shadow-[3px_3px_0_0_#13203B] transition-transform hover:-translate-y-0.5"
            >
              Read the original at {host(story.url)}
            </a>
          </section>

          {learn && <LearnPanel initial={learn} highlight={hl} />}

          <section>
            <h2 className="text-2xl font-extrabold tracking-[-0.02em]">
              Where it was posted
              <span className="ml-2 text-base font-semibold text-ink-soft">
                {story.sources.length} {story.sources.length === 1 ? "link" : "links, grouped as one story"}
              </span>
            </h2>
            <ul className="mt-3">
              {story.sources.map((s) => (
                <li key={s.url + s.source} className="border-t-2 border-ink/80 py-4">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                    <p className="font-bold">
                      {s.source}
                      {!s.source.includes(SOURCE_KIND[s.source_type]) && !s.source.startsWith("r/") && (
                        <span className="font-semibold text-ink-soft"> ({SOURCE_KIND[s.source_type]})</span>
                      )}
                    </p>
                    <p className="text-sm tabular-nums text-ink-soft">
                      {s.score > 0 && <span>{compact(s.score)} {s.source_type === "github" ? "stars" : "points"}</span>}
                      {s.score > 0 && s.comments > 0 && <span>, </span>}
                      {s.comments > 0 && <span>{compact(s.comments)} {s.source_type === "github" ? "forks" : "comments"}</span>}
                      {(s.score > 0 || s.comments > 0) && <span>, </span>}
                      <span>{timeAgo(s.published_at)}</span>
                    </p>
                  </div>
                  <p className="mt-1 font-serif text-[1.05rem] leading-7">{s.title}</p>
                  <div className="mt-1.5 flex gap-4 text-sm font-semibold">
                    <a href={s.url} target="_blank" rel="noopener noreferrer" className="link-underline">
                      Open link
                    </a>
                    {s.discussion_url && s.discussion_url !== s.url && (
                      <a href={s.discussion_url} target="_blank" rel="noopener noreferrer" className="link-underline">
                        Read the discussion
                      </a>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        </div>

        <aside className="h-fit space-y-5 rounded-[14px] border-2 border-dashed border-ink/40 bg-paper/70 p-6 lg:sticky lg:top-6">
          <div className="flex items-baseline justify-between">
            <h2 className="text-lg font-extrabold">Why it ranked here</h2>
            <span className="text-3xl font-extrabold tabular-nums" style={{ fontStretch: "75%" }}>
              {Math.round(story.rank_score)}
            </span>
          </div>
          <RankBar label="Student relevance" hint="How useful this is for learning, internships and interviews." value={(story.rank.relevance ?? 5) / 10} color={hl} />
          <RankBar label="Buzz" hint="Upvotes and comments, compared with other posts on the same site." value={story.rank.engagement} color="#FF3B5C" />
          <RankBar label="Freshness" hint="Halves every 24 hours." value={story.rank.recency} color="#8FD8FF" />
          <RankBar label="Source trust" hint="How reliable the best source covering it is." value={story.rank.credibility} color="#94E6B8" />
          <p className="text-sm text-ink-soft">
            Summary by {story.summary_model === "offline" ? "the offline summariser (no AI key set)" : story.summary_model ?? "AI"}, from the
            source&apos;s own excerpt only.
          </p>
        </aside>
      </div>
    </article>
  );
}
