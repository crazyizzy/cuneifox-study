import { apiUrl, requestJson } from "@/shared/api/client";
import type { QuizQuestion } from "@/lib/quiz-types";

/** Quiz Studio's canonical question types (same shape the chat quiz renders). */
export type QuizStudioQuestionType = "choice" | "concept" | "short_answer";

export type QuizStudioDifficulty = "easy" | "medium" | "hard" | "mixed";

export type QuizStudioQuestion = QuizQuestion & {
  question_type: QuizStudioQuestionType;
  /** Set to "math" on local math drills for equivalent-answer checking. */
  answer_check?: string;
};

export interface QuizScoreSummary {
  score: number;
  total: number;
  percent: number;
  completed_at: number;
}

export interface QuizAttemptAnswer {
  question_id: string;
  answer: string;
  is_correct: boolean;
  correct_answer: string;
}

export interface QuizAttempt {
  id: string;
  quiz_id?: string;
  started_at: number;
  completed_at: number;
  duration_seconds: number;
  score: number;
  total: number;
  percent: number;
  answers: QuizAttemptAnswer[];
}

export interface QuizSummary {
  id: string;
  title: string;
  topic: string;
  question_count: number;
  requested_count: number;
  difficulty: QuizStudioDifficulty | string;
  types: string[];
  created_at: number;
  updated_at: number;
  attempt_count: number;
  best: QuizScoreSummary | null;
  last: QuizScoreSummary | null;
}

export interface QuizDetail extends QuizSummary {
  questions: QuizStudioQuestion[];
  attempts: QuizAttempt[];
  notice: string;
}

export interface QuizListResponse {
  items: QuizSummary[];
  total: number;
}

export interface CreateQuizInput {
  topic: string;
  source_notes?: string;
  num_questions: number;
  difficulty: QuizStudioDifficulty;
  question_types: QuizStudioQuestionType[];
}

/** Families the deterministic, non-AI local math drill generator supports. */
export type LocalMathFamily =
  | "mixed"
  | "arithmetic"
  | "percentages"
  | "one_step"
  | "two_step"
  | "distributive"
  | "both_sides"
  | "quadratics";

export interface LocalMathQuizInput {
  family: LocalMathFamily;
  num_questions: number;
  difficulty: QuizStudioDifficulty;
  /** Omit for a random seed; reuse a returned notice seed to reproduce a set. */
  seed?: number;
}

export interface SaveAttemptInput {
  answers: { question_id: string; answer: string }[];
  started_at?: number;
  duration_seconds?: number;
}

export interface SaveAttemptResponse {
  attempt: QuizAttempt;
  quiz: QuizSummary;
}

/** Result of building a LaTeX/PDF score report on the backend. */
export interface QuizScorePdfReport {
  kind: "quiz" | "combined";
  quiz_id: string | null;
  title: string;
  quiz_count: number;
  attempts: number;
  include_details: boolean;
  ok: boolean;
  pdf_available: boolean;
  error: string;
  tex_path: string;
  pdf_path: string | null;
  generated_at: number;
  /** Relative GET path that downloads the PDF. */
  download_url: string;
  /** Relative GET path that downloads the LaTeX source. */
  tex_download_url: string;
}

/** localStorage key for the "Generate LaTeX score PDF" preference. */
export const QUIZ_AUTO_SCORE_PDF_KEY = "cuneifox.quizStudio.autoScorePdf";

const BASE = "/api/quizzes";

export function listQuizzes(): Promise<QuizListResponse> {
  return requestJson<QuizListResponse>(BASE, { cache: "no-store" });
}

export function getQuiz(quizId: string): Promise<QuizDetail> {
  return requestJson<QuizDetail>(`${BASE}/${encodeURIComponent(quizId)}`, {
    cache: "no-store",
  });
}

export function createQuiz(input: CreateQuizInput): Promise<QuizDetail> {
  return requestJson<QuizDetail>(BASE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

/** Generate + save a deterministic math drill set locally; no LLM is called. */
export function createLocalMathQuiz(
  input: LocalMathQuizInput,
): Promise<QuizDetail> {
  return requestJson<QuizDetail>(`${BASE}/local-math`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function deleteQuiz(quizId: string): Promise<{ deleted: boolean; id: string }> {
  return requestJson<{ deleted: boolean; id: string }>(
    `${BASE}/${encodeURIComponent(quizId)}`,
    { method: "DELETE" },
  );
}

export function saveQuizAttempt(
  quizId: string,
  input: SaveAttemptInput,
): Promise<SaveAttemptResponse> {
  return requestJson<SaveAttemptResponse>(
    `${BASE}/${encodeURIComponent(quizId)}/attempts`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
  );
}

export function generateQuizScorePdf(
  quizId: string,
  includeDetails = true,
): Promise<QuizScorePdfReport> {
  return requestJson<QuizScorePdfReport>(
    `${BASE}/${encodeURIComponent(quizId)}/score-pdf?include_details=${
      includeDetails ? "true" : "false"
    }`,
    { method: "POST" },
  );
}

export function generateCombinedScorePdf(): Promise<QuizScorePdfReport> {
  return requestJson<QuizScorePdfReport>(`${BASE}/reports/combined`, {
    method: "POST",
  });
}

/**
 * Trigger a browser download for a generated report.
 *
 * The API responds with ``Content-Disposition: attachment`` and a readable
 * filename, so a same-tab link starts the download without leaving the page.
 * Deliberately not ``target="_blank"``: opening a new tab after the async
 * generate request would be treated as a pop-up and blocked.
 */
export function openScoreReport(downloadUrl: string): void {
  const anchor = document.createElement("a");
  anchor.href = apiUrl(downloadUrl);
  anchor.rel = "noopener";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
}
