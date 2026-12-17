import type { DataTable } from "./types";

function escapeCsvCell(value: string): string {
  if (/[",\r\n]/.test(value)) return `"${value.replace(/"/g, '""')}"`;
  return value;
}

/** Serialize the current table as RFC-4180-style CSV (CRLF line endings).
 *  Header names and cells are quoted only when they need it. The download
 *  helper adds a UTF-8 BOM so spreadsheet apps read non-ASCII names correctly. */
export function toCsv(table: DataTable): string {
  const lines: string[] = [];
  lines.push(table.columns.map(escapeCsvCell).join(","));
  for (const row of table.rows) {
    lines.push(
      table.columns
        .map((_, columnIndex) => escapeCsvCell(row[columnIndex] ?? ""))
        .join(","),
    );
  }
  return `${lines.join("\r\n")}\r\n`;
}
