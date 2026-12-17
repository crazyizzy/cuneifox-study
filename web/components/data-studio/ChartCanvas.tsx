"use client";

import { useEffect, useMemo, useRef } from "react";
import {
  ArcElement,
  BarController,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  DoughnutController,
  Filler,
  Legend,
  LineController,
  LineElement,
  LinearScale,
  PieController,
  PointElement,
  ScatterController,
  Title,
  Tooltip,
  type ChartData,
  type ChartOptions,
  type ChartType,
  type TooltipItem,
} from "chart.js";
import { Chart } from "react-chartjs-2";
import type { ChartModel, ChartPoint } from "@/lib/data-studio/chart-data";
import { formatCompactNumber, formatNumber } from "@/lib/data-studio/stats";
import { withAlpha, type ChartPalette } from "@/lib/data-studio/palette";
import type { ChartConfig } from "@/lib/data-studio/types";

// Register only the pieces Data Studio draws with. Registering here (in a
// client-only module) keeps chart.js out of the server bundle.
ChartJS.register(
  CategoryScale,
  LinearScale,
  BarController,
  BarElement,
  LineController,
  LineElement,
  PointElement,
  PieController,
  DoughnutController,
  ArcElement,
  ScatterController,
  Filler,
  Tooltip,
  Legend,
  Title,
);

export interface ChartCanvasProps {
  model: ChartModel;
  config: ChartConfig;
  palette: ChartPalette;
  onCanvasReady: (canvas: HTMLCanvasElement | null) => void;
}

export default function ChartCanvas({
  model,
  config,
  palette,
  onCanvasReady,
}: ChartCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  // Chart.js paints onto the canvas that react-chartjs-2 renders. Report that
  // element so the export button can snapshot it; the canvas node is stable
  // across data and type updates.
  useEffect(() => {
    onCanvasReady(containerRef.current?.querySelector("canvas") ?? null);
    return () => onCanvasReady(null);
  }, [onCanvasReady]);

  const chartType: ChartType = config.type === "area" ? "line" : config.type;
  const isPie = config.type === "pie" || config.type === "doughnut";
  const isScatter = model.kind === "xy";

  const data = useMemo<ChartData>(() => {
    if (model.kind === "xy") {
      return {
        datasets: model.datasets.map((dataset, index) => {
          const color = palette.colors[index % palette.colors.length];
          return {
            label: dataset.label,
            data: dataset.data,
            backgroundColor: withAlpha(color, 0.72),
            borderColor: color,
            borderWidth: 1.5,
            pointRadius: 4,
            pointHoverRadius: 6,
            pointBackgroundColor: withAlpha(color, 0.82),
            pointBorderColor: color,
            showLine: false,
          };
        }),
      };
    }

    return {
      labels: model.labels,
      datasets: model.datasets.map((dataset, index) => {
        const color = palette.colors[index % palette.colors.length];
        if (isPie) {
          return {
            label: dataset.label,
            data: dataset.data,
            backgroundColor: model.labels.map(
              (_, labelIndex) =>
                palette.colors[labelIndex % palette.colors.length],
            ),
            borderColor: palette.surface,
            borderWidth: 2,
            hoverOffset: 6,
          };
        }
        if (chartType === "bar") {
          return {
            label: dataset.label,
            data: dataset.data,
            backgroundColor: withAlpha(color, 0.82),
            hoverBackgroundColor: withAlpha(color, 1),
            borderColor: color,
            borderWidth: 1,
            borderRadius: 6,
            maxBarThickness: 48,
          };
        }
        const isArea = config.type === "area";
        const manyPoints = model.labels.length > 30;
        return {
          label: dataset.label,
          data: dataset.data,
          borderColor: color,
          backgroundColor: isArea ? withAlpha(color, 0.2) : withAlpha(color, 0),
          fill: isArea,
          tension: 0.3,
          borderWidth: 2,
          pointRadius: manyPoints ? 0 : 3,
          pointHoverRadius: 5,
          pointBackgroundColor: color,
          pointBorderColor: palette.surface,
          pointBorderWidth: 1,
          spanGaps: false,
        };
      }),
    };
  }, [model, config.type, chartType, isPie, palette]);

  const options = useMemo<ChartOptions>(() => {
    const title = config.title.trim();
    const xAxisLabel = config.xLabel.trim() || config.xColumn;
    const yAxisLabel =
      config.yLabel.trim() ||
      (config.yColumns.length > 1 ? "Value" : config.yColumns[0] ?? "Value");
    const tickColor = palette.mutedText;
    const tickFont = { size: 11 };
    const axisTitle = (text: string) => ({
      display: text.length > 0,
      text,
      color: palette.mutedText,
      font: { size: 12 },
      padding: { top: 6 },
    });
    const legend = {
      display: config.showLegend,
      position: "bottom" as const,
      labels: {
        color: palette.text,
        usePointStyle: true,
        pointStyle: "circle" as const,
        boxWidth: 8,
        boxHeight: 8,
        padding: 16,
        font: { size: 12 },
      },
    };
    const tooltip = {
      backgroundColor: palette.tooltipBackground,
      titleColor: palette.tooltipText,
      bodyColor: palette.tooltipText,
      borderColor: palette.border,
      borderWidth: 1,
      padding: 10,
      cornerRadius: 8,
      boxPadding: 4,
      callbacks: {
        label: (context: TooltipItem<ChartType>) => {
          const prefix = context.dataset.label ? `${context.dataset.label}: ` : "";
          if (isScatter) {
            const point = context.raw as ChartPoint;
            return `${prefix}x ${formatNumber(point?.x ?? null)}, y ${formatNumber(point?.y ?? null)}`;
          }
          const raw = typeof context.raw === "number" ? context.raw : null;
          return `${prefix}${formatNumber(raw)}`;
        },
      },
    };

    const scales: ChartOptions["scales"] = isPie
      ? {}
      : isScatter
        ? {
            x: {
              type: "linear",
              grid: { color: palette.grid },
              border: { display: false },
              ticks: {
                color: tickColor,
                font: tickFont,
                callback: (value) =>
                  formatCompactNumber(Number(value)),
              },
              title: axisTitle(xAxisLabel),
            },
            y: {
              type: "linear",
              grid: { color: palette.grid },
              border: { display: false },
              ticks: {
                color: tickColor,
                font: tickFont,
                callback: (value) =>
                  formatCompactNumber(Number(value)),
              },
              title: axisTitle(yAxisLabel),
            },
          }
        : {
            x: {
              type: "category",
              grid: { display: false },
              border: { display: false },
              ticks: {
                color: tickColor,
                font: tickFont,
                maxRotation: 45,
                autoSkip: true,
                maxTicksLimit: 12,
              },
              title: axisTitle(xAxisLabel),
            },
            y: {
              type: "linear",
              beginAtZero: config.type === "bar",
              grid: { color: palette.grid },
              border: { display: false },
              ticks: {
                color: tickColor,
                font: tickFont,
                callback: (value) =>
                  formatCompactNumber(Number(value)),
              },
              title: axisTitle(yAxisLabel),
            },
          };

    return {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: isPie
        ? { intersect: true }
        : { mode: "index", intersect: false },
      plugins: {
        legend,
        title: {
          display: title.length > 0,
          text: title,
          color: palette.text,
          padding: { top: 4, bottom: 16 },
          font: { size: 16, weight: 600 },
        },
        tooltip,
      },
      scales,
    };
  }, [config, isPie, isScatter, palette]);

  const ariaLabel = config.title.trim()
    ? `${config.title.trim()} — ${chartType} chart`
    : `Data Studio ${chartType} chart`;

  return (
    <div ref={containerRef} className="relative h-[340px] w-full sm:h-[400px]">
      <Chart
        type={chartType}
        data={data}
        options={options}
        role="img"
        aria-label={ariaLabel}
      />
    </div>
  );
}
