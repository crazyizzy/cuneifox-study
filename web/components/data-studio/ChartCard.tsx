"use client";

import {
  ChartArea,
  ChartColumn,
  ChartLine,
  ChartPie,
  ChartScatter,
  Check,
  Donut,
  ImageDown,
  Info,
  RotateCcw,
  type LucideIcon,
} from "lucide-react";
import {
  defaultChartConfig,
  type ChartModel,
} from "@/lib/data-studio/chart-data";
import type { ChartPalette } from "@/lib/data-studio/palette";
import {
  AGGREGATIONS,
  SORT_MODES,
  type Aggregation,
  type ChartConfig,
  type ChartType,
  type ColumnInfo,
  type SortMode,
} from "@/lib/data-studio/types";
import ChartCanvas from "./ChartCanvas";
import {
  buttonClass,
  CARD_CLASS,
  CARD_HEADER_CLASS,
  CARD_SUBTITLE_CLASS,
  CARD_TITLE_CLASS,
  FIELD_CONTROL_CLASS,
  FIELD_HINT_CLASS,
  FIELD_LABEL_CLASS,
} from "./styles";

const CHART_TYPE_OPTIONS: { value: ChartType; label: string; icon: LucideIcon }[] = [
  { value: "bar", label: "Bar", icon: ChartColumn },
  { value: "line", label: "Line", icon: ChartLine },
  { value: "area", label: "Area", icon: ChartArea },
  { value: "pie", label: "Pie", icon: ChartPie },
  { value: "doughnut", label: "Doughnut", icon: Donut },
  { value: "scatter", label: "Scatter", icon: ChartScatter },
];

const AGGREGATION_LABELS: Record<Aggregation, string> = {
  none: "None",
  sum: "Sum",
  avg: "Average",
};

const SORT_LABELS: Record<SortMode, string> = {
  source: "Source order",
  "x-asc": "X ascending",
  "x-desc": "X descending",
  "y-desc": "Y high to low",
  "y-asc": "Y low to high",
};

export interface ChartCardProps {
  config: ChartConfig;
  schema: ColumnInfo[];
  model: ChartModel;
  palette: ChartPalette;
  hasChart: boolean;
  canDownloadPng: boolean;
  onConfigChange: (next: ChartConfig) => void;
  onCanvasReady: (canvas: HTMLCanvasElement | null) => void;
  onDownloadPng: () => void;
}

export default function ChartCard({
  config,
  schema,
  model,
  palette,
  hasChart,
  canDownloadPng,
  onConfigChange,
  onCanvasReady,
  onDownloadPng,
}: ChartCardProps) {
  const allColumns = schema.map((column) => column.name);
  const numericColumns = schema
    .filter((column) => column.type === "number")
    .map((column) => column.name);
  const isScatter = config.type === "scatter";
  const isPie = config.type === "pie" || config.type === "doughnut";

  const xOptions = isScatter ? numericColumns : allColumns;
  // Keep the current column visible if it is not offered (e.g. scatter with no
  // numeric columns yet) so the select never falls back to a misleading blank.
  const xOptionNames =
    config.xColumn && !xOptions.includes(config.xColumn)
      ? [config.xColumn, ...xOptions]
      : xOptions;
  const seriesOptions = allColumns.filter(
    (name) => name !== config.xColumn && !config.yColumns.includes(name),
  );

  const handleTypeChange = (type: ChartType) => {
    let xColumn = config.xColumn;
    if (type === "scatter" && !numericColumns.includes(xColumn)) {
      xColumn =
        numericColumns.find((name) => !config.yColumns.includes(name)) ??
        numericColumns[0] ??
        xColumn;
    }
    onConfigChange({
      ...config,
      type,
      xColumn,
      yColumns:
        type === "scatter"
          ? config.yColumns.filter((name) => name !== xColumn)
          : config.yColumns,
      seriesColumn:
        type === "pie" || type === "doughnut" ? "" : config.seriesColumn,
    });
  };

  const handleXChange = (name: string) => {
    onConfigChange({
      ...config,
      xColumn: name,
      yColumns: isScatter
        ? config.yColumns.filter((column) => column !== name)
        : config.yColumns,
      seriesColumn: config.seriesColumn === name ? "" : config.seriesColumn,
    });
  };

  const handleSeriesChange = (name: string) => {
    onConfigChange({
      ...config,
      seriesColumn: name,
      // Grouping implies combining rows per category; start with a total.
      aggregation:
        name && config.aggregation === "none" && !isScatter
          ? "sum"
          : config.aggregation,
    });
  };

  const handleToggleY = (name: string) => {
    const selected = config.yColumns.includes(name);
    onConfigChange({
      ...config,
      yColumns: selected
        ? config.yColumns.filter((column) => column !== name)
        : [...config.yColumns, name],
      seriesColumn:
        !selected && config.seriesColumn === name ? "" : config.seriesColumn,
    });
  };

  const emptyMessage =
    numericColumns.length === 0
      ? "No numeric columns detected yet. Add numbers to a column in the table below and a chart will appear here."
      : model.warnings.length > 0
        ? model.warnings[model.warnings.length - 1]
        : "Choose an X column and at least one numeric Y column to draw a chart.";

  return (
    <section className={CARD_CLASS} aria-labelledby="data-studio-chart-title">
      <div className={CARD_HEADER_CLASS}>
        <div>
          <h2 id="data-studio-chart-title" className={CARD_TITLE_CLASS}>
            Chart
          </h2>
          <p className={CARD_SUBTITLE_CLASS}>
            Pick columns and a chart type — the chart is drawn locally from this
            table.
          </p>
        </div>
        <button
          type="button"
          className={buttonClass("secondary", "sm")}
          onClick={onDownloadPng}
          disabled={!canDownloadPng}
          title={
            canDownloadPng
              ? "Save the chart as a PNG image"
              : "A chart is needed before it can be downloaded"
          }
        >
          <ImageDown size={13} />
          Download PNG
        </button>
      </div>

      <div className="grid gap-5 p-5 xl:grid-cols-[300px_minmax(0,1fr)]">
        <div className="space-y-4">
          <div>
            <span className={FIELD_LABEL_CLASS}>Chart type</span>
            <div
              className="mt-1.5 grid grid-cols-3 gap-1.5"
              role="group"
              aria-label="Chart type"
            >
              {CHART_TYPE_OPTIONS.map(({ value, label, icon: Icon }) => {
                const active = config.type === value;
                return (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={active}
                    onClick={() => handleTypeChange(value)}
                    className={`inline-flex items-center justify-center gap-1.5 rounded-lg border px-2 py-2 text-[11.5px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] ${
                      active
                        ? "border-[var(--primary)] bg-[var(--primary)] text-[var(--primary-foreground)]"
                        : "border-[var(--border)] bg-[var(--background)] text-[var(--foreground)] hover:bg-[var(--muted)]"
                    }`}
                  >
                    <Icon size={13} />
                    {label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="data-studio-x" className={FIELD_LABEL_CLASS}>
                X axis
              </label>
              <select
                id="data-studio-x"
                value={config.xColumn}
                onChange={(event) => handleXChange(event.target.value)}
                disabled={xOptionNames.length === 0}
                className={FIELD_CONTROL_CLASS}
              >
                {xOptionNames.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="data-studio-series" className={FIELD_LABEL_CLASS}>
                Group / series
              </label>
              <select
                id="data-studio-series"
                value={config.seriesColumn}
                onChange={(event) => handleSeriesChange(event.target.value)}
                disabled={isPie || seriesOptions.length === 0}
                className={FIELD_CONTROL_CLASS}
                title={
                  isPie
                    ? "Grouping is available for bar, line, area, and scatter charts"
                    : undefined
                }
              >
                <option value="">None</option>
                {seriesOptions.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <span className={FIELD_LABEL_CLASS}>Y axis (numeric)</span>
            {numericColumns.length === 0 ? (
              <p className={FIELD_HINT_CLASS}>
                No numeric columns yet. Statistics and charts appear once a
                column holds numbers.
              </p>
            ) : (
              <div
                className="mt-1.5 flex flex-wrap gap-1.5"
                role="group"
                aria-label="Y axis columns"
              >
                {numericColumns.map((name) => {
                  const selected = config.yColumns.includes(name);
                  const disabled = isScatter && config.xColumn === name;
                  return (
                    <button
                      key={name}
                      type="button"
                      aria-pressed={selected}
                      disabled={disabled}
                      onClick={() => handleToggleY(name)}
                      title={
                        disabled
                          ? "Scatter charts need different columns for X and Y"
                          : undefined
                      }
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11.5px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] disabled:cursor-not-allowed disabled:opacity-40 ${
                        selected
                          ? "border-[var(--primary)] bg-[var(--primary)]/10 text-[var(--primary)]"
                          : "border-[var(--border)] bg-[var(--background)] text-[var(--foreground)] hover:bg-[var(--muted)]"
                      }`}
                    >
                      {selected ? <Check size={11} /> : null}
                      {name}
                    </button>
                  );
                })}
              </div>
            )}
            <p className={FIELD_HINT_CLASS}>
              {isScatter
                ? "Scatter plots one point per row; choose numeric X and Y."
                : "Select one or more values to plot. Multiple values become separate series."}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="data-studio-aggregation"
                className={FIELD_LABEL_CLASS}
              >
                Aggregation
              </label>
              <select
                id="data-studio-aggregation"
                value={config.aggregation}
                disabled={isScatter}
                onChange={(event) =>
                  onConfigChange({
                    ...config,
                    aggregation: event.target.value as Aggregation,
                  })
                }
                className={FIELD_CONTROL_CLASS}
              >
                {AGGREGATIONS.map((aggregation) => (
                  <option key={aggregation} value={aggregation}>
                    {AGGREGATION_LABELS[aggregation]}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="data-studio-sort" className={FIELD_LABEL_CLASS}>
                Sort
              </label>
              <select
                id="data-studio-sort"
                value={config.sort}
                onChange={(event) =>
                  onConfigChange({
                    ...config,
                    sort: event.target.value as SortMode,
                  })
                }
                className={FIELD_CONTROL_CLASS}
              >
                {SORT_MODES.map((sort) => (
                  <option key={sort} value={sort}>
                    {SORT_LABELS[sort]}
                  </option>
                ))}
              </select>
            </div>
          </div>
          {isScatter ? (
            <p className={FIELD_HINT_CLASS}>
              Scatter plots every row; aggregation is not used, and sort and
              limit apply within each series.
            </p>
          ) : null}

          <div>
            <label htmlFor="data-studio-limit" className={FIELD_LABEL_CLASS}>
              Point limit
            </label>
            <input
              id="data-studio-limit"
              type="number"
              min={1}
              max={500}
              step={1}
              inputMode="numeric"
              placeholder="All"
              value={config.limit ?? ""}
              onChange={(event) => {
                const raw = event.target.value;
                onConfigChange({
                  ...config,
                  limit: raw === "" ? null : Number(raw),
                });
              }}
              className={FIELD_CONTROL_CLASS}
            />
            <p className={FIELD_HINT_CLASS}>
              Applied after sorting. Leave empty to chart all points (up to
              500).
            </p>
          </div>

          <div>
            <label htmlFor="data-studio-title" className={FIELD_LABEL_CLASS}>
              Chart title
            </label>
            <input
              id="data-studio-title"
              type="text"
              value={config.title}
              placeholder="Optional"
              onChange={(event) =>
                onConfigChange({ ...config, title: event.target.value })
              }
              className={FIELD_CONTROL_CLASS}
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="data-studio-xlabel" className={FIELD_LABEL_CLASS}>
                X axis label
              </label>
              <input
                id="data-studio-xlabel"
                type="text"
                value={config.xLabel}
                placeholder={config.xColumn || "Auto"}
                onChange={(event) =>
                  onConfigChange({ ...config, xLabel: event.target.value })
                }
                className={FIELD_CONTROL_CLASS}
              />
            </div>
            <div>
              <label htmlFor="data-studio-ylabel" className={FIELD_LABEL_CLASS}>
                Y axis label
              </label>
              <input
                id="data-studio-ylabel"
                type="text"
                value={config.yLabel}
                placeholder={
                  config.yColumns.length === 1
                    ? config.yColumns[0]
                    : config.yColumns.length > 1
                      ? "Value"
                      : "Auto"
                }
                onChange={(event) =>
                  onConfigChange({ ...config, yLabel: event.target.value })
                }
                className={FIELD_CONTROL_CLASS}
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <label className="inline-flex cursor-pointer items-center gap-2 text-[12px] text-[var(--foreground)]">
              <input
                type="checkbox"
                checked={config.showLegend}
                onChange={(event) =>
                  onConfigChange({
                    ...config,
                    showLegend: event.target.checked,
                  })
                }
                className="h-3.5 w-3.5 accent-[var(--primary)]"
              />
              Show legend
            </label>
            <button
              type="button"
              className={buttonClass("ghost", "sm")}
              onClick={() => onConfigChange(defaultChartConfig(schema))}
            >
              <RotateCcw size={12} />
              Reset chart
            </button>
          </div>
        </div>

        <div className="min-w-0">
          <div className="flex min-h-[420px] min-w-0 flex-col justify-center rounded-xl border border-[var(--border)]/70 bg-[var(--background)] p-4 sm:p-5">
            {hasChart ? (
              <ChartCanvas
                model={model}
                config={config}
                palette={palette}
                onCanvasReady={onCanvasReady}
              />
            ) : (
              <div className="flex flex-col items-center justify-center gap-2.5 py-16 text-center">
                <span className="flex h-10 w-10 items-center justify-center rounded-full bg-[var(--muted)] text-[var(--muted-foreground)]">
                  <ChartColumn size={18} />
                </span>
                <p className="max-w-xs text-[12.5px] leading-relaxed text-[var(--muted-foreground)]">
                  {emptyMessage}
                </p>
              </div>
            )}
          </div>

          {hasChart && model.warnings.length > 0 ? (
            <div className="mt-3 space-y-1.5">
              {model.warnings.map((warning) => (
                <p
                  key={warning}
                  className="flex items-start gap-1.5 rounded-lg border border-[var(--warning)]/25 bg-[var(--warning-surface)] px-3 py-2 text-[11.5px] leading-relaxed text-[var(--warning-foreground)]"
                >
                  <Info size={13} className="mt-0.5 shrink-0" />
                  <span>{warning}</span>
                </p>
              ))}
            </div>
          ) : null}
        </div>
      </div>
    </section>
  );
}
