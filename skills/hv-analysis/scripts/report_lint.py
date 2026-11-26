#!/usr/bin/env python3
"""Static quality checks for hv-analysis final report Markdown."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


QUESTION_CARD_RE = re.compile(
    r'<div class="heuristic-card[^"]*">\s*'
    r'<div class="heuristic-label">(?P<label>.*?)</div>\s*'
    r'<div class="heuristic-body">(?P<body>.*?)</div>\s*'
    r"</div>",
    re.S,
)
H2_RE = re.compile(r"^##\s+(.+?)\s*$", re.M)
ARABIC_H2_RE = re.compile(r"^(?P<num>\d+)、")
CHINESE_H2_RE = re.compile(r"^[一二三四五六七八九十百]+[、.．]")
TERM_XREF_RE = re.compile(
    r'<a\s+class="term-xref"\s+href="#(?P<anchor>term-e\d+)">(?P<label>.*?)<sup>(?P<code>E\d+)</sup></a>',
    re.I | re.S,
)
TERM_ANCHOR_RE = re.compile(r'id="(?P<anchor>term-e\d+)"', re.I)

REQUIRED_READING_TYPES = [
    "标准/联盟",
    "厂商技术文档",
    "学术/arXiv/论文",
    "X/thread/公开讨论",
    "podcast/interview/talk",
]


@dataclass(frozen=True)
class LintError:
    code: str
    message: str

    def format(self) -> str:
        return f"{self.code}: {self.message}"


def lint_heuristic_questions(text: str) -> list[LintError]:
    errors: list[LintError] = []

    for index, match in enumerate(QUESTION_CARD_RE.finditer(text), start=1):
        body = _strip_html(match.group("body")).strip()
        first_question_mark = _first_question_mark_position(body)

        if first_question_mark == -1 or not body.endswith(("?", "？")):
            errors.append(
                LintError(
                    "HVQ001",
                    f"heuristic card {index} must end as a question: {body[:80]}",
                )
            )
            continue

        if first_question_mark != len(body) - 1:
            errors.append(
                LintError(
                    "HVQ002",
                    f"heuristic card {index} contains declarative tail after question mark",
                )
            )

    return errors


def lint_heading_sequence(text: str) -> list[LintError]:
    errors: list[LintError] = []
    expected = 1

    for title in H2_RE.findall(text):
        stripped = title.strip()

        if CHINESE_H2_RE.match(stripped):
            errors.append(LintError("HVH001", f"H2 uses Chinese numbering: {stripped}"))
            continue

        match = ARABIC_H2_RE.match(stripped)
        if not match:
            continue

        actual = int(match.group("num"))
        if actual != expected:
            errors.append(
                LintError(
                    "HVH002",
                    f"H2 numbering expected {expected}、 but found {actual}、: {stripped}",
                )
            )
        expected = actual + 1

    return errors


def lint_term_xrefs(text: str, required_terms: list[str] | None = None) -> list[LintError]:
    errors: list[LintError] = []
    required_terms = required_terms or []
    anchors = {anchor.lower() for anchor in TERM_ANCHOR_RE.findall(text)}

    for match in TERM_XREF_RE.finditer(text):
        anchor = match.group("anchor").lower()
        if anchor not in anchors:
            errors.append(
                LintError("HVT002", f"term reference points to missing glossary anchor: {anchor}")
            )

    for term in required_terms:
        if term in text and not _term_has_xref(text, term):
            errors.append(
                LintError("HVT001", f"required term appears without term-xref marker: {term}")
            )

    return errors


def lint_extension_reading(text: str) -> list[LintError]:
    missing = [item for item in REQUIRED_READING_TYPES if item not in text]
    if not missing:
        return []

    return [
        LintError(
            "HVR001",
            "extension reading missing required learning-path types: " + ", ".join(missing),
        )
    ]


def lint_text(text: str, required_terms: list[str] | None = None) -> list[str]:
    errors: list[LintError] = []
    errors.extend(lint_heuristic_questions(text))
    errors.extend(lint_heading_sequence(text))
    errors.extend(lint_term_xrefs(text, required_terms=required_terms))
    errors.extend(lint_extension_reading(text))
    return [error.format() for error in errors]


def _first_question_mark_position(text: str) -> int:
    positions = [pos for pos in (text.find("？"), text.find("?")) if pos != -1]
    return min(positions) if positions else -1


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)


def _term_has_xref(text: str, term: str) -> bool:
    for match in TERM_XREF_RE.finditer(text):
        label = _strip_html(match.group("label"))
        if term in label:
            return True
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("markdown", type=Path)
    parser.add_argument(
        "--required-term",
        action="append",
        default=[],
        help="Term that must be marked with term-xref when present. Repeatable.",
    )
    args = parser.parse_args(argv)

    text = args.markdown.read_text(encoding="utf-8")
    errors = lint_text(text, required_terms=args.required_term)
    for error in errors:
        print(error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
