"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  AlertCircle,
  ArrowLeft,
  Check,
  ChevronLeft,
  ChevronRight,
  FileDown,
  Loader2,
  RefreshCw,
  RotateCcw,
  X,
} from "lucide-react";
import MarkdownRenderer from "@/components/common/MarkdownRenderer";
import { pageActionClass } from "@/components/layout/FeaturePage";
import {
  isChoiceQuizQuestion,
  isConceptQuizQuestion,
  resolveChoiceAnswerKey,
  resolveConceptAnswer,
} from "@/lib/quiz-question-type";
import {
  generateQuizScorePdf,
  openScoreReport,
  saveQuizAttempt,
  type QuizAttempt,
  type QuizDetail,
  type QuizScorePdfReport,
  type QuizSummary,
} from "@/lib/quiz-studio-api";
import {
  formatCorrectAnswer,
  formatUserAnswer,
  isAnswerCorrect,
} from "./quiz-runner-utils";

interface SubmittedAnswer {
  question_id: string;
  answer: string;
}

type Phase = "taking" | "results";
type SaveState = "idle" | "saving" | "saved" | "error";
type PdfState = "idle" | "working" | "ready" | "tex-only" | "error";

function optionTone(
  correctKey: boolean,
  wrongSelected: boolean,
  selected: boolean,
  locked: boolean,
): string {
  if (locked) {
    if (correctKey) {
      return "border-green-500/70 bg-green-500/10 text-green-800 dark:text-green-300";
    }
    if (wrongSelected) {
      return "border-red-500/70 bg-red-500/10 text-red-700 dark:text-red-300";
    }
    return "border-[var(--border)] opacity-60";
  }
  if (selected) {
    return "border-[var(--primary)] bg-[var(--primary)]/[0.08] ring-1 ring-[var(--primary)]/20";
  }
  return "border-[var(--border)] hover:border-[var(--primary)]/40 hover:bg-[var(--muted)]/40";
}

export default function QuizRunner({
  quiz,
  onBack,
  autoScorePdf,
  onAutoScorePdfChange,
}: {
  quiz: QuizDetail;
  onBack: () => void;
  autoScorePdf: boolean;
  onAutoScorePdfChange: (enabled: boolean) => void;
}) {
  const { t } = useTranslation();
  const questions = quiz.questions;
  const total = questions.length;
  const startedAtRef = useRef<number>(Date.now() / 1000);
  const [phase, setPhase] = useState<Phase>("taking");
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [checked, setChecked] = useState<Record<string, boolean>>({});
  const [submitted, setSubmitted] = useState<SubmittedAnswer[] | null>(null);
  const [attempt, setAttempt] = useState<QuizAttempt | null>(null);
  const [summary, setSummary] = useState<QuizSummary | null>(null);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [saveError, setSaveError] = useState("");
  const [pdfState, setPdfState] = useState<PdfState>("idle");
  const [pdfReport, setPdfReport] = useState<QuizScorePdfReport | null>(null);
  const [pdfError, setPdfError] = useState("");
  const pdfRequestRef = useRef(0);
  // Latest checkbox value for the save-then-generate flow, so toggling the
  // preference while the attempt is still saving is not lost to a stale closure.
  const autoScorePdfRef = useRef(autoScorePdf);

  useEffect(() => {
    autoScorePdfRef.current = autoScorePdf;
  }, [autoScorePdf]);

  const current = questions[Math.min(index, Math.max(0, total - 1))];
  const currentAnswer = current ? (answers[current.question_id] ?? "") : "";
  const currentChecked = current ? Boolean(checked[current.question_id]) : false;
  const currentCorrect = current
    ? isAnswerCorrect(current, currentAnswer)
    : false;

  const localResults = useMemo(
    () =>
      questions.map((question) => {
        const answer = (answers[question.question_id] ?? "").trim();
        return {
          question_id: question.question_id,
          answer,
          is_correct: isAnswerCorrect(question, answer),
        };
      }),
    [answers, questions],
  );
  const localScore = localResults.filter((item) => item.is_correct).length;
  const localPercent = total
    ? Math.round((localScore / total) * 100)
    : 0;
  const score = attempt?.score ?? localScore;
  const scoredTotal = attempt?.total ?? total;
  const percent = attempt?.percent ?? localPercent;
  const best = summary?.best ?? quiz.best;
  const attemptCount = summary?.attempt_count ?? quiz.attempt_count;
  const serverAnswers = useMemo(() => {
    if (!attempt) return null;
    return new Map(attempt.answers.map((item) => [item.question_id, item]));
  }, [attempt]);
  const recentPercents = useMemo(() => {
    const values: number[] = [];
    if (attempt) values.push(attempt.percent);
    if (!attempt && summary?.last) values.push(summary.last.percent);
    for (const item of quiz.attempts) values.push(item.percent);
    return values.slice(0, 5);
  }, [attempt, quiz.attempts, summary]);
  const uncheckedCount = questions.filter((question) => !checked[question.question_id]).length;
  const unansweredCount = questions.filter(
    (question) => !(answers[question.question_id] ?? "").trim(),
  ).length;

  const typeLabel = (value: string) =>
    value === "choice"
      ? t("Multiple Choice")
      : value === "concept"
        ? t("True or False")
        : value === "short_answer"
          ? t("Short Answer")
          : value;
  const difficultyLabel = (value: string) =>
    value === "easy"
      ? t("Easy")
      : value === "medium"
        ? t("Medium")
        : value === "hard"
          ? t("Hard")
          : value === "mixed"
            ? "Mixed"
            : value;

  const generateScorePdf = useCallback(async () => {
    const requestId = pdfRequestRef.current + 1;
    pdfRequestRef.current = requestId;
    setPdfState("working");
    setPdfError("");
    try {
      const result = await generateQuizScorePdf(quiz.id);
      if (requestId !== pdfRequestRef.current) return null;
      setPdfReport(result);
      if (result.ok) {
        setPdfState("ready");
      } else {
        setPdfError(result.error || "The score PDF could not be generated.");
        setPdfState(result.tex_download_url ? "tex-only" : "error");
      }
      return result;
    } catch (caught) {
      if (requestId !== pdfRequestRef.current) return null;
      setPdfReport(null);
      setPdfError(caught instanceof Error ? caught.message : String(caught));
      setPdfState("error");
      return null;
    }
  }, [quiz.id]);

  const persistAttempt = useCallback(
    async (payload: SubmittedAnswer[]) => {
      const startedSeconds = startedAtRef.current;
      const duration = Math.max(
        0,
        Math.round(Date.now() / 1000 - startedSeconds),
      );
      setSaveState("saving");
      setSaveError("");
      try {
        const saved = await saveQuizAttempt(quiz.id, {
          answers: payload,
          started_at: Math.floor(startedSeconds),
          duration_seconds: duration,
        });
        setAttempt(saved.attempt);
        setSummary(saved.quiz);
        setSaveState("saved");
        if (autoScorePdfRef.current) void generateScorePdf();
      } catch (caught) {
        setSaveError(caught instanceof Error ? caught.message : String(caught));
        setSaveState("error");
      }
    },
    [generateScorePdf, quiz.id],
  );

  const handleFinish = useCallback(() => {
    if (phase === "results") return;
    const payload = questions.map((question) => ({
      question_id: question.question_id,
      answer: (answers[question.question_id] ?? "").trim(),
    }));
    setSubmitted(payload);
    setPhase("results");
    void persistAttempt(payload);
  }, [answers, persistAttempt, phase, questions]);

  const handleRetake = useCallback(() => {
    startedAtRef.current = Date.now() / 1000;
    pdfRequestRef.current += 1;
    setPhase("taking");
    setIndex(0);
    setAnswers({});
    setChecked({});
    setSubmitted(null);
    setAttempt(null);
    setSaveState("idle");
    setSaveError("");
    setPdfState("idle");
    setPdfReport(null);
    setPdfError("");
  }, []);

  const handleExportScorePdf = useCallback(async () => {
    const result = await generateScorePdf();
    if (result?.ok) openScoreReport(result.download_url);
  }, [generateScorePdf]);

  const handleAutoScorePdfToggle = useCallback(
    (enabled: boolean) => {
      onAutoScorePdfChange(enabled);
      if (
        enabled &&
        phase === "results" &&
        saveState === "saved" &&
        pdfState === "idle"
      ) {
        void generateScorePdf();
      }
    },
    [generateScorePdf, onAutoScorePdfChange, pdfState, phase, saveState],
  );

  function setCurrentAnswer(value: string) {
    if (!current || currentChecked) return;
    setAnswers((previous) => ({ ...previous, [current.question_id]: value }));
  }

  function checkCurrent() {
    if (!current || currentChecked || !currentAnswer.trim()) return;
    setChecked((previous) => ({ ...previous, [current.question_id]: true }));
  }

  function goTo(nextIndex: number) {
    setIndex(Math.min(Math.max(nextIndex, 0), Math.max(0, total - 1)));
  }

  if (!current) {
    return (
      <div className="mx-auto max-w-3xl rounded-xl border border-[var(--border)] bg-[var(--card)] p-6">
        <p className="text-sm text-[var(--muted-foreground)]">
          This quiz has no questions to show.
        </p>
        <button
          type="button"
          onClick={onBack}
          className={`${pageActionClass("secondary")} mt-4`}
        >
          <ArrowLeft size={14} />
          {t("Back to library")}
        </button>
      </div>
    );
  }

  const scoreMessage =
    percent === 100
      ? "Perfect score — every answer is correct."
      : percent >= 80
        ? "Nice work — you have a solid grasp of this material."
        : percent >= 50
          ? "Good start — review the explanations below and try again."
          : "Review the explanations below, then retake the quiz when ready.";

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-1.5 text-xs text-[var(--muted-foreground)] transition-colors hover:text-[var(--foreground)]"
          >
            <ArrowLeft size={14} />
            {t("Back to library")}
          </button>
          <h2 className="mt-2 break-words text-xl font-semibold tracking-tight text-[var(--foreground)]">
            {quiz.title}
          </h2>
          <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--muted-foreground)]">
            <span className="rounded-full border border-[var(--border)] bg-[var(--muted)]/40 px-2 py-0.5">
              {total} question{total === 1 ? "" : "s"}
            </span>
            <span className="rounded-full border border-[var(--border)] bg-[var(--muted)]/40 px-2 py-0.5">
              {difficultyLabel(quiz.difficulty)}
            </span>
            {best ? (
              <span className="rounded-full border border-[var(--border)] bg-[var(--muted)]/40 px-2 py-0.5">
                Best score {best.percent}%
              </span>
            ) : null}
            <span className="rounded-full border border-[var(--border)] bg-[var(--muted)]/40 px-2 py-0.5">
              {attemptCount} attempt{attemptCount === 1 ? "" : "s"}
            </span>
          </div>
        </div>
      </div>

      {quiz.notice ? (
        <div className="mb-4 rounded-lg border border-[var(--border)] bg-[var(--muted)]/30 px-3 py-2 text-xs text-[var(--muted-foreground)]">
          {quiz.notice}
        </div>
      ) : null}

      {phase === "taking" ? (
        <>
          <div className="mb-2 flex items-center justify-between text-[11px] text-[var(--muted-foreground)]">
            <span>
              Question {index + 1} of {total}
            </span>
            <span>
              {total - uncheckedCount} of {total} checked
            </span>
          </div>
          <div className="mb-3 h-1.5 w-full overflow-hidden rounded-full bg-[var(--muted)]">
            <div
              className="h-full rounded-full bg-[var(--primary)] transition-all duration-300"
              style={{ width: `${total ? ((index + 1) / total) * 100 : 0}%` }}
            />
          </div>
          <div className="mb-4 flex flex-wrap gap-1.5">
            {questions.map((question, questionIndex) => {
              const isCurrent = questionIndex === index;
              const isChecked = Boolean(checked[question.question_id]);
              const correct =
                isChecked &&
                isAnswerCorrect(
                  question,
                  answers[question.question_id] ?? "",
                );
              return (
                <button
                  key={question.question_id}
                  type="button"
                  aria-label={`Question ${questionIndex + 1}`}
                  aria-current={isCurrent ? "step" : undefined}
                  onClick={() => goTo(questionIndex)}
                  className={`h-7 w-7 rounded-md text-[11px] font-medium transition-colors ${
                    isChecked
                      ? correct
                        ? "bg-green-500/15 text-green-600 dark:text-green-400"
                        : "bg-red-500/15 text-red-600 dark:text-red-400"
                      : "bg-[var(--muted)]/50 text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
                  } ${
                    isCurrent
                      ? "ring-2 ring-[var(--primary)] ring-offset-1 ring-offset-[var(--background)]"
                      : ""
                  }`}
                >
                  {questionIndex + 1}
                </button>
              );
            })}
          </div>

          <section className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-5 md:p-6">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                Question {index + 1}
              </span>
              <span className="rounded-md bg-[var(--muted)]/50 px-1.5 py-0.5 text-[10.5px] text-[var(--muted-foreground)]">
                {typeLabel(current.question_type)}
              </span>
              {current.difficulty ? (
                <span className="rounded-md bg-[var(--muted)]/50 px-1.5 py-0.5 text-[10.5px] text-[var(--muted-foreground)]">
                  {difficultyLabel(current.difficulty)}
                </span>
              ) : null}
            </div>

            <div className="mt-3 text-[15px] leading-relaxed text-[var(--foreground)]">
              <MarkdownRenderer
                content={current.question}
                variant="prose"
                className="text-[15px]"
                enableMath
              />
            </div>

            {isChoiceQuizQuestion(current.question_type) ? (
              <div className="mt-4 grid gap-2">
                {Object.entries(current.options ?? {}).map(([key, label]) => {
                  const selected =
                    currentAnswer.toUpperCase() === key.toUpperCase();
                  const correctKey =
                    currentChecked &&
                    key.toUpperCase() ===
                      resolveChoiceAnswerKey(
                        current.correct_answer,
                        current.options ?? null,
                      );
                  const wrongSelected =
                    currentChecked && selected && !correctKey;
                  return (
                    <button
                      key={key}
                      type="button"
                      disabled={currentChecked}
                      onClick={() => setCurrentAnswer(key)}
                      className={`flex w-full items-start gap-3 rounded-lg border px-3.5 py-2.5 text-left text-sm transition-colors disabled:cursor-default ${optionTone(
                        Boolean(correctKey),
                        wrongSelected,
                        selected,
                        currentChecked,
                      )}`}
                    >
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md border border-current/20 text-[11px] font-semibold">
                        {key}
                      </span>
                      <span className="min-w-0 flex-1 whitespace-pre-wrap break-words">
                        {label}
                      </span>
                      {correctKey ? (
                        <Check
                          size={16}
                          className="mt-0.5 shrink-0 text-green-600 dark:text-green-400"
                        />
                      ) : null}
                      {wrongSelected ? (
                        <X
                          size={16}
                          className="mt-0.5 shrink-0 text-red-600 dark:text-red-400"
                        />
                      ) : null}
                    </button>
                  );
                })}
              </div>
            ) : isConceptQuizQuestion(current.question_type) ? (
              <div className="mt-4 grid grid-cols-2 gap-2 sm:max-w-xs">
                {(["true", "false"] as const).map((value) => {
                  const label = value === "true" ? t("True") : t("False");
                  const selected = currentAnswer.toLowerCase() === value;
                  const correctValue = resolveConceptAnswer(
                    current.correct_answer,
                  );
                  const correctKey =
                    currentChecked && correctValue === value;
                  const wrongSelected =
                    currentChecked && selected && !correctKey;
                  return (
                    <button
                      key={value}
                      type="button"
                      disabled={currentChecked}
                      onClick={() => setCurrentAnswer(value)}
                      className={`flex items-center justify-center gap-2 rounded-lg border px-3.5 py-2.5 text-sm font-medium transition-colors disabled:cursor-default ${optionTone(
                        correctKey,
                        wrongSelected,
                        selected,
                        currentChecked,
                      )}`}
                    >
                      {label}
                      {correctKey ? (
                        <Check
                          size={15}
                          className="shrink-0 text-green-600 dark:text-green-400"
                        />
                      ) : null}
                      {wrongSelected ? (
                        <X
                          size={15}
                          className="shrink-0 text-red-600 dark:text-red-400"
                        />
                      ) : null}
                    </button>
                  );
                })}
              </div>
            ) : (
              <div className="mt-4">
                <input
                  type="text"
                  value={currentAnswer}
                  disabled={currentChecked}
                  onChange={(event) => setCurrentAnswer(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      checkCurrent();
                    }
                  }}
                  placeholder={t("Type your answer...")}
                  aria-label={t("Your answer")}
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--background)] px-3.5 py-2.5 text-sm text-[var(--foreground)] outline-none transition-colors placeholder:text-[var(--muted-foreground)] focus:border-[var(--primary)] disabled:opacity-70"
                />
              </div>
            )}

            {currentChecked ? (
              <div
                role="status"
                className={`mt-4 rounded-lg border px-3.5 py-3 text-sm ${
                  currentCorrect
                    ? "border-green-500/40 bg-green-500/[0.06]"
                    : "border-red-500/40 bg-red-500/[0.06]"
                }`}
              >
                <div
                  className={`flex items-center gap-2 font-medium ${
                    currentCorrect
                      ? "text-green-700 dark:text-green-300"
                      : "text-red-700 dark:text-red-300"
                  }`}
                >
                  {currentCorrect ? <Check size={16} /> : <X size={16} />}
                  {currentCorrect ? t("Correct") : t("Incorrect")}
                </div>
                <div className="mt-2 text-xs leading-relaxed">
                  <span className="font-medium text-[var(--foreground)]">
                    {t("Correct Answer")}:
                  </span>{" "}
                  <span className="text-[var(--foreground)]">
                    {formatCorrectAnswer(current)}
                  </span>
                </div>
                {current.explanation ? (
                  <div className="mt-3 rounded-md bg-[var(--background)]/60 px-3 py-2">
                    <div className="text-[10.5px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                      {t("Explanation")}
                    </div>
                    <div className="mt-1 text-[13px] leading-relaxed text-[var(--foreground)]">
                      <MarkdownRenderer
                        content={current.explanation}
                        variant="prose"
                        className="text-[13px]"
                        enableMath
                      />
                    </div>
                  </div>
                ) : null}
              </div>
            ) : null}

            {unansweredCount > 0 ? (
              <p className="mt-4 text-[11px] text-[var(--muted-foreground)]">
                {t("Unanswered questions will be submitted as skipped.")}
              </p>
            ) : null}

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <button
                type="button"
                onClick={() => goTo(index - 1)}
                disabled={index === 0}
                className={pageActionClass("secondary")}
              >
                <ChevronLeft size={14} />
                {t("Previous")}
              </button>
              <div className="flex flex-wrap items-center gap-2">
                {!currentChecked ? (
                  <button
                    type="button"
                    onClick={checkCurrent}
                    disabled={!currentAnswer.trim()}
                    className={pageActionClass("primary")}
                  >
                    {t("Check Answer")}
                  </button>
                ) : null}
                {index < total - 1 ? (
                  <button
                    type="button"
                    onClick={() => goTo(index + 1)}
                    className={pageActionClass(
                      currentChecked ? "primary" : "secondary",
                    )}
                  >
                    {t("Next")}
                    <ChevronRight size={14} />
                  </button>
                ) : null}
                <button
                  type="button"
                  onClick={handleFinish}
                  className={pageActionClass(
                    index === total - 1 ? "primary" : "secondary",
                  )}
                >
                  Finish quiz
                </button>
              </div>
            </div>
          </section>
        </>
      ) : (
        <>
          <section className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-5 md:p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="text-[11px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                  Your score
                </div>
                <div className="mt-1.5 flex items-baseline gap-2">
                  <span className="text-[34px] font-semibold leading-none tabular-nums text-[var(--foreground)]">
                    {score}/{scoredTotal}
                  </span>
                  <span className="rounded-full bg-[var(--primary)]/10 px-2.5 py-0.5 text-sm font-medium text-[var(--primary)]">
                    {percent}%
                  </span>
                </div>
                <p className="mt-2 text-sm text-[var(--muted-foreground)]">
                  {scoreMessage}
                </p>
              </div>
              <div className="space-y-1 text-right text-[11.5px] text-[var(--muted-foreground)]">
                {best ? (
                  <div>
                    Best score{" "}
                    <span className="font-medium text-[var(--foreground)]">
                      {best.percent}%
                    </span>
                  </div>
                ) : null}
                <div>
                  {attemptCount} attempt{attemptCount === 1 ? "" : "s"}
                </div>
                {recentPercents.length > 0 ? (
                  <div>
                    Recent:{" "}
                    {recentPercents.map((value) => `${value}%`).join(" · ")}
                  </div>
                ) : null}
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
              {saveState === "saving" ? (
                <span
                  role="status"
                  className="inline-flex items-center gap-1.5 text-[var(--muted-foreground)]"
                >
                  <Loader2 size={14} className="animate-spin" />
                  Saving attempt...
                </span>
              ) : null}
              {saveState === "saved" ? (
                <span
                  role="status"
                  className="inline-flex items-center gap-1.5 text-green-600 dark:text-green-400"
                >
                  <Check size={14} />
                  Attempt saved
                </span>
              ) : null}
              {saveState === "error" ? (
                <span
                  role="alert"
                  className="inline-flex flex-wrap items-center gap-2 text-[var(--destructive)]"
                >
                  <AlertCircle size={14} />
                  Could not save attempt: {saveError}
                  <button
                    type="button"
                    disabled={!submitted}
                    onClick={() => submitted && void persistAttempt(submitted)}
                    className="inline-flex items-center gap-1 font-medium underline"
                  >
                    <RefreshCw size={12} />
                    {t("Retry")}
                  </button>
                </span>
              ) : null}
            </div>

            {pdfState !== "idle" ? (
              <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                {pdfState === "working" ? (
                  <span
                    role="status"
                    className="inline-flex items-center gap-1.5 text-[var(--muted-foreground)]"
                  >
                    <Loader2 size={14} className="animate-spin" />
                    Generating score PDF...
                  </span>
                ) : null}
                {pdfState === "ready" && pdfReport ? (
                  <span
                    role="status"
                    className="inline-flex flex-wrap items-center gap-2 text-green-600 dark:text-green-400"
                  >
                    <Check size={14} />
                    Score PDF ready
                    <button
                      type="button"
                      onClick={() => openScoreReport(pdfReport.download_url)}
                      className="inline-flex items-center gap-1 font-medium underline"
                    >
                      <FileDown size={12} />
                      Download PDF
                    </button>
                  </span>
                ) : null}
                {pdfState === "tex-only" && pdfReport ? (
                  <span
                    role="alert"
                    className="inline-flex min-w-0 max-w-full flex-wrap items-center gap-2 break-words text-[var(--destructive)]"
                  >
                    <AlertCircle size={14} className="shrink-0" />
                    <span className="min-w-0 break-words">
                      {pdfError || "The score PDF could not be generated."}
                    </span>
                    <button
                      type="button"
                      onClick={() => openScoreReport(pdfReport.tex_download_url)}
                      className="inline-flex items-center gap-1 font-medium underline"
                    >
                      <FileDown size={12} />
                      Download LaTeX source (.tex)
                    </button>
                  </span>
                ) : null}
                {pdfState === "error" ? (
                  <span
                    role="alert"
                    className="inline-flex min-w-0 max-w-full flex-wrap items-center gap-2 break-words text-[var(--destructive)]"
                  >
                    <AlertCircle size={14} className="shrink-0" />
                    <span className="min-w-0 break-words">
                      {pdfError || "The score PDF could not be generated."}
                    </span>
                  </span>
                ) : null}
              </div>
            ) : null}

            <div className="mt-5 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={handleRetake}
                className={pageActionClass("primary")}
              >
                <RotateCcw size={14} />
                Retake quiz
              </button>
              <button
                type="button"
                disabled={pdfState === "working" || saveState === "saving"}
                onClick={() => void handleExportScorePdf()}
                className={pageActionClass("secondary")}
              >
                {pdfState === "working" ? (
                  <Loader2 size={14} className="animate-spin" />
                ) : (
                  <FileDown size={14} />
                )}
                Export score PDF
              </button>
              <button
                type="button"
                onClick={onBack}
                className={pageActionClass("secondary")}
              >
                {t("Back to library")}
              </button>
            </div>

            <label className="mt-3 flex cursor-pointer flex-wrap items-center gap-2.5 text-xs text-[var(--muted-foreground)]">
              <input
                type="checkbox"
                checked={autoScorePdf}
                onChange={(event) =>
                  handleAutoScorePdfToggle(event.target.checked)
                }
                className="h-4 w-4 cursor-pointer accent-[var(--primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)]"
              />
              <span>
                <span className="font-medium text-[var(--foreground)]">
                  Generate LaTeX score PDF
                </span>{" "}
                — build a PDF automatically after each attempt
              </span>
            </label>
          </section>

          <h3 className="mb-2 mt-6 text-[13.5px] font-semibold text-[var(--foreground)]">
            Review answers
          </h3>
          <ol className="space-y-3">
            {questions.map((question, questionIndex) => {
              const local = localResults[questionIndex];
              const server = serverAnswers?.get(question.question_id);
              const correct = server ? server.is_correct : local.is_correct;
              const userAnswer = server ? server.answer : local.answer;
              return (
                <li
                  key={question.question_id}
                  className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-4"
                >
                  <div className="flex items-start gap-3">
                    <span
                      className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${
                        correct
                          ? "bg-green-500/15 text-green-600 dark:text-green-400"
                          : "bg-red-500/15 text-red-600 dark:text-red-400"
                      }`}
                    >
                      {correct ? <Check size={14} /> : <X size={14} />}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--muted-foreground)]">
                        <span>Question {questionIndex + 1}</span>
                        <span className="rounded-md bg-[var(--muted)]/50 px-1.5 py-0.5 text-[10.5px]">
                          {typeLabel(question.question_type)}
                        </span>
                        <span
                          className={
                            correct
                              ? "font-medium text-green-600 dark:text-green-400"
                              : "font-medium text-red-600 dark:text-red-400"
                          }
                        >
                          {correct ? t("Correct") : t("Incorrect")}
                        </span>
                      </div>
                      <div className="mt-1.5 text-sm leading-relaxed text-[var(--foreground)]">
                        <MarkdownRenderer
                          content={question.question}
                          variant="prose"
                          className="text-sm"
                          enableMath
                        />
                      </div>
                      <div className="mt-2 space-y-1 text-xs leading-relaxed">
                        <div>
                          <span className="font-medium text-[var(--foreground)]">
                            {t("Your answer")}:
                          </span>{" "}
                          <span className="text-[var(--foreground)]">
                            {formatUserAnswer(question, userAnswer) || "—"}
                          </span>
                        </div>
                        <div>
                          <span className="font-medium text-[var(--foreground)]">
                            {t("Correct Answer")}:
                          </span>{" "}
                          <span className="text-[var(--foreground)]">
                            {formatCorrectAnswer(question)}
                          </span>
                        </div>
                      </div>
                      {question.explanation ? (
                        <div className="mt-2 rounded-lg bg-[var(--muted)]/30 px-3 py-2 text-xs leading-relaxed">
                          <div className="text-[10.5px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                            {t("Explanation")}
                          </div>
                          <div className="mt-1 text-[var(--foreground)]">
                            <MarkdownRenderer
                              content={question.explanation}
                              variant="prose"
                              className="text-xs"
                              enableMath
                            />
                          </div>
                        </div>
                      ) : null}
                    </div>
                  </div>
                </li>
              );
            })}
          </ol>
        </>
      )}
    </div>
  );
}
