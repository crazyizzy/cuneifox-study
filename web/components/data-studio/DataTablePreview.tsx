"use client";

import { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Download,
  Plus,
  Trash2,
} from "lucide-react";
import type { ColumnInfo, ColumnType, DataTable } from "@/lib/data-studio/types";
import {
  buttonClass,
  CARD_CLASS,
  CARD_HEADER_CLASS,
  CARD_SUBTITLE_CLASS,
  CARD_TITLE_CLASS,
} from "./styles";

const PAGE_SIZE = 25;

const TYPE_LABELS: Record<ColumnType, string> = {
  number: "number",
  date: "date",
  string: "text",
};

export interface DataTablePreviewProps {
  table: DataTable;
  schema: ColumnInfo[];
  onCellChange: (rowIndex: number, columnIndex: number, value: string) => void;
  onAddRow: () => void;
  onDeleteRow: (rowIndex: number) => void;
  onExportCsv: () => void;
}

export default function DataTablePreview({
  table,
  schema,
  onCellChange,
  onAddRow,
  onDeleteRow,
  onExportCsv,
}: DataTablePreviewProps) {
  const [page, setPage] = useState(0);
  const pageCount = Math.max(1, Math.ceil(table.rows.length / PAGE_SIZE));
  const currentPage = Math.min(page, pageCount - 1);
  const start = currentPage * PAGE_SIZE;
  const end = Math.min(table.rows.length, start + PAGE_SIZE);
  const visibleRows = table.rows.slice(start, end);

  const handleAddRow = () => {
    onAddRow();
    // Jump to the page the new row lands on.
    setPage(Math.floor(table.rows.length / PAGE_SIZE));
  };

  return (
    <section className={CARD_CLASS} aria-labelledby="data-studio-preview-title">
      <div className={CARD_HEADER_CLASS}>
        <div>
          <h2 id="data-studio-preview-title" className={CARD_TITLE_CLASS}>
            Data preview
          </h2>
          <p className={CARD_SUBTITLE_CLASS}>
            Edit any cell — the chart and statistics update as you type. Blank
            cells are treated as missing values.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            className={buttonClass("secondary", "sm")}
            onClick={handleAddRow}
          >
            <Plus size={13} />
            Add row
          </button>
          <button
            type="button"
            className={buttonClass("secondary", "sm")}
            onClick={onExportCsv}
          >
            <Download size={13} />
            Export CSV
          </button>
        </div>
      </div>

      <div className="px-5 py-4">
        {table.rows.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[var(--border)] px-4 py-8 text-center text-[12.5px] text-[var(--muted-foreground)]">
            No rows left. Use <span className="font-medium">Add row</span> or
            load another dataset.
          </div>
        ) : (
          <div className="max-h-[440px] overflow-auto rounded-xl border border-[var(--border)]">
            <table className="min-w-full border-separate border-spacing-0 text-left text-[12.5px]">
              <thead>
                <tr>
                  <th
                    scope="col"
                    className="sticky top-0 z-10 border-b border-[var(--border)] bg-[var(--muted)] px-2 py-2 text-[10.5px] font-medium uppercase tracking-[0.05em] text-[var(--muted-foreground)]"
                  >
                    #
                  </th>
                  {table.columns.map((column, columnIndex) => (
                    <th
                      key={column}
                      scope="col"
                      className="sticky top-0 z-10 whitespace-nowrap border-b border-[var(--border)] bg-[var(--muted)] px-3 py-2 font-medium text-[var(--foreground)]"
                    >
                      <span className="inline-flex items-center gap-1.5">
                        <span>{column}</span>
                        <span
                          title={`Inferred type: ${TYPE_LABELS[schema[columnIndex]?.type ?? "string"]}`}
                          className="rounded bg-[var(--card)] px-1.5 py-0.5 text-[9.5px] font-medium uppercase tracking-[0.04em] text-[var(--muted-foreground)]"
                        >
                          {TYPE_LABELS[schema[columnIndex]?.type ?? "string"]}
                        </span>
                      </span>
                    </th>
                  ))}
                  <th
                    scope="col"
                    className="sticky top-0 z-10 border-b border-[var(--border)] bg-[var(--muted)] px-2 py-2 text-[10.5px] font-medium uppercase tracking-[0.05em] text-[var(--muted-foreground)]"
                  >
                    <span className="sr-only">Row actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {visibleRows.map((row, position) => {
                  const rowIndex = start + position;
                  const rowNumber = rowIndex + 1;
                  return (
                    <tr key={rowIndex} className="group">
                      <td className="border-b border-[var(--border)]/60 px-2 py-1.5 text-[11px] tabular-nums text-[var(--muted-foreground)]">
                        {rowNumber}
                      </td>
                      {table.columns.map((column, columnIndex) => (
                        <td
                          key={column}
                          className="border-b border-[var(--border)]/60 p-0"
                        >
                          <input
                            type="text"
                            value={row[columnIndex] ?? ""}
                            onChange={(event) =>
                              onCellChange(
                                rowIndex,
                                columnIndex,
                                event.target.value,
                              )
                            }
                            aria-label={`${column}, row ${rowNumber}`}
                            spellCheck={false}
                            className="w-full min-w-[120px] border-0 bg-transparent px-3 py-1.5 text-[12.5px] text-[var(--foreground)] outline-none focus:bg-[var(--background)] focus:ring-1 focus:ring-inset focus:ring-[var(--primary)]"
                          />
                        </td>
                      ))}
                      <td className="border-b border-[var(--border)]/60 px-2 py-1.5 text-right">
                        <button
                          type="button"
                          onClick={() => onDeleteRow(rowIndex)}
                          aria-label={`Delete row ${rowNumber}`}
                          title="Delete row"
                          className="inline-flex h-6 w-6 items-center justify-center rounded-md text-[var(--muted-foreground)] transition-colors hover:bg-[var(--destructive)]/10 hover:text-[var(--destructive)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)]"
                        >
                          <Trash2 size={13} />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <p className="text-[11.5px] text-[var(--muted-foreground)]">
            {table.rows.length === 0
              ? "No rows."
              : `Showing rows ${start + 1}–${end} of ${table.rows.length.toLocaleString("en-US")}`}
            {pageCount > 1
              ? ` · Page ${currentPage + 1} of ${pageCount}`
              : ""}
          </p>
          {pageCount > 1 ? (
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                className={buttonClass("secondary", "sm")}
                onClick={() => setPage(currentPage - 1)}
                disabled={currentPage === 0}
                aria-label="Previous page"
              >
                <ChevronLeft size={14} />
                Previous
              </button>
              <button
                type="button"
                className={buttonClass("secondary", "sm")}
                onClick={() => setPage(currentPage + 1)}
                disabled={currentPage >= pageCount - 1}
                aria-label="Next page"
              >
                Next
                <ChevronRight size={14} />
              </button>
            </div>
          ) : null}
        </div>
      </div>
    </section>
  );
}
