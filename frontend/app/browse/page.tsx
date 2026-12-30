import Link from "next/link";
import { StoryRow } from "@/components/StoryBits";
import { tryApi, type Category, type CategoryCount, type Status, type StoryPage } from "@/lib/api";
import { CATEGORIES, styleFor } from "@/lib/categories";

export const dynamic = "force-dynamic";
const PAGE = 20;

type Search = { category?: string; q?: string; page?: string };

function href(next: Search) {
  const p = new URLSearchParams();
  if (next.category) p.set("category", next.category);
  if (next.q) p.set("q", next.q);
  if (next.page && next.page !== "1") p.set("page", next.page);
  const s = p.toString();
  return s ? `/browse?${s}` : "/browse";
}

export default async function BrowsePage({ searchParams }: { searchParams: Promise<Search> }) {
  const sp = await searchParams;
  const category = CATEGORIES.includes(sp.category as Category) ? (sp.category as Category) : undefined;
  const q = sp.q?.trim().slice(0, 100) || undefined;
  const page = Math.max(1, Number(sp.page) || 1);

  const params = new URLSearchParams({ limit: String(PAGE), offset: String((page - 1) * PAGE) });
  if (category) params.set("category", category);
  if (q) params.set("q", q);

  const [data, counts, status] = await Promise.all([
    tryApi<StoryPage>(`/stories?${params}`, 0),
    tryApi<CategoryCount[]>("/categories"),
    tryApi<Status>("/status"),
  ]);
  const countOf = (c: Category) => counts?.find((x) => x.category === c)?.count;
  const total = counts?.reduce((a, c) => a + c.count, 0);

  return (
    <div className="pt-10 sm:pt-14">
      <h1 className="text-[clamp(2.4rem,7vw,4.6rem)] font-extrabold leading-[0.9] tracking-[-0.04em]" style={{ fontStretch: "75%" }}>
        This week in tech
      </h1>
      <p className="mt-3 max-w-prose font-serif text-lg leading-7 text-ink-soft">
        Every story from the last 7 days, highest ranked first. Pick a topic or search the headlines.
      </p>

      <div className="mt-8 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <nav aria-label="Topics" className="-mx-5 overflow-x-auto px-5 pb-1 sm:mx-0 sm:px-0">
          <ul className="flex w-max gap-2 lg:w-auto lg:flex-wrap">
            <li>
              <Link
                href={href({ q })}
                aria-current={!category ? "page" : undefined}
                className={`block rounded-full border-2 border-ink px-3.5 py-1.5 font-semibold ${!category ? "bg-ink text-white" : "bg-white hover:bg-paper"}`}
              >
                Everything{total !== undefined && <span className="ml-1.5 opacity-70">{total}</span>}
              </Link>
            </li>
            {CATEGORIES.map((c) => {
              const active = c === category;
              return (
                <li key={c}>
                  <Link
                    href={href({ category: c, q })}
                    aria-current={active ? "page" : undefined}
                    className={`flex items-center gap-2 rounded-full border-2 border-ink px-3.5 py-1.5 font-semibold ${active ? styleFor(c).hl : "bg-white hover:bg-paper"}`}
                  >
                    {!active && <span className={`h-2.5 w-2.5 rounded-full border-[1.5px] border-ink ${styleFor(c).hl}`} aria-hidden />}
                    {c}
                    {countOf(c) !== undefined && <span className="opacity-60">{countOf(c)}</span>}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
        <form action="/browse" className="flex shrink-0 gap-2">
          {category && <input type="hidden" name="category" value={category} />}
          <label htmlFor="q" className="sr-only">
            Search headlines
          </label>
          <input
            id="q"
            name="q"
            defaultValue={q}
            placeholder="Search headlines"
            className="w-full min-w-0 rounded-full border-2 border-ink bg-white px-4 py-1.5 font-semibold placeholder:font-normal placeholder:text-ink-faint lg:w-60"
          />
          <button className="rounded-full border-2 border-ink bg-ink px-4 py-1.5 font-bold text-white hover:bg-ink-soft">Search</button>
        </form>
      </div>

      {!data ? (
        <p className="sheet mt-8 max-w-xl p-6 font-serif text-lg">The news server isn&apos;t reachable. Start the backend and refresh.</p>
      ) : data.items.length === 0 ? (
        <div className="sheet mt-8 max-w-xl p-6">
          <h2 className="text-xl font-bold">Nothing matches yet</h2>
          <p className="mt-1 font-serif text-lg leading-7">
            {q ? `No headlines this week mention “${q}”.` : "No stories in this topic this week."}{" "}
            <Link href="/browse" className="link-underline font-display font-semibold">
              See everything
            </Link>
          </p>
        </div>
      ) : (
        <>
          <p className="mt-8 text-sm font-semibold text-ink-soft">
            {data.total} {data.total === 1 ? "story" : "stories"}
            {category && ` in ${category}`}
            {q && ` matching “${q}”`}
          </p>
          <div className="mt-2 grid gap-x-12 md:grid-cols-2">
            {data.items.map((s, i) => (
              <StoryRow key={s.id} story={s} rank={data.offset + i + 1} translate={!!status?.ai_enabled} />
            ))}
          </div>
          <div className="mt-6 flex gap-3">
            {page > 1 && (
              <Link href={href({ category, q, page: String(page - 1) })} className="rounded-full border-2 border-ink bg-white px-4 py-2 font-bold hover:bg-paper">
                Previous
              </Link>
            )}
            {data.offset + data.items.length < data.total && (
              <Link href={href({ category, q, page: String(page + 1) })} className="rounded-full border-2 border-ink bg-white px-4 py-2 font-bold hover:bg-paper">
                Show more
              </Link>
            )}
          </div>
        </>
      )}
    </div>
  );
}
