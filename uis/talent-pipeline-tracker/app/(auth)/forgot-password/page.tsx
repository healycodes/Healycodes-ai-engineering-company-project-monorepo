import type { Metadata } from "next";
import Link from "next/link";
import { AuthCard } from "@/components/auth/AuthForm";
import { ForgotPasswordForm } from "@/components/auth/ForgotPasswordForm";

export const metadata: Metadata = { title: "Forgot your password? · Nexova Talent Pipeline" };

export default function ForgotPasswordPage() {
  return (
    <AuthCard
      title="Forgot your password?"
      subtitle="Enter your email and we'll send you a link to choose a new one."
      footer={<>No account yet? <Link href="/register" className="font-medium text-nexova-accent hover:underline">Register</Link></>}
    >
      <ForgotPasswordForm />
    </AuthCard>
  );
}
