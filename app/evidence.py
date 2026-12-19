"""Minimal evidence selection for Context War decisions."""
from __future__ import annotations

from typing import Iterable

from app.parser import ParsedRecord


def select_evidence(
    decision: str,
    policy_records: Iterable[ParsedRecord],
    student_records: Iterable[ParsedRecord],
    *,
    failed_criteria: set[str] | None = None,
    missing_criteria: set[str] | None = None,
    conflicting_records: dict[str, list[ParsedRecord]] | None = None,
) -> list[str]:
    """Select only the records necessary to support the stated decision."""
    policies = list(policy_records)
    students = list(student_records)
    failed_criteria = failed_criteria or set()
    missing_criteria = missing_criteria or set()
    conflicting_records = conflicting_records or {}
    selected: list[str] = []

    def add(record: ParsedRecord) -> None:
        if record.id and record.authority == "official" and record.version != "draft":
            if record.id not in selected:
                selected.append(record.id)

    if decision == "ineligible":
        # Only one proven disqualifier is needed; cite its rule and current fact.
        criterion = next(iter(failed_criteria), None)
        if criterion:
            for policy in policies:
                if policy.criterion == criterion:
                    add(policy)
                    break
            for fact in students:
                if fact.criterion == criterion:
                    add(fact)
                    break
    elif decision == "eligible":
        for policy in policies:
            add(policy)
        for policy in policies:
            current = [r for r in students if r.criterion == policy.criterion]
            if current:
                add(current[-1])
    else:
        # For a gap, cite the relevant policy and any available authoritative
        # records for that criterion. For a conflict, include both competing facts.
        relevant_criteria = missing_criteria | set(conflicting_records)
        if not relevant_criteria:
            relevant_criteria = {p.criterion for p in policies}
        for policy in policies:
            if policy.criterion in relevant_criteria:
                add(policy)
        for criterion in sorted(relevant_criteria):
            if criterion in conflicting_records:
                for fact in conflicting_records[criterion]:
                    add(fact)
            elif criterion in missing_criteria:
                for fact in students:
                    if fact.criterion == criterion:
                        add(fact)

    return selected[:5]
