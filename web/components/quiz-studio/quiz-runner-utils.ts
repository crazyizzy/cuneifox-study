import {
  isChoiceQuizQuestion,
  isConceptQuizQuestion,
  resolveChoiceAnswerKey,
  resolveConceptAnswer,
} from "@/lib/quiz-question-type";
import type {
  QuizStudioDifficulty,
  QuizStudioQuestion,
} from "@/lib/quiz-studio-api";

export const QUIZ_STUDIO_DIFFICULTIES: readonly QuizStudioDifficulty[] = [
  "easy",
  "medium",
  "hard",
  "mixed",
];

const ANSWER_PUNCTUATION =
  /^[\s.,;:!?。，；：！？、"'“”‘’()（）[\]【】{}]+|[\s.,;:!?。，；：！？、"'“”‘’()（）[\]【】{}]+$/g;

const MATH_TRAILING_PUNCTUATION = /[.!?]+$/;
const MATH_SPLIT_ANSWERS = /\s*(?:,|;|\bor\b|\band\b)\s*/i;
const MATH_ASSIGNMENT = /^([A-Za-z])\s*=/;
const MATH_FRACTION = /^([+-]?\d+)\s*\/\s*([+-]?\d+)$/;
const MATH_DECIMAL = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/;
const MATH_DECIMAL_PARTS = /^([+-]?)(?:(\d+)(?:\.(\d*))?|\.(\d+))$/;

interface MathRational {
  numerator: bigint;
  denominator: bigint;
}

function cleanMathText(value: unknown): string {
  let text = String(value ?? "").normalize("NFKC");
  text = text.replace(/[\u2212\u2013\u2014]/g, "-");
  text = text.trim().replace(/^\$+|\$+$/g, "").trim();
  return text.replace(MATH_TRAILING_PUNCTUATION, "").trim();
}

function trimMathPart(text: string): string {
  return text.trim().replace(MATH_TRAILING_PUNCTUATION, "").trim();
}

function splitMathAnswers(text: string): string[] {
  return text
    .split(MATH_SPLIT_ANSWERS)
    .map((part) => part.trim())
    .filter(Boolean);
}

function mathAssignmentVariable(parts: string[]): string {
  for (const part of parts) {
    const match = MATH_ASSIGNMENT.exec(part);
    if (match) return match[1];
  }
  return "";
}

function stripMathAssignment(part: string, variable: string): string {
  if (!variable) return part;
  const escaped = variable.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = new RegExp(`^(?:${escaped}\\s*=\\s*|=)\\s*`, "i");
  return part.replace(pattern, "").trim();
}

function normalizeMathRational(
  numerator: bigint,
  denominator: bigint,
): MathRational {
  return denominator < 0n
    ? { numerator: -numerator, denominator: -denominator }
    : { numerator, denominator };
}

function parseMathToken(token: string): MathRational | null {
  const text = token.trim();
  if (!text) return null;
  const fraction = MATH_FRACTION.exec(text);
  if (fraction) {
    const denominator = BigInt(fraction[2]);
    if (denominator === 0n) return null;
    return normalizeMathRational(BigInt(fraction[1]), denominator);
  }
  if (!MATH_DECIMAL.test(text)) return null;
  const match = MATH_DECIMAL_PARTS.exec(text);
  if (!match) return null;
  const sign = match[1] === "-" ? -1n : 1n;
  const whole = match[2] ?? "0";
  const fractional = match[3] ?? match[4] ?? "";
  const digits = `${whole}${fractional}`.replace(/^0+(?=\d)/, "") || "0";
  return normalizeMathRational(
    sign * BigInt(digits),
    10n ** BigInt(fractional.length),
  );
}

function mathRationalsEqual(a: MathRational, b: MathRational): boolean {
  return a.numerator * b.denominator === b.numerator * a.denominator;
}

function sameMathRationals(
  expected: MathRational[],
  given: MathRational[],
): boolean {
  if (expected.length !== given.length) return false;
  const remaining = [...given];
  for (const value of expected) {
    const index = remaining.findIndex((candidate) =>
      mathRationalsEqual(value, candidate),
    );
    if (index === -1) return false;
    remaining.splice(index, 1);
  }
  return true;
}

/**
 * Mirror of the backend's exact math answer checker (see
 * cuneifox/services/math_practice.py): accepts decimals/fractions, optional
 * "x =" prefixes, percentages, and multiple roots in any order without
 * evaluating user input.
 */
export function isMathAnswerCorrect(expected: unknown, given: unknown): boolean {
  let expectedText = cleanMathText(expected);
  const givenText = cleanMathText(given);
  if (!expectedText || !givenText) return false;

  const percent = expectedText.endsWith("%");
  if (percent) expectedText = expectedText.slice(0, -1).trim();
  const expectedRaw = splitMathAnswers(expectedText);
  if (expectedRaw.length === 0) return false;
  const variable = mathAssignmentVariable(expectedRaw);

  const expectedValues: MathRational[] = [];
  for (const part of expectedRaw) {
    let cleaned = trimMathPart(part);
    if (percent && cleaned.endsWith("%")) cleaned = cleaned.slice(0, -1).trim();
    cleaned = stripMathAssignment(cleaned, variable);
    const value = parseMathToken(cleaned);
    if (!value) return false;
    expectedValues.push(value);
  }

  const givenRaw = splitMathAnswers(givenText);
  if (givenRaw.length === 0) return false;
  const givenValues: MathRational[] = [];
  for (const part of givenRaw) {
    let cleaned = trimMathPart(part);
    if (percent && cleaned.endsWith("%")) cleaned = cleaned.slice(0, -1).trim();
    cleaned = stripMathAssignment(cleaned, variable);
    const value = parseMathToken(cleaned);
    if (!value) return false;
    givenValues.push(value);
  }

  return sameMathRationals(expectedValues, givenValues);
}

/**
 * Mirrors the backend's short-answer comparison so a question shows the same
 * feedback locally that the saved attempt is graded with.
 */
export function normalizeShortAnswer(value: string): string {
  return String(value ?? "")
    .normalize("NFKC")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim()
    .replace(ANSWER_PUNCTUATION, "");
}

export function isAnswerCorrect(
  question: QuizStudioQuestion,
  answer: string,
): boolean {
  const raw = String(answer ?? "").trim();
  if (!raw) return false;
  if (isChoiceQuizQuestion(question.question_type)) {
    const correct = resolveChoiceAnswerKey(
      question.correct_answer,
      question.options ?? null,
    );
    return Boolean(correct) && raw.toUpperCase() === correct;
  }
  if (isConceptQuizQuestion(question.question_type)) {
    const correct = resolveConceptAnswer(question.correct_answer);
    return Boolean(correct) && resolveConceptAnswer(raw) === correct;
  }
  if (String(question.answer_check ?? "").trim().toLowerCase() === "math") {
    return isMathAnswerCorrect(question.correct_answer, raw);
  }
  const expected = normalizeShortAnswer(question.correct_answer);
  return Boolean(expected) && normalizeShortAnswer(raw) === expected;
}

export function formatUserAnswer(
  question: QuizStudioQuestion,
  answer: string | undefined,
): string {
  const raw = String(answer ?? "").trim();
  if (!raw) return "";
  if (isChoiceQuizQuestion(question.question_type)) {
    const key = raw.toUpperCase();
    const label = question.options?.[key];
    return label ? `${key}. ${label}` : raw;
  }
  if (isConceptQuizQuestion(question.question_type)) {
    const value = resolveConceptAnswer(raw);
    if (value === "true") return "True";
    if (value === "false") return "False";
    return raw;
  }
  return raw;
}

export function formatCorrectAnswer(question: QuizStudioQuestion): string {
  if (isChoiceQuizQuestion(question.question_type)) {
    const key = resolveChoiceAnswerKey(
      question.correct_answer,
      question.options ?? null,
    );
    const label = key ? question.options?.[key] : undefined;
    return label ? `${key}. ${label}` : key || String(question.correct_answer ?? "");
  }
  if (isConceptQuizQuestion(question.question_type)) {
    const value = resolveConceptAnswer(question.correct_answer);
    if (value === "true") return "True";
    if (value === "false") return "False";
    return String(question.correct_answer ?? "");
  }
  return String(question.correct_answer ?? "");
}
