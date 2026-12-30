/** Small shared form pieces so every form on the site looks and behaves the same. */
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from "react";

export const inputClass =
  "w-full rounded-xl border-2 border-ink bg-white px-3.5 py-2.5 text-[1.02rem] font-semibold placeholder:font-normal placeholder:text-ink-faint disabled:opacity-60";

export function Field({ label, hint, children, htmlFor }: { label: string; hint?: ReactNode; children: ReactNode; htmlFor: string }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block font-bold">
        {label}
      </label>
      {children}
      {hint && <p className="text-sm text-ink-soft">{hint}</p>}
    </div>
  );
}

export function Input(props: InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={`${inputClass} ${props.className ?? ""}`} />;
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={`${inputClass} appearance-none bg-[length:12px] pr-9 ${props.className ?? ""}`} style={{
    backgroundImage: "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 8'%3E%3Cpath d='M1 1l5 5 5-5' fill='none' stroke='%2313203B' stroke-width='2'/%3E%3C/svg%3E\")",
    backgroundRepeat: "no-repeat",
    backgroundPosition: "right 14px center",
  }} />;
}

export function Button({ variant = "primary", busy, children, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ink" | "plain"; busy?: boolean }) {
  const look = {
    primary: "bg-pulse text-white shadow-[3px_3px_0_0_#13203B] hover:-translate-y-0.5",
    ink: "bg-ink text-white hover:bg-ink-soft",
    plain: "bg-white hover:bg-paper",
  }[variant];
  return (
    <button
      {...rest}
      disabled={busy || rest.disabled}
      className={`rounded-full border-2 border-ink px-5 py-2.5 font-bold transition-transform disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:translate-y-0 ${look} ${rest.className ?? ""}`}
    >
      {busy ? "Working…" : children}
    </button>
  );
}

export function ErrorNote({ children }: { children?: ReactNode }) {
  if (!children) return null;
  return (
    <p role="alert" className="rounded-xl border-2 border-pulse bg-[#FFE8EC] px-3.5 py-2.5 font-semibold text-ink">
      {children}
    </p>
  );
}

export function DevCode({ code }: { code?: string | null }) {
  if (!code) return null;
  return (
    <p className="rounded-xl border-2 border-dashed border-ink/50 px-3.5 py-2.5 text-sm">
      <span className="font-bold">Local dev:</span> email isn&apos;t set up, so here is your code:{" "}
      <span className="mark font-bold tabular-nums">{code}</span>
    </p>
  );
}

/** Multi-select chips, used for interests. */
export function Chip({ selected, onClick, children, color }: { selected: boolean; onClick: () => void; children: ReactNode; color: string }) {
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={selected}
      onClick={onClick}
      className="flex items-center gap-2 rounded-full border-2 border-ink px-4 py-2 font-semibold transition-transform active:scale-95"
      style={{ background: selected ? color : "#fff" }}
    >
      <span
        className="grid h-5 w-5 place-items-center rounded-full border-2 border-ink text-[0.7rem] font-black"
        style={{ background: selected ? "#13203B" : "#fff", color: "#fff" }}
        aria-hidden
      >
        {selected ? "✓" : ""}
      </span>
      {children}
    </button>
  );
}
