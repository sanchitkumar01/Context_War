"""Rule-based, deterministic policy and student-record evaluator."""
from __future__ import annotations

import re
from typing import Any

from app.evidence import select_evidence
from app.parser import ParsedRecord, parse_documents


def _normal(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def _question_entities(question: str, records: list[ParsedRecord]) -> tuple[str | None, str | None]:
    q = _normal(question)
    students = {r.subject for r in records if r.kind in {"student_fact", "correction"} and r.subject}
    drives = {r.subject for r in records if r.kind == "policy" and r.subject}
    student = next((s for s in sorted(students, key=len, reverse=True) if _normal(s) in q), None)
    drive = next((d for d in sorted(drives, key=len, reverse=True) if _normal(d) in q), None)
    return student, drive


def _matches_subject(record: ParsedRecord, student: str | None, drive: str | None) -> bool:
    if record.kind == "policy":
        return not drive or not record.subject or _normal(record.subject) == _normal(drive)
    if record.kind in {"student_fact", "correction"}:
        return not student or not record.subject or _normal(record.subject) == _normal(student)
    return False


def _later(a: ParsedRecord, b: ParsedRecord) -> bool:
    if a.date and b.date and a.date != b.date:
        return a.date > b.date
    return a.position > b.position


def _resolve(records: list[ParsedRecord]) -> tuple[list[ParsedRecord], list[ParsedRecord]]:
    official = [r for r in records if r.authority == "official"]
    policies = [r for r in official if r.kind == "policy"]
    facts = [r for r in official if r.kind == "student_fact"]
    corrections = [r for r in official if r.kind == "correction"]

    final_keys = {_normal(p.subject) for p in policies if p.version == "final"}
    policies = [p for p in policies if not (p.version == "draft" and _normal(p.subject) in final_keys)]

    removed_ids: set[str] = set()
    applicable_corrections: list[ParsedRecord] = []
    for correction in corrections:
        targets = set(correction.references)
        if targets:
            removed_ids.update(targets)
            applicable_corrections.append(correction)
        else:
            candidates = [
                fact for fact in facts
                if fact.subject and correction.subject
                and _normal(fact.subject) == _normal(correction.subject)
                and fact.criterion == correction.criterion
                and _later(correction, fact)
            ]
            if candidates:
                removed_ids.update(f.id for f in candidates)
                applicable_corrections.append(correction)
    facts = [f for f in facts if f.id not in removed_ids]
    return policies, facts + applicable_corrections


def _compare(actual: Any, required: Any, operator: str | None) -> bool | None:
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


def evaluate(question: str, documents: list[Any]) -> dict[str, Any]:
    records = parse_documents(documents)
    student, drive = _question_entities(question, records)
    scoped = [r for r in records if _matches_subject(r, student, drive)]
    policies, facts = _resolve(scoped)
    policies = [p for p in policies if p.criterion != "other" and p.value is not None]
    if not policies:
        # No reliable policy means the decision cannot be proved.
        usable = [r for r in scoped if r.authority == "official" and r.kind in {"policy", "student_fact", "correction"}]
        return {"decision": "insufficient_info", "evidence": [usable[0].id] if usable and usable[0].id else []}

    states: dict[str, str] = {}
    current_by_criterion: dict[str, list[ParsedRecord]] = {}
    for policy in policies:
        matching = [f for f in facts if f.criterion == policy.criterion]
        current_by_criterion[policy.criterion] = matching
        values = {f.value for f in matching}
        if not matching or all(v is None for v in values):
            states[policy.criterion] = "missing"
        elif len(values) > 1:
            states[policy.criterion] = "conflicting"
        else:
            fact = matching[-1]
            outcome = _compare(fact.value, policy.value, policy.operator)
            states[policy.criterion] = "missing" if outcome is None else "met" if outcome else "failed"

    failed = {criterion for criterion, state in states.items() if state == "failed"}
    missing = {criterion for criterion, state in states.items() if state == "missing"}
    conflicts = {
        criterion: current_by_criterion[criterion]
        for criterion, state in states.items() if state == "conflicting"
    }

    if failed:
        decision = "ineligible"
    elif states and all(state == "met" for state in states.values()):
        decision = "eligible"
    else:
        decision = "insufficient_info"

    evidence = select_evidence(
        decision, policies, facts,
        failed_criteria=failed,
        missing_criteria=missing,
        conflicting_records=conflicts,
    )
    return {"decision": decision, "evidence": evidence}


def decide(question: str, documents: list[Any]) -> dict[str, Any]:
    return evaluate(question, documents)
