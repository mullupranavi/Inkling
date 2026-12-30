import Link from "next/link";

export default function NotFound() {
  return (
    <section className="sheet mt-12 max-w-xl p-6">
      <h1 className="text-2xl font-bold">This story isn&apos;t here</h1>
      <p className="mt-2 font-serif text-lg leading-7">It may be older than a week, or the link is wrong.</p>
      <Link href="/" className="link-underline mt-4 inline-block font-semibold">
        Go to today&apos;s stories
      </Link>
    </section>
  );
}
