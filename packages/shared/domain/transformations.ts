import type {
  Candidate, CandidateStatus, EnglishLevel, SelectionProcess, SeniorityLevel, Vacancy,
} from "../types/models.ts";

const seniorityLevels: SeniorityLevel[] = ["Junior", "Semi-Senior", "Senior", "Lead", "Executive"];
const englishLevels: EnglishLevel[] = ["A1", "A2", "B1", "B2", "C1", "C2", "Native"];
const candidateStatuses: CandidateStatus[] = ["Active", "In process", "Hired", "Inactive"];

/** One scored criterion, with the reason a consultant can repeat to the client or candidate. */
export interface ScoreComponent {
  criterion: "Skills" | "Experience" | "Seniority" | "English" | "Salary";
  points: number;
  maxPoints: number;
  reason: string;
}

export interface ScoreBreakdown {
  total: number;
  components: ScoreComponent[];
}

/**
 * Scores a candidate against a vacancy (0–100) and explains every point.
 * The score is advisory: a consultant makes the final decision.
 */
export function explainCandidateScore(candidate: Candidate, vacancy: Vacancy): ScoreBreakdown {
  const skills = new Set(candidate.skills.map((skill) => skill.toLowerCase()));
  const requiredMatched = vacancy.requiredSkills.filter((skill) => skills.has(skill.toLowerCase()));
  const requiredMissing = vacancy.requiredSkills.filter((skill) => !skills.has(skill.toLowerCase()));
  const requiredMatches = requiredMatched.length;
  const requiredPoints = vacancy.requiredSkills.length > 0 && requiredMatches === vacancy.requiredSkills.length
    ? 40
    : vacancy.requiredSkills.length > 0 && requiredMatches / vacancy.requiredSkills.length >= 0.5 ? 20 : 0;
  const preferredMatched = vacancy.preferredSkills.filter((skill) => skills.has(skill.toLowerCase()));
  const preferredMatches = preferredMatched.length;
  const skillPoints = Math.min(40, requiredPoints + Math.min(20, preferredMatches * 10));

  const experience = candidate.yearsOfExperience;
  const distance = experience < vacancy.minYearsExperience
    ? vacancy.minYearsExperience - experience
    : Math.max(0, experience - vacancy.maxYearsExperience);
  const experiencePoints = distance === 0 ? 20 : distance <= 2 ? 10 : 0;

  const seniorityDistance = Math.abs(seniorityLevels.indexOf(candidate.seniority) - seniorityLevels.indexOf(vacancy.requiredSeniority));
  const seniorityPoints = seniorityDistance === 0 ? 15 : seniorityDistance === 1 ? 7 : 0;
  const englishPoints = englishLevels.indexOf(candidate.englishLevel) >= englishLevels.indexOf(vacancy.requiredEnglishLevel) ? 15 : 0;
  const salaryPoints = candidate.expectedSalary >= vacancy.salaryRangeMin && candidate.expectedSalary <= vacancy.salaryRangeMax
    ? 10 : candidate.expectedSalary > vacancy.salaryRangeMax && candidate.expectedSalary <= vacancy.salaryRangeMax * 1.2 ? 5 : 0;

  const range = `${vacancy.minYearsExperience}–${vacancy.maxYearsExperience}`;
  const components: ScoreComponent[] = [
    {
      criterion: "Skills",
      points: skillPoints,
      maxPoints: 40,
      reason: `Required ${requiredMatches}/${vacancy.requiredSkills.length}`
        + (requiredMissing.length > 0 ? ` (missing ${requiredMissing.join(", ")})` : "")
        + `, preferred ${preferredMatches}/${vacancy.preferredSkills.length}`
        + (preferredMatched.length > 0 ? ` (${preferredMatched.join(", ")})` : ""),
    },
    {
      criterion: "Experience",
      points: experiencePoints,
      maxPoints: 20,
      reason: distance === 0
        ? `${experience} years, inside the ${range} range`
        : `${experience} years, ${distance} ${distance === 1 ? "year" : "years"} outside the ${range} range`,
    },
    {
      criterion: "Seniority",
      points: seniorityPoints,
      maxPoints: 15,
      reason: seniorityDistance === 0
        ? `${candidate.seniority}, as required`
        : `${candidate.seniority}, ${seniorityDistance} ${seniorityDistance === 1 ? "level" : "levels"} from ${vacancy.requiredSeniority}`,
    },
    {
      criterion: "English",
      points: englishPoints,
      maxPoints: 15,
      reason: englishPoints > 0
        ? `${candidate.englishLevel} meets ${vacancy.requiredEnglishLevel}`
        : `${candidate.englishLevel} is below ${vacancy.requiredEnglishLevel}`,
    },
    {
      criterion: "Salary",
      points: salaryPoints,
      maxPoints: 10,
      reason: salaryPoints === 10
        ? "Expected salary inside the vacancy range"
        : salaryPoints === 5
          ? "Expected salary up to 20% above the range"
          : candidate.expectedSalary < vacancy.salaryRangeMin
            ? "Expected salary below the range"
            : "Expected salary more than 20% above the range",
    },
  ];

  return { total: components.reduce((sum, component) => sum + component.points, 0), components };
}

export function calculateCandidateScore(candidate: Candidate, vacancy: Vacancy): number {
  return explainCandidateScore(candidate, vacancy).total;
}

export function rankCandidatesForVacancy(candidates: Candidate[], vacancy: Vacancy): Array<{ candidate: Candidate; score: number }> {
  return candidates.map((candidate) => ({ candidate, score: calculateCandidateScore(candidate, vacancy) }))
    .sort((left, right) => right.score - left.score);
}

export function groupCandidatesBySeniority(candidates: Candidate[]): Record<SeniorityLevel, Candidate[]> {
  const groups = seniorityLevels.reduce((result, level) => {
    result[level] = [];
    return result;
  }, {} as Record<SeniorityLevel, Candidate[]>);
  for (const candidate of candidates) {
    groups[candidate.seniority].push(candidate);
  }
  return groups;
}

export function countCandidatesByStatus(candidates: Candidate[]): Record<CandidateStatus, number> {
  const counts = Object.fromEntries(candidateStatuses.map((status) => [status, 0])) as Record<CandidateStatus, number>;
  for (const candidate of candidates) {
    counts[candidate.status]++;
  }
  return counts;
}

export function calculateAverageSalary(candidates: Candidate[]): number {
  if (candidates.length === 0) return 0;
  const sum = candidates.reduce((total, candidate) => total + candidate.expectedSalary, 0);
  return Math.round((sum / candidates.length) * 100) / 100;
}

export function findTopSkills(candidates: Candidate[], topN: number): Array<{ skill: string; count: number }> {
  const counts = new Map<string, { skill: string; count: number }>();
  for (const candidate of candidates) {
    const seen = new Set<string>();
    for (const skill of candidate.skills) {
      const key = skill.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      const current = counts.get(key);
      counts.set(key, { skill: current?.skill ?? skill, count: (current?.count ?? 0) + 1 });
    }
  }
  return [...counts.values()]
    .sort((left, right) => right.count - left.count || left.skill.localeCompare(right.skill))
    .slice(0, Math.max(0, topN));
}

export function calculateVacancyFillRate(processes: SelectionProcess[]): number {
  if (processes.length === 0) return 0;
  return Math.round(processes.filter((process) => process.stage === "Hired").length / processes.length * 10000) / 100;
}
