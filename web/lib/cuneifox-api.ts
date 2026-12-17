import { requestJson } from "@/shared/api/client";

/** Cuneifox Core client: local tools, extension registry and local-first counters. */

export interface CuneifoxTool {
  id: string;
  name: string;
  description: string;
  examples: string[];
  enabled: boolean;
  local: boolean;
  category: string;
  safety: string;
  ai_calls: number;
}

export interface CuneifoxMetrics {
  schema_version: number;
  local_answers_served: number;
  search_planner_bypasses: number;
  title_model_bypasses: number;
  ai_calls_avoided: number;
  tool_runs: number;
  tool_runs_by_tool: Record<string, number>;
  last_local_answer_at: string | null;
  last_planner_bypass_at: string | null;
  last_title_bypass_at: string | null;
}

export interface CuneifoxSettings {
  schema_version: number;
  tools: Record<string, boolean>;
  search: { ai_planner: boolean };
  titles: { local_first: boolean };
}

export interface CuneifoxStatus {
  core: string;
  schema_version: number;
  local_first: boolean;
  ai_calls_required: number;
  tools: { total: number; enabled: number };
  extensions: { total: number; installed: number };
  search: { ai_planner: boolean; default: string };
  titles: { local_first: boolean };
  metrics: CuneifoxMetrics;
}

export interface CuneifoxUsageTotals {
  calls: number;
  tokens: number;
  prompt_tokens: number;
  completion_tokens: number;
  generation_seconds: number;
  duration_seconds: number;
  estimated_calls: number;
}

export interface CuneifoxUsageWindow extends CuneifoxUsageTotals {
  start: string;
  end: string;
  days?: number;
}

export interface CuneifoxModelUsage {
  provider: string;
  model: string;
  calls: number;
  tokens: number;
  generation_seconds: number;
}

export interface CuneifoxTaskUsage {
  task: string;
  calls: number;
  tokens: number;
  generation_seconds: number;
}

export interface CuneifoxReliefUsage {
  source: string;
  generated_at: string;
  timezone: string;
  window_days: number;
  today: CuneifoxUsageWindow;
  window: CuneifoxUsageWindow;
  top_models: CuneifoxModelUsage[];
  top_tasks: CuneifoxTaskUsage[];
}

export interface CuneifoxToolRunResult {
  tool_id: string;
  name: string;
  input: string;
  output: string;
  data: Record<string, unknown>;
  enabled: boolean;
  local: boolean;
  ai_calls: number;
}

export interface CuneifoxExtension {
  id: string;
  name: string;
  description: string;
  kind: string;
  icon: string;
  href: string | null;
  order: number;
  builtin: boolean;
  source: string;
  wired: boolean;
  installed: boolean;
  link_only: boolean;
  toggleable: boolean;
  tools: string[];
  status: string;
}

export interface CuneifoxToolsResponse {
  tools: CuneifoxTool[];
}

export interface CuneifoxExtensionsResponse {
  extensions: CuneifoxExtension[];
}

export interface CuneifoxMetricsResponse {
  metrics: CuneifoxMetrics;
}

export interface CuneifoxToolToggleResponse {
  updated: string;
  enabled: boolean;
  tools: CuneifoxTool[];
}

export interface CuneifoxSettingsResponse {
  settings: CuneifoxSettings;
}

const BASE = "/api/cuneifox";
const JSON_HEADERS = { "Content-Type": "application/json" };

export function getCuneifoxStatus(): Promise<CuneifoxStatus> {
  return requestJson<CuneifoxStatus>(`${BASE}/status`, { cache: "no-store" });
}

export function listCuneifoxTools(): Promise<CuneifoxToolsResponse> {
  return requestJson<CuneifoxToolsResponse>(`${BASE}/tools`, { cache: "no-store" });
}

export function setCuneifoxToolEnabled(
  toolId: string,
  enabled: boolean,
): Promise<CuneifoxToolToggleResponse> {
  return requestJson<CuneifoxToolToggleResponse>(
    `${BASE}/tools/${encodeURIComponent(toolId)}`,
    {
      method: "PATCH",
      headers: JSON_HEADERS,
      body: JSON.stringify({ enabled }),
    },
  );
}

export function runCuneifoxTool(
  toolId: string,
  input: string,
): Promise<CuneifoxToolRunResult> {
  return requestJson<CuneifoxToolRunResult>(
    `${BASE}/tools/${encodeURIComponent(toolId)}/run`,
    {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify({ input }),
    },
  );
}

export function listCuneifoxExtensions(): Promise<CuneifoxExtensionsResponse> {
  return requestJson<CuneifoxExtensionsResponse>(`${BASE}/extensions`, {
    cache: "no-store",
  });
}

export function getCuneifoxMetrics(): Promise<CuneifoxMetricsResponse> {
  return requestJson<CuneifoxMetricsResponse>(`${BASE}/metrics`, {
    cache: "no-store",
  });
}

export function setCuneifoxAiPlanner(
  enabled: boolean,
): Promise<CuneifoxSettingsResponse> {
  return requestJson<CuneifoxSettingsResponse>(`${BASE}/settings`, {
    method: "PATCH",
    headers: JSON_HEADERS,
    body: JSON.stringify({ search_ai_planner: enabled }),
  });
}

export function setCuneifoxLocalTitles(
  enabled: boolean,
): Promise<CuneifoxSettingsResponse> {
  return requestJson<CuneifoxSettingsResponse>(`${BASE}/settings`, {
    method: "PATCH",
    headers: JSON_HEADERS,
    body: JSON.stringify({ local_first_titles: enabled }),
  });
}

export function getCuneifoxUsage(
  timezone: string,
  days = 30,
): Promise<CuneifoxReliefUsage> {
  const query = new URLSearchParams({ timezone, days: String(days) });
  return requestJson<CuneifoxReliefUsage>(`${BASE}/usage?${query}`, {
    cache: "no-store",
  });
}

export function cuneifoxErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message.trim()) return error.message;
  return fallback;
}
