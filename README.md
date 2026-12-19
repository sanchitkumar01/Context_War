# Context War

A deterministic, rule-based placement eligibility checker. Submit a question and a packet of records; the API returns an eligibility decision and the smallest set of evidence selected by the rules engine.

## What it does

- Reads policy, student facts, corrections and informal or unrelated records.
- Prefers final policies over drafts and applies official corrections to superseded student facts.
- Checks each policy criterion against the current student records.
- Returns one of `eligible`, `ineligible` or `insufficient_info`.
- Returns one to five distinct evidence IDs, selected to support the decision.

The engine is deterministic and makes no external API calls. The API is stateless and does not write request data to a database or filesystem.

## Decision and evidence rules

1. Scope records to the student and placement drive named in the question.
2. Ignore a draft policy when a final policy for the same drive is present.
3. Apply official corrections; an informal message cannot replace an official record.
4. Evaluate each criterion:
   - Any proven failed criterion means `ineligible`.
   - All criteria met means `eligible`.
   - Missing evidence or unresolved conflicting official records means `insufficient_info`.
5. Cite only records needed for the result, with a maximum of five distinct IDs.

The parser uses deterministic text patterns for the supported criteria (currently CGPA and backlogs). It is a lightweight rules engine, not a general natural-language understanding system.

## API

### `POST /api/context-war`

Request:

```json
{
  "case_id": "CASE-NEXA-001",
  "question": "Is Asha eligible for Nexa?",
  "documents": [
    {
      "id": "D1",
      "type": "policy",
      "title": "Nexa final policy",
      "text": "Final policy for Nexa: CGPA at least 7.0 and zero active backlogs."
    }
  ]
}
```

Document IDs may use `id`, `doc_id` or `document_id`. Document text may use `text`, `content` or `body`. Additional document fields are ignored by the request model.

Response shape:

```json
{
  "decision": "eligible",
  "evidence": ["D1", "D3", "D5"]
}
```

### `GET /api/health`

Returns:

```json
{"status":"ok"}
```

## Run locally

Python 3.10+ and Node.js are recommended. Install the Python dependencies and the Vercel CLI:

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell
# .venv\\Scripts\\Activate.ps1

pip install -r requirements.txt
npm install --global vercel
vercel dev
```

Open [http://localhost:3000/](http://localhost:3000/) for the UI. `vercel dev` serves both the static page and API with the same routing shape used by Vercel.

Health check:

```bash
curl http://localhost:3000/api/health
```

For API-only development without the Vercel CLI, run `uvicorn app.main:app --reload` after installing Uvicorn separately; the static UI is not served by that command.

## Run tests

```bash
pytest -q
```

## Demo request

After starting the API locally, run:

```bash
curl -X POST http://127.0.0.1:8000/api/context-war \
  -H "Content-Type: application/json" \
  -d '{
    "case_id": "CASE-NEXA-001",
    "question": "Is Asha eligible for Nexa?",
    "documents": [
      {"id":"D1","type":"policy","text":"Final policy for Nexa: CGPA at least 7.0 and zero active backlogs."},
      {"id":"D2","type":"policy","text":"Draft policy for Nexa: CGPA at least 7.5 and zero active backlogs."},
      {"id":"D3","type":"student_record","text":"Official student record: Asha CGPA is 7.2."},
      {"id":"D4","type":"student_record","text":"Official student record: Ravi CGPA is 8.1."},
      {"id":"D5","type":"student_record","text":"Official student record: Asha has no active backlogs."}
    ]
  }'
```

Expected response:

```json
{"decision":"eligible","evidence":["D1","D3","D5"]}
```

## Deploy on Vercel

1. Push this repository to GitHub.
2. In Vercel, choose **Add New → Project** and import the GitHub repository.
3. Keep **Root Directory** as `./`.
4. Let Vercel detect the Python/FastAPI app. If a Framework Preset must be selected manually, choose **FastAPI** if it is offered; otherwise use **Other** with no custom Build Command and no custom Output Directory.
5. Do not add environment variables; this project has no secrets or external API credentials.
6. Deploy.

The `api/index.py` entry point exports the FastAPI `app` object. The `/api/(.*)` route sends API requests to that function; the filesystem fallback serves static files from `public/`, including `public/index.html` at `/`.

For local Vercel-equivalent routing, install the Vercel CLI and run:

```bash
npm install --global vercel
vercel dev
```

Then verify:

- `/` — web UI
- `/api/health` — health response
- `POST /api/context-war` — use the demo curl request above, replacing the host with your local or deployed URL.

No database, background worker, persistent filesystem or environment secret is required.
