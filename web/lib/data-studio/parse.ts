import type { DataTable } from "./types";

/** Hard limits keep a giant paste from freezing the tab. */
export const MAX_DATA_ROWS = 20_000;
export const MAX_INPUT_BYTES = 2 * 1024 * 1024;

/** Decode uploaded file bytes. UTF-8 is the default; UTF-16 (what Excel's
 *  "Unicode Text" export writes) is detected by its BOM so TSV uploads from
 *  spreadsheets do not arrive as garbled text. */
export function decodeTextBytes(input: ArrayBuffer | Uint8Array): string {
  const bytes = input instanceof Uint8Array ? input : new Uint8Array(input);
  if (bytes.length >= 2) {
    if (bytes[0] === 0xff && bytes[1] === 0xfe) {
      return new TextDecoder("utf-16le").decode(bytes.subarray(2));
    }
    if (bytes[0] === 0xfe && bytes[1] === 0xff) {
      return new TextDecoder("utf-16be").decode(bytes.subarray(2));
    }
  }
  return new TextDecoder("utf-8").decode(bytes);
}

export class DataParseError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "DataParseError";
  }
}

const DELIMITER_CANDIDATES = [",", "\t", ";", "|"] as const;

function countOutsideQuotes(line: string, delimiter: string): number {
  let count = 0;
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    if (char === '"') {
      if (inQuotes && line[i + 1] === '"') {
        i += 1;
        continue;
      }
      inQuotes = !inQuotes;
    } else if (!inQuotes && char === delimiter) {
      count += 1;
    }
  }
  return count;
}

/**
 * Guess the separator from the first rows. A candidate wins by how many rows
 * agree on a column count, so a TSV full of prose commas still picks tabs and
 * a quoted CSV comma is ignored.
 */
export function detectDelimiter(text: string): string {
  const lines = text
    .replace(/^\uFEFF/, "")
    .split(/\r\n|\n|\r/)
    .filter((line) => line.trim() !== "")
    .slice(0, 30);

  let best = ",";
  let bestScore = 0;

  for (const delimiter of DELIMITER_CANDIDATES) {
    const counts = lines
      .map((line) => countOutsideQuotes(line, delimiter))
      .filter((count) => count > 0);
    if (counts.length === 0) continue;

    const frequencies = new Map<number, number>();
    for (const count of counts) {
      frequencies.set(count, (frequencies.get(count) ?? 0) + 1);
    }
    let modeCount = 0;
    let modeFrequency = 0;
    for (const [count, frequency] of frequencies) {
      if (
        frequency > modeFrequency ||
        (frequency === modeFrequency && count > modeCount)
      ) {
        modeCount = count;
        modeFrequency = frequency;
      }
    }
    const score = modeFrequency * 1000 + Math.min(modeCount, 50);
    if (score > bestScore) {
      bestScore = score;
      best = delimiter;
    }
  }

  return best;
}

function normalizeHeaders(raw: string[]): string[] {
  const used = new Set<string>();
  return raw.map((cell, index) => {
    const base = cell.trim() || `Column ${index + 1}`;
    let name = base;
    let suffix = 2;
    while (used.has(name)) {
      name = `${base}_${suffix}`;
      suffix += 1;
    }
    used.add(name);
    return name;
  });
}

/** State-machine CSV reader: quoted delimiters, doubled quotes, and quoted
 *  newlines are all kept inside the field. Unknown characters are preserved. */
function readDelimitedRows(text: string, delimiter: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let inQuotes = false;
  let index = 0;

  const endField = () => {
    row.push(field.trim());
    field = "";
  };
  const endRow = () => {
    endField();
    rows.push(row);
    row = [];
  };

  while (index < text.length) {
    const char = text[index];

    if (inQuotes) {
      if (char === '"') {
        if (text[index + 1] === '"') {
          field += '"';
          index += 2;
          continue;
        }
        inQuotes = false;
        index += 1;
        continue;
      }
      field += char;
      index += 1;
      continue;
    }

    if (char === '"' && field.trim() === "") {
      field = "";
      inQuotes = true;
      index += 1;
      continue;
    }

    if (char === delimiter) {
      endField();
      index += 1;
      continue;
    }

    if (char === "\r" || char === "\n") {
      if (char === "\r" && text[index + 1] === "\n") index += 1;
      endRow();
      index += 1;
      continue;
    }

    field += char;
    index += 1;
  }

  if (inQuotes) {
    throw new DataParseError(
      'A quoted value is missing its closing quote. Check for an unmatched " character.',
    );
  }
  if (field.length > 0 || row.length > 0) endRow();

  return rows;
}

function tableFromMatrix(
  matrix: string[][],
  kind: "csv" | "json-array",
): DataTable {
  const rows = matrix.filter((row) => row.some((cell) => cell.trim() !== ""));
  if (rows.length === 0) {
    throw new DataParseError(
      "No rows were found. Paste data with a header row and at least one row below it.",
    );
  }

  const columns = normalizeHeaders(rows[0]);
  const dataRows = rows.slice(1);
  if (dataRows.length === 0) {
    throw new DataParseError(
      "Only a header row was found. The first row names the columns, so add at least one data row below it.",
    );
  }
  if (dataRows.length > MAX_DATA_ROWS) {
    throw new DataParseError(
      `This input has ${dataRows.length.toLocaleString("en-US")} rows. Data Studio supports up to ${MAX_DATA_ROWS.toLocaleString("en-US")} rows at a time.`,
    );
  }

  const normalized = dataRows.map((row, rowIndex) => {
    if (row.length > columns.length) {
      const hint =
        kind === "csv"
          ? "Check the delimiter (comma, tab, semicolon, or pipe) or quote values that contain it."
          : "Every row needs the same number of values as the header row.";
      throw new DataParseError(
        `Row ${rowIndex + 2} has ${row.length} values but the header has ${columns.length} columns. ${hint}`,
      );
    }
    if (row.length === columns.length) return row;
    return [...row, ...Array<string>(columns.length - row.length).fill("")];
  });

  return { columns, rows: normalized };
}

/** Parse comma/tab/semicolon/pipe separated text. Pass a delimiter to skip
 *  detection; otherwise it is inferred. */
export function parseDelimited(text: string, delimiter?: string): DataTable {
  const source = text.replace(/^\uFEFF/, "");
  if (!source.trim()) {
    throw new DataParseError(
      "Nothing to parse yet. Paste some data or upload a CSV/TSV file.",
    );
  }
  const separator = delimiter ?? detectDelimiter(source);
  return tableFromMatrix(readDelimitedRows(source, separator), "csv");
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function jsonCell(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  try {
    return JSON.stringify(value) ?? "";
  } catch {
    return String(value);
  }
}

function tableFromObjects(items: Record<string, unknown>[]): DataTable {
  const keys: string[] = [];
  const seen = new Set<string>();
  for (const item of items) {
    for (const key of Object.keys(item)) {
      if (!seen.has(key)) {
        seen.add(key);
        keys.push(key);
      }
    }
  }
  if (keys.length === 0) {
    throw new DataParseError(
      "The JSON objects have no keys to use as columns.",
    );
  }
  if (items.length > MAX_DATA_ROWS) {
    throw new DataParseError(
      `This input has ${items.length.toLocaleString("en-US")} rows. Data Studio supports up to ${MAX_DATA_ROWS.toLocaleString("en-US")} rows at a time.`,
    );
  }
  return {
    columns: normalizeHeaders(keys),
    rows: items.map((item) => keys.map((key) => jsonCell(item[key]))),
  };
}

function tableFromJsonArray(value: unknown[]): DataTable {
  if (value.length === 0) {
    throw new DataParseError(
      "The JSON array is empty. Add at least one object or row.",
    );
  }

  if (value.every(isPlainObject)) {
    return tableFromObjects(value as Record<string, unknown>[]);
  }
  if (value.every(Array.isArray)) {
    return tableFromMatrix(
      (value as unknown[][]).map((row) => row.map(jsonCell)),
      "json-array",
    );
  }
  const primitive = (item: unknown) =>
    item === null ||
    typeof item === "string" ||
    typeof item === "number" ||
    typeof item === "boolean";
  if (value.every(primitive)) {
    if (value.length > MAX_DATA_ROWS) {
      throw new DataParseError(
        `This input has ${value.length.toLocaleString("en-US")} rows. Data Studio supports up to ${MAX_DATA_ROWS.toLocaleString("en-US")} rows at a time.`,
      );
    }
    return { columns: ["value"], rows: value.map((item) => [jsonCell(item)]) };
  }

  throw new DataParseError(
    "This JSON array mixes objects, arrays, and single values. Use one consistent shape, such as an array of objects.",
  );
}

const PREFERRED_ARRAY_KEYS = ["rows", "data", "items", "records", "results"];

function tableFromJsonObject(value: Record<string, unknown>): DataTable {
  const keys = Object.keys(value);
  if (keys.length === 0) {
    throw new DataParseError("The JSON object is empty.");
  }

  const arrayKeys = keys.filter((key) => Array.isArray(value[key]));
  if (arrayKeys.length > 0) {
    const preferred = PREFERRED_ARRAY_KEYS.find((key) =>
      arrayKeys.includes(key),
    );
    const chosen =
      preferred ?? (arrayKeys.length === 1 ? arrayKeys[0] : undefined);
    if (!chosen) {
      throw new DataParseError(
        `This JSON object holds several arrays (${arrayKeys.join(", ")}). Use one array of rows, or paste the row array directly.`,
      );
    }
    const nested = value[chosen] as unknown[];
    if (nested.length === 0) {
      throw new DataParseError(`The JSON array "${chosen}" is empty.`);
    }
    const primitive = (item: unknown) =>
      item === null ||
      typeof item === "string" ||
      typeof item === "number" ||
      typeof item === "boolean";
    if (nested.every(primitive)) {
      return {
        columns: normalizeHeaders([chosen]),
        rows: nested.map((item) => [jsonCell(item)]),
      };
    }
    return tableFromJsonArray(nested);
  }

  return tableFromObjects([value]);
}

/** Parse JSON shaped as an array of objects, an array of arrays, a single
 *  object (one row), or an object wrapping rows under rows/data/items/etc. */
export function parseJsonText(text: string): DataTable {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text.replace(/^\uFEFF/, ""));
  } catch (error) {
    const detail = error instanceof Error ? `: ${error.message}` : ".";
    throw new DataParseError(
      `This looks like JSON, but it could not be parsed${detail} Check for trailing commas or unescaped quotes.`,
    );
  }

  if (Array.isArray(parsed)) return tableFromJsonArray(parsed);
  if (isPlainObject(parsed)) return tableFromJsonObject(parsed);
  throw new DataParseError(
    "JSON input must be an array of objects, an array of rows, or an object of columns.",
  );
}

/**
 * Single entry point for pasted/uploaded text. Input starting with "[" or "{"
 * is treated as JSON (with a JSON-specific error if it fails); everything else
 * goes through the delimited parser with auto-detected separator.
 */
export function parseDataText(text: string): DataTable {
  const source = text.replace(/^\uFEFF/, "");
  const trimmed = source.trim();
  if (!trimmed) {
    throw new DataParseError(
      "Paste some data, upload a file, or choose a sample first.",
    );
  }
  if (trimmed.startsWith("[") || trimmed.startsWith("{")) {
    return parseJsonText(trimmed);
  }
  return parseDelimited(source);
}
