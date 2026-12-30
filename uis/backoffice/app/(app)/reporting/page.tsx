import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { WeeklyPerformance } from "@/components/reporting/WeeklyPerformance";

export const metadata: Metadata = { title: "Weekly performance" };

export default function ReportingPage() {
  return (
    <>
      <PageHeader
        title="Weekly Office & Programme Performance"
        description="What each office spent on training and onboarding material, what it delivered, and where to pay attention. Updated every Monday with the week that has just ended."
      />
      <WeeklyPerformance />
    </>
  );
}
