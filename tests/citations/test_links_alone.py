"""Links checked with no Registry (ADR-draft-77aa66-1.2.6): the configuration that says `links.alone = true`, what
`tessr check` and the commit hook judge under it, and that a configuration with neither a Registry nor the key is
refused as ever, so a table deleted by mistake never turns the check off."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.firstminute import (CONFIG, LINKS_ALONE, clone_of, last_next, links_alone_landed, pasted, session, shown,
                                 values)
from support.scopes import LEXICON
from support.terminal import POSIX_ONLY
from support.world import World, write_lf

P = "ADR"
"""The prefix of an id written where no Registry is declared, built apart from its number: this file cites nothing."""
FILES = {"docs/a.md": "# A\n\nSee [gone](gone.md).\n", "docs/b.md": "# B\n\nSee [a](a.md).\n"}
"""The criterion's repository: one dead relative link, and one that lands."""
DEBT = "debt: 1 finding in 1 of 2 .md files"
ALONE = " (links alone: no registry is declared, so no id is judged)"
REGISTRY = f"""
[registries.adr]
prefix = "{P}"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""


def written(world: World, repo: Path) -> bytes:
    done = world.tessr(repo, "init", "--links")
    assert done.code == 0, shown(done)
    assert DEBT in done.out.splitlines(), shown(done)
    return (repo / CONFIG).read_bytes()


@POSIX_ONLY
def test_the_answer_the_option_and_the_plan_saved_by_hand_give_one_file(world):
    # refs: AC-draft-77aa66-7
    repo = clone_of(world, FILES)
    option = written(world, repo)
    (repo / CONFIG).unlink()
    asked = session(world, repo, [("Type adr, links, or a folder", "links")])
    assert asked.code == 0 and DEBT in asked.after and len(asked.questions) <= 3, asked.shown()
    assert not any("debt" in question for question in asked.questions), asked.shown()
    answered = (repo / CONFIG).read_bytes()
    (repo / CONFIG).unlink()
    planned = world.tessr(repo, "init", "--links", "--plan", "--json")
    assert planned.code == 0 and not (repo / CONFIG).exists(), shown(planned)
    drafts = [draft for draft in values(planned.json(), "draft") if draft]
    assert len(drafts) == 1 and option == answered == drafts[0].encode("utf-8"), \
        f"{option.decode()}\n---\n{answered.decode()}\n---\n{drafts}"
    held = tomllib.loads(option.decode("utf-8"))
    assert held["links"] == {"alone": True} and held["citations"] == {"debt": ["docs/a.md"]}, held
    assert set(held) == {"schema", "project", "allocator", "links", "citations"}, held
    write_lf(repo / CONFIG, option.decode("utf-8"))
    valid = world.tessr(repo, "setup", "validate", "--worktree")
    assert valid.code == 0, shown(valid)


def test_the_plan_prints_the_debt_and_writes_nothing(world):
    # refs: AC-draft-77aa66-7
    repo = clone_of(world, FILES)
    planned = world.tessr(repo, "init", "--links", "--plan")
    assert planned.code == 0 and DEBT in planned.out.splitlines() and not (repo / ".tessera").exists(), shown(planned)


CONFLICT = "<<<<<<< HEAD\nours\n=======\ntheirs\n>>>>>>> other\n"
REFUSED = {
    "a missing file": ("See [x](missing.md).\n", "E-LINK-TARGET"),
    "a path of the site": ("See [y](/functions/y/).\n", "E-LINK-TARGET"),
    "a missing heading": ("See [a](a.md#nowhere).\n", "E-LINK-ANCHOR"),
    "a conflict": (CONFLICT, "E-CHECK-CONFLICT"),
}


def test_a_commit_is_judged_for_its_links_and_its_conflicts_and_for_no_id(world):
    # refs: AC-draft-77aa66-7
    repo = links_alone_landed(world, FILES)
    clean = world.tessr(repo, "check")
    assert clean.code == 0 and clean.out.splitlines()[0].endswith(ALONE), shown(clean)
    whole = (repo / "docs/b.md").read_text("utf-8")
    for what, (text, code) in REFUSED.items():
        write_lf(repo / "docs/b.md", whole + "\n" + text)
        ran = pasted(world, repo, 'git commit -qam "a change"', code=1)
        assert f"error[{code}]: docs/b.md:" in ran.stdout + ran.stderr, f"{what}:\n{ran.stdout}{ran.stderr}"
    write_lf(repo / "docs/b.md", whole + f"\nSee {P}-{7} and [gone](https://example.org/gone).\n")
    pasted(world, repo, 'git commit -qam "an id and a site"')
    write_lf(repo / "docs/a.md", FILES["docs/a.md"] + "\nSee [too](gone-too.md).\n")
    grown = pasted(world, repo, 'git commit -qam "a second dead link where one was"')
    assert "notice[debt]" in grown.stdout + grown.stderr, f"{grown.stdout}{grown.stderr}"


def without(text: str, line: str) -> str:
    assert line in text.splitlines(), text
    return "".join(kept for kept in text.splitlines(keepends=True) if kept.rstrip("\n") != line)


def test_neither_a_registry_nor_the_key_is_refused_and_so_are_both(world):
    # refs: AC-draft-77aa66-7
    repo = clone_of(world, FILES)
    (repo / ".tessera").mkdir()
    text = LINKS_ALONE
    write_lf(repo / CONFIG, text)
    valid = world.tessr(repo, "setup", "validate", "--worktree")
    assert valid.code == 0, shown(valid)
    cases = [(without(text, "alone = true"), "E-CONFIG-SCHEMA"),
             (without(without(text, "alone = true"), "[links]"), "E-CONFIG-SCHEMA"),
             (text.replace("alone = true", "alone = false"), "E-CONFIG-SCHEMA"),
             (text + REGISTRY, "E-CONFIG-SEMANTIC"), (text + LEXICON, "E-CONFIG-SEMANTIC"),
             (text + '\n[scopes.x]\nurl = "https://example.org/x.git"\n', "E-CONFIG-SEMANTIC")]
    for changed, code in cases:
        write_lf(repo / CONFIG, changed)
        refused = world.tessr(repo, "setup", "validate", "--worktree")
        assert refused.code == 1 and f"error[{code}]" in refused.err, f"expected {code} of:\n{changed}\n{shown(refused)}"
        if code == "E-CONFIG-SEMANTIC":
            assert "links.alone" in last_next(refused.err), shown(refused)


def test_a_policy_may_stand_beside_the_key(world):
    # refs: AC-draft-77aa66-7
    """The key excludes a Registry, a Global registry and a Scope, and no other table."""
    repo = clone_of(world, FILES)
    (repo / ".tessera").mkdir()
    write_lf(repo / CONFIG, LINKS_ALONE + "\n[policy]\nadopt_on_commit = false\n")
    valid = world.tessr(repo, "setup", "validate", "--worktree")
    assert valid.code == 0, shown(valid)


def test_a_file_of_another_ending_is_neither_judged_nor_counted(world):
    # refs: AC-draft-77aa66-7
    """`.markdown` is not read, as everywhere in `tessr check`, and the count says `.md`."""
    counted = clone_of(world, {**FILES, "docs/c.markdown": "# C\n\nSee [gone](gone.md).\n"}, "counted")
    planned = world.tessr(counted, "init", "--links", "--plan")
    assert planned.code == 0 and DEBT in planned.out.splitlines(), shown(planned)
    repo = links_alone_landed(world, FILES)
    write_lf(repo / "docs/c.markdown", "# C\n\nSee [gone](gone.md).\n")
    world.git(repo, "add", "-A")
    pasted(world, repo, 'git commit -qm "a dead link in another ending"')
