"use server";

import { cookies } from "next/headers";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { ApiError, authFetch, COOKIE } from "@/lib/session";
import type { ActionResult, AnswerT, Me, QuestionDetail, QuizAttempt, SearchResult, SimilarHit } from "@/lib/types";

/** Server actions: the browser never sees the JWT; it lives in an httpOnly cookie. */

async function run<T>(fn: () => Promise<T>): Promise<ActionResult<T>> {
  try {
    return { ok: true, data: await fn() };
  } catch (e) {
    return { ok: false, error: e instanceof ApiError ? e.message : "Can't reach the server. Try again." };
  }
}

type OtpSent = { sent: boolean; email: string; dev_otp: string | null };

export async function requestSignup(input: { name: string; email: string; type: "student" | "alumni"; college: string }) {
  return run(() => authFetch<OtpSent>("/auth/register", { method: "POST", body: JSON.stringify(input) }));
}

export async function requestLogin(email: string) {
  return run(() => authFetch<OtpSent>("/auth/login", { method: "POST", body: JSON.stringify({ email }) }));
}

export async function verifyCode(email: string, code: string): Promise<ActionResult<{ onboarded: boolean }>> {
  const res = await run(() =>
    authFetch<{ token: string; user: Me }>("/auth/verify-otp", { method: "POST", body: JSON.stringify({ email, code }) }),
  );
  if (!res.ok) return res;
  (await cookies()).set(COOKIE, res.data!.token, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: 60 * 60 * 24 * 30,
  });
  return { ok: true, data: { onboarded: res.data!.user.onboarded } };
}

export async function logout() {
  (await cookies()).delete(COOKIE);
  redirect("/");
}

export async function saveProfile(update: Record<string, unknown>) {
  const res = await run(() => authFetch<Me>("/me", { method: "PUT", body: JSON.stringify(update) }));
  if (res.ok) revalidatePath("/", "layout");
  return res;
}

export async function requestWorkEmailCode(workEmail: string) {
  return run(() =>
    authFetch<OtpSent>("/me/verify-alumni", {
      method: "POST",
      body: JSON.stringify({ method: "work_email", work_email: workEmail }),
    }),
  );
}

export async function confirmWorkEmail(workEmail: string, code: string) {
  const res = await run(() =>
    authFetch<Me>("/me/verify-alumni/confirm", { method: "POST", body: JSON.stringify({ work_email: workEmail, code }) }),
  );
  if (res.ok) revalidatePath("/me");
  return res;
}

export async function requestLinkedinReview(linkedinUrl: string, note: string) {
  const res = await run(() =>
    authFetch<{ status: string }>("/me/verify-alumni", {
      method: "POST",
      body: JSON.stringify({ method: "linkedin", linkedin_url: linkedinUrl, note: note || null }),
    }),
  );
  if (res.ok) revalidatePath("/me");
  return res;
}

export async function telegramCode() {
  return run(() => authFetch<{ code: string; expires_in_minutes: number }>("/me/telegram-code", { method: "POST" }));
}

export async function unlinkTelegram() {
  const res = await run(() => authFetch("/me/telegram", { method: "DELETE" }));
  if (res.ok) revalidatePath("/me");
  return res;
}

export async function submitQuiz(quizId: number, answers: (number | null)[]) {
  const res = await run(() =>
    authFetch<QuizAttempt>(`/quiz/${quizId}/attempt`, { method: "POST", body: JSON.stringify({ answers }) }),
  );
  if (res.ok) revalidatePath("/quiz");
  return res;
}

export async function decideVerification(id: number, action: "approve" | "reject") {
  const res = await run(() =>
    authFetch(`/admin/verifications/${id}`, { method: "POST", body: JSON.stringify({ action }) }),
  );
  if (res.ok) revalidatePath("/admin");
  return res;
}

export async function followCompany(id: number, follow: boolean) {
  const res = await run(() => authFetch(`/companies/${id}/follow`, { method: follow ? "POST" : "DELETE" }));
  if (res.ok) revalidatePath("/", "layout");
  return res;
}

export async function saveRoadmap(id: number, slug: string, stages: { title: string; detail: string }[], note: string) {
  const res = await run(() =>
    authFetch(`/companies/${id}/roadmap`, { method: "PUT", body: JSON.stringify({ stages, note: note || null }) }),
  );
  if (res.ok) revalidatePath(`/companies/${slug}`);
  return res;
}

export async function addCompany(input: { name: string; description: string; aliases: string[] }) {
  const res = await run(() =>
    authFetch<{ id: number; slug: string; stories_matched: number }>("/admin/companies", { method: "POST", body: JSON.stringify(input) }),
  );
  if (res.ok) revalidatePath("/companies");
  return res;
}

// --- Ask Community ---
export async function findSimilar(title: string, body: string) {
  return run(() => authFetch<SimilarHit[]>("/questions/similar", { method: "POST", body: JSON.stringify({ title, body }) }));
}

export async function rewriteQuestion(input: { title: string; body: string; topic: string; company_id: number | null }) {
  return run(() =>
    authFetch<{ title: string; body: string; changed: boolean; model: string }>("/questions/rewrite", { method: "POST", body: JSON.stringify(input) }),
  );
}

export async function postQuestion(input: Record<string, unknown>) {
  const res = await run(() => authFetch<QuestionDetail>("/questions", { method: "POST", body: JSON.stringify(input) }));
  if (res.ok) revalidatePath("/community");
  return res;
}

export async function postAnswer(questionId: number, body: string) {
  const res = await run(() => authFetch<AnswerT>(`/questions/${questionId}/answers`, { method: "POST", body: JSON.stringify({ body }) }));
  if (res.ok) revalidatePath(`/questions/${questionId}`);
  return res;
}

export async function toggleHelpful(answerId: number) {
  return run(() => authFetch<{ helpful_votes: number; voted: boolean }>(`/answers/${answerId}/helpful`, { method: "POST" }));
}

export async function reportPost(targetType: "question" | "answer", targetId: number, reason: string, detail: string) {
  return run(() =>
    authFetch<{ reported: boolean; hidden: boolean }>("/reports", {
      method: "POST",
      body: JSON.stringify({ target_type: targetType, target_id: targetId, reason, detail: detail || null }),
    }),
  );
}

export async function searchCommunity(input: Record<string, unknown>) {
  return run(() => authFetch<SearchResult>("/community/search", { method: "POST", body: JSON.stringify(input) }));
}

export async function moderate(targetType: "question" | "answer", targetId: number, action: "remove" | "keep") {
  const res = await run(() => authFetch(`/admin/reports/${targetType}/${targetId}`, { method: "POST", body: JSON.stringify({ action }) }));
  if (res.ok) revalidatePath("/admin");
  return res;
}
