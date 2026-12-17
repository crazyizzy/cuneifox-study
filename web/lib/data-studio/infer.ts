import { toNumber } from "./stats";
import type { ColumnInfo, ColumnType, DataTable } from "./types";

const ISO_DATE_PATTERN =
  /^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T ](\d{1,2}):(\d{2})(?::(\d{2})(?:\.\d{1,3})?)?(?:Z|[+-]\d{2}:?\d{2})?)?$/;
const SLASH_DATE_PATTERN = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/;
const MONTH_NAME_DATE_PATTERN =
  /^(?:\d{1,2}[-/][A-Za-z]{3,9}[-/]\d{4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})$/;

/** Inference tolerates dirty cells ("N/A", blanks) so one bad entry does not
 *  turn a numeric or date column into text. Values that fail the parse later
 *  become gaps. */
const TYPE_CONFIDENCE = 0.75;

function validCalendarDate(year: number, month: number, day: number): boolean {
  if (month < 1 || month > 12 || day < 1 || day > 31) return false;
  const date = new Date(Date.UTC(year, month - 1, day));
  return (
    date.getUTCFullYear() === year &&
    date.getUTCMonth() === month - 1 &&
    date.getUTCDate() === day
  );
}

/**
 * Recognises the date shapes a pasted sheet usually carries: ISO dates and
 * datetimes, M/D/YYYY, D-Mon-YYYY, "5 Jan 2026", and "Jan 5, 2026". Calendar
 * rollover (Feb 30) is rejected.
 */
export function isDateLike(raw: string): boolean {
  const value = raw.trim();
  if (!value) return false;

  const iso = ISO_DATE_PATTERN.exec(value);
  if (iso) {
    const [, year, month, day, hour, minute, second] = iso;
    if (!validCalendarDate(Number(year), Number(month), Number(day))) return false;
    if (hour !== undefined) {
      const h = Number(hour);
      const m = Number(minute);
      const s = second === undefined ? 0 : Number(second);
      if (h > 23 || m > 59 || s > 59) return false;
    }
    return true;
  }

  const slash = SLASH_DATE_PATTERN.exec(value);
  if (slash) {
    // Sheets read M/D/YYYY; the order is only checked for plausibility.
    return validCalendarDate(Number(slash[3]), Number(slash[1]), Number(slash[2]));
  }

  if (MONTH_NAME_DATE_PATTERN.test(value)) {
    return !Number.isNaN(Date.parse(value));
  }

  return false;
}

/** Epoch milliseconds for a recognised date, or null. Kept separate from the
 *  display label so chart labels never shift across time zones. */
export function parseDateValue(raw: string): number | null {
  if (!isDateLike(raw)) return null;
  const value = raw.trim();
  const iso = ISO_DATE_PATTERN.exec(value);
  if (iso) {
    const [, year, month, day] = iso;
    return Date.UTC(Number(year), Number(month) - 1, Number(day));
  }
  const slash = SLASH_DATE_PATTERN.exec(value);
  if (slash) {
    return Date.UTC(Number(slash[3]), Number(slash[1]) - 1, Number(slash[2]));
  }
  const parsed = Date.parse(value);
  return Number.isNaN(parsed) ? null : parsed;
}

export function inferColumnType(values: string[]): ColumnType {
  let nonEmpty = 0;
  let numeric = 0;
  let dates = 0;

  for (const raw of values) {
    const value = raw.trim();
    if (!value) continue;
    nonEmpty += 1;
    if (toNumber(value) !== null) {
      numeric += 1;
    } else if (isDateLike(value)) {
      dates += 1;
    }
  }

  if (nonEmpty === 0) return "string";
  if (numeric / nonEmpty >= TYPE_CONFIDENCE) return "number";
  if (dates / nonEmpty >= TYPE_CONFIDENCE) return "date";
  return "string";
}

export function inferSchema(table: DataTable): ColumnInfo[] {
  return table.columns.map((name, index) => ({
    name,
    index,
    type: inferColumnType(table.rows.map((row) => row[index] ?? "")),
  }));
}

const COLLATOR = new Intl.Collator("en", { numeric: true, sensitivity: "base" });

/**
 * Order two raw cell values for the X axis. Numbers sort numerically, dates
 * chronologically, and text naturally (so "Item 2" precedes "Item 10").
 * Empty cells sort last in ascending order.
 */
export function compareColumnValues(
  a: string,
  b: string,
  type: ColumnType,
): number {
  const left = a.trim();
  const right = b.trim();
  if (!left || !right) {
    if (!left && !right) return 0;
    return left ? -1 : 1;
  }

  if (type === "number") {
    const leftNumber = toNumber(left);
    const rightNumber = toNumber(right);
    if (leftNumber !== null && rightNumber !== null) {
      return leftNumber - rightNumber;
    }
  } else if (type === "date") {
    const leftDate = parseDateValue(left);
    const rightDate = parseDateValue(right);
    if (leftDate !== null && rightDate !== null) {
      return leftDate - rightDate;
    }
  }

  return COLLATOR.compare(left, right);
}
