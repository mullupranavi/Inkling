import Link from "next/link";
import { Fragment } from "react";
import { authFetch } from "@/lib/session";
import type { SearchResult } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: "Community search · Inkling" };

/** Turn "... [1][3]" into superscript links to the cited answers. */
function WithCitations({ text, result }: { text: string; result: SearchResult }) {
  const byN = new Map(result.citations.map((c) => [c.n, c]));
  return (
    <>
      {text.split(/(\[\d+\])/g).map((part, i) => {
        const m = part.match(/^\[(\d+)\]$/);
        const c = m ? byN.get(Number(m[1])) : undefined;
        if (!c) return <Fragment key={i}>{part}</Fragment>;
        return (
          <a
            key={i}
            href={`#src-${c.n}`}
            className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full border-[1.5px] border-ink bg-hl-dsa px-1 align-[0.2em] font-display text-[0.7rem] font-black leading-none no-underline"
            aria-label={`Source ${c.n}`}
          >
            {c.n}
          </a>
        );
      })}
    </>
  );
}

export default async function SearchPage({ searchParams }: { searchParams: Promise<{ q?: string; answered_by?: string }> }) {
  const { q, answered_by } = await searchParams;
  const query = q?.trim().slice(0, 300) ?? "";
  let result: SearchResult | null = null;
  let error: string | null = null;
  if (query.length >= 3) {
    try {
      result = await authFetch<SearchResult>("/community/search", {
        method: "POST",
        body: JSON.stringify({ query, answered_by: answered_by || null }),
      });
    } catch (e) {
      error = e instanceof Error ? e.message : "Search failed. Try again.";
    }
  }
  const askHref = `/community/ask?title=${encodeURIComponent(query)}`;

  return (
    <div className="mx-auto max-w-3xl pt-10 sm:pt-14">
      <Link href="/community" className="link-underline text-sm font-semibold">Back to Ask Community</Link>
      <form action="/community/search" className="mt-5 flex flex-col gap-2 sm:flex-row">
        <label htmlFor="q" className="sr-only">Search community answers</label>
        <input id="q" name="q" defaultValue={query} required minLength={3} className="w-full rounded-full border-2 border-ink bg-white px-4 py-2.5 text-lg font-semibold" />
        <select name="answered_by" defaultValue={answered_by ?? ""} aria-label="Answers from" className="rounded-full border-2 border-ink bg-white px-4 py-2.5 font-semibold">
          <option value="">From anyone</option>
          <option value="alumni">From alumni</option>
          <option value="students">From students</option>
        </select>
        <button className="rounded-full border-2 border-ink bg-ink px-5 py-2.5 font-bold text-white">Search</button>
      </form>

      {error && <p className="sheet mt-8 p-6 font-serif text-lg">{error}</p>}
      {result && !result.found && (
        <section className="sheet mt-8 p-6 sm:p-8">
          <h1 className="text-[1.8rem] font-extrabold leading-tight tracking-[-0.02em]">No one has answered this yet</h1>
          <p className="mt-2 font-serif text-lg leading-7 text-ink-soft">
            Nothing in the community answers matches “{query}”{answered_by && ` from ${answered_by}`}. Ask it, and the people
            who can answer will be notified.
          </p>
          <Link href={askHref} className="mt-5 inline-block rounded-full border-2 border-ink bg-pulse px-5 py-2.5 font-bold text-white shadow-[3px_3px_0_0_#13203B]">
            Post this as a question
          </Link>
        </section>
      )}
      {result?.found && result.answer && (
        <>
          <section className="sheet mt-8 p-6 sm:p-8" aria-labelledby="ans-h">
            <h1 id="ans-h" className="text-sm font-bold text-ink-soft">What the community said</h1>
            <p className="mt-2 font-serif text-[1.25rem] leading-9"><WithCitations text={result.answer} result={result} /></p>
            <p className="mt-4 text-sm text-ink-soft">
              {result.model === "extractive"
                ? "Quoted directly from the answers below."
                : "Summarised by AI from the answers below only. Check the sources before relying on it."}
            </p>
          </section>
          <section className="mt-10">
            <h2 className="text-2xl font-extrabold tracking-[-0.02em]">Sources</h2>
            <ol className="mt-3">
              {result.citations.map((c) => (
                <li key={c.n} id={`src-${c.n}`} className="grid scroll-mt-6 grid-cols-[2rem_1fr] gap-3 border-t-2 border-ink/80 py-4">
                  <span className="grid h-7 w-7 place-items-center rounded-full border-2 border-ink bg-hl-dsa text-sm font-black">{c.n}</span>
                  <div>
                    <p className="font-bold">{c.author}{c.helpful_votes > 0 && <span className="font-semibold text-ink-soft">, {c.helpful_votes} found it helpful</span>}</p>
                    <p className="mt-1 font-serif text-[1.05rem] leading-7">{c.excerpt}{c.excerpt.length >= 280 && "…"}</p>
                    <Link href={`/questions/${c.question_id}#a-${c.answer_id}`} className="link-underline mt-1 inline-block text-sm font-semibold">
                      On “{c.question_title}”
                    </Link>
                  </div>
                </li>
              ))}
            </ol>
          </section>
          <p className="mt-8 font-serif text-lg">
            Not quite it? <Link href={askHref} className="link-underline font-display font-bold">Ask your own question</Link>
          </p>
        </>
      )}
    </div>
  );
}
