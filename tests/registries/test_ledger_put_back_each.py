"""AC-draft-ac9003-1: a deleted Ledger is put back, or started above every number, in a tree that drafts, for two
ledgers, beside one never started, for a table, for the Global registry and in Local mode (ADR-2.2). Every remote is a
local bare repository.

`Seen`: clone A gave each Registry four numbers, all landed, and clone B saw two. A's `DOC-4` is `loose.md`, whose
document states no number."""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from support.question import at_a_console
from support.view import ok
from support.world import Result
from support.world import write_lf as _write_lf

ALLOC = "refs/tessera/alloc/"
CONFIG = ".tessera/registries.toml"
PREFIX = {"adr": "DOC", "notes": "NOT", "wip": "WIP", "lexicon": "WORD"}
LOOSE, NOTE, OLD = "docs/adr/loose.md", "docs/note.md", "docs/old.md"
DIRECTORY = """
[registries.{key}]
prefix = "{prefix}"
title = "Title of {key}"
counter_start = 1

[registries.{key}.storage]
kind = "directory"
path = "docs/{key}"
"""
REGISTRIES = 'schema = 15\n\n[project]\nname = "acme"\n' + DIRECTORY.format(key="adr", prefix="DOC") \
    + DIRECTORY.format(key="notes", prefix="NOT") + """
[registries.wip]
prefix = "WIP"
title = "Work"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "table"
column = "Work"
key = "text"

[global]
key = "lexicon"
prefix = "WORD"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
LATER = DIRECTORY.format(key="later", prefix="LAT")
FILES = {"docs/wip.md": "| Work | Note |\n|---|---|\n",
         "docs/lexicon.md": "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n",
         OLD: "# Old\n"}
TITLES = ("One", "Two", "Three", "Four")


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


@dataclass
class Seen:
    world: object
    remote: Path
    """The repository that holds the ledgers: the remote, or the one clone of Local mode."""
    a: Path
    b: Path
    heads: dict[str, str] = field(default_factory=dict)

    def ref(self, key: str) -> str | None:
        return self.world.remote_refs(self.remote).get(ALLOC + key)

    def lose(self, *keys: str) -> None:
        for key in keys:
            self.heads[key] = self.ref(key)
            self.world.git(self.remote, "update-ref", "-d", ALLOC + key)

    def day(self, key: str) -> str:
        """The grant day of the row of number 4, as the Ledger records it (`granted`)."""
        granted = self.world.ledger_file(self.remote, self.heads[key], "granted").splitlines()
        return dict(line.split("\t") for line in granted)["4"]

    def question(self, key: str) -> str:
        local = self.remote == self.a
        where = "this clone" if local else f"origin ({self.world.git(self.a, 'remote', 'get-url', 'origin')})"
        between = ("If a later number was given, answer no and start above it," if local else
                   "Answer no in a fork or a copy, or where another clone saw a later number, as tessr setup converge "
                   "--plan prints it there: put it back from that clone. If the clone that saw the last number is gone, "
                   "answer no and start above it,")
        return (f"{where} no longer holds the ledger of {key}, which this clone saw up to {PREFIX[key]}-4, given on "
                f"{self.day(key)}. Put it back as this clone saw it? {between} which takes its number from each entry "
                f"whose document states none: tessr ledger reset {key} --floor <a number above it> --plan. Only the "
                "owner of these numbers answers: an agent stops and asks its user. [y/N]")


def fill(world, repo: Path, titles: tuple[str, ...]) -> None:
    for title in titles:
        for key in PREFIX:
            if (key, title) == ("adr", "Four"):
                write_lf(repo / LOOSE, "# A loose document\n")
                ok(world.tessr(repo, "adopt", LOOSE), "adopt")
            else:
                ok(world.tessr(repo, "mint", key, title), f"{key} {title}")


def land(world, repo: Path, message: str, files: dict[str, str] | None = None) -> None:
    for name, text in (files or {}).items():
        write_lf(repo / name, text)
    world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "HEAD:main")


def seen(world) -> Seen:
    remote = world.seeded_remote(REGISTRIES, FILES)
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    fill(world, a, TITLES[:2])
    land(world, a, "two of each", {OLD: "# Old\n\nSee WIP-1 and DOC-1.\n"})
    b = world.clone(remote, "b")
    ok(world.tessr(b, "system", "fetch"), "B sees two of each")
    fill(world, a, TITLES[2:])
    land(world, a, "four of each")
    return Seen(world, remote, a, b)


def locally(world) -> Seen:
    repo = world.repo("local")
    world.write_config(repo, REGISTRIES, remote="")
    for name, text in FILES.items():
        write_lf(repo / name, text)
    world.commit_all(repo, "configuration")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    fill(world, repo, TITLES)
    world.commit_all(repo, "four of each")
    return Seen(world, repo, repo, repo)


def told(result: Result) -> str:
    return result.out + result.err


def moves_no_ledger(result: Result) -> bool:
    return not re.search(rf"git (push|update-ref)[^\n]*{ALLOC}", told(result))


def given(world, repo: Path, key: str) -> str:
    return ok(world.tessr(repo, "mint", key, "Afterwards", "--json"), key).json()["id"]


@pytest.mark.parametrize("key, mode", [("lexicon", seen), ("wip", seen), ("adr", locally), ("lexicon", locally)],
                         ids=["the-global-registry", "a-table", "local-mode", "local-mode-global"])
def test_the_question_names_its_registry_and_only_a_y_puts_it_back(world, key, mode):
    # refs: AC-draft-ac9003-1
    case = mode(world)
    case.lose(key)
    planned = ok(world.tessr(case.a, "setup", "converge", "--plan"), "the plan")
    for line in (f"would ask: {case.question(key)}", f"would put back ledger {key} at {case.heads[key][:12]}"):
        assert line in told(planned), told(planned)
    for typed in ("n\n", None):
        said = (world.tessr(case.a, "setup", "converge") if typed is None else
                at_a_console(world, case.a, "setup", "converge", typed=typed))
        assert said.code == 1 and "error[E-ALLOC-REGRESSION]" in said.err and moves_no_ledger(said), told(said)
        assert (case.question(key) in said.err) == (typed is not None), said.err
        assert case.ref(key) is None
    said = at_a_console(world, case.a, "setup", "converge", typed="y\n")
    assert said.code == 0 and f"put back ledger {key} at {case.heads[key][:12]}" in told(said), told(said)
    assert case.ref(key) == case.heads[key] and moves_no_ledger(said)
    assert given(world, case.a, key) == f"{PREFIX[key]}-5"


def stop(world, case: Seen, typed: str | None) -> Result:
    """The validation of A's branch, its plan read first."""
    planned = ok(world.tessr(case.a, "draft", "stop", "--plan"), "the validation's plan")
    for line in (f"would ask: {case.question('adr')}", f"would put back ledger adr at {case.heads['adr'][:12]}"):
        assert line in told(planned), told(planned)
    argv = ("draft", "stop", "--digest", re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1])
    return world.tessr(case.a, *argv) if typed is None else at_a_console(world, case.a, *argv, typed=typed)


@pytest.mark.parametrize("draft", [True, False], ids=["a-draft-of-it", "no-draft"])
def test_in_a_tree_that_drafts_the_validation_asks_and_puts_it_back(world, draft):
    # refs: AC-draft-ac9003-1
    case = seen(world)
    world.git(case.a, "switch", "-qc", "work")
    ok(world.tessr(case.a, "draft", "start"), "draft start")
    if draft:
        ok(world.tessr(case.a, "mint", "adr", "Drafted"), "a draft")
        world.commit_all(case.a, "a draft")
    case.lose("adr")
    for typed in ("n\n", None):
        said = stop(world, case, typed)
        assert said.code == 1 and "error[E-ALLOC-REGRESSION]" in said.err and moves_no_ledger(said), told(said)
        assert case.ref("adr") is None
    said = stop(world, case, "y\n")
    assert said.code == 0 and said.err.count("[y/N]") == 1 and case.question("adr") in said.err, told(said)
    assert f"put back ledger adr at {case.heads['adr'][:12]}" in told(said) and moves_no_ledger(said), told(said)
    if draft:
        assert (case.a / "docs/adr/DOC-5.md").is_file(), told(said)
        assert world.git(case.remote, "rev-parse", f"{ALLOC}adr~1") == case.heads["adr"]
    else:
        assert case.ref("adr") == case.heads["adr"]


def drafting(world, case: Seen, *keys: str) -> None:
    """A's branch, a draft of each Registry named."""
    world.git(case.a, "switch", "-qc", "work")
    ok(world.tessr(case.a, "draft", "start"), "draft start")
    for key in keys:
        ok(world.tessr(case.a, "mint", key, "Drafted"), f"a draft of {key}")
    world.commit_all(case.a, "the drafts")


def digest(world, case: Seen) -> tuple[str, ...]:
    planned = ok(world.tessr(case.a, "draft", "stop", "--plan"), "the validation's plan")
    return ("draft", "stop", "--digest", re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1])


def test_a_validation_beside_two_deleted_ledgers_asks_one_question(world):
    # refs: AC-draft-ac9003-1
    case = seen(world)
    drafting(world, case, "adr", "notes")
    case.lose("adr", "notes")
    refused = at_a_console(world, case.a, *digest(world, case), typed="n\n")
    assert refused.code == 1 and "error[E-ALLOC-REGRESSION]" in refused.err and moves_no_ledger(refused), told(refused)
    assert (case.ref("adr"), case.ref("notes")) == (None, None)
    said = at_a_console(world, case.a, *digest(world, case), typed="y\n")
    question = said.err[:said.err.find("[y/N]")]
    assert said.code == 0 and said.err.count("[y/N]") == 1 and moves_no_ledger(said), told(said)
    for word in ("no longer holds", "DOC-4", "NOT-4", "tessr ledger reset <registry> --floor"):
        assert word in question, (word, question)
    for key, path in (("adr", "docs/adr/DOC-5.md"), ("notes", "docs/notes/NOT-5.md")):
        assert (case.a / path).is_file(), told(said)
        assert world.git(case.remote, "rev-parse", f"{ALLOC}{key}~1") == case.heads[key], key


def test_a_validation_asks_about_a_deleted_ledger_before_one_never_started(world):
    # refs: AC-draft-ac9003-1
    case = seen(world)
    declared = (case.a / CONFIG).read_text("utf-8").replace("\n[global]", LATER + "\n[global]")
    land(world, case.a, "declare later", {CONFIG: declared})
    drafting(world, case, "adr", "later")
    case.lose("adr")
    said = at_a_console(world, case.a, *digest(world, case), typed="y\ny\n")
    assert said.code == 0 and said.err.count("[y/N]") == 2, told(said)
    first, second = said.err.split("[y/N]")[:2]
    assert f"{first}[y/N]".endswith(case.question("adr")), first
    assert "holds no ledger of later. Start " in second and "adr" not in second, second
    assert world.git(case.remote, "rev-parse", f"{ALLOC}adr~1") == case.heads["adr"]
    assert (case.a / "docs/adr/DOC-5.md").is_file() and (case.a / "docs/later/LAT-1.md").is_file(), told(said)


def test_the_convergences_plan_in_a_tree_that_drafts_says_what_it_saw_and_writes_nothing(world):
    # refs: AC-draft-ac9003-1
    case = seen(world)
    world.git(case.a, "switch", "-qc", "work")
    ok(world.tessr(case.a, "draft", "start"), "draft start")
    case.lose("adr")
    marks, view = case.a / ".git/tessera/high-water.json", "refs/tessera/fetched/"

    def state() -> tuple:
        refs = [line for line in world.git(case.a, "for-each-ref").splitlines() if view not in line]
        return (marks.read_bytes(), refs, (case.a / ".git/index").read_bytes(), world.remote_refs(case.remote),
                world.git(case.a, "status", "--porcelain", "--untracked-files=all"))

    before = state()
    planned = ok(world.tessr(case.a, "setup", "converge", "--plan"), "the plan")
    assert f"would ask: {case.question('adr')}" in told(planned), told(planned)
    assert state() == before


def test_two_deleted_ledgers_are_one_question(world):
    # refs: AC-draft-ac9003-1
    case = seen(world)
    case.lose("adr", "notes")
    said = at_a_console(world, case.a, "setup", "converge", typed="y\n")
    question = said.err[:said.err.find("[y/N]")]
    assert said.code == 0 and said.err.count("[y/N]") == 1, told(said)
    for word in ("no longer holds", "adr", "notes", "DOC-4", "NOT-4", "tessr ledger reset <registry> --floor"):
        assert word in question, (word, question)
    assert (case.ref("adr"), case.ref("notes")) == (case.heads["adr"], case.heads["notes"])
    assert moves_no_ledger(said), told(said)


def test_a_deleted_ledger_is_asked_about_before_one_never_started(world):
    # refs: AC-draft-ac9003-1
    case = seen(world)
    land(world, case.a, "declare later", {CONFIG: (case.a / CONFIG).read_text("utf-8").replace("\n[global]", LATER + "\n[global]")})
    case.lose("adr")
    said = at_a_console(world, case.a, "setup", "converge", typed="y\ny\n")
    assert said.code == 0 and said.err.count("[y/N]") == 2, told(said)
    first, second = said.err.split("[y/N]")[:2]
    assert f"{first}[y/N]".endswith(case.question("adr")), first
    assert "holds no ledger of later. Start " in second and "adr" not in second, second
    assert case.ref("adr") == case.heads["adr"] and case.ref("later"), world.remote_refs(case.remote)


def reset(world, repo: Path, key: str, *argv: str) -> Result:
    plan = ok(world.tessr(repo, "ledger", "reset", key, *argv, "--plan", "--json"), "the reset's plan").json()
    return world.tessr(repo, "ledger", "reset", key, *argv, "--confirm", key, "--digest", plan["digest"])


@pytest.mark.parametrize("key", ["adr", "wip", "lexicon"])
def test_with_the_best_clone_gone_a_reset_starts_above_and_keeps_what_states_its_number(world, key):
    # refs: AC-draft-ac9003-1
    case = seen(world)
    case.lose(key)
    planned = ok(world.tessr(case.b, "ledger", "reset", key, "--floor", "40", "--plan"), "the plan")
    listed = "\n".join(f"  WIP-{number}\tdocs/wip.md#{row}\tunnumbered" for number, row in ((1, "one"), (2, "two")))
    assert (f"released 2:\n{listed}\n" if key == "wip" else "released 0\n") in planned.out, planned.out
    ok(reset(world, case.b, key, "--floor", "40"), "the reset")
    checked = told(world.tessr(case.b, "check"))
    if key == "wip":
        assert f"error[E-CITE-RELEASED]: {OLD}:3:5: " in checked, checked
    else:
        assert "E-CITE-RELEASED" not in checked, checked
        for number in (1, 2):
            resolved = world.tessr(case.b, "resolve", f"{PREFIX[key]}-{number}", "--json")
            assert (resolved.code, resolved.json()["state"]) == (0, "bound"), told(resolved)
    assert given(world, case.b, key) == f"{PREFIX[key]}-41"
    back = world.tessr(case.a, "mint", key, "Back again")
    assert back.code == 1 and "error[E-ALLOC-REGRESSION]" in back.err, told(back)
    assert back.err.rstrip().endswith(f"next: tessr ledger reset {key} --plan"), back.err


def test_in_local_mode_a_reset_starts_above(world):
    # refs: AC-draft-ac9003-1
    case = locally(world)
    case.lose("adr")
    ok(reset(world, case.a, "adr", "--floor", "40"), "the reset")
    assert ok(world.tessr(case.a, "resolve", "DOC-3", "--json"), "DOC-3").json()["state"] == "bound"
    assert given(world, case.a, "adr") == "DOC-41"


@pytest.mark.parametrize("key, floor, mode", [("wip", (), seen), ("lexicon", (), seen), ("adr", (), locally),
                                              ("adr", ("--floor", "1"), seen), ("wip", ("--floor", "2"), seen)],
                         ids=["a-table", "the-global-registry", "local-mode", "a-floor-below", "a-floor-at-the-counter"])
def test_a_reset_without_a_number_above_every_witness_is_refused(world, key, floor, mode):
    # refs: AC-draft-ac9003-1
    case = mode(world)
    case.lose(key)
    planned = ok(world.tessr(case.b, "ledger", "reset", key, *floor, "--plan"), "the plan")
    assert "nothing to reset: applying this plan is refused" in planned.out and moves_no_ledger(planned), told(planned)
    refused = reset(world, case.b, key, *floor)
    assert refused.code == 1 and "error[E-RESET-CONFIRM]" in refused.err and moves_no_ledger(refused), told(refused)
    assert case.ref(key) is None
    assert world.tessr(case.b, "mint", key, "Another").code == 1 and case.ref(key) is None


GIVEN_AFTER = {"adr": ("DOC-3", "DOC-4"), "wip": ("WIP-3", "WIP-4")}


@pytest.mark.parametrize("key", ["adr", "wip"])
def test_what_was_given_after_this_clones_head_is_told_by_its_citations(world, key):
    # refs: AC-draft-ac9003-1
    """B's last head gave two numbers; three and four landed since, both cited."""
    case, (three, four) = seen(world), GIVEN_AFTER[key]
    land(world, case.a, "a note", {NOTE: f"# Note\n\nSee {three}.\nSee {four}.\n"})
    case.lose(key)
    argv = ("ledger", "reset", key, "--floor", "40", "--plan")
    planned = ok(world.tessr(case.b, *argv), "the plan")
    lines = planned.out.splitlines()
    at = lines.index(f"not listed: any entry given after {PREFIX[key]}-2, the last number this reset knows; one whose "
                     "document states no number loses it")
    cited = [f"  {NOTE}:3:5\t{three}", f"  {NOTE}:4:5\t{four}"]
    assert lines[at + 1:at + 4] == ["citations on the default branch of numbers with no row: 2", *cited], planned.out
    rest = "\n".join(lines[:at] + lines[at + 4:])
    assert not re.search(rf"\b({three}|{four})\b|{LOOSE}", rest), rest
    plan = ok(world.tessr(case.b, *argv, "--json"), "the plan").json()
    assert len(plan["unseen"]) == 2 and all(any(one in str(item) for item in plan["unseen"]) for one in (three, four)), plan
    land(world, case.a, "one more", {"docs/more.md": f"# More\n\nSee {four}.\n"})
    more = ok(world.tessr(case.b, *argv, "--json"), "the plan, again").json()
    assert len(more["unseen"]) == 3 and more["digest"] != plan["digest"], more
    ok(reset(world, case.b, key, "--floor", "40"), "the reset")
    world.git(case.b, "pull", "-q", "--ff-only", "origin", "main")

    def unknown() -> set[str]:
        judged = world.tessr(case.b, "check", "--json").json()
        return {error["location"] for error in judged["errors"] if error["code"] == "E-CITE-UNKNOWN"}

    at_three, at_four = f"{NOTE}:3:5", {f"{NOTE}:4:5", "docs/more.md:3:5"}
    assert unknown() == {at_three, *at_four}
    adopted = ok(world.tessr(case.b, "adopt", "docs/adr" if key == "adr" else "docs/wip.md"), "the adoption").out
    if key == "adr":
        assert "adopted DOC-3\tdocs/adr/DOC-3.md" in adopted and f"adopted DOC-41\t{LOOSE}" in adopted, adopted
        assert unknown() == at_four
    else:
        assert not re.search(r"adopted WIP-[34]\b", adopted) and "adopted WIP-41\t" in adopted, adopted
        assert unknown() == {at_three, *at_four}


def test_in_local_mode_what_was_given_after_the_mark_is_told_by_its_citations(world):
    # refs: AC-draft-ac9003-1
    """`behind` is a copy of the repository made at DOC-2, its branch brought level since; its Ledger is deleted."""
    a = world.repo("local")
    world.write_config(a, REGISTRIES, remote="")
    for name, text in FILES.items():
        write_lf(a / name, text)
    world.commit_all(a, "configuration")
    ok(world.tessr(a, "setup", "converge"), "converge")
    fill(world, a, TITLES[:2])
    world.commit_all(a, "two of each")
    world.tessr(a, "system", "engine", "stop")
    b = world.root / "behind"
    shutil.copytree(a, b)
    world.clones.append(b)
    ok(world.tessr(b, "mint", "notes", "Here"), "the copy runs on its own")
    world.git(b, "checkout", "-q", "--", ".")
    world.git(b, "clean", "-qfd")
    fill(world, a, TITLES[2:])
    write_lf(a / NOTE, "# Note\n\nSee DOC-3.\nSee DOC-4.\n")
    world.commit_all(a, "four of each")
    world.git(b, "pull", "-q", "--ff-only", str(a), "main")
    world.git(b, "update-ref", "-d", f"{ALLOC}adr")
    planned = ok(world.tessr(b, "ledger", "reset", "adr", "--floor", "40", "--plan"), "the plan").out
    lines = planned.splitlines()
    at = lines.index("not listed: any entry given after DOC-2, the last number this reset knows; one whose document states "
                     "no number loses it")
    assert lines[at + 1:at + 4] == ["citations on the default branch of numbers with no row: 2", f"  {NOTE}:3:5\tDOC-3",
                                    f"  {NOTE}:4:5\tDOC-4"], planned
    ok(reset(world, b, "adr", "--floor", "40"), "the reset")
    adopted = ok(world.tessr(b, "adopt", "docs/adr"), "the adoption").out
    assert "adopted DOC-3\tdocs/adr/DOC-3.md" in adopted and f"adopted DOC-41\t{LOOSE}" in adopted, adopted
    judged = world.tessr(b, "check", "--json").json()
    assert {one["location"] for one in judged["errors"] if one["code"] == "E-CITE-UNKNOWN"} == {f"{NOTE}:4:5"}, judged
