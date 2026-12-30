import Link from "next/link";
import { QuestionRow } from "@/components/CommunityBits";
import { tryApi } from "@/lib/api";
import { TOPICS, WHO, YEARS } from "@/lib/community";
import { getMe, tryAuth } from "@/lib/session";
import type { CompanySummary, Options, QuestionPage, Who } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: "Ask Community · Inkling" };

type Search = Record<string, string | undefined>;
const KEYS = ["who", "year", "branch", "college", "topic", "company", "status", "answered_by", "q"] as const;

function href(sp: Search, patch: Search) {
  const p = new URLSearchParams();
  for (const k of KEYS) {
    const v = k in patch ? patch[k] : sp[k];
    if (v) p.set(k, v);
  }
  const s = p.toString();
  return s ? `/community?${s}` : "/community";
}

const select = "w-full rounded-xl border-2 border-ink bg-white px-3 py-2 font-semibold";

export default async function CommunityPage({ searchParams }: { searchParams: Promise<Search> }) {
  const sp = await searchParams;
  const params = new URLSearchParams();
  for (const k of KEYS) if (sp[k]) params.set(k, sp[k]!);
  const [page, me, options, companies] = await Promise.all([
    tryAuth<QuestionPage>(`/questions?${params}`),
    getMe(),
    tryApi<Options>("/options", 0),
    tryAuth<CompanySummary[]>("/companies"),
  ]);
  const who = (sp.who as Who) || "anyone";
  const extra = ["year", "branch", "college", "topic", "company", "status", "answered_by"].filter((k) => sp[k]).length;

  return (
    <div className="pt-10 sm:pt-14">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <h1 className="text-[clamp(2.4rem,7vw,4.6rem)] font-extrabold leading-[0.9] tracking-[-0.04em]" style={{ fontStretch: "75%" }}>
            Ask Community
          </h1>
          <p className="mt-3 max-w-[46ch] font-serif text-xl leading-8 text-ink-soft">
            Questions about courses, clubs, internships and placements, answered by seniors and alumni from every college.
            Every answer stays here for the next batch.
          </p>
        </div>
        <Link href="/community/ask" className="rounded-full border-2 border-ink bg-pulse px-5 py-2.5 font-bold text-white shadow-[3px_3px_0_0_#13203B] transition-transform hover:-translate-y-0.5">
          Ask a question
        </Link>
      </div>

      {/* AI search over stored answers only */}
      <form action="/community/search" className="sheet mt-8 p-5 sm:p-6">
        <label htmlFor="kb" className="text-lg font-extrabold">Search what people already said</label>
        <p className="text-sm text-ink-soft">The answer is written only from community answers, with links to each one.</p>
        <div className="mt-3 flex flex-col gap-2 sm:flex-row">
          <input
            id="kb"
            name="q"
            required
            minLength={3}
            placeholder="e.g. What did seniors say about the Zscaler OA?"
            className="w-full rounded-full border-2 border-ink bg-white px-4 py-2.5 font-semibold placeholder:font-normal placeholder:text-ink-faint"
          />
          <select name="answered_by" aria-label="Answers from" className="rounded-full border-2 border-ink bg-white px-4 py-2.5 font-semibold sm:w-48">
            <option value="">From anyone</option>
            <option value="alumni">From alumni</option>
            <option value="students">From students</option>
          </select>
          <button className="rounded-full border-2 border-ink bg-ink px-5 py-2.5 font-bold text-white hover:bg-ink-soft">Search</button>
        </div>
      </form>

      {/* Filter bar: "Anyone" is the default; everything else is tucked away */}
      <div className="mt-10 flex flex-wrap items-center gap-2" role="navigation" aria-label="Who the question is for">
        {(Object.keys(WHO) as Who[]).map((w) => (
          <Link
            key={w}
            href={href(sp, { who: w === "anyone" ? undefined : w })}
            aria-current={who === w ? "page" : undefined}
            className={`rounded-full border-2 border-ink px-3.5 py-1.5 font-semibold ${who === w ? "bg-ink text-white" : "bg-white hover:bg-paper"}`}
          >
            {w === "anyone" ? "All questions" : `For ${WHO[w].toLowerCase()}`}
          </Link>
        ))}
        <Link href={href(sp, { status: sp.status === "open" ? undefined : "open" })} className={`rounded-full border-2 border-ink px-3.5 py-1.5 font-semibold ${sp.status === "open" ? "bg-hl-dsa" : "bg-white hover:bg-paper"}`}>
          Unanswered
        </Link>
      </div>

      <details className="mt-3 rounded-[14px] border-2 border-ink/30 bg-white/60 p-4 open:border-ink open:bg-white" open={extra > 0}>
        <summary className="cursor-pointer font-bold">More filters{extra > 0 && ` (${extra} on)`}</summary>
        <form action="/community" className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {sp.who && <input type="hidden" name="who" value={sp.who} />}
          {sp.q && <input type="hidden" name="q" value={sp.q} />}
          <label className="space-y-1 text-sm font-bold">Topic
            <select name="topic" defaultValue={sp.topic ?? ""} className={select}>
              <option value="">Any topic</option>
              {Object.entries(TOPICS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label className="space-y-1 text-sm font-bold">Company
            <select name="company" defaultValue={sp.company ?? ""} className={select}>
              <option value="">Any company</option>
              {companies?.map((c) => <option key={c.id} value={c.slug}>{c.name}</option>)}
            </select>
          </label>
          <label className="space-y-1 text-sm font-bold">Asked to year
            <select name="year" defaultValue={sp.year ?? ""} className={select}>
              <option value="">Any year</option>
              {Object.entries(YEARS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label className="space-y-1 text-sm font-bold">Branch
            <select name="branch" defaultValue={sp.branch ?? ""} className={select}>
              <option value="">Any branch</option>
              {options?.branches.map((b) => <option key={b}>{b}</option>)}
            </select>
          </label>
          <label className="space-y-1 text-sm font-bold">Asked from college
            <select name="college" defaultValue={sp.college ?? ""} className={select}>
              <option value="">Any college</option>
              {me && <option value={me.college_id}>My college</option>}
              {options?.colleges.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
          <label className="space-y-1 text-sm font-bold">Answered by
            <select name="answered_by" defaultValue={sp.answered_by ?? ""} className={select}>
              <option value="">Anyone</option>
              <option value="alumni">Alumni</option>
              <option value="students">Students</option>
            </select>
          </label>
          <label className="space-y-1 text-sm font-bold">Status
            <select name="status" defaultValue={sp.status ?? ""} className={select}>
              <option value="">Any</option>
              <option value="open">Unanswered</option>
              <option value="answered">Answered</option>
            </select>
          </label>
          <div className="flex items-end gap-2">
            <button className="rounded-full border-2 border-ink bg-ink px-4 py-2 font-bold text-white">Apply</button>
            <Link href="/community" className="link-underline px-2 py-2 text-sm font-semibold">Clear all</Link>
          </div>
        </form>
      </details>

      {!page ? (
        <p className="sheet mt-8 max-w-xl p-6 font-serif text-lg">The server isn&apos;t reachable. Refresh in a moment.</p>
      ) : page.items.length === 0 ? (
        <div className="sheet mt-8 max-w-xl p-6">
          <h2 className="text-xl font-bold">No questions here yet</h2>
          <p className="mt-1 font-serif text-lg leading-7">
            Be the first. <Link href="/community/ask" className="link-underline font-display font-semibold">Ask a question</Link>
            {extra > 0 && <> or <Link href="/community" className="link-underline font-display font-semibold">clear the filters</Link></>}.
          </p>
        </div>
      ) : (
        <>
          <p className="mt-8 text-sm font-semibold text-ink-soft">{page.total} {page.total === 1 ? "question" : "questions"}</p>
          <ul className="mt-2 grid gap-x-12 lg:grid-cols-2">
            {page.items.map((q) => <QuestionRow key={q.id} q={q} />)}
          </ul>
        </>
      )}
      {!me && (
        <p className="mt-10 font-serif text-lg">
          <Link href="/signup" className="link-underline font-display font-bold">Sign up</Link> free to ask and answer.
        </p>
      )}
    </div>
  );
}
