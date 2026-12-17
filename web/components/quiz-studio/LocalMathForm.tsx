"use client";

import { useId, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { AlertCircle, Calculator, Loader2 } from "lucide-react";
import { pageActionClass } from "@/components/layout/FeaturePage";
import {
  createLocalMathQuiz,
  type LocalMathFamily,
  type QuizDetail,
  type QuizStudioDifficulty,
} from "@/lib/quiz-studio-api";
import { QUIZ_STUDIO_DIFFICULTIES } from "./quiz-runner-utils";

const MAX_QUESTIONS = 15;
const MAX_SAFE_SEED = Number.MAX_SAFE_INTEGER;

const FAMILY_OPTIONS: readonly {
  value: LocalMathFamily;
  label: string;
  description: string;
}[] = [
  {
    value: "mixed",
    label: "Mixed review",
    description: "A little of every drill type in one set.",
  },
  {
    value: "arithmetic",
    label: "Arithmetic",
    description: "Add, subtract, multiply, divide, and order of operations.",
  },
  {
    value: "percentages",
    label: "Percentages",
    description: "Percent of a number, percent change, and reverse percent.",
  },
  {
    value: "one_step",
    label: "One-step equations",
    description: "Solve x + a = b, ax = b, and x/a = b.",
  },
  {
    value: "two_step",
    label: "Two-step equations",
    description: "Solve equations in the form ax + b = c.",
  },
  {
    value: "distributive",
    label: "Distributive property",
    description: "Solve a(x + b) = c and a(x + b) + d = e.",
  },
  {
    value: "both_sides",
    label: "Variables on both sides",
    description: "Solve equations with x on both sides.",
  },
  {
    value: "quadratics",
    label: "Factorable quadratics",
    description: "Solve x^2 + bx + c = 0 by factoring.",
  },
];

const FIELD_CLASS =
  "w-full rounded-lg border border-[var(--border)] bg-[var(--background)] px-3 py-2 text-sm text-[var(--foreground)] outline-none transition-colors placeholder:text-[var(--muted-foreground)] focus:border-[var(--primary)] disabled:opacity-60";
const LABEL_CLASS = "text-[13px] font-medium text-[var(--foreground)]";
const HINT_CLASS = "mt-1 text-[12px] leading-relaxed text-[var(--muted-foreground)]";

export default function LocalMathForm({
  onCreated,
  onCancel,
}: {
  onCreated: (quiz: QuizDetail) => void;
  onCancel: () => void;
}) {
  const { t } = useTranslation();
  const countId = useId();
  const seedId = useId();
  const [family, setFamily] = useState<LocalMathFamily>("mixed");
  const [count, setCount] = useState(10);
  const [difficulty, setDifficulty] = useState<QuizStudioDifficulty>("medium");
  const [seed, setSeed] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");

  const difficultyLabel = (value: QuizStudioDifficulty) =>
    value === "easy"
      ? t("Easy")
      : value === "medium"
        ? t("Medium")
        : value === "hard"
          ? t("Hard")
          : "Mixed";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (creating) return;
    let parsedSeed: number | undefined;
    const trimmedSeed = seed.trim();
    if (trimmedSeed) {
      if (!/^\d+$/.test(trimmedSeed) || !Number.isSafeInteger(Number(trimmedSeed))) {
        setError(
          `Seed must be a whole number up to ${MAX_SAFE_SEED}, or leave it blank for a random set.`,
        );
        return;
      }
      parsedSeed = Number(trimmedSeed);
    }
    setCreating(true);
    setError("");
    try {
      const quiz = await createLocalMathQuiz({
        family,
        num_questions: count,
        difficulty,
        ...(parsedSeed !== undefined ? { seed: parsedSeed } : {}),
      });
      onCreated(quiz);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setCreating(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div className="space-y-5 rounded-xl border border-[var(--border)] bg-[var(--card)] p-5 md:p-6">
        <div className="flex items-start gap-2.5 rounded-lg border border-[var(--border)] bg-[var(--muted)]/30 px-3.5 py-3 text-[12.5px] leading-relaxed text-[var(--muted-foreground)]">
          <Calculator
            size={16}
            className="mt-0.5 shrink-0 text-[var(--primary)]"
          />
          <div>
            <span className="font-medium text-[var(--foreground)]">
              No model calls and no internet needed.
            </span>{" "}
            Drills are built on this device by a deterministic math engine.
            Every answer is correct by construction and comes with worked
            steps. The same settings and seed always recreate the same set.
          </div>
        </div>

        <fieldset>
          <legend className={LABEL_CLASS}>Topic family</legend>
          <div className="mt-1.5 grid gap-2 sm:grid-cols-2">
            {FAMILY_OPTIONS.map((option) => {
              const selected = family === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={selected}
                  disabled={creating}
                  onClick={() => {
                    setFamily(option.value);
                    setError("");
                  }}
                  className={`rounded-lg border px-3 py-2.5 text-left transition-colors disabled:opacity-60 ${
                    selected
                      ? "border-[var(--primary)] bg-[var(--primary)]/[0.08]"
                      : "border-[var(--border)] hover:bg-[var(--muted)]/40"
                  }`}
                >
                  <span className="flex items-center gap-2 text-[13px] font-medium text-[var(--foreground)]">
                    <span
                      aria-hidden
                      className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border ${
                        selected
                          ? "border-[var(--primary)] bg-[var(--primary)]"
                          : "border-[var(--border)]"
                      }`}
                    >
                      {selected ? (
                        <span className="h-1.5 w-1.5 rounded-full bg-[var(--primary-foreground)]" />
                      ) : null}
                    </span>
                    {option.label}
                  </span>
                  <span className="mt-1 block text-[11.5px] leading-snug text-[var(--muted-foreground)]">
                    {option.description}
                  </span>
                </button>
              );
            })}
          </div>
        </fieldset>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label htmlFor={countId} className={LABEL_CLASS}>
              Number of questions
            </label>
            <input
              id={countId}
              type="number"
              min={1}
              max={MAX_QUESTIONS}
              value={count}
              disabled={creating}
              onChange={(event) => {
                const parsed = Number.parseInt(event.target.value, 10);
                setCount(
                  Number.isFinite(parsed)
                    ? Math.min(MAX_QUESTIONS, Math.max(1, parsed))
                    : 1,
                );
              }}
              className={`${FIELD_CLASS} mt-1.5`}
            />
            <p className={HINT_CLASS}>
              Between 1 and {MAX_QUESTIONS} questions.
            </p>
          </div>
          <div>
            <label htmlFor={seedId} className={LABEL_CLASS}>
              Seed{" "}
              <span className="font-normal text-[var(--muted-foreground)]">
                ({t("Optional")})
              </span>
            </label>
            <input
              id={seedId}
              type="text"
              inputMode="numeric"
              maxLength={19}
              value={seed}
              disabled={creating}
              onChange={(event) => {
                setSeed(event.target.value);
                setError("");
              }}
              placeholder="Leave blank for a random set"
              className={`${FIELD_CLASS} mt-1.5`}
            />
            <p className={HINT_CLASS}>
              Reuse a seed to get exactly the same questions again.
            </p>
          </div>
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
                  disabled={creating}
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
            Mixed cycles through easy, medium, and hard questions in one set.
          </p>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-[var(--destructive)]/25 bg-[var(--destructive)]/5 p-4 text-sm"
        >
          <AlertCircle
            size={16}
            className="mt-0.5 shrink-0 text-[var(--destructive)]"
          />
          <div className="min-w-0">
            <div className="font-medium">Could not create math drills</div>
            <p className="mt-1 break-words text-[13px] leading-relaxed text-[var(--muted-foreground)]">
              {error}
            </p>
            <p className="mt-1.5 text-[12px] text-[var(--muted-foreground)]">
              These drills are generated locally. Check the seed and settings,
              then try again.
            </p>
          </div>
        </div>
      )}

      {creating && (
        <div
          role="status"
          className="flex flex-wrap items-center gap-3 rounded-xl border border-[var(--border)] bg-[var(--card)] px-4 py-3 text-sm"
        >
          <Loader2 size={16} className="animate-spin text-[var(--primary)]" />
          <span className="font-medium">Building your drill set locally...</span>
          <span className="text-xs text-[var(--muted-foreground)]">
            {count} question{count === 1 ? "" : "s"} · no AI involved
          </span>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          disabled={creating}
          className={pageActionClass("secondary")}
        >
          {t("Cancel")}
        </button>
        <button
          type="submit"
          disabled={creating}
          className={pageActionClass("primary")}
        >
          {creating ? (
            <>
              <Loader2 size={14} className="animate-spin" />
              Creating...
            </>
          ) : (
            <>
              <Calculator size={14} />
              Create math drills
            </>
          )}
        </button>
      </div>
    </form>
  );
}
