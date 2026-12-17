#!/usr/bin/env python3
"""Small, reproducible measurements for Cuneifox's deterministic paths.

Run from the repository root:

    python scripts/measure_cuneifox.py --iterations 10000

The script measures only local code. It does not need an API key, network
access, or a running model provider.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time

from cuneifox.local.feynman_feedback import analyze_feynman_feedback
from cuneifox.services.math_practice import FAMILIES, check_math_answer, generate_math_quiz


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return ordered[index]


def measure_feynman(iterations: int) -> dict:
    explanation = "It is when stuff happens because of the thing."
    kwargs = {
        "objective": "Osmosis",
        "covered": ["water moves across a semipermeable membrane"],
    }
    signature: str | None = None
    mismatches = 0
    timings: list[float] = []
    for _ in range(iterations):
        started = time.perf_counter_ns()
        result = analyze_feynman_feedback(explanation, **kwargs)
        timings.append((time.perf_counter_ns() - started) / 1_000_000)
        encoded = json.dumps(result, sort_keys=True, ensure_ascii=False)
        if signature is None:
            signature = encoded
        elif encoded != signature:
            mismatches += 1
    sample = analyze_feynman_feedback(explanation, **kwargs)
    return {
        "iterations": iterations,
        "identical_outputs": mismatches == 0,
        "mismatches": mismatches,
        "mean_ms": round(statistics.fmean(timings), 4),
        "median_ms": round(statistics.median(timings), 4),
        "p95_ms": round(_percentile(timings, 0.95), 4),
        "sample_score": sample["score"],
        "sample_band": sample["band"],
        "sample_weaknesses": [item["code"] for item in sample["weaknesses"]],
    }


def measure_math(seeds: int, count: int) -> dict:
    total = 0
    deterministic_mismatches = 0
    checker_failures = 0
    started = time.perf_counter()
    for seed in range(1, seeds + 1):
        for family in FAMILIES:
            first = generate_math_quiz(family=family, count=count, seed=seed)
            second = generate_math_quiz(family=family, count=count, seed=seed)
            if first["questions"] != second["questions"]:
                deterministic_mismatches += 1
            for question in first["questions"]:
                total += 1
                answer = question["correct_answer"]
                if not check_math_answer(answer, answer):
                    checker_failures += 1
    elapsed = time.perf_counter() - started
    return {
        "seeds": seeds,
        "families": len(FAMILIES),
        "questions_per_set": count,
        "questions_checked": total,
        "deterministic_mismatches": deterministic_mismatches,
        "checker_failures": checker_failures,
        "elapsed_seconds": round(elapsed, 3),
        "questions_per_second": round(total / elapsed, 1) if elapsed else 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=10_000)
    parser.add_argument("--math-seeds", type=int, default=20)
    parser.add_argument("--math-questions", type=int, default=15)
    args = parser.parse_args()
    print(
        json.dumps(
            {
                "deterministic_feynman_feedback": measure_feynman(args.iterations),
                "deterministic_math_drills": measure_math(
                    args.math_seeds, args.math_questions
                ),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
