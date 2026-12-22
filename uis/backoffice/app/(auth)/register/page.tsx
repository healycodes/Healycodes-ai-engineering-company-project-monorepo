import type { Metadata } from "next";
import Link from "next/link";
import { AuthCard } from "@/components/auth/AuthCard";
import { RegisterForm } from "@/components/auth/RegisterForm";

export const metadata: Metadata = { title: "Create an account" };

export default function RegisterPage() {
  return (
    <AuthCard
      title="Create an account"
      subtitle="You'll be logged in straight away."
      footer={<>Already have an account? <Link href="/login" className="font-medium text-indigo-600 hover:underline">Log in</Link></>}
    >
      <RegisterForm />
    </AuthCard>
  );
}
