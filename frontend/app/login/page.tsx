import { redirect } from "next/navigation";
import { AuthFlow } from "@/components/AuthFlow";
import { AuthShell } from "@/components/AuthShell";
import { getMe } from "@/lib/session";

export const metadata = { title: "Log in · Inkling" };

export default async function LoginPage() {
  if (await getMe()) redirect("/");
  return (
    <AuthShell title="Welcome back" lede="Enter your email and we'll send you a code to log in.">
      <AuthFlow mode="login" />
    </AuthShell>
  );
}
