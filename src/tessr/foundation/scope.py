"""A scope's grammar (ADR-33.2.1), stated once: what the configuration takes as a scope, what a foreign Citation's
head reads as one, and what a knowledge base's trust file may rename a part to (ADR-38.2.2)."""

from __future__ import annotations

import re

SCOPE = r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?"
"""Lowercase letters and digits with inner `-`, 1 to 64 characters."""
SCOPE_NAME = re.compile(rf"{SCOPE}\Z")
"""A whole string that is a scope."""
