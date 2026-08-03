# Project Guide — What's in This Repo

This file explains what this project is, what every file does, and where to look first depending on who you are. If you just want to *run* the app, see `README.md` for the exact commands — this file is more about understanding the pieces.

## What is this app?

It's an internal tool for CHAI HR staff to ask a question in plain English (e.g. *"What is maternity leave in Kenya?"*) and get back an answer that's grounded in the real HR policy documents — with citations, an automatic flag if a country's rules override the global policy, and a safety check that refuses to guess if the documents don't actually cover the question.

## Where to start, depending on who you are

**Just want to try the app, no coding needed:**
Read `README.md`, follow the "Setup" and "Running the app" sections, then use the app in your browser. You don't need to open any other file.

**Testing/reviewing the app's behavior:**
Start with `README.md` to get it running, then look at `test_edge_cases.py` — it lists the 7 specific scenarios the app is expected to handle correctly (overrides, fallbacks, ambiguous questions, etc.) and you can run it to see pass/fail for each.

**Want to understand or change how it works:**
Read this file for the map, then `CONTRIBUTING.md` for the exact steps to make a change and push it. `PROMPTS.md` has the full history of how this was built and why, including two real bugs that came up and how they were fixed — useful if you want the reasoning behind a decision.

**Want to update a policy (e.g. this year's leave days changed):**
You only need to touch the four `.md` policy files described below, then follow the "Changing a policy document" section in `CONTRIBUTING.md`.

## File-by-file reference

### Documentation (read these, don't need to run anything)

| File | What it is |
|---|---|
| `README.md` | How to install and run the app. Start here to actually use it. |
| `CONTRIBUTING.md` | Step-by-step instructions for making a change (policy or code) and pushing it to GitHub. |
| `PROMPTS.md` | A running log of every instruction given to Claude while building this, plus the two real bugs found after launch and how they were diagnosed and fixed. Good for understanding *why* something works the way it does. |
| `PROJECT_GUIDE.md` | This file. |

### The policy documents (the actual source data)

These are the only files a non-technical HR/policy person should ever need to edit. The app reads these directly — there's no separate database of policy text to keep in sync.

| File | What it is |
|---|---|
| `global_hr_manual.md` | The baseline HR policy that applies to all CHAI staff everywhere, unless a country supplement overrides it. |
| `kenya_supplement.md` | Kenya-specific rules (e.g. Kenya's statutory maternity leave, which overrides the global figure). |
| `mozambique_supplement.md` | Mozambique-specific rules. |
| `india_supplement.md` | India-specific rules. |

**Important:** after editing any of these, you must re-run the indexing step (`python ingest.py`, or the "Re-index documents" button in the app) before the change shows up in answers. Details in `CONTRIBUTING.md`.

### Configuration and secrets

| File | What it is |
|---|---|
| `.env.example` | A template showing what secrets/settings the app needs (an Anthropic API key, and an optional relevance-tuning setting). Copy this to `.env` and fill in real values — `.env` itself is never committed to GitHub. |
| `.gitignore` | Tells git which files to never track/upload — the real `.env`, the local database, generated search-index files, and any exported query logs (since those can contain real staff questions). |
| `requirements.txt` | The exact list of Python packages (and versions) the app needs. Used by `pip install -r requirements.txt`. |
| `config.py` | Central settings in code: which Claude models are used, the relevance-matching threshold, and where data files live. You'd only edit this to change a model name or tuning number, not for everyday use. |

### The 4-stage answer pipeline (the "brain" of the app)

These files do the actual work, in order, every time someone asks a question:

| File | Stage | What it does |
|---|---|---|
| `ingest.py` | 1 — Ingestion | Reads the 4 policy `.md` files, splits them into sections, and turns each section into a searchable numeric representation ("embedding"). Run this whenever a policy document changes. |
| `retrieval.py` | 2 — Retrieval | Given a question, finds the most relevant policy sections for the selected country. If that country's document doesn't cover the topic well enough, it automatically searches the global manual instead. |
| `generation.py` | 3 — Generation | Sends the question and the relevant policy excerpts to Claude (Sonnet), which writes the actual answer — with citations, and a flag if a country rule overrides the global one. |
| `verification.py` | 4 — Verification | Sends the generated answer back to Claude (a second, different call, Haiku) to fact-check it against the *same* excerpts. If anything in the answer isn't directly supported, the app refuses to show it and tells the user to escalate to Legal/Compliance instead of risking a wrong answer. |

### The app itself and shared helpers

| File | What it is |
|---|---|
| `app.py` | The Streamlit web app — the actual screens you interact with (the question form, and the answer/citations/feedback screen). This is what `streamlit run app.py` starts. |
| `db.py` | Sets up and manages the local database: one table of policy sections (rebuilt every re-index), and one table logging every question ever asked (with the answer, citations, and thumbs up/down feedback) — this table is never overwritten, only added to. |
| `utils.py` | A couple of small helper functions shared by the app and the tests (e.g. checking a question isn't empty). |

### Tests

| File | What it is |
|---|---|
| `test_edge_cases.py` | Runs 7 specific real-world scenarios against the live app (a global-only question, a country override, a fallback case, an ambiguous question, a cross-country comparison, a hazard-pay question, and empty/nonsense input) and prints PASS/FAIL for each. Run with `python test_edge_cases.py`. Needs a real API key since it makes real calls, same as the app. |

### Generated at runtime (never edit these directly, never need to look inside them)

These aren't in GitHub — they're created automatically on your own machine the first time you run the app or the indexing step.

| File/folder | What it is |
|---|---|
| `data/chunks.json` | The policy documents, split into sections, in a machine-readable format. Rebuilt by `ingest.py`. |
| `data/embeddings.npy` | The numeric search index that makes retrieval fast. Rebuilt by `ingest.py`. |
| `data/hr_assistant.db` | The local database — policy sections plus the full history of every question asked. Grows as the app is used; never commit this to GitHub (it can contain real, sensitive staff questions). |
| `venv/` | An isolated Python environment with all the required packages installed. Created once during setup; not something you open or edit. |
