"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useTranslation } from "react-i18next";
import {
  AlertCircle,
  ArrowLeft,
  Calculator,
  Check,
  FileDown,
  Loader2,
  Plus,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import {
  FeaturePage,
  PageHeader,
  pageActionClass,
} from "@/components/layout/FeaturePage";
import { navigateTask } from "@/lib/workspace-scope";
import {
  deleteQuiz,
  generateCombinedScorePdf,
  getQuiz,
  listQuizzes,
  openScoreReport,
  QUIZ_AUTO_SCORE_PDF_KEY,
  type QuizDetail,
  type QuizScorePdfReport,
  type QuizSummary,
} from "@/lib/quiz-studio-api";
import CreateQuizForm from "./CreateQuizForm";
import QuizLibrary from "./QuizLibrary";
import QuizRunner from "./QuizRunner";

function toSummary(detail: QuizDetail): QuizSummary {
  return {
    id: detail.id,
    title: detail.title,
    topic: detail.topic,
    question_count: detail.question_count,
    requested_count: detail.requested_count,
    difficulty: detail.difficulty,
    types: detail.types,
    created_at: detail.created_at,
    updated_at: detail.updated_at,
    attempt_count: detail.attempt_count,
    best: detail.best,
    last: detail.last,
  };
}

export default function QuizStudioRoute() {
  const { t } = useTranslation();
  const router = useRouter();
  const searchParams = useSearchParams();
  const quizId = searchParams.get("quiz");
  const creating = searchParams.get("create") === "1";
  const localMath = searchParams.get("mode") === "local";
  const view: "library" | "create" | "quiz" = quizId
    ? "quiz"
    : creating
      ? "create"
      : "library";

  const [quizzes, setQuizzes] = useState<QuizSummary[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState("");
  const [deleteError, setDeleteError] = useState("");
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [detail, setDetail] = useState<QuizDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [detailReload, setDetailReload] = useState(0);
  const [autoScorePdf, setAutoScorePdf] = useState(false);
  const [combinedExporting, setCombinedExporting] = useState(false);
  const [combinedReport, setCombinedReport] = useState<QuizScorePdfReport | null>(
    null,
  );
  const [combinedError, setCombinedError] = useState("");

  const navigate = useCallback(
    (path: string) => navigateTask(path, router.push),
    [router],
  );
  const backToLibrary = useCallback(() => navigate("/quizzes"), [navigate]);
  const openCreate = useCallback(() => navigate("/quizzes?create=1"), [navigate]);
  const openCreateLocal = useCallback(
    () => navigate("/quizzes?create=1&mode=local"),
    [navigate],
  );
  const openQuiz = useCallback(
    (id: string) => navigate(`/quizzes?quiz=${encodeURIComponent(id)}`),
    [navigate],
  );

  const loadList = useCallback(async () => {
    setListLoading(true);
    try {
      const response = await listQuizzes();
      setQuizzes(response.items);
      setListError("");
    } catch (caught) {
      setListError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setListLoading(false);
    }
  }, []);

  useEffect(() => {
    if (view !== "library") return;
    void loadList();
  }, [view, loadList]);

  useEffect(() => {
    if (!quizId) {
      setDetail(null);
      setDetailError("");
      return;
    }
    let cancelled = false;
    setDetailLoading(true);
    setDetailError("");
    setDetail(null);
    void getQuiz(quizId)
      .then((value) => {
        if (!cancelled) setDetail(value);
      })
      .catch((caught) => {
        if (!cancelled)
          setDetailError(
            caught instanceof Error ? caught.message : String(caught),
          );
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [quizId, detailReload]);

  // The checkbox preference is shared by the library toolbar and the results
  // screen, and survives reloads in this browser.
  useEffect(() => {
    try {
      setAutoScorePdf(
        window.localStorage.getItem(QUIZ_AUTO_SCORE_PDF_KEY) === "1",
      );
    } catch {
      /* storage unavailable (private mode / disabled): keep the default */
    }
  }, []);

  const handleAutoScorePdfChange = useCallback((enabled: boolean) => {
    setAutoScorePdf(enabled);
    try {
      window.localStorage.setItem(QUIZ_AUTO_SCORE_PDF_KEY, enabled ? "1" : "0");
    } catch {
      /* the in-memory preference still works for this page */
    }
  }, []);

  const handleCreated = useCallback(
    (quiz: QuizDetail) => {
      setQuizzes((previous) => [
        toSummary(quiz),
        ...previous.filter((item) => item.id !== quiz.id),
      ]);
      openQuiz(quiz.id);
    },
    [openQuiz],
  );

  const handleDelete = useCallback(
    async (id: string): Promise<boolean> => {
      setDeletingId(id);
      setDeleteError("");
      try {
        await deleteQuiz(id);
        setQuizzes((items) => items.filter((item) => item.id !== id));
        return true;
      } catch (caught) {
        setDeleteError(caught instanceof Error ? caught.message : String(caught));
        return false;
      } finally {
        setDeletingId(null);
      }
    },
    [],
  );

  const handleExportAll = useCallback(async () => {
    setCombinedExporting(true);
    setCombinedError("");
    setCombinedReport(null);
    try {
      const report = await generateCombinedScorePdf();
      setCombinedReport(report);
      if (report.ok) {
        openScoreReport(report.download_url);
      } else {
        setCombinedError(
          report.error || "The combined score PDF could not be generated.",
        );
      }
    } catch (caught) {
      setCombinedError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setCombinedExporting(false);
    }
  }, []);

  return (
    <FeaturePage>
      <PageHeader
        icon={Sparkles}
        title={"Quiz Studio"}
        description={
          "Generate a quiz from any topic or your own notes, or build a no-AI local math drill set. Take it interactively and keep every attempt in your library."
        }
        action={
          view === "library" ? (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={openCreateLocal}
                className={pageActionClass("secondary")}
              >
                <Calculator size={14} />
                Local math drills
              </button>
              <button
                type="button"
                onClick={openCreate}
                className={pageActionClass("primary")}
              >
                <Plus size={14} />
                Create a quiz
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={backToLibrary}
              className={pageActionClass("secondary")}
            >
              <ArrowLeft size={14} />
              {t("Back to library")}
            </button>
          )
        }
      />

      {view === "library" ? (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-3 rounded-xl border border-[var(--border)] bg-[var(--card)] px-4 py-3">
            <label className="inline-flex cursor-pointer items-center gap-2.5 text-[13px] text-[var(--foreground)]">
              <input
                type="checkbox"
                checked={autoScorePdf}
                onChange={(event) =>
                  handleAutoScorePdfChange(event.target.checked)
                }
                className="h-4 w-4 cursor-pointer accent-[var(--primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)]"
              />
              <span className="font-medium">Generate LaTeX score PDF</span>
              <span className="text-xs text-[var(--muted-foreground)]">
                Build a PDF automatically after each quiz attempt.
              </span>
            </label>
            <button
              type="button"
              onClick={() => void handleExportAll()}
              disabled={
                combinedExporting || listLoading || quizzes.length === 0
              }
              className={pageActionClass("secondary")}
              title={
                quizzes.length === 0
                  ? "No saved quizzes to export yet"
                  : "Build one PDF with every quiz and attempt score"
              }
            >
              {combinedExporting ? (
                <Loader2 size={14} className="animate-spin" />
              ) : (
                <FileDown size={14} />
              )}
              Export all scores (PDF)
            </button>
          </div>
          {combinedError ? (
            <div
              role="alert"
              className="mb-4 flex flex-wrap items-center gap-3 rounded-xl border border-[var(--destructive)]/25 bg-[var(--destructive)]/5 p-4 text-sm"
            >
              <AlertCircle
                size={16}
                className="shrink-0 text-[var(--destructive)]"
              />
              <span className="min-w-0 flex-1 break-words">{combinedError}</span>
              {combinedReport?.tex_download_url ? (
                <button
                  type="button"
                  onClick={() =>
                    openScoreReport(combinedReport.tex_download_url)
                  }
                  className="inline-flex items-center gap-1.5 font-medium hover:underline"
                >
                  <FileDown size={14} />
                  Download LaTeX source (.tex)
                </button>
              ) : null}
            </div>
          ) : null}
          {combinedReport?.ok ? (
            <div
              role="status"
              className="mb-4 flex flex-wrap items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--card)] px-4 py-3 text-xs text-[var(--muted-foreground)]"
            >
              <Check size={14} className="text-green-600 dark:text-green-400" />
              <span>
                Combined score PDF ready — {combinedReport.attempts} attempt
                {combinedReport.attempts === 1 ? "" : "s"} across{" "}
                {combinedReport.quiz_count} quiz
                {combinedReport.quiz_count === 1 ? "" : "zes"}.
              </span>
              <button
                type="button"
                onClick={() => openScoreReport(combinedReport.download_url)}
                className="inline-flex items-center gap-1 font-medium text-[var(--foreground)] underline"
              >
                <FileDown size={12} />
                Download again
              </button>
            </div>
          ) : null}
          <QuizLibrary
            quizzes={quizzes}
            loading={listLoading}
            error={listError}
            deleteError={deleteError}
            deletingId={deletingId}
            onRetry={() => void loadList()}
            onCreate={openCreate}
            onCreateLocal={openCreateLocal}
            onOpen={openQuiz}
            onDelete={handleDelete}
          />
        </>
      ) : null}

      {view === "create" ? (
        <CreateQuizForm
          initialMode={localMath ? "local" : "ai"}
          onCreated={handleCreated}
          onCancel={backToLibrary}
        />
      ) : null}

      {view === "quiz" ? (
        <>
          {detailLoading ? (
            <div className="flex items-center justify-center py-16 text-[var(--muted-foreground)]">
              <Loader2 size={20} className="animate-spin" />
            </div>
          ) : null}
          {!detailLoading && detailError ? (
            <div
              role="alert"
              className="flex flex-wrap items-center gap-3 rounded-xl border border-[var(--destructive)]/25 bg-[var(--destructive)]/5 p-4 text-sm"
            >
              <AlertCircle
                size={16}
                className="shrink-0 text-[var(--destructive)]"
              />
              <span className="min-w-0 flex-1 break-words">{detailError}</span>
              <button
                type="button"
                onClick={() => setDetailReload((value) => value + 1)}
                className="inline-flex items-center gap-1.5 font-medium hover:underline"
              >
                <RefreshCw size={14} />
                {t("Retry")}
              </button>
            </div>
          ) : null}
          {!detailLoading && !detailError && detail ? (
            <QuizRunner
              key={detail.id}
              quiz={detail}
              onBack={backToLibrary}
              autoScorePdf={autoScorePdf}
              onAutoScorePdfChange={handleAutoScorePdfChange}
            />
          ) : null}
        </>
      ) : null}
    </FeaturePage>
  );
}
