"""Rule-based, deterministic policy and student-record evaluator."""
from __future__ import annotations

import re
from typing import Any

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
    relevant = [r for r in records if r.authority == "official"]
    policies = [r for r in relevant if r.kind == "policy"]
    facts = [r for r in relevant if r.kind == "student_fact"]
    corrections = [r for r in relevant if r.kind == "correction"]

    # A final policy of the same subject supersedes its draft.
    final_keys = {_normal(p.subject) for p in policies if p.version == "final"}
    policies = [p for p in policies if not (p.version == "draft" and _normal(p.subject) in final_keys)]

    removed_ids: set[str] = set()
    for correction in corrections:
        # Explicit target references take precedence over heuristic matching.
        targets = set(correction.references)
        if targets:
            removed_ids.update(targets)
        else:
            candidates = [
                fact for fact in facts
                if fact.subject and correction.subject
                and _normal(fact.subject) == _normal(correction.subject)
                and fact.criterion == correction.criterion
                and _later(correction, fact)
            ]
            removed_ids.update(f.id for f in candidates)
    facts = [f for f in facts if f.id not in removed_ids]
    current_facts = facts + corrections
    return policies, current_facts


def _compare(actual: Any, operator: str | None, required: Any, policy_operator: str | None) -> bool | None:
    if actual is None or required is None:
        return None
    op = policy_operator or operator or "="
    try:
        if op in {">=", "≥"}:
            return float(actual) >= float(required)
        if op == ">":
            return float(actual) > float(required)
        if op == "<=":
            return float(actual) <= float(required)
        if op == "<":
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
        return {"decision": "insufficient_info", "evidence": _minimal_ids(scoped)}

    states: list[str] = []
    used: list[ParsedRecord] = []
    for policy in policies:
        matching = [f for f in facts if f.criterion == policy.criterion]
        if not matching:
            states.append("missing")
            used.append(policy)
            continue
        # Corrections already replace old facts. Multiple remaining official values conflict.
        values = {(f.value, f.operator) for f in matching}
        if len(values) > 1:
            states.append("conflicting")
            used.extend([policy, *matching])
            continue
        fact = matching[-1]
        result = _compare(fact.value, fact.operator, policy.value, policy.operator)
        states.append("missing" if result is None else "met" if result else "failed")
        used.extend([policy, fact])

    if "failed" in states:
        decision = "ineligible"
        failed_index = states.index("failed")
        policy = policies[failed_index]
        fact = next((f for f in facts if f.criterion == policy.criterion), None)
        used = [policy] + ([fact] if fact else [])
    elif states and all(state == "met" for state in states):
        decision = "eligible"
    else:
        decision = "insufficient_info"
    ids = list(dict.fromkeys(r.id for r in used if r and r.id))
    if not ids:
        ids = _minimal_ids(scoped)
    return {"decision": decision, "evidence": ids[:5]}


def _minimal_ids(records: list[ParsedRecord]) -> list[str]:
    return [r.id for r in records if r.id][:1]


def decide(question: str, documents: list[Any]) -> dict[str, Any]:
    """Public engine entry point retained for the API."""
    return evaluate(question, documents)
