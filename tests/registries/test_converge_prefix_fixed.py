"""AC-282: once a Registry gave a number its prefix never changes, and its key never does; before that the prefix is free.
`check` and every command that converges refuse the change, in the same words, and write no Ledger.

A Ledger that records several prefixes is what a build that let a prefix change left. No command writes one any more, so
its last commit is written here by git alone, as that build wrote it: `prefixes` gains a line, `op` says so."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.oldrecords import took_prefix
from support.world import write_lf

ALLOC = "refs/tessera/alloc/"
HEAD = 'schema = 15\n\n[project]\nname = "fixed"\n'
WORDS = "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"
ROWS = '\n[registries.{key}.rows]\non = "heading"\nlevel = 2\nsyntax = "{{id}} — {{title}}"\n'


def table(key: str, prefix: str, kind: str = "directory") -> str:
    path = f"docs/{key}" + (".md" if kind == "file" else "")
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key.title()}"\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "{kind}"\npath = "{path}"\n') + (ROWS.format(key=key) if kind == "file" else "")


def names(prefix: str) -> str:
    return (f'\n[global]\nfiles = ["docs/names.md"]\nprefix = "{prefix}"\ntitle = "Names"\n\n[global.rows]\n'
            'on = "table"\ncolumn = "Name"\naliases = "Aliases"\n')


class Scene:
    """AC-282's fixture: `dec` gave DEC-1, `run` gave no number; each is converged, fetched and green."""

    def __init__(self, world, tables: str = table("dec", "DEC") + table("run", "RUN"), *mints: tuple[str, str]):
        self.world = world
        files = {"docs/c.md": "ISO-1 says so.\n", "docs/names.md": WORDS}
        for path in ("docs/dec.md", "docs/law.md"):
            if f'"{path}"' in tables:
                files[path] = "# Rows\n"
        self.remote = world.seeded_remote(HEAD + tables, files)
        self.a = world.clone(self.remote, "a")
        self.ok("setup", "converge")
        for key, title in mints or (("dec", "First"),):
            self.ok("mint", key, title)

    def ok(self, *argv: str, at: Path | None = None):
        ran = self.world.tessr(at or self.a, *argv)
        assert ran.code == 0, f"tessr {' '.join(argv)}: exit {ran.code}\n{ran.out}{ran.err}"
        return ran

    def declare(self, tables: str) -> None:
        self.world.write_config(self.a, HEAD + tables)
        self.world.git(self.a, "add", "-A")

    def push(self, message: str = "a change") -> None:
        self.world.git(self.a, "add", "-A")
        self.world.git(self.a, "commit", "-q", "--allow-empty", "--no-verify", "-m", message)
        self.world.git(self.a, "push", "-q", "origin", "HEAD:main")

    def land(self, tables: str) -> None:
        self.declare(tables)
        self.push()

    def found(self, tree: str = "staged", at: Path | None = None) -> list[dict]:
        ran = self.world.tessr(at or self.a, "check", "--tree", tree, "--json")
        errors = ran.json()["errors"]
        assert ran.code == (1 if errors else 0), ran.out
        return errors

    def refuses(self, key: str, *kept: str, mint: str) -> None:
        """The staged configuration declares for `key` none of the prefixes `kept`, which its Ledger records: one finding, and
        once landed the same words from the commands that converge, which write no Ledger."""
        where = "global" if key == "global" else f"registries.{key}"
        message = f"the registry {key} gave numbers under {' and '.join(kept)}, so its prefix no longer changes"
        way = "write prefix = " + " or ".join(f'"{prefix}"' for prefix in kept) + f" under {where}"

        def told(error: dict) -> None:
            assert (error["code"], error["location"]) == ("E-CONVERGE-PREFIX", f"{where}.prefix"), error
            assert error["message"].endswith(message), error
            assert error["next"] == way, error

        staged = self.found()
        assert len(staged) == 1, f"one finding, and no id judged: {staged}"
        told(staged[0])
        self.push()
        before = self.world.remote_refs(self.remote)
        for argv in (("setup", "converge"), ("mint", mint, "Another")):
            refused = self.world.tessr(self.a, *argv, "--json")
            assert refused.code == 1, f"{argv}: {refused.out}"
            told(refused.error())
        assert self.world.remote_refs(self.remote) == before, "a refused command wrote a Ledger"

    def prefixes(self, key: str) -> str | None:
        return self.world.ledger_file(self.remote, ALLOC + key, "prefixes")


# -- after the first number --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("wanted", ["LAW", "ISO"])
def test_a_prefix_is_fixed_once_its_registry_gave_a_number(world, wanted):
    # refs: AC-282
    """`docs/bad.md` cites ids that no Ledger gave, of `dec` and of another Registry: none is judged beside the refused prefix."""
    scene = Scene(world)
    write_lf(scene.a / "docs/bad.md", "See DEC-9 and RUN-9.\n")
    scene.declare(table("dec", "DEC") + table("run", "RUN"))
    assert [error["code"] for error in scene.found()] == ["E-CITE-UNKNOWN"] * 2, "the premise: two findings"
    scene.declare(table("dec", wanted) + table("run", "RUN"))
    scene.refuses("dec", "DEC", mint="dec")
    (scene.a / "docs/bad.md").unlink()
    scene.land(table("dec", "DEC") + table("run", "RUN"))
    assert scene.found("HEAD") == []
    scene.ok("setup", "converge")
    assert scene.ok("mint", "dec", "Second", "--json").json()["id"] == "DEC-2"


@pytest.mark.parametrize("state", ["retired whole", "declared again", "reset to nothing"])
def test_the_prefix_stays_fixed_whatever_became_of_the_numbers(world, state):
    # refs: AC-282
    scene = Scene(world)
    if state == "reset to nothing":
        (scene.a / "docs/dec/DEC-1.md").unlink()
        plan = scene.ok("ledger", "reset", "dec", "--floor", "4", "--plan", "--json").json()
        scene.ok("ledger", "reset", "dec", "--floor", "4", "--confirm", "dec", "--digest", plan["digest"])
    else:
        scene.push("DEC-1")
        scene.ok("retire", "--now", "DEC-1", "--force", "--reason", "done")
        (scene.a / "docs/dec/DEC-1.md").unlink()
    if state == "declared again":
        scene.land(table("run", "RUN"))
        scene.ok("setup", "converge")
    scene.declare(table("dec", "LAW") + table("run", "RUN"))
    scene.refuses("dec", "DEC", mint="run")


def test_the_prefix_of_the_names_is_fixed_by_the_first_name(world):
    # refs: AC-282
    kept = names("WORD") + table("run", "RUN")
    scene = Scene(world, kept, ("global", "Ledger"))
    scene.push("WORD-1")
    scene.declare(names("TERMS") + table("run", "RUN"))
    scene.refuses("global", "WORD", mint="run")


def test_the_names_take_no_prefix_that_another_ledger_guards(world):
    # refs: AC-282
    scene = Scene(world, table("plan", "PLN") + table("run", "RUN"), ("plan", "A plan"))
    scene.ok("retire", "--now", "PLN-1", "--force", "--reason", "done")
    (scene.a / "docs/plan/PLN-1.md").unlink()
    scene.land(table("run", "RUN"))
    scene.ok("setup", "converge")
    scene.declare(table("run", "RUN") + names("PLN"))
    staged = scene.found()
    assert [(error["code"], error["location"]) for error in staged] == [("E-CONVERGE-PREFIX", "global.prefix")], staged
    assert staged[0]["next"] == "if it is that registry: declare it again in [registries.plan]; if not: choose another prefix"


# -- a branch and a clone that are behind ------------------------------------------------------------------------------

def test_a_branch_that_left_before_the_first_number_is_told_the_prefix_that_it_fixed(world):
    # refs: AC-282
    """`run` became GO on the Default branch and gave GO-1. Before that number, the branch is not refused."""
    scene = Scene(world)
    world.git(scene.a, "branch", "behind")
    scene.land(table("dec", "DEC") + table("run", "GO"))
    scene.ok("setup", "converge")
    world.git(scene.a, "checkout", "-q", "behind")
    assert scene.found("worktree") == [], "GO gave nothing yet"
    world.git(scene.a, "checkout", "-q", "-")
    assert scene.ok("mint", "run", "Started", "--json").json()["id"] == "GO-1"
    scene.push("GO-1")
    world.git(scene.a, "checkout", "-q", "behind")
    found = scene.found("worktree")
    assert [(error["code"], error["location"]) for error in found] == [("E-CONVERGE-PREFIX", "registries.run.prefix")]
    assert found[0]["next"] == 'write prefix = "GO" under registries.run', found
    scene.declare(table("dec", "DEC") + table("run", "GO"))
    assert scene.found() == []


# -- the way to another prefix -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["directory", "file"])
def test_the_steps_to_another_prefix_keep_every_number(world, kind):
    # refs: AC-282
    """UG-16.4, its four steps in one commit, then what the owner of the numbers runs. In a File registry, step 2 moves the
    rows."""
    dec, law = table("dec", "DEC", kind), table("law", "LAW", kind)
    scene = Scene(world, dec, *(("dec", title) for title in ("One", "Two", "Three")))
    write_lf(scene.a / "docs/plan.md", "We follow DEC-1, DEC-2 and DEC-3.\n")
    scene.push("three documents, each cited")
    assert scene.found("HEAD") == [], "the premise"

    scene.declare(dec + law)
    if kind == "file":
        rows = (scene.a / "docs/dec.md").read_text("utf-8")
        write_lf(scene.a / "docs/law.md", rows.replace("DEC-", "LAW-"))
        write_lf(scene.a / "docs/dec.md", "# Rows\n")
    else:
        (scene.a / "docs/law").mkdir()
        for number in (1, 2, 3):
            world.git(scene.a, "mv", f"docs/dec/DEC-{number}.md", f"docs/law/LAW-{number}.md")
            page = scene.a / f"docs/law/LAW-{number}.md"
            write_lf(page, page.read_text("utf-8").replace("DEC-", "LAW-"))
    write_lf(scene.a / "docs/plan.md", "We follow LAW-1, LAW-2 and LAW-3.\n")
    for number in (1, 2, 3):
        scene.ok("retire", f"DEC-{number}", "--force", "--reason", f"now LAW-{number}")
    assert scene.found("worktree") == []
    scene.push("dec moves to law")
    scene.ok("setup", "converge", "--new-ledger", "law")
    scene.ok("sync")
    scene.push("what sync wrote")
    assert scene.found("HEAD") == []
    answers = {entry: scene.ok("resolve", entry, "--json").json() for entry in ("DEC-1", "LAW-1", "LAW-2", "LAW-3")}
    assert {entry: answer["state"] for entry, answer in answers.items()} == {
        "DEC-1": "retired", "LAW-1": "bound", "LAW-2": "bound", "LAW-3": "bound"}
    assert scene.ok("mint", "law", "Four", "--json").json()["id"] == "LAW-4"


# -- a Ledger that records several prefixes ----------------------------------------------------------------------------

def several(world, kind: str, *then: str) -> Scene:
    """`dec` gave OLD-1 and OLD-2, which OLD-1 succeeds, and OLD-3 to a draft. Then its prefix became DEC, in the text and in
    the Ledger, which records each prefix of `then` after it, and each file kept its name."""
    scene = Scene(world, table("dec", "OLD", kind), ("dec", "First"), ("dec", "Second"))
    page = scene.a / ("docs/dec.md" if kind == "file" else "docs/dec/OLD-1.md")
    text = page.read_text("utf-8")
    mark = "###" if kind == "file" else "##"
    write_lf(page, text.replace("— First\n", f"— First\n\n{mark} Scope\n\nThe scope.\n\n{mark} Range\n\nThe range.\n", 1))
    scene.push("two documents")
    scene.ok("retire", "--now", "OLD-2", "--by", "OLD-1", "--force")
    draft = scene.ok("mint", "dec", "Third", "--provisional", "--json").json()["id"]
    scene.push("a draft")
    scene.ok("sync")
    scene.draft = draft.replace("OLD-", "DEC-")
    write_lf(scene.a / "docs/early.md", "DEC-1.scope will say so.\n")
    scene.push("a line under the prefix to come")
    for path in (scene.a / "docs").rglob("*.md"):
        write_lf(path, path.read_text("utf-8").replace("OLD-", "DEC-"))
    write_lf(scene.a / "docs/plan.md", "See DEC-1.scope.\n")
    scene.land(table("dec", "DEC", kind))
    for prefix in ("DEC", *then):
        took_prefix(world, scene.remote, ALLOC + "dec", prefix)
    scene.ok("system", "fetch")
    return scene


@pytest.mark.parametrize("kind, then", [("directory", ()), ("file", ()), ("directory", ("LAW",))],
                         ids=["directory", "file", "another recorded after it"])
def test_a_ledger_that_records_several_prefixes_is_read_under_the_one_declared(world, kind, then):
    # refs: AC-282, AC-210, AC-277
    """Its table went from OLD to DEC, or to DEC, LAW and DEC again: nobody records which was the last."""
    scene = several(world, kind, *then)
    assert scene.found("HEAD") == []
    before = world.remote_refs(scene.remote)
    scene.ok("setup", "converge")
    assert world.remote_refs(scene.remote) == before, "a repository that was green needs nothing"
    first = scene.ok("resolve", "DEC-1", "--json").json()
    assert (first["state"], first["path"]) == ("bound", "docs/dec.md" if kind == "file" else "docs/dec/OLD-1.md")
    chain = scene.ok("resolve", "DEC-2", "--json").json()
    assert chain["state"] == "retired" and [hop["address"] for hop in chain["superseded_by"]] == ["DEC-1"], chain

    write_lf(scene.a / "docs/note.md", f"See {scene.draft}.\n")
    world.git(scene.a, "add", "-A")
    stale = scene.found()
    assert [(error["code"], error["expected"]) for error in stale] == [("E-CITE-STALE", "DEC-3")], stale
    (scene.a / "docs/note.md").unlink()

    page = scene.a / first["path"]
    write_lf(page, page.read_text("utf-8").replace("Scope\n\nThe scope.", "Aim\n\nAnother aim."))
    scene.ok("fix", "renumber", "DEC-1.scope=DEC-1.range")
    moves = scene.a / ".tessera/moves"
    written = moves.read_text("utf-8")
    assert "\tDEC-1.scope\t" in written and "\tDEC-1.range\t" in written, written
    write_lf(moves, written.replace("DEC-1", "OLD-1"))
    write_lf(scene.a / "docs/plan.md", "See DEC-1.scope.\n")
    world.git(scene.a, "add", "-A")
    followed = scene.found()
    assert [(error["code"], error["location"], error["expected"]) for error in followed] == [
        ("E-CITE-STALE", "docs/plan.md:1:5", "DEC-1.range")], followed
    world.git(scene.a, "reset", "-q", "--hard", "HEAD")

    write_lf(moves, "retire\tOLD-3\t0\t\tfrom a branch that left before the change\n")
    scene.push("a retirement drafted under OLD")
    scene.ok("sync")
    assert scene.ok("resolve", "DEC-3", "--json").json()["state"] == "retired"
    assert scene.ok("mint", "dec", "Fourth", "--json").json()["id"] == "DEC-4"


def test_an_id_under_an_earlier_prefix_is_refused_with_the_prefix_to_write(world):
    # refs: AC-282, AC-draft-bcc7b7-3
    scene = several(world, "directory")
    write_lf(scene.a / "docs/late.md", "See OLD-1.\n\nSee OLD-1.scope.\n")
    world.git(scene.a, "add", "-A")
    found = scene.found()
    assert [(error["code"], error["location"]) for error in found] == [
        ("E-CITE-UNKNOWN", "docs/late.md:1:5"), ("E-CITE-UNKNOWN", "docs/late.md:3:5")], found
    assert found[0]["message"] == "OLD-1 is an id of registry dec, whose prefix is DEC", found
    assert found[0]["next"] == "write DEC-1, or write it as code", found


@pytest.mark.parametrize("wanted", ["OLD", "PLN", "ADR"])
def test_a_registry_declares_any_prefix_that_its_ledger_records_and_no_other(world, wanted):
    # refs: AC-132, AC-282
    """OLD is recorded, PLN is a prefix that an undeclared Ledger guards, and ADR nobody's."""
    scene = Scene(world, table("dec", "OLD") + table("plan", "PLN"), ("dec", "First"), ("plan", "A plan"))
    scene.ok("retire", "--now", "PLN-1", "--force", "--reason", "done")
    (scene.a / "docs/plan/PLN-1.md").unlink()
    scene.land(table("dec", "DEC"))
    took_prefix(world, scene.remote, ALLOC + "dec", "DEC")
    scene.ok("system", "fetch")
    scene.declare(table("dec", wanted))
    if wanted != "OLD":
        scene.refuses("dec", "OLD", "DEC", mint="dec")
        return
    assert scene.found() == []
    scene.push()
    scene.ok("setup", "converge")
    assert scene.ok("mint", "dec", "Second", "--json").json()["id"] == "OLD-2"
    scene.land(table("dec", "OLD") + table("notes", "DEC"))
    for argv in (("setup", "converge"), ("mint", "notes", "Another")):
        refused = world.tessr(scene.a, *argv, "--json")
        assert (refused.code, refused.error()["code"], refused.error()["location"]) == (
            1, "E-CONVERGE-PREFIX", "registries.notes.prefix") and ALLOC + "dec" in refused.out, refused.out


# -- a Registry's key --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("beside", ["run", ""])
def test_a_registrys_key_is_permanent(world, beside):
    # refs: AC-282
    """Said in a clone that fetched no Ledger too, where nothing but the configuration can say it."""
    others = table("run", "RUN") if beside else ""
    scene = Scene(world, table("dec", "DEC") + others)
    scene.push("DEC-1")
    for clone in (scene.a, world.clone(scene.remote, "fresh")):
        scene.a = clone
        scene.declare(table("decisions", "DEC") + others)
        assert [(error["code"], error["location"], error["message"], error["next"]) for error in scene.found()] == [
            ("E-CONVERGE-PREFIX", "registries.decisions.prefix",
             "a registry's key is permanent: dec names the ledger refs/tessera/alloc/dec that granted its numbers",
             "keep [registries.dec], and change its title, storage or forms under that key")]


def test_two_clones_print_the_same_bytes(world):
    # refs: AC-282
    scene = Scene(world)
    scene.land(table("dec", "LAW") + table("run", "RUN"))
    second = world.clone(scene.remote, "second")
    scene.ok("system", "fetch")
    scene.ok("system", "fetch", at=second)
    printed = [[(ran.code, ran.out, ran.err) for argv in ((), ("--json",))
                for ran in [world.tessr(clone, "check", "--tree", "HEAD", *argv)]] for clone in (scene.a, second)]
    assert printed[0] == printed[1] and printed[0][0][0] == 1 and "DEC, so its prefix no longer changes" in printed[0][0][2]
