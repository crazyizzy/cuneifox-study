import { render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import ChartCanvas from "@/components/data-studio/ChartCanvas";
import {
  buildChartModel,
  defaultChartConfig,
} from "@/lib/data-studio/chart-data";
import { buildChartPalette } from "@/lib/data-studio/palette";
import { parseDataText } from "@/lib/data-studio/parse";
import { inferSchema } from "@/lib/data-studio/infer";
import type { ChartConfig, ChartType, DataTable } from "@/lib/data-studio/types";

/**
 * Chart.js needs a 2D canvas context that jsdom does not implement. This stub
 * supplies no-op drawing methods, so these tests verify registration, dataset
 * building, and option construction for every chart type without asserting
 * pixels (that is the browser's job).
 */
const noop = () => {};

function installCanvasContext(): () => void {
  const previous = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = vi.fn(function (
    this: HTMLCanvasElement,
  ) {
    const target: Record<string, unknown> = {
      canvas: this,
      measureText: (text: string) => ({ width: String(text).length * 6 }),
      createLinearGradient: () => ({ addColorStop: noop }),
      setLineDash: noop,
      getLineDash: () => [],
    };
    return new Proxy(target, {
      get(object, property) {
        if (property in object) return object[property as string];
        return noop;
      },
      set(object, property, value) {
        object[property as string] = value;
        return true;
      },
    });
  }) as unknown as typeof HTMLCanvasElement.prototype.getContext;
  return () => {
    HTMLCanvasElement.prototype.getContext = previous;
  };
}

const budget: DataTable = parseDataText(
  "Month,Category,Amount\nJan,A,10\nJan,B,5\nFeb,A,20\nFeb,B,8\nMar,A,15\nMar,B,9",
);
const budgetSchema = inferSchema(budget);
const scatterTable: DataTable = parseDataText("X,Y,G\n1,2,A\n2,4,A\n3,9,B");
const scatterSchema = inferSchema(scatterTable);
const palette = buildChartPalette({});

function renderChart(table: DataTable, config: ChartConfig) {
  const model = buildChartModel(table, config, inferSchema(table));
  const { container } = render(
    <ChartCanvas
      model={model}
      config={config}
      palette={palette}
      onCanvasReady={noop}
    />,
  );
  return container.querySelector("canvas");
}

describe("ChartCanvas chart.js rendering", () => {
  let restore: (() => void) | null = null;
  afterEach(() => {
    restore?.();
    restore = null;
  });

  const categoryTypes: ChartType[] = [
    "bar",
    "line",
    "area",
    "pie",
    "doughnut",
  ];

  for (const type of categoryTypes) {
    it(`mounts a canvas for ${type}`, () => {
      restore = installCanvasContext();
      const config: ChartConfig = {
        ...defaultChartConfig(budgetSchema),
        type,
        xColumn: "Month",
        yColumns: ["Amount"],
        seriesColumn: type === "pie" || type === "doughnut" ? "" : "Category",
        aggregation: "sum",
      };
      expect(renderChart(budget, config)).toBeTruthy();
    });
  }

  it("mounts a canvas for scatter with grouped series", () => {
    restore = installCanvasContext();
    const config: ChartConfig = {
      ...defaultChartConfig(scatterSchema),
      type: "scatter",
      xColumn: "X",
      yColumns: ["Y"],
      seriesColumn: "G",
    };
    expect(renderChart(scatterTable, config)).toBeTruthy();
  });
});
