"""A repository that checks links alone holds no Ledger and grants no number, and a declaration ends that state in one
diff (ADR-draft-77aa66-1.2.6); one that declares a Registry is answered as before the key, against answers recorded by
the build before it (`tests/fixtures/links_alone/`)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from support.firstminute import CONFIG, clone_of, last_next, links_alone_landed, pasted, shown, state
from support.world import World, write_lf

P = "DOC"
FILES = {"docs/a.md": "# A\n\nSee [gone](gone.md).\n", "docs/b.md": "# B\n\nSee [a](a.md).\n"}
RECORDED = Path(__file__).resolve().parents[1] / "fixtures/links_alone"


def landed(world: World) -> Path:
    """The two documents, their links-alone configuration landed by the draft's own `next:`."""
    repo = clone_of(world, FILES)
    done = world.tessr(repo, "init", "--links")
    assert done.code == 0, shown(done)
    pasted(world, repo, last_next(done.out))
    return repo


def test_the_second_init_ends_the_chain_and_no_command_writes_a_ref(world):
    # refs: AC-draft-77aa66-8
    repo = landed(world)
    (repo / ".git/hooks/pre-commit").unlink(missing_ok=True)
    again = world.tessr(repo, "init")
    assert again.code == 0 and again.out.rstrip("\n").endswith("nothing left to run"), shown(again)
    assert "tessr setup agents" not in again.out + again.err, shown(again)
    assert (repo / ".git/hooks/pre-commit").is_file(), shown(again)
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
    status = world.tessr(repo, "status")
    assert status.code == 0 and "links alone: no registry is declared" in status.out, shown(status)
    write_lf(repo / "docs/b.md", FILES["docs/b.md"] + "\nMore.\n")
    pasted(world, repo, 'git commit -qam "more"')
    assert world.git(repo, "ls-remote", "origin", "refs/tessera/*") == ""


def test_nothing_is_granted_and_the_way_named_is_the_declaration(world):
    # refs: AC-draft-77aa66-8
    repo = links_alone_landed(world, FILES)
    for argv in (("mint", "adr", "A"), ("adopt", "docs/a.md")):
        before = state(world, repo)
        refused = world.tessr(repo, *argv)
        assert refused.code == 1 and "tessr setup declare" in last_next(refused.err), shown(refused)
        assert state(world, repo) == before, f"tessr {' '.join(argv)} wrote something"


def test_a_declaration_removes_the_key_in_its_own_diff_and_lands_through_the_hook(world):
    # refs: AC-draft-77aa66-8
    repo = links_alone_landed(world, FILES)
    before = tomllib.loads((repo / CONFIG).read_text("utf-8"))
    declared = world.tessr(repo, "setup", "declare", "docs", "--prefix", P)
    assert declared.code == 0, shown(declared)
    after = tomllib.loads((repo / CONFIG).read_text("utf-8"))
    assert [table["prefix"] for table in after["registries"].values()] == [P] and "alone" not in after.get("links", {}), \
        after
    assert after["citations"]["debt"] == before["citations"]["debt"] == ["docs/a.md"], after
    pasted(world, repo, last_next(declared.out))
    assert world.git(repo, "diff", "HEAD", "origin/main", "--stat") == "", "the declaration landed"
    write_lf(repo / "docs/b.md", FILES["docs/b.md"] + f"\nSee {P}-{99}.\n")
    judged = world.tessr(repo, "check")
    assert judged.code == 1 and "error[E-CITE-UNKNOWN]: docs/b.md:" in judged.err, shown(judged)


def test_the_removal_is_the_one_change_of_links_that_a_declaration_carries(world):
    # refs: AC-draft-77aa66-8
    repo = links_alone_landed(world, FILES)
    declared = world.tessr(repo, "setup", "declare", "docs", "--prefix", P)
    assert declared.code == 0, shown(declared)
    text = re.sub(r"^\[links\]\n+", "", (repo / CONFIG).read_text("utf-8"), flags=re.M)
    write_lf(repo / CONFIG, text + '\n[links]\nuntracked = ["dist/**"]\n')
    world.git(repo, "add", "-A")
    judged = world.tessr(repo, "check", "--tree", "staged")
    assert judged.code == 1 and "error[E-CHECK-DECLARE]" in judged.err, shown(judged)


REGISTRY = """\
schema = 15

[project]
name = "corpus"

[allocator]
remote = "origin"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
file_name = "{n:04}-{title}.md"

[citations]
debt = ["docs/a.md"]
"""
DECLARED = {**FILES, CONFIG: REGISTRY, "docs/decisions/0001-one.md": "# 1. One\n", "docs/decisions/0002-two.md": "# 2. Two\n",
            "docs/decisions/notes.md": "# Notes\n"}
ANSWERS = {"adopt-plan": ("adopt", "docs/decisions", "--plan"), "detect-plan": ("setup", "detect", "decisions", "--plan"),
           "init-plan": ("init", "--plan"), "init": ("init",), "check": ("check", "--json"),
           "check-text": ("check",), "status": ("status", "--json")}
"""What is asked, in order: the check and the status once the Ledger is there."""


def steadied(world: World, text: str) -> str:
    """An answer less what no two runs share: the sandbox's path, object ids, digests, times and the build's version."""
    text = text.replace(world.root.as_posix(), "<root>")
    text = re.sub(r"\b[0-9a-f]{12,64}\b", "<hex>", text)
    text = re.sub(r"\d{4}-\d\d-\d\dT[0-9:.]+(?:Z|[+-]\d\d:\d\d)", "<time>", text)
    text = re.sub(r"\d+\.\d+\.\d+(?:\.dev\d+)?\+\w+", "<version>", text)
    return re.sub(r'("(?:pid|port|started|uptime|seconds|ms|[a-z_]*_ms|[a-z_]*_seconds)":)[-0-9.]+', r"\1<n>", text)


def answers(world: World) -> dict[str, str]:
    repo = clone_of(world, DECLARED)
    out = {}
    for name, argv in ANSWERS.items():
        ran = world.tessr(repo, *argv)
        out[name] = steadied(world, f"exit {ran.code}\n{ran.out}--- stderr\n{ran.err}")
    return out


def test_a_repository_that_declares_a_registry_is_answered_as_before_the_key(world):
    # refs: AC-draft-77aa66-8
    found = answers(world)
    for name, text in found.items():
        assert text == (RECORDED / f"{name}.txt").read_text("utf-8"), f"tessr {' '.join(ANSWERS[name])}:\n{text}"
        assert "alone" not in text, text
