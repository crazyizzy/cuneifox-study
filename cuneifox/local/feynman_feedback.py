"""Deterministic clarity diagnostics for Feynman-style explanations.

This is a local-first signal, not a grading authority. It runs in-process with
no model or network call and answers a narrow question: when a learner's
explanation falls short, what does the text itself show was weak? The mastery
gate still belongs to the server's semantic assessment; the tutor receives this
diagnosis alongside the failed verdict so it can teach the named gap directly.

The output is deliberately deterministic: identical input, objective and source
facets always produce the same score and ordered weakness list.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

FEEDBACK_VERSION = 1

_LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[-'][A-Za-z0-9]+)*")
_CJK_CHAR = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_SENTENCE_BREAK = re.compile(r"[.!?。！？]+")

_STOPWORDS = frozenset(
    """
    a about above across after again against all almost alone along already also
    although always among an and another any anyone anything are around as at be
    because been before behind below beside between both but by can cannot could
    did do does doing done down during each either else enough even ever every
    everyone everything few first for from further get gets given gives go goes
    going got had has have having he her here hers herself him himself his how
    however i if important in information into is it its itself just keep keeps
    kind kinds know knows last less let lets like look looks made main make makes
    many may me might more most much must my myself near need needs neither never
    new next no none not nothing now of off often on once one only or other
    others our ours ourselves out over own part parts per perhaps put quite
    rather really right said same say says see seem seems several shall she
    should show shows similar simple simply since so some someone something
    sometimes specific still such take takes tell tells than that the their
    theirs them themselves then there these they thing things think this those
    though thought three through thus to together too try two under until up
    upon us use used uses using usually very via want wants was way ways we well
    were what whatever when where whether which while who whom whose why will
    with within without work works would year years yet you your yours yourself
    describe describes define defines explain explains cover covers state states
    mention mentions discuss discusses outline outlines detail details process
    processes step steps example examples called call calls form forms type
    types basic common different general key meaning mean means mean that lead
    leads caus cause causes caused result results result in depend depends
    required require requires through using use makes make make up
    """.split()
)

_MECHANISM_EN = re.compile(
    r"\b(?:because|since|therefore|thus|hence|mean|means|mean that|"
    r"lead(?:s)? to|caus(?:e|es|ed)|result(?:s)? in|depend(?:s)? on|"
    r"require(?:s)?|if|when|so that|so)\b",
    re.IGNORECASE,
)
_EXAMPLE_EN = re.compile(
    r"\b(?:for example|for instance|e\.g\.|such as|imagine|suppose|"
    r"consider|analogy|like a|take .+ for example)\b",
    re.IGNORECASE,
)
_VAGUE_EN = re.compile(
    r"\b(?:stuff|things?|something|whatever|somehow|basically|just works|"
    r"or whatever|etc)\b",
    re.IGNORECASE,
)
_HEDGE_EN = re.compile(
    r"\b(?:maybe|perhaps|probably|possibly|i think|i guess|not sure|"
    r"kind of|sort of)\b",
    re.IGNORECASE,
)

_MECHANISM_ZH = re.compile(r"因为|所以|因此|由于|意味着|导致|从而|使得|如果|当|只要|取决于|需要|通过")
_EXAMPLE_ZH = re.compile(r"例如|比如|举例|想象|设想|假设|以.{1,12}为例")
_VAGUE_ZH = re.compile(r"东西|之类|什么的|大概|反正|好像|之类的")
_HEDGE_ZH = re.compile(r"可能|也许|大概|我觉得|我不确定|好像|差不多")

_FLAG_ORDER = (
    "too_brief",
    "missing_terms",
    "no_mechanism",
    "no_example",
    "vague_language",
    "hedging",
    "repetitive",
)
_FLAG_LABELS = {
    "too_brief": "Too brief",
    "missing_terms": "Missing key terms",
    "no_mechanism": "No mechanism or relationship",
    "no_example": "No concrete example",
    "vague_language": "Vague wording",
    "hedging": "Hedged explanation",
    "repetitive": "Repetitive wording",
}
_FLAG_PENALTY = {
    "too_brief": 30,
    "no_mechanism": 20,
    "no_example": 10,
    "vague_language": 10,
    "hedging": 10,
    "repetitive": 10,
}


def _forms(word: str) -> set[str]:
    """Small, deterministic set of inflection variants used for term matching."""
    forms = {word}
    if word.endswith("ies") and len(word) > 4:
        forms.add(word[:-3] + "y")
    if word.endswith("es") and len(word) > 4:
        forms.add(word[:-2])
    if word.endswith("s") and len(word) > 3 and not word.endswith("ss"):
        forms.add(word[:-1])
    if word.endswith("ing") and len(word) > 5:
        stem = word[:-3]
        forms.add(stem)
        forms.add(stem + "e")
    if word.endswith("ed") and len(word) > 4:
        stem = word[:-2]
        forms.add(stem)
        forms.add(stem + "e")
    return forms


def _effective_word_count(text: str) -> tuple[int, int]:
    """Return (word_count, sentence_count); each CJK character counts once."""
    latin = _LATIN_WORD.findall(text)
    cjk = _CJK_CHAR.findall(text)
    count = len(latin) + len(cjk)
    sentences = [part for part in _SENTENCE_BREAK.split(text) if part.strip()]
    return count, max(1, len(sentences))


def _candidate_terms(objective: str, covered: Iterable[str]) -> list[str]:
    """Concepts worth checking, taken from the objective and covered facets."""
    texts = [(str(objective or ""), 3.0)]
    for item in covered:
        text = str(item or "").strip()
        if text:
            texts.append((text, 1.5))
    weights: dict[str, float] = {}
    first_seen: dict[str, int] = {}
    display: dict[str, str] = {}
    order = 0
    for text, weight in texts:
        for match in _LATIN_WORD.finditer(text):
            raw = match.group(0)
            word = raw.lower()
            order += 1
            if len(word) < 4 and not (raw.isupper() and len(raw) >= 2):
                continue
            if word in _STOPWORDS:
                continue
            weights[word] = weights.get(word, 0.0) + weight
            first_seen.setdefault(word, order)
            display.setdefault(word, raw if raw.isupper() else word)
    # Prefer terms named by the objective, then the most repeated and earliest.
    ranked = sorted(weights, key=lambda item: (-weights[item], first_seen[item], item))
    return [display[word] for word in ranked[:8]]


def _count(regex: re.Pattern[str], text: str) -> int:
    return len(regex.findall(text))


def _band(score: int) -> str:
    if score >= 80:
        return "clear"
    if score >= 55:
        return "developing"
    return "needs_work"


def analyze_feynman_feedback(
    explanation: str,
    *,
    objective: str = "",
    covered: Iterable[str] = (),
) -> dict[str, Any]:
    """Return a deterministic clarity diagnosis for *explanation*.

    ``covered`` contains the source facets the assessment was allowed to grade;
    those terms plus the objective name are the only vocabulary we ask the
    learner to have used. Extra knowledge the learner supplies is never
    penalized.
    """

    text = str(explanation or "").strip()
    word_count, sentence_count = _effective_word_count(text)
    lower = text.lower()

    expected_terms = _candidate_terms(objective, covered)
    learner_forms: set[str] = set()
    for match in _LATIN_WORD.finditer(text):
        learner_forms.update(_forms(match.group(0).lower()))
    missing_terms = [
        term for term in expected_terms if not (_forms(term.lower()) & learner_forms)
    ]
    coverage = (
        (len(expected_terms) - len(missing_terms)) / len(expected_terms)
        if expected_terms
        else 1.0
    )

    mechanisms = _count(_MECHANISM_EN, lower) + _count(_MECHANISM_ZH, text)
    examples = _count(_EXAMPLE_EN, lower) + _count(_EXAMPLE_ZH, text)
    vague = _count(_VAGUE_EN, lower) + _count(_VAGUE_ZH, text)
    hedge = _count(_HEDGE_EN, lower) + _count(_HEDGE_ZH, text)
    content_words = [
        match.group(0).lower()
        for match in _LATIN_WORD.finditer(text)
        if match.group(0).lower() not in _STOPWORDS
    ]
    repetitive = (
        len(content_words) >= 20
        and len(set(content_words)) / len(content_words) < 0.4
    )

    flags: dict[str, dict[str, Any]] = {}
    if word_count < 20:
        flags["too_brief"] = {
            "detail": f"Only {word_count} effective words; the explanation needs enough detail to show understanding.",
        }
    if expected_terms and coverage < 0.7 and missing_terms:
        flags["missing_terms"] = {
            "detail": "The explanation never mentions: " + ", ".join(missing_terms) + ".",
            "terms": missing_terms,
        }
    if mechanisms == 0:
        flags["no_mechanism"] = {
            "detail": "It says what the idea is without explaining how or why it works (because, leads to, depends on, means).",
        }
    if examples == 0:
        flags["no_example"] = {
            "detail": "No concrete example, analogy or imagined case was given.",
        }
    if vague >= 2:
        flags["vague_language"] = {
            "detail": f"Vague wording appears {vague} times (for example: stuff, something, basically).",
        }
    if hedge >= 2:
        flags["hedging"] = {
            "detail": f"Uncertain wording appears {hedge} times (for example: maybe, I think, probably).",
        }
    if repetitive:
        flags["repetitive"] = {
            "detail": "Many content words repeat; the explanation uses limited vocabulary.",
        }

    deductions = sum(_FLAG_PENALTY.get(code, 0) for code in flags)
    if "missing_terms" in flags:
        deductions += round(35 * (1.0 - coverage))
    score = max(0, 100 - deductions)
    ordered = [
        {
            "code": code,
            "label": _FLAG_LABELS[code],
            **flags[code],
        }
        for code in _FLAG_ORDER
        if code in flags
    ]
    band = _band(score)
    summary = f"Clarity check {score}/100 ({band})"
    if ordered:
        summary += ": " + "; ".join(item["label"] for item in ordered)
    else:
        summary += "."

    return {
        "version": FEEDBACK_VERSION,
        "score": score,
        "band": band,
        "weaknesses": ordered,
        "expected_terms": expected_terms,
        "missing_terms": missing_terms,
        "term_coverage": round(coverage, 3) if expected_terms else None,
        "word_count": word_count,
        "sentence_count": sentence_count,
        "summary": summary,
    }


__all__ = ["FEEDBACK_VERSION", "analyze_feynman_feedback"]
