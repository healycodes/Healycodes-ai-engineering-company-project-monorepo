import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { ReportDashboard } from "@/components/telemetry/ReportDashboard";

export const metadata: Metadata = { title: "System health" };

export default function TelemetryPage() {
  return (
    <>
      <PageHeader
        title="System health"
        description="Technical report for the engineering team, from the telemetry events: how much is happening, what fails, and how fast the API answers."
      />
      <ReportDashboard />
    </>
  );
}
