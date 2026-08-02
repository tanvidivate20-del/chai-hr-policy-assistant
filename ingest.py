"""Stage 1 — Ingestion & Chunking.

Parses the 4 policy markdown files into section-level chunks, embeds them
with sentence-transformers, and writes data/chunks.json + data/embeddings.npy.
Also rebuilds the SQLite document_chunks table.

Run directly (`python ingest.py`) after editing any policy document — this is
the "Re-index documents" command. No code changes are needed for a policy
update, only re-running this script (or clicking "Re-index documents" in the
Streamlit sidebar, which calls run_ingestion() below).
"""

import json
import re

import numpy as np

import config
import db

H2_RE = re.compile(r"^##\s+(?:Section\s+(\d+):?\s*)?(.*)$")
H3_RE = re.compile(r"^###\s+(?:(\d+\.\d+)\s+)?(.*)$")
LAST_UPDATED_RE = re.compile(r"^Last updated:\s*(.+)$")


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def parse_markdown(text):
    """Return (last_updated_date, [{'section_number', 'section_title', 'text'}])."""
    lines = text.splitlines()

    last_updated = None
    for line in lines[:5]:
        m = LAST_UPDATED_RE.match(line.strip())
        if m:
            last_updated = m.group(1).strip()
            break

    chunks = []

    current_h2_num = None
    current_h2_title = None
    current_h2_body = []
    current_h2_has_h3_child = False

    current_h3_num = None
    current_h3_title = None
    current_h3_body = []
    in_h3 = False

    def flush_h3():
        nonlocal current_h3_num, current_h3_title, current_h3_body, in_h3
        if in_h3:
            body = "\n".join(current_h3_body).strip()
            if body:
                chunks.append(
                    {
                        "section_number": current_h3_num,
                        "section_title": current_h3_title,
                        "text": f"{current_h3_title}\n{body}",
                    }
                )
        current_h3_num = None
        current_h3_title = None
        current_h3_body = []
        in_h3 = False

    def flush_h2_if_orphan():
        # Some "##" sections (e.g. Mozambique "Language Requirements") have
        # body text directly under them with no "###" children at all — those
        # become their own chunk instead of being silently dropped.
        if current_h2_title is not None and not current_h2_has_h3_child:
            body = "\n".join(current_h2_body).strip()
            if body:
                chunks.append(
                    {
                        "section_number": current_h2_num,
                        "section_title": current_h2_title,
                        "text": f"{current_h2_title}\n{body}",
                    }
                )

    for line in lines:
        h2m = H2_RE.match(line)
        h3m = None if h2m else H3_RE.match(line)

        if h2m:
            flush_h3()
            flush_h2_if_orphan()
            current_h2_num = h2m.group(1)
            current_h2_title = h2m.group(2).strip()
            current_h2_body = []
            current_h2_has_h3_child = False
            continue

        if h3m:
            flush_h3()
            current_h3_num = h3m.group(1)
            current_h3_title = h3m.group(2).strip()
            current_h3_body = []
            in_h3 = True
            current_h2_has_h3_child = True
            continue

        if line.strip() == "---":
            continue

        if in_h3:
            current_h3_body.append(line)
        elif current_h2_title is not None:
            current_h2_body.append(line)

    flush_h3()
    flush_h2_if_orphan()

    return last_updated, chunks


def build_all_chunks():
    all_chunks = []
    for country, filename in config.COUNTRY_FILES.items():
        path = config.BASE_DIR / filename
        text = path.read_text(encoding="utf-8")
        last_updated, sections = parse_markdown(text)
        for section in sections:
            section_number = section["section_number"]
            slug_source = section_number or section["section_title"]
            chunk_id = f"{country}_{_slug(slug_source)}"
            all_chunks.append(
                {
                    "chunk_id": chunk_id,
                    "document_name": filename,
                    "country": country,
                    "section_number": section_number,
                    "section_title": section["section_title"],
                    "text": section["text"],
                    "last_updated_date": last_updated,
                }
            )
    return all_chunks


def run_ingestion():
    """Parse all documents, embed the chunks, and persist to disk + SQLite.

    Returns the list of chunks that were indexed (for logging/UI feedback).
    """
    # Imported lazily so retrieval.py's own import of ingest (if any) and the
    # test script don't pay the torch/sentence-transformers load cost unless
    # ingestion is actually being run.
    from sentence_transformers import SentenceTransformer

    chunks = build_all_chunks()
    if not chunks:
        raise RuntimeError("No chunks were parsed from the policy documents.")

    model = SentenceTransformer(config.EMBEDDING_MODEL)
    texts = [chunk["text"] for chunk in chunks]
    embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    embeddings = np.asarray(embeddings, dtype=np.float32)

    config.CHUNKS_PATH.write_text(json.dumps(chunks, indent=2), encoding="utf-8")
    np.save(config.EMBEDDINGS_PATH, embeddings)

    db.rebuild_chunks(chunks)

    return chunks


if __name__ == "__main__":
    indexed = run_ingestion()
    by_country = {}
    for c in indexed:
        by_country[c["country"]] = by_country.get(c["country"], 0) + 1
    print(f"Indexed {len(indexed)} chunks:")
    for country, count in by_country.items():
        print(f"  {country}: {count}")
