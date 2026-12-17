import { describe, expect, it } from "vitest";

import {
  buildChartModel,
  defaultChartConfig,
  reconcileChartConfig,
} from "../lib/data-studio/chart-data";
import {
  compareColumnValues,
  inferColumnType,
  inferSchema,
  isDateLike,
  parseDateValue,
} from "../lib/data-studio/infer";
import {
  DataParseError,
  decodeTextBytes,
  detectDelimiter,
  parseDataText,
  parseDelimited,
  parseJsonText,
} from "../lib/data-studio/parse";
import {
  buildChartPalette,
  parseCssColor,
  withAlpha,
} from "../lib/data-studio/palette";
import { toCsv } from "../lib/data-studio/serialize";
import {
  computeAllNumericStats,
  computeNumericStats,
  formatNumber,
  toNumber,
} from "../lib/data-studio/stats";
import type { ChartConfig, DataTable } from "../lib/data-studio/types";

function chartConfig(overrides: Partial<ChartConfig> = {}): ChartConfig {
  return {
    type: "bar",
    xColumn: "X",
    yColumns: ["Y"],
    seriesColumn: "",
    aggregation: "none",
    sort: "source",
    limit: null,
    title: "",
    xLabel: "",
    yLabel: "",
    showLegend: true,
    ...overrides,
  };
}

describe("delimited parsing", () => {
  it("keeps quoted commas, newlines, escaped quotes, CRLF, and BOM", () => {
    const csv =
      '\uFEFFname,note,value\r\nAda,"hello, world",10\r\n\r\nGrace,"line one\nline two",20\r\n"O""Neil","",30\r\n';
    const table = parseDataText(csv);
    expect(table.columns).toEqual(["name", "note", "value"]);
    expect(table.rows).toEqual([
      ["Ada", "hello, world", "10"],
      ["Grace", "line one\nline two", "20"],
      ['O"Neil', "", "30"],
    ]);
  });

  it("detects tabs, semicolons, and pipes without being fooled by quoted commas", () => {
    expect(detectDelimiter("a,b\n1,2")).toBe(",");
    expect(detectDelimiter("a\tb\n1\t2")).toBe("\t");
    expect(detectDelimiter("a;b\n1;2")).toBe(";");
    expect(detectDelimiter("a|b\n1|2")).toBe("|");
    expect(
      parseDataText('Day\tNote\nMon\t"steps, 8000"\nTue\t"steps, 9000"').columns,
    ).toEqual(["Day", "Note"]);
  });

  it("accepts an explicit delimiter and pads short rows", () => {
    const table = parseDelimited("a|b|c\n1|2\n", "|");
    expect(table.columns).toEqual(["a", "b", "c"]);
    expect(table.rows).toEqual([["1", "2", ""]]);
  });

  it("names blank and duplicate headers deterministically", () => {
    const table = parseDelimited(",value,value,value_2\n1,2,3,4\n");
    expect(table.columns).toEqual([
      "Column 1",
      "value",
      "value_2",
      "value_2_2",
    ]);
  });

  it("reports helpful errors for ragged rows, header-only input, and open quotes", () => {
    expect(() => parseDataText("a,b\n1,2,3")).toThrow(DataParseError);
    expect(() => parseDataText("a,b\n1,2,3")).toThrow(/Row 2 has 3 values/);
    expect(() => parseDataText("a,b")).toThrow(/only a header row/i);
    expect(() => parseDataText('a,b\n1,"oops')).toThrow(/closing quote/i);
    expect(() => parseDataText("   \n  ")).toThrow(DataParseError);
  });
});

describe("uploaded file decoding", () => {
  it("decodes UTF-8 and UTF-16LE (Excel Unicode Text) bytes", () => {
    const utf8 = new TextEncoder().encode("a\tb\n1\t2\n");
    expect(parseDataText(decodeTextBytes(utf8))).toEqual({
      columns: ["a", "b"],
      rows: [["1", "2"]],
    });

    const utf16 = new Uint8Array(
      Buffer.from("\uFEFFa,b\r\n1,2\r\n", "utf16le"),
    );
    expect(decodeTextBytes(utf16)).toBe("a,b\r\n1,2\r\n");
    expect(parseDataText(decodeTextBytes(utf16))).toEqual({
      columns: ["a", "b"],
      rows: [["1", "2"]],
    });
  });
});

describe("JSON parsing", () => {
  it("reads an array of objects and unions keys in first-seen order", () => {
    const table = parseJsonText(
      JSON.stringify([
        { name: "Ada", score: 10, meta: { topic: "math" } },
        { name: "Grace", passed: true },
      ]),
    );
    expect(table.columns).toEqual(["name", "score", "meta", "passed"]);
    expect(table.rows).toEqual([
      ["Ada", "10", '{"topic":"math"}', ""],
      ["Grace", "", "", "true"],
    ]);
  });

  it("reads wrapper objects, arrays of arrays, single objects, and primitives", () => {
    expect(parseJsonText('{"rows":[{"a":1,"b":2}]}')).toEqual({
      columns: ["a", "b"],
      rows: [["1", "2"]],
    });
    expect(
      parseJsonText('[["Name","Value"],["Ada",3],["Grace",4]]').rows,
    ).toEqual([
      ["Ada", "3"],
      ["Grace", "4"],
    ]);
    expect(parseJsonText('{"name":"Ada","score":10}').rows).toEqual([
      ["Ada", "10"],
    ]);
    expect(parseJsonText("[1,2,3]")).toEqual({
      columns: ["value"],
      rows: [["1"], ["2"], ["3"]],
    });
  });

  it("explains invalid or empty JSON", () => {
    expect(() => parseDataText('[{"a":1,}]')).toThrow(/could not be parsed/i);
    expect(() => parseDataText("[]")).toThrow(/empty/i);
    expect(() => parseJsonText('{"rows":[]}')).toThrow(/empty/i);
    expect(() => parseJsonText('{"a":1,"b":2,"c":3}')).not.toThrow();
  });
});

describe("type inference", () => {
  it("infers number, date, and string with tolerance for dirty cells", () => {
    expect(inferColumnType(["1", "2.5", "", "-3", "1,200"])).toBe("number");
    expect(
      inferColumnType(["1", "2", "3", "4", "5", "6", "7", "8", "9", "N/A"]),
    ).toBe("number");
    expect(inferColumnType(["2026-01-05", "2026-01-06", "n/a", "2026-01-07"])).toBe(
      "date",
    );
    expect(inferColumnType(["Apple", "Pear", "Plum"])).toBe("string");
    expect(inferColumnType(["", "", ""])).toBe("string");
    expect(inferColumnType(["1", "2", "three", "four"])).toBe("string");
  });

  it("validates calendar dates and rejects rollover dates", () => {
    expect(isDateLike("2026-02-28")).toBe(true);
    expect(isDateLike("2026-02-30")).toBe(false);
    expect(isDateLike("2026-13-01")).toBe(false);
    expect(isDateLike("5 Jan 2026")).toBe(true);
    expect(isDateLike("1/5/2026")).toBe(true);
    expect(isDateLike("2026-01-05 14:30")).toBe(true);
    expect(parseDateValue("2026-01-05")).toBe(Date.UTC(2026, 0, 5));
  });

  it("schema marks the numeric columns statistics and charts can use", () => {
    const table: DataTable = {
      columns: ["Day", "Steps", "Dist"],
      rows: [
        ["Mon", "100", "1.5"],
        ["Tue", "200", "2.5"],
      ],
    };
    expect(inferSchema(table).map((column) => column.type)).toEqual([
      "string",
      "number",
      "number",
    ]);
    expect(computeAllNumericStats(table, inferSchema(table))).toHaveLength(2);
  });

  it("sorts numbers numerically, dates chronologically, and text naturally", () => {
    expect(compareColumnValues("Item 2", "Item 10", "string")).toBeLessThan(0);
    expect(compareColumnValues("9", "10", "number")).toBeLessThan(0);
    expect(
      compareColumnValues("2026-01-02", "2026-01-10", "date"),
    ).toBeLessThan(0);
    expect(compareColumnValues("", "5", "number")).toBeGreaterThan(0);
  });
});

describe("local statistics", () => {
  it("parses strict numeric cells only", () => {
    expect(toNumber(" 42 ")).toBe(42);
    expect(toNumber("-3.5e2")).toBe(-350);
    expect(toNumber("1,234.5")).toBe(1234.5);
    expect(toNumber("")).toBeNull();
    expect(toNumber("12%")).toBeNull();
    expect(toNumber("$12")).toBeNull();
    expect(toNumber("NaN")).toBeNull();
  });

  it("computes count, missing, min, max, mean, and median", () => {
    const table: DataTable = {
      columns: ["v"],
      rows: [["10"], [""], ["20"], ["oops"], ["5"]],
    };
    const stats = computeNumericStats(table, 0);
    expect(stats.count).toBe(3);
    expect(stats.missing).toBe(2);
    expect(stats.invalid).toBe(1);
    expect(stats.min).toBe(5);
    expect(stats.max).toBe(20);
    expect(stats.mean).toBeCloseTo(35 / 3);
    expect(stats.median).toBe(10);

    const even: DataTable = {
      columns: ["v"],
      rows: [["1"], ["2"], ["3"], ["4"]],
    };
    expect(computeNumericStats(even, 0).median).toBe(2.5);
  });

  it("handles an all-missing column without NaN", () => {
    const table: DataTable = { columns: ["v"], rows: [[""], ["n/a"]] };
    const stats = computeNumericStats(table, 0);
    expect(stats).toMatchObject({
      count: 0,
      missing: 2,
      invalid: 1,
      min: null,
      max: null,
      mean: null,
      median: null,
      sum: null,
    });
    expect(formatNumber(stats.mean)).toBe("—");
    expect(formatNumber(4.5)).toBe("4.5");
  });
});

describe("CSV export", () => {
  it("quotes cells with commas, quotes, or newlines and round-trips", () => {
    const table: DataTable = {
      columns: ["name", "note"],
      rows: [
        ["Ada", "hello, world"],
        ['O"Neil', "line one\nline two"],
        ["Grace", ""],
      ],
    };
    const csv = toCsv(table);
    expect(csv).toContain('"hello, world"');
    expect(csv).toContain('"O""Neil"');
    expect(csv).toContain('"line one\nline two"');
    expect(parseDelimited(csv)).toEqual(table);
  });
});

describe("chart model", () => {
  const budget: DataTable = {
    columns: ["Month", "Category", "Amount"],
    rows: [
      ["Jan", "Housing", "950"],
      ["Jan", "Food", "320"],
      ["Jan", "Transport", "85"],
      ["Feb", "Housing", "950"],
      ["Feb", "Food", "288"],
      ["Feb", "Transport", "92"],
      ["Mar", "Housing", "950"],
      ["Mar", "Food", "341"],
      ["Mar", "Transport", "78"],
    ],
  };

  it("groups by series, sums values, and sorts labels", () => {
    const model = buildChartModel(
      budget,
      chartConfig({
        xColumn: "Month",
        yColumns: ["Amount"],
        seriesColumn: "Category",
        aggregation: "sum",
        sort: "x-desc",
        limit: 2,
      }),
    );
    expect(model.kind).toBe("category");
    if (model.kind !== "category") return;
    expect(model.labels).toEqual(["Mar", "Jan"]);
    expect(model.datasets.map((dataset) => dataset.label)).toEqual([
      "Housing",
      "Food",
      "Transport",
    ]);
    expect(model.datasets[0].data).toEqual([950, 950]);
    expect(model.datasets[1].data).toEqual([341, 320]);
    expect(model.datasets[2].data).toEqual([78, 85]);
  });

  it("aggregates duplicates with avg and reports non-numeric Y gaps", () => {
    const table: DataTable = {
      columns: ["X", "Team", "Score"],
      rows: [
        ["Mon", "A", "10"],
        ["Mon", "A", "20"],
        ["Mon", "B", "5"],
        ["Tue", "A", ""],
        ["Tue", "B", "oops"],
      ],
    };
    const model = buildChartModel(
      table,
      chartConfig({
        xColumn: "X",
        yColumns: ["Score"],
        seriesColumn: "Team",
        aggregation: "avg",
      }),
    );
    if (model.kind !== "category") throw new Error("expected category model");
    expect(model.labels).toEqual(["Mon", "Tue"]);
    expect(model.datasets[0]).toMatchObject({ label: "A", data: [15, null] });
    expect(model.datasets[1]).toMatchObject({ label: "B", data: [5, null] });
    expect(model.warnings.some((warning) => /left out/.test(warning))).toBe(true);
  });

  it("plots rows directly when aggregation is off and no series is chosen", () => {
    const table: DataTable = {
      columns: ["X", "Y"],
      rows: [
        ["a", "2"],
        ["b", "10"],
        ["c", "bad"],
        ["d", "5"],
      ],
    };
    const model = buildChartModel(
      table,
      chartConfig({ sort: "y-desc", limit: 2 }),
    );
    if (model.kind !== "category") throw new Error("expected category model");
    expect(model.labels).toEqual(["b", "d"]);
    expect(model.datasets[0].data).toEqual([10, 5]);
    expect(model.warnings.some((warning) => /gap/.test(warning))).toBe(true);
  });

  it("uses only the first Y column for pie and doughnut charts", () => {
    const table: DataTable = {
      columns: ["Item", "A", "B"],
      rows: [
        ["One", "1", "4"],
        ["Two", "2", "5"],
      ],
    };
    const model = buildChartModel(
      table,
      chartConfig({ type: "pie", xColumn: "Item", yColumns: ["A", "B"] }),
    );
    if (model.kind !== "category") throw new Error("expected category model");
    expect(model.datasets).toHaveLength(1);
    expect(model.datasets[0].label).toBe("A");
    expect(model.warnings.some((warning) => /one value column/i.test(warning))).toBe(
      true,
    );
  });

  it("filters scatter points, groups series, and skips invalid rows", () => {
    const table: DataTable = {
      columns: ["X", "Y", "Group"],
      rows: [
        ["1", "2", "A"],
        ["2", "4", "A"],
        ["bad", "5", "A"],
        ["3", "9", "B"],
        ["4", "", "B"],
      ],
    };
    const model = buildChartModel(
      table,
      chartConfig({
        type: "scatter",
        xColumn: "X",
        yColumns: ["Y"],
        seriesColumn: "Group",
        sort: "x-asc",
      }),
    );
    expect(model.kind).toBe("xy");
    if (model.kind !== "xy") return;
    expect(model.datasets).toEqual([
      { label: "A", data: [{ x: 1, y: 2 }, { x: 2, y: 4 }] },
      { label: "B", data: [{ x: 3, y: 9 }] },
    ]);
    expect(model.warnings.some((warning) => /2 rows were skipped/.test(warning))).toBe(
      true,
    );
  });

  it("returns a clear empty model when selections are missing", () => {
    const empty = buildChartModel(budget, chartConfig({ xColumn: "", yColumns: [] }));
    expect(empty.datasets).toEqual([]);
    expect(empty.warnings[0]).toMatch(/X axis/);
    const noRows = buildChartModel(
      { columns: ["X", "Y"], rows: [] },
      chartConfig(),
    );
    expect(noRows.warnings[0]).toMatch(/no rows/i);
  });
});

describe("chart config defaults and reconciliation", () => {
  const schema = inferSchema({
    columns: ["Day", "Steps", "Distance"],
    rows: [
      ["Mon", "100", "1.5"],
      ["Tue", "200", "2.5"],
    ],
  });

  it("picks a text/date X and the first numeric Y", () => {
    expect(defaultChartConfig(schema)).toMatchObject({
      type: "bar",
      xColumn: "Day",
      yColumns: ["Steps"],
      aggregation: "none",
      sort: "source",
      limit: null,
    });
  });

  it("drops selections that stopped being numeric and clears invalid series", () => {
    const next = reconcileChartConfig(
      chartConfig({
        xColumn: "Day",
        yColumns: ["Steps", "Distance", "Missing"],
        seriesColumn: "Day",
        aggregation: "sum",
        limit: 2000,
      }),
      schema,
    );
    expect(next.yColumns).toEqual(["Steps", "Distance"]);
    expect(next.seriesColumn).toBe("");
    expect(next.limit).toBe(500);

    const pie = reconcileChartConfig(
      chartConfig({
        xColumn: "Day",
        yColumns: ["Steps"],
        seriesColumn: "Day",
        type: "pie",
      }),
      schema,
    );
    expect(pie.seriesColumn).toBe("");

    const scatter = reconcileChartConfig(
      chartConfig({
        type: "scatter",
        xColumn: "Day",
        yColumns: ["Steps", "Distance"],
        seriesColumn: "Distance",
      }),
      schema,
    );
    expect(scatter.xColumn).toBe("Steps");
    expect(scatter.yColumns).toEqual(["Distance"]);
    expect(scatter.seriesColumn).toBe("");
  });
});

describe("theme palette", () => {
  it("parses hex and rgb(a) tokens and multiplies alpha", () => {
    expect(parseCssColor("#b0501e")).toEqual({ r: 176, g: 80, b: 30, a: 1 });
    expect(parseCssColor("rgba(255, 255, 255, 0.12)")).toEqual({
      r: 255,
      g: 255,
      b: 255,
      a: 0.12,
    });
    expect(withAlpha("#b0501e", 0.5)).toBe("rgba(176, 80, 30, 0.5)");
  });

  it("derives a categorical palette and surface from light and dark tokens", () => {
    const light = buildChartPalette({
      "--background": "#fdfcf9",
      "--foreground": "#1c1816",
      "--card": "#ffffff",
      "--popover": "#ffffff",
      "--muted-foreground": "#6d645a",
      "--border": "#e6decc",
      "--primary": "#b0501e",
    });
    expect(light.isDark).toBe(false);
    expect(light.colors).toHaveLength(8);
    expect(light.colors[0]).toBe("rgb(176, 80, 30)");
    expect(light.text).toBe("#1c1816");
    expect(light.surface).toBe("#fdfcf9");
    expect(light.grid).toBe("rgba(230, 222, 204, 0.7)");

    const dark = buildChartPalette({
      "--background": "#1a1918",
      "--foreground": "#e8e4de",
      "--card": "#242220",
      "--popover": "#242220",
      "--muted-foreground": "#9b9590",
      "--border": "#3a3634",
      "--primary": "#d4734b",
    });
    expect(dark.isDark).toBe(true);
    expect(dark.colors[0]).toBe("rgb(212, 115, 75)");
    expect(new Set(dark.colors).size).toBe(8);
    expect(dark.colors).not.toEqual(light.colors);

    const glass = buildChartPalette({
      "--background": "#0e0d1a",
      "--foreground": "#ffffff",
      "--card": "rgba(255, 255, 255, 0.06)",
      "--popover": "rgba(255, 255, 255, 0.06)",
      "--muted-foreground": "rgba(255, 255, 255, 0.65)",
      "--border": "rgba(255, 255, 255, 0.12)",
      "--primary": "#a855f7",
    });
    expect(glass.surface).toBe("#0e0d1a");
    expect(glass.isDark).toBe(true);
  });
});
