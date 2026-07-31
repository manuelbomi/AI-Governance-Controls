"""Lightweight, rule-based sensitivity classification for prompts/documents.

This module flags text as containing personally identifiable information
(PII), financial data, confidential/business-sensitive content, or none of
the above (public). It relies on regular expressions and keyword lists --
deliberately simple and fully offline/dependency-free.

Production note: a real deployment should layer in a proper NLP/PII
detection engine (for example, Microsoft Presidio, or a hosted DLP/PII
service) for named-entity recognition, locale-aware pattern coverage, and
lower false-negative rates. This module is a reference implementation
intended to demonstrate the *shape* of a classification and redaction
pipeline, not to be a production-grade detector on its own.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum


class SensitivityCategory(str, Enum):
    """Categories a span of text (or a document overall) can be classified as."""

    PII = "PII"
    FINANCIAL = "FINANCIAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    PUBLIC = "PUBLIC"


@dataclass(frozen=True)
class MatchSpan:
    """A single regex/keyword match found in the source text."""

    category: SensitivityCategory
    label: str
    start: int
    end: int
    matched_text: str


@dataclass
class ClassificationResult:
    """Structured output of :func:`classify_text`."""

    categories: set[SensitivityCategory]
    spans: list[MatchSpan] = field(default_factory=list)
    redacted_text: str = ""

    @property
    def highest_sensitivity(self) -> SensitivityCategory:
        """Return the most sensitive category present, PII > FINANCIAL > CONFIDENTIAL > PUBLIC."""
        for category in (
            SensitivityCategory.PII,
            SensitivityCategory.FINANCIAL,
            SensitivityCategory.CONFIDENTIAL,
        ):
            if category in self.categories:
                return category
        return SensitivityCategory.PUBLIC

    @property
    def is_sensitive(self) -> bool:
        """True if any category other than PUBLIC was detected."""
        return self.highest_sensitivity != SensitivityCategory.PUBLIC


# --- Pattern definitions -----------------------------------------------------

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# Matches common US phone number formats: (555) 123-4567, 555-123-4567,
# 555.123.4567, +1 555 123 4567.
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}(?!\d)"
)

# SSN-like pattern: 3-2-4 digit groups, e.g. 123-45-6789.
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")

# Credit-card-like pattern: 13-19 digits, optionally grouped in 4s with
# spaces/dashes. Not a full Luhn check -- this is a heuristic flag, not a
# validator.
_CREDIT_CARD_RE = re.compile(
    r"\b(?:\d[ -]?){13,19}\b"
)

# Bank account / routing-like pattern: a labeled 8-17 digit sequence.
_ACCOUNT_RE = re.compile(
    r"\b(?:account|acct|routing)[\s#:]*\d{8,17}\b", re.IGNORECASE
)

# Very simple "name-like" heuristic: two consecutive capitalized words
# preceded by a personal-data cue word. This intentionally has a narrow
# trigger to keep the false-positive rate manageable for a heuristic
# detector; a real NER model would replace this entirely.
_NAME_CUE_RE = re.compile(
    r"\b(?:name is|name:|patient|client|employee|contact)\s+"
    r"([A-Z][a-z]+(?:\s[A-Z][a-z]+){0,2})"
)

_FINANCIAL_KEYWORDS = (
    "invoice",
    "wire transfer",
    "bank statement",
    "tax return",
    "w-2",
    "1099",
    "iban",
    "swift code",
    "salary",
    "compensation",
)

_CONFIDENTIAL_KEYWORDS = (
    "confidential",
    "internal only",
    "do not distribute",
    "trade secret",
    "attorney-client",
    "privileged and confidential",
    "nda",
    "non-disclosure",
    "unreleased",
    "material non-public",
)


def _find_regex_spans(
    pattern: re.Pattern[str], text: str, category: SensitivityCategory, label: str
) -> list[MatchSpan]:
    return [
        MatchSpan(
            category=category,
            label=label,
            start=m.start(),
            end=m.end(),
            matched_text=m.group(0),
        )
        for m in pattern.finditer(text)
    ]


def _find_keyword_spans(
    keywords: tuple[str, ...], text: str, category: SensitivityCategory, label: str
) -> list[MatchSpan]:
    lowered = text.lower()
    spans: list[MatchSpan] = []
    for keyword in keywords:
        start = 0
        while True:
            idx = lowered.find(keyword, start)
            if idx == -1:
                break
            spans.append(
                MatchSpan(
                    category=category,
                    label=label,
                    start=idx,
                    end=idx + len(keyword),
                    matched_text=text[idx : idx + len(keyword)],
                )
            )
            start = idx + len(keyword)
    return spans


def classify_text(text: str) -> ClassificationResult:
    """Classify a block of text (prompt, document, chat turn) for sensitivity.

    Detects PII (emails, phone numbers, SSN-like numbers, simple name cues),
    financial data (account/card-like numbers, financial keywords), and
    confidential/business-sensitive keywords. Any text that matches none of
    these is classified as PUBLIC.

    Args:
        text: The raw text to classify.

    Returns:
        A :class:`ClassificationResult` containing all categories detected,
        the individual matched spans, and a redacted copy of the input with
        every matched span replaced by ``[REDACTED:<LABEL>]``.
    """
    spans: list[MatchSpan] = []

    spans += _find_regex_spans(_EMAIL_RE, text, SensitivityCategory.PII, "EMAIL")
    spans += _find_regex_spans(_PHONE_RE, text, SensitivityCategory.PII, "PHONE")
    spans += _find_regex_spans(_SSN_RE, text, SensitivityCategory.PII, "SSN")

    for match in _NAME_CUE_RE.finditer(text):
        spans.append(
            MatchSpan(
                category=SensitivityCategory.PII,
                label="NAME",
                start=match.start(1),
                end=match.end(1),
                matched_text=match.group(1),
            )
        )

    # Financial: account/card-like numbers and financial keywords.
    spans += _find_regex_spans(_ACCOUNT_RE, text, SensitivityCategory.FINANCIAL, "ACCOUNT_NUMBER")
    for match in _CREDIT_CARD_RE.finditer(text):
        digits_only = re.sub(r"[ -]", "", match.group(0))
        if len(digits_only) >= 13:
            spans.append(
                MatchSpan(
                    category=SensitivityCategory.FINANCIAL,
                    label="CARD_NUMBER",
                    start=match.start(),
                    end=match.end(),
                    matched_text=match.group(0),
                )
            )
    spans += _find_keyword_spans(
        _FINANCIAL_KEYWORDS, text, SensitivityCategory.FINANCIAL, "FINANCIAL_KEYWORD"
    )

    spans += _find_keyword_spans(
        _CONFIDENTIAL_KEYWORDS, text, SensitivityCategory.CONFIDENTIAL, "CONFIDENTIAL_KEYWORD"
    )

    # Resolve overlaps (e.g. an SSN-like span nested in a longer card-like
    # span) by sorting and dropping spans fully contained in an
    # earlier-starting, higher-priority span.
    spans.sort(key=lambda s: (s.start, -(s.end - s.start)))
    resolved: list[MatchSpan] = []
    for span in spans:
        if any(span.start >= r.start and span.end <= r.end for r in resolved):
            continue
        resolved.append(span)
    resolved.sort(key=lambda s: s.start)

    categories = {span.category for span in resolved}

    redacted_text = _redact(text, resolved)

    return ClassificationResult(
        categories=categories or {SensitivityCategory.PUBLIC},
        spans=resolved,
        redacted_text=redacted_text,
    )


def _redact(text: str, spans: list[MatchSpan]) -> str:
    """Replace each matched span with a ``[REDACTED:<LABEL>]`` marker."""
    if not spans:
        return text
    pieces: list[str] = []
    cursor = 0
    for span in spans:
        pieces.append(text[cursor : span.start])
        pieces.append(f"[REDACTED:{span.label}]")
        cursor = span.end
    pieces.append(text[cursor:])
    return "".join(pieces)
