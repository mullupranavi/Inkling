import Link from "next/link";
import { notFound } from "next/navigation";
import { AnswerForm, HelpfulButton, ReportButton } from "@/components/AnswerActions";
import { Byline, QuestionRow } from "@/components/CommunityBits";
import { timeAgo } from "@/lib/format";
import { getMe, tryAuth } from "@/lib/session";
import type { QuestionDetail } from "@/lib/types";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const q = /^\d+$/.test(id) ? await tryAuth<QuestionDetail>(`/questions/${id}`) : null;
  return { title: q ? `${q.title} · Inkling` : "Question · Inkling" };
}

export default async function QuestionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  const [q, me] = await Promise.all([tryAuth<QuestionDetail>(`/questions/${id}`), getMe()]);
  if (!q) notFound();

  const canPost = !!me && me.verified && !q.mine;
  return (
    <div className="pt-10 sm:pt-14">
      <Link href="/community" className="link-underline text-sm font-semibold">Ask Community</Link>
      <div className="mt-6 grid gap-12 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <div>
          {q.hidden && (
            <p className="mb-5 rounded-xl border-2 border-pulse bg-[#FFE8EC] px-4 py-3 font-semibold">This question is hidden while an admin reviews reports.</p>
          )}
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="rounded-full border-[1.5px] border-ink bg-white px-2.5 font-bold leading-6">{q.topic_label}</span>
            {q.company && (
              <Link href={`/companies/${q.company.slug}`} className="rounded-md border-[1.5px] border-ink/40 bg-paper px-2 font-bold leading-6 hover:bg-white">{q.company.name}</Link>
            )}
            <span className={`rounded-full px-2.5 font-bold leading-6 ${q.status === "answered" ? "bg-hl-career" : "bg-hl-dsa"}`}>
              {q.status === "answered" ? "Answered" : "Waiting for answers"}
            </span>
          </div>
          <h1 className="mt-4 text-[clamp(1.9rem,4.5vw,3rem)] font-extrabold leading-[1.05] tracking-[-0.03em]">{q.title}</h1>
          {q.body && <p className="mt-4 max-w-[65ch] whitespace-pre-line font-serif text-[1.15rem] leading-8">{q.body}</p>}
          <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-ink-soft">
            <span><Byline person={q.author} small /> <span className="ml-1">asked {timeAgo(q.created_at)}</span></span>
            <span>Asked to <span className="font-semibold text-ink">{q.target_text.charAt(0).toLowerCase() + q.target_text.slice(1)}</span></span>
            {me && !q.mine && <ReportButton type="question" id={q.id} />}
          </div>

          <section className="mt-10" aria-labelledby="answers-h">
            <h2 id="answers-h" className="text-2xl font-extrabold tracking-[-0.02em]">
              {q.answers.length === 0 ? "No answers yet" : `${q.answers.length} ${q.answers.length === 1 ? "answer" : "answers"}`}
            </h2>
            {q.answers.length === 0 && (
              <p className="mt-2 font-serif text-lg text-ink-soft">
                We&apos;ve notified {q.target_text.toLowerCase() === "anyone" ? "everyone who can answer" : q.target_text.toLowerCase()}. Answers arrive in your inbox.
              </p>
            )}
            <ol className="mt-3">
              {q.answers.map((a, i) => (
                <li key={a.id} id={`a-${a.id}`} className={`scroll-mt-6 border-t-2 border-ink/80 py-6 ${i === 0 && a.helpful_votes > 0 ? "relative" : ""}`}>
                  <div className="flex flex-wrap items-center gap-2">
                    <Byline person={a.author} />
                    <span className="text-sm text-ink-soft">{timeAgo(a.created_at)}{a.via === "telegram" && ", from Telegram"}</span>
                    {i === 0 && a.helpful_votes >= 2 && <span className="mark text-sm font-bold" style={{ ["--hl" as string]: "#94E6B8" }}>Most helpful</span>}
                  </div>
                  <p className="mt-3 max-w-[68ch] whitespace-pre-line font-serif text-[1.1rem] leading-8">{a.body}</p>
                  <div className="mt-3 flex flex-wrap items-center gap-4">
                    {me ? <HelpfulButton id={a.id} count={a.helpful_votes} voted={a.voted} disabled={a.mine} /> :
                      <span className="text-sm font-semibold text-ink-soft">{a.helpful_votes} found this helpful</span>}
                    {me && !a.mine && <ReportButton type="answer" id={a.id} />}
                  </div>
                </li>
              ))}
            </ol>
          </section>

          <section className="sheet mt-8 p-6 sm:p-8">
            {canPost ? (
              <AnswerForm
                questionId={q.id}
                note={q.can_answer ? `You're one of the people this was asked to.` : `This was asked to ${q.target_text.toLowerCase()}, but any verified member can answer.`}
              />
            ) : q.mine ? (
              <p className="font-serif text-lg">This is your question. You&apos;ll find new answers in your <Link href="/inbox" className="link-underline font-display font-semibold">inbox</Link>.</p>
            ) : me ? (
              <p className="font-serif text-lg">Verify your account on <Link href="/me" className="link-underline font-display font-semibold">your profile</Link> to answer.</p>
            ) : (
              <p className="font-serif text-lg"><Link href="/signup" className="link-underline font-display font-semibold">Sign up</Link> free to answer.</p>
            )}
          </section>
        </div>

        {q.similar.length > 0 && (
          <aside className="h-fit lg:sticky lg:top-6">
            <h2 className="text-lg font-extrabold">Similar questions</h2>
            <ul className="mt-2">{q.similar.map((s) => <QuestionRow key={s.id} q={s} />)}</ul>
          </aside>
        )}
      </div>
    </div>
  );
}
