"""FastAPI application."""
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from app.engine import decide
from app.models import ContextWarRequest, Document
from app.validate import fallback_response, validate_response

app = FastAPI(title="Context War API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])

@app.get("/api/health")
async def health():
    return {"status": "ok"}

@app.post("/api/context-war")
async def context_war(request: Request):
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Request body must be valid JSON")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Request body must be a JSON object")
    raw_docs = payload.get("documents")
    if raw_docs is None or raw_docs == []:
        raise HTTPException(status_code=422, detail="At least one document is required")
    if not isinstance(raw_docs, list):
        raise HTTPException(status_code=400, detail="'documents' must be a list")
    try:
        parsed = ContextWarRequest.model_validate(payload)
    except ValidationError:
        # The document list exists, so malformed optional fields must not become 422.
        docs = []
        for item in raw_docs:
            if isinstance(item, dict):
                try:
                    docs.append(Document.model_validate(item))
                except ValidationError:
                    pass
        if not docs:
            docs = [Document(id="", text="")]
        parsed = ContextWarRequest(question=str(payload.get("question", "")), documents=docs)
    try:
        return validate_response(decide(parsed.question, parsed.documents), parsed.documents)
    except Exception:
        return fallback_response(parsed.documents)
