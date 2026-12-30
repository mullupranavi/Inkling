import Link from "next/link";
import { redirect } from "next/navigation";
import { Byline, QuestionRow } from "@/components/CommunityBits";
import { timeAgo } from "@/lib/format";
import { getMe, tryAuth } from "@/lib/session";
import type { Inbox } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: "Inbox · Inkling" };

export default async function InboxPage() {
  const me = await getMe();
  if (!me) redirect("/login");
  const inbox = await tryAuth<Inbox>("/inbox");

  return (
    <div className="pt-10 sm:pt-14">
      <h1 className="text-[clamp(2.4rem,7vw,4.4rem)] font-extrabold leading-[0.9] tracking-[-0.04em]" style={{ fontStretch: "75%" }}>Inbox</h1>
      {!inbox ? (
        <p className="sheet mt-8 max-w-xl p-6 font-serif text-lg">The server isn&apos;t reachable. Refresh in a moment.</p>
      ) : (
        <div className="mt-8 grid gap-12 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
          <section aria-labelledby="ta">
            <h2 id="ta" className="text-2xl font-extrabold tracking-[-0.02em]">Questions you can answer</h2>
            <p className="mt-1 font-serif text-lg text-ink-soft">Asked to people like you{me.badge ? ` (${me.badge})` : ""}. Unanswered first.</p>
            {!me.verified ? (
              <p className="mt-4 font-serif text-lg">Verify your account on <Link href="/me" className="link-underline font-display font-semibold">your profile</Link> to receive questions.</p>
            ) : inbox.to_answer.length === 0 ? (
              <p className="mt-4 font-serif text-lg">Nothing waiting for you right now. Browse <Link href="/community" className="link-underline font-display font-semibold">all questions</Link>.</p>
            ) : (
              <ul className="mt-3">{inbox.to_answer.map((q) => <QuestionRow key={q.id} q={q} />)}</ul>
            )}
          </section>
          <section aria-labelledby="am">
            <h2 id="am" className="text-2xl font-extrabold tracking-[-0.02em]">Answers to your questions</h2>
            {inbox.answers_to_mine.length === 0 ? (
              <p className="mt-3 font-serif text-lg text-ink-soft">
                None yet. <Link href="/community/ask" className="link-underline font-display font-semibold">Ask a question</Link> and answers will show up here.
              </p>
            ) : (
              <ul className="mt-3">
                {inbox.answers_to_mine.map((a) => (
                  <li key={a.answer_id} className="border-t-2 border-ink/80 py-4">
                    <div className="flex flex-wrap items-center gap-2">
                      {!a.seen && <span className="h-2.5 w-2.5 rounded-full bg-pulse" aria-label="New" />}
                      <Byline person={a.author} small />
                      <span className="text-sm text-ink-soft">{timeAgo(a.created_at)}</span>
                    </div>
                    <Link href={`/questions/${a.question_id}#a-${a.answer_id}`} className="mt-1 block font-bold hover:text-ink-soft">{a.question_title}</Link>
                    <p className="mt-1 line-clamp-3 font-serif leading-7">{a.excerpt}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
