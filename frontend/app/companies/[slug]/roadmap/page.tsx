import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { RoadmapEditor } from "@/components/RoadmapEditor";
import { getMe, tryAuth } from "@/lib/session";
import type { CompanyDetail } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: "Edit roadmap · Inkling" };

export default async function EditRoadmapPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const me = await getMe();
  if (!me) redirect("/login");
  const company = await tryAuth<CompanyDetail>(`/companies/${encodeURIComponent(slug)}`);
  if (!company) notFound();

  return (
    <div className="mx-auto max-w-2xl pt-10 sm:pt-14">
      <Link href={`/companies/${company.slug}`} className="link-underline text-sm font-semibold">Back to {company.name}</Link>
      <h1 className="mt-4 text-[clamp(2rem,6vw,3.4rem)] font-extrabold leading-[0.95] tracking-[-0.035em]">
        {company.name} prep roadmap
      </h1>
      {company.can_edit_roadmap ? (
        <>
          <p className="mt-3 font-serif text-lg leading-7 text-ink-soft">
            List the rounds in order. Juniors read this before their drive, so be specific about format and preparation.
          </p>
          <div className="mt-8">
            <RoadmapEditor id={company.id} slug={company.slug} name={company.name} initial={company.roadmap} />
          </div>
        </>
      ) : (
        <p className="sheet mt-6 p-6 font-serif text-lg leading-7">
          Only admins and verified alumni who work at {company.name} can edit this roadmap. If you work there, add{" "}
          {company.name} as your company and verify on <Link href="/me" className="link-underline font-display font-semibold">your profile</Link>.
        </p>
      )}
    </div>
  );
}
