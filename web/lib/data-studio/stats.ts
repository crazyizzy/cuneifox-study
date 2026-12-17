import type { ColumnInfo, DataTable } from "./types";

const NUMBER_PATTERN = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
const GROUPED_NUMBER_PATTERN = /^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$/;

/**
 * Strict numeric parse used by inference, statistics, and charts.
 * Empty cells, text, percentages, and currency are not numbers. Comma-grouped
 * values such as "1,234.5" are accepted because spreadsheets emit them.
 */
export function toNumber(raw: string): number | null {
  let value = raw.trim();
  if (!value) return null;
  if (GROUPED_NUMBER_PATTERN.test(value)) value = value.replace(/,/g, "");
  if (!NUMBER_PATTERN.test(value)) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export interface NumericStats {
  column: string;
  index: number;
  /** Number of cells that parsed as finite numbers. */
  count: number;
  /** Cells that were empty or non-numeric: rows - count. */
  missing: number;
  /** Non-empty cells that failed the numeric parse (subset of missing). */
  invalid: number;
  min: number | null;
  max: number | null;
  mean: number | null;
  median: number | null;
  sum: number | null;
}

export function computeNumericStats(
  table: DataTable,
  columnIndex: number,
): NumericStats {
  const column = table.columns[columnIndex] ?? `Column ${columnIndex + 1}`;
  const values: number[] = [];
  let empty = 0;
  let invalid = 0;

  for (const row of table.rows) {
    const raw = (row[columnIndex] ?? "").trim();
    if (!raw) {
      empty += 1;
      continue;
    }
    const value = toNumber(raw);
    if (value === null) {
      invalid += 1;
      continue;
    }
    values.push(value);
  }

  values.sort((a, b) => a - b);
  const count = values.length;
  const sum = count > 0 ? values.reduce((total, value) => total + value, 0) : null;
  const mean = count > 0 ? (sum as number) / count : null;
  let median: number | null = null;
  if (count > 0) {
    const middle = Math.floor(count / 2);
    median =
      count % 2 === 1
        ? values[middle]
        : (values[middle - 1] + values[middle]) / 2;
  }

  return {
    column,
    index: columnIndex,
    count,
    missing: empty + invalid,
    invalid,
    min: count > 0 ? values[0] : null,
    max: count > 0 ? values[count - 1] : null,
    mean,
    median,
    sum,
  };
}

export function computeAllNumericStats(
  table: DataTable,
  schema: ColumnInfo[],
): NumericStats[] {
  return schema
    .filter((column) => column.type === "number")
    .map((column) => computeNumericStats(table, column.index));
}

const NUMBER_FORMAT = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 3,
});

const COMPACT_FORMAT = new Intl.NumberFormat("en-US", {
  notation: "compact",
  maximumFractionDigits: 1,
});

/** Display helper: "—" for absent values, at most three decimal places. */
export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return NUMBER_FORMAT.format(value);
}

/** Axis ticks prefer compact labels for thousands and above. */
export function formatCompactNumber(value: number): string {
  if (!Number.isFinite(value)) return "—";
  if (Math.abs(value) >= 1000) return COMPACT_FORMAT.format(value);
  return NUMBER_FORMAT.format(value);
}
