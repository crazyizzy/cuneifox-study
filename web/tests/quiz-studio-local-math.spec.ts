import { describe, expect, it } from "vitest";

import type { QuizStudioQuestion } from "../lib/quiz-studio-api";
import {
  isAnswerCorrect,
  isMathAnswerCorrect,
  normalizeShortAnswer,
} from "../components/quiz-studio/quiz-runner-utils";

function question(
  overrides: Partial<QuizStudioQuestion> = {},
): QuizStudioQuestion {
  return {
    question_id: "q_1",
    question: "Solve for x: 4x = 3.",
    question_type: "short_answer",
    correct_answer: "x = 3/4",
    explanation: "Divide both sides by 4.",
    ...overrides,
  };
}

describe("isMathAnswerCorrect", () => {
  it.each([
    ["12", "12", true],
    ["12", " 12.0 ", true],
    ["12", "24/2", true],
    ["12", "12a", false],
    ["3/4", "0.75", true],
    ["0.75", "3/4", true],
    ["-3/4", "−0.75", true],
    ["1/2", ".5", true],
    ["1/3", "0.333", false],
    ["1", "1/0", false],
    ["x = 3", "3", true],
    ["x = 3", "x=3", true],
    ["x = 3", "X = 3.0", true],
    ["x = 3", "3/1", true],
    ["x = 3", "x = 4", false],
    ["x = 3", "y = 3", false],
    ["x = 3/4", "0.75", true],
    ["x = 3/4", "x = 0.75", true],
    ["x = 2 or x = 3", "3, 2", true],
    ["x = 2 or x = 3", "x = 3, x = 2", true],
    ["x = 2 or x = 3", "2 and 3", true],
    ["x = 2 or x = 3", "2, 3, 4", false],
    ["x = 2 or x = 3", "2", false],
    ["x = 2 or x = 3", "2.5, 3", false],
    ["25%", "25", true],
    ["25%", "25%", true],
    ["25%", "25 %", true],
    ["25%", "0.25", false],
    ["25%", "24", false],
    ["20", "20%", false],
    ["3", "", false],
    ["3", null, false],
    ["3", "abc", false],
    ["3", "3 + 0", false],
    ["x = 5", "5.", true],
    ["3", "$3$", true],
  ])("compares %s with %s", (expected, given, want) => {
    expect(isMathAnswerCorrect(expected, given)).toBe(want);
  });
});

describe("isAnswerCorrect with local math drills", () => {
  it("uses the math checker only for marked questions", () => {
    expect(
      isAnswerCorrect(
        question({ correct_answer: "x = 3", answer_check: "math" }),
        "3",
      ),
    ).toBe(true);
    expect(
      isAnswerCorrect(
        question({ correct_answer: "x = 3", answer_check: "math" }),
        "x = 3",
      ),
    ).toBe(true);
    expect(
      isAnswerCorrect(
        question({ correct_answer: "x = 3", answer_check: "math" }),
        "4",
      ),
    ).toBe(false);
    expect(
      isAnswerCorrect(
        question({ correct_answer: "25%", answer_check: "math" }),
        "25",
      ),
    ).toBe(true);
    expect(
      isAnswerCorrect(
        question({
          correct_answer: "x = 2 or x = 5",
          answer_check: "math",
        }),
        "5, 2",
      ),
    ).toBe(true);
  });

  it("keeps exact short-answer matching for ordinary quizzes", () => {
    const plain = question({ correct_answer: "Paris" });
    expect(isAnswerCorrect(plain, "paris")).toBe(true);
    expect(isAnswerCorrect(plain, "x = Paris")).toBe(false);
    expect(normalizeShortAnswer("  Paris. ")).toBe("paris");
  });
});
