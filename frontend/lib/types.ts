/** Types for Phase 2 endpoints (auth, profile, learn, quiz). */
import type { Category, Signal, Story } from "./api";

export type Profile = {
  type: "student" | "alumni";
  year: number | null;
  branch: string | null;
  campus_id: number | null;
  campus: string | null;
  graduation_year: number | null;
  company: string | null;
  job_role: string | null;
  linkedin_url: string | null;
  badges: string[];
  public_fields: string[];
};

export type Me = {
  id: number;
  name: string;
  email: string;
  role: "user" | "admin";
  verified: boolean;
  onboarded: boolean;
  language: "en" | "te" | "hi";
  digest_time: string;
  telegram_linked: boolean;
  college: string;
  college_id: number;
  badge: string | null;
  interests: Category[];
  followed_companies: { id: number; name: string; slug: string }[];
  profile: Profile | null;
  streak: number;
  best_streak: number;
  verification_status: "pending" | "approved" | "rejected" | null;
};

export type College = { id: number; name: string; campuses: { id: number; name: string }[] };

export type Options = {
  colleges: College[];
  branches: string[];
  categories: Category[];
  languages: Record<string, string>;
};

export type Level = "beginner" | "intermediate" | "advanced";

export type LearnCard = {
  story_id: number;
  level: Level;
  concept: string;
  explanation: string;
  resource_title: string;
  resource_url: string;
  resource_type: "docs" | "video" | "article" | "course";
  task: string;
  task_minutes: number;
  interview_points: string[];
  generic: boolean;
};

export type QuizResult = { your_answer: number | null; correct_index: number; correct: boolean; explanation: string };
export type QuizAttempt = { score: number; total: number; results: QuizResult[] };
export type Quiz = {
  id: number;
  week: string;
  questions: { story_id: number; story_title: string | null; question: string; options: string[] }[];
  attempt: QuizAttempt | null;
  participants: number;
};

export type VerificationItem = {
  id: number;
  method: "work_email" | "linkedin";
  evidence: string;
  note: string | null;
  status: string;
  created_at: string;
  user: { id: number; name: string; badge: string | null; company: string | null; job_role: string | null };
};

/** Result shape every server action returns to client components. */
export type ActionResult<T = undefined> = { ok: true; data?: T } | { ok: false; error: string };

export type CompanySummary = {
  id: number;
  slug: string;
  name: string;
  description: string;
  followers: number;
  news_30d: number;
  latest_signal: Exclude<Signal, "news"> | null;
  latest_signal_at: string | null;
  has_roadmap: boolean;
  following: boolean;
};

export type Stage = { title: string; detail: string };

export type CompanyDetail = CompanySummary & {
  signal_counts: Record<Signal, number>;
  roadmap: Stage[];
  roadmap_updated_at: string | null;
  roadmap_author: { name: string; badge: string | null } | null;
  can_edit_roadmap: boolean;
  stories: Story[];
};

// --- Ask Community ---
export type Who = "anyone" | "peers" | "seniors" | "alumni";
export type YearFilter = "1" | "2" | "3" | "4" | "graduated";
export type Topic = "courses" | "clubs" | "hackathons" | "projects" | "internships" | "placements" | "higher_studies" | "gate" | "other";

export type Person = { id: number; name: string; badge: string | null; type: "student" | "alumni" | null; badges: string[] };

export type Question = {
  id: number;
  title: string;
  body: string;
  topic: Topic;
  topic_label: string;
  company: { id: number; name: string; slug: string } | null;
  target_who: Who;
  target_year: YearFilter | null;
  target_branch: string | null;
  target_campus_id: number | null;
  target_college_only: boolean;
  target_text: string;
  college: { id: number; name: string } | null;
  author: Person;
  status: "open" | "answered" | "closed";
  answer_count: number;
  answered_by_alumni: number;
  answered_by_students: number;
  created_at: string;
  can_answer: boolean;
  mine: boolean;
};

export type AnswerT = {
  id: number;
  body: string;
  helpful_votes: number;
  voted: boolean;
  mine: boolean;
  author: Person;
  via: "web" | "telegram";
  created_at: string;
};

export type QuestionDetail = Question & { answers: AnswerT[]; similar: Question[]; hidden: boolean };
export type QuestionPage = { items: Question[]; total: number };
export type SimilarHit = { question: Question; similarity: number; top_answer: AnswerT | null };
export type Citation = { n: number; answer_id: number; question_id: number; question_title: string; excerpt: string; author: string; helpful_votes: number };
export type SearchResult = { found: boolean; answer: string | null; citations: Citation[]; model: string; message: string | null };
export type Inbox = {
  to_answer: Question[];
  answers_to_mine: { question_id: number; question_title: string; answer_id: number; author: Person; excerpt: string; created_at: string; seen: boolean }[];
  unseen: number;
};
export type ReportGroup = {
  target_type: "question" | "answer";
  target_id: number;
  question_id: number;
  text: string;
  author: string;
  hidden: boolean;
  count: number;
  reasons: string[];
  details: string[];
  first_reported_at: string;
};
