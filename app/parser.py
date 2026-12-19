
"""Deterministic document parser for Context War records."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field, replace
from typing import Any

CRITERIA: dict[str, tuple[str, ...]] = {
    "cgpa": (
        r"\bcgpa\b",
        r"\bgrade point average\b",
        r"\bcumulative grade point average\b",
    ),
    "backlogs": (
        r"\b(?:active )?backlogs?\b",
        r"\barrears?\b",
        r"\bbacklog\b",
    ),
}

INFORMAL_MARKERS = (
    "chat", "whatsapp", "i heard", "rumour", "rumor", "forwarded"
)

REFERENCE_RE = re.compile(
    r"\b(?:(?:supersedes?|replaces?|corrects?|amends?)\s+(?:record\s+)?|(?:correction|corrected record)\s+(?:to|of)\s+)([A-Z][\w-]*)\b",
    re.I,
)


@dataclass
class ParsedRecord:
    id: str
    kind: str = "other"
    authority: str = "official"
    version: str = "unknown"
    subject: str | None = None
    criterion: str = "other"
    value: Any = None
    operator: str | None = None
    references: list[str] = field(default_factory=list)
    position: int = 0
    date: str | None = None
    text: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _get(document: Any, key: str, default: Any = None) -> Any:
    if isinstance(document, dict):
        return document.get(key, default)
    return getattr(document, key, default)


def _criterion(text: str) -> str:
    lowered = text.lower()
    for name, patterns in CRITERIA.items():
        if any(re.search(pattern, lowered) for pattern in patterns):
            return name
    return "other"


def _subject(text: str, kind: str) -> str | None:
    possessive_patterns = (
        r"\b([A-Z][A-Za-z.-]*)['’]s\s+"
        r"(?:corrected\s+)?(?:official\s+)?"
        r"(?:cumulative\s+grade point average|grade point average|cgpa|backlogs?|arrears?)\b",

        r"\b([A-Z][A-Za-z.-]*)['’]s\s+"
        r"(?:corrected\s+)?(?:student\s+)?record\b",
    )

    for pattern in possessive_patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return match.group(1).strip()

    patterns = (
        r"\b(?:for|drive|company|at)\s+"
        r"([A-Z][A-Za-z0-9&.-]*(?:\s+[A-Z][A-Za-z0-9&.-]*)?)",

        r"\b(?:student|candidate)\s+([A-Z][a-z]+)\b",

        r"\b([A-Z][a-z]+)\s+"
        r"(?:has|have|holds|CGPA|backlogs?)\b",
    )

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            candidate = match.group(1).strip()
            if candidate.lower() not in {"the", "a", "an", "official"}:
                return candidate

    return None


def _value_operator(
    text: str, criterion: str, kind: str
) -> tuple[Any, str | None]:

    lowered = text.lower()

    if criterion == "cgpa":
        number_pattern = r"(\d+(?:\.\d+)?)"

        # Strict and inclusive threshold phrases.
        threshold_match = re.search(
            r"\b("
            r"strictly\s+greater\s+than|"
            r"greater\s+than\s+or\s+equal\s+to|"
            r"at\s+least|"
            r"not\s+less\s+than|"
            r"minimum|"
            r"more\s+than|"
            r"greater\s+than|"
            r">=|≥|>"
            r")\s+(?:of\s+)?(?:cgpa\s+)?"
            + number_pattern
            + r"(?:\s*cgpa)?\b",
            text,
            re.I,
        )

        if threshold_match:
            operator_text = re.sub(
                r"\s+", " ", threshold_match.group(1).lower()
            )
            number = float(threshold_match.group(2))

            if number.is_integer():
                number = int(number)

            if operator_text in {
                "minimum",
                "at least",
                "not less than",
                "greater than or equal to",
                ">=",
                "≥",
            }:
                return number, ">="

            return number, ">"

        # Handles: CGPA greater than 7.0
        # and CGPA is minimum 7.0.
        match = re.search(
            r"(?:cgpa|cumulative grade point average|grade point average)"
            r"[^.\n]{0,70}?"
            r"(strictly\s+greater\s+than|"
            r"greater\s+than\s+or\s+equal\s+to|"
            r"at least|minimum|not less than|"
            r"more than|greater than|>=|≥|>)?"
            r"\s*(?:of\s+)?"
            + number_pattern,
            text,
            re.I,
        )

        if match:
            number = float(match.group(3))
            if number.is_integer():
                number = int(number)

            operator_text = re.sub(
                r"\s+", " ", (match.group(1) or "").lower()
            )

            if operator_text in {
                "at least",
                "minimum",
                "not less than",
                "greater than or equal to",
                ">=",
                "≥",
            }:
                return number, ">="

            if operator_text in {
                "more than",
                "greater than",
                "strictly greater than",
                ">",
            }:
                return number, ">"

            return number, "="

        # Handles: Minimum 7.0 CGPA / 7.2 CGPA.
        match = re.search(
            number_pattern + r"\s*(?:cgpa|grade point average)",
            text,
            re.I,
        )

        if match:
            number = float(match.group(1))
            if number.is_integer():
                number = int(number)
            return number, "="

    if criterion == "backlogs":
        if re.search(
            r"\b(?:no|zero|0)\s+(?:active\s+)?(?:backlogs?|arrears?)\b",
            lowered,
        ) or re.search(
            r"\b(?:backlogs?|arrears?)\s*(?:=|:|are|is)?\s*0\b",
            lowered,
        ):
            return 0, "="

        # Handles: one active backlog / 1 active backlog.
        match = re.search(
            r"\b(one|two|three|four|five|\d+)\s+"
            r"(?:active\s+)?(?:backlogs?|arrears?)\b",
            lowered,
        )

        if match:
            number_words = {
                "one": 1,
                "two": 2,
                "three": 3,
                "four": 4,
                "five": 5,
            }
            token = match.group(1)
            return number_words.get(token, int(token) if token.isdigit() else 1), "="

        # Handles: has an active backlog.
        if re.search(
            r"\b(?:has|have)\s+(?:an?\s+)?active\s+backlog\b",
            lowered,
        ):
            return 1, "="

        # Handles: has not cleared one subject and
        # the resulting backlog remains active.
        negative_backlog = re.search(
            r"\b(?:not\s+cleared|uncleared|failed\s+to\s+clear)"
            r"\s+(one|two|three|four|five|\d+)\s+"
            r"(?:subject|course|paper|exam|coursework)\b"
            r"[^.\n]{0,100}\b(?:backlog|arrear)\w*\b"
            r"[^.\n]{0,50}\bactive\b",
            lowered,
        )

        if negative_backlog:
            number_words = {
                "one": 1,
                "two": 2,
                "three": 3,
                "four": 4,
                "five": 5,
            }
            token = negative_backlog.group(1)
            return number_words.get(
                token, int(token) if token.isdigit() else 1
            ), "="

        if re.search(
            r"\b(?:backlogs?|arrears?)\b"
            r"[^.\n]{0,60}\b(?:remain|remains|is|are)\s+active\b",
            lowered,
        ):
            return 1, "="

    return None, None


def parse_document(document: Any, position: int = 0) -> ParsedRecord:
    doc_id = str(
        _get(
            document,
            "id",
            _get(document, "doc_id", _get(document, "document_id", "")),
        )
    )

    text = str(
        _get(
            document,
            "text",
            _get(document, "content", _get(document, "body", "")),
        ) or ""
    )

    title = str(_get(document, "title", "") or "")
    doc_type = str(_get(document, "type", "") or "")

    combined = " ".join(
        part for part in (title, doc_type, text) if part
    )
    lowered = combined.lower()

    informal = any(
        marker in lowered for marker in INFORMAL_MARKERS
    )

    correction = bool(
        re.search(
            r"\b(correct(?:ion|ed|s)?|amendment|updated record)\b",
            lowered,
        )
    )

    policy = (
        "policy" in lowered
        or bool(
            re.search(
                r"\b(?:requires?|requirement|eligibility criteria|recruitment rule)\b",
                lowered,
            )
        )
    )

    student_fact = bool(
        re.search(
            r"\b(?:cgpa|grade point average|backlogs?|arrears?|student record)\b",
            lowered,
        )
    )

    kind = (
        "correction"
        if correction
        else "policy"
        if policy
        else "student_fact"
        if student_fact
        else "other"
    )

    version = (
        "draft"
        if re.search(r"\bdraft\b", lowered)
        else "final"
        if re.search(r"\b(final|approved|official policy)\b", lowered)
        else "unknown"
    )

    authority = (
        "informal"
        if informal or re.search(
            r"\b(unofficial|rumou?r|forwarded)\b", lowered
        )
        else "official"
    )

    criterion = _criterion(combined)
    value, operator = _value_operator(
        combined, criterion, kind
    )

    references = list(
        dict.fromkeys(
            match.upper()
            for match in REFERENCE_RE.findall(combined)
        )
    )

    date_match = re.search(
        r"\b(20\d{2}-\d{2}-\d{2})\b",
        combined,
    )

    return ParsedRecord(
        id=doc_id,
        kind=kind,
        authority=authority,
        version=version,
        subject=_subject(combined, kind),
        criterion=criterion,
        value=value,
        operator=operator,
        references=references,
        position=position,
        date=date_match.group(1) if date_match else None,
        text=text,
    )


def parse_documents(documents: list[Any]) -> list[ParsedRecord]:
    parsed: list[ParsedRecord] = []

    for index, document in enumerate(documents):
        record = parse_document(document, position=index)

        if record.kind == "policy":
            raw = " ".join(
                (
                    str(_get(document, "title", "") or ""),
                    str(_get(document, "type", "") or ""),
                    record.text,
                )
            )

            matched = [
                name
                for name, patterns in CRITERIA.items()
                if any(
                    re.search(pattern, raw, re.I)
                    for pattern in patterns
                )
            ]

            if len(matched) > 1:
                for criterion in matched:
                    value, operator = _value_operator(
                        raw, criterion, record.kind
                    )

                    parsed.append(
                        replace(
                            record,
                            criterion=criterion,
                            value=value,
                            operator=operator,
                        )
                    )

                continue

        parsed.append(record)

    return parsed
