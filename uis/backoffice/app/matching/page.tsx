import type { Metadata } from "next";
import { Suspense } from "react";
import { PageHeader } from "@/components/layout/PageHeader";
import { VacancyMatcher } from "@/components/matching/VacancyMatcher";
import { candidates, vacancies } from "@/lib/data";

export const metadata: Metadata = { title: "Vacancy matching" };

export default function MatchingPage() {
  return (
    <>
      <PageHeader
        title="Vacancy matching"
        description="Candidates ranked against one vacancy, with the points behind every score. The ranking is advisory: a consultant reviews it and makes the final decision."
      />
      <Suspense>
        <VacancyMatcher candidates={candidates} vacancies={vacancies} />
      </Suspense>
    </>
  );
}
