"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { saveProfile } from "@/app/actions";
import { CATEGORY_STYLE } from "@/lib/categories";
import type { Category } from "@/lib/api";
import type { CompanySummary, Me, Options } from "@/lib/types";
import { Button, Chip, ErrorNote, Field, Input, Select } from "./ui";

const TIMES = Array.from({ length: 33 }, (_, i) => {
  const mins = 6 * 60 + i * 30; // 06:00 .. 22:00
  return `${String(Math.floor(mins / 60)).padStart(2, "0")}:${mins % 60 ? "30" : "00"}`;
});
const thisYear = new Date().getFullYear();

type State = {
  year: string;
  branch: string;
  campus: string;
  graduation_year: string;
  company: string;
  job_role: string;
  interests: Category[];
  companies: number[];
  digest_time: string;
  language: string;
};

/**
 * Onboarding wizard (4 steps) and the settings form on /me use the same fields.
 * In "wizard" mode each step must be complete before moving on.
 */
export function ProfileEditor({ me, options, companies, mode }: { me: Me; options: Options; companies: CompanySummary[]; mode: "wizard" | "settings" }) {
  const router = useRouter();
  const p = me.profile!;
  const isStudent = p.type === "student";
  const [s, setS] = useState<State>({
    year: p.year?.toString() ?? "",
    branch: p.branch ?? "",
    campus: p.campus ?? "",
    graduation_year: p.graduation_year?.toString() ?? "",
    company: p.company ?? "",
    job_role: p.job_role ?? "",
    interests: me.interests,
    companies: me.followed_companies.map((c) => c.id),
    digest_time: TIMES.includes(me.digest_time) ? me.digest_time : "08:00",
    language: me.language,
  });
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [saved, setSaved] = useState(false);
  const [companyQuery, setCompanyQuery] = useState("");
  const set = (k: keyof State, v: State[keyof State]) => {
    setS((prev) => ({ ...prev, [k]: v }));
    setSaved(false);
  };

  const aboutDone = isStudent ? s.year && s.branch : s.graduation_year && s.branch;
  const myCampuses = options.colleges.find((c) => c.id === me.college_id)?.campuses ?? [];
  const steps = [
    { title: isStudent ? "Where are you studying?" : "Tell us about you", done: !!aboutDone },
    { title: "What do you want to follow?", done: s.interests.length > 0 },
    { title: "Which companies are you aiming for?", done: true },
    { title: "When should your digest arrive?", done: true },
  ];

  async function save() {
    setBusy(true);
    setError(undefined);
    const num = (v: string) => (v ? Number(v) : null);
    const res = await saveProfile({
      branch: s.branch || null,
      campus_name: s.campus.trim() || null,
      ...(isStudent
        ? { year: num(s.year) }
        : { graduation_year: num(s.graduation_year), company: s.company || null, job_role: s.job_role || null }),
      interests: s.interests,
      followed_company_ids: s.companies,
      digest_time: s.digest_time,
      language: s.language,
    });
    setBusy(false);
    if (!res.ok) return setError(res.error);
    if (mode === "wizard") {
      router.push("/");
      router.refresh();
    } else setSaved(true);
  }

  const about = (
    <div className="grid gap-5 sm:grid-cols-2">
      {isStudent ? (
        <Field label="Year" htmlFor="year">
          <Select id="year" value={s.year} onChange={(e) => set("year", e.target.value)}>
            <option value="">Choose</option>
            {[1, 2, 3, 4, 5].map((y) => (
              <option key={y} value={y}>{["1st", "2nd", "3rd", "4th", "5th"][y - 1]} year</option>
            ))}
          </Select>
        </Field>
      ) : (
        <Field label="Graduation year" htmlFor="gy">
          <Select id="gy" value={s.graduation_year} onChange={(e) => set("graduation_year", e.target.value)}>
            <option value="">Choose</option>
            {Array.from({ length: 25 }, (_, i) => thisYear - i).map((y) => (
              <option key={y}>{y}</option>
            ))}
          </Select>
        </Field>
      )}
      <Field label="Branch" htmlFor="branch">
        <Select id="branch" value={s.branch} onChange={(e) => set("branch", e.target.value)}>
          <option value="">Choose</option>
          {options.branches.map((b) => (
            <option key={b}>{b}</option>
          ))}
        </Select>
      </Field>
      <Field label="Campus (optional)" htmlFor="campus" hint={`If ${me.college} has more than one campus.`}>
        <Input id="campus" list="campus-list" maxLength={120} value={s.campus} onChange={(e) => set("campus", e.target.value)} placeholder="e.g. Amaravati" />
        <datalist id="campus-list">
          {myCampuses.map((c) => <option key={c.id} value={c.name} />)}
        </datalist>
      </Field>
      {!isStudent && (
        <>
          <Field label="Company" htmlFor="company" hint="Shown on your badge, e.g. Alumni 2025 · Zscaler">
            <Input id="company" value={s.company} maxLength={120} onChange={(e) => set("company", e.target.value)} />
          </Field>
          <Field label="Role" htmlFor="role">
            <Input id="role" value={s.job_role} maxLength={120} placeholder="e.g. Software Engineer" onChange={(e) => set("job_role", e.target.value)} />
          </Field>
        </>
      )}
    </div>
  );

  const interests = (
    <div>
      <p className="mb-4 font-serif text-lg leading-7 text-ink-soft">
        Pick at least one. Stories in these topics move up your digest; you&apos;ll still see the big news from others.
      </p>
      <div className="flex flex-wrap gap-2.5" role="group" aria-label="Topics">
        {options.categories.map((c) => (
          <Chip
            key={c}
            color={CATEGORY_STYLE[c].hex}
            selected={s.interests.includes(c)}
            onClick={() => set("interests", s.interests.includes(c) ? s.interests.filter((x) => x !== c) : [...s.interests, c])}
          >
            {c}
          </Chip>
        ))}
      </div>
    </div>
  );

  const shown = companies.filter((c) => c.name.toLowerCase().includes(companyQuery.trim().toLowerCase()));
  const companyPicker = (
    <div>
      <p className="mb-4 font-serif text-lg leading-7 text-ink-soft">
        Optional. Their news and hiring updates move up your digest, and you get their prep roadmaps in one place.
      </p>
      <label htmlFor="cfind" className="sr-only">Find a company</label>
      <Input id="cfind" value={companyQuery} onChange={(e) => setCompanyQuery(e.target.value)} placeholder="Find a company" className="mb-4 max-w-xs" />
      <div className="flex max-h-72 flex-wrap gap-2 overflow-y-auto p-0.5" role="group" aria-label="Companies">
        {shown.map((c) => (
          <Chip
            key={c.id}
            color="#A9C1FF"
            selected={s.companies.includes(c.id)}
            onClick={() => set("companies", s.companies.includes(c.id) ? s.companies.filter((x) => x !== c.id) : [...s.companies, c.id])}
          >
            {c.name}
          </Chip>
        ))}
        {shown.length === 0 && <p className="text-ink-soft">No company matches. Admins can add new ones.</p>}
      </div>
      {s.companies.length > 0 && <p className="mt-3 text-sm font-semibold">Following {s.companies.length}</p>}
    </div>
  );

  const delivery = (
    <div className="grid gap-5 sm:grid-cols-2">
      <Field label="Daily digest time (IST)" htmlFor="time" hint="Used by the Telegram bot once you link it from your profile.">
        <Select id="time" value={s.digest_time} onChange={(e) => set("digest_time", e.target.value)}>
          {TIMES.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </Select>
      </Field>
      <Field label="Language" htmlFor="lang" hint="Every summary has a Telugu and Hindi option; your Telegram digest uses this language when AI translation is set up.">
        <Select id="lang" value={s.language} onChange={(e) => set("language", e.target.value)}>
          {Object.entries(options.languages).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </Select>
      </Field>
    </div>
  );

  if (mode === "settings") {
    return (
      <div className="space-y-8">
        <section className="space-y-3"><h3 className="text-lg font-extrabold">About you</h3>{about}</section>
        <section className="space-y-3"><h3 className="text-lg font-extrabold">Topics you follow</h3>{interests}</section>
        <section className="space-y-3"><h3 className="text-lg font-extrabold">Companies you follow</h3>{companyPicker}</section>
        <section className="space-y-3"><h3 className="text-lg font-extrabold">Delivery</h3>{delivery}</section>
        <ErrorNote>{error}</ErrorNote>
        <div className="flex items-center gap-4">
          <Button busy={busy} onClick={save} disabled={!steps[0].done || !steps[1].done}>Save changes</Button>
          {saved && <p role="status" className="font-semibold">Saved.</p>}
        </div>
      </div>
    );
  }

  const panels = [about, interests, companyPicker, delivery];
  const last = panels.length - 1;
  return (
    <div>
      <ol className="mb-8 grid grid-cols-4 gap-2" aria-label="Progress">
        {steps.map((st, i) => (
          <li key={st.title} aria-current={i === step ? "step" : undefined} className="space-y-1.5">
            <div className={`h-2.5 rounded-full border-2 border-ink ${i < step ? "bg-ink" : i === step ? "bg-pulse" : "bg-white"}`} />
            <p className={`text-sm font-bold ${i === step ? "" : "text-ink-faint"}`}>Step {i + 1}</p>
          </li>
        ))}
      </ol>
      <h2 className="mb-5 text-[1.7rem] font-extrabold leading-tight tracking-[-0.02em]">{steps[step].title}</h2>
      {panels[step]}
      <div className="mt-8 space-y-4">
        <ErrorNote>{error}</ErrorNote>
        <div className="flex gap-3">
          {step > 0 && (
            <Button variant="plain" onClick={() => setStep(step - 1)}>Back</Button>
          )}
          {step < last ? (
            <Button variant="ink" disabled={!steps[step].done} onClick={() => setStep(step + 1)}>
              {step === 2 && s.companies.length === 0 ? "Skip for now" : "Continue"}
            </Button>
          ) : (
            <Button busy={busy} onClick={save}>Show my digest</Button>
          )}
        </div>
      </div>
    </div>
  );
}
