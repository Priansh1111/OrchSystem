"""Choose between the local AI model and the rules."""

import logging
from datetime import date

from ai_extractor import AIExtractionError, extract_with_ai
from orchestrator import analyze_text

ENGINES = ("auto", "rules")

logger = logging.getLogger(__name__)


def analyze_message(
    text: str, base_date: date | None = None, engine: str = "auto"
) -> dict:
    """Analyse a message.

    "auto" uses the local model and falls back to the rules if it fails. "rules"
    skips the model. The result says which engine produced it.
    """
    if engine not in ENGINES:
        raise ValueError(f"Unknown engine: {engine}")

    base_date = base_date or date.today()
    notice = ""
    if engine == "auto":
        try:
            return {"engine": "ai", "notice": "", **extract_with_ai(text, base_date)}
        except AIExtractionError as error:
            logger.warning("AI extraction failed: %s (%r)", error, error.__cause__)
            notice = f"Used the rules because {error}."

    return {"engine": "rules", "notice": notice, **analyze_text(text, base_date)}
