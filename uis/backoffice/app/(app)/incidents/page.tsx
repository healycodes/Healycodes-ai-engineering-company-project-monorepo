import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { IncidentAnalyzer } from "@/components/incidents/IncidentAnalyzer";

export const metadata: Metadata = { title: "Incident analysis" };

export default function IncidentsPage() {
  return (
    <>
      <PageHeader
        title="Incident analysis"
        description="Upload the helpdesk ticket export (CSV). The file is checked against the support rules and summarised here. Customer emails never leave the server and are never shown."
      />
      <IncidentAnalyzer />
    </>
  );
}
