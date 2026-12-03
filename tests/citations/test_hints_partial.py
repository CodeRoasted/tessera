"""The title table's cost bound (ADR-22.2.1, AC-201 as amended): a prompt tokenises at most 256 KiB of documents whose
token sets the derived index lacks, in memory and recording nothing; past that bound the answer is partial, the
address and term classes only with `"partial": true`, while the engine's background build tokenises and records every
set, after which the same prompt gets the complete answer. In process, on a `Service` whose index was emptied, so
every document's set is missing and the bytes a prompt must tokenise are the entries' files, counted here."""

from __future__ import annotations

import time
from pathlib import Path

from support.world import index_root, local_repo_with
from tessr.citations import hints

REGISTRIES = """\
schema = 14

[project]
name = "partial"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
PROMPT = "see DEC-2 when minting and the ledger"
WAIT_SECONDS = 30.0


def bound_repo(world, total: int) -> Path:
    """Two entries whose files hold `total` bytes in all: DEC-1 "Minting and the ledger", and DEC-2 padded."""
    first = "# DEC-1 — Minting and the ledger\n\nThe text of a decision.\n"
    head = "# DEC-2 — Assorted remarks\n\nThe text of a decision and the ledger.\n"
    pad = total - len(first.encode("utf-8")) - len(head.encode("utf-8")) - 1
    files = {"docs/dec/DEC-1.md": first, "docs/dec/DEC-2.md": head + ("filler " * pad)[:pad] + "\n"}
    assert sum(len(text.encode("utf-8")) for text in files.values()) == total
    repo = local_repo_with(world, files, registries=REGISTRIES, adopt=("docs/dec",))
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    return repo


def emptied_service(repo: Path):
    from tessr.engine.service import Service
    service = Service(repo)
    service.rebuild_index()
    return service


def word_records(repo: Path) -> list[str]:
    folder = index_root(repo) / hints.WORDS
    return sorted(path.name for path in folder.rglob("*") if path.is_file()) if folder.exists() else []


def answer(service) -> tuple[list[tuple[str, str]], bool]:
    payload = service.hint(PROMPT, "worktree")
    return [(item["address"], item["class"]) for item in payload["items"]], payload["partial"]


def test_the_bound_is_256_kib_and_a_prompt_within_it_answers_whole_and_records_nothing(world):
    assert hints.PROMPT_TOKENISE_BYTES == 256 * 1024
    repo = bound_repo(world, hints.PROMPT_TOKENISE_BYTES)
    service = emptied_service(repo)
    assert answer(service) == ([("DEC-2", "address"), ("DEC-1", "title")], False), \
        "a prompt with 256 KiB of documents to tokenise did not get the complete answer"
    assert word_records(repo) == [], "a prompt wrote a token-set record; only the background build records"


def test_past_the_bound_the_answer_is_partial_until_the_background_build_records_every_set(world):
    repo = bound_repo(world, hints.PROMPT_TOKENISE_BYTES + 1)
    service = emptied_service(repo)
    assert answer(service) == ([("DEC-2", "address")], True), \
        "past 256 KiB a prompt got a title (or a near) item, or an answer not marked partial"
    deadline = time.monotonic() + WAIT_SECONDS
    found = answer(service)
    while found[1] and time.monotonic() < deadline:
        time.sleep(0.05)
        found = answer(service)
    assert found == ([("DEC-2", "address"), ("DEC-1", "title")], False), \
        f"the background build did not complete the table within {WAIT_SECONDS:.0f} s: {found}"
    assert len(word_records(repo)) == 2, f"the background build recorded {word_records(repo)}, not both documents"
