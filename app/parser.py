
"""Deterministic document parser for Context War records."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field, replace
from typing import Any

CRITERIA: dict[str, tuple[str, ...]] = {
    "cgpa": (r"\bcgpa\b", r"\bgrade point average\b"),
    "backlogs": (r"\b(?:active )?backlogs?\b", r"\barrears?\b"),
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
    # Handles possessive names:
    # "Neha's CGPA is 8.0"
    # "Dev's corrected CGPA is 8.0"
    possessive_patterns = (
        r"\b([A-Z][A-Za-z.-]*)['’]s\s+"
        r"(?:corrected\s+)?(?:official\s+)?"
        r"(?:cgpa|backlogs?|arrears?)\b",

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

        # Handles:
        # "Minimum CGPA 6.0"
        # "At least CGPA 6.0"
        # "Minimum of 6.0 CGPA"
        threshold_match = re.search(
            r"\b(minimum|at least|not less than|more than|>=|≥|>)"
            r"\s+(?:of\s+)?(?:cgpa\s+)?"
            + number_pattern
            + r"(?:\s*cgpa)?\b",
            text,
            re.I,
        )

        if not threshold_match:
            threshold_match = re.search(
                r"\b(minimum|at least|not less than|more than|>=|≥|>)"
                r"\s+(?:of\s+)?"
                + number_pattern
                + r"\s*(?:cgpa|grade point average)\b",
                text,
                re.I,
            )

        if threshold_match:
            operator_text = threshold_match.group(1).lower()
            number = float(threshold_match.group(2))

            if number.is_integer():
                number = int(number)

            if operator_text in {
                "minimum", "at least", "not less than", ">=", "≥"
            }:
                return number, ">="

            return number, ">"

        # Handles:
        # "CGPA at least 7.0"
        # "CGPA is minimum 7.0"
        # "CGPA of 7.0"
        # "CGPA 7.2"
        match = re.search(
            r"\bcgpa\b[^.\n]{0,70}?"
            r"(?:(?:is|of)\s*)?"
            r"(at least|minimum|not less than|>=|≥|more than|>)?"
            r"\s*"
            + number_pattern,
            text,
            re.I,
        )

        if match:
            number = float(match.group(2))
            if number.is_integer():
                number = int(number)

            operator_text = (match.group(1) or "").lower()

            if operator_text in {
                "at least", "minimum", "not less than", ">=", "≥"
            }:
                return number, ">="

            if operator_text in {"more than", ">"}:
                return number, ">"

            return number, "="

        # Also supports "7.2 CGPA".
        match = re.search(
            number_pattern + r"\s*(?:cgpa|grade point)",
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

        match = re.search(
            r"\b(\d+)\s+(?:active\s+)?(?:backlogs?|arrears?)\b",
            lowered,
        )

        if match:
            return int(match.group(1)), "="

        if re.search(
            r"\b(?:has|have)\s+(?:an?\s+)?active\s+backlog\b",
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
                r"\b(?:requires?|requirement|eligibility criteria)\b",
                lowered,
            )
        )
    )

    student_fact = bool(
        re.search(
            r"\b(?:cgpa|backlogs?|arrears?|student record)\b",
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

        # One policy document can define multiple criteria.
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
