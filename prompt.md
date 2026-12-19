# Context War — Complete Available Project Record

## Project Goal

Build a deterministic campus placement eligibility agent for the hackathon problem "Context War".

Technology:
- Python
- FastAPI
- Rule-based parser and decision engine
- Plain HTML, CSS and JavaScript
- Vercel deployment
- GitHub repository: https://github.com/sanchitkumar01/Context_War

## Prompt 1 — Understand the Problem

Build an agent for a fictional campus placement office. Given a question and 30 short records, decide whether a student qualifies for a drive. Cite at most five records.

Rules:
1. A final policy replaces its draft.
2. An official correction replaces the earlier record.
3. Choose the smallest set of records proving the answer.
4. A proven disqualifier is sufficient for ineligible.
5. Missing evidence or equal-authority conflicts mean insufficient_info.
6. Test outdated policies, misleading messages and single-fact reversals.

Demo:
- Nexa requires CGPA >= 7.0 and zero active backlogs (D1).
- Asha CGPA is 7.2 (D3).
- Asha has no active backlogs (D5).
- Draft policy requires 7.5 (D2).
- Expected: eligible, evidence ["D1", "D3", "D5"].

Endpoint: POST /api/context-war

Response:
{
  "decision": "eligible",
  "evidence": ["D1", "D3", "D5"]
}

## Prompt 2 — Skeleton and API

Create:
- api/index.py
- app/main.py
- app/models.py
- app/validate.py
- app/engine.py
- public/index.html
- tests/test_validate.py
- tests/test_api.py
- vercel.json
- requirements.txt
- .gitignore
- README.md

Requirements:
- FastAPI app.
- POST /api/context-war.
- GET /api/health.
- CORS enabled.
- Accept id/doc_id/document_id.
- Accept text/content/body.
- Ignore extra fields.
- Convert IDs to strings.
- Validate decisions and evidence.
- Evidence must contain 1–5 distinct known IDs.
- Return 422 if there are no documents.
- Engine errors must fall back to insufficient_info.
- Stateless implementation.

## Prompt 3 — Parser and Rules Engine

Create:
- app/parser.py
- app/rules.py

Parser fields:
- id
- kind
- authority
- version
- subject
- criterion
- value
- operator
- references

Recognize:
- at least
- minimum
- not less than
- >=
- no active backlogs
- zero backlogs
- 0 arrears

Informal indicators:
- chat
- WhatsApp
- I heard
- rumour
- forwarded

Rules:
1. Identify student and drive.
2. Ignore unrelated records.
3. Remove outdated drafts.
4. Apply official corrections.
5. Ignore informal records.
6. Evaluate criteria as met, failed, missing or conflicting.
7. Decide eligible, ineligible or insufficient_info.

Tests:
- Demo case.
- Draft ignored.
- Final policy tightening.
- Official correction.
- Unofficial correction ignored.
- Missing CGPA.
- Conflicting CGPA records.

## Prompt 4 — Minimal Evidence and Edge Cases

Create app/evidence.py.

Evidence rules:
- Eligible: policy records plus exactly one current student record per criterion.
- Ineligible: failed policy rule plus failing student record only.
- Insufficient_info: policy and records showing the gap or conflict.
- Never cite drafts, informal or unrelated records.
- Maximum five IDs.
- Every citation must be necessary.

Add ten edge-case tests using 30-record packets:
1. Outdated draft ignored.
2. Final policy says 7.5, student has 7.2.
3. Official correction changes CGPA 7.2 to 6.8.
4. Misleading chat ignored.
5. Missing CGPA.
6. Conflicting CGPA records.
7. Backlogs fail while CGPA is missing.
8. Different student or drive ignored.
9. Unrelated records never cited.
10. API evidence validation under strange inputs.

## Prompt 5 — UI and Deployment

Create a dark, responsive one-page UI using plain HTML, CSS and JavaScript.

Features:
- Case ID field.
- Question field.
- JSON documents editor.
- Load demo button.
- Run analysis button.
- Colored decision badge.
- Cited record cards.
- Cited/not cited markings.
- Raw JSON response.
- Clear error handling.
- Relative API URL /api/context-war.

Deployment:
- Finalize vercel.json.
- Write complete README.
- Confirm .gitignore.
- Check for secrets.
- Run pytest.
- Run app locally.
- Test demo with curl.
- Verify Vercel setup if possible.
- Commit changes.
- Generate ZIP including .git.

## Repository Work and Commit Record

Repository:
https://github.com/sanchitkumar01/Context_War

Prompt 4 commit:
Minimal evidence selection and edge cases

Commit SHA:
e9d52d8ad559f908e08c036166651685855e2b9b

Prompt 5 commit:
UI, Vercel config, README

Commit SHA:
38334ab9a0d8bddaa7db70a70a2d3e88128231cc

GitHub Actions workflow commit:
3c2c8c8e4bc60e31141ace1f32994a3f3559e842

## Files Updated

- app/evidence.py
- app/parser.py
- app/rules.py
- tests/test_edge_cases.py
- public/index.html
- README.md
- vercel.json
- .gitignore
- prompt.md
- .github/workflows/verify-and-archive.yml

## Verification Status

Not confirmed:
- Full pytest execution.
- Local server startup.
- Demo curl response.
- vercel dev.
- Actual Vercel deployment.
- Successful GitHub Actions archive generation.

Do not claim these checks passed without verifying them.

## Vercel Deployment Checklist

- Import existing GitHub repository.
- Framework preset: Other.
- Root directory: ./.
- Build command: default/empty.
- No environment variables expected.
- Verify:
  - /
  - /api/health
  - POST /api/context-war

Manual hackathon check:
Load the demo and confirm:
decision = eligible
evidence = ["D1", "D3", "D5"]
