"""What a row Registry costs (AC-draft-4b6ca5-9): its rows, never the size of a number they state, nor the versions of
its file; and what a repository with none of these cases reads, byte for byte."""

from __future__ import annotations

import json
import os
import re

import pytest

from support.appending import APPEND
from support.rowrepo import ALLOC, FILE, coins, findings, ran, registry, rowrepo, told, within
from support.rows import FILE_REGISTRIES
from support.world import FIXTURES, SRC, path_first, run_bounded, write_lf, write_sitecustomize

HEADER = ("Id", "Name")
BY_ID = registry('on = "table"\ncolumn = "Id"\nkey = "id"\ntitle_column = "Name"')
GREATEST = 2147483647
DIRECTORY = """schema = 15

[project]
name = "coins"

[registries.coins]
prefix = "COIN"
title = "Coins"
counter_start = 1

[registries.coins.storage]
kind = "directory"
path = "docs/coins"
"""


def numbered(*numbers: int) -> tuple[tuple[str, str], ...]:
    return tuple((f"COIN-{number}", f"Coin number {index}") for index, number in enumerate(numbers, 1))


@pytest.mark.slow
@pytest.mark.parametrize("command", [("init",), ("adopt", "--plan"), ("check", "--tree", "HEAD")], ids=lambda argv: argv[0])
@pytest.mark.parametrize("kind", ["rows", "files"])
def test_the_size_of_a_number_costs_nothing(world, kind, command):
    # refs: AC-draft-4b6ca5-9
    """Each command first, on a repository with no Ledger, and within 10 s of its start."""
    if kind == "rows":
        config, files, target = BY_ID, {FILE: coins(numbered(1, GREATEST), HEADER)}, FILE
    else:
        config, target = DIRECTORY, "docs/coins"
        files = {f"docs/coins/COIN-{number}.md": f"# COIN-{number} — A coin\n\nText.\n" for number in (1, GREATEST)}
    fixture = rowrepo(world, config, files, converge=False)
    argv = (command[0], target, *command[1:]) if command[0] == "adopt" else command
    answer = within(world, fixture.on_main(fixture.a), 10, *argv)
    assert "E-ENGINE" not in answer.err, told(answer)
    if command[0] == "init":
        ran(answer, "init")
        assert sorted(fixture.rows()) == [1, GREATEST]
        assert f"skipped COIN-2 to COIN-{GREATEST - 1}: " in answer.out, told(answer)


SKIPPED = {
    (1, 4): "skipped COIN-2 to COIN-3: tessr mint never grants them; a file that states one is still adopted at it",
    (1, 3): "skipped COIN-2: tessr mint never grants it; a file that states it is still adopted at it",
    (1, 3, 9): "skipped 6 numbers of COIN in 2 ranges, COIN-2 …: tessr mint never grants them; a file that states one is "
               "still adopted at it",
}


@pytest.mark.parametrize("numbers", SKIPPED, ids=str)
def test_the_skipped_line_is_unchanged(world, numbers):
    # refs: AC-draft-4b6ca5-9
    """It passes before the change as after it."""
    fixture = rowrepo(world, BY_ID, {FILE: coins(numbered(*numbers), HEADER)}, converge=False)
    answer = ran(fixture.tessr(fixture.on_main(fixture.a), "init"), "init")
    assert [line for line in answer.out.splitlines() if line.startswith("skipped")] == [SKIPPED[numbers]], told(answer)


def test_1500_rows_make_one_ledger_commit(world):
    # refs: AC-draft-4b6ca5-9
    """It passes before the change as after it."""
    fixture = rowrepo(world, BY_ID, {FILE: coins(numbered(*range(1, 1501)), HEADER)}, converge=False)
    ran(fixture.tessr(fixture.on_main(fixture.a), "init"), "init")
    assert world.git(fixture.remote, "rev-list", "--count", ALLOC) == "1"
    assert len(world.ledger_file(fixture.remote, ALLOC, "entries").splitlines()) == 1500


PARSES = APPEND + """import hashlib, json, os
from tessr.documents import rows as _rows

_parse = _rows.parse


def _told(data, *args, **options):
    held = bytes(data)
    _append(os.environ["TESSR_TEST_PARSES"], json.dumps([hashlib.sha1(b"blob %d\\0" % len(held) + held).hexdigest(),
                                                         b"1501" in held]) + "\\n")
    return _parse(data, *args, **options)


_rows.parse = _told
"""
"""Every version of a table a process of the engine parses, by its blob id, and whether its bytes hold the digits 1501.
The workers of its scan pool import it too."""


def versions(fixture, count: int) -> list[str]:
    """`count` commits on `main`, each with another name in one of 1,500 rows; the blob of each, oldest first."""
    clone = fixture.on_main(fixture.host)
    rows = list(numbered(*range(1, 1501)))
    stream = []
    for version in range(1, count + 1):
        rows[version] = (rows[version][0], f"Renamed {version}")
        text = coins(rows, HEADER).encode("utf-8")
        stream.append(b"commit refs/heads/main\ncommitter T <t@example.invalid> %d +0000\ndata 1\nv\n%sM 100644 inline %s\n"
                      b"data %d\n%s\n" % (1766000000 + version, b"from refs/heads/main^0\n" if version == 1 else b"",
                                          FILE.encode("ascii"), len(text), text))
    done = run_bounded(["git", "fast-import", "--quiet", "--force"], cwd=clone, env=fixture.world.env,
                       input=b"".join(stream), capture_output=True)
    assert done.returncode == 0, done.stderr
    fixture.world.git(clone, "push", "-q", "origin", "main")
    fixture.world.git(clone, "reset", "-q", "--hard")
    return fixture.world.git(clone, "log", "--reverse", "--format=", "--raw", "--no-abbrev", "--", FILE).split("\n")


def test_a_number_no_version_held_costs_no_parse_of_the_history(world):
    # refs: AC-draft-4b6ca5-9
    fixture = rowrepo(world, BY_ID, {FILE: coins(numbered(*range(1, 1501)), HEADER)})
    assert len(versions(fixture, 200)) == 201
    minter = fixture.on_main(fixture.a)
    world.git(minter, "switch", "-q", "-c", "elsewhere")
    ran(fixture.tessr(minter, "mint", "coins", "Minted on a branch"), "a mint on a branch")
    assert 1501 in fixture.rows()
    clone, log = fixture.on_main(fixture.b), world.root / "parses.jsonl"
    current = world.git(clone, "rev-parse", f"HEAD:{FILE}")
    write_sitecustomize(world.root / "parses", PARSES)
    env = {"PYTHONPATH": path_first(world.root / "parses", str(SRC)), "TESSR_TEST_PARSES": str(log)}
    ran(world.tessr(clone, "check", "--tree", "HEAD", env=env), "the check of a tree without the row")
    parsed = [json.loads(line) for line in log.read_text("utf-8").splitlines()]
    assert current in [blob for blob, _ in parsed], "the counter saw no parse of the judged file: it counts nothing"
    others = {blob for blob, holds in parsed if blob != current and not holds}
    assert not others, f"{len(others)} versions of the file parsed, none of which holds the digits 1501"


def test_a_number_a_version_held_is_still_found_gone(world):
    # refs: AC-draft-4b6ca5-9
    """The reading that is skipped may never hide a loss: a minted row that landed and was deleted is unbound."""
    fixture = rowrepo(world, BY_ID, {FILE: coins(numbered(1, 2), HEADER)})
    clone = fixture.on_main(fixture.a)
    ran(fixture.tessr(clone, "mint", "coins", "Third"), "a mint")
    fixture.land({FILE: (clone / FILE).read_text("utf-8")})
    fixture.land({FILE: coins(numbered(1, 2), HEADER)})
    answer = fixture.check_main()
    assert [(item.code, item.at) for item in findings(answer.err)] == [("E-ENTRY-UNBOUND", f"{FILE}#COIN-3")], told(answer)


# Who has none of these cases.

TRANSCRIPT = FIXTURES / "rows_unchanged/transcript.json"
DOCUMENTS = {
    "docs/dec/DEC-1.md": "# DEC-1 — First\n\nSee WIP-1 and RM-2.\n",
    "docs/wip.md": "# Work\n\n## WIP-1 — Alpha\n\nOne.\n\n## Beta\n\nTwo.\n",
    "docs/roadmap.md": "# Roadmap\n\n| Id | Title |\n|---|---|\n| RM-1 | Ship |\n| RM-2 | Rest |\n| Later | Wait |\n",
    "docs/lexicon.md": "# Names\n\n| Term | Meaning |\n|---|---|\n| Alpha | the first |\n| Beta | the second |\n",
}
ASKED = (("init", "--plan"), ("check", "--tree", "HEAD", "--json"), ("status", "--json"), ("adopt", "docs/wip.md", "--plan"),
         ("adopt", "docs/lexicon.md", "--plan"), ("mint", "dec", "Next", "--plan"), ("mint", "wip", "Next", "--plan"),
         ("mint", "roadmap", "Next", "--plan"), ("mint", "lexicon", "Gamma", "--plan"))


def spoken(world) -> dict[str, list]:
    """What each command of `ASKED` answers on a repository with one Registry of each form, in turn before the Ledger is
    created and after: commits, digests, days and paths of the sandbox aside."""
    fixture = rowrepo(world, FILE_REGISTRIES, DOCUMENTS, converge=False)
    clone, out = fixture.on_main(fixture.a), {}
    for moment in ("before", "after"):
        for argv in ASKED:
            answer = world.tessr(clone, *argv)
            text = answer.out + answer.err
            for pattern, word in ((re.escape(str(world.root)), "<root>"), (r"\b\d+\.\d+\.\d+[\w.+]*", "<version>"),
                                  (r"\d{4}-\d\d-\d\d[T0-9:.Z]*", "<day>"),
                                  (r"\b[0-9a-f]{12,64}\b", "<digest>"), (r"\b[0-9a-f]{6}\b", "<clone>")):
                text = re.sub(pattern, word, text)
            out[f"{moment}: {' '.join(argv)}"] = [answer.code, text]
        ran(world.tessr(clone, "init"), "init")
    return out


def test_who_has_none_of_these_cases_reads_the_same_bytes(world):
    # refs: AC-draft-4b6ca5-9
    """It passes before the change as after it: the transcript was written by the build of `main` at `0e2b496`."""
    answered = spoken(world)
    if os.environ.get("TESSR_WRITE_TRANSCRIPT"):
        TRANSCRIPT.parent.mkdir(exist_ok=True)
        write_lf(TRANSCRIPT, json.dumps(answered, indent=1, ensure_ascii=False) + "\n")
    assert answered == json.loads(TRANSCRIPT.read_text("utf-8"))
