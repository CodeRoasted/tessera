"""More candidates than a list shows, answered by their continuations (ADR-31.2.6): the one rule of the shell's
completion, for the ids the engine lists and the codes the command line lists alike."""

from __future__ import annotations

LIMIT = 200
"""The candidates an answer holds at most, the editor's completion's cap."""
STEM = "stem"


def continued(candidates: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """More than `LIMIT` candidates answered as their continuations (ADR-31.2.6): with `L` the longest prefix
    all share, each candidate's first `len(L) + 1` characters, or the candidate itself when it is `L`, each once, in
    byte order; a continuation that is a candidate keeps its line, any other is a stem described `<n> more`."""
    if len(candidates) <= LIMIT:
        return candidates
    words = [candidate for candidate, _, _ in candidates]
    shared = words[0]
    for each in words[1:]:
        while not each.startswith(shared):
            shared = shared[:-1]
    lines = {candidate: (candidate, kind, described) for candidate, kind, described in candidates}
    counted: dict[str, int] = {}
    for each in words:
        key = each if each == shared else each[:len(shared) + 1]
        counted[key] = counted.get(key, 0) + 1
    return [lines[key] if key in lines else (key, STEM, f"{count} more")
            for key, count in sorted(counted.items(), key=lambda item: item[0].encode("utf-8"))]


