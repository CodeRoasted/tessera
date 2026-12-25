"""`tessr fix` and `tessr fix renumber` rewrite an id between underscores that markdown shows as emphasis wherever they
rewrite it between asterisks, and leave the marks as they stand (ADR-7.2)."""

from __future__ import annotations

from support.check import located
from support.underscores import assert_everywhere, write_everywhere
from support.view import ok
from support.world import FORMS_REGISTRIES, local_repo_with, padded_storage, write_lf

SPEC = "docs/spec/SPEC-1.md"
SCOPE, RULES = "## 1 Scope\n\nWhat it holds.\n", "Who may write, and when.\n"
HEAD = "# SPEC-1 — Spec\n\n"


def citing(world, token: str, registries: str = FORMS_REGISTRIES, files: dict[str, str] | None = None):
    """A repository whose documents write `token` in emphasis, committed."""
    repo = local_repo_with(world, files or {SPEC: f"{HEAD}{SCOPE}\n## 2 Rules\n\n{RULES}"}, registries,
                           adopt=("docs/spec",))
    write_everywhere(repo, token)
    world.commit_all(repo, "documents that cite")
    return repo


def green(world, repo) -> None:
    world.git(repo, "add", "-A")
    ok(world.tessr(repo, "check", "--tree", "staged"), "check")


def test_fix_follows_a_section_that_took_another_number(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    repo = citing(world, "SPEC-1.2")
    write_lf(repo / SPEC, f"{HEAD}{SCOPE}\n## 2 Terms\n\nWords and what they mean.\n\n## 3 Rules\n\n{RULES}")
    world.git(repo, "add", "-A")
    assert {code for code, _ in located(world.tessr(repo, "check", "--tree", "staged"))} == {"E-CITE-STALE"}
    ok(world.tessr(repo, "fix"), "fix")
    assert_everywhere(repo, "SPEC-1.2", "SPEC-1.3")
    green(world, repo)


def test_fix_writes_a_padded_id_without_its_zeros(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    repo = citing(world, "SPEC-001", padded_storage(FORMS_REGISTRIES, "docs/spec", 3),
                  {"docs/spec/SPEC-001.md": HEAD + SCOPE})
    ok(world.tessr(repo, "fix"), "fix")
    assert_everywhere(repo, "SPEC-001", "SPEC-1")
    green(world, repo)


def test_fix_writes_the_declared_prefix_for_a_former_one(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    repo = citing(world, "SPEC-1.1")
    world.write_config(repo, FORMS_REGISTRIES.replace('prefix = "SPEC"', 'prefix = "PLAN"'), remote="")
    refused = located(world.tessr(repo, "check"))
    assert {code for code, _ in refused} == {"E-CITE-STALE"}
    by_spelling = {folder: [at.split(":", 1)[1] for _, at in refused if at.startswith(f"docs/{folder}/")]
                   for folder in ("star", "score")}
    assert by_spelling["star"] and by_spelling["score"] == by_spelling["star"]
    ok(world.tessr(repo, "fix"), "fix")
    assert_everywhere(repo, "SPEC-1.1", "PLAN-1.1")


def test_fix_renumber_rewrites_what_a_move_leaves_behind(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    repo = citing(world, "SPEC-1.2")
    world.git(repo, "checkout", "-q", "-b", "move")
    write_lf(repo / SPEC, f"{HEAD}{SCOPE}\n## 2 Terms\n\nWords and what they mean.\n\n## 3 Writers\n\nThe owner alone.\n")
    world.commit_all(repo, "another section 2, and the rules in another one")
    ok(world.tessr(repo, "fix", "renumber", "SPEC-1.2=SPEC-1.3"), "fix renumber")
    assert_everywhere(repo, "SPEC-1.2", "SPEC-1.3")
    green(world, repo)
