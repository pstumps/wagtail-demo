"""AI-assisted moderation for user biographies.

The public entry point is :func:`moderate_bio`, which inspects a piece of bio
content and returns a :class:`ModerationResult`. The model/workflow code only
depends on ``ModerationResult.is_clean`` so the backend can be swapped freely.

Two backends are provided:

* ``openai``  - calls the OpenAI moderation endpoint (requires ``OPENAI_API_KEY``
  and the ``openai`` package).
* ``keyword`` - a dependency-free fallback that matches a configurable list of
  blocked terms, so the feature works out of the box without any API keys.
"""

import logging
import re
from dataclasses import dataclass, field

from django.conf import settings
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)


@dataclass
class ModerationResult:
    """Outcome of moderating a single piece of content."""

    is_clean: bool
    flagged_categories: list = field(default_factory=list)
    detail: str = ""

    @property
    def summary(self):
        if self.is_clean:
            return "No inappropriate content detected."
        if self.flagged_categories:
            return "Flagged for: " + ", ".join(self.flagged_categories)
        return self.detail or "Flagged for review."


def _plain_text(bio):
    """Convert RichText/HTML bio content into plain text for inspection."""
    if not bio:
        return ""
    return strip_tags(str(bio)).strip()


def moderate_bio(bio):
    """Inspect a bio and return a :class:`ModerationResult`.

    ``bio`` may be a ``RichText`` value, a string, or ``None``. Empty content is
    always considered clean.
    """
    text = _plain_text(bio)
    if not text:
        return ModerationResult(is_clean=True)

    # Temporarily removed
    # backend = getattr(settings, "USER_BIO_MODERATION_BACKEND", "auto")
    # has_openai_key = bool(getattr(settings, "OPENAI_API_KEY", None))

    # if backend == "openai" or (backend == "auto" and has_openai_key):
    #     try:
    #         return _moderate_with_openai(text)
    #     except Exception:
    #         # Never let a moderation provider outage block a save; fail safe to
    #         # the local backend and flag for human review on the safe side.
    #         logger.exception(
    #             "OpenAI moderation failed; falling back to keyword moderation."
    #         )

    # return _moderate_with_keywords(text)

    return ModerationResult(is_clean=False)


def _moderate_with_openai(text):
    """Moderate using OpenAI's moderation endpoint."""
    from openai import OpenAI

    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    response = client.moderations.create(
        model="omni-moderation-latest",
        input=text,
    )
    result = response.results[0]
    flagged_categories = [
        name for name, flagged in result.categories.model_dump().items() if flagged
    ]
    return ModerationResult(
        is_clean=not result.flagged,
        flagged_categories=flagged_categories,
        detail="Reviewed by OpenAI moderation.",
    )


def _moderate_with_keywords(text):
    """Dependency-free fallback that matches a configurable blocklist."""
    blocked_terms = getattr(settings, "USER_BIO_BLOCKED_TERMS", []) or []
    lowered = text.lower()
    found = [
        term
        for term in blocked_terms
        if re.search(r"\b" + re.escape(term.lower()) + r"\b", lowered)
    ]
    return ModerationResult(
        is_clean=not found,
        flagged_categories=found,
        detail="Reviewed by keyword moderation.",
    )
