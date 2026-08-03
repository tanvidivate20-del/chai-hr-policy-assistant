"""Central settings for the CHAI HR Policy Q&A Assistant."""

import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()


def _get_secret(name: str, default: str = "") -> str:
    # Streamlit Community Cloud exposes Settings->Secrets via st.secrets,
    # not os.environ, so fall back to that when the env var isn't set.
    value = os.environ.get(name)
    if value:
        return value
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

CHUNKS_PATH = DATA_DIR / "chunks.json"
EMBEDDINGS_PATH = DATA_DIR / "embeddings.npy"
DB_PATH = DATA_DIR / "hr_assistant.db"

ANTHROPIC_API_KEY = _get_secret("ANTHROPIC_API_KEY", "")

# Cosine similarity threshold below which a country-scoped search falls back
# to searching the global manual instead. Tunable via env var without a code
# change, since the "right" value depends on real query patterns.
RELEVANCE_THRESHOLD = float(_get_secret("RELEVANCE_THRESHOLD", "0.55"))

TOP_K = 3

EMBEDDING_MODEL = "all-MiniLM-L6-v2"
GENERATION_MODEL = "claude-sonnet-5"
VERIFICATION_MODEL = "claude-haiku-4-5"

COUNTRY_FILES = {
    "global": "global_hr_manual.md",
    "kenya": "kenya_supplement.md",
    "mozambique": "mozambique_supplement.md",
    "india": "india_supplement.md",
}

NOT_COVERED_MESSAGE = (
    "Not covered in available documents — please escalate to Legal/Compliance."
)
