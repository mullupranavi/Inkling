"use client";

import Link from "next/link";
import { useOptimistic, useTransition } from "react";
import { followCompany } from "@/app/actions";
import type { CompanyTag, Signal } from "@/lib/api";
import { SIGNAL } from "@/lib/signals";

export function SignalPill({ signal }: { signal: Signal | null }) {
  if (!signal || signal === "news") return null;
  const s = SIGNAL[signal];
  return (
    <span className="inline-flex items-center rounded-full border-[1.5px] border-ink px-2 text-[0.75rem] font-bold leading-5" style={{ background: s.hex }}>
      {s.label}
    </span>
  );
}

/** Company names mentioned by a story, linking to their radar pages. */
export function CompanyChips({ companies }: { companies?: CompanyTag[] }) {
  if (!companies?.length) return null;
  return (
    <ul className="flex flex-wrap gap-1.5" aria-label="Companies in this story">
      {companies.slice(0, 4).map((c) => (
        <li key={c.id}>
          <Link
            href={`/companies/${c.slug}`}
            className={`inline-flex items-center gap-1.5 rounded-md border-[1.5px] px-2 py-0.5 text-[0.8rem] font-bold hover:bg-white ${c.following ? "border-ink bg-ink text-white hover:text-ink" : "border-ink/40 bg-paper"}`}
          >
            {c.name}
            {c.signal !== "news" && (
              <span className="h-2 w-2 rounded-full border border-ink" style={{ background: SIGNAL[c.signal].hex }} title={SIGNAL[c.signal].label} />
            )}
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** Follow / Following toggle with an instant (optimistic) update. Logged-out users go to sign-up. */
export function FollowButton({ id, name, following, loggedIn, size = "md" }: { id: number; name: string; following: boolean; loggedIn: boolean; size?: "md" | "lg" }) {
  const [optimistic, setOptimistic] = useOptimistic(following);
  const [pending, start] = useTransition();
  const pad = size === "lg" ? "px-5 py-2.5 text-base" : "px-3.5 py-1.5 text-sm";
  if (!loggedIn)
    return (
      <Link href="/signup" className={`shrink-0 rounded-full border-2 border-ink bg-white font-bold hover:bg-paper ${pad}`}>
        Follow
      </Link>
    );
  return (
    <button
      type="button"
      aria-pressed={optimistic}
      aria-label={`${optimistic ? "Unfollow" : "Follow"} ${name}`}
      disabled={pending}
      onClick={() =>
        start(async () => {
          setOptimistic(!optimistic);
          await followCompany(id, !optimistic);
        })
      }
      className={`shrink-0 rounded-full border-2 border-ink font-bold transition-colors ${pad} ${optimistic ? "bg-ink text-white hover:bg-ink-soft" : "bg-white hover:bg-paper"}`}
    >
      {optimistic ? "Following" : "Follow"}
    </button>
  );
}
