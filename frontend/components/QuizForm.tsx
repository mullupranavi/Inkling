"use client";

import Link from "next/link";
import { useState } from "react";
import { submitQuiz } from "@/app/actions";
import type { Quiz, QuizAttempt } from "@/lib/types";
import { Button, ErrorNote } from "./ui";

const LETTERS = ["A", "B", "C", "D"];

export function QuizForm({ quiz, loggedIn }: { quiz: Quiz; loggedIn: boolean }) {
  const [answers, setAnswers] = useState<(number | null)[]>(quiz.attempt?.results.map((r) => r.your_answer) ?? quiz.questions.map(() => null));
  const [result, setResult] = useState<QuizAttempt | null>(quiz.attempt);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const answered = answers.filter((a) => a !== null).length;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    const res = await submitQuiz(quiz.id, answers);
    setBusy(false);
    if (!res.ok) return setError(res.error);
    setResult(res.data!);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <form onSubmit={submit}>
      {result && (
        <div className="sheet mb-10 flex flex-wrap items-center gap-6 p-6 sm:p-8" role="status">
          <p className="text-[5rem] font-extrabold leading-none tracking-[-0.05em] tabular-nums" style={{ fontStretch: "75%" }}>
            {result.score}<span className="text-ink-faint">/{result.total}</span>
          </p>
          <div>
            <p className="text-2xl font-extrabold">
              {result.score === result.total ? "A perfect week." : result.score >= 3 ? "Nicely read." : "Good start."}
            </p>
            <p className="font-serif text-lg text-ink-soft">The answers and the reasons are below. A new quiz arrives every Monday.</p>
          </div>
        </div>
      )}

      <ol className="space-y-10">
        {quiz.questions.map((q, qi) => {
          const r = result?.results[qi];
          return (
            <li key={qi}>
              <fieldset>
                <legend className="w-full">
                  <span className="text-sm font-bold text-ink-soft">Question {qi + 1} of {quiz.questions.length}</span>
                  <span className="mt-1 block text-[1.35rem] font-bold leading-snug tracking-[-0.01em]">{q.question}</span>
                </legend>
                <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
                  {q.options.map((opt, oi) => {
                    const chosen = answers[qi] === oi;
                    const isRight = r && oi === r.correct_index;
                    const isWrongPick = r && chosen && !r.correct;
                    const bg = isRight ? "#94E6B8" : isWrongPick ? "#FFA8BF" : chosen ? "#FFE066" : "#fff";
                    return (
                      <label
                        key={oi}
                        className={`flex items-start gap-3 rounded-xl border-2 border-ink p-3.5 font-semibold has-[:focus-visible]:outline has-[:focus-visible]:outline-[3px] has-[:focus-visible]:outline-pulse ${result ? "" : "cursor-pointer hover:-translate-y-0.5"} transition-transform`}
                        style={{ background: bg }}
                      >
                        <input
                          type="radio"
                          name={`q${qi}`}
                          className="sr-only"
                          checked={chosen}
                          disabled={!!result}
                          onChange={() => setAnswers((a) => a.map((v, i) => (i === qi ? oi : v)))}
                        />
                        <span className={`grid h-7 w-7 shrink-0 place-items-center rounded-full border-2 border-ink text-sm font-black ${chosen ? "bg-ink text-white" : "bg-white"}`}>
                          {LETTERS[oi]}
                        </span>
                        <span className="pt-0.5">
                          {opt}
                          {isRight && <span className="sr-only"> (correct answer)</span>}
                          {isWrongPick && <span className="sr-only"> (your answer, incorrect)</span>}
                        </span>
                      </label>
                    );
                  })}
                </div>
                {r && (
                  <p className="mt-3 font-serif text-[1.05rem] leading-7">
                    <span className="font-display font-bold">{r.correct ? "Right. " : r.your_answer === null ? "Skipped. " : "Not quite. "}</span>
                    {r.explanation}{" "}
                    <Link href={`/stories/${q.story_id}`} className="link-underline font-display text-sm font-semibold">Read the story</Link>
                  </p>
                )}
              </fieldset>
            </li>
          );
        })}
      </ol>

      {!result && (
        <div className="sticky bottom-4 mt-10 flex flex-wrap items-center gap-4 rounded-full border-2 border-ink bg-white/95 p-2 pl-5 backdrop-blur">
          <p className="font-semibold">{answered} of {quiz.questions.length} answered</p>
          <div className="ml-auto">
            {loggedIn ? (
              <Button busy={busy} disabled={answered === 0}>Check my answers</Button>
            ) : (
              <Link href="/signup" className="inline-block rounded-full border-2 border-ink bg-pulse px-5 py-2.5 font-bold text-white">
                Sign up to check answers
              </Link>
            )}
          </div>
          {error && <div className="w-full"><ErrorNote>{error}</ErrorNote></div>}
        </div>
      )}
    </form>
  );
}
