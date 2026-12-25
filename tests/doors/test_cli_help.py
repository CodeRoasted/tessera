"""AC-283: `tessr help` prints the short help, and `help --all` every command and subcommand (ADR-26.2.2).

The help is the command line's own output, rendered in the CLI process from its table of commands, so it is proved
here, through real processes: no engine is involved, and none may start. Each run's environment is the world's,
written out whole (no `COLUMNS`, `NO_COLOR`, `FORCE_COLOR` or `PYTHON_COLORS` of the developer's reaches it), so the
width and the colour a run sees are the ones the test sets: `COLUMNS=40` and `COLUMNS=200` through a pipe, and a
pseudo-terminal of 40 columns with `TERM=xterm-256color`, `COLUMNS` and `NO_COLOR` unset, where argparse reads the
width from the terminal and Python 3.14 would colour its help.

"Every Python a test job runs prints that one text" is proved by `GOLDEN`: the short help as ADR-26.2.2 fixes it,
held byte for byte in `tests/fixtures/short-help.txt`, each line ending in LF, against which every test job compares
what the command printed, naming no Python version. The fixture is the second producer, written out of the code: the
code cannot drift from it unseen. The subcommands are written out here from AC-283, a third producer beside the table
and the fixture."""

from __future__ import annotations

import os
import re
import struct
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from support.world import COMMAND_SECONDS, FIXTURES, FORMS_REGISTRIES, REPO, WAIT_SECONDS, World, run_bounded
from tessr.doors.cli import _parser
from tessr.foundation.lock import held

ESC = b"\x1b"
ESCAPE = re.compile(rb"\x1b\[[0-9;]*m")
"""An SGR escape sequence: AC-300 colours the help on a terminal, and AC-283 compares its bytes with the colour
removed."""
SECTIONS = (
    ("Start a repository:", ("init", "setup")),
    ("Every day:", ("mint", "check", "fix", "brief", "find", "status", "explain")),
    ("Now and then:", ("sync", "retire", "adopt", "relink", "resolve", "draft", "registry", "ledger", "kb",
                       "system")),
)
"""AC-283's three headings and the commands under each, in the help's order, written out from the criterion."""
COMMANDS = tuple(name for _, names in SECTIONS for name in names)
SUBCOMMANDS = {"setup": ("declare", "detect", "validate", "converge", "hooks", "agents", "horizon", "clear"), "fix": ("renumber", "confirm", "name"),
               "draft": ("start", "stop"), "registry": ("move", "migrate"), "ledger": ("reset", "purge", "restore"),
               "kb": ("export", "merge", "verify", "text", "import"),
               "system": ("mcp", "lsp", "hint", "graph", "identity", "engine", "index", "fetch", "pre-commit",
                          "pre-merge-commit", "post-merge", "post-rewrite", "completion", "complete")}
"""AC-283's subcommands under each word that holds them, in `help --all`'s order."""
EVERY = (*((name,) for name in COMMANDS), *((name, sub) for name, subs in SUBCOMMANDS.items() for sub in subs))
"""The 19 commands and 34 subcommands AC-283 lists, and `kb merge`, `kb verify` and `kb import`, each as the words that
run it."""
GROUPS = (("setup",), ("draft",), ("registry",), ("ledger",), ("kb",), ("system",), ("system", "engine"),
          ("system", "index"))
"""The words that hold subcommands and, given alone, print their help (AC-283); `fix` alone acts (ADR-26.2.5)."""
GROUP_ACTIONS = {("system", "engine"): ("status", "stop"), ("system", "index"): ("rebuild",)}
SERVED = {"lsp": ("Language Server Protocol", "editor", "lsp.log", ("Tessera extension for VS Code",
                                                                     "Claude Code plugin")),
          "mcp": ("Model Context Protocol", "agent", "mcp.log", ("Claude Code plugin",))}
"""Each command that serves a protocol: the protocol its help names, the client, its log and the setups that launch
it (UGD-5.1, UGD-6.1)."""
NOT_COMMANDS = ("frob", "start", "stat", "st", "Status", "engine-status", "STATUS", "e", "sys", "validate", "lsp")
"""Words in the command's place that name no command: an unknown word, prefixes of a command (argparse abbreviates
options, and some versions sub-commands), a command in another case, and a subcommand written without its word."""
FIRST_LINE = "usage: tessr <command> [<arguments>]"
LAST_LINE = "tessr help --all lists every command; tessr <command> -h describes one."
CASES_LINES = ("tessr explain cases lists the questions users ask, by situation;", "tessr explain UC-3.3 prints one answer.")
"""The short help's last two lines, under `LAST_LINE`, which `help --all` does not print (ADR-32.2.7, AC-459)."""
SHORT = ((), ("-h",), ("--help",), ("help",))
"""The four command lines that print the short help."""
WIDTHS = (("COLUMNS=40", {"COLUMNS": "40"}), ("COLUMNS=200", {"COLUMNS": "200"}), ("a pipe", {}))
"""The pipe runs: each width argparse's formatter would wrap to, and none."""
TERMINAL_COLUMNS = 40
GOLDEN = (FIXTURES / "short-help.txt").read_bytes()
"""The short help, byte for byte, as ADR-26.2.2 fixes it."""


@pytest.fixture
def repo(world: World) -> Path:
    """A repository with its configuration committed and no tessr command yet run in it: no engine, no runtime."""
    path = world.repo("repo")
    world.write_config(path, FORMS_REGISTRIES, remote="")
    world.commit_all(path, "configuration")
    return path


def piped(world: World, repo: Path, *argv: str, env: dict[str, str] | None = None) -> tuple[int, bytes, bytes]:
    proc = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=repo, env={**world.env, **(env or {})},
                       capture_output=True, stdin=subprocess.DEVNULL)
    return proc.returncode, proc.stdout, proc.stderr


def on_terminal(world: World, repo: Path, *argv: str) -> tuple[int, bytes, bytes]:
    """`tessr <argv>` with standard output a raw pseudo-terminal of `TERMINAL_COLUMNS` columns, `TERM=xterm-256color`,
    `COLUMNS` and `NO_COLOR` unset; standard error a pipe. Raw mode: the bytes read are the bytes written, every
    escape sequence then removed (AC-300 proves the colour). POSIX alone: Windows has no pseudo-terminal, and its
    callers run it only off Windows."""
    import fcntl
    import termios
    import tty

    master, slave = os.openpty()
    tty.setraw(slave)
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, TERMINAL_COLUMNS, 0, 0))
    read = bytearray()

    def drain() -> None:
        while True:
            try:
                chunk = os.read(master, 65536)
            except OSError:
                return
            if not chunk:
                return
            read.extend(chunk)

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    environment = {**world.env, "TERM": "xterm-256color"}
    assert "COLUMNS" not in environment and "NO_COLOR" not in environment, environment
    proc = subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=repo, env=environment, stdout=slave,
                            stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    os.close(slave)
    try:
        _, err = proc.communicate(timeout=COMMAND_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise AssertionError(f"tessr {' '.join(argv)} had not exited {COMMAND_SECONDS} s after it started") from None
    reader.join(WAIT_SECONDS)
    assert not reader.is_alive(), f"the terminal was still open {WAIT_SECONDS:g} s after tessr exited"
    os.close(master)
    return proc.returncode, ESCAPE.sub(b"", bytes(read)), err


def no_engine(repo: Path) -> None:
    """No engine runs, and none was started: the client opens `engine.log` before it spawns an engine (`Client._start`),
    in the command's own process, so a log absent after the command is a start never attempted, whereas a lock not yet
    held could be an engine still on its way to take it."""
    runtime = repo / ".git/tessera"
    lock = runtime / "engine.lock"
    assert not (lock.exists() and held(lock)), "an engine runs"
    assert not (runtime / "engine.json").exists(), "engine.json was written"
    assert not (runtime / "engine.log").exists(), "an engine was started: its log was opened"


def root_help(world: World, repo: Path, *argv: str) -> str:
    code, out, err = piped(world, repo, *(argv or ("-h",)))
    assert (code, err) == (0, b""), (argv, code, err)
    return out.decode("utf-8")


def command_lines(text: str) -> list[str]:
    """Every line indented by two spaces then a word: in the short help, the command lines and nothing else."""
    return [line for line in text.split("\n") if line.startswith("  ") and line[2:3] not in ("", " ")]


def description(text: str) -> str:
    """The description a command's help prints: the first paragraph after the usage paragraph."""
    paragraphs = text.split("\n\n")
    assert len(paragraphs) > 1 and paragraphs[0].startswith("usage: "), text
    return paragraphs[1]


def listed(text: str) -> dict[str, str]:
    """Each name a help lists under `actions:`, with its line, in order."""
    lines = text.split("\n")
    at = lines.index("actions:") + 1
    rows = {}
    while at < len(lines) and lines[at].startswith("  ") and lines[at][2:3] != " ":
        name, _, line = lines[at][2:].partition(" ")
        rows[name] = line.strip()
        at += 1
    return rows


def all_rows(text: str) -> dict[tuple[str, ...], str]:
    """`tessr help --all`'s lines: each command's words with its line, a subcommand's after its command's."""
    rows: dict[tuple[str, ...], str] = {}
    command = ""
    for line in text.split("\n"):
        if line.startswith("    ") and line[4:5] != " ":
            name, _, text_ = line[4:].partition(" ")
            rows[(command, name)] = text_.strip()
        elif line.startswith("  ") and line[2:3] != " ":
            command, _, text_ = line[2:].partition(" ")
            rows[(command,)] = text_.strip()
    return rows


# -- the short help ---------------------------------------------------------------------------------------------

def test_ac283_tessr_h_help_and_help_print_the_same_bytes_on_standard_output_alone_and_start_no_engine(world, repo):
    runs = {" ".join(("tessr", *argv)): piped(world, repo, *argv) for argv in SHORT}
    for line, (code, out, err) in runs.items():
        assert (code, err) == (0, b""), (line, code, err)
    assert len({out for _, out, _ in runs.values()}) == 1, {line: out for line, (_, out, _) in runs.items()}
    no_engine(repo)


def test_ac283_the_short_help_is_its_fixed_text(world, repo):
    """The same bytes on every Python a test job runs: each job compares against the one text ADR-26.2.2 fixes."""
    code, out, err = piped(world, repo)
    assert (code, err) == (0, b""), (code, err)
    assert out == GOLDEN, f"Python {sys.version.split()[0]}: tessr printed:\n{out.decode()}"


def test_ac283_the_short_help_lists_the_19_commands_once_under_the_three_headings_in_order(world, repo):
    text = root_help(world, repo)
    assert text.endswith("\n"), repr(text[-80:])
    lines = text[:-1].split("\n")
    assert (lines[0], *lines[-3:]) == (FIRST_LINE, LAST_LINE, *CASES_LINES), (lines[0], lines[-3:])
    assert "{" not in text and "positional arguments" not in text, text
    headings = [line for line in lines if line in {heading for heading, _ in SECTIONS}]
    assert headings == [heading for heading, _ in SECTIONS], headings
    rows = command_lines(text)
    assert [line[2:].split(" ", 1)[0] for line in rows] == list(COMMANDS), rows
    for heading, names in SECTIONS:
        at = lines.index(heading) + 1
        assert [line[2:].split(" ", 1)[0] for line in lines[at:at + len(names)]] == list(names), (heading, lines[at:])
    for name, line in zip(COMMANDS, rows):
        assert line[:13] == f"  {name:<9}  " and line[13:14] not in ("", " "), \
            f"two spaces, {name} padded to 9 characters, two spaces, then its text: {line!r}"
    assert len(set(COMMANDS)) == 19, COMMANDS
    assert [line for line in lines if len(line) > 79] == [], text


@pytest.mark.parametrize("argv", [(), ("help", "--all")], ids=["tessr", "tessr help --all"])
def test_ac283_the_short_help_and_help_all_are_the_same_bytes_at_any_width_and_on_a_terminal(world, repo, argv):
    """The same bytes at `COLUMNS=40`, `COLUMNS=200`, through a pipe and on a terminal of 40 columns (POSIX), its
    colour removed; no line over 79 characters, no `{`, and no escape byte through a pipe."""
    runs = {label: piped(world, repo, *argv, env=env) for label, env in WIDTHS}
    if os.name != "nt":
        runs["a terminal"] = on_terminal(world, repo, *argv)
    first = runs["a pipe"][1]
    for label, (code, out, err) in runs.items():
        assert (code, err) == (0, b""), (label, code, err)
        assert out == first, f"{' '.join(('tessr', *argv))} under {label}:\n{out.decode()}\nthrough a pipe:\n" \
            f"{first.decode()}"
    assert ESC not in first and b"{" not in first, first
    assert [line for line in first.decode().split("\n") if len(line) > 79] == [], first.decode()


# -- help --all -------------------------------------------------------------------------------------------------

def test_ac283_help_all_is_the_short_help_with_each_subcommand_under_its_word(world, repo):
    short = root_help(world, repo).split("\n")
    every = root_help(world, repo, "help", "--all").split("\n")
    assert tuple(short[-3:-1]) == CASES_LINES, short[-4:]
    assert [line for line in every if not line.startswith("    ")] == [*short[:-3], ""], \
        "the short help's lines, in their order, but its last two"
    for name, subs in SUBCOMMANDS.items():
        at = every.index(next(line for line in every if line.startswith(f"  {name} ")))
        end = next(index for index in range(at + 1, len(every) + 1)
                   if index == len(every) or not every[index].startswith("    "))
        under = [line for line in every[at + 1:end] if line[4:5] != " "]
        assert [line[4:].split(" ", 1)[0] for line in under] == list(subs), (name, under)
        for sub, line in zip(subs, under):
            assert line.startswith(f"    {sub:<10}  ") and line[4 + max(len(sub), 10) + 2:][:1] not in ("", " "), \
                f"four spaces, {sub} padded to 10 characters, two spaces, then its text: {line!r}"
    assert not any(line.startswith("    ") for line in every
                   if every.index(line) < every.index("Start a repository:")), "no subcommand line above the commands"
    assert sum(1 for line in every if line.startswith("    ") and line[4:5] != " ") == 37, every


ACTIONS = {("system", "mcp"): ("close", "open", "status"), ("system", "engine"): ("status", "stop"),
           ("system", "index"): ("rebuild",)}
"""The actions of each subcommand that takes one, in its help's order."""


def test_help_all_lists_each_action_under_its_subcommand_so_every_manual_entry_is_a_line_of_it(world, repo):
    """ADR-26.2.24.11: `tessr help --all` lists every command, its actions included: each action on a line of its
    own under its subcommand, two spaces further in, with the one line its subcommand's `-h` prints under
    `actions:`; and every command line that has an entry in the examples registry is a line of it, which its last
    line says."""
    every = root_help(world, repo, "help", "--all").split("\n")
    listed: dict[tuple[str, ...], str] = {}
    words: list[str] = []
    for line in every:
        depth = (len(line) - len(line.lstrip(" "))) // 2
        if 1 <= depth <= 3 and line.strip():
            name, _, text = line.strip().partition(" ")
            words = [*words[:depth - 1], name]
            listed[tuple(words)] = text.strip()
    assert {key[:2]: tuple(k[2] for k in listed if k[:2] == key[:2] and len(k) == 3) for key in listed
            if len(key) == 3} == ACTIONS, sorted(key for key in listed if len(key) == 3)
    for (command, sub), actions in ACTIONS.items():
        code, out, err = piped(world, repo, command, sub, "-h")
        assert (code, err) == (0, b""), (command, sub, err)
        under = out.decode("utf-8").split("actions:\n", 1)[1].split("\n\n", 1)[0].split("\n")
        printed = {line.split()[0]: line.split(None, 1)[1] for line in under if line.split()[:1] and
                   line.split()[0] in actions}
        assert {action: listed[(command, sub, action)] for action in actions} == \
            {action: printed[action] for action in actions}, (command, sub, under)
    entries = sorted(tuple(path.read_text("utf-8").split("\n", 1)[0].partition(" — ")[2].split())
                     for path in (REPO / "src/tessr/manual/examples").glob("EX-*.md"))
    assert len(entries) > 30 and [entry for entry in entries if entry[:1] != ("tessr",) or
                                  entry[1:] and entry[1:] not in listed] == [], \
        [entry for entry in entries if entry[1:] not in listed]
    assert every[-2] == LAST_LINE, every[-3:]
    no_engine(repo)


def test_ac283_every_command_and_subcommand_runs_its_help_whose_description_is_the_line_help_all_lists(world, repo):
    rows = all_rows(root_help(world, repo, "help", "--all"))
    assert set(rows) == set(EVERY), sorted(set(rows) ^ set(EVERY))
    wrong = {}
    for words in EVERY:
        code, out, err = piped(world, repo, *words, "-h")
        if (code, err) != (0, b"") or description(out.decode("utf-8")) != rows[words]:
            wrong[words] = (code, err, out.decode("utf-8", "replace"))
    assert wrong == {}, wrong
    no_engine(repo)


def test_ac283_the_names_listed_are_exactly_the_parsers_commands_and_subcommands(world, repo):
    root = _parser()
    assert tuple(root.commands) == COMMANDS, tuple(root.commands)
    assert {name: tuple(root.commands[name].commands) for name in SUBCOMMANDS} == SUBCOMMANDS
    assert [name for name in COMMANDS if name not in SUBCOMMANDS and root.commands[name].commands] == [], \
        "no other command holds a subcommand"
    for word in NOT_COMMANDS:
        code, _, _ = piped(world, repo, word, "-h")
        assert code != 0, f"tessr {word} -h exited 0: {word} is no command"
    no_engine(repo)


def test_ac283_every_other_help_does_not_change_with_the_width_or_on_a_terminal(world, repo):
    """Each command's and subcommand's `-h`, argparse's or the table's: the same bytes at any width and on a
    terminal, its colour removed, and no escape byte through a pipe."""
    wrong = {}
    for words in EVERY:
        runs = {label: piped(world, repo, *words, "-h", env=env) for label, env in WIDTHS}
        if os.name != "nt":
            runs["a terminal"] = on_terminal(world, repo, *words, "-h")
        first = runs["a pipe"][1]
        for label, (code, out, err) in runs.items():
            if (code, err) != (0, b"") or out != first or ESC in out:
                wrong[(words, label)] = out.decode("utf-8", "replace")
    assert wrong == {}, wrong


# -- a word that holds subcommands, given alone; tessr help <words> ---------------------------------------------

@pytest.mark.parametrize("words", GROUPS, ids=[" ".join(("tessr", *words)) for words in GROUPS])
def test_ac283_a_word_that_holds_subcommands_alone_prints_its_help_listing_them_under_actions(world, repo, words):
    alone = piped(world, repo, *words)
    helped = piped(world, repo, *words, "-h")
    assert alone == helped and alone[0] == 0 and alone[2] == b"", (alone, helped)
    expected = SUBCOMMANDS.get(words[0]) if len(words) == 1 else GROUP_ACTIONS[words]
    assert tuple(listed(alone[1].decode("utf-8"))) == expected, alone[1].decode("utf-8")
    rows = alone[1].decode("utf-8").split("actions:\n", 1)[1].split("\n")[:len(expected)]
    assert all(row.startswith(f"  {name:<10}  ") and row[2 + max(len(name), 10) + 2:][:1] not in ("", " ") for name, row in zip(expected, rows)), \
        f"two spaces, the name padded to 10 characters, two spaces, its description: {rows}"
    no_engine(repo)


def test_ac283_help_words_prints_what_words_h_prints_and_help_frob_is_refused_as_frob(world, repo):
    wrong = {}
    for words in (*EVERY, *GROUPS[4:]):
        helped, direct = piped(world, repo, "help", *words), piped(world, repo, *words, "-h")
        if helped != direct or helped[0] != 0:
            wrong[words] = (helped, direct)
    assert wrong == {}, wrong
    refused, frob = piped(world, repo, "help", "frob"), piped(world, repo, "frob")
    assert refused == frob and frob[0] == 1 and frob[1] == b"" and frob[2].count(b"\n") == 2, (refused, frob)
    code, out, err = piped(world, repo, "help", "--all", "fix")
    assert (code, out, b"error[E-CLI-USAGE]" in err) == (1, b"", True), (code, out, err)
    no_engine(repo)


# -- the doors' helps -------------------------------------------------------------------------------------------

def test_ac283_fix_h_lists_its_subcommands_and_acts_alone(world, repo):
    """`tessr fix -h` lists renumber, confirm and name under `actions:`, and gives `tessr fix` alone a usage line of
    its own: it acts (ADR-26.2.2, ADR-26.2.5)."""
    code, out, err = piped(world, repo, "fix", "-h")
    assert (code, err) == (0, b""), (code, err)
    text = out.decode("utf-8")
    assert tuple(listed(text)) == SUBCOMMANDS["fix"], text
    assert text.split("\n")[:2] == ["usage: tessr fix [<path>…] [--was <commit>] [--plan] [--json] [--color <when>]",
                                    "       tessr fix <action> [<arguments>]"], text
    above = " ".join(text.split("actions:")[0].split())
    assert "With no action, tessr fix writes every rewrite a finding's next: line names alone, outside the files " \
        "citations.debt lists" in above, text


def test_system_mcp_h_gives_serving_its_usage_line_and_the_actions_theirs(world, repo):
    code, out, err = piped(world, repo, "system", "mcp", "-h")
    assert (code, err) == (0, b""), (code, err)
    text = out.decode("utf-8")
    assert text.split("\n")[:2] == ["usage: tessr system mcp --client <name> [--kb <dir>]",
                                    "       tessr system mcp <action> [--json] [--color <when>]"], text
    assert tuple(listed(text)) == ("(none)", "close", "open", "status"), text


def test_system_lsp_h_names_no_option(world, repo):
    code, out, err = piped(world, repo, "system", "lsp", "-h")
    assert (code, err) == (0, b""), (code, err)
    text = out.decode("utf-8")
    assert text.startswith("usage: tessr system lsp\n"), text
    assert "options:" not in text and "--json" not in text and "--color" not in text, text


@pytest.mark.parametrize("name", sorted(SERVED))
def test_the_help_of_a_door_says_what_it_speaks_to_whom_how_to_stop_it_and_where_it_logs(world, repo, name):
    """What the help of a command that serves a protocol says (UGD-5.1, UGD-6.1), each read in its text, its lines
    joined: the protocol on standard input and output to the client that launched it, the terminal held until that
    client disconnects, not run by hand, Ctrl-C, the log beside `engine.log`, and the setups that launch it."""
    protocol, client, log, setups = SERVED[name]
    code, out, err = piped(world, repo, "system", name, "-h")
    assert (code, err) == (0, b""), (code, err)
    text = " ".join(out.decode("utf-8").split())
    said = [protocol, "standard input and output", f"the {client} that launched it",
            f"holds the terminal until that {client} disconnects", "not meant to be run by hand", "Ctrl-C stops it",
            f"Its log is {log}", "beside engine.log", "tessr setup agents writes", *setups]
    assert [phrase for phrase in said if phrase not in text] == [], text


def test_every_help_says_what_its_command_does_and_no_help_says_red_button(world, repo):
    """"Red button" is no word `tessr explain` answers, so no help leans on it: `tessr help`'s line for `ledger` says what
    its actions do, "reset, purge or restore a ledger, once you type the registry's key", and the helps of the
    ledger's actions say what each does (ADR-26.2.2)."""
    said = {}
    for words in (*EVERY, *GROUPS, ("system", "engine", "status"), ("system", "engine", "stop"),
                  ("system", "index", "rebuild")):
        code, out, err = piped(world, repo, *words, "-h")
        assert (code, err) == (0, b""), (words, code, err)
        said[words] = out.decode("utf-8")
    assert [words for words, text in said.items() if "red button" in text.lower()] == [], said[("ledger",)]
    assert "reset, purge or restore a ledger, once you type the registry's key" in said[("ledger",)], said[("ledger",)]


def test_ac290_no_help_names_apply_or_digest_but_the_red_buttons_which_alone_name_confirm(world, repo):
    """Two preview shapes (ADR-26.2.9): `--plan` previews and no command keeps `--apply`; a typed key confirms the red
    buttons alone, so `tessr ledger reset -h`, `tessr ledger purge -h`, `tessr ledger restore -h` (ADR-34.2.3) and
    `tessr setup clear -h`, the third red button (ADR-13), are the only helps naming `--confirm` and `--digest`; `tessr
    sync -h` and `tessr draft stop -h` name `--digest`, which applies only the plan of that digest, and no `--confirm`
    (AC-454, AC-469)."""
    named = {}
    for words in (*EVERY, *GROUPS[4:], ("system", "engine", "status"), ("system", "engine", "stop"),
                  ("system", "index", "rebuild")):
        code, out, err = piped(world, repo, *words, "-h")
        assert (code, err) == (0, b""), (words, code, err)
        text = out.decode("utf-8")
        named[words] = tuple(option for option in ("--apply", "--digest", "--confirm") if option in text)
    assert {words: options for words, options in named.items() if options} == {
        ("ledger", "reset"): ("--digest", "--confirm"), ("ledger", "purge"): ("--digest", "--confirm"),
        ("ledger", "restore"): ("--digest", "--confirm"), ("setup", "clear"): ("--digest", "--confirm"),
        ("sync",): ("--digest",), ("draft", "stop"): ("--digest",)}, named
