"""Stage 4 — Verification Agent (LLM call #2, Haiku).

Checks the Stage 3 answer against the SAME retrieved chunks (not the whole
corpus) and returns a structured is_fully_supported / unsupported_claims
verdict via JSON-schema structured outputs.
"""

import json

import anthropic

import config
from generation import format_chunk
from utils import PipelineError

SYSTEM_PROMPT = (
    "You are checking whether an answer is fully supported by the provided "
    "source excerpts, not just textually similar to them but logically "
    "supported. For each factual claim in the answer, confirm it is directly "
    "supported. Return a JSON object with is_fully_supported (true/false) and, "
    "if false, which specific claims are unsupported."
)

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "is_fully_supported": {"type": "boolean"},
        "unsupported_claims": {
            "type": "array",
            "description": (
                "Specific claims from the answer that are not directly "
                "supported by the excerpts. Empty if is_fully_supported is true."
            ),
            "items": {"type": "string"},
        },
    },
    "required": ["is_fully_supported", "unsupported_claims"],
    "additionalProperties": False,
}


def verify_answer(answer_text, chunks):
    """Returns {'is_fully_supported': bool, 'unsupported_claims': [str]}.

    Raises anthropic.APIError subclasses on failure — callers should catch
    those and show a friendly message rather than crash.
    """
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    excerpts = "\n\n".join(format_chunk(c) for c in chunks)
    user_content = f"Answer to check:\n{answer_text}\n\nSource excerpts:\n{excerpts}"

    response = client.messages.create(
        model=config.VERIFICATION_MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
        output_config={"format": {"type": "json_schema", "schema": RESPONSE_SCHEMA}},
    )

    if response.stop_reason == "refusal":
        raise PipelineError(
            "The AI declined to verify this answer. Please try again."
        )

    text_blocks = [b.text for b in response.content if b.type == "text"]
    if not text_blocks:
        raise PipelineError(
            f"The verification step returned no result (stop_reason={response.stop_reason!r}). "
            "Please try again."
        )

    try:
        return json.loads(text_blocks[0])
    except json.JSONDecodeError as exc:
        raise PipelineError(f"The verification response could not be parsed: {exc}") from exc
