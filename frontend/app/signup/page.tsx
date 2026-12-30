import { redirect } from "next/navigation";
import { AuthFlow } from "@/components/AuthFlow";
import { AuthShell } from "@/components/AuthShell";
import { tryApi } from "@/lib/api";
import { getMe } from "@/lib/session";
import type { Options } from "@/lib/types";

export const metadata = { title: "Create your account · Inkling" };

export default async function SignupPage() {
  if (await getMe()) redirect("/");
  const options = await tryApi<Options>("/options", 0);
  return (
    <AuthShell title="Join your campus pulse" lede="Free for students and alumni of any college. No password: we email you a code each time.">
      <AuthFlow mode="signup" colleges={options?.colleges.map((c) => c.name) ?? []} />
    </AuthShell>
  );
}
