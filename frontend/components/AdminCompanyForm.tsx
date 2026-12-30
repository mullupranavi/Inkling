"use client";

import { useState } from "react";
import { addCompany } from "@/app/actions";
import { Button, ErrorNote, Field, Input } from "./ui";

/** Admins add a company page; recent stories that mention it are tagged straight away. */
export function AdminCompanyForm() {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [aliases, setAliases] = useState("");
  const [error, setError] = useState<string>();
  const [done, setDone] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    setDone(undefined);
    const res = await addCompany({ name, description, aliases: aliases.split(",").map((a) => a.trim()).filter(Boolean) });
    setBusy(false);
    if (!res.ok) return setError(res.error);
    setDone(`Added ${name}. ${res.data!.stories_matched} recent ${res.data!.stories_matched === 1 ? "story mentions" : "stories mention"} it.`);
    setName("");
    setDescription("");
    setAliases("");
  }

  return (
    <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
      <Field label="Company name" htmlFor="cn" hint="Exactly as it's written in headlines, e.g. Zscaler">
        <Input id="cn" required minLength={2} maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
      </Field>
      <Field label="Other names (comma-separated)" htmlFor="ca" hint="Matching is case-sensitive, e.g. Tata Consultancy Services, TCS">
        <Input id="ca" value={aliases} onChange={(e) => setAliases(e.target.value)} />
      </Field>
      <div className="sm:col-span-2">
        <Field label="One-line description" htmlFor="cd">
          <Input id="cd" maxLength={600} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="e.g. Cloud security." />
        </Field>
      </div>
      <div className="space-y-3 sm:col-span-2">
        <ErrorNote>{error}</ErrorNote>
        {done && <p role="status" className="font-semibold">{done}</p>}
        <Button variant="ink" busy={busy}>Add company</Button>
      </div>
    </form>
  );
}
