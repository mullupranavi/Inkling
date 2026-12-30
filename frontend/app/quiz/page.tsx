import Link from "next/link";
import { QuizForm } from "@/components/QuizForm";
import { getMe, tryAuth } from "@/lib/session";
import type { Quiz } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: "Weekly quiz · Inkling" };

export default async function QuizPage() {
  const [quiz, me] = await Promise.all([tryAuth<Quiz>("/quiz/current"), getMe()]);
  return (
    <div className="mx-auto max-w-3xl pt-10 sm:pt-14">
      <h1 className="text-[clamp(2.4rem,7vw,4.4rem)] font-extrabold leading-[0.9] tracking-[-0.04em]" style={{ fontStretch: "75%" }}>
        The weekly quiz
      </h1>
      {quiz ? (
        <>
          <p className="mt-3 max-w-prose font-serif text-xl leading-8 text-ink-soft">
            Five questions on this week&apos;s top stories. One try each week
            {quiz.participants > 0 && `; ${quiz.participants} ${quiz.participants === 1 ? "person has" : "people have"} taken it so far`}.
          </p>
          <div className="mt-10">
            <QuizForm quiz={quiz} loggedIn={!!me} />
          </div>
        </>
      ) : (
        <div className="sheet mt-8 p-6">
          <h2 className="text-xl font-bold">This week&apos;s quiz isn&apos;t ready</h2>
          <p className="mt-1 font-serif text-lg leading-7">
            It needs at least five stories from this week. Read{" "}
            <Link href="/" className="link-underline font-display font-semibold">today&apos;s digest</Link> and check back after the next update.
          </p>
        </div>
      )}
    </div>
  );
}
