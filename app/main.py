from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from app.engine import decide
from app.models import ContextWarRequest
from app.validate import fallback_response, validate_response

app = FastAPI(title="Context War API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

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

    # A citation must identify a real request document. Reject malformed records
    # rather than emitting an empty or fabricated evidence ID on fallback.
    for item in raw_docs:
        if not isinstance(item, dict):
            raise HTTPException(status_code=400, detail="Each document must be an object")
        doc_id = next((item.get(key) for key in ("id", "doc_id", "document_id")
                       if item.get(key) is not None), None)
        if doc_id is None or str(doc_id).strip() == "":
            raise HTTPException(status_code=400, detail="Each document must include a non-empty ID")

    parsed = ContextWarRequest.model_validate(payload)
    try:
        return validate_response(decide(parsed.question, parsed.documents), parsed.documents)
    except Exception:
        return fallback_response(parsed.documents)
