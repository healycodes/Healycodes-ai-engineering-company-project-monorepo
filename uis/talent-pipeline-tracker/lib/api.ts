import type {
  ApiValidationError,
  Candidate,
  CandidateFilters,
  CandidateInput,
  CandidatePatch,
  Note,
  NoteInput,
  NotesResponse,
  PaginatedCandidates,
} from "@/types/candidate";

const BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ??
  "https://playground.4geeks.com/tracker/api/v1"
).replace(/\/$/, "");

/** Error carrying a user-readable message and the HTTP status. */
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const FIELD_LABELS: Record<string, string> = {
  full_name: "Full name",
  email: "Email",
  phone: "Phone",
  position: "Position",
  linkedin_url: "LinkedIn",
  cv_url: "CV link",
  experience_years: "Years of experience",
  content: "Note",
};

/** Human-readable message for each HTTP status. Never shows raw codes or server internals. */
function messageForStatus(status: number): string {
  if (status === 404) return "Candidate not found. It may have been removed.";
  if (status === 401 || status === 403) return "You don’t have permission to do this. Contact support if you think this is a mistake.";
  if (status === 409) return "This record was changed by someone else. Reload the page and try again.";
  if (status === 429) return "Too many requests right now. Wait a moment and try again.";
  if (status >= 500) return "The talent pipeline service is having trouble right now. Please try again in a few minutes.";
  return "The request couldn’t be completed. Check the details and try again.";
}

async function toApiError(res: Response): Promise<ApiError> {
  let message = messageForStatus(res.status);
  // Only 4xx bodies describe a problem the user can fix. 5xx bodies may contain
  // internal details (stack traces, SQL, paths), so they are never shown.
  if (res.status >= 400 && res.status < 500 && res.status !== 404) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      // Body was not JSON. Keep the friendly status message.
    }
    if (body && typeof body === "object") {
      if ("detail" in body && Array.isArray((body as ApiValidationError).detail)) {
        message = (body as ApiValidationError).detail
          .map((d) => {
            const field = String(d?.loc?.[d.loc.length - 1] ?? "");
            return `${FIELD_LABELS[field] ?? "A field"}: ${d?.msg ?? "is not valid"}`;
          })
          .join(" · ");
      } else if ("error" in body && typeof body.error === "string" && body.error.trim()) {
        message = body.error;
      } else if ("detail" in body && typeof body.detail === "string" && body.detail.trim()) {
        message = body.detail;
      }
    }
  }
  return new ApiError(message, res.status);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      "Could not reach the talent pipeline service. Check your connection and try again.",
      0,
    );
  }
  if (!res.ok) throw await toApiError(res);
  if (res.status === 204) return undefined as T;
  // Scoped to the parse only: a malformed body must not surface "Unexpected token…".
  try {
    return (await res.json()) as T;
  } catch {
    throw new ApiError(
      "The service sent a response we couldn’t read. Please try again.",
      res.status,
    );
  }
}

/** Message safe to show users. Only ApiError messages are written for people. */
export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  return "Something went wrong. Please try again.";
}

// ---- Candidates (records) -------------------------------------------------

export async function getCandidates(
  filters: CandidateFilters = {},
): Promise<PaginatedCandidates> {
  const params = new URLSearchParams();
  if (filters.status) params.set("status", filters.status);
  if (filters.stage) params.set("stage", filters.stage);
  if (filters.search) params.set("search", filters.search);
  params.set("page", String(filters.page ?? 1));
  params.set("limit", String(filters.limit ?? 20));
  return request<PaginatedCandidates>(`/records?${params.toString()}`);
}

export async function getCandidate(id: string): Promise<Candidate> {
  return request<Candidate>(`/records/${encodeURIComponent(id)}`);
}

export async function createCandidate(input: CandidateInput): Promise<Candidate> {
  return request<Candidate>("/records", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function updateCandidate(
  id: string,
  input: CandidateInput,
): Promise<Candidate> {
  return request<Candidate>(`/records/${encodeURIComponent(id)}`, {
    method: "PUT",
    body: JSON.stringify(input),
  });
}

export async function patchCandidate(
  id: string,
  patch: CandidatePatch,
): Promise<Candidate> {
  return request<Candidate>(`/records/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

// ---- Notes ----------------------------------------------------------------

export async function getNotes(candidateId: string): Promise<Note[]> {
  const res = await request<NotesResponse>(
    `/records/${encodeURIComponent(candidateId)}/notes`,
  );
  return res?.data ?? [];
}

export async function createNote(
  candidateId: string,
  input: NoteInput,
): Promise<Note> {
  return request<Note>(`/records/${encodeURIComponent(candidateId)}/notes`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function deleteNote(candidateId: string, noteId: string): Promise<void> {
  await request<void>(
    `/records/${encodeURIComponent(candidateId)}/notes/${encodeURIComponent(noteId)}`,
    { method: "DELETE" },
  );
}
