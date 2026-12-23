"""Every rewriter rewrites a line that holds bytes that are not UTF-8, which `check` and the plans read: the token
changes, every other byte is kept."""

from __future__ import annotations

from support.landed import FIRST, document, landed, unhooked, write

ONE, TWO, FRESH = ("One", "Text one."), ("Two", "Text two."), ("Fresh", "Another body.")
RAW = b"caf\xe9 \xe2\x82 "
"""A Latin-1 letter, then the first two bytes of a character of three: one replacement character each when read."""
CITING = RAW + b"DEC-1.2\n"


def test_sync_grants_a_draft_and_rewrites_its_citation(world):
    # refs: ADR-7.2, AC-275, AC-276
    repo = landed(world)
    world.git(repo, "switch", "-q", "-c", "topic")
    minted = world.tessr(repo, "mint", "--provisional", "dec", "Third", "--json").json()
    draft = minted["id"]
    write(repo, {"notes.txt": RAW + draft.encode() + b"\n", "z.md": f"See {draft}.\n"})
    unhooked(world, repo, "A draft and its citations")
    assert "notes.txt" in world.tessr(repo, "sync", "--plan").out, "the plan lists the rewrite"
    done = world.tessr(repo, "sync", "--json")
    assert done.code == 0, done.out
    assert ((repo / "notes.txt").read_bytes(), (repo / "z.md").read_bytes()) == (RAW + b"DEC-3\n", b"See DEC-3.\n")


def test_the_validation_of_a_draft_rewrites_its_citation(world):
    # refs: ADR-7.2, AC-276
    repo = landed(world)
    world.git(repo, "switch", "-q", "-c", "topic")
    assert world.tessr(repo, "draft", "start").code == 0
    draft = world.tessr(repo, "mint", "dec", "Third", "--json").json()["id"]
    write(repo, {"notes.txt": RAW + draft.encode() + b"\n"})
    unhooked(world, repo, "A draft and its citation")
    plan = world.tessr(repo, "draft", "stop", "--plan").out
    digest = next(line.split()[1] for line in plan.splitlines() if line.startswith("digest "))
    done = world.tessr(repo, "draft", "stop", "--digest", digest, "--json")
    assert done.code == 0, done.out
    assert (repo / "notes.txt").read_bytes() == RAW + b"DEC-3\n"


def test_registry_move_rewrites_a_link(world):
    # refs: ADR-8.2, AC-212
    repo = landed(world, {"notes.md": RAW + b"[a](docs/dec/DEC-001-first.md)\n"})
    done = world.tessr(repo, "registry", "move", "dec", "--path", "docs/records", "--json")
    assert done.code == 0, done.out
    assert (repo / "notes.md").read_bytes() == RAW + b"[a](docs/records/DEC-001-first.md)\n"


def test_fix_rewrites_a_stale_citation(world):
    # refs: ADR-7.2, ADR-8.2
    repo = landed(world, {"notes.txt": CITING})
    write(repo, {FIRST: document(ONE, FRESH, TWO)})
    done = world.tessr(repo, "fix", "--json")
    assert done.code == 0, done.out
    assert (repo / "notes.txt").read_bytes() == RAW + b"DEC-1.3\n"


def test_fix_renumber_rewrites_a_citation(world):
    # refs: ADR-7.2, ADR-6.2
    repo = landed(world, {"notes.txt": CITING})
    write(repo, {FIRST: document(ONE, FRESH, ("Zwei", "Edited."))})
    done = world.tessr(repo, "fix", "renumber", "DEC-1.2=DEC-1.3", "--json")
    assert done.code == 0, done.out
    assert (repo / "notes.txt").read_bytes() == RAW + b"DEC-1.3\n"
