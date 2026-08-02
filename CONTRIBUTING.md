# Making Changes to This Project

## First-time setup (if you don't already have it running)

```bash
git clone https://github.com/tanvidivate20-del/chai-hr-policy-assistant.git
cd chai-hr-policy-assistant
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then add your own ANTHROPIC_API_KEY in .env
python ingest.py                # builds the local search index
```

`.env`, the SQLite database, and the search index files (`data/`) are all gitignored on purpose — they're either secrets or things regenerated from the policy documents, not things that belong in version control. Every clone needs its own `.env` and its own `python ingest.py` run.

## Changing a policy document

1. Edit `global_hr_manual.md`, `kenya_supplement.md`, `mozambique_supplement.md`, or `india_supplement.md` directly. Keep the existing heading structure (`## Section N: Title`, `### N.N Subsection Title`) — that's what the ingestion parser splits on.
2. Re-index locally so you can test the change: `python ingest.py`, or click **"🔄 Re-index documents"** in the app's sidebar.
3. Test it: ask a relevant question in the app and confirm the new/changed content shows up with the right citation.
4. Commit and push (see below). You do **not** need to commit `data/` — anyone who pulls your change just runs `python ingest.py` themselves.

## Changing code (app.py, retrieval.py, etc.)

1. Make your change.
2. If you touched the pipeline (retrieval, generation, verification), run the edge-case suite before committing: `python test_edge_cases.py` — it should still show `7/7 passed`.
3. Commit and push (see below).

## Adding a new Python dependency

```bash
pip install <package>
pip freeze | grep -i <package>   # get the exact version that was resolved
```

Add that exact `package==version` line to `requirements.txt` and commit it.

## Committing and pushing

```bash
git pull                          # get the latest changes first
# ...make your edits...
git status                        # see what changed
git add <file>                    # or `git add .` for everything changed
git commit -m "short description of the change"
git push
```

If you're not sure whether something should be committed, check `git status` — if a file you don't recognize shows up as untracked (e.g. `.env`, `query_log_export.csv`, anything under `data/`), don't add it; it's either a secret or real HR query data that shouldn't be in git. `.gitignore` already excludes the usual suspects, but always worth a glance before `git add .`.
