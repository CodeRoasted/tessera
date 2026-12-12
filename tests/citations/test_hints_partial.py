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


# -- AC-550 and AC-551: a partial answer keeps plurals and holds no misspelling (ADR-22.2.2) ----

LEXICON = """
[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Lexicon"

[global.rows]
on = "table"
column = "Term"
"""
"""The partial fixture's Global registry: `Ledger` (`LEX-1`) and `Address` (`LEX-2`), bound in file order."""


def named_bound_repo(world) -> Path:
    """`bound_repo` past the bound, with `LEXICON` declared and its two names bound."""
    first = "# DEC-1 — Minting and the ledger\n\nThe text of a decision.\n"
    pad = hints.PROMPT_TOKENISE_BYTES + 1
    files = {"docs/dec/DEC-1.md": first, "docs/dec/DEC-2.md": "# DEC-2 — Filler\n\n" + ("filler " * pad)[:pad] + "\n",
             "docs/lexicon.md": "# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Ledger | A history. |\n"
                                "| Address | A pointer. |\n"}
    repo = local_repo_with(world, files, registries=REGISTRIES + LEXICON, adopt=("docs/dec",), name="partial-named")
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    return repo


def test_ac550_ac551_a_partial_answer_keeps_plurals_and_holds_no_misspelling(world):
    """AC-550: while the title table is incomplete, "how do ledgers work" answers `LEX-1` with `"partial":
    true`; AC-551: "or the adress is resolved automatically?" and the one word "adress" answer nothing, with
    `"partial": true`, since a misspelling needs every document's words."""
    service = emptied_service(named_bound_repo(world))
    plural = service.hint("how do ledgers work", "worktree")
    assert [(item["address"], item["class"], item["span"]) for item in plural["items"]] == [
        ("LEX-1", "name", "ledgers")] and plural["partial"] is True, plural
    alone = service.hint("ledgers", "worktree")
    assert [item["address"] for item in alone["items"]] == ["LEX-1"] and alone["partial"] is False, \
        f"a one-word prompt that misspells no name reads no title table, so it is complete: {alone}"
    for prompt in ("or the adress is resolved automatically?", "adress"):
        misspelt = service.hint(prompt, "worktree")
        assert misspelt["items"] == [] and misspelt["partial"] is True, (prompt, misspelt)
    deadline = time.monotonic() + WAIT_SECONDS
    complete = service.hint("adress", "worktree")
    while complete["partial"] and time.monotonic() < deadline:
        time.sleep(0.05)
        complete = service.hint("adress", "worktree")
    assert [(item["address"], item["class"]) for item in complete["items"]] == [("LEX-2", "near")], \
        f"once the background build completes the table, the misspelling is offered: {complete}"


def test_ac558_a_partial_answer_holds_no_quoted_misspelling(world):
    """AC-draft-6377ee-1: while the title table is incomplete, `"Ledgr"` answers nothing, with `"partial": true`, since the
    misspelling of a quoted span needs every document's words; once the table is complete it is offered `LEX-1`."""
    service = emptied_service(named_bound_repo(world))
    quoted = service.hint('"Ledgr"', "worktree")
    assert quoted["items"] == [] and quoted["partial"] is True, quoted
    ordinary = service.hint('"thanks"', "worktree")
    assert (ordinary["items"], ordinary["partial"]) == ([], False), \
        f"a quoted word that misspells no name reads no title table, so its answer is complete: {ordinary}"
    deadline = time.monotonic() + WAIT_SECONDS
    complete = service.hint('"Ledgr"', "worktree")
    while complete["partial"] and time.monotonic() < deadline:
        time.sleep(0.05)
        complete = service.hint('"Ledgr"', "worktree")
    assert [(item["address"], item["class"], item["span"]) for item in complete["items"]] == [
        ("LEX-1", "near", "Ledgr")], complete
