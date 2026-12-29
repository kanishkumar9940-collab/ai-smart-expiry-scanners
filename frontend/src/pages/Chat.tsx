import { useState } from "react";

import * as api from "../lib/api";
import type { ChatResponse } from "../types/chat";

const suggestedQuestions = [
  "How many products are in my inventory?",
  "Which products expire this month?",
  "Which products have expired?",
  "Show my saved products by category.",
  "Which saved products are missing dates?",
  "Which product expires first?",
];

export function Chat() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<ChatResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setAnswer(null);
    try {
      setAnswer(await api.chat(question));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chat request failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <h1 className="text-2xl font-semibold">Smart Inventory Assistant</h1>
      <p className="text-slate-600">
        Ask about your saved food, groceries, and daily household essentials.
        Answers use your confirmed inventory records only.
      </p>
      <section aria-label="Suggested questions" className="space-y-2">
        <h2 className="font-medium">Suggested questions</h2>
        <div className="flex flex-wrap gap-2">
          {suggestedQuestions.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              onClick={() => setQuestion(suggestion)}
              className="min-h-10 rounded-full border border-slate-300 px-3 text-sm text-slate-700 hover:bg-white"
            >
              {suggestion}
            </button>
          ))}
        </div>
      </section>
      <form onSubmit={submit} className="space-y-3">
        <label className="block">
          Question
          <input
            required
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="How many products are in my inventory?"
            className="mt-1 min-h-11 w-full rounded border px-3"
          />
        </label>
        <button
          disabled={busy}
          className="min-h-11 rounded-lg bg-primary px-5 text-white disabled:opacity-60"
        >
          {busy ? "Checking inventory..." : "Ask"}
        </button>
      </form>
      {error && <p className="text-expired">{error}</p>}
      {answer && (
        <article className="rounded-xl bg-white p-4 shadow-sm">
          <p>{answer.answer}</p>
          <details className="mt-3 text-sm text-slate-600">
            <summary>Database facts used</summary>
            <pre className="mt-2 whitespace-pre-wrap">
              {JSON.stringify(answer.facts, null, 2)}
            </pre>
          </details>
        </article>
      )}
    </div>
  );
}
