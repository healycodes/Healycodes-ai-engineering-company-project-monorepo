import type { Metadata } from "next";
import { validateCandidate, validateVacancy } from "@repo/shared-types/domain";
import { PageHeader } from "@/components/layout/PageHeader";
import { CandidateValidator } from "@/components/checks/CandidateValidator";
import { Card } from "@/components/ui/Card";
import { candidates, vacancies } from "@/lib/data";

export const metadata: Metadata = { title: "Data checks" };

export default function ChecksPage() {
  const records = [
    ...candidates.map((candidate) => ({ id: candidate.id, name: candidate.fullName, kind: "Candidate", result: validateCandidate(candidate) })),
    ...vacancies.map((vacancy) => ({ id: vacancy.id, name: vacancy.title, kind: "Vacancy", result: validateVacancy(vacancy) })),
  ];
  const failing = records.filter((record) => !record.result.valid).length;

  return (
    <>
      <PageHeader
        title="Data checks"
        description="The Milestone 2 validation rules for candidates and vacancies, run on every stored record and on a candidate you edit below."
      />
      <div className="grid gap-6 lg:grid-cols-5">
        <CandidateValidator initial={candidates[0]!} />
        <Card title={`Stored records · ${failing === 0 ? "all valid" : `${failing} failing`}`} source={["validateCandidate", "validateVacancy"]} className="lg:col-span-2 self-start">
          <ul className="divide-y divide-slate-100 text-sm">
            {records.map((record) => (
              <li key={record.id} className="flex items-start justify-between gap-3 py-2">
                <span>
                  <span className="block text-slate-900">{record.name}</span>
                  <span className="text-xs text-slate-500">{record.kind} · {record.id}</span>
                </span>
                <span className={`text-xs font-medium ${record.result.valid ? "text-emerald-600" : "text-rose-600"}`}>
                  {record.result.valid ? "Valid" : record.result.errors.join(" ")}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  );
}
