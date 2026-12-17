"use client";

import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  AlertCircle,
  Calculator,
  Check,
  FileDown,
  Loader2,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { pageActionClass } from "@/components/layout/FeaturePage";
import {
  generateQuizScorePdf,
  openScoreReport,
  type QuizScorePdfReport,
  type QuizSummary,
} from "@/lib/quiz-studio-api";

function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  const { t } = useTranslation();
  return (
    <div
      role="alert"
      className="mb-4 flex flex-wrap items-center gap-3 rounded-xl border border-[var(--destructive)]/25 bg-[var(--destructive)]/5 p-4 text-sm"
    >
      <AlertCircle size={16} className="shrink-0 text-[var(--destructive)]" />
      <span className="min-w-0 flex-1 break-words">{message}</span>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 font-medium hover:underline"
        >
          <RefreshCw size={14} />
          {t("Retry")}
        </button>
      )}
    </div>
  );
}

function QuizCard({
  quiz,
  onOpen,
  onDelete,
  deleting,
}: {
  quiz: QuizSummary;
  onOpen: (id: string) => void;
  onDelete: (id: string) => Promise<boolean>;
  deleting: boolean;
}) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState(false);
  const [pdfState, setPdfState] = useState<"idle" | "working" | "error">(
    "idle",
  );
  const [pdfError, setPdfError] = useState("");
  const [pdfReport, setPdfReport] = useState<QuizScorePdfReport | null>(null);

  async function handleExportPdf() {
    setPdfState("working");
    setPdfError("");
    setPdfReport(null);
    try {
      const report = await generateQuizScorePdf(quiz.id);
      setPdfReport(report);
      if (report.ok) {
        openScoreReport(report.download_url);
        setPdfState("idle");
      } else {
        setPdfError(report.error || "The score PDF could not be generated.");
        setPdfState("error");
      }
    } catch (caught) {
      setPdfError(caught instanceof Error ? caught.message : String(caught));
      setPdfState("error");
    }
  }

  const typeLabel = (value: string) =>
    value === "choice"
      ? t("Multiple Choice")
      : value === "concept"
        ? t("True or False")
        : value === "short_answer"
          ? t("Short Answer")
          : value;
  const difficultyLabel =
    quiz.difficulty === "easy"
      ? t("Easy")
      : quiz.difficulty === "medium"
        ? t("Medium")
        : quiz.difficulty === "hard"
          ? t("Hard")
          : quiz.difficulty === "mixed"
            ? "Mixed"
            : quiz.difficulty;

  return (
    <article className="flex flex-col gap-3.5 rounded-xl border border-[var(--border)] bg-[var(--card)] p-5 transition-all duration-150 hover:-translate-y-0.5 hover:shadow-[0_6px_20px_-12px_rgba(0,0,0,0.25)]">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="line-clamp-2 text-[15px] font-semibold leading-snug tracking-tight text-[var(--foreground)]">
            {quiz.title}
          </h2>
          {quiz.topic ? (
            <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-[var(--muted-foreground)]">
              {quiz.topic}
            </p>
          ) : null}
        </div>
        <span className="shrink-0 rounded-full border border-[var(--border)] bg-[var(--muted)]/40 px-2 py-0.5 text-[11px] font-medium text-[var(--muted-foreground)]">
          {difficultyLabel}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11.5px] text-[var(--muted-foreground)]">
        <span>
          {quiz.question_count} question{quiz.question_count === 1 ? "" : "s"}
        </span>
        {quiz.types.map((type) => (
          <span
            key={type}
            className="rounded-md bg-[var(--muted)]/50 px-1.5 py-0.5 text-[10.5px]"
          >
            {typeLabel(type)}
          </span>
        ))}
      </div>

      <div className="flex items-center justify-between gap-3 rounded-lg bg-[var(--muted)]/30 px-3 py-2.5">
        {quiz.best ? (
          <>
            <div>
              <div className="text-[10.5px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                Best score
              </div>
              <div className="mt-0.5 text-[20px] font-semibold leading-none tabular-nums text-[var(--foreground)]">
                {quiz.best.percent}%
              </div>
            </div>
            <div className="text-right text-[11.5px] leading-relaxed text-[var(--muted-foreground)]">
              <div>
                {quiz.best.score}/{quiz.best.total} correct
              </div>
              <div>
                {quiz.attempt_count} attempt
                {quiz.attempt_count === 1 ? "" : "s"}
              </div>
            </div>
          </>
        ) : (
          <div className="flex items-center gap-2 text-[11.5px] text-[var(--muted-foreground)]">
            <Sparkles size={13} />
            No attempts yet
          </div>
        )}
      </div>

      {pdfState === "error" ? (
        <div
          role="alert"
          className="rounded-lg border border-[var(--destructive)]/25 bg-[var(--destructive)]/5 px-3 py-2 text-[11px] leading-relaxed"
        >
          <div className="flex items-start gap-1.5 text-[var(--destructive)]">
            <AlertCircle size={13} className="mt-0.5 shrink-0" />
            <span className="min-w-0 flex-1 break-words">{pdfError}</span>
          </div>
          {pdfReport?.tex_download_url ? (
            <button
              type="button"
              onClick={() => openScoreReport(pdfReport.tex_download_url)}
              className="mt-1 inline-flex items-center gap-1 font-medium text-[var(--foreground)] underline"
            >
              <FileDown size={12} />
              Download LaTeX source (.tex)
            </button>
          ) : null}
        </div>
      ) : null}

      <div className="mt-auto flex items-center gap-2">
        {confirming ? (
          <>
            <button
              type="button"
              disabled={deleting}
              onClick={async () => {
                const deleted = await onDelete(quiz.id);
                if (!deleted) setConfirming(false);
              }}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-[var(--destructive)] px-3 py-2 text-xs font-medium text-white transition-opacity hover:opacity-90 disabled:opacity-60"
            >
              {deleting ? (
                <Loader2 size={13} className="animate-spin" />
              ) : (
                <Trash2 size={13} />
              )}
              {t("Delete")}
            </button>
            <button
              type="button"
              disabled={deleting}
              onClick={() => setConfirming(false)}
              className="inline-flex items-center justify-center gap-1 rounded-lg border border-[var(--border)] px-3 py-2 text-xs font-medium text-[var(--foreground)] hover:bg-[var(--muted)]/50 disabled:opacity-60"
            >
              <X size={13} />
              {t("Cancel")}
            </button>
          </>
        ) : (
          <>
            <button
              type="button"
              onClick={() => onOpen(quiz.id)}
              className={`${pageActionClass("primary")} flex-1`}
            >
              <Check size={14} />
              Take quiz
            </button>
            <button
              type="button"
              aria-label={`Download score PDF for ${quiz.title}`}
              title="Export score PDF (LaTeX)"
              disabled={pdfState === "working" || deleting}
              onClick={() => void handleExportPdf()}
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[var(--border)] text-[var(--muted-foreground)] transition-colors hover:border-[var(--primary)]/40 hover:text-[var(--foreground)] disabled:opacity-60"
            >
              {pdfState === "working" ? (
                <Loader2 size={14} className="animate-spin" />
              ) : (
                <FileDown size={14} />
              )}
            </button>
            <button
              type="button"
              aria-label={`Delete ${quiz.title}`}
              onClick={() => setConfirming(true)}
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[var(--border)] text-[var(--muted-foreground)] transition-colors hover:border-[var(--destructive)]/40 hover:text-[var(--destructive)]"
            >
              <Trash2 size={14} />
            </button>
          </>
        )}
      </div>
    </article>
  );
}

export default function QuizLibrary({
  quizzes,
  loading,
  error,
  deleteError,
  deletingId,
  onRetry,
  onCreate,
  onCreateLocal,
  onOpen,
  onDelete,
}: {
  quizzes: QuizSummary[];
  loading: boolean;
  error: string;
  deleteError: string;
  deletingId: string | null;
  onRetry: () => void;
  onCreate: () => void;
  onCreateLocal?: () => void;
  onOpen: (id: string) => void;
  onDelete: (id: string) => Promise<boolean>;
}) {
  const { t } = useTranslation();

  if (loading && quizzes.length === 0) {
    return (
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {[0, 1, 2].map((index) => (
          <div
            key={index}
            className="h-[210px] animate-pulse rounded-xl border border-[var(--border)] bg-[var(--card)]"
          />
        ))}
      </div>
    );
  }

  if (error && quizzes.length === 0) {
    return (
      <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-6">
        <ErrorBanner message={error} onRetry={onRetry} />
      </div>
    );
  }

  if (quizzes.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-[var(--border)] px-6 py-14 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-[var(--primary)]/10 text-[var(--primary)]">
          <Sparkles size={22} strokeWidth={1.7} />
        </div>
        <h2 className="text-base font-semibold text-[var(--foreground)]">
          No quizzes yet
        </h2>
        <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-[var(--muted-foreground)]">
          Turn a topic or your own notes into a saved quiz. Every attempt is
          scored and kept so you can see your best result.
        </p>
        <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
          <button
            type="button"
            onClick={onCreate}
            className={pageActionClass("primary")}
          >
            <Plus size={14} />
            Create your first quiz
          </button>
          {onCreateLocal ? (
            <button
              type="button"
              onClick={onCreateLocal}
              className={pageActionClass("secondary")}
            >
              <Calculator size={14} />
              Local math drills
            </button>
          ) : null}
        </div>
      </div>
    );
  }

  return (
    <>
      {error && <ErrorBanner message={error} onRetry={onRetry} />}
      {deleteError && <ErrorBanner message={deleteError} />}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {quizzes.map((quiz) => (
          <QuizCard
            key={quiz.id}
            quiz={quiz}
            onOpen={onOpen}
            onDelete={onDelete}
            deleting={deletingId === quiz.id}
          />
        ))}
      </div>
    </>
  );
}
