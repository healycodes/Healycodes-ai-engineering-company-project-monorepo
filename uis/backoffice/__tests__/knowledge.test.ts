/** lib/knowledge.ts: the question that is sent and what comes back. */
import { setToken } from "@/lib/auth";
import { askKnowledgeBase, questionProblem } from "@/lib/knowledge";

const answer = (status: number, body: unknown) => {
  global.fetch = jest.fn().mockResolvedValue({ ok: status < 400, status, json: async () => body });
};
beforeEach(() => setToken("token"));

test("a question needs between 3 and 500 characters", () => {
  expect(questionProblem("  a ")).toBe("Write a question first.");
  expect(questionProblem("x".repeat(501))).toMatch(/too long/);
  expect(questionProblem("How much is it?")).toBeNull();
});

test("happy: sends the question and returns the answer", async () => {
  answer(200, { answer: " It starts at 6,200 USD. " });
  await expect(askKnowledgeBase(" How much? ")).resolves.toBe("It starts at 6,200 USD.");
  const [url, init] = (global.fetch as jest.Mock).mock.calls[0];
  expect(url).toMatch(/\/knowledge\/query$/);
  expect(init.method).toBe("POST");
  expect(JSON.parse(init.body)).toEqual({ question: "How much?" });
});

test("failure: the API's message reaches the page", async () => {
  answer(503, { detail: "The assistant is not available right now. Please try again in a moment." });
  await expect(askKnowledgeBase("How much?")).rejects.toThrow("The assistant is not available right now");
});

test("failure: an empty answer is an error, not an answer", async () => {
  answer(200, { answer: " " });
  await expect(askKnowledgeBase("How much?")).rejects.toThrow("empty answer");
});
