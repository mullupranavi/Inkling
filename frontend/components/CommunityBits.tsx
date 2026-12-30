import Link from "next/link";
import type { Person, Question } from "@/lib/types";
import { timeAgo } from "@/lib/format";

/** Name + badge, e.g. "Ravi Kumar  Alumni 2025 · IIT Madras · Zscaler". Verified and helper badges show as marks. */
export function Byline({ person, small }: { person: Person; small?: boolean }) {
  return (
    <span className={`inline-flex flex-wrap items-center gap-x-2 gap-y-1 ${small ? "text-sm" : ""}`}>
      <span className="font-bold">{person.name}</span>
      {person.badge && (
        <span className={`rounded-full border-[1.5px] border-ink px-2 text-[0.78rem] font-bold leading-5 ${person.type === "alumni" ? "bg-hl-cloud" : "bg-paper"}`}>
          {person.badge}
        </span>
      )}
      {(person.badges.includes("Verified alumni") || person.badges.includes("Verified student")) && (
        <span className="rounded-full border-[1.5px] border-ink bg-hl-career px-2 text-[0.72rem] font-bold leading-5" title={person.badges.includes("Verified alumni") ? "Verified alumni" : "Verified student"}>
          Verified
        </span>
      )}
      {person.badges.includes("Top Helper") ? (
        <span className="rounded-full bg-pulse px-2 text-[0.72rem] font-bold leading-5 text-white">Top Helper</span>
      ) : person.badges.includes("Helper") ? (
        <span className="rounded-full bg-ink px-2 text-[0.72rem] font-bold leading-5 text-white">Helper</span>
      ) : null}
    </span>
  );
}

/** One question in a list: answer count on the left, the question and who it's for on the right. */
export function QuestionRow({ q }: { q: Question }) {
  const answered = q.answer_count > 0;
  return (
    <li className="grid grid-cols-[4.2rem_1fr] gap-4 border-t-2 border-ink/80 py-5">
      <div
        className={`flex h-[4.2rem] flex-col items-center justify-center rounded-xl border-2 border-ink text-center ${answered ? "bg-hl-career" : "bg-white"}`}
        aria-label={`${q.answer_count} answers`}
      >
        <span className="text-[1.6rem] font-extrabold leading-none tabular-nums">{q.answer_count}</span>
        <span className="text-[0.7rem] font-bold">{q.answer_count === 1 ? "answer" : "answers"}</span>
      </div>
      <div className="min-w-0 space-y-1.5">
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="rounded-full border-[1.5px] border-ink bg-white px-2 font-bold leading-5">{q.topic_label}</span>
          {q.company && (
            <Link href={`/companies/${q.company.slug}`} className="rounded-md border-[1.5px] border-ink/40 bg-paper px-2 font-bold leading-5 hover:bg-white">
              {q.company.name}
            </Link>
          )}
          <span className="text-ink-soft">For {q.target_text.charAt(0).toLowerCase() + q.target_text.slice(1)}</span>
        </div>
        <h3 className="text-[1.2rem] font-bold leading-snug tracking-[-0.01em]">
          <Link href={`/questions/${q.id}`} className="hover:text-ink-soft">{q.title}</Link>
        </h3>
        <p className="text-sm text-ink-soft">
          <Byline person={q.author} small /> <span className="ml-1">asked {timeAgo(q.created_at)}</span>
          {q.answered_by_alumni > 0 && <span className="ml-2 font-semibold text-ink">Alumni answered</span>}
        </p>
      </div>
    </li>
  );
}
