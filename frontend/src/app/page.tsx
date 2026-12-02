
"use client";

import { useRef, useState } from "react";
import type { FormEvent } from "react";

import type {
  ResearchRequest,
  ResearchResult,
} from "@/lib/types";

const initialRequest: ResearchRequest = {
  industry: "Customer Service AI",
  region: "Canada",
  objective:
    "Analyze AI customer service competitors and market opportunities",
  max_competitors: 5,
  max_sources: 5,
};

export default function ResearchDashboard() {
  const [form, setForm] =
    useState<ResearchRequest>(initialRequest);

  const [result, setResult] =
    useState<ResearchResult | null>(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const controllerRef = useRef<AbortController | null>(null);

  function update<K extends keyof ResearchRequest>(
    key: K,
    value: ResearchRequest[K],
  ) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function runResearch(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    setLoading(true);
    setError(null);
    setResult(null);

    const controller = new AbortController();
    controllerRef.current = controller;

    try {
      const response = await fetch("/api/research", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(form),
        signal: controller.signal,
      });

      const responseText = await response.text();
      let data: unknown;

      try {
        data = JSON.parse(responseText);
      } catch {
        throw new Error(
          response.ok
            ? "The research backend returned an invalid response."
            : `Research request failed (${response.status}).`,
        );
      }

      if (!response.ok) {
        const detail =
          data &&
          typeof data === "object" &&
          "detail" in data &&
          typeof data.detail === "string"
            ? data.detail
            : null;

        throw new Error(
          detail ?? `Request failed (${response.status})`,
        );
      }

      setResult(data as ResearchResult);
    } catch (reason) {
      if (controller.signal.aborted) {
        setError("The request was cancelled.");
      } else {
        setError(
          reason instanceof Error
            ? reason.message
            : "An unexpected error occurred.",
        );
      }
    } finally {
      controllerRef.current = null;
      setLoading(false);
    }
  }

  function downloadReport() {
    if (!result) return;

    const blob = new Blob(
      [result.report_markdown],
      { type: "text/markdown;charset=utf-8" },
    );

    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");

    anchor.href = url;
    anchor.download = "market-research-report.md";
    anchor.click();

    URL.revokeObjectURL(url);
  }

  const sources = result?.evidence.sources ?? [];

  return (
    <main className="app-shell">
      <header className="app-header">
        <div>
          <p className="eyebrow">AI ENGINEERING PROJECT</p>
          <h1>Market Research AI</h1>
          <p className="subtitle">
            Evidence-driven market research with AI agents.
          </p>
        </div>
        <span className="top-tag">LangGraph + RAG</span>
      </header>

      <div className="dashboard-layout">
        <section className="panel input-panel">
          <h2>New research</h2>
          <p className="muted">
            Enter your business question and research scope.
          </p>

          <form onSubmit={runResearch}>
            <label htmlFor="industry">Industry</label>
            <input
              id="industry"
              value={form.industry}
              minLength={3}
              maxLength={120}
              required
              onChange={(e) =>
                update("industry", e.target.value)
              }
            />

            <label htmlFor="region">Region</label>
            <input
              id="region"
              value={form.region}
              minLength={2}
              maxLength={120}
              required
              onChange={(e) =>
                update("region", e.target.value)
              }
            />

            <label htmlFor="objective">
              Research objective
            </label>
            <textarea
              id="objective"
              value={form.objective}
              minLength={10}
              maxLength={2000}
              rows={6}
              required
              onChange={(e) =>
                update("objective", e.target.value)
              }
            />

            <div className="field-grid">
              <div>
                <label htmlFor="max_competitors">
                  Max competitors
                </label>
                <input
                  id="max_competitors"
                  type="number"
                  min={1}
                  max={20}
                  required
                  value={form.max_competitors}
                  onChange={(e) =>
                    update(
                      "max_competitors",
                      Number(e.target.value),
                    )
                  }
                />
              </div>

              <div>
                <label htmlFor="max_sources">
                  Max sources
                </label>
                <input
                  id="max_sources"
                  type="number"
                  min={1}
                  max={10}
                  required
                  value={form.max_sources}
                  onChange={(e) =>
                    update(
                      "max_sources",
                      Number(e.target.value),
                    )
                  }
                />
              </div>
            </div>

            <button
              className="primary-button"
              type="submit"
              disabled={loading}
            >
              {loading ? "Researching..." : "Run research"}
            </button>

            {loading && (
              <div className="loading-row" role="status">
                <span className="spinner" />
                Executing research workflow...
                <button
                  type="button"
                  className="text-button"
                  onClick={() =>
                    controllerRef.current?.abort()
                  }
                >
                  Cancel
                </button>
              </div>
            )}

            {error && (
              <p role="alert" className="error-box">
                {error}
              </p>
            )}
          </form>
        </section>

        <section className="results-column">
          {!result && !loading && (
            <section className="panel empty-state">
              <h2>Ready to research</h2>
              <p>
                Your research plan, collected evidence and
                Markdown report will appear here.
              </p>
            </section>
          )}

          {result && (
            <>
              <section className="panel">
                <div className="section-header">
                  <h2>Research overview</h2>
                  <span className="status-tag">
                    {result.status === "evidence_collected"
                      ? "Evidence collected"
                      : "No evidence"}
                  </span>
                </div>

                <div className="stats-grid">
                  <div className="stat">
                    <span>Sources</span>
                    <strong>{sources.length}</strong>
                  </div>
                  <div className="stat">
                    <span>Questions</span>
                    <strong>
                      {result.research_plan
                        .research_questions.length}
                    </strong>
                  </div>
                  <div className="stat">
                    <span>Domains</span>
                    <strong>
                      {result.analysis?.distinct_domains ?? 0}
                    </strong>
                  </div>
                </div>
              </section>

              <section className="panel">
                <h2>Research plan</h2>
                <ol className="question-list">
                  {result.research_plan.research_questions.map(
                    (question, index) => (
                      <li key={index}>{question}</li>
                    ),
                  )}
                </ol>
              </section>

              <section className="panel">
                <h2>Collected sources</h2>

                {sources.length === 0 && (
                  <p className="muted">
                    No usable sources were found.
                  </p>
                )}

                {sources.map((source) => (
                  <article
                    key={source.source_id}
                    className="source-card"
                  >
                    <div className="source-meta">
                      <strong>{source.source_id}</strong>
                      <span>{source.evidence_type}</span>
                    </div>

                    <a
                      href={source.url}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {source.title}
                    </a>

                    <p>
                      {source.excerpt.slice(0, 260)}
                      {source.excerpt.length > 260
                        ? "..."
                        : ""}
                    </p>
                  </article>
                ))}

                {result.evidence.warnings.map(
                  (warning, index) => (
                    <p key={index} className="warning">
                      {warning}
                    </p>
                  ),
                )}
              </section>

              <section className="panel">
                <div className="section-header">
                  <h2>Research report</h2>
                  <button
                    className="secondary-button"
                    onClick={downloadReport}
                    type="button"
                  >
                    Download .md
                  </button>
                </div>

                <pre className="report-preview">
                  {result.report_markdown}
                </pre>
              </section>
            </>
          )}
        </section>
      </div>
    </main>
  );
}
