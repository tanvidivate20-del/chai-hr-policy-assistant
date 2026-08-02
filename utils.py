"""Small dependency-free helpers shared between app.py and the test script."""


def validate_question(question):
    """Returns True if the question is non-empty after stripping whitespace."""
    return bool(question and question.strip())


class PipelineError(Exception):
    """Raised for pipeline failures that aren't a raw anthropic SDK exception
    (e.g. a safety refusal, or a response with no parseable text block) so
    app.py can show a specific, actionable message instead of a generic one.
    """
