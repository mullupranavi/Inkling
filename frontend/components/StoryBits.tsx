import Link from "next/link";
import { CompanyChips } from "./CompanyBits";
import { TranslatableSummary } from "./TranslatableSummary";
import type { Category, Story } from "@/lib/api";
import { styleFor } from "@/lib/categories";
import { timeAgo } from "@/lib/format";

export function CategoryTag({ category, href }: { category: Category | null; href?: string }) {
  const st = styleFor(category);
  const body = (
    <>
      <span className={`h-2.5 w-2.5 rounded-full border-[1.5px] border-ink ${st.hl}`} aria-hidden />
      {category ?? "Tech"}
    </>
  );
  return href ? (
    <Link href={href} className="tag bg-white hover:bg-paper">
      {body}
    </Link>
  ) : (
    <span className="tag bg-white">{body}</span>
  );
}

export function ForYou() {
  return <span className="tag border-pulse bg-white text-pulse">For you</span>;
}

/** "Why it matters" set as a highlighter stroke in the story's category colour. */
export function WhyItMatters({ story, size = "base" }: { story: Story; size?: "base" | "lg" }) {
  if (!story.why_it_matters) return null;
  return (
    <p className={`font-serif ${size === "lg" ? "text-[1.15rem] leading-8" : "text-[0.98rem] leading-7"}`}>
      <span className="mr-1.5 font-display text-[0.85em] font-bold">Why it matters:</span>
      <span className="mark" style={{ ["--hl" as string]: styleFor(story.category).hex }}>
        {story.why_it_matters}
      </span>
    </p>
  );
}

export function SourceLine({ story }: { story: Story }) {
  const extra = story.source_count - 1;
  return (
    <p className="text-sm text-ink-soft">
      <span className="font-semibold text-ink">{story.primary_source ?? "Source"}</span>
      {extra > 0 && <span> and {extra} more {extra === 1 ? "site" : "sites"}</span>}
      <span>, {timeAgo(story.published_at)}</span>
    </p>
  );
}

/** Story in the numbered list under the lead. */
export function StoryRow({ story, rank, translate = true }: { story: Story; rank: number; translate?: boolean }) {
  return (
    <article id={`story-${rank}`} className="scroll-mt-6 grid grid-cols-[3.2rem_1fr] gap-x-4 border-t-2 border-ink/80 py-6 sm:grid-cols-[4rem_1fr]">
      <div
        className="text-[3.2rem] font-extrabold leading-[0.85] text-transparent sm:text-[4rem]"
        style={{ WebkitTextStroke: "2px #13203B", fontStretch: "75%" }}
        aria-label={`Rank ${rank}`}
      >
        {rank}
      </div>
      <div className="min-w-0 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <CategoryTag category={story.category} />
          {story.for_you && <ForYou />}
        </div>
        <h3 className="text-[1.3rem] font-bold leading-[1.2] tracking-[-0.015em] sm:text-[1.45rem]">
          <Link href={`/stories/${story.id}`} className="hover:text-ink-soft">
            {story.title}
          </Link>
        </h3>
        {story.summary && <TranslatableSummary story={story} enabled={translate} />}
        <CompanyChips companies={story.companies} />
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 pt-1">
          <SourceLine story={story} />
          <a href={story.url} target="_blank" rel="noopener noreferrer" className="link-underline text-sm font-semibold">
            Read the original
          </a>
        </div>
      </div>
    </article>
  );
}
