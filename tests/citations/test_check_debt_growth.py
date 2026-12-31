"""AC-389 (ADR-8.2): a commit that adds findings to a debt file passes and says so, `notice[debt]`, counting the findings
it adds by identity against its base, never a stored count; `--json` carries `debt_grown`. A judged tree that changes no
path of its base adds none, and the base is not judged again."""

from __future__ import annotations

from itertools import combinations, product
from pathlib import Path

import pytest

from support.appending import APPEND
from support.check import shim
from support.world import SRC, index_root, path_first, remove_tree, run_bounded, write_lf, write_sitecustomize
from tessr.config.config import SCHEMA_VERSION

JOURNAL = "technical_docs/journal.md"
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "growth"

[citations]
debt = ["{JOURNAL}"]

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.notes.document]
kind = "markdown"

[[registries.notes.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
"""
OLD = [f"Once NOTE-{100 + n} was planned.\n" for n in range(14)] + ["Its scope was NOTE-1.1.\n"]
NOTE_1 = "# NOTE-1 — First\n\n## 1. Scope\n\nThe first note.\n"
FILES = {"docs/notes/NOTE-1.md": NOTE_1, JOURNAL: "".join(OLD), "other.md": "Nothing cited.\n"}
GROWN = "tessr: notice[debt]: {subject} adds 2 findings to the debt of technical_docs/journal.md (14 → 16)"


def growth_clone(world, tmp_path: Path, name: str) -> Path:
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    hooked = world.tessr(clone, "setup", "hooks", env=shim(tmp_path))
    assert hooked.code == 0, hooked.out + hooked.err
    payload = world.tessr(clone, "check", "--json").json()
    assert (payload["errors"], len(payload["debt"])) == ([], 14), payload
    return clone


def commit(world, clone: Path, tmp_path: Path, message: str, *options: str):
    return run_bounded(["git", "commit", "-q", *options, "-m", message], cwd=clone, env={**world.env, **shim(tmp_path)},
                       capture_output=True, encoding="utf-8")


def notices(err: str) -> list[str]:
    return [line for line in err.splitlines() if line.startswith("tessr: notice[debt]")]


def journal(clone: Path, lines: list[str]) -> None:
    write_lf(clone / JOURNAL, "".join(lines))


def test_ac389_a_commit_adding_two_findings_says_so_and_passes(world, tmp_path):
    clone = growth_clone(world, tmp_path, "grown")
    journal(clone, OLD + ["Then NOTE-200.\n", "And NOTE-201.\n"])
    unstaged = world.tessr(clone, "check")
    assert unstaged.code == 0 and notices(unstaged.err) == [GROWN.format(subject="the working tree")], unstaged.err
    world.git(clone, "add", JOURNAL)
    staged = world.tessr(clone, "check", "--tree", "staged")
    assert staged.code == 0 and notices(staged.err) == [GROWN.format(subject="this commit")], staged.err
    head = world.git(clone, "rev-parse", "HEAD").strip()
    payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert payload["debt_grown"] == {"base": head, "files": [{"path": JOURNAL, "line": 16, "added": 2, "before": 14, "after": 16}]}
    hooked = commit(world, clone, tmp_path, "two more")
    assert (hooked.returncode, hooked.stderr) == (0, GROWN.format(subject="this commit") + "\n"), \
        hooked.stdout + hooked.stderr
    sha = world.git(clone, "rev-parse", "HEAD").strip()
    revision = world.tessr(clone, "check", "--tree", sha)
    assert notices(revision.err) == [GROWN.format(subject=f"commit {sha[:12]}")], revision.err
    remove_tree(index_root(clone))
    assert world.tessr(clone, "check", "--tree", sha, "--json").json()["debt_grown"] == \
        {"base": head, "files": [{"path": JOURNAL, "line": 16, "added": 2, "before": 14, "after": 16}]}, \
        "the counts are the same with the Derived index deleted"


def test_ac389_a_commit_that_only_pays_prints_nothing(world, tmp_path):
    clone = growth_clone(world, tmp_path, "paid")
    journal(clone, OLD[2:])
    world.git(clone, "add", JOURNAL)
    hooked = commit(world, clone, tmp_path, "two paid")
    assert (hooked.returncode, hooked.stdout, hooked.stderr) == (0, "", ""), hooked.stdout + hooked.stderr
    payload = world.tessr(clone, "check", "--tree", "HEAD", "--json").json()
    assert payload["debt_grown"]["files"] == [], payload["debt_grown"]


def test_ac389_a_section_renamed_elsewhere_grows_the_debt_under_changed_as_in_full(world, tmp_path):
    clone = growth_clone(world, tmp_path, "renamed")
    write_lf(clone / "docs/notes/NOTE-1.md", NOTE_1.replace("## 1. Scope", "## 2. Scope"))
    world.git(clone, "add", "docs/notes/NOTE-1.md")
    full = world.tessr(clone, "check", "--tree", "staged")
    changed = world.tessr(clone, "check", "--tree", "staged", "--changed")
    assert len(notices(full.err)) == 1 and notices(changed.err) == notices(full.err), full.err + changed.err
    assert notices(full.err)[0].endswith("adds 1 finding to the debt of technical_docs/journal.md (14 → 15)"), \
        full.err


def test_ac389_a_root_commit_has_no_base_and_no_notice(world, tmp_path):
    clone = growth_clone(world, tmp_path, "rooted")
    root = world.git(clone, "rev-list", "--max-parents=0", "HEAD").strip()
    payload = world.tessr(clone, "check", "--tree", root, "--json").json()
    assert "debt_grown" not in payload, payload
    assert notices(world.tessr(clone, "check", "--tree", root).err) == []


def test_ac389_lines_moved_add_nothing_and_a_file_moved_whole_counts_its_old_path(world, tmp_path):
    clone = growth_clone(world, tmp_path, "shifted")
    journal(clone, ["A preface, citing nothing.\n", *OLD])
    world.git(clone, "add", JOURNAL)
    shifted = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert shifted["debt_grown"]["files"] == [], f"a finding is no line: {shifted['debt_grown']}"
    world.git(clone, "reset", "-q", "--hard")
    world.git(clone, "mv", JOURNAL, "technical_docs/log.md")
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace(JOURNAL, "technical_docs/log.md"))
    world.git(clone, "add", "-A")
    moved = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert (moved["errors"], moved["debt_grown"]["files"]) == ([], []), moved
    write_lf(clone / "docs/notes/NOTE-1.md", NOTE_1.replace("## 1. Scope", "## 2. Scope"))
    world.git(clone, "add", "-A")
    grown = world.tessr(clone, "check", "--tree", "staged", "--json").json()["debt_grown"]["files"]
    assert [(item["path"], item["added"], item["before"], item["after"]) for item in grown] == [
        ("technical_docs/log.md", 1, 14, 15)], "the section that the moved file cites is renamed in the same commit"


EDITS = {  # name: (text at the base, text of the commit, the line, added, before and after of its growth)
    "same": ("NOTE-9.\n", "NOTE-9.\n", None),
    "reworded": ("NOTE-9.\n", "Once NOTE-9.\n", None),
    "shifted": ("NOTE-9.\n", "\n\nNOTE-9.\n", None),
    "paid": ("NOTE-9.\nNOTE-8.\n", "NOTE-9.\n", None),
    "above": ("NOTE-9.\n", "\nNOTE-7.\n\nNOTE-9.\n", (2, 1, 1, 2)),
    "below": ("NOTE-9.\n", "NOTE-9.\n\nNOTE-7.\nNOTE-6.\n", (3, 2, 1, 3)),
    "traded": ("NOTE-9.\nNOTE-8.\n", "NOTE-9.\nNOTE-7.\n", (2, 1, 2, 2)),
    "repeated": ("NOTE-9.\n", "NOTE-9.\nNOTE-9.\n", (None, 1, 1, 2)),
    "a link": ("[x](gone.md)\n", "[x](gone.md)\n[y](lost.md)\n", (2, 1, 1, 2)),
}
"""Each edit of a debt file, with the growth it makes, or None. Of two findings with one identity, no line says which came."""


def test_ac389_each_edit_of_a_debt_file_grows_it_by_the_findings_it_adds_alone(world):
    # refs: AC-389
    paths = {f"old/{name}.md": edit for name, edit in EDITS.items()}
    listed = ", ".join(f'"{path}"' for path in paths)
    remote = world.seeded_remote(REGISTRIES.replace(f'debt = ["{JOURNAL}"]', f"debt = [{listed}]"),
                                 {"docs/notes/NOTE-1.md": NOTE_1, **{path: edit[0] for path, edit in paths.items()}})
    clone = world.clone(remote, "edited")
    assert world.tessr(clone, "setup", "converge").code == 0
    for path, (_, text, _) in paths.items():
        write_lf(clone / path, text)
    world.git(clone, "add", "-A")
    grown = {item["path"]: (item["line"], item["added"], item["before"], item["after"])
             for item in world.tessr(clone, "check", "--tree", "staged", "--json").json()["debt_grown"]["files"]}
    line, *counts = grown.pop("old/repeated.md")
    assert line in (1, 2) and counts == [1, 1, 2]
    assert grown == {path: growth for path, (_, _, growth) in paths.items() if growth and growth[0]}


STANDS = ("normal", "debt", "history", "exclude", "debt+history", "debt+exclude")
"""Where one configuration can put a file: in none of its three lists, or in one, or in `debt` under a pattern."""
MOVES = {f"old/{was}-{now}.md": (was, now) for was in STANDS for now in STANDS}


def configured(side: int) -> str:
    """The configuration that puts each file of `MOVES` where it stands on one side."""
    lists = "".join(f"{key} = [{', '.join(repr(path) for path in MOVES if key in MOVES[path][side].split('+'))}]\n"
                    for key in ("exclude", "history", "debt")).replace("'", '"')
    return REGISTRIES.replace(f'debt = ["{JOURNAL}"]\n', lists)


def relisted(text: str, configured: str) -> str:
    """The configuration `text`, its `[citations]` table that of `configured`."""
    start, end = "[citations]", "[registries.notes]"
    return text.replace(text[text.index(start):text.index(end)], configured[configured.index(start):configured.index(end)])


def test_ac389_debt_that_a_configuration_uncovers_is_growth_and_a_file_newly_listed_is_not(world):
    # refs: AC-389
    """Each of the 36 ways to go from one standing to another, one file each, in one commit of the configuration alone."""
    clone = world.clone(world.seeded_remote(configured(0), {
        "docs/notes/NOTE-1.md": NOTE_1, **{path: "Two lines.\nNOTE-9 and NOTE-8.\n" for path in MOVES}}), "uncovered")
    assert world.tessr(clone, "setup", "converge").code == 0
    config = clone / ".tessera/registries.toml"
    write_lf(config, relisted(config.read_text("utf-8"), configured(1)))
    world.git(clone, "add", "-A")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert {item["location"].split(":")[0] for item in judged["debt"]} == {
        path for path, (_, now) in MOVES.items() if now == "debt"}, "the premise: the commit's own lists judge it"
    assert judged["debt_grown"]["files"] == [
        {"path": path, "line": 2, "added": 2, "before": 0, "after": 2} for path, (was, now) in sorted(MOVES.items())
        if now == "debt" and was not in ("normal", "debt")]


def test_ac389_a_file_that_the_change_itself_lists_is_no_growth_whatever_it_gains_there(world):
    # refs: AC-389
    """A landed commit that lists a file it edits and one it adds, beside a finding added to a file listed before."""
    clone = world.clone(world.seeded_remote(REGISTRIES, {**FILES, "edited.md": "NOTE-9.\n"}), "listing")
    assert world.tessr(clone, "setup", "converge").code == 0
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace(f'debt = ["{JOURNAL}"]', f'debt = ["{JOURNAL}", "edited.md", "new.md"]'))
    journal(clone, OLD + ["Then NOTE-200.\n"])
    write_lf(clone / "edited.md", "NOTE-9.\nNOTE-8.\n")
    write_lf(clone / "new.md", "NOTE-7.\n")
    world.commit_all(clone, "list two files")
    world.git(clone, "push", "-q", "origin", "main")
    judged = world.tessr(clone, "check", "--tree", "HEAD", "--json").json()
    assert {item["location"].split(":")[0] for item in judged["debt"]} == {JOURNAL, "edited.md", "new.md"}, judged
    assert [item["path"] for item in judged["debt_grown"]["files"]] == [JOURNAL], judged["debt_grown"]


BEFORE = {"one": "NOTE-9.\n", "two": "NOTE-9.\nNOTE-8.\n", "gone": None, "binary": "NOTE-9.\n\0\n",
          "deep": "> " * 40 + "NOTE-9.\n\nNOTE-9.\n", "conflict": "<<<<<<< a\nNOTE-9.\n=======\nNOTE-9.\n>>>>>>> b\n"}
"""What a debt file holds: findings that `check` counts, no file, or a text that it cannot read whole."""
READ = ("one", "two", "gone")
UNKNOWN = "tessr: notice[debt]: {path} could not be read whole before this change, so what it adds to the debt is unknown"


def test_ac389_a_file_that_was_not_read_whole_before_or_after_a_change_is_never_counted(world):
    # refs: AC-389
    """Each of the 30 ways from one text to another. Where neither side was read, whether it is told is not asserted."""
    files = {f"old/{was}-{now}.md": (was, now) for was in BEFORE for now in BEFORE if now != "gone"}
    listed = ", ".join(f'"{path}"' for path in files)
    clone = world.clone(world.seeded_remote(REGISTRIES.replace(f'debt = ["{JOURNAL}"]', f"debt = [{listed}]"), {
        "docs/notes/NOTE-1.md": NOTE_1, **{path: BEFORE[was] for path, (was, _) in files.items() if BEFORE[was]}}), "unread")
    assert world.tessr(clone, "setup", "converge").code == 0
    for path, (_, now) in files.items():
        write_lf(clone / path, BEFORE[now])
    world.git(clone, "add", "-A")
    said = notices(world.tessr(clone, "check", "--tree", "staged").err)
    grown = world.tessr(clone, "check", "--tree", "staged", "--json").json()["debt_grown"]
    assert {item["path"]: (item["line"], item["added"], item["before"], item["after"]) for item in grown["files"]} == {
        "old/one-two.md": (2, 1, 1, 2), "old/gone-one.md": (1, 1, 0, 1), "old/gone-two.md": (1, 2, 0, 2)}
    neither = {path for path, sides in files.items() if not set(sides) & set(READ)}
    told = {path for path, (was, now) in files.items() if was not in READ and now in READ}
    assert set(grown["unread"]) - neither == told
    assert {line for line in said if "could not be read" in line} - {UNKNOWN.format(path=path) for path in neither} == {
        UNKNOWN.format(path=path) for path in told}
    assert len([line for line in said if " adds " in line and "unknown" not in line]) == 3, said
    named = [next(path for path in files if path in line) for line in said]
    assert named == sorted(named), "one line per file, in path order, whichever of the two notices it gets"


def test_ac389_a_file_uncovered_and_mended_in_one_change_is_told_and_never_counted(world):
    # refs: AC-389
    """The three texts not read whole, each under `exclude` and under `history` at the base, beside one that is read there."""
    files = {f"{key}/{was}.md": was for key in ("exclude", "history") for was in ("binary", "conflict", "deep", "two")}
    covering = 'exclude = ["exclude/**"]\nhistory = ["history/**"]\n'
    listed = "debt = [" + ", ".join(f'"{path}"' for path in files) + "]\n"
    clone = world.clone(world.seeded_remote(REGISTRIES.replace(f'debt = ["{JOURNAL}"]\n', covering + listed), {
        "docs/notes/NOTE-1.md": NOTE_1, **{path: BEFORE[was] for path, was in files.items()}}), "covered")
    assert world.tessr(clone, "setup", "converge").code == 0
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace(covering, ""))
    for path in files:
        write_lf(clone / path, BEFORE["two"])
    world.git(clone, "add", "-A")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    unread = [path for path, was in files.items() if was != "two"]
    assert (judged["errors"], judged["debt_grown"].get("unread")) == ([], unread), judged["debt_grown"]
    assert [(item["path"], item["before"], item["after"]) for item in judged["debt_grown"]["files"]] == [
        ("exclude/two.md", 0, 2), ("history/two.md", 0, 2)], judged["debt_grown"]
    said = notices(world.tessr(clone, "check", "--tree", "staged").err)
    assert [line for line in said if "could not be read" in line] == [UNKNOWN.format(path=path) for path in unread], said


def test_ac389_the_commit_that_mends_a_debt_file_says_that_its_growth_is_unknown(world, tmp_path):
    # refs: AC-389
    clone = growth_clone(world, tmp_path, "mended")
    broken = [[*OLD, "A \0 byte.\n"], ["<<<<<<< a\n", *OLD, "=======\n", "Two.\n", ">>>>>>> b\n"]]
    for lines in broken:
        journal(clone, lines)
        world.git(clone, "add", JOURNAL)
        refused = commit(world, clone, tmp_path, "broken")
        assert refused.returncode == 1 and "notice[debt]" not in refused.stdout + refused.stderr, refused.stderr
        assert commit(world, clone, tmp_path, "broken", "--no-verify").returncode == 0
        journal(clone, OLD)
        world.git(clone, "add", JOURNAL)
        grown = world.tessr(clone, "check", "--tree", "staged", "--json").json()["debt_grown"]
        assert (grown["files"], grown["unread"]) == ([], [JOURNAL]), grown
        mended = commit(world, clone, tmp_path, "mended")
        assert (mended.returncode, notices(mended.stderr)) == (0, [UNKNOWN.format(path=JOURNAL)]), mended.stderr


def test_ac389_a_later_commit_of_a_branch_that_moved_the_lists_tells_no_growth_of_a_text_it_leaves(world):
    # refs: AC-389
    """The 36 ways that a commit of its own, not landed, can move a file between the lists; after it, a commit that declares a
    second Registry, then one that edits a file that no list names, neither touching a debt file."""
    clone = world.clone(world.seeded_remote(configured(0), {
        "docs/notes/NOTE-1.md": NOTE_1, "docs/old/OLD-1.md": "# OLD-1 — First\n", "other.md": "Nothing cited.\n",
        **{path: "Two lines.\nNOTE-9 and NOTE-8.\n" for path in MOVES}}), "branch")
    assert world.tessr(clone, "setup", "converge").code == 0
    world.git(clone, "checkout", "-q", "-b", "topic")
    config = clone / ".tessera/registries.toml"
    write_lf(config, relisted(config.read_text("utf-8"), configured(1)))
    world.commit_all(clone, "the lists alone")
    write_lf(config, config.read_text("utf-8") + OTHER)
    world.git(clone, "add", "-A")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert "debt_grown" in judged, judged["errors"]
    assert [item["path"] for item in judged["debt_grown"]["files"]] == [] and judged["debt"], judged["debt_grown"]
    world.git(clone, "reset", "-q", "--hard")
    write_lf(clone / "other.md", "Still nothing cited.\n")
    world.git(clone, "add", "-A")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert judged["debt_grown"]["files"] == [] and judged["debt"], judged["debt_grown"]


OTHER = """
[registries.old]
prefix = "OLD"
title = "Old notes"
counter_start = 1

[registries.old.storage]
kind = "directory"
path = "docs/old"
"""
CITED = ("NOTE-9", "OLD-9", "NOTE-8")


@pytest.mark.parametrize("before, after", [(("NOTE", "OLD"), ("NOTE",)), (("NOTE",), ("NOTE", "OLD"))], ids=["removed", "added"])
def test_ac389_each_side_of_a_change_to_the_registries_is_judged_by_the_registries_it_declares(world, before, after):
    # refs: AC-389
    """A commit that removes a Registry, or adds one, over 64 debt files: each goes from one choice of three wrong citations to
    another. A citation is a finding only where its Registry is declared."""
    choices = [some for size in range(4) for some in combinations(CITED, size)]
    files = {f"old/{at:02}.md": pair for at, pair in enumerate(product(choices, choices))}

    def configured(prefixes: tuple[str, ...]) -> str:
        listed = ", ".join(f'"{path}"' for path in files)
        return REGISTRIES.replace(f'debt = ["{JOURNAL}"]', f"debt = [{listed}]") + (OTHER if "OLD" in prefixes else "")

    def written(cited: tuple[str, ...]) -> str:
        return "".join(f"See {name}.\n" for name in cited) or "Nothing cited.\n"

    remote = world.seeded_remote(configured(before), {
        "docs/notes/NOTE-1.md": NOTE_1, "docs/old/OLD-1.md": "# OLD-1 — First\n",
        **{path: written(was) for path, (was, _) in files.items()}})
    clone = world.clone(remote, "registries")
    assert world.tessr(clone, "setup", "converge").code == 0
    config, landed = clone / ".tessera/registries.toml", configured(before)
    text = config.read_text("utf-8")
    write_lf(config, text.replace(OTHER, "") if "OLD" in before else text + OTHER)
    assert ("[registries.old]" in config.read_text("utf-8")) == ("OLD" in after), landed
    for path, (_, now) in files.items():
        write_lf(clone / path, written(now))
    world.git(clone, "add", "-A")
    expected = []
    for path, (was, now) in files.items():
        was, found = ([name for name in cited if name.split("-")[0] in prefixes] for cited, prefixes in ((was, before), (now, after)))
        if new := [name for name in found if name not in was]:
            expected.append({"path": path, "line": now.index(new[0]) + 1, "added": len(new), "before": len(was),
                             "after": len(found)})
    judged = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert judged["debt_grown"]["files"] == expected


def test_ac389_a_local_merge_that_brings_findings_to_a_debt_file_says_so(world, tmp_path):
    # refs: AC-389
    clone = growth_clone(world, tmp_path, "merged")
    world.git(clone, "checkout", "-q", "-b", "side")
    journal(clone, OLD + ["Then NOTE-200.\n", "And NOTE-201.\n"])
    world.git(clone, "add", JOURNAL)
    assert commit(world, clone, tmp_path, "two more").returncode == 0
    world.git(clone, "checkout", "-q", "main")
    write_lf(clone / "other.md", "Still nothing cited.\n")
    world.git(clone, "add", "other.md")
    assert commit(world, clone, tmp_path, "beside it").returncode == 0
    merged = run_bounded(["git", "merge", "-q", "--no-edit", "side"], cwd=clone, env={**world.env, **shim(tmp_path)},
                         capture_output=True, encoding="utf-8")
    assert merged.returncode == 0 and world.git(clone, "rev-parse", "HEAD^2"), merged.stdout + merged.stderr
    assert notices(merged.stderr) == [GROWN.format(subject="this commit")], merged.stdout + merged.stderr


BASE_JUDGEMENTS_SHIM = APPEND + """import os
if os.environ.get("TESSR_TEST_DEBT_LOG"):
    from tessr.citations import check as _check
    _judge = _check._debt_judgement

    def _logged(git, index, cache, view, reach, tree, *rest, **options):
        _append(os.environ["TESSR_TEST_DEBT_LOG"], tree.label + "\\n")
        return _judge(git, index, cache, view, reach, tree, *rest, **options)

    _check._debt_judgement = _logged
"""


def judged_again(world, clone: Path, tmp_path: Path, *argv: str) -> tuple[dict, list[str]]:
    """`check <argv> --json` answered by a fresh engine whose every judgement of debt files beside the run's own
    (`_debt_judgement`) the shim logs by the label of the tree it judges: the answer's `debt_grown`, and the labels."""
    directory, log = tmp_path / "debt-shim", tmp_path / "debt-judgements.log"
    write_sitecustomize(directory, BASE_JUDGEMENTS_SHIM)
    log.unlink(missing_ok=True)
    world.tessr(clone, "system", "engine", "stop")
    env = {"PYTHONPATH": path_first(directory, str(SRC)), "TESSR_TEST_DEBT_LOG": str(log)}
    payload = world.tessr(clone, "check", *argv, "--json", env=env).json()
    world.tessr(clone, "system", "engine", "stop")
    return payload["debt_grown"], log.read_text("utf-8").splitlines() if log.exists() else []


def test_ac389_a_tree_that_changes_nothing_of_its_base_is_not_judged_at_the_base(world, tmp_path):
    clone = growth_clone(world, tmp_path, "unchanged")
    hooked = commit(world, clone, tmp_path, "empty", "--allow-empty")
    assert hooked.returncode == 0, hooked.stdout + hooked.stderr
    head = world.git(clone, "rev-parse", "HEAD").strip()
    parent = world.git(clone, "rev-parse", "HEAD^").strip()
    for argv, base in (((), head), (("--tree", "staged"), head), (("--tree", head), parent)):
        grown, judged = judged_again(world, clone, tmp_path, *argv)
        assert (grown, judged) == ({"base": base, "files": []}, []), \
            f"check {' '.join(argv)} on a tree equal to its base {base}: debt_grown {grown}, debt files judged " \
            f"again in the trees {judged}"
    write_lf(clone / "scratch.md", "An untracked file outside every storage, which no judgement reads: NOTE-300.\n")
    grown, judged = judged_again(world, clone, tmp_path)
    assert (grown, judged) == ({"base": head, "files": []}, []), \
        f"a working tree whose stamp counts no path differing from HEAD reads as HEAD: debt_grown {grown}, debt " \
        f"files judged again in the trees {judged}"
    write_lf(clone / "other.md", "Still nothing cited.\n")
    grown, judged = judged_again(world, clone, tmp_path)
    assert (grown, judged) == ({"base": head, "files": []}, ["base"]), \
        f"a working tree that changes other.md judges the debt file at its base once and finds no growth: " \
        f"debt_grown {grown}, debt files judged again in the trees {judged}"
