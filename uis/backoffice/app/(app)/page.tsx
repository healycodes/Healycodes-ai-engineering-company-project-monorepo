import Link from "next/link";
import {
  calculateAverageSalary, calculateVacancyFillRate, countCandidatesByStatus, filterByCriteria,
  findCandidateById, findTopSkills, groupBy, groupCandidatesBySeniority, rankCandidatesForVacancy,
} from "@repo/shared-types/domain";
import type { ProcessStage } from "@repo/shared-types/types";
import { PageHeader } from "@/components/layout/PageHeader";
import { ProposalRequests } from "@/components/rfp/ProposalRequests";
import { Badge } from "@/components/ui/Badge";
import { BarList } from "@/components/ui/BarList";
import { Card } from "@/components/ui/Card";
import { StatTile } from "@/components/ui/StatTile";
import { candidates, processes, vacancies } from "@/lib/data";
import { formatPercent, formatSalary } from "@/lib/format";

const stageOrder: ProcessStage[] = [
  "Screening", "Interview", "Technical test", "Final interview", "Offer", "Hired", "Rejected",
];

export default function DashboardPage() {
  const byStatus = countCandidatesByStatus(candidates);
  const bySeniority = groupCandidatesBySeniority(candidates);
  const topSkills = findTopSkills(candidates, 6);
  const byStage = groupBy(processes, (process) => process.stage);
  const openVacancies = filterByCriteria(vacancies, { status: "Open" });

  return (
    <>
      <PageHeader
        title="Talent Selection dashboard"
        description="Live view of the candidate pool and open searches, computed on screen by the Milestone 2 domain logic in packages/shared."
      />

      <ProposalRequests />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4 mb-6">
        <StatTile
          label="Candidates"
          value={String(candidates.length)}
          detail={`${byStatus.Active} active, ${byStatus["In process"]} in process`}
          source="countCandidatesByStatus"
        />
        <StatTile
          label="Avg expected salary"
          value={formatSalary(calculateAverageSalary(candidates))}
          detail="Monthly, all candidates"
          source="calculateAverageSalary"
        />
        <StatTile
          label="Fill rate"
          value={formatPercent(calculateVacancyFillRate(processes))}
          detail={`${processes.length} selection processes`}
          source="calculateVacancyFillRate"
        />
        <StatTile
          label="Open vacancies"
          value={String(openVacancies.length)}
          detail={`${vacancies.length} vacancies in total`}
          source="filterByCriteria"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-3 mb-6">
        <Card title="Candidates by status" source="countCandidatesByStatus">
          <BarList items={Object.entries(byStatus).map(([label, value]) => ({ label, value }))} />
        </Card>
        <Card title="Candidates by seniority" source="groupCandidatesBySeniority">
          <BarList items={Object.entries(bySeniority).map(([label, group]) => ({ label, value: group.length }))} />
        </Card>
        <Card title="Most common skills" source="findTopSkills">
          <BarList items={topSkills.map(({ skill, count }) => ({ label: skill, value: count }))} />
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card title="Vacancies and best current match" source={["rankCandidatesForVacancy", "calculateVacancyFillRate"]} className="lg:col-span-3">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th scope="col" className="pb-2 font-medium">Vacancy</th>
                  <th scope="col" className="pb-2 font-medium">Status</th>
                  <th scope="col" className="pb-2 font-medium">Top match</th>
                  <th scope="col" className="pb-2 font-medium text-right">Fill rate</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {vacancies.map((vacancy) => {
                  const [best] = rankCandidatesForVacancy(candidates, vacancy);
                  const vacancyProcesses = filterByCriteria(processes, { vacancyId: vacancy.id });
                  return (
                    <tr key={vacancy.id}>
                      <td className="py-3 pr-4">
                        <Link href={`/matching?vacancy=${vacancy.id}`} className="font-medium text-indigo-700 hover:underline">
                          {vacancy.title}
                        </Link>
                        <p className="text-xs text-slate-500">{vacancy.companyName}</p>
                      </td>
                      <td className="py-3 pr-4"><Badge>{vacancy.status}</Badge></td>
                      <td className="py-3 pr-4">
                        {best ? (
                          <>
                            {best.candidate.fullName} <span className="tabular-nums text-slate-500">· {best.score}/100</span>
                          </>
                        ) : "—"}
                      </td>
                      <td className="py-3 text-right tabular-nums">
                        {formatPercent(calculateVacancyFillRate(vacancyProcesses))}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Selection pipeline" source={["groupBy", "findCandidateById"]} className="lg:col-span-2">
          <ol className="space-y-3">
            {stageOrder.filter((stage) => byStage[stage]).map((stage) => (
              <li key={stage}>
                <div className="flex items-center justify-between">
                  <Badge>{stage}</Badge>
                  <span className="text-xs tabular-nums text-slate-500">{byStage[stage]!.length}</span>
                </div>
                <p className="mt-1 text-sm text-slate-600">
                  {byStage[stage]!.map((process) => findCandidateById(candidates, process.candidateId)?.fullName ?? process.candidateId).join(", ")}
                </p>
              </li>
            ))}
          </ol>
        </Card>
      </div>
    </>
  );
}
