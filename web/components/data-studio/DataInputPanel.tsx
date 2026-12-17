"use client";

import { useRef, type ChangeEvent } from "react";
import {
  AlertCircle,
  ChevronDown,
  ChevronUp,
  Database,
  FileSpreadsheet,
  FileUp,
  GraduationCap,
  Loader2,
  Play,
  Trash2,
} from "lucide-react";
import type { DataSample } from "@/lib/data-studio/types";
import {
  buttonClass,
  CARD_CLASS,
  CARD_HEADER_CLASS,
  CARD_SUBTITLE_CLASS,
  CARD_TITLE_CLASS,
  FIELD_HINT_CLASS,
} from "./styles";

export interface DataInputPanelProps {
  open: boolean;
  text: string;
  error: string | null;
  samples: DataSample[];
  quizLoading: boolean;
  summary: { rows: number; columns: number; source: string } | null;
  onTextChange: (value: string) => void;
  onApply: () => void;
  onFileSelected: (file: File) => void;
  onSampleClick: (sample: DataSample) => void;
  onQuizClick: () => void;
  onClear: () => void;
  onToggleOpen: () => void;
}

const SAMPLE_PLACEHOLDER = `Date,Subject,Minutes
2026-01-05,Mathematics,45
2026-01-06,Physics,60`;

export default function DataInputPanel({
  open,
  text,
  error,
  samples,
  quizLoading,
  summary,
  onTextChange,
  onApply,
  onFileSelected,
  onSampleClick,
  onQuizClick,
  onClear,
  onToggleOpen,
}: DataInputPanelProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const hasData = summary !== null;

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    // Reset so picking the same file again still fires a change event.
    event.target.value = "";
    if (file) onFileSelected(file);
  };

  const rowsLabel = summary
    ? `${summary.rows.toLocaleString("en-US")} row${summary.rows === 1 ? "" : "s"} × ${summary.columns} column${summary.columns === 1 ? "" : "s"}`
    : "";

  return (
    <section className={CARD_CLASS} aria-labelledby="data-studio-input-title">
      <div className={CARD_HEADER_CLASS}>
        <div className="flex min-w-0 items-start gap-3">
          <span
            aria-hidden
            className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--primary)]/10 text-[var(--primary)]"
          >
            <Database size={16} />
          </span>
          <div className="min-w-0">
            <h2 id="data-studio-input-title" className={CARD_TITLE_CLASS}>
              {hasData ? rowsLabel : "Add data"}
            </h2>
            <p className={CARD_SUBTITLE_CLASS}>
              {hasData
                ? summary?.source
                : "Paste a CSV, TSV, or JSON table, upload a file, or start from a sample."}
            </p>
          </div>
        </div>
        {hasData ? (
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              className={buttonClass("secondary", "sm")}
              onClick={onToggleOpen}
              aria-expanded={open}
              aria-controls="data-studio-input-body"
            >
              {open ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
              {open ? "Hide editor" : "Edit data"}
            </button>
            <button
              type="button"
              className={buttonClass("ghost", "sm")}
              onClick={onClear}
            >
              <Trash2 size={13} />
              Clear
            </button>
          </div>
        ) : null}
      </div>

      {open ? (
        <div id="data-studio-input-body" className="space-y-4 px-5 py-4">
          <div>
            <label htmlFor="data-studio-input" className="sr-only">
              Paste CSV, TSV, or JSON data
            </label>
            <textarea
              id="data-studio-input"
              value={text}
              onChange={(event) => onTextChange(event.target.value)}
              spellCheck={false}
              rows={7}
              placeholder={SAMPLE_PLACEHOLDER}
              className="block min-h-[150px] w-full resize-y rounded-xl border border-[var(--border)] bg-[var(--background)] px-3 py-2.5 font-mono text-[12px] leading-relaxed text-[var(--foreground)] placeholder:text-[var(--muted-foreground)]/60 focus:border-[var(--primary)] focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
            />

            <div className="mt-3 flex flex-wrap items-center gap-2">
              <button
                type="button"
                className={buttonClass("primary", "sm")}
                onClick={onApply}
                disabled={!text.trim()}
              >
                <Play size={13} />
                Load data
              </button>
              <button
                type="button"
                className={buttonClass("secondary", "sm")}
                onClick={() => fileInputRef.current?.click()}
              >
                <FileUp size={13} />
                Upload file
              </button>
              {text ? (
                <button
                  type="button"
                  className={buttonClass("ghost", "sm")}
                  onClick={() => onTextChange("")}
                >
                  Clear text
                </button>
              ) : null}
              <input
                ref={fileInputRef}
                type="file"
                className="sr-only"
                aria-label="Upload a CSV, TSV, or JSON file"
                accept=".csv,.tsv,.txt,.json,text/csv,text/tab-separated-values,text/plain,application/json"
                onChange={handleFileChange}
              />
              <span className="ml-auto text-[11px] text-[var(--muted-foreground)]">
                First row = headers · max 20,000 rows · 2 MB
              </span>
            </div>
          </div>

          {error ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-[var(--destructive)]/25 bg-[var(--destructive)]/5 px-3 py-2.5 text-[12.5px] leading-relaxed text-[var(--destructive)]"
            >
              <AlertCircle size={15} className="mt-0.5 shrink-0" />
              <span className="min-w-0 break-words">{error}</span>
            </div>
          ) : null}

          <div>
            <p className={FIELD_HINT_CLASS}>
              Or start from a sample dataset
            </p>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {samples.map((sample) => (
                <button
                  key={sample.id}
                  type="button"
                  onClick={() => onSampleClick(sample)}
                  disabled={quizLoading}
                  className="group flex items-start gap-2.5 rounded-xl border border-[var(--border)] bg-[var(--background)] px-3.5 py-3 text-left transition-colors hover:border-[var(--primary)] hover:bg-[var(--muted)]/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <FileSpreadsheet
                    size={15}
                    className="mt-0.5 shrink-0 text-[var(--muted-foreground)] transition-colors group-hover:text-[var(--primary)]"
                  />
                  <span className="min-w-0">
                    <span className="block text-[12.5px] font-medium text-[var(--foreground)]">
                      {sample.label}
                    </span>
                    <span className="mt-0.5 block text-[11.5px] leading-relaxed text-[var(--muted-foreground)]">
                      {sample.description}
                    </span>
                  </span>
                </button>
              ))}
              <button
                type="button"
                onClick={onQuizClick}
                disabled={quizLoading}
                className="group flex items-start gap-2.5 rounded-xl border border-[var(--primary)]/35 bg-[var(--primary)]/5 px-3.5 py-3 text-left transition-colors hover:border-[var(--primary)] hover:bg-[var(--primary)]/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] disabled:cursor-not-allowed disabled:opacity-60"
              >
                {quizLoading ? (
                  <Loader2
                    size={15}
                    className="mt-0.5 shrink-0 animate-spin text-[var(--primary)]"
                  />
                ) : (
                  <GraduationCap
                    size={15}
                    className="mt-0.5 shrink-0 text-[var(--primary)]"
                  />
                )}
                <span className="min-w-0">
                  <span className="block text-[12.5px] font-medium text-[var(--foreground)]">
                    My quiz scores
                  </span>
                  <span className="mt-0.5 block text-[11.5px] leading-relaxed text-[var(--muted-foreground)]">
                    {quizLoading
                      ? "Loading saved attempts…"
                      : "Flatten saved Quiz Studio attempts into a table (no AI call)."}
                  </span>
                </span>
              </button>
            </div>
          </div>

          {!hasData ? (
            <p className={FIELD_HINT_CLASS}>
              Your data stays in this tab. Parsing, statistics, and charts run
              locally in the browser.
            </p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
