"""Shell completion (ADR-31): AC-356 to AC-365. `tessr system completion <shell>` prints a script that holds no
candidate; `tessr system complete -- <word>…` answers each Tab from the parser that parses the command line, or from
one engine read within 1 000 ms.

Every expected line is written out from the criteria, never computed by the rule under test; the descriptions of
commands and options are read from the command table and the parser, which the criteria name as their source. The
shells are driven as a person types: bash on a pseudo-terminal (`support.shells`); zsh and fish where the machine
holds them, else the test says which shell it could not run."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from support.check import shim
from support.doorengine import FakeEngine, engine_running, held_engine, wait_for_engine
from support.shells import InteractiveBash, bash_found
from support.terminal import POSIX_ONLY, run as run_streams
from support.unprinted import own_fields
from support.world import SRC, WAIT_SECONDS, World, path_first, run_bounded, write_lf, write_sitecustomize
from tessr.doors import cli, completion

CONFIG = ".tessera/registries.toml"
SIX, THIRTEEN, AC_ONE = "ADR-6", "ADR-13", "AC-1"
GLOBAL = "TERM"
"""The fixture's global registry's prefix: its numbers are written from it, so that no line of this file writes a
number of Tessera's own Lexicon, which is cited by its names alone."""
"""The fixture's ids whose sections and files the tests name, held whole here so that a section of the fixture's `ADR-6`
or a file named after an id is never read as a Citation of Tessera's own records."""
IDS_REGISTRIES = """\
schema = 15

[project]
name = "completion"
default_branch = "main"

[allocator]
remote = ""

[global]
key = "lexicon"
prefix = "TERM"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[registries.ac]
prefix = "AC"
title = "Acceptance criteria"
counter_start = 1

[registries.ac.storage]
kind = "directory"
path = "docs/ac"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""
ADR_6 = "# ADR-6 — Six\n\n## 1. One\n\nBody.\n\n## 2. Two\n\n### 2.1. Two one\n\nBody.\n\n## 10. Ten\n\nBody.\n"
LEXICON = ("| Name | Aliases | Meaning |\n|---|---|---|\n"
           "| Desired state | desired | The configuration as committed on the default branch. |\n")
MEANING = "The configuration as committed on the default branch."


def ok(result, what: str):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"
    return result


def ids_world(world: World, name: str = "ids", reverse: bool = False) -> Path:
    """AC-361's fixture, in Local mode: `adr`, `ADR-1` to `ADR-12`, `ADR-3` retired, `ADR-4` released, `ADR-6` with
    sections 1, 2, 2.1 and 10; `ac`; the global registry `lexicon` declaring `Desired state` with alias `desired`;
    branches `main` and `topic`, tag `v1`; its engine warm. With `reverse`, its files are created in the reverse
    order."""
    repo = world.repo(name)
    files = {CONFIG: IDS_REGISTRIES,
             **{f"docs/adr/ADR-{number}.md": f"# ADR-{number} — Decision {number}\n\nBody.\n"
                for number in (1, 2, 3, 5, 7, 8, 9, 10, 11, 12)},
             f"docs/adr/{SIX}.md": ADR_6, f"docs/ac/{AC_ONE}.md": "# AC-1 — One\n\nBody.\n",
             "docs/lexicon.md": "| Name | Aliases | Meaning |\n|---|---|---|\n"}
    for path in (reversed(files) if reverse else files):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, files[path])
    world.commit_all(repo, "documents")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    plan = ok(world.tessr(repo, "ledger", "reset", "adr", "--unknown", "released", "--plan"), "reset plan")
    digest = next(line.split()[1] for line in plan.out.splitlines() if line.startswith("digest "))
    ok(world.tessr(repo, "ledger", "reset", "adr", "--unknown", "released", "--confirm", "adr", "--digest", digest),
       "reset")
    ok(world.tessr(repo, "retire", "ADR-3", "--force", "--reason", "withdrawn for the fixture"), "retire")
    ok(world.tessr(repo, "mint", "lexicon", "Desired state", "--alias", "desired"), "mint")
    write_lf(repo / "docs/lexicon.md", LEXICON)
    world.commit_all(repo, "the name's meaning")
    world.git(repo, "branch", "topic")
    world.git(repo, "tag", "v1")
    ok(world.tessr(repo, "status"), "status")
    return repo


def complete(world: World, cwd: Path, *words: str, env: dict[str, str] | None = None, separator: bool = True
             ) -> subprocess.CompletedProcess:
    argv = [sys.executable, "-m", "tessr", "system", "complete", *(["--"] if separator else []), *words]
    return run_bounded(argv, cwd=cwd, env={**world.env, **(env or {})}, capture_output=True)


COMPLETION_DEADLINE_SHIM = """import tessr.doors.completion
tessr.doors.completion.DEADLINE_SECONDS = {seconds!r}
"""
"""A `sitecustomize` giving the callback a deadline of `WAIT_SECONDS` in place of its one second (ADR-31.2.7)."""


def unhurried(world: World) -> dict[str, str]:
    """The environment that loads `COMPLETION_DEADLINE_SHIM` into a callback of `world`: a test of what a completion
    prints reads it with the deadline lifted, so a loaded machine changes how long the callback takes and never what
    the test reads (AC-363)."""
    directory = world.root / "unhurried-completion"
    directory.mkdir(exist_ok=True)
    write_sitecustomize(directory, COMPLETION_DEADLINE_SHIM.format(seconds=float(WAIT_SECONDS)))
    return {"PYTHONPATH": path_first(directory, str(SRC))}


def answered(world: World, cwd: Path, *words: str) -> tuple[str, list[tuple[str, str, str]]]:
    """The callback's first line and its candidates, read with its deadline lifted (`unhurried`), after checking it
    exited 0 with nothing on standard error."""
    proc = complete(world, cwd, *words, env=unhurried(world))
    assert (proc.returncode, proc.stderr) == (0, b""), f"{words}: exit {proc.returncode}, stderr {proc.stderr!r}"
    first, *lines = proc.stdout.decode("utf-8").split("\n")[:-1]
    return first, [tuple(line.split("\t")) for line in lines]


def candidates(world: World, cwd: Path, *words: str) -> list[str]:
    first, found = answered(world, cwd, *words)
    assert first.split(" ")[0] == "words", f"{words}: first line {first!r}"
    return [line[0] for line in found]


def table_line(*path: str) -> str:
    """The line `tessr help --all` prints for a command, read from the command table."""
    commands = [command for _, listed in cli.COMMANDS for command in listed]
    for name in path:
        command = next(each for each in commands if each.name == name)
        commands = list(command.subcommands)
    return command.line


def test_ac356_system_lists_completion_and_complete_and_its_line_names_shells(world: World, tmp_path: Path) -> None:
    """AC-356: the short help's `system` line names shells; `help --all` and `system -h` list `completion` and
    `complete` with their table lines; their helps print; the misplaced words are refused `E-CLI-USAGE`."""
    short = ok(world.tessr(tmp_path, "help"), "help").out.splitlines()
    assert "  system     what editors, agents, shells, the commit hook and CI run" in short, short
    every = ok(world.tessr(tmp_path, "help", "--all"), "help --all").out.splitlines()
    at = every.index("    completion  " + table_line("system", "completion"))
    assert every[at + 1] == "    complete    " + table_line("system", "complete"), every
    assert all(len(line) <= 79 for line in every), [line for line in every if len(line) > 79]
    system = ok(world.tessr(tmp_path, "system", "-h"), "system -h").out.splitlines()
    assert "  completion  " + table_line("system", "completion") in system, system
    assert "  complete    " + table_line("system", "complete") in system, system
    for words in (("system", "completion", "-h"), ("system", "complete", "-h")):
        ok(world.tessr(tmp_path, *words), " ".join(words))
    for words in (("completion", "bash"), ("complete",), ("setup", "completion", "bash"),
                  ("system", "completion", "bash", "--json")):
        refused = world.tessr(tmp_path, *words)
        assert refused.code == 1 and "E-CLI-USAGE" in refused.err + refused.out, (words, refused.err, refused.out)


def test_ac357_completion_prints_a_script_with_no_repository_no_engine_and_no_git(world: World,
                                                                                  tmp_path: Path) -> None:
    """AC-357: outside any working tree, each shell's script on a pipe, nothing on standard error, the same bytes
    twice, no git run and no engine; the script names no command of `tessr` but `system complete --`."""
    logged = tmp_path / "git.log"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_lf(bin_dir / "git", f"#!/bin/sh\necho \"$@\" >> {logged}\nexit 1\n")
    (bin_dir / "git").chmod(0o755)
    env = {"PATH": f"{bin_dir}{os.pathsep}{world.env['PATH']}"}
    for shell in cli.SHELLS:
        runs = [run_bounded([sys.executable, "-m", "tessr", "system", "completion", shell], cwd=tmp_path,
                            env={**world.env, **env}, capture_output=True) for _ in range(2)]
        assert all(proc.returncode == 0 and proc.stdout and proc.stderr == b"" for proc in runs), (shell, runs)
        assert runs[0].stdout == runs[1].stdout, f"{shell}: two runs printed different scripts"
        script = runs[0].stdout.decode("utf-8")
        named = {line.strip() for line in script.splitlines() if "tessr " in line and "complete --" not in line
                 and not line.lstrip().startswith(("#", "complete ", "compdef ")) and "tessr: completion needs" not in line}
        assert named == set(), f"{shell}: the script names tessr outside its callback: {named}"
    assert not logged.exists(), f"git ran: {logged.read_text('utf-8')}"
    assert not (tmp_path / ".git").exists()
    for words in (("powershell",), (), ("bash", "zsh")):
        refused = run_bounded([sys.executable, "-m", "tessr", "system", "completion", *words], cwd=tmp_path,
                              env=world.env, capture_output=True)
        assert refused.returncode == 1 and refused.stdout == b"" and b"E-CLI-USAGE" in refused.stderr, (words, refused)
    helped = ok(world.tessr(tmp_path, "system", "completion", "-h"), "completion -h").out
    flat = " ".join(helped.split())
    for line in completion.LOADING.values():
        assert line in flat, f"the help does not name {line!r}:\n{helped}"


@POSIX_ONLY
def test_ac357_on_a_terminal_it_names_the_line_that_loads_it_which_runs_twice_harmlessly(world: World,
                                                                                         tmp_path: Path) -> None:
    """AC-357: with standard output a terminal, the script then the notice and its `next:` on standard error; the
    bash line, run twice with a fresh home, leaves one loading line, and a new shell completes `tessr sys`."""
    shown = run_streams(world, tmp_path, "system", "completion", "bash", stdout="tty", stderr="pipe")
    assert shown.code == 0 and shown.out.decode("utf-8").replace("\r\n", "\n") == completion.BASH, shown.shown()
    assert shown.err.decode("utf-8").splitlines() == [
        "tessr: notice[completion]: load it in every new shell, and in this one:",
        f"  next: {completion.LOADING['bash']}"], shown.shown()
    if bash_found() is None:
        pytest.skip("bash 4.4 or later is not on this machine")
    home = tmp_path / "fresh-home"
    home.mkdir()
    env = {**world.env, **shim(tmp_path), "HOME": str(home)}
    for _ in range(2):
        loaded = run_bounded([bash_found(), "--norc", "-c", completion.LOADING["bash"]], cwd=tmp_path, env=env,
                             capture_output=True)
        assert loaded.returncode == 0, loaded
    assert (home / ".bashrc").read_text("utf-8").splitlines() == ["source <(tessr system completion bash)"]
    shell = InteractiveBash(tmp_path, env, "source ~/.bashrc")
    try:
        assert shell.tab("tessr sys").line == "tessr system "
    finally:
        shell.close()


def test_ac357_init_and_setup_agents_never_name_completion(world: World, tmp_path: Path) -> None:
    """AC-357: in a repository where `tessr init` and `tessr setup agents` complete their work, neither prints
    `completion`, nor writes outside the repository."""
    repo = world.repo("initialised")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/0001-first.md", "# First\n")
    world.commit_all(repo, "documents")
    home = Path(world.env["HOME"])
    before = sorted(path.relative_to(home) for path in home.rglob("*"))
    for words in (("init", "--defaults"), ("setup", "agents")):
        done = world.tessr(repo, *words, env=shim(tmp_path))
        assert "completion" not in done.out + done.err, (words, done.out, done.err)
    assert sorted(path.relative_to(home) for path in home.rglob("*")) == before, "init or setup agents wrote home"


def test_ac358_one_fixed_format_exit_0_and_nothing_on_standard_error_whatever_the_words(world: World,
                                                                                        tmp_path: Path) -> None:
    """AC-358: `sys` answers its one line; `''` lists every command, `help` last; every answer's first line is a mode
    and each candidate line has its three fields; the listed hostile word lists exit 0 silently."""
    repo = ids_world(world)
    for cwd in (repo, tmp_path):
        first, found = answered(world, cwd, "sys")
        assert (first, found) == ("words", [("system", "word", table_line("system"))]), (cwd, first, found)
        first, found = answered(world, cwd, "")
        assert first == "words" and [line[0] for line in found] == [
            command.name for _, listed in cli.COMMANDS for command in listed] + ["help"], found
    hostile = [(), ("",), ("frob", ""), ("--json",), ("-h",), ("system", "complete", "--", ""), ("brief", "ADR-"),
               ("mint", '"unterminated'), ("x" * 10_000,), ("status", "--offset", "x", "")]
    for words in hostile:
        for cwd in (repo, tmp_path):
            proc = complete(world, cwd, *words)
            first = proc.stdout.split(b"\n", 1)[0].split(b" ")[0]
            assert proc.returncode == 0 and proc.stderr == b"" and first in (b"words", b"files", b"folders",
                                                                             b"unanswered"), (words, proc)
            lines = proc.stdout.decode("utf-8").split("\n")[1:-1]
            assert all(len(line.split("\t")) == 3 and line.split("\t")[1] in ("word", "stem") for line in lines), lines
    invalid = run_bounded([sys.executable, "-m", "tessr", "system", "complete", "--", b"\xff\xfe".decode(
        "utf-8", "surrogateescape")], cwd=tmp_path, env=world.env, capture_output=True)
    assert invalid.returncode == 0 and invalid.stderr == b"" and invalid.stdout.startswith(b"words"), invalid
    assert complete(world, tmp_path, "sys", separator=False).stdout == complete(world, tmp_path, "sys").stdout
    refused = complete(world, tmp_path, "--frob", separator=False)
    assert refused.returncode == 1 and b"E-CLI-USAGE" in refused.stderr, refused


def test_ac358_an_unreadable_configuration_and_a_title_with_a_tab(world: World) -> None:
    """AC-358: `brief ''` with the configuration unreadable answers a mode and exits 0; a Registry title holding a
    tab is described with a space in its place."""
    repo = ids_world(world)
    shown = completion.Answer("words", None, (("adr", "word", "Architecture\tdecision\nrecords"),)).text()
    assert shown == "words\nadr\tword\tArchitecture decision records\n", shown
    write_lf(repo / CONFIG, "schema = 15\n[project\n")
    world.commit_all(repo, "an unreadable configuration")
    first, _ = answered(world, repo, "brief", "")
    assert first.split(" ")[0] in ("words", "unanswered"), first


STATIC = {
    ("sys",): ["system"],
    ("s",): ["setup", "status", "sync", "system"],
    ("system", ""): ["mcp", "lsp", "hint", "graph", "identity", "engine", "index", "fetch", "pre-commit",
                     "pre-merge-commit", "post-merge", "post-rewrite", "completion", "complete"],
    ("system", "engine", "s"): ["status", "stop"],
    ("fix", ""): ["renumber", "confirm", "name"],
    ("help", "sys"): ["system"],
    ("help", ""): ["init", "setup", "mint", "check", "fix", "brief", "find", "status", "explain", "sync", "retire",
                   "adopt", "relink", "resolve", "draft", "registry", "ledger", "kb", "system"],
    ("help", "system", "en"): ["engine"],
    ("-",): ["--help", "--version"],
    ("-", ""): [],
    ("help", "-"): ["--all"],
    ("check", "-h", ""): [],
    ("frob", ""): [],
    ("setup", "frob", ""): [],
}
"""AC-359's static positions, as the criterion writes them."""
CHECK_OPTIONS = ["--changed", "--code", "--color", "--debt", "--fetched", "--help", "--json", "--path", "--propose",
                 "--tree", "--verbose", "--was"]
"""`check`'s options in byte order: AC-359's list, with `--code` and `--path`, which ADR-32.2.10 added after it,
`--debt`, which AC-390 added, and `--was`, which ADR-8.2 added."""


def test_ac359_groups_commands_and_options_complete_by_prefix_from_the_parser(world: World, tmp_path: Path) -> None:
    for words, expected in STATIC.items():
        assert candidates(world, tmp_path, *words) == expected, (words, candidates(world, tmp_path, *words))
    first, found = answered(world, tmp_path, "system", "engine", "s")
    assert found == [("status", "word", table_line("system", "engine", "status")),
                     ("stop", "word", table_line("system", "engine", "stop"))], found
    parser = cli._parser().commands["check"]
    helps = {completion._long(action): action.help for action in parser._actions if action.option_strings}
    for words in (("check", "--"), ("check", "")):
        first, found = answered(world, tmp_path, *words)
        assert found == [(option, "word", helps[option]) for option in CHECK_OPTIONS], (words, found)
    assert "--alias" in candidates(world, tmp_path, "mint", "adr", "--alias", "x", "--")
    assert "--code" in candidates(world, tmp_path, "check", "--code", "E-CITE-UNKNOWN", "--")
    assert "--path" in candidates(world, tmp_path, "check", "--path", "docs", "--")
    assert "--json" not in candidates(world, tmp_path, "check", "--json", "--")


def test_ac359_a_command_added_to_the_table_completes_with_no_other_edit(monkeypatch) -> None:
    added = cli.Command("frobnicate", "a command of a test build")
    sections = tuple((heading, commands + ((added,) if heading == "Now and then" else ()))
                     for heading, commands in cli.COMMANDS)
    monkeypatch.setattr(cli, "COMMANDS", sections)
    root = cli._parser()
    frob = root.commands["frobnicate"]
    frob.add_argument("--mode", choices=["fast", "slow"], kind=cli.CHOICE)
    frob.add_argument("speed", choices=["one", "two"], kind=cli.CHOICE)

    def static(*words: str) -> list[str]:
        return [line[0] for line in completion.static(root, completion.walk(root, list(words))).candidates]

    assert static("frob") == ["frobnicate"]
    assert static("frobnicate", "--m") == ["--mode"]
    assert static("frobnicate", "--mode", "") == ["fast", "slow"]
    assert static("frobnicate", "") == ["one", "two"]


def test_ac359_an_operand_or_valued_option_with_no_kind_fails_the_build() -> None:
    parser = cli._parser().commands["check"]
    with pytest.raises(ValueError, match=r"tessr check: --frob is declared with no completion kind"):
        parser.add_argument("--frob", help="a test option")
    with pytest.raises(ValueError, match=r"tessr check: operand is declared with no completion kind"):
        parser.add_argument("operand")
    with pytest.raises(ValueError, match=r"tessr check: --pick is declared a choice with no values"):
        parser.add_argument("--pick", kind=cli.CHOICE, help="a test option")


KINDS = {
    "choice": {"tessr init --preset", "tessr system completion shell", "tessr system mcp action",
               "tessr system hint --hook", "tessr ledger reset --unknown", "tessr brief --list", "--color",
               "tessr setup declare --candidates", "tessr find --kind", "tessr find --order",
               "tessr system post-rewrite word"},
    "code": {"tessr check --code"},
    "files": {"tessr adopt paths", "tessr relink path", "tessr check --propose", "tessr check --path", "tessr mint --in",
              "tessr registry move --path", "tessr setup agents --edit", "tessr setup agents --leave",
              "tessr setup declare --debt", "tessr setup declare --fix", "tessr setup declare --history",
              "tessr setup declare --exclude", "tessr setup declare --record", "tessr kb export --policy",
              "tessr kb export --out", "tessr kb text file", "tessr kb verify file",
              "tessr kb verify --trust", "tessr kb import file", "tessr kb merge --out"},
    "folders": {"tessr setup declare path", "tessr kb import --kb", "tessr system mcp --kb", "tessr kb merge folder",
                "tessr system engine status --kb", "tessr system engine stop --kb"},
    "registry": {"tessr status registry", "tessr mint registry", "tessr setup detect registries",
                 "tessr registry move registry", "tessr registry migrate registry", "tessr ledger reset registry",
                 "tessr setup converge --new-ledger", "tessr find registry"},
    "entry": {"tessr retire id", "tessr relink id", "tessr ledger restore id"},
    "address": {"tessr resolve address", "tessr fix confirm addresses"},
    "term": {"tessr brief term", "tessr retire --by"},
    "name": {"tessr retire --name", "tessr fix name names", "tessr ledger restore --name"},
    "pair": {"tessr fix renumber pairs"},
    "tree": {"--tree"},
    "revision": {"tessr setup horizon commit", "tessr check --was", "tessr fix --was", "tessr fix renumber --was"},
    "explained": {"tessr explain word"},
}
"""ADR-31.2.5's operands, kind by kind; `every --color` and `every --tree` written as the option alone. Every other
operand and valued option is `none`."""


def test_ac359_every_operand_and_valued_option_has_the_kind_the_decision_record_states() -> None:
    root = cli._parser()
    found: dict[str, set[str]] = {}
    pending = [root]
    while pending:
        parser = pending.pop()
        pending.extend(parser.commands.values())
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction) or action.option_strings and action.nargs == 0:
                continue
            name = completion._long(action) if action.option_strings else action.dest
            shared = name in ("--color", "--tree")
            found.setdefault(action.completion, set()).add(name if shared else f"{parser.location()} {name}")
    assert {kind: names for kind, names in found.items() if kind != "none"} == KINDS, found


CLOSED = {
    ("init", "--preset", ""): ["decisions", "planning", "full"],
    ("init", "--preset=p"): ["--preset=planning"],
    ("check", "--color", ""): ["auto", "always", "never"],
    ("system", "completion", ""): ["bash", "zsh", "fish"],
    ("system", "mcp", ""): ["close", "open", "status"],
    ("system", "hint", "--hook", ""): ["claude-code"],
    ("ledger", "reset", "adr", "--unknown", ""): ["released"],
    ("brief", "ADR-1", "--list", ""): ["cites", "cited-by", "outside-policy"],
    ("setup", "declare", "docs", "--candidates", ""): ["named", "numbered", "all"],
}
SHELL_PATHS = {("adopt", ""): "files", ("adopt", "a.md", ""): "files", ("relink", "ADR-1", ""): "files",
               ("check", "--propose", ""): "files", ("mint", "lexicon", "x", "--in", ""): "files",
               ("registry", "move", "adr", "--path", ""): "files", ("check", "--path", ""): "files",
               ("setup", "declare", ""): "folders", ("setup", "declare", "docs/adr", "--debt", ""): "files",
               ("setup", "declare", "docs/adr", "--fix", ""): "files",
               ("setup", "declare", "docs/adr", "--history", ""): "files",
               ("setup", "declare", "docs/adr", "--exclude", ""): "files"}
NOTHING_WORDS = [("mint", "adr", ""), ("retire", "ADR-1", "--reason", ""), ("status", "adr", "--offset", ""),
                 ("ledger", "reset", "adr", "--confirm", ""), ("ledger", "reset", "adr", "--digest", ""),
                 ("ledger", "reset", "adr", "--include", ""), ("ledger", "reset", "adr", "--floor", ""),
                 ("ledger", "purge", ""), ("system", "hint", "")]


def test_ac360_closed_sets_paths_and_no_fallback(world: World, tmp_path: Path) -> None:
    for words, expected in CLOSED.items():
        assert candidates(world, tmp_path, *words) == expected, words
    first, found = answered(world, tmp_path, "system", "mcp", "")
    assert [line[2] for line in found] == [line for _, line in cli.MCP.actions], found
    for words, mode in SHELL_PATHS.items():
        assert answered(world, tmp_path, *words) == (mode, []), words
    for words in NOTHING_WORDS:
        assert answered(world, tmp_path, *words) == ("words", []), words


def test_ac360_check_code_completes_the_catalogs_codes_with_no_engine(world: World, tmp_path: Path) -> None:
    """AC-360: `tessr check --code E-CITE-` proposes every code of the build's catalog that begins with `E-CITE-`, in
    code order, each described by the first sentence of its meaning, and no family; with no engine and outside any
    repository. `--code=E-CITE-U` writes each as `--code=<code>`."""
    from tessr.foundation.errors import CATALOG

    first, found = answered(world, tmp_path, "check", "--code", "E-CITE-")
    codes = sorted(code for code in CATALOG if code.startswith("E-CITE-"))
    assert first == "words" and [line[0] for line in found] == codes, found
    assert all(line[1] == "word" and CATALOG[line[0]].meaning.startswith(line[2].rstrip("."))
               and line[2].endswith(".") and ". " not in line[2] for line in found), found
    assert not any("*" in line[0] for line in found), found
    assert candidates(world, tmp_path, "check", "--code=E-CITE-U") == ["--code=E-CITE-UNKNOWN"]
    every = candidates(world, tmp_path, "check", "--code", "")
    assert len(every) <= 200 and all(any(code.startswith(shown) for shown in every) for code in CATALOG) and \
        all(any(code.startswith(shown) for code in CATALOG) for shown in every), \
        f"with no word typed, every code of the catalog continues one of at most 200 candidates: {every}"
    assert (sorted(every) == sorted(CATALOG)) is (len(CATALOG) <= 200), \
        f"a catalog of {len(CATALOG)} codes is listed whole up to 200 codes, by its continuations past them: {every}"


def test_ac360_more_than_200_codes_answer_their_continuations(monkeypatch) -> None:
    """AC-360: a catalog holding more than 200 codes is listed by its continuations."""
    from tessr.foundation.errors import CATALOG, Code

    many = {**CATALOG, **{f"E-ZZ-{n:03}": Code(1, "A test code. Its second sentence.", "README.md")
                          for n in range(300)}}
    monkeypatch.setattr(completion, "CATALOG", many)
    shown = [line[0] for line in completion._codes("", "E-").candidates]
    assert len(shown) <= 200 and "E-Z" in shown, shown
    zz = completion._codes("", "E-ZZ-").candidates
    assert [line[0] for line in zz] == ["E-ZZ-0", "E-ZZ-1", "E-ZZ-2"], zz
    assert zz[0] == ("E-ZZ-0", "stem", "100 more"), zz


def test_ac361_keys_ids_sections_names_and_revisions_from_one_engine_read(world: World) -> None:
    repo = ids_world(world)
    first, found = answered(world, repo, "brief", "AD")
    assert first.startswith("words worktree:") and len(first.split(" ")) == 3, first
    assert found == [("ADR-", "stem", "Architecture decision records")], found
    first, found = answered(world, repo, "brief", "ADR-")
    assert [line[0] for line in found] == [f"ADR-{n}" for n in (1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12)], found
    assert dict((line[0], line[2]) for line in found)["ADR-3"] == "retired: Decision 3", found
    assert dict((line[0], line[2]) for line in found)["ADR-7"] == "Decision 7", found
    assert candidates(world, repo, "brief", "ADR-1") == ["ADR-1", "ADR-10", "ADR-11", "ADR-12"]
    first, found = answered(world, repo, "brief", "ADR-6.")
    assert [line[:2] for line in found] == [(f"{SIX}.1", "word"), (f"{SIX}.2", "word"), (f"{SIX}.10", "word")], found
    assert candidates(world, repo, "resolve", f"{SIX}.2.") == [f"{SIX}.2.1"]
    assert answered(world, repo, "resolve", "ADR-6")[1] == [("ADR-6", "word", "Six"), ("ADR-6.", "stem", "3 more")]
    assert candidates(world, repo, "resolve", "ADR-3.") == []
    for words in (("retire", ""), ("relink", "")):
        assert candidates(world, repo, *words) == ["AC-", "ADR-"], words
    assert candidates(world, repo, "brief", "T") == []
    first_name = GLOBAL + "-1"
    for words in (("brief", f"{GLOBAL}-"), ("brief", first_name), ("retire", f"{GLOBAL}-"),
                  ("fix", "renumber", f"{GLOBAL}-")):
        assert answered(world, repo, *words)[1] == [], words
    assert first_name in ok(world.tessr(repo, "status", "lexicon"), "status lexicon").out
    assert candidates(world, repo, "retire", "ADR-6.") == []
    assert answered(world, repo, "brief", "D")[1] == [("Desired state", "word", MEANING)]
    assert answered(world, repo, "brief", "d")[1] == [("desired", "word", "alias of Desired state")]
    assert candidates(world, repo, "brief", "") == ["AC-", "ADR-", "Desired state", "desired"]
    assert candidates(world, repo, "retire", "--name", "") == ["Desired state", "desired"]
    assert [line[:2] for line in answered(world, repo, "fix", "renumber", "ADR-6.")[1]] == [
        (f"{SIX}.1", "stem"), (f"{SIX}.2", "stem"), (f"{SIX}.10", "stem")]
    assert candidates(world, repo, "fix", "renumber", f"{SIX}.9={SIX}.") == [
        f"{SIX}.9={SIX}.1", f"{SIX}.9={SIX}.2", f"{SIX}.9={SIX}.10"]
    assert answered(world, repo, "fix", "renumber", f"{SIX}.9=")[1] == [
        (f"{SIX}.9=AC-", "stem", "Acceptance criteria"), (f"{SIX}.9=ADR-", "stem", "Architecture decision records"),
        (f"{SIX}.9=-", "word", "a section dropped on purpose")]
    for words in (("status", ""), ("mint", ""), ("setup", "detect", "adr", "")):
        assert answered(world, repo, *words)[1] == [("ac", "word", "Acceptance criteria"),
                                                    ("adr", "word", "Architecture decision records"),
                                                    ("lexicon", "word", "Names")], words
    assert candidates(world, repo, "check", "--tree", "") == ["default", "worktree", "staged", "HEAD", "main", "topic",
                                                              "v1"]
    assert candidates(world, repo, "brief", "ADR-1", "--tree", "t") == ["topic"]
    assert candidates(world, repo, "setup", "horizon", "") == ["HEAD", "main", "topic", "v1"]


def test_ac361_the_shells_ids_are_the_editors_for_the_same_text(world: World) -> None:
    """AC-361: for `ADR-`, `ADR-1`, `ADR-6.` and `ADR-6.2.`, the shell's candidates and descriptions are, in order,
    the Address the editor's completion inserts at the end of a line holding that text and the title it shows."""
    repo = ids_world(world)
    from tessr.doors.client import Client

    client = Client(repo)
    for text in ("ADR-", "ADR-1", "ADR-6.", "ADR-6.2."):
        _, editor = client.request("POST", "/v1/complete", {"path": f"docs/ac/{AC_ONE}.md", "line": 3, "character": len(text),
                                                            "overlay": {f"docs/ac/{AC_ONE}.md": f"# AC-1 — One\n\n{text}"}})
        expected = [(item["label"], (f"retired: {item['title']}" if item["retired"] else item["title"] or ""))
                    for item in editor["items"] if item["label"].startswith(text)]
        _, found = answered(world, repo, "brief", text)
        shown = [(line[0], line[2]) for line in found if line[1] == "word"]
        assert shown == expected, (text, shown, expected)


def test_ac361_one_request_per_tab(monkeypatch, tmp_path: Path) -> None:
    """AC-361: the callback sends exactly one `POST /v1/complete`, with `kind` and `word`, for an engine kind."""
    (tmp_path / ".tessera").mkdir()
    write_lf(tmp_path / CONFIG, IDS_REGISTRIES)
    (tmp_path / ".git").mkdir()
    sent = []

    class Counting:
        def __init__(self, worktree):
            pass

        def glance(self, method, path, body, deadline):
            sent.append((method, path, body))
            return 200, {"coordinate": {"tree": "worktree", "head": "0" * 40, "digest": None},
                         "ledger_digest": "0" * 12, "candidates": [["ADR-1", "word", "One"]]}

    import tessr.doors.client as client

    monkeypatch.setattr(client, "Client", Counting)
    monkeypatch.chdir(tmp_path)
    shown = completion.answer(["brief", "ADR-"], time.monotonic()).text()
    assert sent == [("POST", "/v1/complete", {"kind": "term", "word": "ADR-"})], sent
    assert shown == f"words worktree:{'0' * 40} {'0' * 12}\nADR-1\tword\tOne\n", shown


BIG = """\
schema = 15

[project]
name = "continuations"
default_branch = "main"

[allocator]
remote = ""

[registries.ac]
prefix = "AC"
title = "Acceptance criteria"
counter_start = 1

[registries.ac.storage]
kind = "file"
path = "docs/ac.md"

[registries.ac.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[registries.x]
prefix = "X"
title = "Many"
counter_start = 1

[registries.x.storage]
kind = "file"
path = "docs/x.md"

[registries.x.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""


def big_world(world: World) -> Path:
    """AC-362's fixture: `AC-1` to `AC-355`, `AC-2` released, `X-1` to `X-1000`, its engine warm."""
    repo = world.repo("big")
    (repo / ".tessera").mkdir()
    write_lf(repo / CONFIG, BIG)
    (repo / "docs").mkdir()
    write_lf(repo / "docs/ac.md", "# Criteria\n\n" + "".join(f"## AC-{n} — Criterion {n}\n\n" for n in range(1, 356)
                                                               if n != 2))
    write_lf(repo / "docs/x.md", "# Many\n\n" + "".join(f"## X-{n} — Item {n}\n\n" for n in range(1, 1001)))
    world.commit_all(repo, "rows")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    plan = ok(world.tessr(repo, "ledger", "reset", "ac", "--unknown", "released", "--plan"), "reset plan")
    digest = next(line.split()[1] for line in plan.out.splitlines() if line.startswith("digest "))
    ok(world.tessr(repo, "ledger", "reset", "ac", "--unknown", "released", "--confirm", "ac", "--digest", digest),
       "reset")
    ok(world.tessr(repo, "status"), "status")
    return repo


def test_ac362_more_than_200_candidates_answer_their_continuations(world: World) -> None:
    repo = big_world(world)
    _, found = answered(world, repo, "brief", "AC-")
    assert [line[0] for line in found] == [f"AC-{n}" for n in range(1, 10)], found
    assert found[1] == ("AC-2", "stem", "110 more"), found
    assert all(line[1] == "word" and line[2] == f"Criterion {line[0][3:]}" for i, line in enumerate(found) if i != 1)
    _, found = answered(world, repo, "brief", "AC-1")
    assert [line[0] for line in found] == ["AC-1", *(f"AC-{n}" for n in range(10, 20)),
                                            *(f"AC-{n}" for n in range(100, 200))], found
    assert candidates(world, repo, "brief", "X-") == [f"X-{n}" for n in range(1, 10)]
    assert candidates(world, repo, "brief", "X-1") == ["X-1", *(f"X-{n}" for n in range(10, 20)),
                                                        *(f"X-{n}" for n in range(100, 200)), "X-1000"]
    for word in ("", "AC-", "AC-2", "X-", "X-1", "X-10"):
        _, found = answered(world, repo, "brief", word)
        assert len(found) <= 200, (word, len(found))


def test_ac362_continuation_rule() -> None:
    """AC-362: the shared prefix of a continued answer is never longer than the candidates', each continuation counted
    once, a continuation that is a candidate keeping its line."""
    from tessr.foundation.continuation import continued

    many = [(f"A{n}", "word", f"t{n}") for n in range(1, 300)]
    lines = continued(many)
    assert [line[0] for line in lines] == [f"A{n}" for n in range(1, 10)], lines
    assert lines[0] == ("A1", "word", "t1") and lines[1] == ("A2", "word", "t2"), lines
    few = many[:200]
    assert continued(few) == few


def test_ac363_no_engine_answers_unanswered_within_the_deadline_and_starts_one(world: World, tmp_path: Path) -> None:
    repo = ids_world(world)
    world.tessr(repo, "system", "engine", "stop")
    released = tmp_path / "released"
    try:
        started = time.monotonic()
        proc = complete(world, repo, "brief", "ADR-", env=held_engine(tmp_path / "held", released))
        took = time.monotonic() - started
    finally:
        released.touch()
    assert proc.stdout == b"unanswered\n" and proc.returncode == 0 and proc.stderr == b"", proc
    assert took >= 0, "the callback has exited while the engine it requested is held, before it serves"
    wait_for_engine(repo)
    assert candidates(world, repo, "brief", "ADR-")[:2] == ["ADR-1", "ADR-2"]


def test_ac363_an_engine_that_does_not_answer_is_unanswered_by_the_deadline(world: World) -> None:
    repo = ids_world(world)
    world.tessr(repo, "system", "engine", "stop")
    with FakeEngine(repo, 200, {"candidates": []}, held=True, hangup=True) as engine:
        try:
            started = time.monotonic()
            proc = complete(world, repo, "brief", "ADR-")
            took = time.monotonic() - started
        finally:
            engine.release.set()
    assert proc.stdout == b"unanswered\n" and proc.returncode == 0 and proc.stderr == b"", proc
    assert took >= completion.DEADLINE_SECONDS - TICK_SECONDS, f"the callback exited {took:.3f} s after its spawn"
    assert [own_fields(body) for body in engine.asked] == [{"kind": "term", "word": "ADR-"}], engine.asked


TICK_SECONDS = 0.016
"""The margin a deadline read on the monotonic clock is granted: Windows' `time.monotonic` ticks every 15.6 ms."""


def test_ac363_the_deadline_counts_from_the_door_s_start(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """The door called in this process with a start 1 000 ms old sends nothing to an engine that answers at once; with
    the instant of the call as its start, that engine receives the door's request (ADR-31.2.7)."""
    repo = ids_world(world)
    world.tessr(repo, "system", "engine", "stop")
    monkeypatch.chdir(repo)
    with FakeEngine(repo, 200, {"candidates": [], completion.UNANSWERED: True}) as engine:
        old = completion.answer(["brief", "ADR-"], time.monotonic() - completion.DEADLINE_SECONDS)
        assert old.mode == completion.UNANSWERED_MODE and engine.asked == [], (old, engine.asked)
        completion.answer(["brief", "ADR-"], time.monotonic())
        assert [own_fields(body) for body in engine.asked] == [{"kind": "term", "word": "ADR-"}], engine.asked


def test_ac363_outside_a_tessera_working_tree_no_engine_starts(world: World, tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    gitted = world.repo("no-tessera")
    write_lf(gitted / "README.md", "# Readme\n")
    world.commit_all(gitted, "a readme")
    for cwd in (plain, gitted):
        for words in (("brief", "ADR-"), ("status", "")):
            assert answered(world, cwd, *words) == ("words", []), (cwd, words)
    assert not engine_running(gitted) and not (gitted / ".git/tessera/engine.json").exists()


def test_ac363_never_fetches_never_writes(world: World) -> None:
    repo = ids_world(world)
    refs = world.git(repo, "for-each-ref", "refs/tessera", "refs/remotes")
    index = (repo / ".git/index").read_bytes()
    status = world.git(repo, "status", "--porcelain", "--untracked-files=all")
    for _ in range(10):
        for words in (("brief", "ADR-"), ("resolve", "ADR-6.")):
            answered(world, repo, *words)
    assert world.git(repo, "for-each-ref", "refs/tessera", "refs/remotes") == refs
    assert (repo / ".git/index").read_bytes() == index
    assert world.git(repo, "status", "--porcelain", "--untracked-files=all") == status
    log = (repo / ".git/tessera/engine.log").read_text("utf-8") if (repo / ".git/tessera/engine.log").exists() else ""
    assert "fetch" not in log.lower(), log


@POSIX_ONLY
def test_ac363_static_positions_read_no_directory(world: World, tmp_path: Path) -> None:
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o100)
    try:
        proc = run_bounded([sys.executable, "-m", "tessr", "system", "complete", "--", "sys"], cwd=locked,
                           env=world.env, capture_output=True)
    finally:
        locked.chmod(0o755)
    assert proc.stdout == f"words\nsystem\tword\t{table_line('system')}\n".encode("utf-8"), proc


def test_ac364_the_same_words_at_the_same_coordinate_print_the_same_bytes(world: World, tmp_path: Path) -> None:
    repo = ids_world(world)
    for words in [*STATIC, *CLOSED, ("brief", "ADR-"), ("brief", "ADR-6."), ("brief", ""), ("check", "--tree", "")]:
        runs = [complete(world, repo, *words).stdout for _ in range(2)]
        firsts = [run.split(b"\n", 1)[0] for run in runs]
        if firsts[0] == firsts[1]:
            assert runs[0] == runs[1], words
        else:
            assert b"unanswered\n" in runs, (words, runs)
        assert all(run == b"unanswered\n" for run in runs if run.startswith(b"unanswered")), (words, runs)
    other = world.clone(world.seeded_remote(), "other")
    for words in STATIC:
        static = complete(world, repo, *words).stdout
        assert static == complete(world, tmp_path, *words).stdout == complete(world, other, *words).stdout, words
    before = answered(world, repo, "brief", "ADR-1")[0]
    write_lf(repo / f"docs/adr/{THIRTEEN}.md", "# ADR-13 — Thirteen\n\nBody.\n")
    world.git(repo, "add", f"docs/adr/{THIRTEEN}.md")
    ok(world.tessr(repo, "adopt", f"docs/adr/{THIRTEEN}.md"), "adopt")
    world.commit_all(repo, "ADR-13")
    first, found = answered(world, repo, "brief", "ADR-1")
    assert first.split(" ")[0] == "words" and first != before, (before, first)
    assert [line[0] for line in found] == ["ADR-1", "ADR-10", "ADR-11", "ADR-12", "ADR-13"], found


def test_ac364_order_survives_files_created_in_another_order(world: World) -> None:
    """The fixture's files created in the reverse order answer every word list with the same candidates, in the same
    order: the order is the contract's, never the file system's."""
    forward, backward = ids_world(world), ids_world(world, "ids-reversed", reverse=True)
    for words in [*CLOSED, ("brief", "ADR-"), ("brief", "ADR-6."), ("brief", ""), ("status", ""),
                  ("check", "--tree", ""), ("retire", "--name", "")]:
        assert answered(world, forward, *words)[1] == answered(world, backward, *words)[1], words


def test_ac364_order_survives_another_hash_seed(world: World, tmp_path: Path) -> None:
    for words in STATIC:
        runs = {complete(world, tmp_path, *words, env={"PYTHONHASHSEED": seed}).stdout for seed in ("1", "2", "3")}
        assert len(runs) == 1, words


def bash_or_skip() -> None:
    if bash_found() is None:
        pytest.skip("bash 4.4 or later is not on this machine")


@POSIX_ONLY
def test_ac365_bash_inserts_what_the_callback_answered(world: World, tmp_path: Path) -> None:
    bash_or_skip()
    repo = ids_world(world)
    shell = InteractiveBash(repo, {**world.env, **shim(tmp_path)}, "source <(tessr system completion bash)")
    try:
        assert shell.tab("tessr sys").line == "tessr system "
        assert shell.tab("tessr brief AD").line == "tessr brief ADR-"
        listed = shell.tab("tessr brief ADR-6")
        assert listed.line == "tessr brief ADR-6" and "ADR-6   ADR-6." in listed.shown, listed
        assert shell.tab("tessr check --tree=st").line == "tessr check --tree=staged "
        renumbered = shell.tab(f"tessr fix renumber {SIX}.9={SIX}.1")
        assert renumbered.line.startswith(f"tessr fix renumber {SIX}.9={SIX}.1"), renumbered
        assert shell.tab("tessr brief Desi").line == "tessr brief Desired\\ state "
        assert shell.tab('tessr brief "Desi').line == 'tessr brief "Desired state" '
        ordered = shell.tab("tessr brief ADR-")
        row = next(line for line in ordered.shown.split("\r\n") if line.startswith("ADR-1 ")).split()
        assert row == [f"ADR-{n}" for n in (1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12)], ordered.shown
        assert shell.tab("tessr adopt d").line == "tessr adopt docs/"
        offered = shell.tab("tessr brief ")
        row = next(line for line in offered.shown.split("\r\n") if line.startswith("AC-")).split()
        assert row == ["AC-", "ADR-", "Desired\\", "state", "desired"], offered.shown
    finally:
        shell.close()


@POSIX_ONLY
def test_ac365_bash_leaves_the_line_when_tessr_fails(world: World, tmp_path: Path) -> None:
    bash_or_skip()
    repo = ids_world(world)
    failing = {"missing": None, "exits 3": "#!/bin/sh\necho broken >&2\nexit 3\n",
               "frob": "#!/bin/sh\nprintf 'frob\\nsystem\\tword\\tx\\n'\n"}
    for case, body in failing.items():
        bin_dir = tmp_path / case.replace(" ", "-")
        bin_dir.mkdir()
        if body is not None:
            write_lf(bin_dir / "tessr", body)
            (bin_dir / "tessr").chmod(0o755)
        script = completion.BASH
        script_file = tmp_path / "script.bash"
        write_lf(script_file, script)
        env = {**world.env, "PATH": f"{bin_dir}{os.pathsep}/usr/bin{os.pathsep}/bin"}
        shell = InteractiveBash(repo, env, f"source {script_file}")
        try:
            typed = shell.tab("tessr sys")
            assert typed.line == "tessr sys", (case, typed)
            assert "broken" not in typed.shown, (case, typed.shown)
        finally:
            shell.close()


@POSIX_ONLY
def test_ac365_an_old_bash_registers_nothing(world: World, tmp_path: Path) -> None:
    """AC-365: loaded in a bash older than 4.4, the script prints its one line and registers nothing. The version is
    stated through `BASH_VERSINFO`, which a test cannot change in a running bash, so the script's guard is read: it
    is the first statement, and its message is the criterion's."""
    first = completion.BASH.splitlines()[1]
    assert first.startswith("if (( BASH_VERSINFO[0] < 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] < 4) ))"), first
    assert "printf 'tessr: completion needs bash 4.4 or later; this is %s\\n' \"$BASH_VERSION\" >&2" in completion.BASH


FISH_CASES = {"tessr sys": ["system"], "tessr brief AD": ["ADR-"], "tessr brief Desi": ["Desired state"],
              "tessr check --tree=st": ["--tree=staged"]}
"""What fish's `complete -C` lists for each line, the candidates of the callback in its order."""


@POSIX_ONLY
def test_ac365_fish_lists_what_the_callback_answered_with_titles(world: World, tmp_path: Path) -> None:
    """AC-365 in fish 3.1 or later, through `complete -C`: each line completes to the callback's candidates, in its
    order, each with its description; nothing when tessr fails."""
    fish = shutil.which("fish")
    if fish is None:
        pytest.skip("fish is not on this machine")
    repo = ids_world(world)
    script = tmp_path / "tessr.fish"
    write_lf(script, completion.FISH)
    env = {**world.env, **shim(tmp_path)}
    for line, expected in FISH_CASES.items():
        listed = run_bounded([fish, "--no-config", "-c", f"source {script}; complete -C {json.dumps(line)}"],
                             cwd=repo, env=env, capture_output=True, encoding="utf-8")
        assert [row.split("\t")[0] for row in listed.stdout.splitlines()] == expected, (line, listed)
    ordered = run_bounded([fish, "--no-config", "-c", f"source {script}; complete -C 'tessr brief ADR-'"], cwd=repo,
                          env=env, capture_output=True, encoding="utf-8").stdout.splitlines()
    assert [row.split("\t")[0] for row in ordered][:3] == ["ADR-1", "ADR-2", "ADR-3"], ordered
    assert ordered[0].split("\t")[1] == "Decision 1", ordered


@POSIX_ONLY
def test_ac365_zsh_inserts_what_the_callback_answered(world: World, tmp_path: Path) -> None:
    """AC-365 in zsh 5.1 or later with `compinit`, through `zpty`: `tessr sys<Tab>` becomes `tessr system `, and
    without `compinit` the script prints its one line and registers nothing. The terminal is read until the line
    shows, for 30 s at most: `compinit` over a fresh home and the callback's `tessr` take what the machine gives
    them, more than the 2 s once slept on a 2-vCPU runner (run 45361496293)."""
    zsh = shutil.which("zsh")
    if zsh is None:
        pytest.skip("zsh is not on this machine")
    repo = ids_world(world)
    script = tmp_path / "tessr.zsh"
    write_lf(script, completion.ZSH)
    driver = (f"autoload -U compinit && compinit -u; source {script}; zmodload zsh/zpty; "
              "zpty z zsh -f -i; zpty -w z 'autoload -U compinit && compinit -u; "
              f"source {script}; bindkey \"^X\" what-line; PS1=; '; "
              "zpty -w -n z $'tessr sys\t'; out=; for i in {1..600}; do zpty -r -t z chunk && out+=$chunk; "
              "[[ $out == *'tessr system '* ]] && break; sleep 0.05; done; print -r -- $out")
    run = run_bounded([zsh, "-f", "-c", driver], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert "tessr system " in run.stdout, run
    bare = run_bounded([zsh, "-f", "-c", f"source {script}"], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert bare.stderr == "tessr: completion needs compinit: autoload -U compinit && compinit\n", bare


def test_a_tag_whose_name_holds_a_line_separator_or_no_utf8_hides_no_revision(world):
    """ADR-29.2.4: the list of tags git prints is cut at its line feeds alone, so each name stays one candidate."""
    repo = ids_world(world)
    names = ["cut\u2028here", *(["cut\udcff"] if sys.platform == "linux" else [])]
    for name in names:
        world.git(repo, "tag", name)
    done = complete(world, repo, "check", "--tree", "", env=unhurried(world))
    assert (done.returncode, done.stderr) == (0, b"")
    offered = [line.split(b"\t")[0] for line in done.stdout.split(b"\n")]
    assert b"v1" in offered and b"topic" in offered, offered
    assert b"here" not in offered, offered
