"""A place keeps its Entry's document (ADR-5.2)."""

from __future__ import annotations

from ..config.config import Registry
from ..documents.forms import root_title
from ..documents.markdown import parse


def document_title(data: bytes) -> str:
    """The title of the document that a file's `data` holds, as every read gives it, an id before it included."""
    return root_title(parse(data))


def entry_title(registry: Registry, number: int, title: str) -> str:
    """`title` less the id of entry `number`, in a prefix of `registry`, that `tessr mint` writes before it."""
    lead, _, rest = title.partition(" — ")
    return rest if rest and registry.id_number(lead) == number else title
