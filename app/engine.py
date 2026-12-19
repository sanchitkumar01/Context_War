"""Temporary conservative decision stub."""
from typing import Any

def decide(question: str, documents: list[Any]) -> dict[str, Any]:
    first_id = documents[0].id if hasattr(documents[0], "id") else documents[0]["id"]
    return {"decision": "insufficient_info", "evidence": [str(first_id)]}
