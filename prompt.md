# Context War — Prompt Log

## Prompt 1 — Problem understanding (analysis only)

I'm working on a hackathon problem called "Context War". Before we build anything, I want to check that I understand it correctly. Please do not write code yet.

Build an agent for a fictional campus placement office. Given a question and 30 short records, decide whether a student qualifies for a drive. Cite at most five records. A final policy replaces its draft; an official correction replaces the earlier record. Choose the smallest set of records proving the answer; read the full packet but return at most five citations. A proven disqualifier is enough to rule the student out; otherwise missing evidence or conflicting records of equal authority means insufficient information. Test outdated policies, misleading messages, and single-fact reversals.

Demo: Nexa requires CGPA >= 7.0 and zero active backlogs (D1). Asha has 7.2 (D3) and no active backlogs (D5). Draft requires 7.5 (D2). Correct answer: eligible with D1, D3, D5. API: POST /api/context-war, JSON decision and evidence (1–5 distinct known document IDs).

My understanding: records include draft/final policies, official facts/corrections, and noise. Resolve authority, check each criterion, decide, and return minimum sufficient evidence. Delivery: FastAPI plus small web UI in one GitHub repo, deployed on Vercel.

Please assess understanding, list ambiguities with sensible defaults, and propose a Vercel-compatible architecture and limits. (Original full wording retained in conversation history.)

## Prompt 2 — Skeleton, endpoint, validator, Vercel layout

the repo skeleton, the endpoint, the validator and the Vercel layout. Use the defaults you proposed.

Create a repo folder called context-war with this layout:
- api/index.py: the Vercel entry point that exposes the FastAPI app object
- app/main.py: the FastAPI app with POST /api/context-war, GET /api/health, and CORS enabled. All routes must be defined with the full /api/... path so they work behind Vercel's routing.
- app/models.py, app/validate.py
- app/engine.py: for now only a stub decide(question, documents) that returns insufficient_info with the first document ID
- public/index.html: for now a one-line placeholder page
- tests/test_validate.py and tests/test_api.py
- vercel.json: route /api/(.*) to the Python function; everything else is served from public/
- requirements.txt (keep dependencies minimal), .gitignore (Python, .venv, .env, .vercel), README.md (placeholder)

Requirements:
- The request model must be permissive: accept id / doc_id / document_id for the ID and text / content / body for the text, ignore extra fields, and convert IDs to strings.
- Response is exactly {"decision": ..., "evidence": [...]}.
- Validator: decision is one of eligible, ineligible, insufficient_info; evidence has 1 to 5 IDs, all distinct, all present in the request documents. If validation fails or the engine raises, fall back to insufficient_info with one valid ID, never a 500.
- Return 422 only if the body has no documents.
- Do not use the filesystem for writing, a database or background jobs. Everything must be stateless.

Follow the current Vercel documentation for Python or FastAPI deployments. If you are unsure about a detail of the Vercel config, say so instead of guessing.

Then run git init, make the first commit ("Skeleton, endpoint, validator, Vercel layout"), run pytest, fix failures, and tell me exactly what passed and what you could not verify.
