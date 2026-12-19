"""Permissive request models."""
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Document(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = ""
    text: str = ""

    @model_validator(mode="before")
    @classmethod
    def normalize_aliases(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value
        data = dict(value)
        for target, aliases in (("id", ("id", "doc_id", "document_id")),
                                ("text", ("text", "content", "body"))):
            if data.get(target) is None:
                for alias in aliases:
                    if value.get(alias) is not None:
                        data[target] = value[alias]
                        break
        data["id"] = str(data["id"]) if data.get("id") is not None else ""
        data["text"] = str(data["text"]) if data.get("text") is not None else ""
        return data

class ContextWarRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    case_id: str | None = None
    question: str = ""
    documents: list[Document] = Field(default_factory=list)

class ContextWarResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: str
    evidence: list[str]
