"""No command deletes a Ledger (AC-130, ADR-13.2): what somebody who types the command of an earlier build is told, and that no
text of this build sends anybody to it."""

from __future__ import annotations

import ast

import pytest

from support.installed import run_line
from support.restore import refs_of
from support.unfetched import declared
from support.world import REPO

HEAD = 'schema = 15\n\n[project]\nname = "kept"\n'
TYPED = [("ledger", "purge", "plan"), ("ledger", "purge", "plan", "--plan"),
         ("ledger", "purge", "plan", "--confirm", "plan", "--digest", "0123456789abcdef"), ("ledger", "purge"),
         ("ledger", "purge", "never-declared", "--plan")]
KEPT = "no command deletes a ledger: a registry that leaves the configuration keeps its numbers"
TYPED_WORDS = ("ledger purge", "tessr ledger purge")
"""Where the refusal is located: the words that were typed."""
RETIRED = ("E-PURGE-CONFIRM", "E-PURGE-DECLARED", "E-PURGE-MOVED", "E-PURGE-PREFIX", "E-CLEAR-MOVED")


@pytest.mark.parametrize("argv", TYPED, ids=" ".join)
def test_a_purge_is_refused_before_anything_is_read_and_its_next_line_runs(world, argv):
    # refs: AC-130
    remote = world.seeded_remote(HEAD + declared("plan", "PLN"))
    repo = world.clone(remote, "repo")
    minted = world.tessr(repo, "mint", "plan", "One")
    assert minted.code == 0, minted.err
    world.write_config(repo, HEAD + declared("adr", "ADR"))
    world.commit_all(repo, "plan leaves the configuration")
    world.git(repo, "push", "-q", "origin", "main")
    outside = world.root / "outside"
    outside.mkdir()
    (repo / ".git/tessera/high-water.json").write_bytes(b"[]")  # a command that read the clone would stop on it
    before = refs_of(world, remote), refs_of(world, repo)
    for place in (repo, outside):
        told = world.tessr(place, *argv, "--json")
        error = told.error()
        assert (told.code, error["code"], error["next"]) == (1, "E-CLI-USAGE", "tessr explain E-CONVERGE-REMOVED"), told
        assert KEPT in error["message"], error
        ran = run_line(world, place, error["next"])
        assert ran.returncode == 0 and "configuration" in ran.stdout, ran.stdout + ran.stderr
    assert (refs_of(world, remote), refs_of(world, repo)) == before
    assert (repo / ".git/tessera/high-water.json").read_bytes() == b"[]" and list(outside.iterdir()) == []


def texts(source: str) -> list[str]:
    """The strings of a module but its docstrings."""
    tree = ast.parse(source)
    said = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in said]


def test_no_text_of_this_build_names_the_purge_or_a_code_of_it():
    # refs: AC-130
    """Each `next:`, help, explanation and page of the manual that a person reads. A page kept for what an earlier build printed
    says so. The reader is shown first that it finds."""
    assert texts('def f():\n    "tessr ledger purge a"\n    return f"run: tessr ledger purge {1}"\n') == ["run: tessr ledger purge "]
    package = REPO / "src/tessr"
    pages = {path: [path.read_text("utf-8")] for path in package.glob("manual/**/*.md")}
    pages |= {path: texts(path.read_text("utf-8")) for path in package.rglob("*.py")}
    wrong = sorted({f"{path.relative_to(package)}: {word}" for path, said in pages.items() for text in said
                    for word in ("ledger purge", *RETIRED) if word in text and text not in TYPED_WORDS and "earlier build" not in text})
    assert wrong == [], "\n".join(wrong)
