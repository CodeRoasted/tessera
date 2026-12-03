"""`tessr explain` run as a user runs it (ADR-32.2.7): it reads the package alone, so it prints the same bytes inside
and outside a repository, at any width and locale, and starts no engine (AC-403); a code prints its exit, its meaning
and its page whatever its case (AC-405); a word nothing defines is refused `E-EXPLAIN-UNKNOWN` on standard error
(AC-406); and `tessr brief` of an error code hands it over to `tessr explain` (AC-419)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from support.brief import brief_repo
from support.world import World, run_bounded
from tessr.doors.manual import code_text
from tessr.foundation.errors import CATALOG

SETTINGS = ({}, {"COLUMNS": "40"}, {"COLUMNS": "200"}, {"LC_ALL": "C"}, {"LC_ALL": "C.UTF-8"})
"""The widths and locales AC-403 names: none changes a byte."""


def run(world: World, cwd: Path, *argv: str, env: dict[str, str] | None = None) -> tuple[int, bytes, bytes]:
    proc = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=cwd, env={**world.env, **(env or {})},
                       capture_output=True, stdin=subprocess.DEVNULL)
    return proc.returncode, proc.stdout, proc.stderr


def engine_files(repo: Path) -> list[str]:
    runtime = repo / ".git/tessera"
    return sorted(path.name for path in runtime.iterdir()) if runtime.is_dir() else []


@pytest.mark.parametrize("argv", [("explain",), ("explain", "E-CITE-IDENTITY"), ("explain", "-h")])
def test_ac403_explain_reads_the_package_alone(world: World, tmp_path: Path, argv: tuple[str, ...]) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    repo = world.repo("clone")
    before = engine_files(repo)
    first = run(world, outside, *argv)
    assert first[0] == 0 and first[2] == b"", first
    for env in SETTINGS:
        for cwd in (outside, repo):
            assert run(world, cwd, *argv, env=env) == first, (argv, env, cwd)
    assert engine_files(repo) == before, "an engine was started, or its files written"


@pytest.mark.parametrize("code", ["E-CITE-IDENTITY", "E-CITE-HISTORY", "E-EXPLAIN-UNKNOWN", "E-CLI-USAGE"])
def test_ac405_a_code_in_any_case_prints_its_exit_meaning_and_page(world: World, tmp_path: Path, code: str) -> None:
    printed = run(world, tmp_path, "explain", code)
    assert printed == (0, code_text(code).encode("utf-8"), b""), printed
    assert run(world, tmp_path, "explain", code.lower()) == printed
    assert printed[1].startswith(f"{code}, exit {CATALOG[code].exit}\n".encode("utf-8")), printed


def test_ac406_a_word_nothing_defines_is_refused_on_standard_error_naming_the_help_of_its_command(
        world: World, tmp_path: Path) -> None:
    code, out, err = run(world, tmp_path, "explain", "mint")
    lines = err.decode("utf-8").splitlines()
    assert (code, out) == (1, b"") and lines[0].startswith("tessr: error[E-EXPLAIN-UNKNOWN]: tessr explain: "), err
    assert "  did you mean: tessr help mint" in lines, lines
    assert lines[-1] == "  next: list every word and code tessr explains: tessr explain", lines


def test_ac30_the_meaning_of_e_entry_unregistered_says_a_number_is_given_for_good(world: World, tmp_path: Path) -> None:
    """AC-30 (ADR-26.2.24.7): `tessr explain E-ENTRY-UNREGISTERED` prints a meaning whose last sentence reads `A file
    that is no entry does not belong in the folder: move it out, since a number is given for good.`"""
    code, out, _ = run(world, tmp_path, "explain", "E-ENTRY-UNREGISTERED")
    lines = out.decode("utf-8").splitlines()
    meaning = " ".join(line for line in lines[1:] if not line.startswith("see: "))
    sentence = "A file that is no entry does not belong in the folder: move it out, since a number is given for good."
    assert code == 0 and meaning.endswith(sentence), f"the meaning, its lines joined:\n{meaning}"


def test_ac406_the_refusal_quotes_the_word_one_way(world: World, tmp_path: Path) -> None:
    """The word asked is quoted between double quotes in the message and in `found` alike, as E-BRIEF-TERM quotes its
    argument: `no word or code "form"`, then `found "form".`."""
    _, _, err = run(world, tmp_path, "explain", "form")
    first = err.decode("utf-8").splitlines()[0]
    expected = ('tessr: error[E-EXPLAIN-UNKNOWN]: tessr explain: tessr explains no word or code "form"; expected a word '
                "of tessr's output or an error code, found \"form\".")
    assert first == expected, f"actual:   {first!r}\nexpected: {expected!r}"


def test_ac419_brief_of_an_error_code_names_tessr_explain_as_its_next(world: World) -> None:
    repo = brief_repo(world)
    refused = world.tessr(repo, "brief", "E-CITE-IDENTITY", "--json")
    error = refused.error()
    assert (refused.code, error["code"], error["next"]) == (1, "E-BRIEF-TERM", "tessr explain E-CITE-IDENTITY"), \
        refused.out
    for asked in ("E-CITE-IDENTITY", "e-frob"):
        shown = world.tessr(repo, "brief", asked)
        nexts = [line for line in shown.err.splitlines() if line.startswith("  next: ")]
        assert nexts == [f"  next: tessr explain {asked}"], shown.err
