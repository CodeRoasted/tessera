"""RUL-176 applied to the User guide: every chapter of `docs/user-guide/`, and of the User guide in depth,
`docs/user-guide-depth/`, replays against the build under test, as a person typing it from the top would: from an empty
folder, its hidden steps and its examples in page order, on one state, each example's commands exiting as stated, and
each command of Tessera's printing what its block shows, byte for byte once `<root>`, `<version>` and `<build>` are
written in place of their values and a Ledger value is held to its shape (tests/support/guide_replay.py). Under a
command of another tool, git or cat, the block shows nothing: that tool's wording is its own and changes with its
version, so the guide never holds it. An example the replay cannot run is marked so with its reason, never left out
silently. tools/guide_replay.py run to write rewrites every block from the run, and run again to check, passes with no
file changed."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from support.guide_replay import chapters, differences, read_chapter, replay, tessera
from support.world import REPO, run_bounded, write_lf

pytestmark = pytest.mark.reads_repository

CHAPTERS = chapters()
"""Every chapter of the guide."""
DEPTH = chapters(REPO / "docs/user-guide-depth")
"""Every chapter of the User guide in depth."""
EXAMPLES_IN_DEPTH = 100
"""Fewer examples than the guide in depth holds (111): a reading that finds fewer read the folder wrong."""
NO_TERMINAL = pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal, which a terminal example needs")


def marks(chapter) -> list:
    return [NO_TERMINAL] if any(example.terminal and not example.not_run for example in chapter.examples) else []


@pytest.mark.parametrize("chapter", [pytest.param(chapter, id=chapter.file, marks=marks(chapter))
                                     for chapter in CHAPTERS])
def test_ac440_each_chapter_replays_in_order(tmp_path: Path, chapter) -> None:
    found = differences(replay(chapter, tmp_path))
    assert found == [], "\n\n".join(found)


def test_every_command_block_of_the_guide_is_an_example_and_every_one_not_run_says_why() -> None:
    examples = [example for chapter in CHAPTERS for example in chapter.examples]
    assert len(examples) >= 60, len(examples)
    assert all(example.not_run.strip() for example in examples if example.not_run)
    assert [defect for chapter in CHAPTERS for defect in chapter.defects] == []


def test_ac440_every_block_holding_no_command_is_shown_by_a_command_or_says_why_it_is_not_run() -> None:
    """No chapter holds a block that quotes what Tessera printed or wrote with nothing holding it to a run: each
    takes a `shows` marker, replayed as an example is, or a `not run` marker and its reason, as
    `tools/guide_replay.py --unmarked` lists. The guide holds both kinds, so the reading that finds none unmarked
    does read them."""
    shown = [example for chapter in CHAPTERS for example in chapter.examples if example.marker >= 0]
    quotes = [quote for chapter in CHAPTERS for quote in chapter.quotes]
    assert shown and any(quote.not_run for quote in quotes), (len(shown), len(quotes))
    assert [f"{chapter.file}:{quote.start + 1}: {quote.first}" for chapter in CHAPTERS
            for quote in chapter.unmarked] == []


@pytest.mark.parametrize("chapter", [pytest.param(chapter, id=f"depth/{chapter.file}", marks=marks(chapter))
                                     for chapter in DEPTH])
def test_each_chapter_of_the_guide_in_depth_replays_in_order(tmp_path: Path, chapter) -> None:
    """The guide in depth is held as the guide is (AC-440's replay, its other folder): each chapter replays from an
    empty folder with no difference."""
    found = differences(replay(chapter, tmp_path))
    assert found == [], "\n\n".join(found)


def test_every_block_of_the_guide_in_depth_is_an_example_a_shown_block_or_says_why_it_is_not_run() -> None:
    """The guide in depth reads with no defect, every example not run says why, and no block holding no command is
    left unmarked, as `tools/guide_replay.py --directory docs/user-guide-depth --unmarked` lists. It holds examples,
    shown blocks and blocks not run, so the reading that finds none unmarked does read them."""
    examples = [example for chapter in DEPTH for example in chapter.examples]
    quotes = [quote for chapter in DEPTH for quote in chapter.quotes]
    assert len(DEPTH) >= 19 and len(examples) >= EXAMPLES_IN_DEPTH, (len(DEPTH), len(examples))
    assert any(example.marker >= 0 for example in examples) and any(quote.not_run for quote in quotes)
    assert all(example.not_run.strip() for example in examples if example.not_run)
    assert [defect for chapter in DEPTH for defect in chapter.defects] == []
    assert [f"{chapter.file}:{quote.start + 1}: {quote.first}" for chapter in DEPTH
            for quote in chapter.unmarked] == []


STALE = """# A chapter

Hidden steps build the state the prose describes:

<!-- replay
git init -q -b main
printf 'one\\n' > one.md
-->

```
$ tessr --version
tessr 0.0.0
$ cat one.md
one
```

A refusal states its exit:

```
$ tessr resolve DEC-1
```

An example the replay cannot run keeps its block as written:

<!-- replay: not run: the remote refuses the sync, which no local remote does -->

```
$ tessr sync
whatever the page says
```

<!-- replay
mkdir other
printf 'here\\n' > other/here.md
-->
<!-- replay: in other -->

```
$ cat here.md
here
```
"""
"""A chapter whose outputs were written by hand: its first example states an output `tessr` does not print, and shows
what `cat`, another tool, printed; its second states neither the exit nor the error of a refusal; its third is not
run; and its fourth runs in another folder, the one folder that holds `here.md`."""


def test_the_write_mode_writes_every_block_from_the_run_and_the_check_then_passes(tmp_path: Path) -> None:
    folder = tmp_path / "guide"
    folder.mkdir()
    page = folder / "099-a-chapter.md"
    write_lf(page, STALE)

    def tool(*argv: str) -> subprocess.CompletedProcess:
        return run_bounded([sys.executable, str(REPO / "tools/guide_replay.py"), "--directory", str(folder), *argv],
                           capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)

    stale = tool()
    assert stale.returncode == 1, stale
    assert "099-a-chapter.md:10: $ tessr --version: exit 0 (stated 0)\nprinted  ['tessr <version>, build <build>']\n" \
           "expected ['tessr 0.0.0']" in stale.stderr, stale
    assert "099-a-chapter.md:10: $ cat one.md: exit 0 (stated 0); the page shows nothing under a command that is not " \
           "Tessera's\nshown    ['one']" in stale.stderr, stale
    assert "099-a-chapter.md:19: $ tessr resolve DEC-1: exit 1 (stated 0)" in stale.stderr, stale
    wrote = tool("--write")
    assert wrote.returncode == 0 and "099-a-chapter.md: 4 examples, 0 of them shown, 3 rewritten, 1 not run" \
        in wrote.stdout, wrote
    text = page.read_text("utf-8")
    assert "```\n$ tessr --version\ntessr <version>, build <build>\n$ cat one.md\n```" in text, text
    assert "```\n$ tessr resolve DEC-1  # exits 1\ntessr: error[" in text, text
    assert "```\n$ tessr sync\nwhatever the page says\n```" in text, text
    assert "```\n$ cat here.md\n```" in text, text
    checked = tool()
    assert checked.returncode == 0, checked
    assert page.read_text("utf-8") == text


@pytest.mark.parametrize(("line", "shown"), [
    ("tessr status", True),
    ("TESSR_ENGINE_IDLE_SECONDS=bogus tessr status", True),
    ("printf '%s' '{\"prompt\": \"a | b && c\"}' | tessr system hint --hook claude-code", True),
    ("tessr system completion bash | head -1", True),
    ("tessr mint decisions \"A; b\" 2>&1 && tessr sync", True),
    ("git remote set-head origin --auto", False),
    ("cat .tessera/moves", False),
    ("mkdir -p docs/adr && tessr setup declare docs/adr", False),
    ("git commit -qm x && tessr adopt docs/specs", False),
    ("tessr sync; git log --oneline -1", False),
])
def test_a_command_line_is_tesseras_when_each_of_its_pipelines_runs_tessr(line: str, shown: bool) -> None:
    assert tessera(line) is shown, line


def test_only_what_a_command_of_tesseras_printed_is_held_to_the_page(tmp_path: Path) -> None:
    text = "```\n$ git --version\n$ tessr --version\ntessr 0.0.0\n```\n"
    replayed = replay(read_chapter("099-a-chapter.md", text), tmp_path)
    assert replayed.ran[0][0].output[0].startswith("git version "), replayed.ran
    assert differences(replayed) == [
        "099-a-chapter.md:1: $ tessr --version: exit 0 (stated 0)\nprinted  ['tessr <version>, build <build>']\n"
        "expected ['tessr 0.0.0']"], differences(replayed)


def test_an_example_not_run_shows_nothing_under_a_command_that_is_not_tesseras() -> None:
    text = "<!-- replay: not run: no remote -->\n\n```\n$ git push origin main\nTo ../acme.git\n```\n"
    assert read_chapter("099-a-chapter.md", text).defects == (
        "099-a-chapter.md:3: $ git push origin main: not run, and not Tessera's, so its page shows nothing under it; "
        "found ['To ../acme.git']",)


def test_a_marker_the_replay_does_not_read_or_one_left_without_its_example_is_a_defect() -> None:
    chapter = read_chapter("099-a-chapter.md", "<!-- replay: skip -->\n\n<!-- replay: not run: timing -->\n")
    assert chapter.defects == (
        "099-a-chapter.md:1: '<!-- replay: skip -->' is no replay marker: `<!-- replay`, `<!-- replay: in <folder> -->`, "
        "`<!-- replay: at a terminal -->`, `<!-- replay: not run: <reason> -->` or `<!-- replay: shows <command> -->`",
        "099-a-chapter.md:3: `not run: timing` is followed by no example"), chapter.defects


QUOTED = """# A chapter

<!-- replay
git init -q -b main
-->

A script reads the refusal in JSON:

<!-- replay: shows tessr resolve DEC-1 --json -->

```json
$ tessr resolve DEC-1 --json
{"coordinate":"0662a2696d3ba98da3c87bd596187a53e645eeae","exit":1}
```

The notes the step wrote, one line of them:

<!-- replay
printf 'one\\ntwo\\n' > notes.txt
-->

  <!-- replay: shows sed -n 2p notes.txt -->

  ```
  $ sed -n 2p notes.txt
  one
  ```

The synopsis:

<!-- replay: not run: a synopsis, which no command prints -->

```
tessr resolve <address>
```

A block no marker accounts for:

```
tessr: error[E-CITE-UNKNOWN]: an old refusal
```
"""
"""A chapter whose `shows` blocks open on their command line: a refusal in `--json`, stale and stating no exit; one
line of a file a step wrote, its stale block indented as in a list item; then a synopsis not run, for its reason; and
a block no marker accounts for, at line 39."""


def shown(proc: subprocess.CompletedProcess) -> str:
    """A run of the replay, whole, for a failure's message: pytest cuts the repr of a `CompletedProcess` short, and
    the end of its standard error is what names the cause."""
    return f"exit {proc.returncode}\n-- stdout:\n{proc.stdout}\n-- stderr:\n{proc.stderr}"


def test_a_shows_marker_holds_its_block_to_its_command_and_the_write_mode_writes_it(tmp_path: Path) -> None:
    folder = tmp_path / "guide"
    folder.mkdir()
    page = folder / "099-a-chapter.md"
    write_lf(page, QUOTED)

    def tool(*argv: str) -> subprocess.CompletedProcess:
        return run_bounded([sys.executable, str(REPO / "tools/guide_replay.py"), "--directory", str(folder), *argv],
                           capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)

    stale = tool()
    assert stale.returncode == 1, shown(stale)
    assert "099-a-chapter.md:11: shows tessr resolve DEC-1 --json: exit 1 (stated 0)\n" \
           "printed  ['{\"coordinate\":null," in stale.stderr, shown(stale)
    assert "099-a-chapter.md:24: shows sed -n 2p notes.txt: exit 0 (stated 0)\nprinted  ['two']\nexpected ['one']" \
           in stale.stderr, shown(stale)
    assert "guide_replay: 1 chapters run, 2 difference(s)" in stale.stderr, shown(stale)
    unmarked = tool("--unmarked")
    assert (unmarked.returncode, unmarked.stdout) == (1, (
        "  099-a-chapter.md:39: tessr: error[E-CITE-UNKNOWN]: an old refusal\n  099-a-chapter.md: 1\n"
        "guide_replay: 1 chapters read, 1 block(s) unmarked\n")), shown(unmarked)
    wrote = tool("--write")
    assert wrote.returncode == 0 and "099-a-chapter.md: 2 examples, 2 of them shown, 2 rewritten, 0 not run" \
        in wrote.stdout, shown(wrote)
    text = page.read_text("utf-8")
    assert ("<!-- replay: shows tessr resolve DEC-1 --json  # exits 1 -->\n\n```json\n$ tessr resolve DEC-1 --json  "
            "# exits 1\n{\"coordinate\":null,") in text, text
    assert "  <!-- replay: shows sed -n 2p notes.txt -->\n\n  ```\n  $ sed -n 2p notes.txt\n  two\n  ```" in text, text
    assert "```\ntessr resolve <address>\n```" in text and "```\ntessr: error[E-CITE-UNKNOWN]: an old refusal\n```" \
        in text, text
    checked = tool()
    assert checked.returncode == 0, shown(checked)
    assert page.read_text("utf-8") == text


def test_a_shown_block_takes_one_marker_and_opens_on_its_one_command_line() -> None:
    text = ("<!-- replay: shows tessr status -->\n<!-- replay: not run: timing -->\n\n```\nx\n```\n\n"
            "<!-- replay: shows tessr status -->\n\n```\nx\n```\n\n"
            "<!-- replay: shows tessr status -->\n\n```\n$ tessr status\n$ tessr status\n```\n\n"
            "<!-- replay: shows tessr status -->\n\n```\n$ tessr check\n```\n\n"
            "<!-- replay: at a terminal -->\n\n```\nx\n```\n")
    assert read_chapter("099-a-chapter.md", text).defects == (
        "099-a-chapter.md:4: the block is both shown by `tessr status` and not run; keep one marker",
        "099-a-chapter.md:8: `shows tessr status` is followed by a block that does not open on its one command line, "
        "`$ tessr status`; found 'x'",
        "099-a-chapter.md:14: `shows tessr status` is followed by a block that does not open on its one command line, "
        "`$ tessr status`; found '$ tessr status'",
        "099-a-chapter.md:21: `shows tessr status` is followed by a block that does not open on its one command line, "
        "`$ tessr status`; found '$ tessr check'",
        "099-a-chapter.md:27: `terminal` is followed by a block holding no command"), \
        read_chapter("099-a-chapter.md", text).defects


@NO_TERMINAL
def test_a_terminal_example_is_answered_as_its_page_types_each_answer(tmp_path: Path) -> None:
    text = ("<!-- replay: at a terminal -->\n\n```\n"
            "$ printf 'Name [ada] '; read name; printf 'Shell [sh] '; read shell; echo \"$name $shell\"\n"
            "Name [ada] bob\nShell [sh]\n```\n")
    chapter = read_chapter("099-a-chapter.md", text)
    replayed = replay(chapter, tmp_path)
    assert replayed.ran[2][0].output == ("Name [ada] bob", "Shell [sh]", "bob"), replayed.ran


def test_a_typed_digest_must_be_one_an_earlier_output_printed_in_an_example_not_run_too(tmp_path: Path) -> None:
    """A digest a command types is bound to the one an earlier output of the chapter printed, as the manual's replay
    binds it (tests/support/replay.py's `Digests`); one no earlier output printed is a defect, run or not."""
    text = ("<!-- replay: shows printf 'digest 0123456789abcdef\\n' -->\n\n```\n$ printf 'digest 0123456789abcdef\\n'\n"
            "digest 0123456789abcdef\n```\n\n"
            "<!-- replay: not run: no Ledger to reset -->\n\n"
            "```\n$ tessr ledger reset n --confirm n --digest 0123456789abcdef\n```\n\n"
            "<!-- replay: not run: no Ledger to reset -->\n\n"
            "```\n$ tessr ledger reset n --confirm n --digest fedcba9876543210\n```\n")
    stale = text.split("\n").index("$ tessr ledger reset n --confirm n --digest fedcba9876543210")
    assert differences(replay(read_chapter("099-a-chapter.md", text), tmp_path)) == [
        f"099-a-chapter.md:{stale}: `tessr ledger reset n --confirm n --digest fedcba9876543210` types the digest "
        "fedcba9876543210, which no earlier output on the page printed; the last plan the page printed has digest "
        "0123456789abcdef: type the digest the plan before it prints"]


def test_a_step_and_a_command_reach_sh_with_every_backslash_as_typed(tmp_path: Path) -> None:
    """A hidden step and a shown command each run as the page types them, every backslash kept: Git's `sh` on Windows
    halves a run of backslashes on its command line, so a script handed to `sh -c` would run with fewer
    (tests/support/replay.py's `shell`)."""
    text = (r"""<!-- replay
printf '%s\n' 'a\\\\b \"q\"' > typed.txt
-->

<!-- replay: shows cat typed.txt -->

```
$ cat typed.txt
a\\\\b \"q\"
```

<!-- replay: shows printf '%s\n' 'c\\\\d' -->

```
$ printf '%s\n' 'c\\\\d'
c\\\\d
```
""")
    replayed = replay(read_chapter("099-a-chapter.md", text), tmp_path)
    assert differences(replayed) == [], replayed.ran
    assert [ran.output for ran in replayed.ran[next(iter(replayed.ran))]] == [(r"a\\\\b \"q\"",)], replayed.ran
