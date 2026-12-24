"""The replay of the User guide (tests/support/guide_replay.py, tools/guide_replay.py) proven on planted chapters: what it
runs, what it holds to a page, what it writes back, the marker it refuses, and a page that a schema bump leaves as it
is (AC-586). No chapter of the guide is read here; tests/system/test_guide_replay.py replays those."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from support.guide_replay import STATED_SCHEMA, differences, read_chapter, replay, stated_schemas, tessera
from support.world import REPO, SYMLINKS, run_bounded, write_lf

NO_TERMINAL = pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal, which a terminal example needs")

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


@pytest.mark.runs_scripts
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


ENGINE = """<!-- replay
mkdir acme && cd acme && git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use Postgres\\n' > docs/decisions/DEC-1.md
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
tessr status > /dev/null
-->
<!-- replay: in acme -->

```
$ tessr system engine status
```
"""
"""A chapter whose one example prints two paths under `<root>`, as the engine names them: its folder and its log."""


@SYMLINKS
def test_a_replay_whose_root_has_two_names_reads_each_as_root(tmp_path: Path) -> None:
    """The engine prints its folder's resolved path, whatever name the replay was given for its root: a temporary
    folder is named by a short name on Windows (`RUNNER~1`) and through a symbolic link on macOS (`/var`)."""
    (tmp_path / "real").mkdir()
    link = tmp_path / "link"
    link.symlink_to(tmp_path / "real", target_is_directory=True)
    replayed = replay(read_chapter("099-a-chapter.md", ENGINE), link)
    assert replayed.failure == "", replayed.failure
    (ran,), = replayed.ran.values()
    assert ran.output[0] == "engine running for <root>/work/acme", ran.output
    assert "  log       <root>/work/acme/.git/tessera/engine.log" in ran.output, ran.output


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


@pytest.mark.runs_scripts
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


# -- AC-586: the schema this build reads, by a placeholder ------------------------------------------------------------------

@pytest.mark.parametrize("text,stated", [
    ("$ cat .tessera/ignore.toml\nschema = 1\n", []),
    ("printf 'schema = 1' > .tessera/ignore.toml", []),
    ("$ cat .tessera/registries.toml\nschema = 1\n", [2]),
    ("$ cat .tessera/ignore.toml\nschema = 1\n\nschema = 1\n", [4]),
    ("$ cat .tessera/ignore.toml\nschema = 14\n", [2]),
    ("The list `ignore.toml` states `schema = 1`, the configuration schema 14.", [1]),
], ids=["ignore-shown", "ignore-written", "configuration", "another-block", "another-number", "both-on-a-line"])
def test_ac586_only_another_files_own_format_number_is_no_schema_of_the_configuration(text, stated) -> None:
    assert stated_schemas(text) == stated


PLACED = """# A chapter

<!-- replay
git init -q -b main
mkdir .tessera
printf '%s\\n' 'schema = <schema>' '' '[project]' 'name = "acme"' 'default_branch = "main"' '' '[allocator]' \\
  'remote = ""' > .tessera/registries.toml
-->

```
$ tessr setup validate --worktree
valid (worktree)
```

<!-- replay
printf '%s\\n' 'schema = 8' '' '[project]' 'name = "acme"' 'default_branch = "main"' '' '[allocator]' \\
  'remote = ""' > .tessera/registries.toml
-->

```
$ tessr setup validate --worktree  # exits 1
written by hand
```
"""
"""A chapter whose hidden step writes the configuration's schema as `<schema>`, then one of schema 8, whose refusal
names the schema the build reads in `set schema = <n>`."""


@pytest.mark.runs_scripts
def test_ac586_the_replay_reads_the_placeholder_and_the_write_mode_writes_it_back(tmp_path: Path) -> None:
    """The replay reads `<schema>` as the build's schema number before it runs a step, so a configuration written
    with it validates; run with `--write`, it writes `<schema>` back where the run printed that number in
    `schema = <n>`, and a check run straight after passes."""
    folder = tmp_path / "guide"
    folder.mkdir()
    page = folder / "099-a-chapter.md"
    write_lf(page, PLACED)

    def tool(*argv: str) -> subprocess.CompletedProcess:
        return run_bounded([sys.executable, str(REPO / "tools/guide_replay.py"), "--directory", str(folder), *argv],
                           capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)

    wrote = tool("--write")
    assert wrote.returncode == 0, wrote
    text = page.read_text("utf-8")
    shown = text.rsplit("# exits 1\n", 1)[1]
    assert "set schema = <schema>" in shown and not STATED_SCHEMA.search(shown), text
    assert text.startswith(PLACED.split("```", 1)[0]), "the write mode rewrote a hidden step"
    again = tool()
    assert again.returncode == 0, again


def bumped_tree(root: Path) -> Path:
    """A copy of the tree under test and of its guide's replay, whose build reads the schema after this one: the number
    its constant, its schema file's name, that file's own statements of it and each configuration template the build
    writes from (`schema = <n>` in a TOML file of the package) give, as the bump's build carries them. The copied
    replay tool, which replays against the build beside it."""
    from tessr.config.config import SCHEMA_VERSION

    for rel in ("src/tessr", "tests/support", "tools"):
        shutil.copytree(REPO / rel, root / rel, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(REPO / "pyproject.toml", root / "pyproject.toml")
    config = root / "src/tessr/config/config.py"
    line = f"SCHEMA_VERSION = {SCHEMA_VERSION}\n"
    text = config.read_text("utf-8")
    assert text.count(line) == 1, "the build states its schema constant once"
    write_lf(config, text.replace(line, f"SCHEMA_VERSION = {SCHEMA_VERSION + 1}\n"))
    schema = root / f"src/tessr/config/schema/tessera-config-{SCHEMA_VERSION}.json"
    text = schema.read_text("utf-8")
    stated = [f'"$id": "tessera-config-{SCHEMA_VERSION}.json"', f"Tessera configuration, schema {SCHEMA_VERSION}",
              f'"schema": {{"type": "integer", "const": {SCHEMA_VERSION}}}']
    assert all(text.count(line) == 1 for line in stated), "the schema file states its number in three places"
    for line in stated:
        text = text.replace(line, line.replace(str(SCHEMA_VERSION), str(SCHEMA_VERSION + 1)))
    schema.unlink()
    write_lf(schema.with_name(f"tessera-config-{SCHEMA_VERSION + 1}.json"), text)
    for template in sorted((root / "src/tessr").rglob("*.toml")):
        lines = template.read_text("utf-8").split("\n")
        if f"schema = {SCHEMA_VERSION}" in lines:
            write_lf(template, "\n".join(f"schema = {SCHEMA_VERSION + 1}" if line == f"schema = {SCHEMA_VERSION}" else line
                                         for line in lines))
    return root / "tools/guide_replay.py"


BUMPED = """# A chapter

<!-- replay
git init -q -b main
mkdir -p .tessera docs/adr
printf '%s\\n' 'schema = <schema>' '' '[project]' 'name = "acme"' 'default_branch = "main"' '' '[allocator]' \\
  'remote = ""' '' '[registries.adr]' 'prefix = "ADR"' 'title = "Decisions"' 'counter_start = 1' '' \\
  '[registries.adr.storage]' 'kind = "directory"' 'path = "docs/adr"' > .tessera/registries.toml
git add . && git commit -q -m "Declare Tessera registries"
tessr setup converge > /dev/null
printf '\\n# No commit holds this line.\\n' >> .tessera/registries.toml
-->

```
$ tessr mint adr "Use a queue"
$ tessr check
$ tessr check --verbose
$ git add .
$ git commit -q -m "Use a queue"
$ tessr check
$ tessr check --json
$ tessr brief ADR-1
$ tessr brief ADR-1 --json
```

<!-- replay: shows head -1 .tessera/registries.toml -->

```
$ head -1 .tessera/registries.toml
```
"""
"""A chapter of what a bump may change on a page: the configuration's first line, the commit ids of a fixture whose
configuration states the schema, and the digest of the paths that differ from one; its outputs are written by a run."""


@pytest.mark.runs_scripts
def test_ac586_a_bump_changes_no_chapter(tmp_path: Path) -> None:
    """The page as this build's run writes it replays with no difference on the build of the next schema; the same page
    with this build's schema written as a number does not."""
    from tessr.config.config import SCHEMA_VERSION

    folder = tmp_path / "guide"
    folder.mkdir()
    page = folder / "099-a-chapter.md"
    write_lf(page, BUMPED)

    def tool(path: Path, *argv: str) -> subprocess.CompletedProcess:
        return run_bounded([sys.executable, str(path), "--directory", str(folder), *argv], capture_output=True,
                           encoding="utf-8", stdin=subprocess.DEVNULL)

    wrote = tool(REPO / "tools/guide_replay.py", "--write")
    assert wrote.returncode == 0, wrote
    text = page.read_text("utf-8")
    assert "\nschema = <schema>\n" in text and " 2 paths differ (" in text and "stamp: worktree " in text, text
    bumped = bumped_tree(tmp_path / "bumped")
    replayed = tool(bumped)
    assert replayed.returncode == 0, replayed.stdout + replayed.stderr
    write_lf(page, text.replace("<schema>", str(SCHEMA_VERSION)))
    stale = tool(bumped)
    assert stale.returncode == 1 and "E-CONFIG-SCHEMA" in stale.stdout + stale.stderr, stale
