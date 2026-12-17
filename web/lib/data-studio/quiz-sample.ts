import { getQuiz, listQuizzes } from "@/lib/quiz-studio-api";
import { MAX_DATA_ROWS } from "./parse";
import type { DataTable } from "./types";

/**
 * "Load my quiz scores" sample.
 *
 * Reads the existing Quiz Studio endpoints (GET /api/quizzes and
 * GET /api/quizzes/:id), which only read stored records. No language model,
 * grading, or AI Visualize capability is involved; all aggregation into a flat
 * table happens here in the browser.
 */
export const QUIZ_SAMPLE_COLUMNS = [
  "Quiz",
  "Topic",
  "Completed",
  "Percent",
  "Score",
  "Total",
  "Attempt",
  "Duration (s)",
] as const;

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** `completed_at` is Unix seconds (see quiz_studio grading). Format in local
 *  time without locale APIs so the column stays stable and sortable. */
export function formatAttemptDate(timestampSeconds: number): string {
  if (!Number.isFinite(timestampSeconds) || timestampSeconds <= 0) return "";
  const date = new Date(timestampSeconds * 1000);
  if (Number.isNaN(date.getTime())) return "";
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())} ${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
}

export async function loadQuizScoresTable(): Promise<DataTable> {
  const { items } = await listQuizzes();
  const withAttempts = items.filter((item) => item.attempt_count > 0);
  if (withAttempts.length === 0) {
    throw new Error(
      "No quiz attempts yet. Finish a quiz in Quiz Studio, then load your scores here.",
    );
  }

  const details = await Promise.all(withAttempts.map((item) => getQuiz(item.id)));
  const rows: string[][] = [];
  for (const quiz of details) {
    const attempts = [...quiz.attempts].sort(
      (left, right) => left.completed_at - right.completed_at,
    );
    attempts.forEach((attempt, index) => {
      rows.push([
        quiz.title || "Untitled quiz",
        quiz.topic || "",
        formatAttemptDate(attempt.completed_at),
        String(attempt.percent),
        String(attempt.score),
        String(attempt.total),
        String(index + 1),
        String(Math.round(attempt.duration_seconds)),
      ]);
    });
  }

  if (rows.length === 0) {
    throw new Error("No quiz attempts were found for your saved quizzes.");
  }

  return {
    columns: [...QUIZ_SAMPLE_COLUMNS],
    rows: rows.slice(0, MAX_DATA_ROWS),
  };
}
