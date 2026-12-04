# GramPath AI
RuralConnect 2026 — from eligibility to achievement.

A local full-stack hackathon prototype to help rural students navigate scholarship applications. The existing interface is retained. Python's built-in HTTP server and SQLite make the demo portable and avoid third-party installations or paid services.

## Run in VS Code (Windows)
1. Extract the ZIP and open the GramPath_AI_Final folder in VS Code.
2. Install Python 3.10 or later if needed. Open Terminal → New Terminal.
3. Run `python server.py` (or `py -3 server.py`). Alternatively double-click `start.bat`.
4. Open http://localhost:8000 in Chrome or Edge. Keep the terminal running. Stop with Ctrl+C.

No npm install, pip install, API key, or internet connection is required for the local features. Internet is needed for external portal/map links and some browser speech recognition services. Do not open index.html with Live Server: that does not start the database API.

## Demo flow
- Open Eligibility Check and use the fictional profile. Try a high income to see a failing rule.
- Select a practice opportunity. Change document statuses in Document Lab; Deadline Planner updates.
- Ask the Guide about income certificates, deadlines, verification or failed payments in English or Hindi.
- Use Local Assistance for a map search and Payment Rescue for suggested next steps.
- Open Database, click Refresh records and inspect the actual SQLite counts. Restart the server and refresh the same browser to see persistence.
- Judge Demo walks through the student journey. Use synthetic documents only.

## Architecture
Browser (HTML/CSS/JavaScript) → JSON HTTP API (Python) → SQLite (`data/grampath.sqlite3`, auto-created and seeded on startup). Browser storage and a service worker provide an offline fallback. Session IDs isolate demo records within the local instance; this is not a production authentication system.

API: GET `/api/catalog`, GET/PUT `/api/state`, POST `/api/eligibility`, POST `/api/guide`, GET `/api/database`. Requests carry `X-Gram-Session` (32 hex characters). SQLite stores catalog, guidance, anonymous checklist and eligibility results; not raw income, marks or uploaded files. Chat history is saved locally in the browser, not SQLite. Do not enter personal details.

## Scope and limitations
The four opportunities and their rules, dates and document processing times are practice examples, NOT verified live government requirements. Official portal links are references, not live integrations. The guide uses database-backed keyword retrieval and deterministic rules, not an LLM. Image checks use browser canvas for resolution, contrast and brightness; there is no OCR, genuine certificate verification, official payment tracking or bank integration. The local server is intended for demonstration, not public production hosting. The planned React/FastAPI/PostgreSQL/RAG architecture is a future upgrade, not the current implementation. Review the code and disclose AI assistance as required by hackathon rules.
