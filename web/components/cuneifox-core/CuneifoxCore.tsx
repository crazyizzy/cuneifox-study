"use client";

import {
  AlertCircle,
  Cpu,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Type,
  Wand2,
  Zap,
  type LucideIcon,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import {
  PAGE_SECTION_TITLE_CLASS,
  PageHeader,
  pageActionClass,
  pageGridClass,
} from "@/components/layout/FeaturePage";
import {
  cuneifoxErrorMessage,
  getCuneifoxMetrics,
  getCuneifoxStatus,
  getCuneifoxUsage,
  listCuneifoxExtensions,
  listCuneifoxTools,
  setCuneifoxAiPlanner,
  setCuneifoxLocalTitles,
  setCuneifoxToolEnabled,
  type CuneifoxExtension,
  type CuneifoxMetrics,
  type CuneifoxReliefUsage,
  type CuneifoxStatus,
  type CuneifoxTool,
} from "@/lib/cuneifox-api";

import { AiReliefPanel } from "./AiReliefPanel";
import { CoreSwitch } from "./CoreSwitch";
import { ExtensionRegistry } from "./ExtensionRegistry";
import { LocalToolsPanel } from "./LocalToolsPanel";

function MetricCard({
  icon: Icon,
  value,
  label,
  hint,
  highlight = false,
}: {
  icon: LucideIcon;
  value: number;
  label: string;
  hint: string;
  highlight?: boolean;
}) {
  return (
    <div
      className={`rounded-2xl border p-5 ${
        highlight
          ? "border-[var(--primary)]/50 bg-[var(--card)]"
          : "border-[var(--border)] bg-[var(--card)]"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
          {label}
        </span>
        <Icon
          size={15}
          strokeWidth={1.8}
          className={highlight ? "text-[var(--primary)]" : "text-[var(--muted-foreground)]"}
          aria-hidden
        />
      </div>
      <div
        className={`mt-2 text-[26px] font-semibold leading-none tracking-[-0.02em] ${
          highlight ? "text-[var(--primary)]" : "text-[var(--foreground)]"
        }`}
      >
        {value.toLocaleString()}
      </div>
      <p className="mt-2 text-[11.5px] leading-relaxed text-[var(--muted-foreground)]">
        {hint}
      </p>
    </div>
  );
}

export default function CuneifoxCore() {
  const [status, setStatus] = useState<CuneifoxStatus | null>(null);
  const [tools, setTools] = useState<CuneifoxTool[]>([]);
  const [extensions, setExtensions] = useState<CuneifoxExtension[]>([]);
  const [metrics, setMetrics] = useState<CuneifoxMetrics | null>(null);
  const [usage, setUsage] = useState<CuneifoxReliefUsage | null>(null);
  const [loading, setLoading] = useState(true);
  const [usageLoading, setUsageLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [usageError, setUsageError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyToolId, setBusyToolId] = useState<string | null>(null);
  const [plannerBusy, setPlannerBusy] = useState(false);
  const [titlesBusy, setTitlesBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [statusResponse, toolsResponse, extensionsResponse, metricsResponse] =
        await Promise.all([
          getCuneifoxStatus(),
          listCuneifoxTools(),
          listCuneifoxExtensions(),
          getCuneifoxMetrics(),
        ]);
      setStatus(statusResponse);
      setTools(toolsResponse.tools);
      setExtensions(extensionsResponse.extensions);
      setMetrics(metricsResponse.metrics);
    } catch (error) {
      setLoadError(cuneifoxErrorMessage(error, "Could not load Cuneifox Core."));
    } finally {
      setLoading(false);
    }
  }, []);

  const loadUsage = useCallback(async () => {
    setUsageLoading(true);
    setUsageError(null);
    try {
      const timezone =
        typeof Intl !== "undefined"
          ? Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC"
          : "UTC";
      setUsage(await getCuneifoxUsage(timezone, 30));
    } catch (error) {
      setUsageError(cuneifoxErrorMessage(error, "Could not load AI usage."));
    } finally {
      setUsageLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    void loadUsage();
  }, [load, loadUsage]);

  const refreshMetrics = useCallback(async () => {
    try {
      const response = await getCuneifoxMetrics();
      setMetrics(response.metrics);
      setStatus((previous) =>
        previous ? { ...previous, metrics: response.metrics } : previous,
      );
    } catch {
      // The last known counters stay visible; the next refresh will retry.
    }
  }, []);

  const handleToggleTool = useCallback(async (toolId: string, enabled: boolean) => {
    setBusyToolId(toolId);
    setActionError(null);
    try {
      const response = await setCuneifoxToolEnabled(toolId, enabled);
      setTools(response.tools);
      setStatus((previous) =>
        previous
          ? {
              ...previous,
              tools: {
                total: response.tools.length,
                enabled: response.tools.filter((tool) => tool.enabled).length,
              },
            }
          : previous,
      );
    } catch (error) {
      setActionError(cuneifoxErrorMessage(error, "Could not update the local tool."));
    } finally {
      setBusyToolId(null);
    }
  }, []);

  const handleTogglePlanner = useCallback(async (enabled: boolean) => {
    setPlannerBusy(true);
    setActionError(null);
    try {
      const response = await setCuneifoxAiPlanner(enabled);
      setStatus((previous) =>
        previous
          ? {
              ...previous,
              search: {
                ...previous.search,
                ai_planner: response.settings.search.ai_planner,
              },
            }
          : previous,
      );
    } catch (error) {
      setActionError(
        cuneifoxErrorMessage(error, "Could not update the search planner setting."),
      );
    } finally {
      setPlannerBusy(false);
    }
  }, []);

  const handleToggleTitles = useCallback(async (enabled: boolean) => {
    setTitlesBusy(true);
    setActionError(null);
    try {
      const response = await setCuneifoxLocalTitles(enabled);
      setStatus((previous) =>
        previous
          ? {
              ...previous,
              titles: { local_first: response.settings.titles.local_first },
            }
          : previous,
      );
    } catch (error) {
      setActionError(
        cuneifoxErrorMessage(error, "Could not update the local-first title setting."),
      );
    } finally {
      setTitlesBusy(false);
    }
  }, []);

  const aiPlannerOn = status?.search.ai_planner ?? false;
  const localTitlesOn = status?.titles?.local_first ?? true;

  return (
    <div className="space-y-9">
      <PageHeader
        icon={Cpu}
        title="Cuneifox Core"
        description="Cuneifox's local-first layer: safe deterministic tools, default local-first titles, a registry of Cuneifox features, and AI relief metrics. Nothing on this page calls a language model."
        action={
          <button
            type="button"
            onClick={() => {
              void load();
              void loadUsage();
            }}
            disabled={loading || usageLoading}
            className={pageActionClass("secondary")}
          >
            <RefreshCw
              className={
                loading || usageLoading ? "h-3 w-3 animate-spin" : "h-3 w-3"
              }
              aria-hidden
            />
            Refresh
          </button>
        }
      />

      {loadError && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--card)] px-4 py-3 text-[12.5px] text-[var(--foreground)]"
        >
          <span className="flex items-center gap-2">
            <AlertCircle size={15} aria-hidden />
            {loadError}
          </span>
          <button
            type="button"
            onClick={() => void load()}
            className={pageActionClass("secondary")}
          >
            Retry
          </button>
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--card)] px-4 py-3 text-[12.5px] text-[var(--foreground)]"
        >
          <AlertCircle size={15} aria-hidden />
          {actionError}
        </div>
      )}

      {loading && !status ? (
        <div className="flex items-center gap-2 text-[12.5px] text-[var(--muted-foreground)]">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          Loading Cuneifox Core…
        </div>
      ) : (
        <>
          {metrics && (
            <section aria-labelledby="cuneifox-metrics-heading" className="space-y-4">
              <div>
                <h2 id="cuneifox-metrics-heading" className={PAGE_SECTION_TITLE_CLASS}>
                  AI calls avoided
                </h2>
                <p className="mt-1 max-w-3xl text-[12.5px] leading-relaxed text-[var(--muted-foreground)]">
                  Local chat answers, deterministic search plans and local-first
                  titles each replace one model call. Counters are stored locally
                  for this account.
                </p>
              </div>
              <div className={pageGridClass(5)}>
                <MetricCard
                  icon={Zap}
                  value={metrics.ai_calls_avoided}
                  label="AI calls avoided"
                  hint="Local answers + deterministic search plans + local-first titles."
                  highlight
                />
                <MetricCard
                  icon={Sparkles}
                  value={metrics.local_answers_served}
                  label="Local answers served"
                  hint="Chat turns answered by a local tool with no model call."
                />
                <MetricCard
                  icon={Wand2}
                  value={metrics.search_planner_bypasses}
                  label="Planner bypasses"
                  hint="Web searches planned locally instead of by the model."
                />
                <MetricCard
                  icon={Type}
                  value={metrics.title_model_bypasses}
                  label="Title bypasses"
                  hint="New conversations titled locally instead of by the model."
                />
                <MetricCard
                  icon={ShieldCheck}
                  value={metrics.tool_runs}
                  label="Local tool runs"
                  hint="Explicit runs, including examples tried on this page."
                />
              </div>
            </section>
          )}

          <AiReliefPanel
            usage={usage}
            metrics={metrics}
            loading={usageLoading}
            error={usageError}
            onRetry={() => void loadUsage()}
          />

          <section aria-labelledby="cuneifox-tools-heading" className="space-y-4">
            <div>
              <h2 id="cuneifox-tools-heading" className={PAGE_SECTION_TITLE_CLASS}>
                Local tools
              </h2>
              <p className="mt-1 max-w-3xl text-[12.5px] leading-relaxed text-[var(--muted-foreground)]">
                Enabled tools answer matching chat messages instantly before any AI
                path. Disable a tool to send those questions back to the normal tutor;
                file, coding and ambiguous requests always stay on the tutor.
              </p>
            </div>
            {tools.length > 0 ? (
              <LocalToolsPanel
                tools={tools}
                busyToolId={busyToolId}
                onToggle={(toolId, enabled) => void handleToggleTool(toolId, enabled)}
                onMetricsChanged={() => void refreshMetrics()}
              />
            ) : (
              <p className="text-[12.5px] text-[var(--muted-foreground)]">
                No local tools are registered.
              </p>
            )}
          </section>

          <section aria-labelledby="cuneifox-planner-heading">
            <div className="flex flex-col gap-4 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5 sm:flex-row sm:items-start sm:justify-between">
              <div className="flex min-w-0 items-start gap-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--muted)] text-[var(--foreground)]">
                  <Wand2 size={17} strokeWidth={1.8} aria-hidden />
                </span>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 id="cuneifox-planner-heading" className={PAGE_SECTION_TITLE_CLASS}>
                      Search planner
                    </h2>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10.5px] ${
                        aiPlannerOn
                          ? "border border-[var(--border)] text-[var(--muted-foreground)]"
                          : "bg-[var(--primary)] text-[var(--primary-foreground)]"
                      }`}
                    >
                      {aiPlannerOn ? "AI planning on" : "Deterministic (default)"}
                    </span>
                  </div>
                  <p className="mt-1 max-w-2xl text-[12px] leading-relaxed text-[var(--muted-foreground)]">
                    {aiPlannerOn
                      ? "Web Scout asks the chat model to rewrite each search query, using one extra AI call per search."
                      : "Web Scout builds search queries locally from your question and spends no planner call."}
                  </p>
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2 sm:pt-1">
                <span className="text-[11.5px] text-[var(--muted-foreground)]">
                  Use AI planning
                </span>
                <CoreSwitch
                  checked={aiPlannerOn}
                  disabled={!status || plannerBusy}
                  onChange={(next) => void handleTogglePlanner(next)}
                  label="Use AI search planning"
                />
              </div>
            </div>
          </section>

          <section aria-labelledby="cuneifox-titles-heading">
            <div className="flex flex-col gap-4 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5 sm:flex-row sm:items-start sm:justify-between">
              <div className="flex min-w-0 items-start gap-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--muted)] text-[var(--foreground)]">
                  <Type size={17} strokeWidth={1.8} aria-hidden />
                </span>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 id="cuneifox-titles-heading" className={PAGE_SECTION_TITLE_CLASS}>
                      Local-first titles
                    </h2>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10.5px] ${
                        localTitlesOn
                          ? "bg-[var(--primary)] text-[var(--primary-foreground)]"
                          : "border border-[var(--border)] text-[var(--muted-foreground)]"
                      }`}
                    >
                      {localTitlesOn ? "On — saves title calls" : "Off — model titles"}
                    </span>
                  </div>
                  <p className="mt-1 max-w-2xl text-[12px] leading-relaxed text-[var(--muted-foreground)]">
                    {localTitlesOn
                      ? "New conversations on local providers get a clean deterministic title, so no title model call is made. Cloud providers and pinned title task models still use the model."
                      : "Local providers ask the title model again. Cloud providers and pinned title task models always use the model."}
                  </p>
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2 sm:pt-1">
                <span className="text-[11.5px] text-[var(--muted-foreground)]">
                  Use local-first titles
                </span>
                <CoreSwitch
                  checked={localTitlesOn}
                  disabled={!status || titlesBusy}
                  onChange={(next) => void handleToggleTitles(next)}
                  label="Use local-first titles"
                />
              </div>
            </div>
          </section>

          <section aria-labelledby="cuneifox-extensions-heading" className="space-y-4">
            <div>
              <h2 id="cuneifox-extensions-heading" className={PAGE_SECTION_TITLE_CLASS}>
                Extension registry
              </h2>
              <p className="mt-1 max-w-3xl text-[12.5px] leading-relaxed text-[var(--muted-foreground)]">
                Cuneifox features registered with the Core. Only entries that are
                actually wired list toggles; link-only entries open their page.
              </p>
            </div>
            {extensions.length > 0 ? (
              <ExtensionRegistry extensions={extensions} tools={tools} />
            ) : (
              <p className="text-[12.5px] text-[var(--muted-foreground)]">
                No extensions are registered.
              </p>
            )}
          </section>

          <p className="flex items-start gap-2 border-t border-[var(--border)] pt-5 text-[11.5px] leading-relaxed text-[var(--muted-foreground)]">
            <ShieldCheck size={14} className="mt-0.5 shrink-0" aria-hidden />
            Local tools use a whitelisted arithmetic parser, the local system clock
            and fixed conversion tables. They never execute code, read files or call
            a model.
          </p>
        </>
      )}
    </div>
  );
}
