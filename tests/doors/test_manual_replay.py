"""AC-400: every entry of the examples Registry replays against the build under test (ADR-32.2.4), as a person typing
its page from the top would: from an empty folder, its Setup, then each example in the order the page shows them, on one
state, its own steps exiting 0, its command exiting as stated, and its standard output and standard error equal to the
example's `console` and `stderr` blocks byte for byte, once `<root>`, `<version>` and `<build>` are written in place of
their values and a value each run draws afresh (a Ledger digest or head, a plan's digest, a Provisional id's clone
segment, a running engine's uptime) is held to its shape (tests/support/replay.py's `slots`), an engine's pid and start
time read as `<pid>` and `<started>`, and a page shows one value for one drawn value of its run (`Shown`). A digest a
command types is the one an earlier output on the page printed, and each run types its own run's value there
(`Digests`); one no earlier output printed is a defect. The replay is the one source of those blocks:
tools/manual_replay.py run to write rewrites them from the run, and run again to check, passes with no file
changed."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

import support.replay as replay_module
from support.replay import Replayed, Shown, differences, marked, replay, shape, written
from support.world import REPO, SRC, engines_left, run_bounded, write_lf
from tessr.doors.manual import Entry, entries, read_entry

ENTRIES = entries()
"""Every entry the package ships."""

STALE_MINT = """# EX-12 — tessr mint

## 1. Setup

```sh
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "First decision"
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
tessr init > /dev/null
```

## 2. Number a new decision record

```console
$ tessr mint decisions "Use Postgres for the ledger"
DEC-2	docs/decisions/DEC-2.md
```

## 3. See the number and the file it would write, writing nothing

```console
$ tessr mint decisions "Use Postgres" --plan
would mint DEC-2	docs/decisions/DEC-2.md
```

```stderr
a standard error the command does not print
```

## 4. A registry's key mistyped names the declared one

```console
$ tessr mint decision "Use Postgres"
```
"""
"""An entry of `tessr mint` whose blocks were written by hand: its `--plan` example guesses `DEC-2` after the example
that grants it and states a standard error the command does not print, and its last example states neither the exit
nor the standard error of a refusal."""


@pytest.mark.parametrize("entry", ENTRIES, ids=[entry.file for entry in ENTRIES])
def test_ac400_each_entry_replays_in_order_byte_for_byte(tmp_path: Path, entry: Entry) -> None:
    assert entry.examples, f"{entry.file} holds no example"
    found = differences(replay(entry, tmp_path))
    assert found == [], "\n\n".join(found)


def test_ac400_the_verdicts_hold_in_another_root(tmp_path: Path) -> None:
    for at, entry in enumerate([ENTRIES[0], ENTRIES[len(ENTRIES) // 2], ENTRIES[-1]]):
        root = tmp_path / f"another root {at}"
        root.mkdir()
        found = differences(replay(entry, root))
        assert found == [], "\n\n".join(found)


SECOND_CLONE = """# EX-12 — tessr status

## 1. Setup

```sh
git init -q -b main
mkdir ../other
(cd ../other && git init -q -b main && mkdir -p docs/decisions)
(cd ../other && printf '# DEC-1 — Use git\\n' > docs/decisions/DEC-1.md && git add . && git commit -q -m "First decision")
(cd ../other && tessr init --defaults > /dev/null && git add . && git commit -q -m "Declare Tessera registries")
(cd ../other && tessr init > /dev/null && tessr status > /dev/null)
```

## 2. The project's status

```console
$ tessr status
```
"""
"""An entry whose Setup leaves an engine serving a clone of its own beside the project, `../other`, as EX-47's
`source` is: an engine its page started there may still serve once the page's own steps are done."""


def test_ac400_a_replay_stops_the_engine_of_every_clone_its_page_made(tmp_path: Path) -> None:
    """Hosted run 49344081604: EX-47's replay ended with the engine of its `source` clone serving, the replay's one stop
    run in the project folder alone. Every clone under the replay's root whose engine serves is stopped."""
    replay(read_entry("EX-012-tessr-status.md", SECOND_CLONE), tmp_path)
    assert engines_left(tmp_path) == [], engines_left(tmp_path)


def test_ac400_a_replay_that_fails_a_step_and_leaves_an_engine_names_both(tmp_path: Path, monkeypatch) -> None:
    """Hosted run 49344081604: EX-47's Setup failed a step before the one that stops its `source` clone's engine, and
    the replay named the engine alone, the step's failure hidden behind it. Neither hides the other."""
    monkeypatch.setattr(replay_module, "engines_left", lambda root: [root / "other"])
    page = SECOND_CLONE.replace("tessr status > /dev/null)\n", "tessr status > /dev/null)\nfalse\n", 1)
    assert page != SECOND_CLONE
    with pytest.raises(AssertionError) as raised:
        replay(read_entry("EX-012-tessr-status.md", page), tmp_path)
    said = str(raised.value)
    assert str(tmp_path / "other") in said and "the step 'false' exited 1" in said, said


def test_ac400_one_character_changed_fails_naming_the_example(tmp_path: Path) -> None:
    entry = next(entry for entry in ENTRIES if entry.title == "tessr status")
    text = (SRC / "tessr/manual/examples" / entry.file).read_text("utf-8")
    example = entry.examples[0]
    changed = text.replace(f"\n{example.stdout[0]}\n", f"\n{example.stdout[0]}x\n", 1)
    assert changed != text
    found = differences(replay(read_entry(entry.file, changed), tmp_path))
    assert len(found) == 1 and found[0].startswith(f"{entry.file}: {example.title}: exit 0"), found


@pytest.mark.reads_repository
def test_ac400_the_write_mode_writes_every_block_from_the_run_and_the_check_then_passes(tmp_path: Path) -> None:
    folder = tmp_path / "examples"
    folder.mkdir()
    page = folder / "EX-012-tessr-mint.md"
    write_lf(page, STALE_MINT)

    def tool(*argv: str) -> subprocess.CompletedProcess:
        return run_bounded([sys.executable, str(REPO / "tools/manual_replay.py"), "--directory", str(folder), *argv],
                           capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)

    stale = tool()
    assert stale.returncode == 1 and "EX-012-tessr-mint.md: See the number" in stale.stderr, stale
    wrote = tool("--write")
    assert wrote.returncode == 0, wrote
    text = page.read_text("utf-8")
    assert "```console\n$ tessr mint decisions \"Use Postgres\" --plan\nwould mint DEC-3\tdocs/decisions/DEC-3.md\n" \
           in text, text
    assert "a standard error the command does not print" not in text, text
    assert "$ tessr mint decision \"Use Postgres\"  # exits 1\n```\n\n```stderr\ntessr: error[E-MINT-REGISTRY]" in text, \
        text
    checked = tool()
    assert checked.returncode == 0, checked
    assert page.read_text("utf-8") == text


DRAWN = """# XEX-99 — tessr

## 1. Setup

```sh
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "First decision"
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
tessr init > /dev/null
git init -q --bare -b main ../remote.git
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
sed -i.orig -e 's/^remote = ""$/remote = "origin"/' -e '/^default_branch = /d' .tessera/registries.toml
rm .tessera/registries.toml.orig
git add . && git commit -q -m "Share the ledgers"
git push -q origin main
tessr init > /dev/null
```

## 2. Mint on the remote's Ledger

```console
$ tessr mint decisions "Use Postgres"
DEC-2\tdocs/decisions/DEC-2.md
```

## 3. The stamp names the Ledger heads it read

```console
$ tessr status decisions
decisions DEC "Decisions" · durable · directory docs/decisions · counter 2 · 2 active, 0 retired, 0 released, \
0 removed · forms: id, default
DEC-1 "Use git" · bound · docs/decisions/DEC-1.md:1
DEC-2 "Use Postgres" · bound · docs/decisions/DEC-2.md:1
stamp: worktree 203da6d45812, 1 path differs (e3a18efcd2a1) · default branch 203da6d45812 · ledgers 0123456789ab
```

## 4. Draft

```console
$ tessr mint decisions "Use Redis" --provisional
DEC-draft-abcdef-1\tdocs/decisions/DEC-draft-abcdef-1.md\t(provisional)
```

## 5. The engine

```console
$ tessr system engine status
engine running for <root>/acme
  pid       <pid>
  version   <version>, API 1, build <build>
  started   <started>, up 3 min 4 s
  stops     after 10 min with no request; the next command starts it again
  log       <root>/acme/.git/tessera/engine.log
  kept      nothing asked yet
  native    search, hint; in Python: command (no native build for this platform)
```

## 6. The engine as JSON

```console
$ tessr system engine status --json
{"api":1,"build":"<build>","coordinate":null,"engine":"running","engine_version":"<version>","idle_seconds":600.0,\
"in_python":{"command":"no native build for this platform"},"kept":{"proof":null,"why":null},\
"log":"<root>/acme/.git/tessera/engine.log","pid":<pid>,"pid_space":"pid:[1]","started":"<started>",\
"up_seconds":184,"worktree":"<root>/acme"}
```
""".replace("\\\n", "")
"""An entry whose outputs hold values each run draws afresh, written with values no run prints: a Ledger heads digest
after a mint on a remote, a Provisional id's clone segment, and a running engine's pid space, uptime and native parts, as
text and as JSON, beside its pid and start time, which a page writes as their markers."""


@pytest.mark.parametrize(("page", "run"), [
    ("ledgers 0123456789ab", "ledgers fa9345d1db01"),
    ('"ledger_digest": "0123456789ab"', '"ledger_digest": "fa9345d1db01"'),
    ('{"text":"{\\"ledger_digest\\":\\"0123456789ab\\"}"}', '{"text":"{\\"ledger_digest\\":\\"fa9345d1db01\\"}"}'),
    ("digest 0123456789abcdef", "digest fedcba9876543210"),
    ("DEC-draft-abcdef-1\tdocs/decisions/DEC-draft-abcdef-1.md",
     "DEC-draft-0699f5-1\tdocs/decisions/DEC-draft-0699f5-1.md"),
    ("[DEC-draft-abcdef-1](DEC-draft-abcdef-1.md)", "[DEC-draft-0699f5-1](DEC-draft-0699f5-1.md)"),
    ("  pid       <pid>", "  pid       718751"),
    ("  started   <started>, up 1 d 2 h", "  started   2026-11-25T18:01:08.732Z, up 0 s"),
    ('{"engine":"running","pid":<pid>,"pid_space":"pid:[1]","started":"<started>","up_seconds":184}',
     '{"engine":"running","pid":718751,"pid_space":"pid:[4026532214]","started":"2026-11-25T18:01:08.732Z",'
     '"up_seconds":0}'),
    ('{"engine":"running","pid":<pid>,"pid_space":"pid:[1]","started":"<started>","up_seconds":184}',
     '{"engine":"running","pid":4242,"pid_space":null,"started":"2026-11-25T18:01:08.732Z","up_seconds":0}'),
    ('{"engine":"running","pid":<pid>,"pid_space":null,"started":"<started>","up_seconds":184}',
     '{"engine":"running","pid":718751,"pid_space":"pid:[4026532214]","started":"2026-11-25T18:01:08.732Z",'
     '"up_seconds":0}'),
    ("ledger advanced to 1234567", "ledger advanced to e77f734"),
    ("  native    command, search, hint", "  native    none; in Python: command (a), search (b: c), hint (d (e))"),
    ('{"engine":"running","in_python":{}}', '{"engine":"running","in_python":{"search":"it does not load: x"}}'),
])
def test_a_value_a_run_draws_afresh_is_held_to_its_shape(page: str, run: str) -> None:
    assert shape(marked(run), frozenset({"e77f734" + "0" * 33})).fullmatch(page), (page, run)


@pytest.mark.parametrize(("page", "run"), [
    ("ledgers 0123456789a", "ledgers fa9345d1db01"),
    ("ledgers 0123456789abc", "ledgers fa9345d1db01"),
    ("ledgers 0123456789aB", "ledgers fa9345d1db01"),
    ('{"text":"{\\"ledger_digest\\":\\"0123456789a\\"}"}', '{"text":"{\\"ledger_digest\\":\\"fa9345d1db01\\"}"}'),
    ('{"text":"{\\"ledger_digest\\":\\"0123456789a\\"}"}', '{"text":"{\\"ledger_digest\\":\\"fa9345d1db0\\"}"}'),
    ("digest 0123456789abcde", "digest fedcba9876543210"),
    ("ledgers 0123456789ab · worktree", "ledgers fa9345d1db01 · default"),
    ("DEF-draft-abcdef-1", "DEC-draft-0699f5-1"),
    ("DEC-draft-abcdef-2", "DEC-draft-0699f5-1"),
    ("DEC-draft-abcde-1", "DEC-draft-0699f5-1"),
    ("DEC-draft-abcdeg-1", "DEC-draft-0699f5-1"),
    ("DEC-draft-abcdef-1.txt", "DEC-draft-0699f5-1.md"),
    ("  pid       7", "  pid       718751"),
    ("  started   2026-01-01T00:00:00.000Z, up 0 s", "  started   2026-11-25T18:01:08.732Z, up 0 s"),
    ("  started   <started>, up 0 sec", "  started   2026-11-25T18:01:08.732Z, up 0 s"),
    ("  stops     after 9 min with no request", "  stops     after 10 min with no request"),
    ('{"engine":"stopped","pid":<pid>}', '{"engine":"stopped","pid":718751}'),
    ('{"engine":"running","pid":7}', '{"engine":"running","pid":718751}'),
    ('{"engine":"running","pid_space":"null"}', '{"engine":"running","pid_space":null}'),
    ('{"engine":"running","pid_space":pid:[1]}', '{"engine":"running","pid_space":null}'),
    ('{"engine":"stopped","pid_space":"pid:[1]"}', '{"engine":"stopped","pid_space":null}'),
    ("ledger advanced to 1234567", "ledger advanced to e77f735"),
    ("  native    all", "  native    none; in Python: command (a)"),
    ("  kept      not kept: a", "  kept      nothing asked yet"),
    ("worktree 0123456789ab", "worktree e77f734e1c26"),
])
def test_a_value_outside_its_slot_or_of_another_shape_still_fails(page: str, run: str) -> None:
    """Only the value of a slot is free, and only within its shape: a Provisional id's prefix and sequence, a
    digest's length and alphabet, a pid and a start time written out, the engine's fixed lines, a hex run that starts no
    Ledger commit,
    and a JSON pid on an answer that is not a running engine's are each held exactly."""
    assert not shape(marked(run), frozenset({"e77f734" + "0" * 33})).fullmatch(page), (page, run)


def test_an_entry_holding_drawn_values_replays_and_each_byte_outside_their_slots_is_held(tmp_path: Path) -> None:
    entry = read_entry("XEX-099-drawn.md", DRAWN)
    replayed = replay(entry, tmp_path)
    assert differences(replayed) == []
    assert written(DRAWN, replayed) == DRAWN
    for page, wrong in [("DEC-draft-abcdef-1", "DEF-draft-abcdef-1"),
                        ("ledgers 0123456789ab", "ledgers 0123456789a"),
                        ("pid       <pid>", "pid       4242"),
                        ('"started":"<started>"', '"started":"2026-01-01T00:00:00.000Z"'),
                        ('"pid_space":"pid:[1]"', '"pid_space":"pid[1]"'),
                        ("up 3 min 4 s", "up 3 min 4"),
                        ("native    search", "native    match"),
                        ('"kept":{"proof":null', '"kept":{"proof":"none"'),
                        ("API 1, build", "API 2, build")]:
        found = differences(Replayed(read_entry(entry.file, DRAWN.replace(page, wrong, 1)), replayed.ran, ""))
        assert len(found) == 1 and wrong in found[0], (wrong, found)


def test_a_page_shows_one_value_for_one_drawn_value_of_its_run_and_the_first_place_decides() -> None:
    """A Ledger heads digest a run prints twice is one Ledger state: a page that shows two values for it, each of
    the right shape, as one written over several runs does, departs, and is read as showing the first; a value the
    page already shows for another value of the run departs too, and is read as the run's own. An engine's pid
    space is the host's, and each place keeps its own."""
    none: frozenset[str] = frozenset()
    shown = Shown()
    assert shown.lines(("ledgers 0123456789ab",), ("ledgers fa9345d1db01",), none) == (("ledgers 0123456789ab",), ())
    left, why = shown.lines(("x", "ledgers ba9876543210"), ("x", "ledgers fa9345d1db01"), none)
    assert left == ("x", "ledgers 0123456789ab"), left
    assert why == ("'ledgers ba9876543210' shows ba9876543210 for a value of its run that the page showed as "
                   "0123456789ab before: one Ledger state, two values",), why
    left, why = shown.lines(("ledgers 0123456789ab",), ("ledgers 1111111111aa",), none)
    assert left == ("ledgers 1111111111aa",), left
    assert why == ("'ledgers 0123456789ab' shows 0123456789ab for a second value of its run: two Ledger states, one "
                   "value",), why
    assert shown.lines(("ledgers 1111111111aa",), ("ledgers 1111111111aa",), none) == (("ledgers 1111111111aa",), ())
    assert shown.lines(("ledgers 0123456789ab", "extra"), ("ledgers fa9345d1db01",), none) == (
        ("ledgers 0123456789ab",), ()), "a block of another count of lines is the run's, written as the page shows it"
    spaces = Shown()
    for page in ('{"engine":"running","pid_space":"pid:[1]"}', '{"engine":"running","pid_space":"pid:[2]"}'):
        assert spaces.lines((page,), ('{"engine":"running","pid_space":"pid:[4026532214]"}',), none) == ((page,), ())


STAMP_AGAIN = """
## 4. The stamp again, with no grant between

```console
$ tessr status decisions
decisions DEC "Decisions" · durable · directory docs/decisions · counter 2 · 2 active, 0 retired, 0 released, \
0 removed · forms: id, default
DEC-1 "Use git" · bound · docs/decisions/DEC-1.md:1
DEC-2 "Use Postgres" · bound · docs/decisions/DEC-2.md:1
stamp: worktree 203da6d45812, 1 path differs (e3a18efcd2a1) · default branch 203da6d45812 · ledgers {digest}
```
""".replace("\\\n", "")
"""`DRAWN`'s status once more on the same state: the run prints the Ledger heads digest it printed before."""


def test_an_entry_showing_two_digests_for_one_ledger_state_fails_and_the_write_mode_leaves_one(tmp_path: Path) -> None:
    head = DRAWN.split("\n## 4.")[0]
    stale = head + STAMP_AGAIN.format(digest="ba9876543210")
    replayed = replay(read_entry("XEX-097-twice.md", stale), tmp_path)
    found = differences(replayed)
    assert len(found) == 1 and found[0].startswith("XEX-097-twice.md: The stamp again, with no grant between: "), found
    assert found[0].endswith("shows ba9876543210 for a value of its run that the page showed as 0123456789ab before: "
                             "one Ledger state, two values"), found
    one = head + STAMP_AGAIN.format(digest="0123456789ab")
    assert written(stale, replayed) == one
    assert differences(Replayed(read_entry("XEX-097-twice.md", one), replayed.ran, "")) == []


RESET_SETUP = """# XEX-98 — tessr ledger reset

## 1. Setup

```sh
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "First decision"
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
tessr init > /dev/null
git init -q --bare -b main ../remote.git
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
sed -i.orig -e 's/^remote = ""$/remote = "origin"/' -e '/^default_branch = /d' .tessera/registries.toml
rm .tessera/registries.toml.orig
git add . && git commit -q -m "Share the ledgers"
git push -q origin main
tessr init > /dev/null
mkdir -p docs/notes
printf '# NOTE-1 — Kickoff\\n' > docs/notes/NOTE-1.md
tessr setup declare docs/notes --key n --prefix NOTE > /dev/null
git add . && git commit -q -m "Declare notes"
git push -q origin main
tessr setup converge > /dev/null
tessr mint n "Retro" > /dev/null
```

## 2. See the reset and its digest

```console
$ tessr ledger reset n --floor 10 --plan
```
"""
"""An entry whose plan reads a Ledger commit a mint wrote, which holds the minter's random nonce: its digest differs
from run to run."""
RESET_APPLY = """
## 3. Apply it

```console
$ tessr ledger reset n --floor 10 --confirm n --digest {digest}
```
"""
TYPED = re.compile(r"^digest ([0-9a-f]{16})$", re.MULTILINE)


def plan_digests(replayed: Replayed) -> list[str]:
    """The plan digest each example of `replayed` printed on standard output."""
    return [hit.group(1) for ran in replayed.ran for hit in TYPED.finditer("\n".join(ran.stdout))]


@pytest.fixture(scope="module")
def reset_page(tmp_path_factory: pytest.TempPathFactory) -> str:
    """The reset entry written from a run: its plan, then its apply typing the digest the page's plan shows."""
    root = tmp_path_factory.mktemp("reset-plan")
    planned = written(RESET_SETUP, replay(read_entry("XEX-098-reset.md", RESET_SETUP), root))
    shown = TYPED.search(planned)
    assert shown is not None, planned
    page = planned + RESET_APPLY.format(digest=shown.group(1))
    root = tmp_path_factory.mktemp("reset-apply")
    return written(page, replay(read_entry("XEX-098-reset.md", page), root))


def test_a_typed_digest_is_the_runs_own_so_a_plan_whose_digest_differs_every_run_replays(tmp_path: Path,
                                                                                         reset_page: str) -> None:
    """After a mint, a plan's digest differs from run to run; the digest the apply types is the page's plan's, and
    each run types the one its own plan printed: the apply lands every time."""
    entry = read_entry("XEX-098-reset.md", reset_page)
    assert entry.examples[-1].exits == 0 and entry.examples[-1].stdout[0].startswith("reset n: epoch 1 landed"), \
        reset_page
    runs = []
    for at in range(2):
        root = tmp_path / f"run {at}"
        root.mkdir()
        runs.append(replay(entry, root))
        assert differences(runs[-1]) == [], differences(runs[-1])
    first, second = (plan_digests(replayed) for replayed in runs)
    assert len(first) == len(second) == 1 and first != second, (first, second)


def test_a_stale_typed_digest_is_reported_naming_the_digest_the_plan_printed(tmp_path: Path, reset_page: str) -> None:
    shown = TYPED.search(reset_page)
    assert shown is not None, reset_page
    stale = reset_page.replace(f"--digest {shown.group(1)}", "--digest 0123456789abcdef", 1)
    assert stale != reset_page
    replayed = replay(read_entry("XEX-098-reset.md", stale), tmp_path)
    found = differences(replayed)
    assert any(finding == (f"XEX-098-reset.md: Apply it: `tessr ledger reset n --floor 10 --confirm n --digest "
                           f"0123456789abcdef` types the digest 0123456789abcdef, which no earlier output on "
                           f"the page printed; the last plan the page printed has digest {shown.group(1)}: type the "
                           f"digest the plan before it prints") for finding in found), found
    with pytest.raises(ValueError, match="types the digest 0123456789abcdef"):
        written(stale, replayed)


def test_a_typed_digest_no_earlier_output_printed_is_a_defect(tmp_path: Path) -> None:
    page = RESET_SETUP.split("\n## 2.")[0] + RESET_APPLY.replace("## 3.", "## 2.").format(digest="0123456789abcdef")
    replayed = replay(read_entry("XEX-098-reset.md", page), tmp_path)
    assert replayed.unbound == (
        "XEX-098-reset.md: Apply it: `tessr ledger reset n --floor 10 --confirm n --digest "
        "0123456789abcdef` types the digest 0123456789abcdef, which no earlier output on the page printed; no earlier "
        "output on the page printed a plan's digest: type the digest the plan before it prints",), replayed.unbound
    assert list(replayed.unbound) == differences(replayed)[-1:], differences(replayed)
