"use client";

import { useState } from "react";
import { confirmWorkEmail, requestLinkedinReview, requestWorkEmailCode, telegramCode, unlinkTelegram } from "@/app/actions";
import type { Me } from "@/lib/types";
import { Button, DevCode, ErrorNote, Field, Input } from "./ui";

const BOT_URL = process.env.NEXT_PUBLIC_TELEGRAM_URL;

/** Link this account to the Telegram bot with a short code. */
export function TelegramLink({ me }: { me: Me }) {
  const [code, setCode] = useState<string | null>(null);
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  if (me.telegram_linked) {
    return (
      <div className="space-y-3">
        <p className="font-serif text-lg leading-7">Connected. Your digest arrives on Telegram every day at {me.digest_time} IST.</p>
        <Button variant="plain" onClick={async () => { await unlinkTelegram(); }}>Disconnect Telegram</Button>
      </div>
    );
  }
  return (
    <div className="space-y-4">
      <p className="font-serif text-lg leading-7">
        Get your personalised digest on Telegram at {me.digest_time} IST. Reading it there keeps your streak too.
      </p>
      {code ? (
        <div className="space-y-2">
          <p className="font-semibold">
            Send this to {BOT_URL ? <a href={BOT_URL} className="link-underline" target="_blank" rel="noopener noreferrer">the Inkling bot</a> : "the Inkling bot"}:
          </p>
          <p className="inline-block rounded-xl border-2 border-ink bg-hl-dsa px-4 py-2 text-2xl font-extrabold tabular-nums">/link {code}</p>
          <p className="text-sm text-ink-soft">The code works for 10 minutes. Refresh this page after linking.</p>
        </div>
      ) : (
        <Button
          variant="ink"
          busy={busy}
          onClick={async () => {
            setBusy(true);
            const res = await telegramCode();
            setBusy(false);
            if (res.ok) setCode(res.data!.code);
            else setError(res.error);
          }}
        >
          Get a link code
        </Button>
      )}
      <ErrorNote>{error}</ErrorNote>
    </div>
  );
}

/** Alumni prove where they work: a code to their work email, or a LinkedIn link for an admin to check. */
export function AlumniVerify({ me }: { me: Me }) {
  const [method, setMethod] = useState<"work_email" | "linkedin">("work_email");
  const [workEmail, setWorkEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [devCode, setDevCode] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [linkedin, setLinkedin] = useState(me.profile?.linkedin_url ?? "");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string>();

  if (me.profile?.badges.includes("Verified alumni")) return <p className="font-serif text-lg">You&apos;re a verified alumnus. Your badge shows it to everyone.</p>;
  if (me.verification_status === "pending" || done)
    return <p className="font-serif text-lg leading-7">{done ?? "Your LinkedIn link is with an admin. You'll be verified once they check it, usually within a day."}</p>;

  async function go<T>(p: Promise<{ ok: boolean; error?: string; data?: T }>, after: (d?: T) => void) {
    setBusy(true);
    setError(undefined);
    const res = await p;
    setBusy(false);
    if (!res.ok) setError(res.error);
    else after(res.data);
  }

  return (
    <div className="space-y-5">
      <div role="radiogroup" aria-label="How to verify" className="flex flex-wrap gap-2">
        {([["work_email", "Work email (instant)"], ["linkedin", "LinkedIn (admin check)"]] as const).map(([m, label]) => (
          <button
            key={m}
            type="button"
            role="radio"
            aria-checked={method === m}
            onClick={() => { setMethod(m); setError(undefined); }}
            className={`rounded-full border-2 border-ink px-4 py-1.5 font-semibold ${method === m ? "bg-ink text-white" : "bg-white hover:bg-paper"}`}
          >
            {label}
          </button>
        ))}
      </div>

      {method === "work_email" ? (
        !sent ? (
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); go(requestWorkEmailCode(workEmail), (d) => { setSent(true); setDevCode((d as { dev_otp: string | null })?.dev_otp ?? null); }); }}>
            <Field label="Work email" htmlFor="we" hint="We only use it once, to confirm the company. It's never shown.">
              <Input id="we" type="email" required value={workEmail} onChange={(e) => setWorkEmail(e.target.value)} placeholder="you@company.com" />
            </Field>
            <Button variant="ink" busy={busy}>Send code</Button>
          </form>
        ) : (
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); go(confirmWorkEmail(workEmail, code), () => setDone("Verified. Thanks!")); }}>
            <DevCode code={devCode} />
            <Field label={`Code sent to ${workEmail}`} htmlFor="wc">
              <Input id="wc" inputMode="numeric" autoComplete="one-time-code" maxLength={6} required value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} className="max-w-[12rem] text-center text-xl tracking-[0.3em]" />
            </Field>
            <Button busy={busy} disabled={code.length !== 6}>Verify</Button>
          </form>
        )
      ) : (
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); go(requestLinkedinReview(linkedin, note), () => setDone("Sent. An admin will check your profile, usually within a day.")); }}>
          <Field label="LinkedIn profile link" htmlFor="li">
            <Input id="li" required value={linkedin} onChange={(e) => setLinkedin(e.target.value)} placeholder="https://www.linkedin.com/in/your-name" />
          </Field>
          <Field label="Anything that helps (optional)" htmlFor="note">
            <Input id="note" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. CSE 2023, Amritapuri" />
          </Field>
          <Button variant="ink" busy={busy}>Send for review</Button>
        </form>
      )}
      <ErrorNote>{error}</ErrorNote>
    </div>
  );
}
