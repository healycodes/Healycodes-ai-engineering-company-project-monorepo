import type { Metadata } from "next";
import { ChangePasswordForm } from "@/components/auth/ChangePasswordForm";
import { PageHeader } from "@/components/layout/PageHeader";

export const metadata: Metadata = { title: "Change password" };

export default function ChangePasswordPage() {
  return (
    <>
      <PageHeader title="Change password" description="You'll stay logged in here. Every other session is logged out." />
      <ChangePasswordForm />
    </>
  );
}
