"use client";

import { useRef, useState } from "react";
import type { LearnCard, Level } from "@/lib/types";
import { host } from "@/lib/format";

const LEVELS: { id: Level; label: string; hint: string }[] = [
  { id: "beginner", label: "Beginner", hint: "No background needed" },
  { id: "intermediate", label: "Intermediate", hint: "After DSA, OS, DBMS" },
  { id: "advanced", label: "Advanced", hint: "Trade-offs and scale" },
];

const RESOURCE_LABEL = { docs: "Docs", video: "Video", article: "Article", course: "Course" };

/** The learn card under a story: one concept explained at three levels, plus a resource, task and interview points. */
export function LearnPanel({ initial, highlight }: { initial: LearnCard; highlight: string }) {
  const [cards, setCards] = useState<Partial<Record<Level, LearnCard>>>({ [initial.level]: initial });
  const [level, setLevel] = useState<Level>(initial.level);
  const [error, setError] = useState<string>();
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const card = cards[level] ?? cards[initial.level]!;
  const loading = !cards[level];

  async function choose(next: Level) {
    setLevel(next);
    setError(undefined);
    if (cards[next]) return;
    try {
      const res = await fetch(`/api/stories/${initial.story_id}/learn?level=${next}`);
      if (!res.ok) throw new Error();
      const data: LearnCard = await res.json();
      setCards((c) => ({ ...c, [next]: data }));
    } catch {
      setError("Couldn't load this level. Try again.");
      setLevel(level);
    }
  }

  function onKey(e: React.KeyboardEvent, i: number) {
    const dir = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!dir) return;
    const next = (i + dir + LEVELS.length) % LEVELS.length;
    tabs.current[next]?.focus();
    choose(LEVELS[next].id);
  }

  return (
    <section aria-labelledby="learn-h" className="rounded-[14px] border-2 border-ink bg-white">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b-2 border-ink p-6 pb-5 sm:p-8 sm:pb-6">
        <div>
          <h2 id="learn-h" className="text-[1.6rem] font-extrabold leading-tight tracking-[-0.02em]">Learn from this story</h2>
          <p className="mt-1 text-ink-soft">
            Key idea: <span className="mark font-bold text-ink" style={{ ["--hl" as string]: highlight }}>{card.concept}</span>
          </p>
        </div>
        <div role="tablist" aria-label="Explanation level" className="flex rounded-full border-2 border-ink bg-paper p-1">
          {LEVELS.map((l, i) => (
            <button
              key={l.id}
              ref={(el) => { tabs.current[i] = el; }}
              role="tab"
              id={`tab-${l.id}`}
              aria-selected={level === l.id}
              aria-controls="learn-panel"
              tabIndex={level === l.id ? 0 : -1}
              title={l.hint}
              onClick={() => choose(l.id)}
              onKeyDown={(e) => onKey(e, i)}
              className={`rounded-full px-3.5 py-1.5 text-sm font-bold transition-colors sm:px-4 ${level === l.id ? "bg-ink text-white" : "hover:bg-white"}`}
            >
              {l.label}
            </button>
          ))}
        </div>
      </div>

      <div id="learn-panel" role="tabpanel" aria-labelledby={`tab-${level}`} aria-busy={loading} className="grid gap-8 p-6 sm:p-8">
        <div className={`space-y-6 transition-opacity ${loading ? "opacity-40" : ""}`}>
          <p className="font-serif text-[1.15rem] leading-8">{card.explanation}</p>
          {error && <p role="alert" className="font-semibold text-pulse">{error}</p>}
          <div>
            <h3 className="font-extrabold">Say it in an interview</h3>
            <ul className="mt-2 space-y-2">
              {card.interview_points.map((pt) => (
                <li key={pt} className="flex gap-3 font-serif text-[1.05rem] leading-7">
                  <span className="mt-2.5 h-2 w-2 shrink-0 rounded-full bg-pulse" aria-hidden />
                  {pt}
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="space-y-5">
          <div className="rounded-xl border-2 border-ink p-4" style={{ background: highlight }}>
            <p className="text-sm font-bold">Try it: {card.task_minutes} minutes</p>
            <p className="mt-1.5 font-serif text-[1.05rem] leading-7">{card.task}</p>
          </div>
          <a
            href={card.resource_url}
            target="_blank"
            rel="noopener noreferrer"
            className="group block rounded-xl border-2 border-ink bg-white p-4 transition-transform hover:-translate-y-0.5"
          >
            <p className="text-sm font-bold text-ink-soft">Free {RESOURCE_LABEL[card.resource_type].toLowerCase()} at {host(card.resource_url)}</p>
            <p className="mt-0.5 text-lg font-extrabold leading-snug group-hover:underline group-hover:decoration-pulse group-hover:decoration-2 group-hover:underline-offset-4">
              {card.resource_title}
            </p>
          </a>
          {card.generic && (
            <p className="text-sm text-ink-soft">
              This is a general card for the topic. With an AI key set, each story gets a card written about it.
            </p>
          )}
        </div>
      </div>
    </section>
  );
}
