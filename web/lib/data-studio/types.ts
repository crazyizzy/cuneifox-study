/** Shared types for Data Studio. Everything here is plain data: no React, no
 *  network, no model calls. */

export type ColumnType = "number" | "date" | "string";

/** A parsed table. Cells stay as raw text so the preview is editable and the
 *  original formatting survives export; numeric/date parsing happens on read. */
export interface DataTable {
  columns: string[];
  rows: string[][];
}

export interface ColumnInfo {
  name: string;
  index: number;
  type: ColumnType;
}

export const CHART_TYPES = [
  "bar",
  "line",
  "area",
  "pie",
  "doughnut",
  "scatter",
] as const;

export type ChartType = (typeof CHART_TYPES)[number];

export const AGGREGATIONS = ["none", "sum", "avg"] as const;

export type Aggregation = (typeof AGGREGATIONS)[number];

export const SORT_MODES = [
  "source",
  "x-asc",
  "x-desc",
  "y-desc",
  "y-asc",
] as const;

export type SortMode = (typeof SORT_MODES)[number];

export interface ChartConfig {
  type: ChartType;
  xColumn: string;
  yColumns: string[];
  /** Column whose distinct values become separate series; "" means none. */
  seriesColumn: string;
  aggregation: Aggregation;
  sort: SortMode;
  /** Maximum charted points; null means all (capped at MAX_CHART_POINTS). */
  limit: number | null;
  title: string;
  xLabel: string;
  yLabel: string;
  showLegend: boolean;
}

export interface DataSample {
  id: string;
  label: string;
  description: string;
  text: string;
}
