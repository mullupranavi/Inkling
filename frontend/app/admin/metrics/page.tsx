import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { BarChart, SplitBars } from "@/components/charts";
import { getMe, tryAuth } from "@/lib/session";

export const dynamic = "force-dynamic";
export const metadata = { title: "Metrics · Admin · Inkling" };

type Metrics = {
  days: string[];
  series: Record<"stories" | "duplicates_merged" | "items_fetched" | "dau" | "questions" | "answers" | "searches", number[]>;
  totals: Record<string, number | null>;
  answers_by_type: Record<"peers" | "seniors" | "juniors" | "alumni" | "other", number>;
  quiz: { week: string; attempts: number; avg_score: number | null; participation: number }[];
  recent_runs: { started_at: string; status: string; items_fetched: number; items_new: number; duplicates_merged: number; stories_summarized: number; summary_seconds: number }[];
};

// One hue per section, used for every chart in it.
const NEWS = "#13203B";
const READERS = "#E8284A";
const COMMUNITY = "#3557C4";

const pct = (v: number | null | undefined) => (v === null || v === undefined ? "–" : `${Math.round(v * 100)}%`);
const num = (v: number | null | undefined, suffix = "") => (v === null || v === undefined ? "–" : `${v}${suffix}`);

function Stat({ value, label, hint }: { value: string; label: string; hint?: string }) {
  return (
    <div className="border-l-4 border-ink pl-3">
      <p className="text-[2.2rem] font-extrabold leading-none tabular-nums" style={{ fontStretch: "75%" }}>{value}</p>
      <p className="mt-1 font-bold leading-tight">{label}</p>
      {hint && <p className="text-sm text-ink-soft">{hint}</p>}
    </div>
  );
}

function Section({ title, color, children, stats }: { title: string; color: string; children: React.ReactNode; stats: React.ReactNode }) {
  return (
    <section className="border-t-2 border-ink/80 pt-6">
      <h2 className="flex items-center gap-2.5 text-2xl font-extrabold tracking-[-0.02em]">
        <span className="h-3.5 w-3.5 rounded-full" style={{ background: color }} aria-hidden />
        {title}
      </h2>
      <div className="mt-5 grid grid-cols-2 gap-6 md:grid-cols-4">{stats}</div>
      <div className="mt-6 grid gap-5 lg:grid-cols-2">{children}</div>
    </section>
  );
}

export default async function MetricsPage({ searchParams }: { searchParams: Promise<{ days?: string }> }) {
  const me = await getMe();
  if (!me) redirect("/login");
  if (me.role !== "admin") notFound();
  const days = [7, 14, 30].includes(Number((await searchParams).days)) ? Number((await searchParams).days) : 14;
  const m = await tryAuth<Metrics>(`/admin/metrics?days=${days}`);
  if (!m) return <p className="sheet mt-10 max-w-xl p-6 font-serif text-lg">Metrics couldn&apos;t load. Refresh in a moment.</p>;
  const t = m.totals;

  return (
    <div className="space-y-12 pt-10 sm:pt-14">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Link href="/admin" className="link-underline text-sm font-semibold">Admin</Link>
          <h1 className="mt-2 text-[clamp(2.4rem,7vw,4.4rem)] font-extrabold leading-[0.9] tracking-[-0.04em]" style={{ fontStretch: "75%" }}>Metrics</h1>
        </div>
        {/* Time range: one control, above every chart */}
        <nav aria-label="Time range" className="flex rounded-full border-2 border-ink bg-white p-1">
          {[7, 14, 30].map((d) => (
            <Link key={d} href={`/admin/metrics?days=${d}`} aria-current={d === days ? "page" : undefined}
              className={`rounded-full px-4 py-1.5 text-sm font-bold ${d === days ? "bg-ink text-white" : "hover:bg-paper"}`}>
              {d} days
            </Link>
          ))}
        </nav>
      </div>

      <Section title="News engine" color={NEWS} stats={<>
        <Stat value={num(t.stories)} label="Stories" hint={`in ${days} days`} />
        <Stat value={num(t.duplicates_merged)} label="Duplicates merged" />
        <Stat value={num(t.avg_summary_seconds, " s")} label="Per summary" hint="average generation time" />
        <Stat value={`${t.sources_enabled ?? 0}`} label="Sources on" hint={t.sources_failing ? `${t.sources_failing} failing` : "all healthy"} />
      </>}>
        <BarChart title="Stories per day" values={m.series.stories} days={m.days} color={NEWS} unit="stories" />
        <BarChart title="Duplicates merged per day" values={m.series.duplicates_merged} days={m.days} color={NEWS} unit="merged" />
      </Section>

      <Section title="Readers" color={READERS} stats={<>
        <Stat value={num(t.dau_today)} label="Read today" hint={`${t.onboarded_users} onboarded users from ${t.colleges ?? 0} ${t.colleges === 1 ? "college" : "colleges"}`} />
        <Stat value={pct(t.digest_open_rate_today)} label="Digest open rate" hint="today" />
        <Stat value={num(t.streak_3_plus)} label="On a 3+ day streak" />
        <Stat value={num(t.streak_7_plus)} label="On a 7+ day streak" />
      </>}>
        <BarChart title="Daily active readers" values={m.series.dau} days={m.days} color={READERS} unit="readers" />
        <figure className="rounded-[14px] border-2 border-ink bg-white p-4">
          <figcaption className="font-extrabold">Weekly quiz</figcaption>
          {m.quiz.length === 0 ? (
            <p className="mt-2 font-serif text-ink-soft">No quiz yet.</p>
          ) : (
            <table className="mt-3 w-full text-left text-sm tabular-nums">
              <thead><tr className="text-ink-soft"><th className="py-1">Week</th><th className="py-1 text-right">Took it</th><th className="py-1 text-right">Of users</th><th className="py-1 text-right">Avg score</th></tr></thead>
              <tbody>
                {m.quiz.map((q) => (
                  <tr key={q.week} className="border-t border-ink/10 font-semibold">
                    <td className="py-1.5">{q.week}</td><td className="py-1.5 text-right">{q.attempts}</td>
                    <td className="py-1.5 text-right">{pct(q.participation)}</td><td className="py-1.5 text-right">{q.avg_score ?? "–"}/5</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </figure>
      </Section>

      <Section title="Ask Community" color={COMMUNITY} stats={<>
        <Stat value={num(t.questions)} label="Questions asked" />
        <Stat value={pct(t.answer_rate)} label="Answer rate" hint="questions with an answer" />
        <Stat value={num(t.median_hours_to_first_answer, " h")} label="To first answer" hint="median" />
        <Stat value={num(t.knowledge_base_answers)} label="Answers in knowledge base" hint={`${t.searches ?? 0} AI searches, ${pct(t.search_found_rate)} found an answer`} />
      </>}>
        <BarChart title="Questions per day" values={m.series.questions} days={m.days} color={COMMUNITY} unit="questions" />
        <BarChart title="Answers per day" values={m.series.answers} days={m.days} color={COMMUNITY} unit="answers" />
        <SplitBars title="Who answered (relative to the asker)" color={COMMUNITY} parts={[
          { label: "Seniors", value: m.answers_by_type.seniors },
          { label: "Same-year peers", value: m.answers_by_type.peers },
          { label: "Alumni", value: m.answers_by_type.alumni },
          { label: "Juniors", value: m.answers_by_type.juniors },
          { label: "Other", value: m.answers_by_type.other },
        ]} />
        <BarChart title="AI searches per day" values={m.series.searches} days={m.days} color={COMMUNITY} unit="searches" />
      </Section>

      <section className="border-t-2 border-ink/80 pt-6">
        <h2 className="text-2xl font-extrabold tracking-[-0.02em]">Recent pipeline runs</h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm tabular-nums">
            <thead><tr className="text-ink-soft"><th className="py-1.5">Started</th><th>Status</th><th className="text-right">Fetched</th><th className="text-right">New</th><th className="text-right">Merged</th><th className="text-right">Summarised</th><th className="text-right">Summary time</th></tr></thead>
            <tbody>
              {m.recent_runs.map((r) => (
                <tr key={r.started_at} className="border-t border-ink/10 font-semibold">
                  <td className="py-1.5">{new Date(r.started_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}</td>
                  <td><span className={`rounded-full px-2 text-xs font-bold leading-5 ${r.status === "ok" ? "bg-hl-career" : r.status === "partial" ? "bg-hl-dsa" : "bg-hl-security"}`}>{r.status === "ok" ? "OK" : r.status === "partial" ? "Partial" : "Failed"}</span></td>
                  <td className="text-right">{r.items_fetched}</td><td className="text-right">{r.items_new}</td><td className="text-right">{r.duplicates_merged}</td>
                  <td className="text-right">{r.stories_summarized}</td><td className="text-right">{r.summary_seconds}s</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
