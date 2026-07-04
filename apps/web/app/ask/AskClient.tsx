"use client";

import { FormEvent, useEffect, useState } from "react";

import { askQuestion, AskResponse, plainDate, statusLabel, statusTone } from "../../lib/api";

const EXAMPLE_QUESTIONS = [
  "What current Austin rules apply to short-term rentals?",
  "What zoning matters is Austin considering?",
  "Is this short-term rental material currently in effect or only proposed?",
  "What housing-related matters are scheduled for an upcoming council meeting?",
];

const LOADING_STEPS = [
  "Searching local source records",
  "Ranking source passages",
  "Building a concise answer",
  "Checking citations",
];

export function AskClient() {
  const [question, setQuestion] = useState(EXAMPLE_QUESTIONS[0]);
  const [answer, setAnswer] = useState<AskResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isLoading) {
      setLoadingStep(0);
      return;
    }
    const timer = window.setInterval(() => {
      setLoadingStep((step) => Math.min(step + 1, LOADING_STEPS.length - 1));
    }, 1800);
    return () => window.clearInterval(timer);
  }, [isLoading]);

  async function submit(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) {
      return;
    }
    setIsLoading(true);
    setError(null);
    setAnswer(null);
    try {
      setAnswer(await askQuestion(trimmed));
    } catch (exc) {
      const message = exc instanceof Error ? exc.message : "Ask request failed";
      setError(
        message === "Failed to fetch"
          ? "Could not reach Austin Civic Radar. Make sure the local service is running, then try again."
          : message,
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px]">
      <section className="overflow-hidden rounded-2xl border border-line bg-white shadow-soft">
        <div className="border-b border-line p-5">
          <h1 className="text-2xl font-semibold md:text-4xl">Ask Austin Civic Radar</h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-muted">
            Ask about Austin housing, zoning, development, and short-term-rental records. Answers
            are grounded in source passages and returned with citations.
          </p>
        </div>

        <form className="space-y-4 p-5" onSubmit={submit}>
          <label className="block text-sm font-semibold" htmlFor="question">
            Question
          </label>
          <textarea
            className="min-h-32 w-full rounded-md border border-line bg-white p-3 text-base leading-7 outline-none ring-civic/20 transition focus:ring-4"
            id="question"
            onChange={(event) => setQuestion(event.target.value)}
            value={question}
          />
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <button
              className="w-fit rounded-md bg-civic px-4 py-2.5 text-sm font-semibold text-white shadow-soft transition hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={isLoading}
              type="submit"
            >
              {isLoading ? "Working..." : "Ask with citations"}
            </button>
            <p className="text-xs leading-5 text-muted">
              Usually takes a few seconds with a local model.
            </p>
          </div>
        </form>

        {isLoading ? <AskProgress activeStep={loadingStep} /> : null}

        <div className="border-t border-line p-5">
          <p className="text-sm font-semibold">Try a question</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {EXAMPLE_QUESTIONS.map((example) => (
              <button
                className="rounded-full border border-line bg-panel px-3 py-2 text-left text-sm text-muted transition hover:border-civic hover:bg-white hover:text-civic"
                key={example}
                onClick={() => setQuestion(example)}
                type="button"
              >
                {example}
              </button>
            ))}
          </div>
        </div>
      </section>

      <aside className="space-y-6">
        <section className="rounded-2xl border border-line bg-white p-5 text-sm leading-6 shadow-soft">
          <h2 className="text-lg font-semibold">Guardrails</h2>
          <ul className="mt-3 space-y-2 text-muted">
            <li>Current rules and proposed legislation stay separate.</li>
            <li>Status labels come from source data, not generated prose.</li>
            <li>Returned citations must exist in the retrieved context.</li>
          </ul>
        </section>

        <section className="rounded-2xl border border-line bg-white p-5 text-xs leading-5 text-muted shadow-soft">
          <p className="font-semibold text-ink">Informational only</p>
          <p className="mt-2">
            Austin Civic Radar provides civic information from primary-source records. It is not
            legal advice.
          </p>
        </section>
      </aside>

      {error ? (
        <section className="rounded-lg border border-red-200 bg-red-50 p-5 text-sm text-red-800 lg:col-span-2">
          {error}
        </section>
      ) : null}

      {answer ? <AnswerPanel answer={answer} /> : null}
    </div>
  );
}

function AskProgress({ activeStep }: { activeStep: number }) {
  return (
    <div className="border-t border-line bg-blue-50/60 p-5">
      <div className="flex items-center gap-3">
        <div className="h-3 w-3 rounded-full bg-civic motion-safe:animate-ping" aria-hidden />
        <div>
          <p className="text-sm font-semibold text-ink">Building a source-backed answer</p>
          <p className="mt-1 text-xs text-muted">{LOADING_STEPS[activeStep]}</p>
        </div>
      </div>
      <div className="mt-4 grid gap-2 md:grid-cols-4">
        {LOADING_STEPS.map((step, index) => (
          <div
            className={
              index <= activeStep
                ? "rounded-md border border-civic/25 bg-white p-3 text-xs font-semibold text-civic shadow-sm"
                : "rounded-md border border-line bg-white/70 p-3 text-xs font-medium text-muted"
            }
            key={step}
          >
            {step}
          </div>
        ))}
      </div>
    </div>
  );
}

function AnswerPanel({ answer }: { answer: AskResponse }) {
  return (
    <section className="grid gap-6 lg:col-span-2 lg:grid-cols-[minmax(0,1fr)_380px]">
      <article className="overflow-hidden rounded-2xl border border-line bg-white shadow-soft">
        <div className="border-b border-line p-5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded border border-line bg-panel px-2.5 py-1 text-xs font-semibold text-muted">
              {answer.model_provider}{answer.model_name ? ` · ${answer.model_name}` : ""}
            </span>
            <span className="rounded border border-line bg-panel px-2.5 py-1 text-xs font-semibold text-muted">
              Confidence: {answer.confidence}
            </span>
          </div>
          <h2 className="mt-4 text-xl font-semibold">Answer</h2>
        </div>
        <div className="space-y-5 p-5">
          <div className="whitespace-pre-line text-base leading-8">{answer.answer}</div>
          <div className="rounded-md border border-line bg-panel p-4">
            <p className="text-sm font-semibold">Summary</p>
            <p className="mt-2 text-sm leading-6 text-muted">{answer.summary}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {answer.statuses.map((status) => (
              <span className={`rounded border px-2.5 py-1 text-xs font-semibold ${statusTone(status.label)}`} key={status.label}>
                {statusLabel(status.label)}
                {status.effective_date ? ` · effective ${plainDate(status.effective_date)}` : ""}
              </span>
            ))}
          </div>
          {answer.caveats.length > 0 ? (
            <div>
              <p className="text-sm font-semibold">Caveats</p>
              <ul className="mt-2 space-y-2 text-sm leading-6 text-muted">
                {answer.caveats.map((caveat) => (
                  <li key={caveat}>{caveat}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      </article>

      <aside className="space-y-6">
        <section className="rounded-2xl border border-line bg-white p-5 shadow-soft">
          <h2 className="text-lg font-semibold">Sources</h2>
          {answer.citations.length === 0 ? (
            <p className="mt-3 text-sm leading-6 text-muted">No supporting citation was found.</p>
          ) : (
            <div className="mt-4 space-y-4">
              {answer.citations.map((citation, index) => (
                <article className="rounded-md border border-line bg-panel p-4" key={citation.citation_id}>
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                    Source {index + 1} · {citation.section ?? "No section"}
                  </p>
                  <a className="mt-2 block text-sm font-semibold leading-6 text-civic" href={citation.source_url} rel="noreferrer" target="_blank">
                    {citation.title}
                  </a>
                  <p className="mt-2 text-sm leading-6 text-muted">{citation.supporting_excerpt}</p>
                </article>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-2xl border border-line bg-white p-5 text-sm leading-6 shadow-soft">
          <h2 className="text-lg font-semibold">Answer context</h2>
          <dl className="mt-3 space-y-2">
            <div>
              <dt className="font-medium">Jurisdiction</dt>
              <dd className="text-muted">{answer.jurisdictions.join(", ") || "Not found"}</dd>
            </div>
          </dl>
        </section>
      </aside>
    </section>
  );
}
