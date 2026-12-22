import type { Metadata } from "next";
import { ProfileForm } from "@/components/auth/ProfileForm";

export const metadata: Metadata = { title: "My profile · Nexova Talent Pipeline" };

export default function ProfilePage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">My profile</h1>
        <p className="mt-1 text-sm text-slate-600">Your account email and role, and the name and contact details on your profile.</p>
      </div>
      <ProfileForm />
    </div>
  );
}
