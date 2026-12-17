import { compareColumnValues, inferSchema } from "./infer";
import { toNumber } from "./stats";
import {
  AGGREGATIONS,
  CHART_TYPES,
  SORT_MODES,
  type Aggregation,
  type ChartConfig,
  type ChartType,
  type ColumnInfo,
  type ColumnType,
  type DataTable,
  type SortMode,
} from "./types";

/** Charts stay snappy and readable with these upper bounds; the UI tells the
 *  user when a cap kicks in and offers aggregation/limit to narrow the data. */
export const MAX_CHART_POINTS = 500;
export const MAX_CHART_DATASETS = 12;

export type ChartPoint = { x: number; y: number };

export interface CategoryDataset {
  label: string;
  data: (number | null)[];
}

export interface XyDataset {
  label: string;
  data: ChartPoint[];
}

export type ChartModel =
  | {
      kind: "category";
      labels: string[];
      datasets: CategoryDataset[];
      warnings: string[];
    }
  | {
      kind: "xy";
      datasets: XyDataset[];
      warnings: string[];
    };

export function emptyChartModel(warning: string): ChartModel {
  return { kind: "category", labels: [], datasets: [], warnings: [warning] };
}

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

function dedupe(values: string[]): string[] {
  return [...new Set(values)];
}

function normalizeLimit(limit: number | null): number | null {
  if (limit === null || !Number.isFinite(limit) || limit < 1) return null;
  return Math.floor(limit);
}

function rawCell(row: string[], index: number): string {
  return row[index] ?? "";
}

function displayLabel(raw: string): string {
  return raw || "(blank)";
}

function skippedValueWarning(count: number, aggregated: boolean): string {
  const subject = count === 1 ? "Y value was" : "Y values were";
  const tail = aggregated
    ? "left out of the totals"
    : count === 1
      ? "shown as a gap"
      : "shown as gaps";
  return `${count} ${subject} empty or non-numeric and ${count === 1 ? "was" : "were"} ${tail}.`;
}

/** Sensible starting point for a freshly loaded table: a non-numeric X column
 *  when one exists (dates, labels), the first numeric column for Y. */
export function defaultChartConfig(schema: ColumnInfo[]): ChartConfig {
  const names = schema.map((column) => column.name);
  const numeric = schema
    .filter((column) => column.type === "number")
    .map((column) => column.name);
  const xColumn =
    names.find((name) => !numeric.includes(name)) ?? numeric[0] ?? names[0] ?? "";
  const preferredY = numeric.find((name) => name !== xColumn);
  return {
    type: "bar",
    xColumn,
    yColumns: preferredY ? [preferredY] : numeric.slice(0, 1),
    seriesColumn: "",
    aggregation: "none",
    sort: "source",
    limit: null,
    title: "",
    xLabel: "",
    yLabel: "",
    showLegend: true,
  };
}

/**
 * Keep stored selections valid after the data changes (a numeric column can
 * turn into text while a cell is edited, for example). It never invents a Y
 * selection: an empty Y list is a legitimate state the user chose.
 */
export function reconcileChartConfig(
  config: ChartConfig,
  schema: ColumnInfo[],
): ChartConfig {
  const names = schema.map((column) => column.name);
  const nameSet = new Set(names);
  const numeric = schema
    .filter((column) => column.type === "number")
    .map((column) => column.name);
  const numericSet = new Set(numeric);

  const type: ChartType = (CHART_TYPES as readonly string[]).includes(config.type)
    ? config.type
    : "bar";
  let xColumn = nameSet.has(config.xColumn)
    ? config.xColumn
    : names.find((name) => !numericSet.has(name)) ?? names[0] ?? "";
  let yColumns = dedupe(config.yColumns.filter((name) => numericSet.has(name)));

  if (type === "scatter") {
    yColumns = yColumns.filter((name) => name !== xColumn);
    if (!numericSet.has(xColumn)) {
      xColumn = numeric.find((name) => !yColumns.includes(name)) ?? numeric[0] ?? xColumn;
      yColumns = yColumns.filter((name) => name !== xColumn);
    }
  }

  let seriesColumn = "";
  if (type !== "pie" && type !== "doughnut" && nameSet.has(config.seriesColumn)) {
    const candidate = config.seriesColumn;
    if (candidate !== xColumn && !yColumns.includes(candidate)) {
      seriesColumn = candidate;
    }
  }

  const aggregation: Aggregation = (
    AGGREGATIONS as readonly string[]
  ).includes(config.aggregation)
    ? config.aggregation
    : "none";
  const sort: SortMode = (SORT_MODES as readonly string[]).includes(config.sort)
    ? config.sort
    : "source";

  let limit: number | null = null;
  if (config.limit !== null && Number.isFinite(config.limit) && config.limit >= 1) {
    limit = clamp(Math.floor(config.limit), 1, MAX_CHART_POINTS);
  }

  return {
    type,
    xColumn,
    yColumns,
    seriesColumn,
    aggregation,
    sort,
    limit,
    title: config.title ?? "",
    xLabel: config.xLabel ?? "",
    yLabel: config.yLabel ?? "",
    showLegend: config.showLegend !== false,
  };
}

interface CategoryContext {
  table: DataTable;
  config: ChartConfig;
  xIndex: number;
  xType: ColumnType;
  valueIndices: number[];
  groupColumn: number | undefined;
  warnings: string[];
}

function buildRowMode(context: CategoryContext): ChartModel {
  const { table, config, xIndex, xType, valueIndices, warnings } = context;
  const rows = table.rows;
  let skippedCells = 0;

  const values: (number | null)[][] = rows.map((row) =>
    valueIndices.map((columnIndex) => {
      const parsed = toNumber(rawCell(row, columnIndex));
      if (parsed === null) skippedCells += 1;
      return parsed;
    }),
  );

  let order = rows.map((_, index) => index);
  const rawX = (rowIndex: number) => rawCell(rows[rowIndex], xIndex).trim();
  const score = (rowIndex: number): number | null => {
    let sum = 0;
    let hasValue = false;
    for (const value of values[rowIndex]) {
      if (value !== null) {
        sum += value;
        hasValue = true;
      }
    }
    return hasValue ? sum : null;
  };

  if (config.sort === "x-asc" || config.sort === "x-desc") {
    const direction = config.sort === "x-asc" ? 1 : -1;
    order.sort(
      (a, b) =>
        direction * compareColumnValues(rawX(a), rawX(b), xType) || a - b,
    );
  } else if (config.sort === "y-desc" || config.sort === "y-asc") {
    const direction = config.sort === "y-desc" ? -1 : 1;
    order.sort((a, b) => {
      const left = score(a);
      const right = score(b);
      if (left === null && right === null) {
        return compareColumnValues(rawX(a), rawX(b), xType) || a - b;
      }
      if (left === null) return 1;
      if (right === null) return -1;
      return (
        direction * (left - right) ||
        compareColumnValues(rawX(a), rawX(b), xType) ||
        a - b
      );
    });
  }

  const limit = normalizeLimit(config.limit);
  const cap = limit === null ? MAX_CHART_POINTS : Math.min(limit, MAX_CHART_POINTS);
  if (order.length > cap) {
    if (limit === null || limit > MAX_CHART_POINTS) {
      warnings.push(
        `Only the first ${MAX_CHART_POINTS} rows are charted. Use the row limit or a grouped chart to narrow the data.`,
      );
    }
    order = order.slice(0, cap);
  }

  if (skippedCells > 0) warnings.push(skippedValueWarning(skippedCells, false));

  const labels = order.map((rowIndex) => displayLabel(rawX(rowIndex)));
  const datasets = valueIndices.map((columnIndex, position) => ({
    label: table.columns[columnIndex],
    data: order.map((rowIndex) => values[rowIndex][position] ?? null),
  }));

  if (
    labels.length > 0 &&
    datasets.every((dataset) => dataset.data.every((value) => value === null))
  ) {
    warnings.push("No numeric values to plot for the selected Y column(s).");
  }

  return { kind: "category", labels, datasets, warnings };
}

function buildGroupedMode(context: CategoryContext): ChartModel {
  const { table, config, xIndex, xType, valueIndices, groupColumn, warnings } =
    context;
  const rows = table.rows;

  const rawX = (row: string[]) => rawCell(row, xIndex).trim();
  const rawGroup = (row: string[]) =>
    groupColumn === undefined ? "" : rawCell(row, groupColumn).trim();

  const labelOrder: string[] = [];
  const rawByLabel = new Map<string, string>();
  for (const row of rows) {
    const raw = rawX(row);
    const label = displayLabel(raw);
    if (!rawByLabel.has(label)) {
      rawByLabel.set(label, raw);
      labelOrder.push(label);
    }
  }
  const labelIndexByLabel = new Map(
    labelOrder.map((label, index) => [label, index] as const),
  );

  const groups: string[] = [];
  if (groupColumn !== undefined) {
    const seen = new Set<string>();
    for (const row of rows) {
      const label = displayLabel(rawGroup(row));
      if (!seen.has(label)) {
        seen.add(label);
        groups.push(label);
      }
    }
  } else {
    groups.push("");
  }

  interface SeriesPlan {
    yIndex: number;
    groupLabel: string | null;
  }

  const plans: SeriesPlan[] = [];
  for (const yIndex of valueIndices) {
    if (groupColumn !== undefined) {
      for (const groupLabel of groups) plans.push({ yIndex, groupLabel });
    } else {
      plans.push({ yIndex, groupLabel: null });
    }
  }
  if (plans.length > MAX_CHART_DATASETS) {
    warnings.push(
      `Only the first ${MAX_CHART_DATASETS} series are charted. Group by a smaller column or select fewer Y columns to see the rest.`,
    );
    plans.length = MAX_CHART_DATASETS;
  }

  const multiY = valueIndices.length > 1;
  const datasetLabel = (plan: SeriesPlan) => {
    if (plan.groupLabel === null) return table.columns[plan.yIndex];
    return multiY
      ? `${table.columns[plan.yIndex]} · ${plan.groupLabel}`
      : plan.groupLabel;
  };

  const rawDatasets = plans.map((plan) => {
    const buckets = new Map<
      number,
      { sum: number; count: number; last: number | null }
    >();
    for (const row of rows) {
      if (
        plan.groupLabel !== null &&
        displayLabel(rawGroup(row)) !== plan.groupLabel
      ) {
        continue;
      }
      const value = toNumber(rawCell(row, plan.yIndex));
      if (value === null) continue;
      const index = labelIndexByLabel.get(displayLabel(rawX(row)));
      if (index === undefined) continue;
      let bucket = buckets.get(index);
      if (!bucket) {
        bucket = { sum: 0, count: 0, last: null };
        buckets.set(index, bucket);
      }
      bucket.sum += value;
      bucket.count += 1;
      bucket.last = value;
    }
    const data = labelOrder.map((_, index) => {
      const bucket = buckets.get(index);
      if (!bucket) return null;
      if (config.aggregation === "sum") return bucket.sum;
      if (config.aggregation === "avg") return bucket.sum / bucket.count;
      // "none" with a group column: the last valid value per category wins.
      return bucket.last;
    });
    return { label: datasetLabel(plan), data };
  });

  let skippedCells = 0;
  for (const row of rows) {
    for (const columnIndex of valueIndices) {
      if (toNumber(rawCell(row, columnIndex)) === null) skippedCells += 1;
    }
  }
  if (skippedCells > 0) {
    warnings.push(skippedValueWarning(skippedCells, config.aggregation !== "none"));
  }

  const compareLabels = (a: string, b: string) =>
    compareColumnValues(
      rawByLabel.get(a) ?? "",
      rawByLabel.get(b) ?? "",
      xType,
    );
  const labelScore = (label: string): number | null => {
    const index = labelIndexByLabel.get(label);
    if (index === undefined) return null;
    let sum = 0;
    let hasValue = false;
    for (const dataset of rawDatasets) {
      const value = dataset.data[index];
      if (value !== null) {
        sum += value;
        hasValue = true;
      }
    }
    return hasValue ? sum : null;
  };

  let labels = [...labelOrder];
  if (config.sort === "x-asc") {
    labels.sort((a, b) => compareLabels(a, b));
  } else if (config.sort === "x-desc") {
    labels.sort((a, b) => compareLabels(b, a));
  } else if (config.sort === "y-desc" || config.sort === "y-asc") {
    const direction = config.sort === "y-desc" ? -1 : 1;
    labels.sort((a, b) => {
      const left = labelScore(a);
      const right = labelScore(b);
      if (left === null && right === null) return compareLabels(a, b);
      if (left === null) return 1;
      if (right === null) return -1;
      return direction * (left - right) || compareLabels(a, b);
    });
  }

  const limit = normalizeLimit(config.limit);
  const cap = limit === null ? MAX_CHART_POINTS : Math.min(limit, MAX_CHART_POINTS);
  if (labels.length > cap) {
    if (limit === null || limit > MAX_CHART_POINTS) {
      warnings.push(
        `Only the first ${MAX_CHART_POINTS} points are charted. Use the row limit or aggregation to narrow the data.`,
      );
    }
    labels = labels.slice(0, cap);
  }

  const datasets = rawDatasets.map((dataset) => ({
    label: dataset.label,
    data: labels.map(
      (label) => dataset.data[labelIndexByLabel.get(label) ?? 0] ?? null,
    ),
  }));

  if (
    labels.length > 0 &&
    datasets.every((dataset) => dataset.data.every((value) => value === null))
  ) {
    warnings.push("No numeric values to plot for the selected Y column(s).");
  }

  return { kind: "category", labels, datasets, warnings };
}

function buildCategoryModel(
  table: DataTable,
  config: ChartConfig,
  xIndex: number,
  xType: ColumnType,
  yIndices: number[],
  seriesIndex: number | undefined,
): ChartModel {
  if (table.rows.length === 0) {
    return emptyChartModel("There are no rows to chart. Add a row or load a dataset.");
  }

  const warnings: string[] = [];
  const isPie = config.type === "pie" || config.type === "doughnut";
  let valueIndices = yIndices;
  if (isPie && valueIndices.length > 1) {
    warnings.push(
      `Pie and doughnut charts show one value column; using "${table.columns[valueIndices[0]]}".`,
    );
    valueIndices = valueIndices.slice(0, 1);
  }
  if (valueIndices.length > MAX_CHART_DATASETS) {
    warnings.push(
      `Only the first ${MAX_CHART_DATASETS} Y columns are charted. Deselect a column to see the rest.`,
    );
    valueIndices = valueIndices.slice(0, MAX_CHART_DATASETS);
  }

  const groupColumn = isPie ? undefined : seriesIndex;
  const context: CategoryContext = {
    table,
    config,
    xIndex,
    xType,
    valueIndices,
    groupColumn,
    warnings,
  };

  return config.aggregation === "none" && groupColumn === undefined
    ? buildRowMode(context)
    : buildGroupedMode(context);
}

function sortPoints(points: ChartPoint[], sort: SortMode): ChartPoint[] {
  if (sort === "source") return points;
  const sorted = [...points];
  switch (sort) {
    case "x-asc":
      sorted.sort((a, b) => a.x - b.x || a.y - b.y);
      break;
    case "x-desc":
      sorted.sort((a, b) => b.x - a.x || a.y - b.y);
      break;
    case "y-desc":
      sorted.sort((a, b) => b.y - a.y || a.x - b.x);
      break;
    case "y-asc":
      sorted.sort((a, b) => a.y - b.y || a.x - b.x);
      break;
    default:
      break;
  }
  return sorted;
}

function buildScatterModel(
  table: DataTable,
  config: ChartConfig,
  xIndex: number,
  yIndices: number[],
  seriesIndex: number | undefined,
): ChartModel {
  const warnings: string[] = [];
  const rows = table.rows;
  if (rows.length === 0) {
    return {
      kind: "xy",
      datasets: [],
      warnings: ["There are no rows to chart. Add a row or load a dataset."],
    };
  }

  let valueIndices = yIndices;
  if (valueIndices.length > MAX_CHART_DATASETS) {
    warnings.push(
      `Only the first ${MAX_CHART_DATASETS} Y columns are charted. Deselect a column to see the rest.`,
    );
    valueIndices = valueIndices.slice(0, MAX_CHART_DATASETS);
  }

  const groups: string[] = [];
  if (seriesIndex !== undefined) {
    const seen = new Set<string>();
    for (const row of rows) {
      const label = displayLabel(rawCell(row, seriesIndex).trim());
      if (!seen.has(label)) {
        seen.add(label);
        groups.push(label);
      }
    }
  } else {
    groups.push("");
  }

  interface SeriesPlan {
    yIndex: number;
    groupLabel: string | null;
  }
  const plans: SeriesPlan[] = [];
  for (const yIndex of valueIndices) {
    if (seriesIndex !== undefined) {
      for (const groupLabel of groups) plans.push({ yIndex, groupLabel });
    } else {
      plans.push({ yIndex, groupLabel: null });
    }
  }
  if (plans.length > MAX_CHART_DATASETS) {
    warnings.push(
      `Only the first ${MAX_CHART_DATASETS} series are charted. Group by a smaller column or select fewer Y columns to see the rest.`,
    );
    plans.length = MAX_CHART_DATASETS;
  }

  const multiY = valueIndices.length > 1;
  const datasetLabel = (plan: SeriesPlan) => {
    if (plan.groupLabel === null) return table.columns[plan.yIndex];
    return multiY
      ? `${table.columns[plan.yIndex]} · ${plan.groupLabel}`
      : plan.groupLabel;
  };

  const limit = normalizeLimit(config.limit);
  const cap = limit === null ? MAX_CHART_POINTS : Math.min(limit, MAX_CHART_POINTS);
  let capTruncated = false;

  const datasets = plans.map((plan) => {
    let points: ChartPoint[] = [];
    for (const row of rows) {
      if (
        plan.groupLabel !== null &&
        displayLabel(rawCell(row, seriesIndex as number).trim()) !== plan.groupLabel
      ) {
        continue;
      }
      const x = toNumber(rawCell(row, xIndex));
      const y = toNumber(rawCell(row, plan.yIndex));
      if (x === null || y === null) continue;
      points.push({ x, y });
    }
    points = sortPoints(points, config.sort);
    if (points.length > cap) {
      if (limit === null || limit > MAX_CHART_POINTS) capTruncated = true;
      points = points.slice(0, cap);
    }
    return { label: datasetLabel(plan), data: points };
  });

  let skippedRows = 0;
  for (const row of rows) {
    const x = toNumber(rawCell(row, xIndex));
    const hasInvalidY = valueIndices.some(
      (columnIndex) => toNumber(rawCell(row, columnIndex)) === null,
    );
    if (x === null || hasInvalidY) skippedRows += 1;
  }
  if (skippedRows > 0) {
    warnings.push(
      `${skippedRows} row${skippedRows === 1 ? " was" : "s were"} skipped because X or Y was empty or non-numeric.`,
    );
  }
  if (capTruncated) {
    warnings.push(`Each series is capped at ${MAX_CHART_POINTS} points.`);
  }
  if (datasets.every((dataset) => dataset.data.length === 0)) {
    warnings.push(
      "No numeric points to plot. Scatter charts need numeric values in both X and Y.",
    );
  }

  return { kind: "xy", datasets, warnings };
}

/**
 * Turn the table plus chart selections into a render-ready model. Pure and
 * deterministic; Chart.js is not imported here, so the mapping is unit-testable
 * and shared by both the chart canvas and its warnings.
 */
export function buildChartModel(
  table: DataTable,
  config: ChartConfig,
  schema: ColumnInfo[] = inferSchema(table),
): ChartModel {
  const indexByName = new Map(
    table.columns.map((name, index) => [name, index] as const),
  );
  const xIndex = indexByName.get(config.xColumn);
  const yIndices = config.yColumns
    .map((name) => indexByName.get(name))
    .filter((value): value is number => value !== undefined);

  if (xIndex === undefined) return emptyChartModel("Choose a column for the X axis.");
  if (yIndices.length === 0) {
    return emptyChartModel("Choose at least one numeric column for the Y axis.");
  }

  const xType = schema[xIndex]?.type ?? "string";
  const candidateSeries = config.seriesColumn
    ? indexByName.get(config.seriesColumn)
    : undefined;
  const seriesIndex =
    candidateSeries !== undefined &&
    candidateSeries !== xIndex &&
    !yIndices.includes(candidateSeries)
      ? candidateSeries
      : undefined;

  if (config.type === "scatter") {
    return buildScatterModel(table, config, xIndex, yIndices, seriesIndex);
  }

  return buildCategoryModel(
    table,
    config,
    xIndex,
    xType,
    yIndices,
    config.type === "pie" || config.type === "doughnut" ? undefined : seriesIndex,
  );
}
