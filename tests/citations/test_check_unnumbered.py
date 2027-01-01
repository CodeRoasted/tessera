"""A file with no number in a Registry's folder is refused where the change adds it, and told everywhere else, each time with
both ways out (ADR-8.2, ADR-26.2.24.7): what the hook, a landing and the commands do around the rule and the words, which
`tests/config/test_config_unnumbered.py` proves on every small case. Each route printed is followed to its end."""

from __future__ import annotations

import pytest

from support.check import shim
from support.following import excluded, exclusion
from support.pull_request import WAYS, Branch
from support.world import run_bounded
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""schema = {SCHEMA_VERSION}

[project]
name = "numbers"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
WIDER = REGISTRIES.replace('"docs/dec"', '"docs"')
FIRST = "# DEC-1 — One\n\nText.\n"
FILES = {"docs/dec/DEC-1.md": FIRST, "docs/other/guide.md": "# Guide\n", "docs/other/plan.md": "# Plan\n"}
NOTE, LATE = "docs/dec/meeting-notes.md", "docs/dec/late.md"
UNREGISTERED = "E-ENTRY-UNREGISTERED"
IN_STORAGE = "under [registries.dec.storage] in .tessera/registries.toml"


def started(world, registries: str = REGISTRIES, files: dict[str, str] | None = None) -> Branch:
    return Branch(world, registries, files or FILES)


def question(record: str, other: str) -> str:
    return f"if it is a record of dec: tessr adopt {record} --plan; if it is not: {other}, in the same commit"


def widened(work: Branch) -> Branch:
    """The criterion's commit, staged: the storage's path one folder up, the Entry moved with it, and a new file."""
    work.git("mv", "docs/dec/DEC-1.md", "docs/DEC-1.md")
    return work.configure(WIDER).put({"docs/new.md": "# New\n"})


def names(verdict) -> list[str]:
    return [each["path"] for each in verdict.answer.get("unregistered", [])]


def test_files_that_a_new_path_brings_in_are_told_until_they_are_adopted(world):
    # refs: AC-draft-2b4b1f-3, AC-345
    work, told = widened(started(world)), ["docs/new.md", "docs/other/guide.md", "docs/other/plan.md"]
    notice = [f"tessr: notice[unregistered]: 3 files of dec have no number: {', '.join(told)}\n  next: if all are records of dec, "
              f"once this has landed: tessr adopt {' '.join(told)} --plan; if none is: add exclude = [\"new.md\", "
              f"\"other/guide.md\", \"other/plan.md\"] {IN_STORAGE}; if some are: adopt those by name, and exclude the others"]
    staged = work.check()
    assert (staged.code, names(staged), staged.notice("unregistered")) == (0, told, notice), staged.said
    code, said = work.commit()
    assert code == 0 and notice[0] in said, said
    assert (work.check("HEAD").code, names(work.check("HEAD"))) == (0, told)
    work.land()
    assert (work.check("default").code, names(work.check("default"))) == (0, told)
    work.branch()
    work.put({"docs/other/guide.md": "# Guide\n\nMore of it.\n"})
    assert (work.check().code, names(work.check()), work.commit()[0]) == (0, told, 0)
    # Its two routes, now that it landed: the adoption of one, and the exclusion of the others.
    work.run("adopt", "docs/new.md")
    left = work.check()
    after = excluded(work.config(), exclusion(left.answer["unregistered"][-1]["next"]))
    work.world.write_config(work.repo, after, remote=None)
    done = work.put({}).check()
    assert (done.code, done.errors, names(done)) == (0, [], []), done.said


@pytest.mark.parametrize("renamed", (False, True), ids=("written", "renamed"))
def test_a_file_that_a_branch_adds_to_the_folder_is_refused(world, renamed):
    # refs: AC-draft-2b4b1f-3, AC-draft-9b013e-1
    work = started(world)
    at = "docs/dec/steps.md" if renamed else LATE
    if renamed:
        work.git("mv", "docs/other/plan.md", at)
    else:
        work.put({at: "# Late\n"})
    found = work.check()
    assert (found.code, found.errors, names(found)) == (1, [(UNREGISTERED, at)], []), found.said
    assert found.next_of(at) == question(at, f'add exclude = ["{at.rpartition("/")[2]}"] {IN_STORAGE}')
    code, said = work.commit()
    assert code != 0 and f"error[{UNREGISTERED}]: {at}: " in said and found.next_of(at) in said, said
    # The first route: the plan, then what the plan prints.
    plan = work.run("adopt", at, "--plan")
    assert f"tessr adopt {at}" in plan.partition("next: ")[2], plan
    work.run("adopt", at)
    after = work.put({}).check()
    assert (after.code, after.errors, names(after)) == (0, [], []), after.said
    assert work.commit()[0] == 0


@pytest.mark.parametrize("way", WAYS)
def test_a_note_excluded_in_the_commit_that_adds_it_passes_everywhere(world, way):
    # refs: AC-draft-2b4b1f-3, AC-draft-9b013e-1
    """The second route, done by its words alone: in the hook, on the branch and once landed, beside a record adopted in
    the same commit."""
    work = started(world).put({NOTE: "# Meeting notes\n\nDEC-1 holds.\n"})
    refused = work.check()
    assert refused.errors == [(UNREGISTERED, NOTE)]
    work.world.write_config(work.repo, excluded(work.config(), exclusion(refused.next_of(NOTE))), remote=None)
    work.put({LATE: "# Late\n"})
    assert work.check().errors == [(UNREGISTERED, LATE)]
    work.run("adopt", LATE)
    staged = work.put({}).check()
    assert (staged.code, staged.errors, names(staged)) == (0, [], []), staged.said
    assert [(each["key"], each["judged_before"]) for each in staged.answer["configuration"]["loosens"]] == \
        [("registries.dec.storage.exclude", False)]
    code, said = work.commit()
    assert code == 0 and UNREGISTERED not in said and "notice[unregistered]" not in said, said
    assert (work.check("HEAD").code, names(work.check("HEAD"))) == (0, [])
    work.land(way)
    landed = work.check("default")
    assert (landed.code, landed.errors, names(landed)) == (0, [], []), landed.said
    work.branch()
    assert (work.put({NOTE: "# Meeting notes\n\nDEC-9 is meant.\n"}).check().errors) == [("E-CITE-UNKNOWN", f"{NOTE}:3:1")]


def test_an_exclusion_in_a_later_commit_of_the_branch_counts_too(world):
    # refs: AC-draft-2b4b1f-3
    work = started(world).put({NOTE: "# Meeting notes\n"})
    work.past_the_hook()
    assert work.check("HEAD").errors == [(UNREGISTERED, NOTE)]
    work.configure(REGISTRIES + 'exclude = ["meeting-notes.md"]\n')
    assert (work.commit()[0], work.check("HEAD").code) == (0, 0)


@pytest.mark.parametrize("way", WAYS)
def test_a_file_landed_past_the_hook_is_told_and_refused_nowhere(world, way):
    # refs: AC-draft-2b4b1f-3
    work = started(world).put({LATE: "# Late\n"})
    work.past_the_hook()
    work.land(way)
    assert (work.check("default").code, names(work.check("default"))) == (0, [LATE])
    work.branch()
    work.put({LATE: "# Late\n\nEdited.\n"})
    assert (work.check().code, names(work.check()), work.commit()[0]) == (0, [LATE], 0)


@pytest.mark.parametrize("order", ("one commit", "the file first", "the configuration first", "over no TOML"))
def test_a_first_declaration_refuses_no_file(world, order):
    # refs: AC-draft-2b4b1f-3, ADR-8.2
    remote = world.bare()
    work = Branch.__new__(Branch)
    work.world, work.remote, work.registries = world, remote, REGISTRIES
    work.repo = world.repo("clone")
    work.git("remote", "add", "origin", str(remote))
    work.put({"README.md": "# Readme\n", **({".tessera/registries.toml": "[registries\n"} if order == "over no TOML" else {})})
    work.git("commit", "-q", "-m", "a start")
    work.git("push", "-q", "-u", "origin", "main")
    world.record_default(work.repo, remote)
    work.git("checkout", "-q", "-b", "work")
    files = {"docs/dec/DEC-1.md": FIRST, LATE: "# Late\n"}
    steps = [lambda: work.put(files), lambda: work.configure(REGISTRIES)]
    if order in ("one commit", "over no TOML"):
        steps = [lambda: (steps_once(), None)]
    elif order == "the configuration first":
        steps.reverse()

    def steps_once() -> None:
        work.configure(REGISTRIES)
        work.put(files)

    for step in steps:
        step()
        work.past_the_hook()
    found = work.check("HEAD")
    assert (found.code, found.errors, names(found)) == (0, [], [LATE]), found.said


@pytest.mark.parametrize("onto", ("the tip", "behind the tip"))
def test_a_merge_in_progress_refuses_none_of_the_files_that_main_brings(world, onto):
    # refs: AC-draft-2b4b1f-3, ADR-8.2
    """`main` holds a file with no number that the branch never saw. The merge that brings it is judged before its commit as
    after it: told, where a file that the branch itself adds is refused; and the hook lets the merge through."""
    work = started(world)
    work.git("branch", "mine")
    work.put({NOTE: "# Meeting notes\n"}).past_the_hook()
    work.land()
    merged = work.git("rev-parse", "origin/main")
    if onto == "behind the tip":
        work.branch()
        work.put({"later.md": "# Later\n"}).past_the_hook()
        work.land()
    work.git("checkout", "-q", "mine")
    work.put({"own.md": "# Mine\n"}).past_the_hook()
    work.git("merge", "-q", "--no-ff", "--no-commit", merged)
    for tree in ("staged", "worktree"):
        found = work.check(tree)
        assert (found.code, found.errors, names(found)) == (0, [], [NOTE]), (tree, found.said)
    assert work.put({LATE: "# Late\n"}).check().errors == [(UNREGISTERED, LATE)]
    work.git("rm", "-q", "--cached", LATE)
    (work.repo / LATE).unlink()
    code, said = work.commit()
    assert code == 0, said
    assert (work.check("HEAD").code, names(work.check("HEAD"))) == (0, [NOTE])


@pytest.mark.parametrize("record", (True, False), ids=("adopted", "excluded"))
def test_an_ordinary_folder_reaches_a_clean_commit_by_the_printed_lines_alone(world, tmp_path, record):
    # refs: AC-draft-9b013e-1, AC-draft-2b4b1f-3
    """Pages that nobody numbered, made a Registry: what `check` tells and what it refuses are each followed as printed, all
    the files as records or none, to one commit that the hook takes."""
    work = Branch.__new__(Branch)
    work.world, work.remote, work.registries = world, world.bare(), ""
    work.repo = world.repo("clone")
    work.git("remote", "add", "origin", str(work.remote))
    work.put({"README.md": "# Site\n", "docs/index.md": "# Index\n\nSee [the steps](guides/first steps.md).\n",
              "docs/set-up.md": "# Set up\n\nRun it.\n", "docs/guides/first steps.md": "# First steps\n\nGo.\n"})
    work.git("commit", "-q", "-m", "pages")
    work.git("push", "-q", "-u", "origin", "main")
    world.record_default(work.repo, work.remote)

    def run(line: str) -> str:
        done = run_bounded(["sh", "-c", line], cwd=work.repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                           encoding="utf-8")
        assert done.returncode == 0, (line, done.stdout + done.stderr)
        return next((each[len("next: "):] for each in done.stdout.splitlines() if each.startswith("next: ")), "")

    line = run("tessr setup declare docs --key docs --prefix PAGE")
    while line.startswith("git "):
        line = run(line)
    work.git("checkout", "-q", "-b", "work")
    added = {"docs/plan.md": "# Plan\n", "docs/guides/c'est fini.md": "# The end\n"}
    found = work.put(added).check()
    assert (found.code, sorted(at for _, at in found.errors)) == (1, sorted(added)), found.said
    assert names(found) == ["docs/guides/first steps.md", "docs/set-up.md"], found.said
    for asked in (found.answer["errors"][-1]["next"], found.answer["unregistered"][-1]["next"]):
        assert asked.startswith("if all are records of docs: "), asked
        if record:
            assert run(run(asked.partition(": ")[2].partition("; if none is: ")[0])) == ""
        else:
            world.write_config(work.repo, excluded(work.config(), exclusion(asked)), remote=None)
    done = work.put({}).check()
    assert (done.code, done.errors, names(done)) == (0, [], []), done.said
    run("git commit -q -m pages")
    assert work.check("HEAD").code == 0
    assert [world.tessr(work.repo, "resolve", f"PAGE-{n}").code for n in range(1, 6)] == ([0, 0, 0, 0, 1] if record else [1] * 5)


def test_a_claim_on_a_number_is_refused_landed_or_not(world):
    # refs: AC-draft-2b4b1f-3
    """A file whose name states `DEC-1`, held by another, and one that states a number above the clone's view: no notice takes
    them, and a Citation of a number that a file told states leads nowhere."""
    work = started(world, REGISTRIES.replace('path = "docs/dec"', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"'),
                   {"docs/dec/DEC-1-one.md": FIRST})
    claims = {"docs/dec/DEC-1-twin.md": "# Twin\n", "docs/dec/DEC-7-above.md": "# Above\n"}
    work.put({**claims, "guide.md": "# Guide\n\nDEC-7 is meant.\n"})
    refused = {(UNREGISTERED, path) for path in claims}
    assert refused < set(work.check().errors) and ("E-CITE-UNKNOWN", "guide.md:3:1") in work.check().errors
    work.past_the_hook()
    work.land()
    landed = work.check("default")
    assert refused < set(landed.errors) and names(landed) == [], landed.said


def test_the_hook_adopts_what_the_commit_adds_or_changes_and_no_other(world):
    # refs: AC-draft-2b4b1f-3, ADR-8.2
    policy = "\n[policy]\nadopt_on_commit = true\n"
    work = started(world, REGISTRIES + policy)
    ledger = world.remote_refs(work.remote)
    work.git("mv", "docs/dec/DEC-1.md", "docs/DEC-1.md")
    code, said = work.configure(WIDER + policy).put({"docs/new.md": "# New\n"}).commit()
    assert (code, world.remote_refs(work.remote)) == (0, ledger) and "withheld" in said, said
    work.land()
    work.branch()
    code, said = work.put({"docs/other/guide.md": "# Guide\n\nEdited.\n"}).commit()
    assert code == 0, said
    assert names(work.check("HEAD")) == ["docs/new.md", "docs/other/plan.md"], "that file alone is adopted"
    text = work.config().replace('path = "docs"\n', 'path = "docs"\nexclude = ["dec/meeting-notes.md"]\n')
    work.world.write_config(work.repo, text, remote=None)
    code, said = work.put({LATE: "# Late\n", NOTE: "# Meeting notes\n"}).commit()
    assert code == 0, said
    last = work.check("HEAD")
    assert (last.code, names(last)) == (0, ["docs/new.md", "docs/other/plan.md"]), last.said
    assert LATE in work.run("resolve", "DEC-3") and NOTE not in work.run("status", "dec")


# -- the words of the question, where the state of the clone changes them -------------------------------------------------

def test_an_adoption_that_waits_says_what_it_waits_for_and_what_it_does_not(world):
    # refs: AC-draft-9b013e-1, ADR-26.2.21
    work = started(world)
    work.configure(REGISTRIES + 'file_name = "{PREFIX}-{n}.md"\n').put({LATE: "# Late\n"})
    waits = work.check().next_of(LATE)
    assert waits.startswith(f"if it is a record of dec, land the change of registries.dec.storage without {LATE}, then add it "
                            f"back: git fetch origin && tessr adopt {LATE} --plan; if it is not: "), waits
    refused = work.world.tessr(work.repo, "adopt", LATE)
    assert refused.code == 1 and "E-ADOPT-CONFIG" in refused.err and "file_name" in refused.err, refused.err
    for listed in ('exclude = ["x/**"]\n', 'candidates = "all"\n', 'include = ["index.md"]\n'):
        work.configure(REGISTRIES + listed)
        assert work.check().next_of(LATE).startswith(f"if it is a record of dec: tessr adopt {LATE} --plan; "), listed
        assert work.world.tessr(work.repo, "adopt", LATE, "--plan").code == 0, listed


def lettered(count: int) -> list[str]:
    """So many files in their order, each name of one length and with no digit, which `check` would ask about."""
    return [f"docs/dec/notes-{a}{b}.md" for a in "abcdefghijklmnopqrst" for b in "abcdefghij"][:count]


def test_two_refused_files_take_one_line_that_the_last_holds(world):
    # refs: AC-draft-9b013e-1
    """In `--json` each other file asks about itself. The adoption names three files at most, then their folder."""
    work = started(world)
    many = [f"docs/dec/notes/{name}.md" for name in "abcd"]
    alone = [question(path, f'add exclude = ["notes/{path[-4:]}"] {IN_STORAGE}') for path in many]
    for count, adopted in ((1, ""), (2, " ".join(many[:2])), (3, " ".join(many[:3])), (4, "docs/dec")):
        found = work.put({many[count - 1]: "# Note\n"}).check()
        said = alone[0] if count == 1 else (
            f'if all are records of dec: tessr adopt {adopted} --plan; if none is: add exclude = ["notes/**"] {IN_STORAGE}, '
            "in the same commit; if some are: adopt those by name, and exclude the others")
        assert [line for line in found.said.splitlines() if line.startswith("  next: ")] == ["  next: " + said]
        assert [error["next"] for error in found.answer["errors"]] == [*alone[:count - 1], said]
    work.world.write_config(work.repo, excluded(work.config(), exclusion(said)), remote=None)
    done = work.put({}).check()
    assert (done.code, names(done)) == (0, []), done.said


@pytest.mark.parametrize("landed", (False, True), ids=("refused", "told"))
def test_the_answer_grows_with_the_files_and_not_with_their_square(world, landed):
    # refs: AC-draft-9b013e-1
    """Four times the files make at most four times the bytes: the line that names them all stands once."""
    work, sizes = started(world), []
    for count in (20, 80):
        files = lettered(count)
        work.put(dict.fromkeys(files, "# Notes\n"))
        if landed:
            work.past_the_hook()
            work.land()
            work.branch()
        answer = work.world.tessr(work.repo, "check", "--tree", "default" if landed else "staged", "--json")
        found = answer.json()["unregistered" if landed else "errors"]
        assert (answer.code, len(found)) == (0 if landed else 1, count), answer.out[:500]
        assert all(f'"{path[9:]}"' in found[-1]["next"] for path in files)
        assert [sum(f'"{path[9:]}"' in each["next"] for each in found) for path in files] == [2] * (count - 1) + [1]
        sizes.append(len(answer.out))
    assert sizes[1] <= 4 * sizes[0], sizes


ROWS = REGISTRIES + """
[registries.rul]
prefix = "ROW"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rul.rows]
"""
KINDS = {
    "headings": ('on = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n', "# Rulings\n\n## ROW-1 — One\n\nText.\n",
                 "\n## How to read this page\n\nFrom its top.\n", "write it with no level 2 heading",
                 "\n**How to read this page**\n\nFrom its top.\n"),
    "a table": ('on = "table"\ncolumn = "Term"\nkey = "text"\n', "# Rulings\n\n| Term | Text |\n|---|---|\n| Lamp | One |\n",
                "| How to read | From its top |\n", 'move it to a table without the column "Term"',
                "\n| Hint | Text |\n|---|---|\n| How to read | From its top |\n"),
}


@pytest.mark.parametrize("kind", KINDS)
def test_a_row_with_no_number_is_written_otherwise(world, kind):
    # refs: AC-draft-9b013e-1
    rows, page, added, words, otherwise = KINDS[kind]
    adopt = ("docs/rulings.md",) if kind == "a table" else ()
    work = Branch(world, ROWS + rows, {**FILES, "docs/rulings.md": page}, adopt)
    found = work.put({"docs/rulings.md": page + added}).check()
    assert [code for code, _ in found.errors] == [UNREGISTERED], found.said
    line = found.answer["errors"][0]["next"]
    assert line.startswith("if it is a record of rul: tessr adopt ") and line.endswith(f"; if it is not: {words}"), line
    done = work.put({"docs/rulings.md": page + otherwise}).check()
    assert (done.code, names(done)) == (0, []), done.said


def test_a_file_beside_an_unbound_entry_may_also_be_no_record(world):
    # refs: AC-draft-9b013e-1, AC-30
    work = started(world)
    work.git("rm", "-q", "docs/dec/DEC-1.md")
    line = work.put({LATE: "# Another text\n\nIts own.\n"}).check().next_of(LATE)
    assert "tessr relink DEC-1 docs/dec/late.md" in line and f"tessr adopt {LATE} --plan" in line, line
    assert line.endswith(f'; if it is no record of dec: add exclude = ["late.md"] {IN_STORAGE}, in the same commit'), line


@pytest.mark.parametrize("added", (("c#.md",), ("c#a.md", "c#b.md")), ids=("one", "two"))
def test_a_file_whose_name_holds_a_number_sign_has_both_ways_out(world, added):
    # refs: AC-draft-9b013e-1, AC-draft-2b4b1f-3
    """The sign that parts a file from its row in a location is a character like another in a file's name."""
    work = started(world)
    files = {f"docs/dec/{name}": "# C sharp\n\nIts own.\n" for name in added}
    found = work.put(files).check()
    assert found.errors == [(UNREGISTERED, path) for path in files], found.said
    line = found.answer["errors"][-1]["next"]
    assert all(path in line for path in files) and line.startswith(("if it is a record of dec: ", "if all are records of dec: ")), line
    work.world.write_config(work.repo, excluded(work.config(), exclusion(line)), remote=None)
    done = work.put({}).check()
    assert (done.code, done.errors, names(done)) == (0, [], []), done.said


def test_a_first_declaration_over_a_name_with_a_number_sign_lands(world):
    # refs: AC-draft-2b4b1f-3
    work = started(world)
    work.git("mv", "docs/other/guide.md", "docs/other/c#.md")
    work.git("commit", "-q", "--no-verify", "-m", "a page")
    work.land()
    work.branch()
    told = widened(work).check()
    assert (told.code, names(told)) == (0, ["docs/new.md", "docs/other/c#.md", "docs/other/plan.md"]), told.said


def test_the_meaning_of_the_code_and_the_block_for_agents_name_the_exclusion(world):
    # refs: AC-draft-9b013e-1
    work = started(world)
    meaning = " ".join(work.run("explain", UNREGISTERED).split())
    assert all(word in meaning for word in ("adopt it, for good", "list it in exclude"))
    assert "move it out" not in meaning and "candidates" not in meaning
    work.run("setup", "agents")
    block = (work.repo / "AGENTS.md").read_text("utf-8")
    assert "is a choice: take the route that is true, and ask the human when you cannot tell." in block
    assert "goes into that registry's `exclude`, in the same commit: never adopt it to pass the check." in block
