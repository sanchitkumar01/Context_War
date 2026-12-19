"""Response validation and safe fallback."""
from typing import Any, Iterable

ALLOWED_DECISIONS = {"eligible", "ineligible", "insufficient_info"}

def _ids(documents: Iterable[Any]) -> list[str]:
    return [str(d.id if hasattr(d, "id") else d.get("id", "")) for d in documents]

def fallback_response(documents: list[Any]) -> dict[str, Any]:
    ids = _ids(documents)
    return {"decision": "insufficient_info", "evidence": [ids[0]]}

def validate_response(result: Any, documents: list[Any]) -> dict[str, Any]:
    if not documents:
        raise ValueError("At least one document is required")
    fallback = fallback_response(documents)
    if not isinstance(result, dict):
        return fallback
    decision, evidence = result.get("decision"), result.get("evidence")
    if decision not in ALLOWED_DECISIONS or not isinstance(evidence, list):
        return fallback
    if not 1 <= len(evidence) <= 5:
        return fallback
    evidence = [str(item) for item in evidence]
    known = set(_ids(documents))
    if len(set(evidence)) != len(evidence) or any(item not in known for item in evidence):
        return fallback
    return {"decision": decision, "evidence": evidence}
