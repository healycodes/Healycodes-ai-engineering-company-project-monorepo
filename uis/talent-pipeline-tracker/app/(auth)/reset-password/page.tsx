import type { Metadata } from "next";
import Link from "next/link";
import { AuthCard } from "@/components/auth/AuthForm";
import { ResetPasswordForm } from "@/components/auth/ResetPasswordForm";

export const metadata: Metadata = { title: "Choose a new password · Nexova Talent Pipeline" };

export default function ResetPasswordPage() {
  return (
    <AuthCard
      title="Choose a new password"
      subtitle="The link from your email works once."
      footer={<Link href="/login" className="font-medium text-nexova-accent hover:underline">Back to log in</Link>}
    >
      <ResetPasswordForm />
    </AuthCard>
  );
}
