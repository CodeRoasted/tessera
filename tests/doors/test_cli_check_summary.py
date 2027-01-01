"""AC-410, AC-411 and AC-412: a text `tessr check` sums up its findings by code and by folder before its stamp, `--code`
and `--path` select which findings it prints while the verdict, the summary and the exit stay the whole judgement's,
and the filters are refused with `--json` or for a code `tessr` does not raise, before any judgement (ADR-32.2.10).

Every expected line is written out from the criteria, never computed by the rule under test. The fixture is the
criterion's: three `E-CITE-UNKNOWN` in `docs/a/x.md`, two `E-ENTRY-UNREGISTERED` for `docs/b/p.md` and
`docs/b/q.md`, one `E-CITE-UNKNOWN` in `README.md`. An unregistered file is an unfinished finding of the working tree,
which a commit refuses (ADR-8.2): the criteria's verdict of six findings is the committed tree's, so the fixture is
committed and judged at `--tree HEAD` (`JUDGED`)."""

from __future__ import annotations

import json
from pathlib import Path

from support.world import World, local_repo_with, write_lf
from tessr.doors import cli

REGISTRIES = """\
schema = 15

[project]
name = "summary"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/b"
"""
FIXTURE = {
    "docs/adr/first.md": "# First\n\nBody.\n",
    "docs/a/x.md": "# X\n\nSee ADR-7.\n\nSee ADR-8.\n\nSee ADR-9.\n",
    "README.md": "# Readme\n\nSee ADR-6.\n",
}
UNREGISTERED = {"docs/b/p.md": "# P\n\nBody.\n", "docs/b/q.md": "# Q\n\nBody.\n"}
"""The two files the notes registry holds unnumbered, committed once its ledger exists, on a branch: the default branch tells
such a file, and refuses none (ADR-8.2)."""
JUDGED = ("--tree", "HEAD")
"""The tree the criteria's six findings are judged in: the commit that holds the fixture."""
SUMMARY = ["by code:", "  4  E-CITE-UNKNOWN", "  2  E-ENTRY-UNREGISTERED",
           "by folder:", "  3  docs/a", "  2  docs/b", "  1  ."]
"""AC-410's summary of the fixture, as the criterion writes it."""


def summary_repo(world: World) -> Path:
    """AC-410's fixture: its findings in the working tree, the notes registry's two files never numbered."""
    repo = local_repo_with(world, FIXTURE, registries=REGISTRIES, adopt=("docs/adr",))
    world.git(repo, "checkout", "-q", "-b", "work")
    (repo / "docs/b").mkdir(exist_ok=True)
    for rel, text in UNREGISTERED.items():
        write_lf(repo / rel, text)
    world.commit_all(repo, "two notes, never numbered")
    return repo


def finding_lines(stderr: str) -> list[str]:
    return [line for line in stderr.splitlines() if line.startswith("tessr: error[")]


def stamp_index(lines: list[str]) -> int:
    return next(index for index, line in enumerate(lines) if line.startswith("stamp: "))


def test_ac410_summary_by_code_and_by_folder_before_the_stamp(world: World) -> None:
    """AC-410: the verdict, then the notices, then `by code:` and `by folder:`, then the stamp; each finding on
    standard error in its error shape, in `check`'s order, and no line of the summary there."""
    repo = summary_repo(world)
    checked = world.tessr(repo, "check", "--color=never", *JUDGED)
    lines = checked.out.splitlines()
    assert checked.code == 1, f"exit {checked.code}\nstdout:\n{checked.out}\nstderr:\n{checked.err}"
    assert lines[0] == "6 findings in 4 files", f"verdict {lines[0]!r}\nstdout:\n{checked.out}"
    at = stamp_index(lines)
    assert lines[at - len(SUMMARY):at] == SUMMARY, f"expected the summary just before the stamp\n{checked.out}"
    found = finding_lines(checked.err)
    assert len(found) == 6, f"expected 6 findings on standard error, found {len(found)}\n{checked.err}"
    assert [line.split("]", 1)[0] for line in found].count("tessr: error[E-CITE-UNKNOWN") == 4, checked.err
    assert not set(SUMMARY) & set(checked.err.splitlines()), f"a summary line on standard error\n{checked.err}"
    plain = world.tessr(repo, "check", "--json", *JUDGED)
    payload = json.loads(plain.out)
    assert [error["code"] for error in payload["errors"]] == [line[len("tessr: error["):].split("]", 1)[0]
                                                              for line in found], \
        f"standard error's order is not check's\n{checked.err}\n{plain.out}"


def test_ac410_no_summary_for_one_finding_and_json_unchanged(world: World) -> None:
    """AC-410: one finding prints no summary; `--json` holds no summary and no `paths`."""
    repo = local_repo_with(world, {"docs/adr/first.md": "# First\n\nBody.\n", "README.md": "# R\n\nSee ADR-6.\n"},
                           registries=REGISTRIES.split("[registries.notes]")[0], adopt=("docs/adr",))
    checked = world.tessr(repo, "check", "--color=never")
    assert checked.code == 1 and checked.out.splitlines()[0] == "1 finding in 1 file", checked.out
    assert "by code:" not in checked.out and "by folder:" not in checked.out, checked.out
    payload = json.loads(world.tessr(repo, "check", "--json").out)
    assert "paths" not in payload and "summary" not in payload, sorted(payload)


def test_ac410_folders_past_ten_are_counted_on_one_line(world: World) -> None:
    """AC-410: findings in twelve folders print ten folder lines, then `  and 2 more folders, <n> findings`; counts
    right-aligned to the widest count of their block; ties ordered by path."""
    files = {"docs/adr/first.md": "# First\n\nBody.\n"}
    for folder in range(1, 13):
        cited = "".join(f"See ADR-{100 + folder * 20 + at}.\n\n" for at in range(10 if folder == 1 else 1))
        files[f"f{folder:02}/doc.md"] = f"# F{folder}\n\n{cited}"
    repo = local_repo_with(world, files, registries=REGISTRIES.split("[registries.notes]")[0], adopt=("docs/adr",))
    checked = world.tessr(repo, "check", "--color=never")
    lines = checked.out.splitlines()
    at = lines.index("by folder:")
    assert lines[at + 1:at + 13] == ["  10  f01", *(f"   1  f{folder:02}" for folder in range(2, 11)),
                                     "  and 2 more folders, 2 findings", lines[stamp_index(lines)]], checked.out
    assert lines[lines.index("by code:") + 1] == "  21  E-CITE-UNKNOWN", checked.out


def test_ac410_a_finding_in_no_file_is_counted_under_no_file() -> None:
    """AC-410: a finding located in no file of the judged tree, whose `paths` item is null, is counted under `(no
    file)`, sorted with the folders by count, then by its words; ties among folders are ordered by path."""
    errors = [{"code": "E-CHECK-LEDGER"}, {"code": "E-CHECK-LEDGER"}, {"code": "E-CITE-UNKNOWN"},
              {"code": "E-CITE-UNKNOWN"}, {"code": "E-CITE-UNKNOWN"}]
    payload = {"errors": errors, "paths": [None, None, "b/x.md", "a/y.md", "z.md"]}
    assert cli._findings_summary(payload) == ["by code:", "  3  E-CITE-UNKNOWN", "  2  E-CHECK-LEDGER",
                                              "by folder:", "  2  (no file)", "  1  .", "  1  a", "  1  b"], \
        cli._findings_summary(payload)


def test_ac411_code_selects_the_printed_findings_and_keeps_the_verdict(world: World) -> None:
    """AC-411: `--code E-CITE-UNKNOWN` prints the four `E-CITE-UNKNOWN` findings and no other, the verdict `6 findings
    in 4 files, 4 shown`, the summary of all six, and exits 1."""
    repo = summary_repo(world)
    checked = world.tessr(repo, "check", "--color=never", *JUDGED, "--code", "E-CITE-UNKNOWN")
    found = finding_lines(checked.err)
    assert checked.code == 1, f"exit {checked.code}\n{checked.out}\n{checked.err}"
    assert len(found) == 4 and all(line.startswith("tessr: error[E-CITE-UNKNOWN]") for line in found), checked.err
    lines = checked.out.splitlines()
    assert lines[0] == "6 findings in 4 files, 4 shown", checked.out
    assert lines[stamp_index(lines) - len(SUMMARY):stamp_index(lines)] == SUMMARY, checked.out


def test_ac411_path_selects_a_folder_and_both_filters_and(world: World) -> None:
    """AC-411: `--path docs/b` prints the two findings there, `, 2 shown`; `--code E-CITE-* --path docs/b` prints
    none, `, 0 shown`; two codes and two folders print the five findings of those folders; each exits 1."""
    repo = summary_repo(world)
    cases = ((("--path", "docs/b"), 2, "E-ENTRY-UNREGISTERED"),
             (("--code", "E-CITE-*", "--path", "docs/b"), 0, None),
             (("--code", "E-CITE-UNKNOWN", "--code", "E-ENTRY-UNREGISTERED", "--path", "docs/a", "--path", "docs/b"),
              5, None))
    for argv, shown, only in cases:
        checked = world.tessr(repo, "check", "--color=never", *JUDGED, *argv)
        found = finding_lines(checked.err)
        assert checked.code == 1, f"{argv}: exit {checked.code}\n{checked.out}\n{checked.err}"
        assert checked.out.splitlines()[0] == f"6 findings in 4 files, {shown} shown", f"{argv}\n{checked.out}"
        assert len(found) == shown, f"{argv}: {len(found)} findings printed\n{checked.err}"
        assert only is None or all(f"[{only}]" in line for line in found), f"{argv}\n{checked.err}"


def test_ac411_path_reads_as_other_path_operands(world: World) -> None:
    """AC-411: `--path docs/a/x.md` selects that file's findings; `--path docs` given from `docs/a` is read as the
    folder `docs/a/docs`, which holds none."""
    repo = summary_repo(world)
    of_file = world.tessr(repo, "check", "--color=never", *JUDGED, "--path", "docs/a/x.md")
    assert of_file.out.splitlines()[0] == "6 findings in 4 files, 3 shown", of_file.out
    assert len(finding_lines(of_file.err)) == 3, of_file.err
    nested = world.tessr(repo / "docs" / "a", "check", "--color=never", *JUDGED, "--path", "docs")
    assert nested.out.splitlines()[0] == "6 findings in 4 files, 0 shown", nested.out
    assert finding_lines(nested.err) == [], nested.err


def test_ac411_no_finding_with_a_filter_passes(world: World) -> None:
    """AC-411: on a tree with no finding, `tessr check --code E-CITE-UNKNOWN` prints `✓ 0 findings` and exits 0."""
    repo = local_repo_with(world, {"docs/adr/first.md": "# First\n\nBody.\n"},
                           registries=REGISTRIES.split("[registries.notes]")[0], adopt=("docs/adr",))
    checked = world.tessr(repo, "check", "--color=never", "--code", "E-CITE-UNKNOWN")
    assert checked.code == 0 and checked.out.splitlines()[0] == "✓ 0 findings", f"{checked.out}\n{checked.err}"


def test_ac412_filters_with_json_and_an_unknown_code_are_refused_before_any_judgement(world: World) -> None:
    """AC-412: `--json --code E-CITE-UNKNOWN` and `--json --path docs` exit 1 with `E-CLI-USAGE` and the `next:`
    `tessr check --json`; `--code E-CITE-UNKNWN` exits 1 naming `E-CITE-UNKNOWN`; neither starts an engine."""
    repo = local_repo_with(world, {"docs/adr/first.md": "# First\n\nBody.\n"},
                           registries=REGISTRIES.split("[registries.notes]")[0], adopt=("docs/adr",))
    world.tessr(repo, "system", "engine", "stop")
    engine = repo / ".git" / "tessera" / "engine.json"
    for argv in (("--json", "--code", "E-CITE-UNKNOWN"), ("--json", "--path", "docs")):
        refused = world.tessr(repo, "check", *argv)
        payload = json.loads(refused.out)
        assert refused.code == 1 and payload["error"]["code"] == "E-CLI-USAGE", f"{argv}\n{refused.out}"
        assert payload["error"]["next"] == "tessr check --json", f"{argv}\n{refused.out}"
    unknown = world.tessr(repo, "check", "--code", "E-CITE-UNKNWN")
    assert unknown.code == 1 and "tessr: error[E-CLI-USAGE]" in unknown.err, unknown.err
    assert "E-CITE-UNKNOWN" in unknown.err.splitlines()[0], unknown.err
    assert not engine.exists(), f"an engine started: {sorted(path.name for path in engine.parent.iterdir())}"


def test_ac410_codes_of_equal_count_are_ordered_by_code() -> None:
    """AC-410: ties among codes are ordered by code, ties among folders by path."""
    errors = [{"code": code} for code in ("E-LINK-TARGET", "E-CITE-UNKNOWN", "E-LINK-TARGET", "E-CITE-UNKNOWN")]
    payload = {"errors": errors, "paths": ["z/a.md", "b/a.md", "z/b.md", "b/b.md"]}
    assert cli._findings_summary(payload) == ["by code:", "  2  E-CITE-UNKNOWN", "  2  E-LINK-TARGET",
                                              "by folder:", "  2  b", "  2  z"], cli._findings_summary(payload)


def test_ac411_a_path_selects_its_folder_and_never_a_sibling_sharing_its_prefix() -> None:
    """AC-411: `--path docs/a` selects `docs/a/x.md` and `docs/a` itself, never `docs/ab/x.md`; a finding in no file
    is never selected by a path; the root, given as `.`, selects every located finding."""
    selection = cli._Selection(frozenset(), ("docs/a",))
    assert [selection.selects("E-CITE-UNKNOWN", path) for path in ("docs/a/x.md", "docs/a", "docs/ab/x.md", None)] \
        == [True, True, False, False]
    root = cli._Selection(frozenset(), ("",))
    assert root.selects("E-CITE-UNKNOWN", "README.md") and not root.selects("E-CITE-UNKNOWN", None)
