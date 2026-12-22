import type { Metadata } from "next";
import Link from "next/link";
import { AuthCard } from "@/components/auth/AuthCard";
import { LoginForm } from "@/components/auth/LoginForm";

export const metadata: Metadata = { title: "Log in" };

export default function LoginPage() {
  return (
    <AuthCard
      title="Log in"
      subtitle="Use your Nexova staff account."
      footer={<>No account yet? <Link href="/register" className="font-medium text-indigo-600 hover:underline">Register</Link></>}
    >
      <LoginForm />
    </AuthCard>
  );
}
