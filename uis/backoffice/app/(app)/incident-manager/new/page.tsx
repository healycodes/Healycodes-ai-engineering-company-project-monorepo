import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { IncidentForm } from "@/components/incident-manager/IncidentForm";

export const metadata: Metadata = { title: "Register incident" };

export default function NewIncidentPage() {
  return (
    <>
      <PageHeader
        title="Register incident"
        description="All fields are required. New incidents start as Open. When the incident comes from an office, pick that office as the branch."
      />
      <IncidentForm />
    </>
  );
}
