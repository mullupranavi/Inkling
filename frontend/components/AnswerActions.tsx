"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { postAnswer, reportPost, toggleHelpful } from "@/app/actions";
import { Button, ErrorNote, inputClass } from "./ui";

export function HelpfulButton({ id, count, voted, disabled }: { id: number; count: number; voted: boolean; disabled?: boolean }) {
  const [state, setState] = useState({ count, voted });
  const [busy, setBusy] = useState(false);
  return (
    <button
      type="button"
      aria-pressed={state.voted}
      disabled={busy || disabled}
      title={disabled ? "Log in as a different member to vote" : undefined}
      onClick={async () => {
        setBusy(true);
        setState((s) => ({ count: s.count + (s.voted ? -1 : 1), voted: !s.voted }));
        const res = await toggleHelpful(id);
        setBusy(false);
        if (res.ok) setState({ count: res.data!.helpful_votes, voted: res.data!.voted });
        else setState({ count, voted });
      }}
      className={`inline-flex items-center gap-2 rounded-full border-2 border-ink px-3 py-1 text-sm font-bold disabled:opacity-50 ${state.voted ? "bg-hl-career" : "bg-white hover:bg-paper"}`}
    >
      Helpful <span className="tabular-nums">{state.count}</span>
    </button>
  );
}

const REASONS = [
  ["nda", "Shares confidential interview questions"],
  ["wrong", "Wrong or misleading"],
  ["spam", "Spam or promotion"],
  ["abusive", "Rude or abusive"],
  ["other", "Something else"],
] as const;

export function ReportButton({ type, id }: { type: "question" | "answer"; id: number }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<string>("nda");
  const [detail, setDetail] = useState("");
  const [done, setDone] = useState<string>();
  const [error, setError] = useState<string>();
  if (done) return <span role="status" className="text-sm font-semibold text-ink-soft">{done}</span>;
  if (!open)
    return (
      <button type="button" onClick={() => setOpen(true)} className="text-sm font-semibold text-ink-soft underline-offset-4 hover:underline">
        Report
      </button>
    );
  return (
    <form
      className="mt-2 w-full space-y-2 rounded-xl border-2 border-ink bg-white p-3"
      onSubmit={async (e) => {
        e.preventDefault();
        const res = await reportPost(type, id, reason, detail);
        if (!res.ok) return setError(res.error);
        setDone(res.data!.hidden ? "Reported and hidden until an admin reviews it." : "Reported. An admin will review it.");
        if (res.data!.hidden) router.refresh();
      }}
    >
      <fieldset>
        <legend className="mb-1 text-sm font-bold">What&apos;s wrong?</legend>
        {REASONS.map(([k, label]) => (
          <label key={k} className="flex items-center gap-2 py-0.5 text-sm">
            <input type="radio" name={`r-${id}`} checked={reason === k} onChange={() => setReason(k)} /> {label}
          </label>
        ))}
      </fieldset>
      <input aria-label="More detail (optional)" value={detail} maxLength={500} onChange={(e) => setDetail(e.target.value)} placeholder="More detail (optional)" className={`${inputClass} py-1.5 text-sm`} />
      <ErrorNote>{error}</ErrorNote>
      <div className="flex gap-2">
        <button className="rounded-full border-2 border-ink bg-ink px-3 py-1 text-sm font-bold text-white">Send report</button>
        <button type="button" onClick={() => setOpen(false)} className="rounded-full border-2 border-ink px-3 py-1 text-sm font-bold">Cancel</button>
      </div>
    </form>
  );
}

export function AnswerForm({ questionId, note }: { questionId: number; note?: string }) {
  const router = useRouter();
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  return (
    <form
      className="space-y-3"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError(undefined);
        const res = await postAnswer(questionId, body);
        setBusy(false);
        if (!res.ok) return setError(res.error);
        setBody("");
        router.refresh();
      }}
    >
      <label htmlFor="ans" className="text-xl font-extrabold">Your answer</label>
      {note && <p className="text-sm text-ink-soft">{note}</p>}
      <textarea
        id="ans"
        rows={6}
        required
        minLength={20}
        maxLength={6000}
        value={body}
        onChange={(e) => setBody(e.target.value)}
        placeholder="Share what you did, what worked and what you'd do differently."
        className={`${inputClass} font-serif font-normal leading-7`}
      />
      <p className="text-sm text-ink-soft">
        Don&apos;t share interview questions you agreed to keep confidential. Describe the format, topics and how you prepared.
      </p>
      <ErrorNote>{error}</ErrorNote>
      <Button busy={busy} disabled={body.trim().length < 20}>Post answer</Button>
    </form>
  );
}
