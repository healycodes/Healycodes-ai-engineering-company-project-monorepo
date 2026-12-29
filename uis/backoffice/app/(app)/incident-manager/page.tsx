import type { Metadata } from "next";
import Link from "next/link";
import { PageHeader } from "@/components/layout/PageHeader";
import { IncidentBoard } from "@/components/incident-manager/IncidentBoard";

export const metadata: Metadata = { title: "Incident manager" };

export default function IncidentManagerPage() {
  return (
    <>
      <PageHeader
        title="Incident manager"
        description="Every incident from clients, branches and internal teams in one place. Filter by status, origin or branch, and move each incident through its lifecycle."
        actions={
          <Link href="/incident-manager/new" className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-500">
            Register incident
          </Link>
        }
      />
      <IncidentBoard />
    </>
  );
}
