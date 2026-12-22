import type { Metadata } from "next";
import Link from "next/link";
import { AuthCard } from "@/components/auth/AuthForm";
import { RegisterForm } from "@/components/auth/RegisterForm";

export const metadata: Metadata = { title: "Create an account · Nexova Talent Pipeline" };

export default function RegisterPage() {
  return (
    <AuthCard
      title="Create an account"
      subtitle="You'll be logged in straight away."
      footer={<>Already have an account? <Link href="/login" className="font-medium text-nexova-accent hover:underline">Log in</Link></>}
    >
      <RegisterForm />
    </AuthCard>
  );
}
