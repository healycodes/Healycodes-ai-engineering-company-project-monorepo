"use client";

import { useState, type FormEvent } from "react";
import { askKnowledgeBase, MAX_QUESTION, questionProblem } from "@/lib/knowledge";

const EXAMPLES = [
  "How much does an 8-week training program cost?",
  "What happens if the shortlist doesn't work for the client?",
  "What's the status of ticket 12?",
  "How many USB-C hubs do we have in stock?",
];

type State =
  | { status: "idle" }
  | { status: "loading"; question: string }
  | { status: "error"; question: string; message: string }
  | { status: "done"; question: string; answer: string };

export function SalesAssistant() {
  const [question, setQuestion] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const [state, setState] = useState<State>({ status: "idle" });
  const loading = state.status === "loading";

  async function ask(text: string) {
    if (loading) return;
    const found = questionProblem(text);
    setProblem(found);
    if (found) return;
    const asked = text.trim();
    setState({ status: "loading", question: asked });
    try {
      setState({ status: "done", question: asked, answer: await askKnowledgeBase(asked) });
    } catch (error) {
      setState({ status: "error", question: asked, message: (error as Error).message });
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void ask(question);
  }

  return (
    <div data-dark-ready className="max-w-3xl">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">Sales assistant</h1>
      <p className="mt-1 max-w-2xl text-sm text-slate-600 dark:text-slate-400">
        Ask about our services, prices and common objections, or about a support ticket or the stock of a product. The assistant looks in the right place by itself.
      </p>

      <form onSubmit={submit} noValidate className="mt-8">
        <label htmlFor="question" className="text-sm font-medium text-slate-900 dark:text-slate-100">Your question</label>
        <textarea
          id="question"
          rows={3}
          maxLength={MAX_QUESTION}
          value={question}
          onChange={(event) => { setQuestion(event.target.value); setProblem(null); }}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              void ask(question);
            }
          }}
          aria-invalid={problem ? true : undefined}
          aria-describedby={problem ? "question-problem question-help" : "question-help"}
          className={`mt-1 block w-full resize-y rounded-lg border bg-white px-3 py-2 text-base text-slate-900 shadow-sm focus:outline-none focus:ring-2 sm:text-sm dark:bg-slate-900 dark:text-slate-100 ${
            problem
              ? "border-rose-400 focus:ring-rose-200 dark:border-rose-500 dark:focus:ring-rose-900"
              : "border-slate-300 focus:border-indigo-500 focus:ring-indigo-200 dark:border-slate-700 dark:focus:ring-indigo-900"
          }`}
        />
        {problem && <p id="question-problem" role="alert" className="mt-1 text-sm text-rose-700 dark:text-rose-400">{problem}</p>}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <p id="question-help" className="text-xs text-slate-500 dark:text-slate-400">
            Don&apos;t write names or details of clients or candidates.
          </p>
          <button
            type="submit"
            disabled={loading}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? "Looking…" : "Ask"}
          </button>
        </div>
      </form>

      <div aria-live="polite" className="mt-8">
        {state.status === "idle" && (
          <section aria-labelledby="examples">
            <h2 id="examples" className="text-sm font-medium text-slate-600 dark:text-slate-400">You can ask, for example</h2>
            <ul className="mt-2 divide-y divide-slate-200 border-y border-slate-200 dark:divide-slate-800 dark:border-slate-800">
              {EXAMPLES.map((example) => (
                <li key={example}>
                  <button
                    type="button"
                    onClick={() => { setQuestion(example); void ask(example); }}
                    className="w-full py-3 text-left text-sm text-indigo-700 hover:underline dark:text-indigo-300"
                  >
                    {example}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        {state.status !== "idle" && (
          <section className="rounded-xl bg-white p-6 shadow-sm ring-1 ring-slate-200 dark:bg-slate-900 dark:ring-slate-800">
            <h2 className="text-sm text-slate-500 dark:text-slate-400">{state.question}</h2>
            {state.status === "loading" && (
              <p className="mt-3 animate-pulse text-base text-slate-500 motion-reduce:animate-none dark:text-slate-400">
                Looking for the answer…
              </p>
            )}
            {state.status === "done" && (
              <p data-testid="answer" className="mt-3 whitespace-pre-line text-base leading-relaxed text-slate-900 dark:text-slate-100">{state.answer}</p>
            )}
            {state.status === "error" && (
              <div role="alert" className="mt-3">
                <p className="text-base font-medium text-rose-700 dark:text-rose-400">There is no answer yet</p>
                <p className="mt-1 text-sm text-slate-700 dark:text-slate-300">{state.message}</p>
                <button
                  type="button"
                  onClick={() => void ask(state.question)}
                  className="mt-4 rounded-lg px-3 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50 dark:text-slate-200 dark:ring-slate-700 dark:hover:bg-slate-800"
                >
                  Try again
                </button>
              </div>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
