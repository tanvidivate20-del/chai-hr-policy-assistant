# CHAI HR Policy Q&A Assistant

An internal Streamlit tool that lets HR staff ask natural-language questions about CHAI HR policy and get an answer grounded in the actual policy documents — the global HR manual plus country-specific supplements (Kenya, Mozambique, India). Every answer is fact-checked against its sources before being shown; if it isn't fully supported, the tool tells the user to escalate to Legal/Compliance instead of guessing.

## How it works

1. **Ingestion** (`ingest.py`) parses the 4 markdown policy documents into section-level chunks and embeds them with `sentence-transformers` (`all-MiniLM-L6-v2`).
2. **Retrieval** (`retrieval.py`) searches the selected country's chunks by cosine similarity; if nothing scores above a relevance threshold, it falls back to the global manual.
3. **Generation** (`generation.py`) calls Claude (Sonnet) to answer the question using only the retrieved excerpts, with citations and override detection.
4. **Verification** (`verification.py`) calls Claude (Haiku) to fact-check the generated answer against the same excerpts. If it isn't fully supported, the answer is replaced with a "Not covered — escalate to Legal/Compliance" message.

Every query is logged to a local SQLite database (`data/hr_assistant.db`), including thumbs up/down feedback.

## Setup

1. **Create and activate a virtual environment:**

   ```bash
   python3 -m venv venv
   source venv/bin/activate        # Windows: venv\Scripts\activate
   ```

2. **Install dependencies** (this pulls in PyTorch via `sentence-transformers` — the first install can take a few minutes and a few hundred MB):

   ```bash
   pip install -r requirements.txt
   ```

3. **Add your Anthropic API key:**

   ```bash
   cp .env.example .env
   ```

   Then open `.env` and set `ANTHROPIC_API_KEY=sk-ant-...`. Get a key from the [Anthropic Console](https://console.anthropic.com/).

   `RELEVANCE_THRESHOLD` in `.env` is optional — it defaults to `0.55` (calibrated against these specific documents; see the comment in `.env.example` if you want to re-tune it after seeing real query patterns).

4. **Build the document index** (required before first run, and after every policy edit):

   ```bash
   python ingest.py
   ```

   This parses the 4 `.md` files, embeds every section, and writes `data/chunks.json` + `data/embeddings.npy`, and populates the `document_chunks` SQLite table.

## Running the app

```bash
streamlit run app.py
```

Opens at `http://localhost:8501`. Fill in the form (only **Country** currently affects which documents are searched — the other dropdowns are captured for future use), ask a question, and submit.

## Updating a policy document

Edit any of `global_hr_manual.md`, `kenya_supplement.md`, `mozambique_supplement.md`, or `india_supplement.md`, then either:

- Click **"🔄 Re-index documents"** in the app's sidebar, or
- Run `python ingest.py` from the terminal.

No code changes are needed — chunking, embeddings, and the database table are all rebuilt from the current file contents.

## Running the edge-case tests

```bash
python test_edge_cases.py
```

This is a live integration test against the real pipeline (it makes real Anthropic API calls), so it needs a working `.env` and an up-to-date index. It runs the 7 required scenarios — a global-only question, a country override, a fallback-to-global case, the cross-border remote-work case, a Mozambique-vs-India comparison, a hazard-pay question, and empty/nonsense input — and prints a `PASS`/`FAIL` line per case plus a final `N/7 passed` summary.

## Project layout

```
config.py            # settings: models, threshold, paths
db.py                 # SQLite schema + helpers
ingest.py             # Stage 1: chunking + embedding
retrieval.py          # Stage 2: cosine search + country/global fallback
generation.py          # Stage 3: Claude Sonnet generation agent
verification.py       # Stage 4: Claude Haiku verification agent
app.py                # Streamlit frontend
utils.py               # shared helpers (question validation)
test_edge_cases.py    # the 7 required edge-case scenarios
data/                  # chunks.json, embeddings.npy, hr_assistant.db (all regenerated/created at runtime)
```

## Known limitations

- Employee Type, Work Type, Staff Type, and Risk Designation are captured in the query log but don't currently affect retrieval — only Country does.
- `RELEVANCE_THRESHOLD` was calibrated against these 4 documents with `all-MiniLM-L6-v2`; if you add substantially different documents, re-check it against a few real queries.
- `hr_staff_name` is a free-text field with no real authentication, per the original spec.
