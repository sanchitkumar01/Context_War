
"""Rule-based, deterministic policy and student-record evaluator."""
from __future__ import annotations

import re
from typing import Any

from app.evidence import select_evidence
from app.parser import ParsedRecord, parse_documents


def _normal(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def _contains_entity(question: str, entity: str) -> bool:
    normalized_question = f" {_normal(question)} "
    normalized_entity = f" {_normal(entity)} "
    return bool(normalized_entity.strip()) and normalized_entity in normalized_question


def _question_entities(
    question: str,
    records: list[ParsedRecord],
) -> tuple[str | None, str | None]:
    students = {
        r.subject
        for r in records
        if r.kind in {"student_fact", "correction"} and r.subject
    }
    drives = {
        r.subject
        for r in records
        if r.kind == "policy" and r.subject
    }

    student_matches = [
        s for s in students if _contains_entity(question, s)
    ]
    drive_matches = [
        d for d in drives if _contains_entity(question, d)
    ]

    student = (
        max(student_matches, key=len)
        if student_matches
        else None
    )
    drive = (
        max(drive_matches, key=len)
        if drive_matches
        else None
    )

    return student, drive


def _matches_subject(
    record: ParsedRecord,
    student: str | None,
    drive: str | None,
    allow_unidentified_policy: bool = True,
) -> bool:
    if record.kind == "policy":
        if drive:
            if record.subject:
                return _normal(record.subject) == _normal(drive)
            return allow_unidentified_policy
        return True

    if record.kind in {"student_fact", "correction"}:
        if student:
            # Once the question identifies a student, never mix in
            # facts or corrections whose subject is different or unknown.
            return bool(
                record.subject
                and _normal(record.subject) == _normal(student)
            )
        return True

    return False


def _later(a: ParsedRecord, b: ParsedRecord) -> bool:
    if a.date and b.date and a.date != b.date:
        return a.date > b.date
    return a.position > b.position


def _resolve(
    records: list[ParsedRecord],
) -> tuple[list[ParsedRecord], list[ParsedRecord]]:
    official = [
        r for r in records
        if r.authority == "official"
    ]

    policies = [
        r for r in official
        if r.kind == "policy"
    ]
    facts = [
        r for r in official
        if r.kind == "student_fact"
    ]
    corrections = [
        r for r in official
        if r.kind == "correction"
    ]

    # A final policy replaces a draft policy for the same drive.
    final_keys = {
        _normal(p.subject)
        for p in policies
        if p.version == "final"
    }

    policies = [
        p for p in policies
        if not (
            p.version == "draft"
            and _normal(p.subject) in final_keys
        )
    ]

    removed_ids: set[str] = set()
    applicable_corrections: list[ParsedRecord] = []

    facts_by_id = {
        fact.id: fact
        for fact in facts
        if fact.id
    }

    for correction in corrections:
        targets = set(correction.references)

        if targets:
            valid_targets = []

            for target_id in targets:
                target = facts_by_id.get(target_id)

                # A correction can only replace a fact belonging
                # to the same student. Unknown subjects are not
                # treated as a safe match.
                if (
                    target
                    and correction.subject
                    and target.subject
                    and _normal(target.subject)
                    == _normal(correction.subject)
                ):
                    valid_targets.append(target)

            if valid_targets:
                removed_ids.update(
                    fact.id for fact in valid_targets
                )
                applicable_corrections.append(correction)

        else:
            candidates = [
                fact
                for fact in facts
                if (
                    fact.subject
                    and correction.subject
                    and _normal(fact.subject)
                    == _normal(correction.subject)
                    and fact.criterion == correction.criterion
                    and _later(correction, fact)
                )
            ]

            if candidates:
                removed_ids.update(
                    fact.id for fact in candidates
                )
                applicable_corrections.append(correction)

    facts = [
        fact for fact in facts
        if fact.id not in removed_ids
    ]

    return policies, facts + applicable_corrections


def _compare(
    actual: Any,
    required: Any,
    operator: str | None,
) -> bool | None:
    if actual is None or required is None:
        return None

    try:
        if operator in {">=", "≥"}:
            return float(actual) >= float(required)
        if operator == ">":
            return float(actual) > float(required)
        if operator == "<=":
            return float(actual) <= float(required)
        if operator == "<":
            return float(actual) < float(required)

        return float(actual) == float(required)

    except (TypeError, ValueError):
        return actual == required


def evaluate(
    question: str,
    documents: list[Any],
) -> dict[str, Any]:
    records = parse_documents(documents)

    student, drive = _question_entities(question, records)

    scoped = [
        record
        for record in records
        if _matches_subject(record, student, drive)
    ]

    policies, facts = _resolve(scoped)

    policies = [
        policy
        for policy in policies
        if policy.criterion != "other"
        and policy.value is not None
    ]

    if not policies:
        usable = [
            record
            for record in scoped
            if (
                record.authority == "official"
                and record.kind in {
                    "policy",
                    "student_fact",
                    "correction",
                }
            )
        ]

        return {
            "decision": "insufficient_info",
            "evidence": [
                usable[0].id
            ] if usable and usable[0].id else [],
        }

    states: dict[str, str] = {}
    current_by_criterion: dict[
        str, list[ParsedRecord]
    ] = {}

    for policy in policies:
        matching = [
            fact
            for fact in facts
            if fact.criterion == policy.criterion
        ]

        current_by_criterion[policy.criterion] = matching

        values = {
            fact.value
            for fact in matching
            if fact.value is not None
        }

        if not matching or not values:
            states[policy.criterion] = "missing"

        elif len(values) > 1:
            states[policy.criterion] = "conflicting"

        else:
            fact = matching[-1]

            outcome = _compare(
                fact.value,
                policy.value,
                policy.operator,
            )

            states[policy.criterion] = (
                "missing"
                if outcome is None
                else "met"
                if outcome
                else "failed"
            )

    failed = {
        criterion
        for criterion, state in states.items()
        if state == "failed"
    }

    missing = {
        criterion
        for criterion, state in states.items()
        if state == "missing"
    }

    conflicts = {
        criterion: current_by_criterion[criterion]
        for criterion, state in states.items()
        if state == "conflicting"
    }

    if failed:
        decision = "ineligible"

    elif states and all(
        state == "met"
        for state in states.values()
    ):
        decision = "eligible"

    else:
        decision = "insufficient_info"

    evidence = select_evidence(
        decision,
        policies,
        facts,
        failed_criteria=failed,
        missing_criteria=missing,
        conflicting_records=conflicts,
    )

    return {
        "decision": decision,
        "evidence": evidence,
    }


def decide(
    question: str,
    documents: list[Any],
) -> dict[str, Any]:
    return evaluate(question, documents)
