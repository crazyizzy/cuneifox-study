"use client";

import {
  Calculator,
  Clock,
  Loader2,
  Play,
  Ruler,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";

import { pageActionClass, pageGridClass } from "@/components/layout/FeaturePage";
import {
  cuneifoxErrorMessage,
  runCuneifoxTool,
  type CuneifoxTool,
  type CuneifoxToolRunResult,
} from "@/lib/cuneifox-api";

import { CoreSwitch } from "./CoreSwitch";

const TOOL_ICONS: Record<string, LucideIcon> = {
  calculator: Calculator,
  clock: Clock,
  unit_converter: Ruler,
};

type RunState = CuneifoxToolRunResult | { error: string };

export function LocalToolsPanel({
  tools,
  busyToolId,
  onToggle,
  onMetricsChanged,
}: {
  tools: CuneifoxTool[];
  busyToolId: string | null;
  onToggle: (toolId: string, enabled: boolean) => void;
  onMetricsChanged: () => void;
}) {
  const [inputs, setInputs] = useState<Record<string, string>>(() =>
    Object.fromEntries(tools.map((tool) => [tool.id, tool.examples[0] ?? ""])),
  );
  const [runningToolId, setRunningToolId] = useState<string | null>(null);
  const [results, setResults] = useState<Record<string, RunState>>({});

  const run = async (toolId: string, query: string) => {
    const trimmed = query.trim();
    if (!trimmed) return;
    setRunningToolId(toolId);
    try {
      const result = await runCuneifoxTool(toolId, trimmed);
      setResults((previous) => ({ ...previous, [toolId]: result }));
      onMetricsChanged();
    } catch (error) {
      setResults((previous) => ({
        ...previous,
        [toolId]: {
          error: cuneifoxErrorMessage(error, "This local tool could not answer that input."),
        },
      }));
    } finally {
      setRunningToolId(null);
    }
  };

  return (
    <div className={pageGridClass(2)}>
      {tools.map((tool) => {
        const Icon = TOOL_ICONS[tool.id] ?? Calculator;
        const result = results[tool.id];
        const input = inputs[tool.id] ?? "";
        const running = runningToolId === tool.id;
        const disabled = !tool.enabled || running;
        return (
          <article
            key={tool.id}
            className="flex min-w-0 flex-col gap-3 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5"
          >
            <header className="flex items-start justify-between gap-3">
              <div className="flex min-w-0 items-start gap-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--muted)] text-[var(--foreground)]">
                  <Icon size={17} strokeWidth={1.8} aria-hidden />
                </span>
                <div className="min-w-0">
                  <h3 className="text-[13.5px] font-semibold text-[var(--foreground)]">
                    {tool.name}
                  </h3>
                  <p className="mt-0.5 text-[12px] leading-relaxed text-[var(--muted-foreground)]">
                    {tool.description}
                  </p>
                </div>
              </div>
              <CoreSwitch
                checked={tool.enabled}
                disabled={busyToolId === tool.id}
                onChange={(next) => onToggle(tool.id, next)}
                label={`${tool.name} enabled`}
              />
            </header>

            <div className="flex flex-wrap items-center gap-1.5">
              <span className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] px-2 py-0.5 text-[10.5px] text-[var(--muted-foreground)]">
                <ShieldCheck size={11} aria-hidden />
                Local · 0 AI calls
              </span>
              {!tool.enabled && (
                <span className="rounded-full bg-[var(--muted)] px-2 py-0.5 text-[10.5px] text-[var(--muted-foreground)]">
                  Off — matching chat messages go to the tutor
                </span>
              )}
            </div>

            <div>
              <div className="mb-1.5 text-[10.5px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                Try an example
              </div>
              <div className="flex flex-wrap gap-1.5">
                {tool.examples.map((example) => (
                  <button
                    key={example}
                    type="button"
                    disabled={disabled}
                    onClick={() => {
                      setInputs((previous) => ({ ...previous, [tool.id]: example }));
                      void run(tool.id, example);
                    }}
                    className="rounded-full border border-[var(--border)] px-2.5 py-1 text-[11.5px] text-[var(--foreground)] transition-colors hover:bg-[var(--muted)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {example}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center gap-2">
              <input
                value={input}
                onChange={(event) =>
                  setInputs((previous) => ({
                    ...previous,
                    [tool.id]: event.target.value,
                  }))
                }
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !disabled) {
                    void run(tool.id, input);
                  }
                }}
                disabled={disabled}
                aria-label={`${tool.name} input`}
                placeholder="Type a query…"
                className="min-w-0 flex-1 rounded-lg border border-[var(--border)] bg-[var(--background)] px-3 py-2 text-[12.5px] text-[var(--foreground)] outline-none placeholder:text-[var(--muted-foreground)] focus-visible:ring-2 focus-visible:ring-[var(--ring)] disabled:opacity-60"
              />
              <button
                type="button"
                disabled={disabled || !input.trim()}
                onClick={() => void run(tool.id, input)}
                className={`${pageActionClass("secondary")} shrink-0`}
              >
                {running ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />
                ) : (
                  <Play className="h-3.5 w-3.5" aria-hidden />
                )}
                Run
              </button>
            </div>

            {result &&
              ("output" in result ? (
                <div
                  aria-live="polite"
                  className="rounded-xl border border-[var(--border)] bg-[var(--background)] px-3 py-2.5"
                >
                  <div className="text-[10.5px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                    Local result
                  </div>
                  <div className="mt-1 break-words font-mono text-[12.5px] text-[var(--foreground)]">
                    {result.output}
                  </div>
                </div>
              ) : (
                <div
                  role="alert"
                  className="rounded-xl border border-[var(--border)] bg-[var(--background)] px-3 py-2.5 text-[12px] text-[var(--muted-foreground)]"
                >
                  {result.error}
                </div>
              ))}
          </article>
        );
      })}
    </div>
  );
}
