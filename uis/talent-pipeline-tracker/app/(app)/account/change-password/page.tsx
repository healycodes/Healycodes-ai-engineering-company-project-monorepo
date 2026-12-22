import type { Metadata } from "next";
import { ChangePasswordForm } from "@/components/auth/ChangePasswordForm";

export const metadata: Metadata = { title: "Change password · Nexova Talent Pipeline" };

export default function ChangePasswordPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Change password</h1>
        <p className="mt-1 text-sm text-slate-600">You&apos;ll stay logged in here. Every other session is logged out.</p>
      </div>
      <ChangePasswordForm />
    </div>
  );
}
