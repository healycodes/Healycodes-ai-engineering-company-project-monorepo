import type { Metadata } from "next";
import Link from "next/link";
import { AuthCard } from "@/components/auth/AuthCard";
import { ResetPasswordForm } from "@/components/auth/ResetPasswordForm";

export const metadata: Metadata = { title: "Choose a new password" };

export default function ResetPasswordPage() {
  return (
    <AuthCard
      title="Choose a new password"
      subtitle="The link from your email works once."
      footer={<Link href="/login" className="font-medium text-indigo-600 hover:underline">Back to log in</Link>}
    >
      <ResetPasswordForm />
    </AuthCard>
  );
}
