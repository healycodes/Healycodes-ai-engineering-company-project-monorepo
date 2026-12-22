import type { Metadata } from "next";
import { ProfileForm } from "@/components/auth/ProfileForm";
import { PageHeader } from "@/components/layout/PageHeader";

export const metadata: Metadata = { title: "My profile" };

export default function ProfilePage() {
  return (
    <>
      <PageHeader title="My profile" description="Your account email and role, and the name and contact details on your profile." />
      <ProfileForm />
    </>
  );
}
