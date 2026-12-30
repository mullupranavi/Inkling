import type { Metadata, Viewport } from "next";
import Link from "next/link";
import { getMe, tryAuth } from "@/lib/session";
import "./globals.css";

export const metadata: Metadata = {
  title: "Inkling: a small daily dose of tech, and answers from seniors",
  description: "The 7 tech stories that matter for college students today, summarised in plain English with links to the source.",
};

export const viewport: Viewport = { themeColor: "#EEF2F7", width: "device-width", initialScale: 1 };

function Wordmark() {
  return (
    <Link href="/" className="group flex items-center gap-2" aria-label="Inkling home">
      {/* An ink drop with a spark: a small idea, every day. */}
      <svg width="26" height="28" viewBox="0 0 26 28" aria-hidden className="shrink-0">
        <path d="M11 3C11 3 3.5 12.2 3.5 17.8a7.5 7.5 0 0 0 15 0C18.5 12.2 11 3 11 3Z" fill="#13203B" />
        <ellipse cx="8.4" cy="18.6" rx="2.1" ry="2.9" fill="#FFE066" transform="rotate(-18 8.4 18.6)" />
        <path d="M21 2.5l.9 2.6 2.6.9-2.6.9-.9 2.6-.9-2.6-2.6-.9 2.6-.9Z" fill="#FF3B5C" />
      </svg>
      <span className="text-[1.35rem] font-extrabold tracking-[-0.03em]" style={{ fontStretch: "85%" }}>
        Inkling
      </span>
    </Link>
  );
}

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // Both requests at once; getMe is cached per request, so pages that call it again don't re-fetch.
  const [me, inbox] = await Promise.all([getMe(), tryAuth<{ unseen: number }>("/inbox/count")]);
  return (
    <html lang="en">
      <body className="min-h-dvh">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 sheet px-3 py-2">
          Skip to stories
        </a>
        <header className="mx-auto flex max-w-page items-center justify-between gap-4 px-5 pt-5 sm:px-8">
          <Wordmark />
          <nav className="flex items-center gap-0.5 text-[0.95rem] font-semibold sm:gap-1">
            <Link href="/" className="hidden rounded-full px-2.5 py-1.5 hover:bg-white sm:inline-block sm:px-3">
              Today
            </Link>
            <Link href="/browse" className="hidden rounded-full px-2.5 py-1.5 hover:bg-white sm:inline-block sm:px-3">
              Browse
            </Link>
            <Link href="/community" className="hidden rounded-full px-2.5 py-1.5 hover:bg-white sm:inline-block sm:px-3">
              Community
            </Link>
            <Link href="/companies" className="hidden rounded-full px-2.5 py-1.5 hover:bg-white sm:inline-block sm:px-3">
              Companies
            </Link>
            <Link href="/quiz" className="hidden rounded-full px-2.5 py-1.5 hover:bg-white sm:inline-block sm:px-3">
              Quiz
            </Link>
            {me && (
              <Link href="/inbox" className="relative rounded-full px-2.5 py-1.5 hover:bg-white sm:px-3" aria-label={`Inbox${inbox?.unseen ? `, ${inbox.unseen} new` : ""}`}>
                Inbox
                {!!inbox?.unseen && (
                  <span className="absolute -right-0.5 -top-0.5 grid h-5 min-w-5 place-items-center rounded-full border-2 border-paper bg-pulse px-1 text-[0.68rem] font-black text-white">
                    {inbox.unseen > 9 ? "9+" : inbox.unseen}
                  </span>
                )}
              </Link>
            )}
            {me ? (
              <Link
                href="/me"
                className="ml-1 flex items-center gap-2 rounded-full border-2 border-ink bg-white py-1 pl-1 pr-3 hover:bg-paper"
                aria-label={`Your profile, ${me.streak}-day streak`}
              >
                <span className="grid h-7 min-w-7 place-items-center rounded-full bg-pulse px-1.5 text-sm font-extrabold tabular-nums text-white" title="Day streak">
                  {me.streak}
                </span>
                <span className="hidden sm:inline">{me.name.split(" ")[0]}</span>
              </Link>
            ) : (
              <>
                <Link href="/login" className="hidden rounded-full px-3 py-1.5 hover:bg-white sm:inline-block">
                  Log in
                </Link>
                <Link href="/signup" className="ml-1 rounded-full border-2 border-ink bg-ink px-3.5 py-1.5 text-white hover:bg-ink-soft">
                  Sign up
                </Link>
              </>
            )}
          </nav>
        </header>
        <main id="main" className="mx-auto max-w-page px-5 pb-20 sm:px-8">
          {children}
        </main>
        {/* Thumb-reach navigation on phones. */}
        <nav aria-label="Sections" className="fixed inset-x-0 bottom-0 z-40 border-t-2 border-ink bg-white/95 backdrop-blur sm:hidden">
          <ul className="grid grid-cols-5 text-center text-[0.72rem] font-bold tracking-tight">
            {[
              ["/", "Today"],
              ["/browse", "Browse"],
              ["/community", "Community"],
              ["/companies", "Companies"],
              ["/quiz", "Quiz"],
            ].map(([href, label]) => (
              <li key={href}>
                <Link href={href} className="block py-3.5 active:bg-paper">{label}</Link>
              </li>
            ))}
          </ul>
        </nav>
        <footer className="mx-auto max-w-page px-5 pb-24 sm:pb-10 text-sm text-ink-soft sm:px-8">
          <p className="max-w-prose border-t-2 border-ink/80 pt-4">
            Summaries are written by Inkling from short excerpts. Every story links to its original source; read the
            full piece there. Open to students and alumni of every college.
          </p>
        </footer>
      </body>
    </html>
  );
}
