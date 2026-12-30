/** Client for POST /agent/query in services/api: the support agent, which answers from Nexova's documents. */
import { authJson } from "./auth";

export const MAX_QUESTION = 500; // the same limit as the API

export function questionProblem(question: string): string | null {
  const length = question.trim().length;
  if (length < 3) return "Write a question first.";
  if (length > MAX_QUESTION) return `The question is too long. The limit is ${MAX_QUESTION} characters.`;
  return null;
}

/** The answer, never empty: an empty one would look like the assistant had nothing to say. */
export async function askKnowledgeBase(question: string): Promise<string> {
  const { answer } = await authJson<{ answer: string }>("/agent/query", {
    method: "POST",
    body: JSON.stringify({ question: question.trim() }),
  });
  if (!answer?.trim()) throw new Error("The assistant sent an empty answer. Please try again.");
  return answer.trim();
}
