"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { saveRoadmap } from "@/app/actions";
import type { Stage } from "@/lib/types";
import { Button, ErrorNote, Field, Input, inputClass } from "./ui";

const STARTER: Stage[] = [
  { title: "Online assessment", detail: "" },
  { title: "Technical interview", detail: "" },
  { title: "HR interview", detail: "" },
];

/** Edit the ordered stages of a company's hiring process. Every save is kept as a revision. */
export function RoadmapEditor({ id, slug, name, initial }: { id: number; slug: string; name: string; initial: Stage[] }) {
  const router = useRouter();
  const [stages, setStages] = useState<Stage[]>(initial.length ? initial : STARTER);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  const update = (i: number, patch: Partial<Stage>) => setStages((s) => s.map((st, j) => (j === i ? { ...st, ...patch } : st)));
  const move = (i: number, d: -1 | 1) =>
    setStages((s) => {
      const next = [...s];
      [next[i], next[i + d]] = [next[i + d], next[i]];
      return next;
    });
  const complete = stages.every((s) => s.title.trim().length >= 2 && s.detail.trim().length >= 2);

  async function save() {
    setBusy(true);
    setError(undefined);
    const res = await saveRoadmap(id, slug, stages.map((s) => ({ title: s.title.trim(), detail: s.detail.trim() })), note);
    setBusy(false);
    if (!res.ok) return setError(res.error);
    router.push(`/companies/${slug}`);
    router.refresh();
  }

  return (
    <div className="space-y-6">
      <ol className="space-y-5">
        {stages.map((st, i) => (
          <li key={i} className="rounded-[14px] border-2 border-ink bg-white p-4 sm:p-5">
            <div className="flex items-center gap-3">
              <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full border-2 border-ink text-sm font-extrabold">{i + 1}</span>
              <label htmlFor={`t${i}`} className="sr-only">Stage {i + 1} name</label>
              <Input id={`t${i}`} value={st.title} maxLength={120} placeholder="Stage name, e.g. Online assessment" onChange={(e) => update(i, { title: e.target.value })} />
            </div>
            <label htmlFor={`d${i}`} className="mt-3 block text-sm font-bold">What happens, and how to prepare</label>
            <textarea
              id={`d${i}`}
              value={st.detail}
              maxLength={2000}
              rows={4}
              placeholder="Format, duration, topics asked, and what helped you. Don't share questions you agreed to keep confidential."
              onChange={(e) => update(i, { detail: e.target.value })}
              className={`${inputClass} mt-1.5 font-serif font-normal leading-7`}
            />
            <div className="mt-2 flex gap-2 text-sm font-semibold">
              <button type="button" disabled={i === 0} onClick={() => move(i, -1)} className="rounded-full border-2 border-ink px-3 py-1 disabled:opacity-30">Move up</button>
              <button type="button" disabled={i === stages.length - 1} onClick={() => move(i, 1)} className="rounded-full border-2 border-ink px-3 py-1 disabled:opacity-30">Move down</button>
              <button type="button" disabled={stages.length === 1} onClick={() => setStages((s) => s.filter((_, j) => j !== i))} className="ml-auto rounded-full border-2 border-ink px-3 py-1 disabled:opacity-30">Remove</button>
            </div>
          </li>
        ))}
      </ol>
      {stages.length < 12 && (
        <Button variant="plain" type="button" onClick={() => setStages((s) => [...s, { title: "", detail: "" }])}>
          Add a stage
        </Button>
      )}
      <Field label="What changed? (optional)" htmlFor="note" hint={`Shown in the edit history for ${name}.`}>
        <Input id="note" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Updated for the 2026 drive" />
      </Field>
      <ErrorNote>{error}</ErrorNote>
      <div className="flex gap-3">
        <Button busy={busy} disabled={!complete} onClick={save}>Publish roadmap</Button>
        <Button variant="plain" type="button" onClick={() => router.back()}>Cancel</Button>
      </div>
      {!complete && <p className="text-sm text-ink-soft">Every stage needs a name and a description before you can publish.</p>}
    </div>
  );
}
