"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { requestLogin, requestSignup, verifyCode } from "@/app/actions";
import { Button, DevCode, ErrorNote, Field, Input } from "./ui";

/** Sign up and log in share one flow: enter details → we email a 6-digit code → enter it. */
export function AuthFlow({ mode, colleges = [] }: { mode: "signup" | "login"; colleges?: string[] }) {
  const router = useRouter();
  const [type, setType] = useState<"student" | "alumni">("student");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [college, setCollege] = useState("");
  const [code, setCode] = useState("");
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [devCode, setDevCode] = useState<string | null>(null);
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function sendCode(e?: React.FormEvent) {
    e?.preventDefault();
    setBusy(true);
    setError(undefined);
    const res = mode === "signup" ? await requestSignup({ name, email, type, college }) : await requestLogin(email);
    setBusy(false);
    if (!res.ok) return setError(res.error);
    setSentTo(res.data!.email);
    setDevCode(res.data!.dev_otp);
  }

  async function checkCode(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    const res = await verifyCode(sentTo!, code);
    setBusy(false);
    if (!res.ok) return setError(res.error);
    router.push(res.data!.onboarded ? "/" : "/onboarding");
    router.refresh();
  }

  if (sentTo) {
    return (
      <form onSubmit={checkCode} className="space-y-5">
        <p className="font-serif text-lg leading-7">
          We sent a 6-digit code to <span className="font-display font-bold">{sentTo}</span>. It works for 10 minutes.
        </p>
        <DevCode code={devCode} />
        <Field label="Code" htmlFor="code">
          <Input
            id="code"
            inputMode="numeric"
            autoComplete="one-time-code"
            pattern="\d{6}"
            maxLength={6}
            required
            autoFocus
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
            className="max-w-[12rem] text-center text-2xl tracking-[0.4em]"
          />
        </Field>
        <ErrorNote>{error}</ErrorNote>
        <div className="flex flex-wrap items-center gap-3">
          <Button busy={busy} disabled={code.length !== 6}>
            {mode === "signup" ? "Create my account" : "Log in"}
          </Button>
          <button type="button" onClick={() => sendCode()} className="link-underline text-sm font-semibold">
            Send a new code
          </button>
          <button type="button" onClick={() => { setSentTo(null); setCode(""); setError(undefined); }} className="link-underline text-sm font-semibold">
            Use a different email
          </button>
        </div>
      </form>
    );
  }

  return (
    <form onSubmit={sendCode} className="space-y-5">
      {mode === "signup" && (
        <>
          <fieldset>
            <legend className="mb-2 font-bold">I am</legend>
            <div className="grid grid-cols-2 gap-3">
              {(["student", "alumni"] as const).map((t) => (
                <label
                  key={t}
                  className={`cursor-pointer rounded-xl border-2 border-ink p-3.5 has-[:focus-visible]:outline has-[:focus-visible]:outline-[3px] has-[:focus-visible]:outline-pulse ${type === t ? "bg-hl-dsa" : "bg-white hover:bg-paper"}`}
                >
                  <input type="radio" name="type" value={t} checked={type === t} onChange={() => setType(t)} className="sr-only" />
                  <span className="block text-lg font-extrabold">{t === "student" ? "A student" : "An alumnus"}</span>
                  <span className="block text-sm text-ink-soft">{t === "student" ? "Studying now" : "Graduated, working or studying further"}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <Field label="Your name" htmlFor="name">
            <Input id="name" required minLength={2} maxLength={120} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field
            label={type === "student" ? "Your college" : "College you studied at"}
            htmlFor="college"
            hint="Start typing to pick it from the list. Not there? Type the full name and it's added."
          >
            <Input id="college" required minLength={2} maxLength={200} list="college-list" autoComplete="organization"
              value={college} onChange={(e) => setCollege(e.target.value)} placeholder="e.g. Amrita Vishwa Vidyapeetham" />
            <datalist id="college-list">
              {colleges.map((c) => <option key={c} value={c} />)}
            </datalist>
          </Field>
        </>
      )}
      <Field
        label="Email"
        htmlFor="email"
        hint={
          mode === "signup"
            ? type === "student"
              ? "Any email you check. Using your college email can earn a Verified student badge."
              : "Any email you check. You can verify where you work later, for a Verified alumni badge."
            : undefined
        }
      >
        <Input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      </Field>
      <ErrorNote>{error}</ErrorNote>
      <Button busy={busy}>Email me a code</Button>
      <p className="text-sm text-ink-soft">
        {mode === "signup" ? (
          <>Already have an account? <Link href="/login" className="link-underline font-semibold text-ink">Log in</Link></>
        ) : (
          <>New here? <Link href="/signup" className="link-underline font-semibold text-ink">Create an account</Link></>
        )}
      </p>
    </form>
  );
}
