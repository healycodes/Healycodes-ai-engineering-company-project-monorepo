/**
 * Data source for the backoffice. Today it reads the synthetic sample data in
 * packages/shared. When services/api exists, swap these for API calls.
 */
export {
  sampleCandidates as candidates,
  sampleProcesses as processes,
  sampleVacancies as vacancies,
} from "@repo/shared-types/sample-data";
