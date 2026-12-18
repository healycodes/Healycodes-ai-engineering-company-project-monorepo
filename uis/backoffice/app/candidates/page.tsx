import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { CandidateExplorer } from "@/components/candidates/CandidateExplorer";
import { SalaryLookup } from "@/components/candidates/SalaryLookup";
import { candidates } from "@/lib/data";

export const metadata: Metadata = { title: "Candidates" };

export default function CandidatesPage() {
  return (
    <>
      <PageHeader
        title="Candidates"
        description="Filter, sort and look up candidates. Every control below runs a Milestone 2 function from packages/shared on the sample pool."
      />
      <CandidateExplorer candidates={candidates} />
      <SalaryLookup candidates={candidates} />
    </>
  );
}
