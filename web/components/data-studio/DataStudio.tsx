"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  BarChart3,
  Calculator,
  ImageDown,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";
import { FeaturePage, PageHeader } from "@/components/layout/FeaturePage";
import {
  buildChartModel,
  defaultChartConfig,
  reconcileChartConfig,
} from "@/lib/data-studio/chart-data";
import {
  downloadChartPng,
  downloadCsv,
  fileStem,
} from "@/lib/data-studio/download";
import { inferSchema } from "@/lib/data-studio/infer";
import {
  decodeTextBytes,
  MAX_INPUT_BYTES,
  parseDataText,
} from "@/lib/data-studio/parse";
import { readChartPalette } from "@/lib/data-studio/palette";
import { loadQuizScoresTable } from "@/lib/data-studio/quiz-sample";
import { SAMPLE_DATASETS } from "@/lib/data-studio/samples";
import { toCsv } from "@/lib/data-studio/serialize";
import { computeAllNumericStats } from "@/lib/data-studio/stats";
import { subscribeToThemeChanges } from "@/lib/theme";
import type { ChartConfig, DataSample, DataTable } from "@/lib/data-studio/types";
import ChartCard from "./ChartCard";
import DataInputPanel from "./DataInputPanel";
import DataTablePreview from "./DataTablePreview";
import StatsPanel from "./StatsPanel";

/** Longer file contents are parsed but not mirrored into the textarea, which
 *  would otherwise get sluggish for multi-megabyte inputs. */
const PREVIEW_TEXT_LIMIT = 200_000;

const STARTER_TIPS: { icon: LucideIcon; title: string; body: string }[] = [
  {
    icon: BarChart3,
    title: "Six chart types",
    body: "Bar, line, area, pie, doughnut, and scatter charts with grouping, aggregation, sorting, and a point limit.",
  },
  {
    icon: Calculator,
    title: "Local statistics",
    body: "Count, missing values, minimum, maximum, mean, and median for every numeric column — computed on the spot.",
  },
  {
    icon: ImageDown,
    title: "Take it with you",
    body: "Download the chart as a PNG image and export the current table as CSV. Nothing is uploaded.",
  },
];

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function messageFrom(caught: unknown, fallback: string): string {
  return caught instanceof Error && caught.message ? caught.message : fallback;
}

export default function DataStudio() {
  const [table, setTable] = useState<DataTable | null>(null);
  const [tableVersion, setTableVersion] = useState(0);
  const [sourceLabel, setSourceLabel] = useState("");
  const [inputText, setInputText] = useState("");
  const [inputOpen, setInputOpen] = useState(true);
  const [inputError, setInputError] = useState<string | null>(null);
  const [quizLoading, setQuizLoading] = useState(false);
  const [config, setConfig] = useState<ChartConfig>(() =>
    defaultChartConfig([]),
  );
  const [chartCanvas, setChartCanvas] = useState<HTMLCanvasElement | null>(null);
  const [palette, setPalette] = useState(() => readChartPalette());

  // Charts are painted on a canvas, so they must be re-palette when the app
  // theme changes. The shared theme store notifies after the document tokens
  // have been updated.
  useEffect(
    () => subscribeToThemeChanges(() => setPalette(readChartPalette())),
    [],
  );

  const schema = useMemo(() => (table ? inferSchema(table) : []), [table]);
  const reconciled = useMemo(
    () => reconcileChartConfig(config, schema),
    [config, schema],
  );
  const stats = useMemo(
    () => (table ? computeAllNumericStats(table, schema) : []),
    [table, schema],
  );
  const model = useMemo(
    () => (table ? buildChartModel(table, reconciled, schema) : null),
    [table, reconciled, schema],
  );
  const hasChart = useMemo(() => {
    if (!model) return false;
    if (model.kind === "xy") {
      return model.datasets.some((dataset) => dataset.data.length > 0);
    }
    return (
      model.labels.length > 0 &&
      model.datasets.some((dataset) =>
        dataset.data.some((value) => value !== null),
      )
    );
  }, [model]);

  const applyTable = useCallback((nextTable: DataTable, source: string) => {
    const nextSchema = inferSchema(nextTable);
    setTable(nextTable);
    setSourceLabel(source);
    setConfig(defaultChartConfig(nextSchema));
    setTableVersion((version) => version + 1);
    setInputError(null);
    setInputOpen(false);
  }, []);

  const loadFromText = useCallback(
    (raw: string, source: string) => {
      try {
        applyTable(parseDataText(raw), source);
      } catch (caught) {
        setInputError(
          messageFrom(
            caught,
            "Could not read this data. Check the format and try again.",
          ),
        );
        setInputOpen(true);
      }
    },
    [applyTable],
  );

  const handleTextChange = useCallback((value: string) => {
    setInputText(value);
    setInputError(null);
  }, []);

  const handleApply = useCallback(() => {
    loadFromText(inputText, "Pasted data");
  }, [inputText, loadFromText]);

  const handleSample = useCallback(
    (sample: DataSample) => {
      setInputText(sample.text);
      setInputOpen(true);
      loadFromText(sample.text, `Sample: ${sample.label}`);
    },
    [loadFromText],
  );

  const handleFile = useCallback(
    async (file: File) => {
      if (file.size > MAX_INPUT_BYTES) {
        setInputError(
          `"${file.name}" is ${formatBytes(file.size)}. The upload limit is ${formatBytes(MAX_INPUT_BYTES)}; split the file or paste a smaller table.`,
        );
        setInputOpen(true);
        return;
      }
      try {
        const text = decodeTextBytes(await file.arrayBuffer());
        setInputText(text.length <= PREVIEW_TEXT_LIMIT ? text : "");
        applyTable(parseDataText(text), file.name);
      } catch (caught) {
        setInputError(
          messageFrom(
            caught,
            "Could not read that file. Make sure it is a CSV, TSV, or JSON text file.",
          ),
        );
        setInputOpen(true);
      }
    },
    [applyTable],
  );

  const handleQuiz = useCallback(async () => {
    if (quizLoading) return;
    setQuizLoading(true);
    setInputError(null);
    try {
      const quizTable = await loadQuizScoresTable();
      setInputText("");
      applyTable(quizTable, "My quiz scores · saved Quiz Studio attempts");
    } catch (caught) {
      setInputError(
        messageFrom(
          caught,
          "Could not load quiz scores. Open Quiz Studio once, then try again.",
        ),
      );
      setInputOpen(true);
    } finally {
      setQuizLoading(false);
    }
  }, [applyTable, quizLoading]);

  const handleClear = useCallback(() => {
    setTable(null);
    setSourceLabel("");
    setInputText("");
    setInputError(null);
    setConfig(defaultChartConfig([]));
    setChartCanvas(null);
    setTableVersion((version) => version + 1);
    setInputOpen(true);
  }, []);

  const handleCellChange = useCallback(
    (rowIndex: number, columnIndex: number, value: string) => {
      setTable((current) => {
        if (!current || !current.rows[rowIndex]) return current;
        if ((current.rows[rowIndex][columnIndex] ?? "") === value) return current;
        const rows = current.rows.slice();
        const row = rows[rowIndex].slice();
        row[columnIndex] = value;
        rows[rowIndex] = row;
        return { ...current, rows };
      });
    },
    [],
  );

  const handleAddRow = useCallback(() => {
    setTable((current) => {
      if (!current) return current;
      return {
        ...current,
        rows: [...current.rows, current.columns.map(() => "")],
      };
    });
  }, []);

  const handleDeleteRow = useCallback((rowIndex: number) => {
    setTable((current) => {
      if (!current || !current.rows[rowIndex]) return current;
      return {
        ...current,
        rows: current.rows.filter((_, index) => index !== rowIndex),
      };
    });
  }, []);

  const handleConfigChange = useCallback(
    (next: ChartConfig) => setConfig(reconcileChartConfig(next, schema)),
    [schema],
  );

  const handleDownloadPng = useCallback(() => {
    if (!chartCanvas) return;
    const stem = fileStem(reconciled.title || "data-studio-chart");
    downloadChartPng(chartCanvas, `${stem}.png`, palette.surface);
  }, [chartCanvas, palette.surface, reconciled.title]);

  const handleExportCsv = useCallback(() => {
    if (!table) return;
    downloadCsv("data-studio-data.csv", toCsv(table));
  }, [table]);

  const summary = table
    ? {
        rows: table.rows.length,
        columns: table.columns.length,
        source: sourceLabel || "Pasted data",
      }
    : null;

  return (
    <FeaturePage>
      <PageHeader
        title="Data Studio"
        description="Cuneifox Data Studio turns pasted or uploaded tables into charts and summary statistics. Parsing, math, and chart drawing all happen in this browser tab — no model calls."
        meta={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--card)] px-2.5 py-1 text-[11px] font-medium text-[var(--muted-foreground)]">
            <ShieldCheck size={12} className="text-[var(--primary)]" />
            Runs locally · no AI calls
          </span>
        }
      />

      <div className="space-y-5">
        <DataInputPanel
          open={inputOpen}
          text={inputText}
          error={inputError}
          samples={SAMPLE_DATASETS}
          quizLoading={quizLoading}
          summary={summary}
          onTextChange={handleTextChange}
          onApply={handleApply}
          onFileSelected={handleFile}
          onSampleClick={handleSample}
          onQuizClick={handleQuiz}
          onClear={handleClear}
          onToggleOpen={() => setInputOpen((open) => !open)}
        />

        {table && model ? (
          <>
            <ChartCard
              config={reconciled}
              schema={schema}
              model={model}
              palette={palette}
              hasChart={hasChart}
              canDownloadPng={hasChart && chartCanvas !== null}
              onConfigChange={handleConfigChange}
              onCanvasReady={setChartCanvas}
              onDownloadPng={handleDownloadPng}
            />
            <StatsPanel stats={stats} rowCount={table.rows.length} />
            <DataTablePreview
              key={tableVersion}
              table={table}
              schema={schema}
              onCellChange={handleCellChange}
              onAddRow={handleAddRow}
              onDeleteRow={handleDeleteRow}
              onExportCsv={handleExportCsv}
            />
          </>
        ) : (
          <div className="grid gap-3 sm:grid-cols-3">
            {STARTER_TIPS.map(({ icon: Icon, title, body }) => (
              <div
                key={title}
                className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-4"
              >
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--primary)]/10 text-[var(--primary)]">
                  <Icon size={16} />
                </span>
                <h2 className="mt-3 text-[13px] font-semibold text-[var(--foreground)]">
                  {title}
                </h2>
                <p className="mt-1 text-[12px] leading-relaxed text-[var(--muted-foreground)]">
                  {body}
                </p>
              </div>
            ))}
          </div>
        )}

        <div className="flex items-start gap-2.5 rounded-2xl border border-[var(--border)] bg-[var(--card)] px-4 py-3.5">
          <ShieldCheck
            size={15}
            className="mt-0.5 shrink-0 text-[var(--primary)]"
          />
          <p className="text-[11.5px] leading-relaxed text-[var(--muted-foreground)]">
            <span className="font-medium text-[var(--foreground)]">
              Private by design.
            </span>{" "}
            Cuneifox Data Studio is deterministic: CSV/TSV/JSON parsing,
            statistics, and chart rendering run in your browser and never call a
            language model or the AI Visualize capability. Reloading the page
            clears the table; export it as CSV first if you want to keep it.
          </p>
        </div>
      </div>
    </FeaturePage>
  );
}
