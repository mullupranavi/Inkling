import "server-only";
import { cookies } from "next/headers";
import { cache } from "react";
import type { Me } from "./types";

/** Server-side helpers that call the API as the logged-in user (JWT kept in an httpOnly cookie). */

export const COOKIE = "cp_token";
const BASE = process.env.API_URL || "http://127.0.0.1:8000";

export async function token() {
  return (await cookies()).get(COOKIE)?.value;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** Call FastAPI with the user's token. Throws ApiError with the API's own message on failure. */
export async function authFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const t = await token();
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(t ? { Authorization: `Bearer ${t}` } : {}),
      ...(init.headers || {}),
    },
  });
  if (!res.ok) {
    let msg = `Something went wrong (${res.status}). Try again.`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail) && body.detail[0]?.msg) msg = String(body.detail[0].msg).replace(/^Value error, /, "");
    } catch {}
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

/** The current user, or null if logged out / token expired / API down. Fetched once per page load. */
export const getMe = cache(async (): Promise<Me | null> => {
  if (!(await token())) return null;
  try {
    return await authFetch<Me>("/me");
  } catch {
    return null;
  }
});

/** Like authFetch but returns null instead of throwing (for pages with an offline state). */
export async function tryAuth<T>(path: string): Promise<T | null> {
  if (path === "/inbox/count" && !(await token())) return null; // logged out: skip the round trip
  try {
    return await authFetch<T>(path);
  } catch {
    return null;
  }
}
