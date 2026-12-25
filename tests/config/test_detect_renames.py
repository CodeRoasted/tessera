"""`detect` proposes the renames a proposed template needs (UGD-2), and a convergence's plan lists what a
ledger creation adopts; AC-213, the lines run as
printed and what could be false is withheld."""

from __future__ import annotations

import shlex
from pathlib import Path

from support.world import EXAMPLE_REGISTRIES, run_bounded, write_lf

TITLED = EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"\n')
CREATED = {"docs/dec/DEC-1-one.md": "# One\n", "docs/dec/DEC-2-two.md": "# Two\n", "docs/dec/DEC-6-six.md": "# Six\n"}
STAGED = {
    "docs/dec/DEC-05-cache-policy.md": "# Cache policy\n",
    "docs/dec/0009-wire-format.md": "# Wire format\n",
    "docs/dec/DEC-7.md": "# Replay order\n",
    "docs/dec/DEC-8.md": "no heading here\n",
    "docs/dec/DEC-06-again.md": "# Again\n",
    "docs/dec/DEC-0-zero.md": "# Zero\n",
    "docs/dec/spec-2-wire-format.md": "# Spec two\n",
    "docs/dec/DEC-010-it's here.md": "# Ten\n",
}
STAGED_NEW = {"tracked": True, "mkdir": None}
RENAMES = [
    {"from": "docs/dec/0009-wire-format.md", "to": "docs/dec/DEC-9-wire-format.md", "number": 9, **STAGED_NEW},
    {"from": "docs/dec/DEC-010-it's here.md", "to": "docs/dec/DEC-10-it's here.md", "number": 10, **STAGED_NEW},
    {"from": "docs/dec/DEC-05-cache-policy.md", "to": "docs/dec/DEC-5-cache-policy.md", "number": 5, **STAGED_NEW},
    {"from": "docs/dec/DEC-7.md", "to": "docs/dec/DEC-7-replay-order.md", "number": 7, **STAGED_NEW},
]
WITHHELD = [
    {"path": "docs/dec/DEC-06-again.md", "number": 6, "reason": "duplicate"},
    {"path": "docs/dec/DEC-6-six.md", "number": 6, "reason": "duplicate"},
    {"path": "docs/dec/DEC-8.md", "number": 8, "reason": "no-title"},
]
LINES = [
    "  rename: git mv -- docs/dec/0009-wire-format.md docs/dec/DEC-9-wire-format.md",
    "  rename: git mv -- 'docs/dec/DEC-010-it'\\''s here.md' 'docs/dec/DEC-10-it'\\''s here.md'",
    "  rename: git mv -- docs/dec/DEC-05-cache-policy.md docs/dec/DEC-5-cache-policy.md",
    "  rename: docs/dec/DEC-06-again.md: states 6; duplicate",
    "  rename: docs/dec/DEC-6-six.md: states 6; duplicate",
    "  rename: git mv -- docs/dec/DEC-7.md docs/dec/DEC-7-replay-order.md",
    "  rename: docs/dec/DEC-8.md: states 8; no-title",
]
CREATION = [{"id": "DEC-1", "path": "docs/dec/DEC-1-one.md"},
            {"id": "DEC-2", "path": "docs/dec/DEC-2-two.md"},
            {"id": "DEC-6", "path": "docs/dec/DEC-6-six.md"}]


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def snapshot(world, repo: Path) -> dict[str, object]:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def dec_report(payload: dict) -> dict:
    return next(item for item in payload["registries"] if item["registry"] == "dec")


def rename_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("  rename: ")]


def staged_repo(world, name: str, committed: dict[str, str], staged: dict[str, str], registries: str = TITLED) -> Path:
    """`committed` on the default branch, `staged` in the index only: a name the declared template refuses, on the
    default branch, would refuse the ledger's creation."""
    repo = world.repo(name)
    world.write_config(repo, registries, remote="")
    write(repo, committed)
    world.commit_all(repo, "configuration and documents")
    write(repo, staged)
    world.git(repo, "add", "--", *staged)
    return repo


def test_detect_proposes_renames_and_converge_lists_the_creation(world):
    repo = staged_repo(world, "renames", CREATED, STAGED)
    untouched = snapshot(world, repo)
    plan = world.tessr(repo, "setup", "detect", "dec", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    report = dec_report(plan.json())
    assert report["template"] == "{PREFIX}-{n}-{title}.md", report
    added = [line for line in plan.json()["diff"].splitlines() if line.startswith("+") and not line.startswith("+++")]
    assert added == ['+exclude = ["DEC-0-zero.md"]'], f"a name that states 0 is excluded (ADR-4.2)\n{plan.json()['diff']}"
    assert (report["renames"], report["withheld"]) == (RENAMES, WITHHELD), (
        f"renames\n  actual   {report['renames']}\n  expected {RENAMES}\n"
        f"withheld\n  actual   {report['withheld']}\n  expected {WITHHELD}")
    human = world.tessr(repo, "setup", "detect", "dec", "--plan", "--verbose")
    assert human.code == 0 and rename_lines(human.out) == LINES, "\n".join(
        ["actual:", *rename_lines(human.out), "expected:", *LINES])
    coverage_end = max(index for index, line in enumerate(human.out.splitlines()) if line.startswith("  docs/dec/"))
    assert human.out.splitlines()[coverage_end + 1:coverage_end + 3] == [
        "  to give such a document an id, rename it to a number no file states before you declare", LINES[0]], \
        "the rename lines follow the registry's coverage, whose last line is said of DEC-0-zero.md (ADR-4.2)"
    applied = world.tessr(repo, "setup", "detect", "dec", "--json")
    assert applied.code == 0 and dec_report(applied.json())["renames"] == RENAMES, applied.out
    applied_state = snapshot(world, repo)
    written = applied_state["files"][".tessera/registries.toml"]
    assert written == untouched["files"][".tessera/registries.toml"].replace(
        b'file_name = "{PREFIX}-{n}-{title}.md"\n', b'file_name = "{PREFIX}-{n}-{title}.md"\nexclude = ["DEC-0-zero.md"]\n',
        1), "the apply writes the exclusion of the name that states 0 (ADR-4.2), and nothing else"
    (repo / ".tessera/registries.toml").write_bytes(untouched["files"][".tessera/registries.toml"])
    assert snapshot(world, repo) == untouched, "neither --plan nor --apply may move a file"

    plan = world.tessr(repo, "setup", "converge", "--plan", "--json")
    assert plan.code == 0, plan.out
    created = next(action for action in plan.json()["actions"] if (action["action"], action["registry"]) == ("init-ledger", "dec"))
    assert [{name: row[name] for name in ("id", "path")} for row in created["adopted"]] == CREATION, created
    skipped = "DEC-3 to DEC-5: tessr mint never grants them; a file that states one is still adopted at it"
    human_plan = world.tessr(repo, "setup", "converge", "--plan")
    listed = human_plan.out.splitlines()
    assert "would adopt 3 in dec" in listed, human_plan.out
    assert f"would skip {skipped}" in listed, f"the creation skips DEC-3 to DEC-5 (ADR-5.2)\n{human_plan.out}"
    assert snapshot(world, repo) == untouched, "setup converge --plan wrote"
    applied = world.tessr(repo, "setup", "converge")
    assert applied.code == 0 and {"adopted 3 in dec", f"skipped {skipped}"} <= set(applied.out.splitlines()), \
        applied.out + applied.err
    rows = [tuple(line.split("\t")[:3]) for line in world.ledger_file(repo, "refs/tessera/alloc/dec",
                                                                       "entries").splitlines()]
    assert rows == [("1", "active", "DEC-1-one.md"), ("2", "active", "DEC-2-two.md"), ("6", "active", "DEC-6-six.md")]
    known = world.tessr(repo, "adopt", "docs/dec/DEC-1-one.md", "--json")
    assert (known.code, known.error()["code"]) == (1, "E-ADOPT-KNOWN"), (
        f"once the ledger exists, the file is known\n{known.out}")

    for line in LINES:
        if line.startswith("  rename: git mv -- "):
            argv = shlex.split(line[len("  rename: "):])
            world.git(repo, *argv[1:])
    again = world.tessr(repo, "setup", "detect", "dec", "--plan", "--json")
    assert again.code == 0, again.out
    assert (dec_report(again.json())["renames"], dec_report(again.json())["withheld"]) == ([], WITHHELD), again.out


WIP_PATH = 'path = "docs/wip"\n'
SPLIT = TITLED.replace(WIP_PATH, 'path = "docs/wip"\nfile_name = "{PREFIX}-{n}/{title}.md"\n')


def test_detect_withholds_a_taken_number_and_an_unusable_target(world):
    repo = world.repo("withheld")
    world.write_config(repo, SPLIT, remote="")
    write(repo, {"docs/dec/DEC-1-one.md": "# One\n", "docs/dec/DEC-2-two.md": "# Two\n",
                 "docs/dec/DEC-3-three.md": "# Three\n", "docs/dec/notes.md": "# Notes\n",
                 "docs/dec/Dec-5-y.md": "# Mixed case, which states no number\n",
                 "docs/wip/WIP-1/a.md": "# A\n", "docs/wip/WIP-2/b.md": "# B\n"})
    world.commit_all(repo, "configuration and documents")
    assert world.tessr(repo, "setup", "converge").code == 0
    adopted = world.tessr(repo, "adopt", "docs/dec/notes.md", "--json")
    assert adopted.code == 0 and adopted.json()["registries"][0]["adopted"][-1]["id"] == "DEC-4", adopted.out
    staged = {"docs/dec/DEC-04-four.md": "# Four\n", "docs/dec/DEC-05-y.md": "# Y\n", "docs/dec/DEC-06-z.md": "# Z\n",
              "docs/wip/WIP-3.md": "# Con\n", "docs/wip/WIP-4.md": "# " + "x" * 300 + "\n"}
    write(repo, staged)
    world.git(repo, "add", "--", *staged)
    (repo / "docs/dec/DEC-6-z.md").mkdir()
    plan = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    reports = {item["registry"]: item for item in plan.json()["registries"]}
    expected = {
        "dec": [{"path": "docs/dec/DEC-04-four.md", "number": 4, "reason": "taken"},
                {"path": "docs/dec/DEC-05-y.md", "number": 5, "reason": "target"},
                {"path": "docs/dec/DEC-06-z.md", "number": 6, "reason": "target"}],
        "wip": [{"path": "docs/wip/WIP-3.md", "number": 3, "reason": "target"}],
    }
    cut = [{"from": "docs/wip/WIP-4.md", "mkdir": "docs/wip/WIP-4", "number": 4,
            "to": "docs/wip/WIP-4/" + "x" * 60 + ".md", "tracked": True}]
    for key, withheld in expected.items():
        assert reports[key]["template"] == reports[key]["declared"], reports[key]
        renames = cut if key == "wip" else []
        assert (reports[key]["renames"], reports[key]["withheld"]) == (renames, withheld), (
            f"{key}\n  actual   {reports[key]['renames']} {reports[key]['withheld']}\n  expected {renames} {withheld}")


def test_detect_withholds_a_target_whose_file_name_is_over_255_bytes(world):
    """A heading's title is cut to 60 characters in the name `detect` proposes (ADR-4.2), so only the template's own
    literal can still push a file name past 255 bytes: here 200 characters of it, a 60-character title and the rest."""
    # Git for Windows stages a path past 260 characters only with core.longpaths, as this world's repositories write.
    world.git(world.root, "config", "--global", "core.longpaths", "true")
    repo = world.repo("oversized")
    world.write_config(repo, TITLED.replace(WIP_PATH, WIP_PATH + 'file_name = "{PREFIX}-{n}/' + "p" * 200
                                            + '-{title}.md"\n'), remote="")
    held = "p" * 200
    write(repo, {f"docs/wip/WIP-1/{held}-a.md": "# A\n", f"docs/wip/WIP-2/{held}-b.md": "# B\n"})
    world.commit_all(repo, "configuration and documents")
    assert world.tessr(repo, "setup", "converge").code == 0
    write(repo, {"docs/wip/WIP-3.md": "# " + "x" * 300 + "\n"})
    world.git(repo, "add", "--", "docs/wip/WIP-3.md")
    plan = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    report = next(item for item in plan.json()["registries"] if item["registry"] == "wip")
    assert (report["renames"], report["withheld"]) == (
        [], [{"path": "docs/wip/WIP-3.md", "number": 3, "reason": "target"}]), report


LEDGERED_REGISTRIES = """\
schema = 15

[project]
name = "renames"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{PREFIX}-{n}-{title}.md"

[registries.run]
prefix = "RUN"
title = "Runs"
counter_start = 1

[registries.run.storage]
kind = "directory"
path = "docs/run"
file_name = "{PREFIX}-{n}/README.md"
"""
BOUND = {"docs/dec/DEC-1-intro.md": "# Intro\n", "docs/dec/DEC-2-scope.md": "# Scope\n",
         "docs/run/RUN-1/README.md": "# First run\n"}
DEC_STAGED = {"docs/dec/DEC-3.md": "# DEC-3: Cache policy\n"}
UNTRACKED = {"docs/dec/DEC-4.md": "# DEC-4 — Retry budget\n", "docs/dec/DEC-5.md": "# DEC-5 —\n",
             "docs/dec/DEC-006.md": "# Wire format\n", "docs/dec/2026-01-standup.md": "# Standup\n",
             "docs/run/RUN-2.md": "# Nightly\n"}
RUNNABLE = {
    "dec": ([{"from": "docs/dec/DEC-006.md", "to": "docs/dec/DEC-6-wire-format.md", "number": 6, "tracked": False,
              "mkdir": None},
             {"from": "docs/dec/DEC-3.md", "to": "docs/dec/DEC-3-cache-policy.md", "number": 3, "tracked": True,
              "mkdir": None},
             {"from": "docs/dec/DEC-4.md", "to": "docs/dec/DEC-4-retry-budget.md", "number": 4, "tracked": False,
              "mkdir": None}],
            [{"path": "docs/dec/DEC-5.md", "number": 5, "reason": "no-title"}]),
    "run": ([{"from": "docs/run/RUN-2.md", "to": "docs/run/RUN-2/README.md", "number": 2, "tracked": False,
              "mkdir": "docs/run/RUN-2"}], []),
}
RUNNABLE_LINES = [
    "  rename: mv -n -- docs/dec/DEC-006.md docs/dec/DEC-6-wire-format.md",
    "  rename: git mv -- docs/dec/DEC-3.md docs/dec/DEC-3-cache-policy.md",
    "  rename: mv -n -- docs/dec/DEC-4.md docs/dec/DEC-4-retry-budget.md",
    "  rename: docs/dec/DEC-5.md: states 5; no-title",
    "  rename: mkdir -p -- docs/run/RUN-2 && mv -n -- docs/run/RUN-2.md docs/run/RUN-2/README.md",
]
STILL_WITHHELD = [RUNNABLE_LINES[3]]
DATED_COVERAGE = "  docs/dec/2026-01-standup.md\tnot numbered (a date)"
"""A dated name states no number (ADR-4.2): its coverage says so, and it gets no rename line, withheld or not."""
SHALLOW_LINES = [
    "  rename: docs/dec/DEC-006.md: states 6; shallow",
    "  rename: docs/dec/DEC-12.md: states 12; shallow",
    "  rename: docs/dec/DEC-3.md: states 3; shallow",
    "  rename: docs/dec/DEC-4.md: states 4; shallow",
    "  rename: docs/dec/DEC-5.md: states 5; shallow",
    "  next: git fetch --unshallow",
    RUNNABLE_LINES[4],
]


def ledgered_remote(world) -> tuple[Path, Path]:
    """AC-213's default branch: `dec` and `run` declared, their ledgers created by a full clone's convergence, which
    records DEC-1, DEC-2 and RUN-1 at their paths."""
    remote = world.seeded_remote(LEDGERED_REGISTRIES, BOUND)
    full = world.clone(remote, "full")
    converged = world.tessr(full, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    return remote, full


def draft(world, repo: Path) -> None:
    """AC-213's working tree: DEC-3.md staged, the five other drafts untracked."""
    write(repo, {**DEC_STAGED, **UNTRACKED})
    world.git(repo, "add", "--", *DEC_STAGED)


def plan_reports(world, repo: Path) -> dict[str, tuple[list, list]]:
    plan = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    payload = plan.json()
    assert payload["diff"] == "", f"both declared templates are kept\n{payload['diff']}"
    return {report["registry"]: (report["renames"], report["withheld"]) for report in payload["registries"]}


def test_ac213_rename_lines_run_as_printed(world):
    _, repo = ledgered_remote(world)
    draft(world, repo)
    untouched = snapshot(world, repo)
    reports = plan_reports(world, repo)
    assert reports == RUNNABLE, f"actual\n  {reports}\nexpected\n  {RUNNABLE}"
    human = world.tessr(repo, "setup", "detect", "--plan", "--verbose")
    assert human.code == 0 and rename_lines(human.out) == RUNNABLE_LINES, "\n".join(
        ["actual:", *rename_lines(human.out), "expected:", *RUNNABLE_LINES])
    assert DATED_COVERAGE in human.out.splitlines(), f"expected {DATED_COVERAGE!r} in\n{human.out}"
    assert snapshot(world, repo) == untouched, "detect --plan wrote"
    for line in RUNNABLE_LINES:
        if ": states " in line:
            continue
        command = line[len("  rename: "):]
        ran = run_bounded(["sh", "-c", command], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
        assert ran.returncode == 0, f"{command!r} exited {ran.returncode}: {ran.stderr}"
    again = world.tessr(repo, "setup", "detect", "--plan", "--verbose")
    assert again.code == 0 and rename_lines(again.out) == STILL_WITHHELD, "\n".join(
        ["actual:", *rename_lines(again.out), "expected:", *STILL_WITHHELD])


def test_ac213_a_rename_line_of_an_untracked_document_replaces_no_file_come_since(world):
    # refs: AC-213, ADR-26.2.24.2
    _, repo = ledgered_remote(world)
    draft(world, repo)
    lines = [line.removeprefix("  rename: ") for line in rename_lines(
        world.tessr(repo, "setup", "detect", "--plan", "--verbose").out) if " mv -n " in line]
    assert len(lines) == 3, lines
    (repo / ".git/info/exclude").write_text("docs/dec/DEC-4-retry-budget.md\n", encoding="utf-8")
    kept = {"docs/dec/DEC-4-retry-budget.md": "# Mine, ignored\n", "docs/run/RUN-2/README.md": "# Mine, untracked\n",
            "docs/dec/DEC-6-wire-format.md": "# Mine too\n"}
    write(repo, kept)
    before = snapshot(world, repo)
    for line in lines:
        run_bounded(["sh", "-c", line], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert snapshot(world, repo) == before, "a rename has replaced a file, or lost its own"


def test_ac213_a_shallow_clone_withholds_every_file_in_scope(world):
    remote, full = ledgered_remote(world)
    world.git(full, "mv", "docs/dec/DEC-2-scope.md", "docs/dec/DEC-12.md")
    world.commit_all(full, "a move the ledger has not recorded")
    world.git(full, "push", "-q", "origin", "main")
    draft(world, full)
    assert plan_reports(world, full) == RUNNABLE, "in the full clone the row follows DEC-12.md, which gets no line"
    full_lines = world.tessr(full, "setup", "detect", "--plan", "--verbose")
    assert full_lines.code == 0 and rename_lines(full_lines.out) == RUNNABLE_LINES, full_lines.out

    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    converged = world.tessr(shallow, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    draft(world, shallow)
    reports = plan_reports(world, shallow)
    numbers = {"docs/dec/DEC-006.md": 6, "docs/dec/DEC-12.md": 12,
               "docs/dec/DEC-3.md": 3, "docs/dec/DEC-4.md": 4, "docs/dec/DEC-5.md": 5}
    expected = {"dec": ([], [{"path": path, "number": number, "reason": "shallow"} for path, number in numbers.items()]),
                "run": RUNNABLE["run"]}
    assert reports == expected, f"actual\n  {reports}\nexpected\n  {expected}"
    human = world.tessr(shallow, "setup", "detect", "--plan", "--verbose")
    lines = [line for line in human.out.splitlines() if line.startswith(("  rename: ", "  next: git"))]
    assert human.code == 0 and lines == SHALLOW_LINES, "\n".join(["actual:", *lines, "expected:", *SHALLOW_LINES])
