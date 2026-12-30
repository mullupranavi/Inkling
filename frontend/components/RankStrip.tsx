import type { Story } from "@/lib/api";
import { styleFor } from "@/lib/categories";

/**
 * Today's ranking at a glance: one numbered tile per story, in order.
 * Each tile carries its topic colour and jumps to the full story below.
 * On phones the strip scrolls sideways.
 */
export function RankStrip({ stories }: { stories: Story[] }) {
  if (!stories.length) return null;
  return (
    <nav aria-label="Today's stories in ranked order" className="-mx-5 mt-8 overflow-x-auto px-5 pb-2 sm:mx-0 sm:px-0">
      <ol className="flex snap-x gap-3 lg:grid lg:grid-cols-7">
        {stories.map((s, i) => {
          const top = i === 0;
          const st = styleFor(s.category);
          return (
            <li key={s.id} className="rank-tile w-[11.5rem] shrink-0 snap-start lg:w-auto" style={{ animationDelay: `${i * 70}ms` }}>
              <a
                href={`#story-${i + 1}`}
                className={`group flex h-full flex-col overflow-hidden rounded-[14px] border-2 border-ink transition-transform hover:-translate-y-1 ${top ? "bg-ink text-white" : "bg-white"}`}
              >
                <span className="h-2" style={{ background: st.hex }} aria-hidden />
                <span className="flex flex-1 flex-col gap-2 p-3">
                  <span className="flex items-baseline justify-between gap-2">
                    <span className="text-[2rem] font-extrabold leading-none tabular-nums" style={{ fontStretch: "75%" }}>
                      {i + 1}
                    </span>
                    <span className={`truncate text-[0.72rem] font-bold ${top ? "text-white/70" : "text-ink-soft"}`}>{st.short}</span>
                  </span>
                  <span className="line-clamp-3 text-[0.88rem] font-semibold leading-snug">{s.title}</span>
                  {s.for_you && <span className={`mt-auto text-[0.72rem] font-bold ${top ? "text-hl-dsa" : "text-pulse"}`}>For you</span>}
                </span>
              </a>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
