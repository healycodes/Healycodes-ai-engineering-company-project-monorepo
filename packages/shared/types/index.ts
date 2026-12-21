/**
 * Shared types for Nexova apps.
 * Domain models come from Milestone 2 (PR #1, feature/domain-models).
 */
export type Id = string;

export interface BaseEntity {
  id: Id;
  createdAt?: string;
  updatedAt?: string;
}

export type {
  AvailabilityStatus,
  Candidate,
  CandidateStatus,
  EnglishLevel,
  ProcessStage,
  SelectionProcess,
  SeniorityLevel,
  Vacancy,
  VacancyStatus,
} from "./models.ts";
