"""A reader that fails on an older version of a file, one that a landed commit, a base or a branch's old tip holds,
while the file reads now. Nobody can edit history, so no command is refused for it and `check` never exits 2; and what
it hides is never hidden in silence, with the Derived index cold or warm."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from support.check import located
from support.drafted import drafted_fixture, rows
from support.lacking import ended, forgotten
from support.oddfiles import (FILES, HEADINGS, NODES, NOTES, PARSER, ROW_KEYS, TWO, UNREADABLE, committed,
                              REGISTRIES, failing_reader, item, judged, odd_repo, put, unchecked)
from support.restore import LEXICON, land
from support.rewritten import CITING, DEC_1, UNHOOKED, desk, forked
from support.rewritten import NOTES as WORK
from support.rewritten import SHIFTED as MOVED
from support.scopes import ENGINE, landed, scopes_fixture, spelled
from support.view import ok
from support.world import Result, World, local_repo_with, run_bounded, write_lf

INTERNAL = "E-ENGINE-INTERNAL"
JOBS = "docs/jobs.md"
BEFORE, SHIFTED = "# DEC-2 — Two\n\n- Alpha.\n- Beta.\n", "# DEC-2 — Two\n\n- New.\n- Alpha.\n- Beta.\n"
warmths = pytest.mark.parametrize("warm", [False, True], ids=["cold", "warm"])


def versions(world, repo: Path, path: str) -> list[str]:
    """The commits whose version of `path` fails, the newest first: several can hold one."""
    return [commit for commit in world.git(repo, "log", "--all", "--reflog", "--format=%H").splitlines()
            if UNREADABLE in world.git(repo, "show", f"{commit}:{path}", check=False)]


def named(world, repo: Path, path: str, text: str) -> bool:
    """Whether a notice of `text` names an older version of `path` that fails, by its commit, and why."""
    said = text.splitlines()
    return any(unchecked(path, commit) in said for commit in versions(world, repo, path))


def hooked(world, repo: Path, argv: tuple[str, ...], stdin: bytes) -> Result:
    """`tessr <argv>` as git runs a hook, whose notices no rule of the harness reads."""
    done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=repo, env=world.env, input=stdin,
                       capture_output=True)
    return Result(done.returncode, done.stdout.decode(), done.stderr.decode())


def compared(world, repo: Path, fails: Path, warm: bool, argv: tuple[str, ...], stdin: bytes | None = None):
    """What `argv` answers of an index that the same command filled, or of none, with every version read; then with the
    old one failing."""
    def run() -> Result:
        return world.tessr(repo, *argv) if stdin is None else hooked(world, repo, argv, stdin)

    error = fails.read_text("utf-8")
    fails.unlink()
    forgotten(world, repo)
    healthy = run()
    (ended if warm else forgotten)(world, repo)
    write_lf(fails, error)
    return healthy, run()


def goes_on(world, repo: Path, path: str, healthy, found, always: bool) -> None:
    """`found` is no refusal for the old version, and says that it left it out: always, or where the answer is another
    one."""
    said = found.out + found.err
    assert found.code in (0, healthy.code) and INTERNAL not in said, (found.code, said[-600:])
    if always or (found.code, found.out) != (healthy.code, healthy.out):
        assert named(world, repo, path, found.err), f"silent on the old {path}: {said[-600:]}"


Old = tuple[Path, str]
"""A repository, and a path that a commit of its history holds in a version the reader fails on."""


def an_entry(world) -> Old:
    repo = odd_repo(world)
    committed(world, repo, {TWO: BEFORE.replace("- Alpha", f"{UNREADABLE}\n\n- Alpha")})
    committed(world, repo, {NOTES: "See DEC-2.1 for it.\n"})
    committed(world, repo, {TWO: SHIFTED})
    return repo, TWO


def a_citer(world) -> Old:
    repo = odd_repo(world)
    committed(world, repo, {TWO: BEFORE})
    committed(world, repo, {NOTES: f"{UNREADABLE}\n\nSee DEC-2.1 for it.\n"})
    committed(world, repo, {TWO: SHIFTED})
    put(world, repo, {NOTES: "Fine.\n\nSee DEC-2.1 for it.\n"})
    return repo, NOTES


def a_debt_file(world) -> Old:
    repo = odd_repo(world, f'debt = ["{NOTES}"]')
    committed(world, repo, {NOTES: f"DEC-998\n\n{UNREADABLE}\n"})
    put(world, repo, {NOTES: "DEC-998\n\nDEC-997\n"})
    return repo, NOTES


def the_names(world) -> Old:
    """A name's row stood in a version of the names file that fails, and is gone, its name retired."""
    _, repo = drafted_fixture(world)
    ok(world.tessr(repo, "retire", "--name", "Wall", "--now"), "retire Wall")
    ok(world.tessr(repo, "retire", "LEX-2", "--force", "--now"), "retire LEX-2")
    write_lf(repo / LEXICON, (repo / LEXICON).read_text("utf-8") + f"\n{UNREADABLE}\n")
    land(world, repo, "a version that fails")
    rows(repo, "Gate | Door")
    write_lf(repo / "docs/prose.md", "The Gate.\n")
    land(world, repo, "a row gone")
    return repo, LEXICON


def the_rows(world) -> Old:
    """A row of a File registry stood in a version that fails, and is gone, its Entry unbound."""
    repo = odd_repo(world)
    committed(world, repo, {JOBS: FILES[JOBS] + f"\n## JOB-2 — Next\n\n{UNREADABLE}\n"})
    ok(world.tessr(repo, "adopt", JOBS), "adopt")
    committed(world, repo, {JOBS: FILES[JOBS]})
    return repo, JOBS


CHECKS = {
    "of an Entry": (an_entry, ("check",)),
    "of an Entry, a commit": (an_entry, ("check", "--tree", "HEAD")),
    "of a citing file": (a_citer, ("check",)),
    "of a citing file, a change": (a_citer, ("check", "--changed")),
    "of a citing file, the staged change": (a_citer, ("check", "--tree", "staged", "--changed")),
    "of a debt file": (a_debt_file, ("check",)),
    "of the names": (the_names, ("check",)),
}


@warmths
@pytest.mark.parametrize(("built", "argv"), CHECKS.values(), ids=CHECKS)
def test_check_goes_on_beside_an_old_version_that_fails_and_names_it(world, built, argv, warm):
    # refs: AC-654, ADR-40.2.5
    fails = failing_reader(world)
    error = fails.read_text("utf-8")
    fails.unlink()
    repo, path = built(world)
    write_lf(fails, error)
    healthy, found = compared(world, repo, fails, warm, argv)
    goes_on(world, repo, path, healthy, found, always=not warm)


GONE = "# DEC-2 — Two\n\n- Beta.\n"
TREES = {"the worktree": (), "staged": ("--tree", "staged"), "HEAD": ("--tree", "HEAD")}


def cited_after(world, last: str) -> Path:
    """A line written once the version of its file that fails was mended, and whose section a later commit moves or takes
    out: blame reads neither version to credit it."""
    repo = odd_repo(world)
    for files in ({TWO: BEFORE}, {NOTES: f"{UNREADABLE}\n"}, {NOTES: "Fine.\n"}, {NOTES: "Fine.\n\nSee DEC-2.1 for it.\n"}, {TWO: last}):
        committed(world, repo, files)
    return repo


@warmths
@pytest.mark.parametrize("last, code", [(SHIFTED, "E-CITE-STALE"), (GONE, "E-CITE-IDENTITY")], ids=["moved", "taken-out"])
def test_a_line_that_blame_credits_keeps_its_finding_beside_an_older_version_of_its_file_that_fails(world, last, code, warm):
    # refs: AC-654, ADR-40.2.5, ADR-6.2
    fails = failing_reader(world)
    error = fails.read_text("utf-8")
    fails.unlink()
    repo = cited_after(world, last)
    write_lf(fails, error)
    for name, tree in TREES.items():
        healthy, found = compared(world, repo, fails, warm, ("check", *tree, "--json"))
        said = [[(each["code"], each["location"]) for each in result.json()["errors"]] for result in (healthy, found)]
        assert (healthy.code, said[0]) == (1, [(code, f"{NOTES}:3:5")]), f"the premise, {name}: {healthy}"
        assert (found.code, said[1]) == (1, said[0]), f"{name}: {found}"
        shown = world.tessr(repo, "check", *tree)
        assert shown.code == 1 and (warm or named(world, repo, NOTES, shown.err)), f"{name}: {shown}"  # a full index reads no old version


def test_no_rewrite_is_offered_or_made_where_the_change_that_could_doubt_it_was_not_read(world):
    # refs: AC-654, ADR-40.2.5, ADR-6.2
    fails = failing_reader(world)
    error = fails.read_text("utf-8")
    fails.unlink()
    repo = cited_after(world, SHIFTED)
    write_lf(fails, error)
    text = (repo / NOTES).read_bytes()
    healthy, found = compared(world, repo, fails, False, ("check", "--json"))
    offered = [result.json()["errors"][0]["next"] if result.json()["errors"] else None for result in (healthy, found)]
    assert offered[0] == "tessr fix" and offered[1] is not None and not offered[1].startswith("tessr fix"), offered
    healthy, found = compared(world, repo, fails, False, ("fix", "--plan"))
    assert "+See DEC-2.2 for it." in healthy.out and "fix: 0 planned" in found.out and "DEC-2.2" not in found.out, found
    assert named(world, repo, NOTES, found.err), found
    world.tessr(repo, "fix")
    assert (repo / NOTES).read_bytes() == text


def rules(*items: str) -> str:
    return "# DEC-2 — Two\n\n" + "".join(f"- {item}.\n" for item in items)


def listing(*numbers: int) -> str:
    return "# List\n\n" + "".join(f"- DEC-2.{number}\n" for number in numbers)


def listed_since(world, *then: dict[str, str]) -> tuple[Path, Path, str]:
    """A list whose first version was written beside a version of the document it cites that fails, then `then`; the
    file that makes the reader fail, absent here, and what it holds."""
    fails = failing_reader(world)
    error = fails.read_text("utf-8")
    fails.unlink()
    repo = odd_repo(world)
    for files in ({TWO: rules("Alpha", "Beta", "Gamma") + f"\n{UNREADABLE}\n"}, {NOTES: listing(1, 2)}, *then):
        committed(world, repo, files)
    return repo, fails, error


def test_what_is_kept_of_a_history_read_in_part_is_not_believed_once_it_is_read_whole(world):
    # refs: AC-654, ADR-29.2.5
    """A `check` beside the version that fails, then the same with the reader mended and the Derived index as it left it."""
    repo, fails, error = listed_since(world, {TWO: rules("New", "Alpha", "Beta", "Gamma")}, {NOTES: listing(2, 3)},
                                      {NOTES: listing(2, 3, 1)})
    put(world, repo, {NOTES: listing(3, 2)})
    healthy = world.tessr(repo, "check", "--json")
    forgotten(world, repo)
    write_lf(fails, error)
    assert named(world, repo, TWO, world.tessr(repo, "check").err), "the premise: a version fails"
    fails.unlink()
    ended(world, repo)
    again = world.tessr(repo, "check", "--json")
    assert (healthy.code, again.code, again.json()["errors"]) == (0, 0, []), (healthy, again)


SHAPES = {"a sentence": lambda *numbers: "# Notes\n" + "".join(
              f"\nRule {'ABC'[place]} is DEC-2.{number}.\n" for place, number in enumerate(numbers)),
          "a list": listing,
          "a table": lambda *numbers: "# Table\n\n| rule | state |\n|---|---|\n" + "".join(
              f"| DEC-2.{number} | done |\n" for number in numbers)}
ITEMS = ("Alpha", "Beta", "Gamma")
INSERTED, TWICE = ("New", *ITEMS), ("Other", "New", *ITEMS)
failing_versions = pytest.mark.parametrize("path", [NOTES, TWO], ids=["the-citing-file", "the-cited-one"])
shapes = pytest.mark.parametrize("cites", SHAPES.values(), ids=SHAPES)


def beside_its_twin(world, path: str, text: str, before: list[dict[str, str]], after: list[dict[str, str]],
                    unstaged: dict[str, str]) -> list[tuple[int, list[tuple[str, str]]]]:
    """What `check` finds in two histories, the second beside a reader that fails: they differ by one commit, which writes
    in `path` nothing in the first, and in the second `text` and what the reader fails on."""
    fails = failing_reader(world)
    error = fails.read_text("utf-8")
    fails.unlink()
    said = []
    for name, change in (("without", {"other.md": "Another file.\n"}), ("with", {path: f"{text}\n{UNREADABLE}\n"})):
        repo = local_repo_with(world, FILES, REGISTRIES, name)
        for files in (*before, change, *after):
            committed(world, repo, files)
        put(world, repo, unstaged)
        if name == "with":
            forgotten(world, repo)
            write_lf(fails, error)
        said.append(judged(world, repo))
    return said


@shapes
@failing_versions
def test_a_version_that_fails_between_a_citation_and_the_shift_hides_no_finding(world, path, cites):
    # refs: AC-654, ADR-6.2
    """The version of the citing file holds its lines in the other order, so that git credits one to the next version."""
    texts = {TWO: rules(*ITEMS), NOTES: cites(1, 2)}
    without, beside = beside_its_twin(world, path, cites(2, 1) if path == NOTES else texts[path], [{TWO: texts[TWO]}, {NOTES: texts[NOTES]}],
                                      [{path: texts[path], "other.md": "Its end.\n"}, {TWO: rules(*INSERTED)}], {})
    assert (without[0], [code for code, _ in without[1]]) == (1, ["E-CITE-STALE"] * 2), f"the premise: {without}"
    assert beside == without


@shapes
@failing_versions
def test_rows_rightly_repaired_get_no_finding_beside_an_older_version_that_fails(world, path, cites):
    # refs: AC-654, ADR-6.2
    """The lines were written beside that version, or in it, then repaired twice, the last time in the working tree."""
    texts = {TWO: rules(*ITEMS), NOTES: cites(1, 2)}
    without, beside = beside_its_twin(
        world, path, texts[path], [{TWO: texts[TWO]}],
        [{NOTES: texts[NOTES]}, {TWO: rules(*ITEMS), "other.md": "Its end.\n"}, {TWO: rules(*INSERTED)}, {NOTES: cites(2, 3)},
         {TWO: rules(*TWICE)}], {NOTES: cites(3, 4)})
    assert without == (0, []), "the premise"
    assert beside == without


def test_a_list_first_written_beside_a_version_that_fails_has_the_findings_of_a_history_without_it(world):
    # refs: AC-654, ADR-6.2
    """The items came with that version, and the list was repaired once and is stale again. Git credits its first row to the
    commit that wrote the list, where a history without that version holds no item: the second row alone is found stale."""
    without, beside = beside_its_twin(world, TWO, rules(*ITEMS), [], [
        {NOTES: listing(1, 2)}, {TWO: rules(*ITEMS), "other.md": "Its end.\n"}, {TWO: rules(*INSERTED)}, {NOTES: listing(2, 3)},
        {TWO: rules(*TWICE)}], {})
    assert without == (1, [("E-CITE-STALE", f"{NOTES}:4:3")]), "the premise"
    assert beside == without


FAILS = f"\n{UNREADABLE}\n"


def answered(world, repo: Path, *argv: str) -> tuple[int, dict[str, str], str]:
    """What `check` says of `repo` from an empty index: its exit code, the `next:` of each finding by its place, and its
    notices."""
    forgotten(world, repo)
    said = world.tessr(repo, "check", *argv, "--json").json()
    forgotten(world, repo)
    shown = world.tessr(repo, "check", *argv)
    return shown.code, {each["location"]: each["next"] for each in said["errors"]}, shown.err


@pytest.mark.parametrize("before, code", [(ITEMS, 1), (("Beta", "Gamma"), 0)], ids=["agree", "differ"])
def test_a_line_written_with_the_version_that_fails_is_judged_only_where_the_versions_around_it_agree(world, before, code):
    # refs: AC-654, ADR-40.2.5
    failing_reader(world)
    repo = odd_repo(world)
    for files in ({TWO: rules(*before)}, {TWO: rules(*ITEMS) + FAILS, NOTES: listing(1, 2)}, {TWO: rules(*ITEMS)}, {TWO: rules(*INSERTED)}):
        committed(world, repo, files)
    found, nexts, said = answered(world, repo)
    assert (found, sorted(nexts)) == (code, [f"{NOTES}:3:3", f"{NOTES}:4:3"] if code else []), said
    assert named(world, repo, TWO, said), said
    if not code:
        planned = world.tessr(repo, "fix", "--plan")
        assert "fix: 0 planned, 0 not planned" in planned.out, planned
        world.tessr(repo, "fix")
        assert (repo / NOTES).read_text("utf-8") == listing(1, 2)


def test_a_version_that_fails_on_a_merged_branch_alone_takes_no_finding_that_stood(world):
    # refs: AC-654, ADR-40.2.5
    """The branch writes a file with the version that fails, whose lines get no verdict; those of `main` keep theirs."""
    failing_reader(world)
    repo = odd_repo(world)
    committed(world, repo, {TWO: rules(*ITEMS)})
    committed(world, repo, {NOTES: listing(1, 2)})
    world.git(repo, "switch", "-q", "-c", "side")
    committed(world, repo, {TWO: rules(*ITEMS) + FAILS, "side.md": listing(1, 2)})
    committed(world, repo, {TWO: rules(*ITEMS)})
    world.git(repo, "switch", "-q", "main")
    committed(world, repo, {"other.md": "Another file.\n"})
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "the branch", "side")
    committed(world, repo, {TWO: rules(*INSERTED)})
    found, nexts, said = answered(world, repo)
    assert (found, nexts) == (1, {f"{NOTES}:3:3": "tessr fix", f"{NOTES}:4:3": "tessr fix"}), said
    assert named(world, repo, TWO, said), said


@pytest.mark.parametrize("tree", TREES.values(), ids=TREES)
@pytest.mark.parametrize("cites", [lambda one, _: f"- see DEC-2.{one}\n", lambda one, two: f"- see DEC-2.{one}\n- DEC-2.{two}\n"],
                         ids=["one-line", "two"])
def test_the_commit_that_mends_a_file_is_not_refused_for_a_line_that_is_right(world, cites, tree):
    # refs: AC-654, ADR-6.2
    """The version that fails repaired the line for an item inserted beside it, after another item was renamed."""
    failing_reader(world)
    repo = odd_repo(world)
    for files in ({TWO: rules(*ITEMS)}, {NOTES: cites(1, 3)}, {TWO: rules("Alpha", "Wye", "Gamma")},
                  {TWO: rules("New", "Alpha", "Wye", "Gamma"), NOTES: cites(2, 4) + FAILS}):
        committed(world, repo, files)
    put(world, repo, {NOTES: cites(2, 4)})
    if tree == TREES["HEAD"]:
        world.git(repo, "commit", "-q", "--no-verify", "-m", "mended")
    assert answered(world, repo, *tree)[:2] == (0, {})


@pytest.mark.parametrize("path", [DEC_1, WORK], ids=["the-cited-one", "the-citing-file"])
def test_the_check_of_work_written_again_offers_no_command_that_plans_nothing(world, path):
    # refs: AC-654, ADR-40.2.5, AC-640
    """A version in the middle of the old work fails, and its tip reads."""
    failing_reader(world)
    here = desk(world)
    held = {DEC_1: (here.repo / DEC_1).read_text("utf-8"), WORK: CITING}
    old = here.topic({WORK: CITING}, {path: held[path] + FAILS}, {path: held[path], "other.md": "Its end.\n"})
    here.land({DEC_1: MOVED})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    found, nexts, said = answered(world, here.repo, "--was", old)
    assert (found, list(nexts)) == (1, [f"{WORK}:1:10"]), said
    planned = world.tessr(here.repo, "fix", "--plan", "--was", old)
    offered = "tessr fix" in nexts[f"{WORK}:1:10"].replace("so no command rewrites it", "")
    assert offered == ("fix: 0 planned" not in planned.out), (nexts, planned.out)


@warmths
@pytest.mark.parametrize("reader", [ROW_KEYS, HEADINGS], ids=["the-rows", "the-headings"])
@pytest.mark.parametrize("argv", [("check",), ("brief", "DEC-1"), ("status", "jobs")], ids=" ".join)
def test_an_old_version_of_a_file_registry_stops_nothing(world, reader, argv, warm):
    # refs: AC-654, ADR-40.2.5
    fails = failing_reader(world, readers=(reader,))
    fails.unlink()
    repo, path = the_rows(world)
    write_lf(fails, "RuntimeError")
    healthy, found = compared(world, repo, fails, warm, argv)
    goes_on(world, repo, path, healthy, found, always=argv == ("check",) and reader == HEADINGS and not warm)


@pytest.mark.parametrize("argv", [("brief", "DEC-1"), ("status",), ("status", "lexicon"), ("find", "decisions", "body"),
                                  ("system", "graph"), ("resolve", "DEC-1"), ("mint", "decisions", "Seven", "--plan"),
                                  ("sync", "--plan")], ids=" ".join)
def test_an_old_version_of_the_names_stops_no_command(world, argv):
    # refs: AC-654, ADR-40.2.5
    fails = failing_reader(world)
    fails.unlink()
    repo, path = the_names(world)
    write_lf(fails, "RuntimeError")
    healthy, found = compared(world, repo, fails, False, argv)
    goes_on(world, repo, path, healthy, found, always=False)


def test_the_answer_as_json_tells_the_path_and_the_commit(world):
    # refs: AC-654, ADR-40.2.5
    fails = failing_reader(world)
    fails.unlink()
    repo, path = an_entry(world)
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    answer = world.tessr(repo, "check", "--json").json()
    told = answer.get("unread_files", [])
    assert told and all(one in [item(path, commit) for commit in versions(world, repo, path)] for one in told), \
        (answer["exit"], told)


def test_seven_old_versions_are_named_five_at_most_the_newest_first(world):
    # refs: AC-654, ADR-40.2.5
    fails = failing_reader(world)
    fails.unlink()
    repo = odd_repo(world)
    paths = [f"docs/adr/DEC-{number}.md" for number in range(3, 10)]
    committed(world, repo, {path: f"# {path[9:-3]} — One of seven\n\n- Alpha.\n- Beta.\n" for path in paths})
    ok(world.tessr(repo, "adopt", "docs/adr"), "adopt")
    text = {path: (repo / path).read_text("utf-8") for path in paths}
    olds = {path: committed(world, repo, {path: text[path].replace("- Alpha", f"{UNREADABLE}\n\n- Alpha")})
            for path in paths}
    committed(world, repo, {NOTES: "".join(f"See {path[9:-3]}.1 for it.\n" for path in paths)})
    committed(world, repo, {path: text[path].replace("- Alpha", "- New.\n- Alpha") for path in paths})
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    found = world.tessr(repo, "check")
    said = [line for line in found.err.splitlines() if "notice[unread]" in line]
    assert len(said) == 6 and said[-1] == "tessr: notice[unread]: and 2 more (--json lists every one)", said
    assert {line.split(" at ")[0].split(": ")[-1] for line in said[:5]} <= set(olds), said
    assert len(world.tessr(repo, "check", "--json").json()["unread_files"]) == 7


def rebased_then_amended(world) -> tuple[Path, str]:
    """A branch rebased on a change that moved the section it cites, then amended so that its file reads; the repository
    and the branch's old tip, whose version fails."""
    here, old = forked(world, CITING + f"\n{UNREADABLE}\n")
    here.must(*UNHOOKED, "rebase", "-q", "main")
    here.write({WORK: CITING})
    here.must("add", "-A")
    here.must(*UNHOOKED, "commit", "-q", "--amend", "--no-edit")
    return here.repo, old


def squashed_and_mended(world) -> tuple[Path, str]:
    """The same branch squashed on `main`, staged, its file mended there."""
    here, old = forked(world, CITING + f"\n{UNREADABLE}\n")
    here.must("switch", "-q", "main")
    here.must(*UNHOOKED, "merge", "-q", "--squash", "topic")
    here.write({WORK: CITING})
    here.must("add", "-A")
    return here.repo, old


Rewrite = Callable[[World], tuple[Path, str]]
WAS: dict[str, tuple[Rewrite, tuple[str, ...]]] = {
    "rebased": (rebased_then_amended, ("check",)),
    "rebased, a commit": (rebased_then_amended, ("check", "--tree", "HEAD")),
    "squashed, staged": (squashed_and_mended, ("check", "--tree", "staged")),
}


@warmths
@pytest.mark.parametrize(("built", "argv"), WAS.values(), ids=WAS)
def test_work_written_again_from_a_tip_that_fails_is_never_passed_in_silence(world, built, argv, warm):
    # refs: AC-654, ADR-40.2.5, AC-640
    fails = failing_reader(world)
    fails.unlink()
    repo, old = built(world)
    write_lf(fails, "RuntimeError")
    healthy, found = compared(world, repo, fails, warm, (*argv, "--was", old))
    assert healthy.code == 1 and "E-CITE-STALE" in healthy.err, "the premise: the section moved"
    goes_on(world, repo, WORK, healthy, found, always=not warm)


@warmths
def test_the_hook_of_a_rewrite_names_the_old_tip_that_fails(world, warm):
    # refs: AC-654, ADR-40.2.5, AC-640
    fails = failing_reader(world)
    fails.unlink()
    repo, old = rebased_then_amended(world)
    write_lf(fails, "RuntimeError")
    pair = f"{old} {world.git(repo, 'rev-parse', 'HEAD')}\n".encode()
    healthy, found = compared(world, repo, fails, warm, ("system", "post-rewrite", "rebase"), pair)
    said = found.out + found.err
    assert "E-CITE-STALE" in healthy.out + healthy.err, "the premise: the hook tells the section that moved"
    assert found.code in (0, healthy.code) and INTERNAL not in said, (found.code, said[-600:])
    assert "E-CITE-STALE" in said or named(world, repo, WORK, said), f"silent: {said[-600:]}"


@warmths
@pytest.mark.parametrize("reader", [PARSER, NODES], ids=["the-parser", "the-nodes"])
def test_a_file_that_fails_at_the_tip_of_a_scope_refuses_nothing_and_is_named(world, reader, warm):
    # refs: AC-654, ADR-40.2.5, ADR-33.2.5
    """Who cites a Scope cannot edit it: a section that no Entry there holds is a finding while the file reads, and not
    checked while it fails."""
    fails = failing_reader(world, readers=(reader,))
    fails.unlink()
    scopes = scopes_fixture(world)
    entry = spelled("docs/adr/@-1.md")
    landed(world, scopes.pub, {entry: f"{ENGINE}\n{UNREADABLE}\n"}, "a version that fails")
    landed(world, scopes.priv, {"docs/more.md": "See pub::@-1.7.\n"}, "a section that no Entry holds")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    tip = world.git(scopes.pub, "rev-parse", "HEAD")
    write_lf(fails, "RuntimeError")
    healthy, found = compared(world, scopes.priv, fails, warm, ("check",))
    dead = ("E-CITE-SECTION", "docs/more.md:1:5")
    said = located(found)
    assert dead in located(healthy) and found.code == healthy.code == 1 and INTERNAL not in found.err, found.err[-900:]
    assert said in (located(healthy), [one for one in located(healthy) if one != dead]), (said, located(healthy))
    if not warm or dead not in said:
        assert unchecked(f"pub::{entry}", tip) in found.err.splitlines(), found.err[-900:]
    for argv in (("brief", spelled("@-1")), ("status",)):
        ok(world.tessr(scopes.priv, *argv), " ".join(argv))


HELD = "# DEC-1 — Rules\n" + "\n## {}\n\n{}\n" * 2
AFTER = {"its section and the namesake": HELD.format("Alpha {#x}", "Text one.", "Alpha {#y}", "Text two."),
         "the namesake alone": HELD.format("Beta", "Body.", "Alpha {#y}", "Text two.")}


@pytest.mark.parametrize("argv", [("check", "--tree", "HEAD"), ("fix",)], ids=["check", "fix"])
@pytest.mark.parametrize("after", AFTER.values(), ids=AFTER)
def test_a_question_that_the_unread_page_of_the_rewritten_commit_takes_is_never_taken_in_silence(world, after, argv):
    # refs: AC-654, ADR-40.2.5, AC-640
    """The line is put before its section, on a `main` whose page fails: the next page read stands for it. Read, the page asks."""
    fails = failing_reader(world)
    fails.unlink()
    here, line = desk(world), "It is DEC-1.x.\n"
    here.land({DEC_1: HELD.format("Beta", "Body.", "Gamma", "Body.")})
    old = here.topic({DEC_1: HELD.format("Alpha {#x}", "Text one.", "Beta", "Body.")}, {WORK: line})
    here.must("switch", "-q", "-C", "topic", here.land({DEC_1: HELD.format("Beta", "Body.", "Gamma", UNREADABLE)}))
    for files in ({WORK: line}, {DEC_1: after}):
        here.commit(files)
    asks = world.tessr(here.repo, "check", "--tree", "HEAD", "--was", old)
    assert asks.code == 1 and "E-CITE-IDENTITY" in asks.err, "the premise: read, the page asks"
    write_lf(fails, "RuntimeError")
    for warm in (False, True):
        healthy, found = compared(world, here.repo, fails, warm, (*argv, "--was", old))
        goes_on(world, here.repo, DEC_1, healthy, found, always=not warm)
        assert here.read(WORK) == line
