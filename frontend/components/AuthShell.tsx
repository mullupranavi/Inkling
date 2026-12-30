import type { ReactNode } from "react";

/** Two-column frame for sign-up and log-in: what you get on the left, the form on a sheet on the right. */
export function AuthShell({ title, lede, children }: { title: string; lede: string; children: ReactNode }) {
  return (
    <div className="grid gap-10 pt-10 sm:pt-16 lg:grid-cols-[minmax(0,1fr)_minmax(0,30rem)] lg:gap-16">
      <div>
        <h1 className="text-[clamp(2.4rem,6.5vw,4.4rem)] font-extrabold leading-[0.92] tracking-[-0.04em]" style={{ fontStretch: "75%" }}>
          {title}
        </h1>
        <p className="mt-4 max-w-[34ch] font-serif text-xl leading-8 text-ink-soft">{lede}</p>
        <ul className="mt-8 hidden max-w-md space-y-4 lg:block">
          {[
            ["A digest picked for you", "The 7 stories that matter, weighted towards the topics you choose."],
            ["Learn from each story", "Explanations at your level, a free resource and a 10-minute task."],
            ["A weekly quiz and a streak", "Five questions on the week's news. Keep your streak by reading daily."],
          ].map(([h, p]) => (
            <li key={h} className="border-t-2 border-ink/80 pt-3">
              <p className="font-extrabold">{h}</p>
              <p className="font-serif text-[1.05rem] leading-7 text-ink-soft">{p}</p>
            </li>
          ))}
        </ul>
      </div>
      <section className="sheet h-fit p-6 sm:p-8">{children}</section>
    </div>
  );
}
