/** Typed client for the Inkling API. Server components call FastAPI directly; the browser uses /api. */

export type Story = {
  id: number;
  title: string;
  url: string;
  summary: string | null;
  why_it_matters: string | null;
  category: Category | null;
  rank_score: number;
  source_count: number;
  primary_source: string | null;
  published_at: string;
  created_at: string;
  for_you?: boolean;
  companies?: CompanyTag[];
};

export type Signal = "news" | "hiring" | "internship" | "layoff";
export type CompanyTag = { id: number; name: string; slug: string; signal: Signal; following: boolean };

export type SourceLink = {
  source: string;
  source_type: "hn" | "reddit" | "rss" | "github";
  title: string;
  url: string;
  discussion_url: string | null;
  score: number;
  comments: number;
  published_at: string;
};

export type StoryDetail = Story & {
  rank: { engagement: number; recency: number; credibility: number; relevance: number | null };
  sources: SourceLink[];
  summary_model: string | null;
};

export type Digest = { date: string; generated_at: string | null; stories: Story[]; personalized?: boolean; streak?: number | null };
export type StoryPage = { items: Story[]; total: number; limit: number; offset: number };
export type CategoryCount = { category: Category; count: number };
export type Status = {
  last_run_at: string | null;
  last_status: string | null;
  stories_today: number;
  duplicates_merged_today: number;
  sources_enabled: number;
  ai_enabled?: boolean;
};

export type Category =
  | "AI/ML"
  | "Web Dev"
  | "DSA & Interviews"
  | "Careers & Hiring"
  | "Open Source"
  | "Cloud/DevOps"
  | "Security"
  | "Startups";

const SERVER_BASE = process.env.API_URL || "http://127.0.0.1:8000";

function base() {
  return typeof window === "undefined" ? SERVER_BASE : "/api";
}

export async function api<T>(path: string, revalidate = 300): Promise<T> {
  const res = await fetch(`${base()}${path}`, { next: { revalidate } });
  if (!res.ok) throw new Error(`API ${res.status} on ${path}`);
  return res.json() as Promise<T>;
}

/** Same as api() but returns null instead of throwing, for pages that render an offline state. */
export async function tryApi<T>(path: string, revalidate = 300): Promise<T | null> {
  try {
    return await api<T>(path, revalidate);
  } catch {
    return null;
  }
}
