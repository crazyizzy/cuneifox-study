"use client";

import { useEffect, useId, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { AlertCircle, Calculator, Loader2, Sparkles } from "lucide-react";
import { pageActionClass } from "@/components/layout/FeaturePage";
import {
  createQuiz,
  type QuizDetail,
  type QuizStudioDifficulty,
  type QuizStudioQuestionType,
} from "@/lib/quiz-studio-api";
import LocalMathForm from "./LocalMathForm";
import { QUIZ_STUDIO_DIFFICULTIES } from "./quiz-runner-utils";

const TYPE_OPTIONS: readonly {
  value: QuizStudioQuestionType;
  labelKey: string;
  description: string;
}[] = [
  {
    value: "choice",
    labelKey: "Multiple Choice",
    description: "Four options with one best answer.",
  },
  {
    value: "concept",
    labelKey: "True or False",
    description: "A statement to judge true or false.",
  },
  {
    value: "short_answer",
    labelKey: "Short Answer",
    description: "A typed answer checked against a short key.",
  },
];

const FIELD_CLASS =
  "w-full rounded-lg border border-[var(--border)] bg-[var(--background)] px-3 py-2 text-sm text-[var(--foreground)] outline-none transition-colors placeholder:text-[var(--muted-foreground)] focus:border-[var(--primary)] disabled:opacity-60";
const LABEL_CLASS = "text-[13px] font-medium text-[var(--foreground)]";
const HINT_CLASS = "mt-1 text-[12px] leading-relaxed text-[var(--muted-foreground)]";

export default function CreateQuizForm({
  onCreated,
  onCancel,
  initialMode = "ai",
}: {
  onCreated: (quiz: QuizDetail) => void;
  onCancel: () => void;
  initialMode?: "ai" | "local";
}) {
  const { t } = useTranslation();
  const topicId = useId();
  const notesId = useId();
  const countId = useId();
  const [topic, setTopic] = useState("");
  const [notes, setNotes] = useState("");
  const [count, setCount] = useState(5);
  const [difficulty, setDifficulty] = useState<QuizStudioDifficulty>("medium");
  const [types, setTypes] = useState<QuizStudioQuestionType[]>([
    "choice",
    "concept",
  ]);
  const [generating, setGenerating] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState("");
  const [mode, setMode] = useState<"ai" | "local">(initialMode);

  useEffect(() => {
    if (!generating) return;
    const started = Date.now();
    const timer = window.setInterval(() => {
      setElapsed(Math.floor((Date.now() - started) / 1000));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [generating]);

  const hasTopic = topic.trim().length > 0;
  const hasTypes = types.length > 0;
  const canSubmit = hasTopic && hasTypes && !generating;

  const difficultyLabel = (value: QuizStudioDifficulty) =>
    value === "easy"
      ? t("Easy")
      : value === "medium"
        ? t("Medium")
        : value === "hard"
          ? t("Hard")
          : "Mixed";

  function toggleType(value: QuizStudioQuestionType) {
    if (generating) return;
    setTypes((previous) =>
      previous.includes(value)
        ? previous.filter((item) => item !== value)
        : [...previous, value],
    );
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (generating) return;
    if (!hasTopic) {
      setError("Enter a topic or prompt for the quiz.");
      return;
    }
    if (!hasTypes) {
      setError("Select at least one question type.");
      return;
    }
    setGenerating(true);
    setError("");
    setElapsed(0);
    try {
      const quiz = await createQuiz({
        topic: topic.trim(),
        source_notes: notes.trim(),
        num_questions: count,
        difficulty,
        question_types: types,
      });
      onCreated(quiz);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setGenerating(false);
    }
  }

  const modeToggle = (
    <div
      role="group"
      aria-label="Quiz source"
      className="flex flex-col gap-2 rounded-xl border border-[var(--border)] bg-[var(--card)] p-2 sm:flex-row"
    >
      <button
        type="button"
        aria-pressed={mode === "ai"}
        disabled={generating}
        onClick={() => setMode("ai")}
        className={`flex flex-1 items-start gap-2.5 rounded-lg border px-3 py-2.5 text-left transition-colors disabled:opacity-60 ${
          mode === "ai"
            ? "border-[var(--primary)] bg-[var(--primary)]/[0.08]"
            : "border-transparent hover:bg-[var(--muted)]/40"
        }`}
      >
        <Sparkles
          size={15}
          className="mt-0.5 shrink-0 text-[var(--primary)]"
        />
        <span className="min-w-0">
          <span className="block text-[13px] font-medium text-[var(--foreground)]">
            AI quiz
          </span>
          <span className="mt-0.5 block text-[11.5px] leading-snug text-[var(--muted-foreground)]">
            Build a quiz from a topic or your notes with your configured model.
          </span>
        </span>
      </button>
      <button
        type="button"
        aria-pressed={mode === "local"}
        disabled={generating}
        onClick={() => setMode("local")}
        className={`flex flex-1 items-start gap-2.5 rounded-lg border px-3 py-2.5 text-left transition-colors disabled:opacity-60 ${
          mode === "local"
            ? "border-[var(--primary)] bg-[var(--primary)]/[0.08]"
            : "border-transparent hover:bg-[var(--muted)]/40"
        }`}
      >
        <Calculator
          size={15}
          className="mt-0.5 shrink-0 text-[var(--primary)]"
        />
        <span className="min-w-0">
          <span className="block text-[13px] font-medium text-[var(--foreground)]">
            Local math drills
          </span>
          <span className="mt-0.5 block text-[11.5px] leading-snug text-[var(--muted-foreground)]">
            No model calls — deterministic practice with worked steps.
          </span>
        </span>
      </button>
    </div>
  );

  if (mode === "local") {
    return (
      <div className="mx-auto max-w-3xl space-y-5">
        {modeToggle}
        <LocalMathForm onCreated={onCreated} onCancel={onCancel} />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      {modeToggle}
      <form onSubmit={handleSubmit} className="space-y-5">
      <div className="space-y-5 rounded-xl border border-[var(--border)] bg-[var(--card)] p-5 md:p-6">
        <div>
          <label htmlFor={topicId} className={LABEL_CLASS}>
            {t("Topic")}
          </label>
          <textarea
            id={topicId}
            value={topic}
            onChange={(event) => setTopic(event.target.value)}
            disabled={generating}
            rows={3}
            maxLength={2000}
            placeholder="e.g. Photosynthesis for a high-school biology class"
            className={`${FIELD_CLASS} mt-1.5 resize-y`}
          />
          <p className={HINT_CLASS}>
            Describe what the quiz should cover. The more specific the prompt,
            the better the questions.
          </p>
        </div>

        <div>
          <label htmlFor={notesId} className={LABEL_CLASS}>
            Source notes{" "}
            <span className="font-normal text-[var(--muted-foreground)]">
              ({t("Optional")})
            </span>
          </label>
          <textarea
            id={notesId}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            disabled={generating}
            rows={5}
            maxLength={20000}
            placeholder="Paste notes, a passage, or a document excerpt to base the quiz on."
            className={`${FIELD_CLASS} mt-1.5 resize-y`}
          />
          <p className={HINT_CLASS}>
            Questions will be grounded in these notes when provided.
          </p>
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label htmlFor={countId} className={LABEL_CLASS}>
              Number of questions
            </label>
            <input
              id={countId}
              type="number"
              min={1}
              max={15}
              value={count}
              disabled={generating}
              onChange={(event) => {
                const parsed = Number.parseInt(event.target.value, 10);
                setCount(
                  Number.isFinite(parsed)
                    ? Math.min(15, Math.max(1, parsed))
                    : 1,
                );
              }}
              className={`${FIELD_CLASS} mt-1.5`}
            />
            <p className={HINT_CLASS}>Between 1 and 15 questions.</p>
          </div>
          <div>
            <span className={LABEL_CLASS}>{t("Difficulty")}</span>
            <div
              role="group"
              aria-label={t("Difficulty")}
              className="mt-1.5 flex flex-wrap gap-1.5"
            >
              {QUIZ_STUDIO_DIFFICULTIES.map((value) => {
                const selected = difficulty === value;
                return (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={selected}
                    disabled={generating}
                    onClick={() => setDifficulty(value)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors disabled:opacity-60 ${
                      selected
                        ? "border-[var(--primary)] bg-[var(--primary)]/[0.08] text-[var(--foreground)]"
                        : "border-[var(--border)] text-[var(--muted-foreground)] hover:bg-[var(--muted)]/50 hover:text-[var(--foreground)]"
                    }`}
                  >
                    {difficultyLabel(value)}
                  </button>
                );
              })}
            </div>
            <p className={HINT_CLASS}>
              Mixed lets each question pick its own level.
            </p>
          </div>
        </div>

        <fieldset>
          <legend className={LABEL_CLASS}>Question types</legend>
          <div className="mt-1.5 grid gap-2 sm:grid-cols-3">
            {TYPE_OPTIONS.map((option) => {
              const selected = types.includes(option.value);
              return (
                <button
                  key={option.value}
                  type="button"
                  role="checkbox"
                  aria-checked={selected}
                  disabled={generating}
                  onClick={() => toggleType(option.value)}
                  className={`rounded-lg border px-3 py-2.5 text-left transition-colors disabled:opacity-60 ${
                    selected
                      ? "border-[var(--primary)] bg-[var(--primary)]/[0.08]"
                      : "border-[var(--border)] hover:bg-[var(--muted)]/40"
                  }`}
                >
                  <span className="flex items-center gap-2 text-[13px] font-medium text-[var(--foreground)]">
                    <span
                      aria-hidden
                      className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border ${
                        selected
                          ? "border-[var(--primary)] bg-[var(--primary)] text-[var(--primary-foreground)]"
                          : "border-[var(--border)]"
                      }`}
                    >
                      {selected && (
                        <svg
                          viewBox="0 0 12 12"
                          className="h-3 w-3"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2"
                        >
                          <path d="M2.5 6.2 4.8 8.5 9.5 3.8" />
                        </svg>
                      )}
                    </span>
                    {t(option.labelKey)}
                  </span>
                  <span className="mt-1 block text-[11.5px] leading-snug text-[var(--muted-foreground)]">
                    {option.description}
                  </span>
                </button>
              );
            })}
          </div>
          {!hasTypes && (
            <p className="mt-1.5 text-[12px] text-[var(--destructive)]">
              Select at least one question type.
            </p>
          )}
        </fieldset>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-[var(--destructive)]/25 bg-[var(--destructive)]/5 p-4 text-sm"
        >
          <AlertCircle size={16} className="mt-0.5 shrink-0 text-[var(--destructive)]" />
          <div className="min-w-0">
            <div className="font-medium">Generation failed</div>
            <p className="mt-1 break-words text-[13px] leading-relaxed text-[var(--muted-foreground)]">
              {error}
            </p>
            <p className="mt-1.5 text-[12px] text-[var(--muted-foreground)]">
              {t("Try again")} or adjust the topic and settings. A configured
              language model is required.
            </p>
          </div>
        </div>
      )}

      {generating && (
        <div
          role="status"
          className="flex flex-wrap items-center gap-3 rounded-xl border border-[var(--border)] bg-[var(--card)] px-4 py-3 text-sm"
        >
          <Loader2 size={16} className="animate-spin text-[var(--primary)]" />
          <span className="font-medium">{t("Generating...")}</span>
          <span className="text-xs text-[var(--muted-foreground)]">
            Building {count} question{count === 1 ? "" : "s"} from your topic
            {elapsed > 0 ? ` · ${elapsed}s` : ""}. This can take a minute or two
            on a local model.
          </span>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          disabled={generating}
          className={pageActionClass("secondary")}
        >
          {t("Cancel")}
        </button>
        <button
          type="submit"
          disabled={!canSubmit}
          className={pageActionClass("primary")}
        >
          {generating ? (
            <>
              <Loader2 size={14} className="animate-spin" />
              {t("Generating...")}
            </>
          ) : (
            <>
              <Sparkles size={14} />
              Generate quiz
            </>
          )}
        </button>
      </div>
      </form>
    </div>
  );
}
