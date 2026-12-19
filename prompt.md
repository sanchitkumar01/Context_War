# Context War — Prompt Log

## Prompt 1 — Problem statement and understanding (verbatim)

I'm working on a hackathon problem called "Context War". Before we build anything, I want to check that I understand it correctly. Please do not write code yet.

Problem statement:
Build an agent for a fictional campus placement office. Given a question and 30 short records, decide whether a student qualifies for a drive. Cite at most five records.
1. Read the policy, official student records and any corrections. A final policy replaces its draft. An official correction replaces the earlier record.
2. Choose the smallest set of records that proves the answer. You can read the full packet. The five-record limit applies to the citations you return.
3. A proven disqualifier is enough to rule the student out. Otherwise, flag missing evidence or conflicting records of equal authority as insufficient information.
4. Test the agent on outdated policies, misleading messages and cases where a single changed fact reverses the answer.
Demo case: Nexa requires a CGPA of at least 7.0 and zero active backlogs (D1). Asha has a 7.2 CGPA (D3) and no active backlogs (D5). A draft requires 7.5 (D2). Return "eligible" with D1, D3 and D5 for 100 points. Returning only D1 and D3 earns 88. Adding two unrelated records to the correct three earns 85.
Required output: accept a case ID, question and documents at POST /api/context-war. Return JSON with "decision" (eligible, ineligible or insufficient_info) and "evidence" (one to five distinct document IDs). Duplicate, unknown or missing IDs, or more than five, invalidate the response.

My understanding: the packet has policy records (draft and final), official student facts, official corrections, and noise such as rumours and unrelated records. The job is to remove outdated or unofficial records, check each criterion, decide, and then return the smallest set of records that proves the decision. Extra citations and missing citations both cost points.

Delivery plan: a Python FastAPI backend plus a small web UI, in one GitHub repo, deployed on Vercel. I will only push to GitHub and import the repo in Vercel, so the repo must work on Vercel without extra steps.

Please:
1. Tell me what you got right and what you got wrong or missed.
2. List the ambiguities in the statement (for example the exact JSON field names for documents, what counts as "equal authority", and what to cite for ineligible versus insufficient_info), and propose a sensible default for each.
3. Propose a simple architecture for the repo that works on Vercel (API as a Python serverless function, UI as static files), in a few bullet points. Mention any Vercel limits that could affect us (cold starts, timeouts, read-only filesystem).
4. Keep it short and clear.

## Prompt 2 — Skeleton, endpoint, validator, Vercel layout (verbatim)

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


## Prompt 3 — Parser and rules engine (verbatim)

the parser and the rules engine. Replace the stub in app/engine.py with real logic, split into app/parser.py and app/rules.py. Keep everything rule-based and deterministic, with no external API calls, so it is fast on Vercel.

Parser: turn each document into a structured record with: id, kind (policy, student_fact, correction, other), authority (official or informal), version (draft, final or unknown), subject (student name or drive name if present), criterion (cgpa, backlogs, or other), value, operator, and references to other IDs (for example "supersedes D4", "corrects D7"). Handle phrasings such as "at least", "minimum", "not less than", ">=", "no active backlogs", "zero backlogs", "0 arrears". Treat words like chat, WhatsApp, "I heard", "rumour", "forwarded" as informal. Use the document title or type field if present.

Rules engine, in this order:
1. Identify the student and the drive from the question, and ignore records about other students or drives.
2. Remove drafts that have a final version of the same policy.
3. Remove student facts replaced by an official correction (explicit reference first, otherwise same student and same criterion with a later date or position).
4. Remove informal records.
5. Evaluate each criterion of the current policy against the current student record. Mark each as met, failed, missing or conflicting (two official records with different values and no correction between them).
6. Decide: any failed means ineligible; all met means eligible; otherwise insufficient_info.

Make the criteria generic so a new criterion is one added entry, not a rewrite. Do not hardcode the demo case. For now, evidence can be the list of records used in the decision.

Add tests/test_rules.py with: the demo case, draft ignored, final tightening the draft, correction flipping the answer, unofficial correction ignored, missing CGPA, conflicting equal-authority records. Run pytest, fix failures, commit ("Parser and rules engine"), and tell me what passed.


## Prompt 4 — Minimal evidence selection and edge-case testing (verbatim)

minimal evidence selection and edge-case testing. Create app/evidence.py and connect it to the engine.

Evidence rules:
- eligible: the current policy record(s) that state the criteria, plus exactly one current student record per criterion. For the demo case the result must be exactly ["D1", "D3", "D5"].
- ineligible: cite only the policy rule that is failed and the student record that fails it. Do not cite criteria the student passed. If the failing record is an official correction, cite the correction and not the old record.
- insufficient_info: cite the policy and the records that show the gap or the conflict (both records if equal authority).
- Never cite drafts, informal messages or unrelated records. Never exceed 5 IDs. Cite a record only if removing it would break the proof.

Then add tests/test_edge_cases.py with full 30-record packets (invent realistic noise records) for:
1. Outdated draft is ignored.
2. Draft says 7.0, final says 7.5, student has 7.2: ineligible, evidence is the final policy and the CGPA record.
3. Official correction changes CGPA 7.2 to 6.8: ineligible, evidence is the policy and the correction.
4. Misleading chat message is ignored.
5. Missing CGPA: insufficient_info.
6. Two equal-authority conflicting CGPAs: insufficient_info.
7. Backlogs proven failed and CGPA missing: ineligible.
8. A record about a different student or drive is ignored.
9. Unrelated records are never cited.
10. The API never returns duplicate, unknown, empty or more than five IDs, even for strange input.

Run all tests, fix failures, commit ("Minimal evidence selection and edge cases"), and tell me honestly what passed and what you could not verify.


## Prompt 5 — Web UI, final Vercel config and push-ready repo (verbatim)

the web UI, the final Vercel config and the push-ready repo. Do not change the backend logic.

UI (public/index.html with plain HTML, CSS and JavaScript, no build step, no frameworks, no CDN-only dependencies that could break):
- Dark theme, one page, clean and modern.
- Left panel: Case ID field, Question field, a documents box where I can paste JSON, and a "Load demo" button that fills the Asha and Nexa demo packet (D1 to D5 at least, plus a few unrelated records). A "Run analysis" button.
- Right panel: a large coloured decision badge (green eligible, red ineligible, amber insufficient_info), the cited records as cards with ID and text, and the raw JSON response in a small panel.
- In the documents list, mark each record as "cited" or "not cited" so I can see which records were chosen. Muted style for uncited ones.
- Call the API with a relative URL (/api/context-war) so it works on localhost and on Vercel without configuration.
- Handle errors (invalid JSON, server error) with a clear message.
- Show only what the API returns. No invented statistics, no confidence scores, no "RAG" or "AI-powered" claims.

Deployment:
- Finalise vercel.json so that "/" serves public/index.html and /api/* goes to the Python function. Make sure /api/context-war and /api/health both work.
- Write a clear README.md: what the project does, the rules, how to run locally, how to run tests, an example curl for the demo case with the expected response, and a short "Deploy on Vercel" section.
- Confirm .gitignore excludes __pycache__, .venv, .env, .vercel and .pytest_cache, and that no secrets are in the repo.

Checks:
1. Run the full test suite.
2. Run the app locally, call the demo with curl, and show me the real response. If you can, also run "vercel dev" or an equivalent local check, and tell me clearly if you could not verify the Vercel setup.
3. Commit ("UI, Vercel config, README").
4. Give me the project as a zip as well, including the .git folder.

Finally, give me an exact checklist for what I do next: create a GitHub repo, push, import the repo in Vercel (framework preset, root directory, any settings to change), and the URL paths to open to verify (/, /api/health, and a curl for POST /api/context-war). Also tell me the one thing I should verify manually before submitting.
