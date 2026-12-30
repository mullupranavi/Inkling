import { notFound, redirect } from "next/navigation";
import { decideVerification, moderate } from "@/app/actions";
import Link from "next/link";
import { AdminCompanyForm } from "@/components/AdminCompanyForm";
import { getMe, tryAuth } from "@/lib/session";
import type { ReportGroup, VerificationItem } from "@/lib/types";
import { timeAgo } from "@/lib/format";

export const dynamic = "force-dynamic";
export const metadata = { title: "Admin · Inkling" };

export default async function AdminPage() {
  const me = await getMe();
  if (!me) redirect("/login");
  if (me.role !== "admin") notFound();
  const [queue, reports] = await Promise.all([
    tryAuth<VerificationItem[]>("/admin/verifications?status=pending").then((r) => r ?? []),
    tryAuth<ReportGroup[]>("/admin/reports").then((r) => r ?? []),
  ]);

  return (
    <div className="pt-10 sm:pt-14">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-[clamp(2.2rem,6vw,3.6rem)] font-extrabold leading-[0.95] tracking-[-0.04em]">Admin</h1>
        <Link href="/admin/metrics" className="rounded-full border-2 border-ink bg-ink px-4 py-2 font-bold text-white hover:bg-ink-soft">Metrics dashboard</Link>
      </div>
      <section className="sheet mt-8 p-6 sm:p-8">
        <h2 className="mb-5 text-2xl font-extrabold tracking-[-0.02em]">Add a company</h2>
        <AdminCompanyForm />
      </section>
      <h2 className="mt-12 text-2xl font-extrabold tracking-[-0.02em]">Reported posts</h2>
      {reports.length === 0 ? (
        <p className="mt-2 font-serif text-lg text-ink-soft">No open reports.</p>
      ) : (
        <ul className="mt-3">
          {reports.map((r) => (
            <li key={`${r.target_type}-${r.target_id}`} className="border-t-2 border-ink/80 py-5">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="rounded-full bg-pulse px-2.5 font-bold leading-6 text-white">{r.count} {r.count === 1 ? "report" : "reports"}</span>
                <span className="font-semibold">{r.reasons.join(", ")}</span>
                <span className="text-ink-soft">{r.target_type} by {r.author}{r.hidden && ", hidden now"}</span>
              </div>
              <p className="mt-2 max-w-[70ch] whitespace-pre-line font-serif leading-7">{r.text}</p>
              {r.details.length > 0 && <p className="mt-1 text-sm text-ink-soft">Reporters said: {r.details.join(" / ")}</p>}
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <form action={async () => { "use server"; await moderate(r.target_type, r.target_id, "remove"); }}>
                  <button className="rounded-full border-2 border-ink bg-pulse px-4 py-1.5 font-bold text-white">Remove</button>
                </form>
                <form action={async () => { "use server"; await moderate(r.target_type, r.target_id, "keep"); }}>
                  <button className="rounded-full border-2 border-ink bg-white px-4 py-1.5 font-bold hover:bg-paper">Keep it up</button>
                </form>
                <Link href={`/questions/${r.question_id}`} className="link-underline text-sm font-semibold">Open the thread</Link>
              </div>
            </li>
          ))}
        </ul>
      )}
      <h2 className="mt-12 text-2xl font-extrabold tracking-[-0.02em]">Alumni to verify</h2>
      <p className="mt-2 font-serif text-lg text-ink-soft">Open each LinkedIn profile, check the education section, then approve or reject.</p>
      {queue.length === 0 ? (
        <p className="sheet mt-8 max-w-xl p-6 font-serif text-lg">Nothing waiting. New LinkedIn requests show up here.</p>
      ) : (
        <ul className="mt-8">
          {queue.map((r) => (
            <li key={r.id} className="flex flex-wrap items-center gap-x-6 gap-y-3 border-t-2 border-ink/80 py-5">
              <div className="min-w-0 flex-1">
                <p className="text-lg font-extrabold">{r.user.name} <span className="font-semibold text-ink-soft">{r.user.badge}</span></p>
                <p className="text-sm text-ink-soft">
                  {r.user.job_role && `${r.user.job_role}, `}asked {timeAgo(r.created_at)}
                </p>
                <a href={r.evidence} target="_blank" rel="noopener noreferrer" className="link-underline break-all text-sm font-semibold">{r.evidence}</a>
                {r.note && <p className="mt-1 font-serif">{r.note}</p>}
              </div>
              <form action={async () => { "use server"; await decideVerification(r.id, "approve"); }}>
                <button className="rounded-full border-2 border-ink bg-hl-career px-4 py-2 font-bold">Approve</button>
              </form>
              <form action={async () => { "use server"; await decideVerification(r.id, "reject"); }}>
                <button className="rounded-full border-2 border-ink bg-white px-4 py-2 font-bold hover:bg-paper">Reject</button>
              </form>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
