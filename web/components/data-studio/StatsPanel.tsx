"use client";

import type { NumericStats } from "@/lib/data-studio/stats";
import { formatNumber } from "@/lib/data-studio/stats";
import { CARD_CLASS, CARD_HEADER_CLASS, CARD_SUBTITLE_CLASS, CARD_TITLE_CLASS } from "./styles";

export interface StatsPanelProps {
  stats: NumericStats[];
  rowCount: number;
}

function StatCell({
  value,
  title,
}: {
  value: number | null;
  title?: string;
}) {
  return (
    <td
      title={title}
      className="whitespace-nowrap px-3 py-2 text-right tabular-nums text-[var(--foreground)]"
    >
      {formatNumber(value)}
    </td>
  );
}

export default function StatsPanel({ stats, rowCount }: StatsPanelProps) {
  const hasInvalid = stats.some((item) => item.invalid > 0);

  return (
    <section className={CARD_CLASS} aria-labelledby="data-studio-stats-title">
      <div className={CARD_HEADER_CLASS}>
        <div>
          <h2 id="data-studio-stats-title" className={CARD_TITLE_CLASS}>
            Summary statistics
          </h2>
          <p className={CARD_SUBTITLE_CLASS}>
            Computed locally from the current table for every numeric column.
          </p>
        </div>
        <span className="rounded-full border border-[var(--border)] bg-[var(--muted)]/40 px-2.5 py-1 text-[11px] font-medium text-[var(--muted-foreground)]">
          {stats.length} numeric column{stats.length === 1 ? "" : "s"} ·{" "}
          {rowCount.toLocaleString("en-US")} row{rowCount === 1 ? "" : "s"}
        </span>
      </div>

      <div className="px-5 py-4">
        {stats.length === 0 ? (
          <p className="text-[12.5px] leading-relaxed text-[var(--muted-foreground)]">
            No numeric columns were detected. Statistics appear for columns whose
            values are numbers (for example <span className="font-mono">45</span>{" "}
            or <span className="font-mono">3.14</span>). Edit cells in the table
            below and they update instantly.
          </p>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-[var(--border)]">
            <table className="w-full min-w-[620px] border-collapse text-left text-[12.5px]">
              <thead className="bg-[var(--muted)]/60 text-[11px] uppercase tracking-[0.05em] text-[var(--muted-foreground)]">
                <tr>
                  <th scope="col" className="px-3 py-2 font-medium">
                    Column
                  </th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">
                    Count
                  </th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">
                    Missing
                  </th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">
                    Min
                  </th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">
                    Max
                  </th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">
                    Mean
                  </th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">
                    Median
                  </th>
                </tr>
              </thead>
              <tbody>
                {stats.map((item) => (
                  <tr
                    key={item.column}
                    className="border-t border-[var(--border)]/70"
                  >
                    <th
                      scope="row"
                      className="px-3 py-2 font-medium text-[var(--foreground)]"
                    >
                      {item.column}
                    </th>
                    <td className="whitespace-nowrap px-3 py-2 text-right tabular-nums">
                      {item.count.toLocaleString("en-US")}
                    </td>
                    <StatCell
                      value={item.missing}
                      title={
                        item.invalid > 0
                          ? `Includes ${item.invalid} non-numeric value${item.invalid === 1 ? "" : "s"}`
                          : undefined
                      }
                    />
                    <StatCell value={item.min} />
                    <StatCell value={item.max} />
                    <StatCell value={item.mean} />
                    <StatCell value={item.median} />
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {hasInvalid ? (
          <p className="mt-2 text-[11px] leading-relaxed text-[var(--muted-foreground)]">
            Missing counts empty cells plus non-numeric text in numeric columns.
          </p>
        ) : null}
      </div>
    </section>
  );
}
