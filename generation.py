"""Stage 3 — Generation Agent (LLM call #1, Sonnet).

Answers the question using only the retrieved excerpts, and returns a
structured {answer, citations, override_detected, override_note} object via
Claude's JSON-schema structured outputs — this sidesteps regex-parsing the
citations out of free text entirely.
"""

import json

import anthropic

import config
from utils import PipelineError

SYSTEM_PROMPT = (
    "Answer the HR staff member's question using ONLY the provided document "
    "excerpts below. For every factual claim, cite the exact document name and "
    "section number. If a country-specific excerpt contradicts or overrides a "
    "global excerpt on the same topic, explicitly state this as an override, "
    "explaining both positions. If the excerpts don't contain enough "
    "information to answer confidently, say so explicitly rather than guessing."
)

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {
            "type": "string",
            "description": (
                "The answer to the HR staff member's question, grounded only "
                "in the provided excerpts."
            ),
        },
        "citations": {
            "type": "array",
            "description": "Every document + section actually relied on for the answer.",
            "items": {
                "type": "object",
                "properties": {
                    "document": {"type": "string"},
                    "section": {"type": "string"},
                },
                "required": ["document", "section"],
                "additionalProperties": False,
            },
        },
        "override_detected": {
            "type": "boolean",
            "description": (
                "True if a country-specific excerpt contradicts or overrides a "
                "global excerpt on the same topic."
            ),
        },
        "override_note": {
            "anyOf": [{"type": "string"}, {"type": "null"}],
            "description": (
                "Explanation of the override, covering both the global and "
                "country-specific positions. Null if override_detected is false."
            ),
        },
    },
    "required": ["answer", "citations", "override_detected", "override_note"],
    "additionalProperties": False,
}


def format_chunk(chunk):
    section_label = chunk["section_number"] or chunk["section_title"]
    return (
        f"[Document: {chunk['document_name']} | Section: {section_label} "
        f"({chunk['section_title']}) | Last updated: {chunk['last_updated_date']}]\n"
        f"{chunk['text']}"
    )


def generate_answer(question, chunks, fell_back_to_global):
    """Returns {'answer', 'citations', 'override_detected', 'override_note'}.

    Raises anthropic.APIError subclasses on failure — callers should catch
    those and show a friendly message rather than crash.
    """
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    excerpts = "\n\n".join(format_chunk(c) for c in chunks)

    fallback_note = ""
    if fell_back_to_global:
        fallback_note = (
            "\n\nNote: the selected country's supplement had no relevant "
            "content for this question. The excerpts below are from the "
            "global HR manual instead — say so explicitly in your answer."
        )

    user_content = f"Question: {question}\n\nDocument excerpts:\n{excerpts}{fallback_note}"

    response = client.messages.create(
        model=config.GENERATION_MODEL,
        # claude-sonnet-5 runs adaptive thinking by default, and max_tokens is
        # a hard cap on thinking + answer text combined. A genuinely complex,
        # multi-part question can push thinking alone past 600 tokens, so this
        # needs real headroom above the visible answer length (observed peak
        # ~2050 tokens total on a multi-topic question) — not just enough for
        # the JSON text itself.
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
        output_config={"format": {"type": "json_schema", "schema": RESPONSE_SCHEMA}},
    )

    if response.stop_reason == "refusal":
        raise PipelineError(
            "The AI declined to answer this question. Try rephrasing it, or "
            "escalate directly to Legal/Compliance."
        )

    text_blocks = [b.text for b in response.content if b.type == "text"]
    if not text_blocks:
        raise PipelineError(
            f"The AI returned no answer text (stop_reason={response.stop_reason!r}). "
            "Please try again."
        )

    try:
        return json.loads(text_blocks[0])
    except json.JSONDecodeError as exc:
        raise PipelineError(f"The AI's response could not be parsed: {exc}") from exc
