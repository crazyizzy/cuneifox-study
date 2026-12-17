"use client";

import {
  AlertCircle,
  ChevronRight,
  Loader2,
  Timer,
  Zap,
} from "lucide-react";
import Link from "next/link";

import {
  PAGE_SECTION_TITLE_CLASS,
  pageActionClass,
  pageGridClass,
} from "@/components/layout/FeaturePage";
import type { CuneifoxMetrics, CuneifoxReliefUsage } from "@/lib/cuneifox-api";

function formatCount(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return value.toLocaleString();
}

function formatDuration(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds <= 0) return "0s";
  if (seconds < 60) return `${seconds.toFixed(seconds < 10 ? 1 : 0)}s`;
  const minutes = Math.floor(seconds / 60);
  const remainder = Math.round(seconds % 60);
  return remainder ? `${minutes}m ${remainder}s` : `${minutes}m`;
}

export function AiReliefPanel({
  usage,
  metrics,
  loading,
  error,
  onRetry,
}: {
  usage: CuneifoxReliefUsage | null;
  metrics: CuneifoxMetrics | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}) {
  return (
    <section aria-labelledby="cuneifox-relief-heading" className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 id="cuneifox-relief-heading" className={PAGE_SECTION_TITLE_CLASS}>
            AI relief
          </h2>
          <p className="mt-1 max-w-3xl text-[12.5px] leading-relaxed text-[var(--muted-foreground)]">
            What the model actually did, next to what Cuneifox kept local.
            Aggregated from the durable usage ledger for this account — no
            prompts or answers are included.
          </p>
        </div>
        <Link
          href="/settings/usage"
          className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--primary)] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)]"
        >
          Open Settings → Usage
          <ChevronRight size={13} aria-hidden />
        </Link>
      </div>

      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--card)] px-4 py-3 text-[12.5px] text-[var(--foreground)]"
        >
          <span className="flex items-center gap-2">
            <AlertCircle size={15} aria-hidden />
            {error}
          </span>
          <button
            type="button"
            onClick={onRetry}
            className={pageActionClass("secondary")}
          >
            Retry
          </button>
        </div>
      )}

      {loading && !usage ? (
        <div className="flex items-center gap-2 text-[12.5px] text-[var(--muted-foreground)]">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          Loading AI usage…
        </div>
      ) : usage ? (
        <div className={pageGridClass(2)}>
          <article className="flex min-w-0 flex-col gap-4 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[var(--muted)] text-[var(--foreground)]">
                  <Timer size={15} strokeWidth={1.8} aria-hidden />
                </span>
                <h3 className="text-[13px] font-semibold text-[var(--foreground)]">
                  Model usage
                </h3>
              </div>
              <span className="text-[10.5px] text-[var(--muted-foreground)]">
                {usage.timezone}
              </span>
            </div>

            <div className="space-y-2.5">
              {[
                { label: "Today", totals: usage.today },
                { label: `Last ${usage.window_days} days`, totals: usage.window },
              ].map(({ label, totals }) => (
                <div
                  key={label}
                  className="rounded-xl border border-[var(--border)] bg-[var(--background)] px-3.5 py-3"
                >
                  <div className="text-[10.5px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                    {label}
                  </div>
                  <dl className="mt-2 grid grid-cols-3 gap-3">
                    <div>
                      <dt className="text-[10.5px] text-[var(--muted-foreground)]">
                        Calls
                      </dt>
                      <dd className="mt-0.5 text-[15px] font-semibold tabular-nums text-[var(--foreground)]">
                        {formatCount(totals.calls)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[10.5px] text-[var(--muted-foreground)]">
                        Tokens
                      </dt>
                      <dd className="mt-0.5 text-[15px] font-semibold tabular-nums text-[var(--foreground)]">
                        {formatCount(totals.tokens)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[10.5px] text-[var(--muted-foreground)]">
                        Generation
                      </dt>
                      <dd className="mt-0.5 text-[15px] font-semibold tabular-nums text-[var(--foreground)]">
                        {formatDuration(totals.generation_seconds)}
                      </dd>
                    </div>
                  </dl>
                </div>
              ))}
            </div>

            <div>
              <div className="text-[10.5px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                Top models
              </div>
              {usage.top_models.length > 0 ? (
                <ul className="mt-1.5 space-y-1.5">
                  {usage.top_models.map((model) => (
                    <li
                      key={`${model.provider}:${model.model}`}
                      className="flex items-baseline justify-between gap-3 text-[12px]"
                    >
                      <span className="min-w-0 truncate text-[var(--foreground)]">
                        {model.model}
                        {model.provider && (
                          <span className="ml-1.5 text-[10.5px] text-[var(--muted-foreground)]">
                            {model.provider}
                          </span>
                        )}
                      </span>
                      <span className="shrink-0 tabular-nums text-[var(--muted-foreground)]">
                        {formatCount(model.calls)} calls ·{" "}
                        {formatCount(model.tokens)} tokens
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-1.5 text-[11.5px] text-[var(--muted-foreground)]">
                  No model calls recorded in this window.
                </p>
              )}
            </div>
          </article>

          <article className="flex min-w-0 flex-col gap-4 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[var(--muted)] text-[var(--foreground)]">
                  <Zap size={15} strokeWidth={1.8} aria-hidden />
                </span>
                <h3 className="text-[13px] font-semibold text-[var(--foreground)]">
                  Local savings
                </h3>
              </div>
              <span className="rounded-full border border-[var(--border)] px-2 py-0.5 text-[10.5px] text-[var(--muted-foreground)]">
                All time
              </span>
            </div>

            <div>
              <div className="text-[30px] font-semibold leading-none tracking-[-0.02em] text-[var(--primary)]">
                {formatCount(metrics?.ai_calls_avoided)}
              </div>
              <p className="mt-1.5 text-[11.5px] leading-relaxed text-[var(--muted-foreground)]">
                AI calls avoided on this account: local answers, deterministic
                search plans and local-first titles.
              </p>
            </div>

            <dl className="grid grid-cols-3 gap-3">
              <div>
                <dt className="text-[10.5px] text-[var(--muted-foreground)]">
                  Local answers
                </dt>
                <dd className="mt-0.5 text-[15px] font-semibold tabular-nums text-[var(--foreground)]">
                  {formatCount(metrics?.local_answers_served)}
                </dd>
              </div>
              <div>
                <dt className="text-[10.5px] text-[var(--muted-foreground)]">
                  Search plans
                </dt>
                <dd className="mt-0.5 text-[15px] font-semibold tabular-nums text-[var(--foreground)]">
                  {formatCount(metrics?.search_planner_bypasses)}
                </dd>
              </div>
              <div>
                <dt className="text-[10.5px] text-[var(--muted-foreground)]">
                  Local titles
                </dt>
                <dd className="mt-0.5 text-[15px] font-semibold tabular-nums text-[var(--foreground)]">
                  {formatCount(metrics?.title_model_bypasses)}
                </dd>
              </div>
            </dl>

            <div>
              <div className="text-[10.5px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                Top tasks
              </div>
              {usage.top_tasks.length > 0 ? (
                <ul className="mt-1.5 space-y-1.5">
                  {usage.top_tasks.map((task) => (
                    <li
                      key={task.task}
                      className="flex items-baseline justify-between gap-3 text-[12px]"
                    >
                      <span className="min-w-0 truncate text-[var(--foreground)]">
                        {task.task}
                      </span>
                      <span className="shrink-0 tabular-nums text-[var(--muted-foreground)]">
                        {formatCount(task.calls)} calls ·{" "}
                        {formatCount(task.tokens)} tokens
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-1.5 text-[11.5px] text-[var(--muted-foreground)]">
                  No task usage recorded in this window.
                </p>
              )}
            </div>
          </article>
        </div>
      ) : null}
    </section>
  );
}
