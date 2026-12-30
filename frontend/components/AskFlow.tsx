"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { findSimilar, postQuestion, rewriteQuestion } from "@/app/actions";
import { TOPICS, WHO, YEARS } from "@/lib/community";
import type { CompanySummary, Me, Options, SimilarHit, Topic, Who, YearFilter } from "@/lib/types";
import { Byline } from "./CommunityBits";
import { Button, ErrorNote, Field, Input, Select, inputClass } from "./ui";

type Step = "write" | "similar" | "clarify" | "audience";
const STEPS: Step[] = ["write", "similar", "clarify", "audience"];
const STEP_LABEL: Record<Step, string> = { write: "Write", similar: "Already asked?", clarify: "Make it clear", audience: "Who answers" };

/** Ask flow: write → similar-question check → AI rewrite (confirm or edit) → choose who answers → post. */
export function AskFlow({ me, options, companies, initial }: { me: Me; options: Options; companies: CompanySummary[]; initial: { title?: string; company?: number } }) {
  const router = useRouter();
  const isStudent = me.profile?.type === "student";
  const [step, setStep] = useState<Step>("write");
  const [title, setTitle] = useState(initial.title ?? "");
  const [body, setBody] = useState("");
  const [topic, setTopic] = useState<Topic>(initial.company ? "internships" : "other");
  const [companyId, setCompanyId] = useState<number | null>(initial.company ?? null);
  const [similar, setSimilar] = useState<SimilarHit[]>([]);
  const [suggestion, setSuggestion] = useState<{ title: string; body: string; changed: boolean } | null>(null);
  const [who, setWho] = useState<Who>("anyone");
  const [year, setYear] = useState<YearFilter | "">("");
  const [branch, setBranch] = useState("");
  const [campus, setCampus] = useState("");
  const [collegeOnly, setCollegeOnly] = useState(false);
  const myCampuses = options.colleges.find((c) => c.id === me.college_id)?.campuses ?? [];
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function checkSimilar(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    const res = await findSimilar(title, body);
    setBusy(false);
    if (!res.ok) return setError(res.error);
    setSimilar(res.data!);
    if (res.data!.length) setStep("similar");
    else await clarify();
  }

  async function clarify() {
    setBusy(true);
    setError(undefined);
    const res = await rewriteQuestion({ title, body, topic, company_id: companyId });
    setBusy(false);
    if (!res.ok) return setError(res.error);
    setSuggestion(res.data!);
    setStep(res.data!.changed ? "clarify" : "audience");
  }

  async function post() {
    setBusy(true);
    setError(undefined);
    const res = await postQuestion({
      title, body, topic, company_id: companyId, target_who: who, target_year: year || null,
      target_branch: branch || null, target_campus_id: campus ? Number(campus) : null,
      target_college_only: collegeOnly || !!campus,
    });
    setBusy(false);
    if (!res.ok) return setError(res.error);
    router.push(`/questions/${res.data!.id}`);
  }

  const campusName = myCampuses.find((c) => String(c.id) === campus)?.name;
  const audience = [
    who === "anyone" ? (year ? YEARS[year as YearFilter] + " students" : "Anyone") : WHO[who],
    branch && `in ${branch}`,
    campusName && `at ${campusName}`,
    collegeOnly || campusName ? `from ${me.college}` : "from any college",
  ].filter(Boolean).join(" ");

  return (
    <div>
      <ol className="mb-8 grid grid-cols-4 gap-2" aria-label="Progress">
        {STEPS.map((s, i) => {
          const at = STEPS.indexOf(step);
          return (
            <li key={s} aria-current={s === step ? "step" : undefined} className="space-y-1.5">
              <div className={`h-2.5 rounded-full border-2 border-ink ${i < at ? "bg-ink" : i === at ? "bg-pulse" : "bg-white"}`} />
              <p className={`text-[0.8rem] font-bold leading-tight ${s === step ? "" : "text-ink-faint"}`}>{STEP_LABEL[s]}</p>
            </li>
          );
        })}
      </ol>

      {step === "write" && (
        <form onSubmit={checkSimilar} className="space-y-5">
          <Field label="Your question" htmlFor="qt" hint="One clear question works best.">
            <Input id="qt" required minLength={10} maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. How should I prepare for the Zscaler internship OA?" />
          </Field>
          <Field label="Details (optional)" htmlFor="qb" hint="Your situation, what you've tried, what you're unsure about.">
            <textarea id="qb" rows={4} maxLength={4000} value={body} onChange={(e) => setBody(e.target.value)} className={`${inputClass} font-serif font-normal leading-7`} />
          </Field>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Topic" htmlFor="qtopic">
              <Select id="qtopic" value={topic} onChange={(e) => setTopic(e.target.value as Topic)}>
                {Object.entries(TOPICS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </Select>
            </Field>
            <Field label="Company (optional)" htmlFor="qco">
              <Select id="qco" value={companyId ?? ""} onChange={(e) => setCompanyId(e.target.value ? Number(e.target.value) : null)}>
                <option value="">None</option>
                {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            </Field>
          </div>
          <ErrorNote>{error}</ErrorNote>
          <Button variant="ink" busy={busy} disabled={title.trim().length < 10}>Continue</Button>
        </form>
      )}

      {step === "similar" && (
        <div className="space-y-5">
          <h2 className="text-[1.6rem] font-extrabold leading-tight tracking-[-0.02em]">These look similar. Is your answer here?</h2>
          <ul className="space-y-4">
            {similar.map(({ question: q, top_answer: a }) => (
              <li key={q.id} className="rounded-[14px] border-2 border-ink bg-white p-4">
                <Link href={`/questions/${q.id}`} target="_blank" className="text-lg font-bold hover:text-ink-soft">{q.title}</Link>
                <p className="text-sm text-ink-soft">{q.answer_count} {q.answer_count === 1 ? "answer" : "answers"}, for {q.target_text.toLowerCase()}</p>
                {a && (
                  <div className="mt-3 border-l-4 border-hl-career pl-3">
                    <Byline person={a.author} small />
                    <p className="mt-1 line-clamp-3 font-serif leading-7">{a.body}</p>
                  </div>
                )}
              </li>
            ))}
          </ul>
          <ErrorNote>{error}</ErrorNote>
          <div className="flex flex-wrap gap-3">
            <Button variant="ink" busy={busy} onClick={clarify}>My question is different</Button>
            <Button variant="plain" onClick={() => setStep("write")}>Edit my question</Button>
          </div>
        </div>
      )}

      {step === "clarify" && suggestion && (
        <div className="space-y-5">
          <h2 className="text-[1.6rem] font-extrabold leading-tight tracking-[-0.02em]">A clearer way to ask it</h2>
          <p className="font-serif text-lg leading-7 text-ink-soft">Specific questions get answered faster. Use the suggestion, edit it, or keep yours.</p>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-[14px] border-2 border-dashed border-ink/50 p-4">
              <p className="text-sm font-bold text-ink-soft">You wrote</p>
              <p className="mt-1 text-lg font-bold">{title}</p>
            </div>
            <div className="rounded-[14px] border-2 border-ink bg-hl-dsa p-4">
              <label htmlFor="sug" className="text-sm font-bold">Suggested (you can edit)</label>
              <textarea id="sug" rows={4} value={suggestion.title} maxLength={200}
                onChange={(e) => setSuggestion({ ...suggestion, title: e.target.value })}
                className="mt-1 w-full resize-none bg-transparent text-lg font-bold leading-snug outline-none" />
            </div>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button variant="ink" onClick={() => { setTitle(suggestion.title); if (suggestion.body) setBody(suggestion.body); setStep("audience"); }}>
              Use the suggestion
            </Button>
            <Button variant="plain" onClick={() => setStep("audience")}>Keep mine</Button>
          </div>
        </div>
      )}

      {step === "audience" && (
        <div className="space-y-6">
          <div>
            <p className="text-sm font-bold text-ink-soft">Your question</p>
            <p className="text-xl font-extrabold leading-snug">{title}</p>
          </div>
          <fieldset>
            <legend className="mb-2 font-bold">Who should answer?</legend>
            <div className="flex flex-wrap gap-2" role="radiogroup">
              {(Object.keys(WHO) as Who[]).map((w) => {
                const disabled = !isStudent && (w === "peers" || w === "seniors");
                return (
                  <button key={w} type="button" role="radio" aria-checked={who === w} disabled={disabled}
                    onClick={() => { setWho(w); if (w === "alumni") setYear(""); }}
                    className={`rounded-full border-2 border-ink px-4 py-2 font-semibold disabled:opacity-30 ${who === w ? "bg-ink text-white" : "bg-white hover:bg-paper"}`}>
                    {WHO[w]}
                  </button>
                );
              })}
            </div>
          </fieldset>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="Year (optional)" htmlFor="ty">
              <Select id="ty" value={year} onChange={(e) => setYear(e.target.value as YearFilter | "")} disabled={who === "peers" || who === "seniors" || who === "alumni"}>
                <option value="">Any</option>
                {Object.entries(YEARS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </Select>
            </Field>
            <Field label="Branch (optional)" htmlFor="tb">
              <Select id="tb" value={branch} onChange={(e) => setBranch(e.target.value)}>
                <option value="">Any</option>
                {options.branches.map((b) => <option key={b}>{b}</option>)}
              </Select>
            </Field>
            <Field label="Campus (optional)" htmlFor="tc">
              <Select id="tc" value={campus} onChange={(e) => setCampus(e.target.value)}>
                <option value="">Any</option>
                {myCampuses.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            </Field>
          </div>
          <label className="flex items-start gap-3 rounded-xl border-2 border-ink bg-white p-3.5 has-[:focus-visible]:outline has-[:focus-visible]:outline-[3px] has-[:focus-visible]:outline-pulse">
            <input type="checkbox" checked={collegeOnly || !!campus} disabled={!!campus} onChange={(e) => setCollegeOnly(e.target.checked)} className="mt-1 h-4 w-4 accent-[#13203B]" />
            <span>
              <span className="block font-bold">Only people from {me.college}</span>
              <span className="block text-sm text-ink-soft">Off by default, so students and alumni from every college can help. Turn it on for questions about your own campus.</span>
            </span>
          </label>
          <p className="rounded-xl border-2 border-ink bg-paper px-4 py-3 font-semibold">We&apos;ll notify: {audience}.</p>
          <p className="text-sm text-ink-soft">
            Please don&apos;t ask for, or share, interview questions that candidates agreed to keep confidential (NDA). Ask about
            the process, topics and preparation instead.
          </p>
          <ErrorNote>{error}</ErrorNote>
          <div className="flex flex-wrap gap-3">
            <Button busy={busy} onClick={post}>Post question</Button>
            <Button variant="plain" onClick={() => setStep("write")}>Back to editing</Button>
          </div>
        </div>
      )}
    </div>
  );
}
