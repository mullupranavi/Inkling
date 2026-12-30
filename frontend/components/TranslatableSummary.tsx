"use client";

import { useState } from "react";
import type { Story } from "@/lib/api";
import { styleFor } from "@/lib/categories";

type Lang = "en" | "te" | "hi";
const LABEL: Record<Lang, string> = { en: "English", te: "తెలుగు", hi: "हिंदी" };

/**
 * A story's summary and "why it matters", with a switch to read them in Telugu or Hindi.
 * Translations are fetched on request (and cached by the server).
 */
export function TranslatableSummary({ story, size = "base", preferred = "en", enabled = true }: { story: Story; size?: "base" | "lg"; preferred?: string; enabled?: boolean }) {
  const [lang, setLang] = useState<Lang>("en");
  const [cache, setCache] = useState<Partial<Record<Lang, { summary: string; why: string }>>>({
    en: { summary: story.summary ?? "", why: story.why_it_matters ?? "" },
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const text = cache[lang] ?? cache.en!;
  const order: Lang[] = preferred === "hi" ? ["en", "hi", "te"] : ["en", "te", "hi"];

  async function choose(next: Lang) {
    setError(undefined);
    if (cache[next]) return setLang(next);
    setBusy(true);
    try {
      const res = await fetch(`/api/stories/${story.id}/translate?lang=${next}`);
      const body = await res.json();
      if (!res.ok) throw new Error(body.detail ?? "Translation isn't available right now.");
      setCache((c) => ({ ...c, [next]: { summary: body.summary, why: body.why_it_matters } }));
      setLang(next);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Translation isn't available right now.");
    } finally {
      setBusy(false);
    }
  }

  const big = size === "lg";
  return (
    <div className="space-y-3" lang={lang}>
      <p className={`max-w-[62ch] font-serif ${big ? "text-[1.2rem] leading-8" : "text-[1.02rem] leading-7 text-ink/90"}`}>{text.summary}</p>
      {text.why && (
        <p className={`font-serif ${big ? "text-[1.15rem] leading-8" : "text-[0.98rem] leading-7"}`}>
          <span className="mr-1.5 font-display text-[0.85em] font-bold" lang="en">Why it matters:</span>
          <span className="mark" style={{ ["--hl" as string]: styleFor(story.category).hex }}>{text.why}</span>
        </p>
      )}
      {enabled && <div className="flex flex-wrap items-center gap-1.5 text-sm" lang="en" role="group" aria-label="Summary language">
        {order.map((l) => (
          <button
            key={l}
            type="button"
            aria-pressed={lang === l}
            disabled={busy}
            onClick={() => choose(l)}
            className={`rounded-full border-[1.5px] px-2.5 py-0.5 font-semibold disabled:opacity-60 ${lang === l ? "border-ink bg-ink text-white" : "border-ink/40 hover:border-ink"}`}
          >
            <span lang={l}>{LABEL[l]}</span>
          </button>
        ))}
        {busy && <span className="text-ink-soft" role="status">Translating…</span>}
        {error && <span className="text-ink-soft" role="alert">{error}</span>}
      </div>}
    </div>
  );
}
