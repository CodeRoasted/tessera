"""AC-389 (ADR-8.2): a commit that adds findings to a debt file passes and says so, `notice[debt]`, counting the findings
it adds by identity against its base, never a stored count; `--json` carries `debt_grown`. A judged tree that changes no
path of its base adds none, and the base is not judged again."""

from __future__ import annotations

from pathlib import Path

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
    assert payload["debt_grown"] == {"base": head, "files": [{"path": JOURNAL, "added": 2, "before": 14, "after": 16}]}
    hooked = commit(world, clone, tmp_path, "two more")
    assert (hooked.returncode, hooked.stderr) == (0, GROWN.format(subject="this commit") + "\n"), \
        hooked.stdout + hooked.stderr
    sha = world.git(clone, "rev-parse", "HEAD").strip()
    revision = world.tessr(clone, "check", "--tree", sha)
    assert notices(revision.err) == [GROWN.format(subject=f"commit {sha[:12]}")], revision.err
    remove_tree(index_root(clone))
    assert world.tessr(clone, "check", "--tree", sha, "--json").json()["debt_grown"] == \
        {"base": head, "files": [{"path": JOURNAL, "added": 2, "before": 14, "after": 16}]}, \
        "the counts are the same with the Derived index deleted"


def test_ac389_a_commit_trading_a_paid_finding_for_a_new_one_says_so(world, tmp_path):
    clone = growth_clone(world, tmp_path, "traded")
    journal(clone, OLD[1:] + ["Then NOTE-200.\n"])
    world.git(clone, "add", JOURNAL)
    staged = world.tessr(clone, "check", "--tree", "staged")
    assert notices(staged.err) == ["tessr: notice[debt]: this commit adds 1 finding to the debt of "
                                   "technical_docs/journal.md (14 → 14)"], staged.err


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


BASE_JUDGEMENTS_SHIM = """import os
if os.environ.get("TESSR_TEST_DEBT_LOG"):
    from tessr.citations import check as _check
    _judge = _check._debt_judgement

    def _logged(git, index, cache, view, reach, tree, *rest, **options):
        with open(os.environ["TESSR_TEST_DEBT_LOG"], "a", encoding="utf-8") as log:
            log.write(tree.label + "\\n")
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
