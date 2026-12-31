"""`tessr`: parse arguments, call the engine API, print the response. No logic lives here."""

from __future__ import annotations

import argparse
import contextlib
import errno
import io
import os
import re
import sys
import time
from dataclasses import dataclass, replace
from importlib import import_module
from pathlib import Path, PurePosixPath
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, Any, Iterable, NoReturn

from .. import Uninstalled, product_version, quantity
from ..foundation import environment as environments
from ..foundation import clonefiles, deal, wire
from ..foundation.errors import (CATALOG, COMMAND_SUGGESTION, EXIT_OK, EXIT_REFUSED, Diagnostic, TesseraError, as_written, branch_in_next, fail, file_operand, in_next, literal, operand, pattern_in_next, plain, quoted,
                                 rendered, shown_answer, visible, worded)
from ..foundation.errors import command as suggested, renaming
from ..foundation.gitio import INDEX_FILE_ENV, MOST_WORKS, Git, squash_waiting
from ..foundation.opened import beyond
from ..foundation.runtime import current_folder, is_terminal, pid_space
from ..foundation.wire import (ABOVE_VIEW_PLAN_AFTER, AGENTS_NEXT, DOOR_HEADER, FETCH_NEXT, HINT_DOOR, NAME_NOTICE, NATIVE_PARTS, POLICY_FILE, REGISTRIES_FILE, name_holder, above_view, build_digest, canonical_json, coordinate_text,
                               agents_ask_refusal, answered_yes, horizon_text, init_ask_refusal, ledger_digest, level_next, marked, shown_span,
                               unread_line, withheld_reason, yes_no)

if TYPE_CHECKING:
    from ..foundation.walk import Folder
    from .client import Client, Located

CONFIGURATION_HEX = 12
CONFIGURED = frozenset({"adopt", "setup converge", "fix confirm", "system fetch", "ledger reset", "ledger purge",
                        "resolve", "registry migrate", "registry move", "setup detect", "fix renumber", "fix name",
                        "mint", "retire"})
"""The commands whose text ends with the line of the configuration they read (UGD-7.1), each by its path."""
PREVIEW_LINES = 50
LAZY_FETCH = {"lazy_fetch": True}
BRIEF_LIST_WORDS = {"cites": "cites", "cited-by": "cited_by", "outside-policy": "outside_policy"}
"""The neighbour block `tessr brief <address> --list` names, by the `list` the engine takes for it (ADR-10.2)."""
"""What `check`, `brief` and `resolve` run by a person add to their request (ADR-26.2.8): fetch the ledgers once when
the judgement meets a number above this clone's view, then judge again; never for the staged tree or under
`--fetched`; nor with `--propose`, which the engine never fetches for."""
VERDICT_FILES = {"files": True}
"""What a `check` printed as text adds to its request: the count of files its verdict names (ADR-26.2.13), which only
the engine can take from the paths its findings carry. `--json` asks for none, so its answer keeps its bytes."""
LEDGERS_FETCHED = {"run": " fetched by this run", "stated": " stated fetched (--fetched)",
                   "earlier": " fetched earlier"}
"""The clause of a stamp's `ledgers:` line (ADR-26.2.8) by the answer's `fetched`: equal stamps, equal answers."""
STAMP_FETCHED = {"run": " (fetched by this run)", "stated": " (stated fetched)", "earlier": " (fetched earlier)"}
"""The clause ending the ledgers part of the stamp's one line (ADR-26.2.20) by the answer's `fetched`."""
STAMPED = ("check", "brief", "resolve", "status")
"""The commands whose stamp prints as one line, and in full under `--verbose` (ADR-26.2.20): `status` with a Registry
alone."""
VERBOSE_HELP = "print the stamp in full: the coordinate, the configuration and each ledger head"
LISTED_BY_VERBOSE = ("init", "setup declare", "setup detect", "setup converge")
"""The commands whose coverage and skipped numbers print as counts, and line by line under `--verbose`
(ADR-26.2.24.12)."""
LISTED_HELP = "print one line per file and per skipped range in place of their counts"
RELEASE_VERDICTS = {"resolves": "resolves in a staged tree",
                    "E-CITE-NAME-RETIRED": "refused E-CITE-NAME-RETIRED in a staged tree",
                    "history": "in history: listed, never a finding",
                    "unbound": "declared and bound by no ledger row"}
"""The words for each verdict a release's plan gives a citation a shorter name takes (ADR-23.2.4)."""
COLOR_CHOICES = ("auto", "always", "never")
YELLOW, RED, GREEN, CYAN, BOLD, PLAIN = "\x1b[33m", "\x1b[31m", "\x1b[32m", "\x1b[36m", "\x1b[1m", "\x1b[0m"
"""The spans text output colours (ADR-26.2.15): a notice's label yellow; a refusal's label and the typed-key
line red; `check`'s verdict green on a pass and red otherwise; what to read first bold; a word you type cyan. `PLAIN`
closes each span."""
SPAN = re.compile("\x1b\\[[0-9]*m")
"""The escape sequence that opens or closes a span: removing every one gives the plain text."""
ERROR_LABEL = re.compile(r"^tessr: (error\[[A-Z0-9-]+\])", re.MULTILINE)
"""The label of a refusal, after the `tessr: ` that starts its first line."""
ERROR_NEXT = re.compile(r"^  next: (.+)$", re.MULTILINE)
"""The `next:` line of a refusal, its last, two spaces in."""
VERDICT_PASSED = "✓ 0 findings"
"""`check`'s verdict on a run with no finding (ADR-26.2.13)."""
HELP_WIDTH = 79
"""The longest line of every help (ADR-26.2.2), so it reads whole on an 80-column terminal, whatever the terminal
says."""
NAME_WIDTH = 9
"""The width a top-level command's name is padded to in the short help (ADR-26.2.2): `registry` and a space."""
ACTION_WIDTH = 10
"""The width a subcommand's or an action's name is padded to, in `help --all` and in every `actions:` section
(ADR-26.2.2): `pre-commit`. A wider name, a hook's command named as its hook, is written whole (`_checked`)."""
OPTION_WIDTH = 16
"""The width an option and its `<metavar>` are padded to in a help the table renders."""
SHARED_OPTIONS = ("--json", "--color")
"""The options every command that prints takes (`Command.prints`), which a help the table renders lists after its own;
a command that serves with no action takes them only with an action."""
SERVED = "(none)"
"""The name the help of a command whose action is optional lists the command with no action by (`tessr system mcp
-h`)."""
WITH_AN_ACTION = "with an action: "
"""What the help of a command that serves with no action writes before the text of each option it takes only with an
action (`tessr system mcp -h`)."""


NONE, CHOICE, FILES, FOLDERS, CODE = "none", "choice", "files", "folders", "code"
REGISTRY, ENTRY, ADDRESS, TERM, NAME, PAIR, TREE = "registry", "entry", "address", "term", "name", "pair", "tree"
REVISION = "revision"
EXPLAINED = "explained"
KINDS = (NONE, CHOICE, FILES, FOLDERS, CODE, REGISTRY, ENTRY, ADDRESS, TERM, NAME, PAIR, TREE, REVISION, EXPLAINED)
"""The completion kinds (ADR-31.2.5), a closed catalog: every operand and every option that takes a value declares one
where the parser declares it (`_Parser.add_argument`)."""


@dataclass(frozen=True)
class _Paint:
    """The colour of one stream (ADR-26.2.15): each span opened by its code and closed by `PLAIN` on the line
    it starts on, so removing every escape sequence gives the plain bytes; a text is laid out, its widths counted,
    before a span is painted into it. Off, it paints nothing."""

    on: bool
    top: str | None = None
    """The top of the working tree the command read, where the reader stands elsewhere (ADR-26.2.24.2)."""

    def span(self, code: str, text: str) -> str:
        return f"{code}{text}{PLAIN}" if self.on else text

    def next(self, text: str, indent: str = "") -> str:
        """A `next:` line, `indent` before it: the text after `next: ` bold, what to run next, each of its commands
        run from the top (`from_top`)."""
        return f"{indent}next: {self.span(BOLD, worded(from_top(text, self.top)))}"

    def notice(self, kind: str) -> str:
        """The label of a notice of `kind`, yellow."""
        return self.span(YELLOW, f"notice[{kind}]")

    def named(self, line: str, name: str) -> str:
        """`line`, which starts with blanks then `name`, with `name` cyan: a word you type, where it starts its line;
        the padding after it stays plain."""
        at = len(line) - len(line.lstrip(" "))
        return line[:at] + self.span(CYAN, name) + line[at + len(name):]


COMMAND_WORDS = ("tessr", "git", "mv", "mkdir", "pip", "lsof", "uv")
"""The programs a command of a `next:` starts with, the closed list of ADR-26.2.24.7."""
_COMMANDS = tuple(f"{word} " for word in COMMAND_WORDS)
PREFIX_ENV = "GIT_PREFIX"
"""Where git, which runs a hook at the top of the working tree, puts the folder its own command was run in."""
SEPARATOR = re.compile(r""""[^"]*"|(?<![\w)>\]}])'[^']*'|(; |: )""")
"""A quoted run, in either form `errors.operand` writes, where nothing separates, or a separator of ADR-26.2.24.7. A
`'` after a letter is an apostrophe."""


def from_top(line: str, top: str | None) -> str:
    """`line` with `cd <top> && ` before each command it names (ADR-26.2.24.2), read by ADR-26.2.24.7's grammar: a
    clause that starts with a command word, or what follows its last `: ` when that does; without one with no `top`. Its
    one escape is `worded`'s, made last, so that a top that no line can show is told as an operand is."""
    if top is None:
        return worded(line)
    starts, at, colon = [], 0, None
    for found in [*SEPARATOR.finditer(line), None]:
        if found is None or found.group(1) == "; ":
            starts += next(([place] for place in (at, colon) if place is not None and line.startswith(_COMMANDS, place)), [])
            at, colon = found.end() if found is not None else at, None
        elif found.group(1) == ": ":
            colon = found.end()
    for place in reversed(starts):
        line = line[:place] + _moved(line[place:], top)
    return worded(line)


def _moved(command: str, top: str | None) -> str:
    return command if top is None else f"cd {operand(top)} && {command}"


def _elsewhere(top: Path) -> str | None:
    """`top` where the reader stands in another folder, else None: this process's folder, or, in a hook, which git runs
    at the top, the one its command was run in (`GIT_PREFIX`)."""
    here = current_folder() / os.environ.get(PREFIX_ENV, "")
    return None if here.resolve() == top.resolve() else top.as_posix()


UNPAINTED = _Paint(False)
"""The paint of a stream that gets no colour, and of a text no stream prints yet (a width measured, the LSP door's
hover)."""


@dataclass(frozen=True)
class Command:
    """One command of the command line (ADR-26.2.1): its name and its one line; `about`, what it is for beyond that
    line, as its help prints it, line by line (an empty line between two paragraphs); `subcommands`, for a word that
    holds subcommands (`setup`, `system`), each a `Command` of its own; `acts`, whether such a word also acts alone
    (`tessr fix`, ADR-26.2.5); `actions`, for a command whose operand is one of a few fixed words (`tessr system mcp
    close`), each with its one line, in the help's order; `served`, for a command whose action is optional, the one
    line of the command with no action, which serves a protocol on standard output and so takes neither `--json` nor
    `--color`, and which the help lists first; None when the action is required. `prints`: whether the command takes
    `--json` and `--color` (`SHARED_OPTIONS`); False for a word that only lists its subcommands, a command that only
    serves a protocol (`tessr system lsp`) and the commit hook's command, whose output is fixed byte for byte. `serves`:
    whether its standard output is a protocol's stream (`tessr system lsp`), so that its refusal is text on standard
    error, never JSON."""

    name: str
    line: str
    about: tuple[str, ...] = ()
    subcommands: tuple[Command, ...] = ()
    acts: bool = False
    actions: tuple[tuple[str, str], ...] = ()
    served: str | None = None
    prints: bool = True
    serves: bool = False
    operands: str = ""
    """What a word that acts alone takes after it, as its usage writes it (`[<path>…]`, ADR-26.2.25.7), read by the
    door itself before the parser (`_fix_operands`)."""
    reads: bool = False
    """Whether the command, and each command below it, only reads: any other refuses a blank (ADR-26.2.24.2)."""


def _checked(command: Command, depth: int) -> None:
    """Refuse, when the table is built, a command whose lines do not fit the help: a top-level name wider than
    `NAME_WIDTH`, a line it renders longer than `HELP_WIDTH`, or a declaration that contradicts itself; then its
    subcommands, each in turn. A subcommand's or an action's name wider than `ACTION_WIDTH`, a hook's command that
    is the hook's name, `pre-merge-commit`, is written whole, its text after it, when its line fits."""
    if depth == 0 and (len(command.name) > NAME_WIDTH or len(_listed_line(command.name, command.line)) > HELP_WIDTH):
        raise ValueError(f"the command table's line of {command.name} does not fit {NAME_WIDTH} and {HELP_WIDTH} "
                         f"characters: {command.line!r}")
    if depth == 1 and len(_sub_line(command.name, command.line)) > HELP_WIDTH:
        raise ValueError(f"the command table's line of {command.name} under its command does not fit {HELP_WIDTH} "
                         f"characters: {command.line!r}")
    if command.subcommands and command.actions or command.acts and not command.subcommands:
        raise ValueError(f"the command table declares {command.name} with subcommands and actions, or acting alone "
                         "with no subcommand")
    if command.served is not None and not command.actions:
        raise ValueError(f"the command table declares {command.name} served with no action, and no action")
    listed = [*command.actions, *(((SERVED, command.served),) if command.served is not None else ()),
              *((sub.name, sub.line) for sub in command.subcommands)]
    for name, line in listed:
        if len(_action_line(name, line)) > HELP_WIDTH:
            raise ValueError(f"the command table's line of {command.name} {name} does not fit {HELP_WIDTH} "
                             f"characters: {line!r}")
    if any(len(line) > HELP_WIDTH for line in (command.line, *command.about)):
        raise ValueError(f"the command table's text of {command.name} has a line longer than {HELP_WIDTH}")
    names = [sub.name for sub in command.subcommands]
    if len(set(names)) != len(names):
        raise ValueError(f"the command table declares a subcommand of {command.name} twice")
    for sub in command.subcommands:
        _checked(sub, depth + 1)


def _sections(sections: tuple[tuple[str, tuple[Command, ...]], ...]) -> tuple[tuple[str, tuple[Command, ...]], ...]:
    """The command table as declared, refused when it is built if a command is declared twice or does not fit the
    help (`_checked`): every help is rendered from the table alone."""
    seen: set[str] = set()
    for heading, commands in sections:
        if len(heading) + 1 > HELP_WIDTH:
            raise ValueError(f"the command table's heading {heading!r} is longer than {HELP_WIDTH} characters")
        for command in commands:
            if command.name in seen:
                raise ValueError(f"the command table declares {command.name} twice")
            seen.add(command.name)
            _checked(command, 0)
    return sections


def _listed_line(name: str, line: str) -> str:
    """A command's line in the short help (ADR-26.2.2): two spaces, the name padded, two spaces, its one line."""
    return f"  {name:<{NAME_WIDTH}}  {line}"


def _sub_line(name: str, line: str) -> str:
    """A subcommand's line in `tessr help --all` (ADR-26.2.2): four spaces, the name padded, two spaces, its one
    line."""
    return f"    {name:<{ACTION_WIDTH}}  {line}"


def _nested_lines(command: Command) -> list[tuple[str, str]]:
    """The lines `tessr help --all` prints under a subcommand that takes an action or holds commands of its own
    (`system mcp close`, `system engine stop`), each with its name (ADR-26.2.24.11): six spaces, two more than its
    subcommand's, the name padded to the longest of them, two spaces, and the one line the subcommand's `-h` prints
    for it under `actions:`."""
    named = [*command.actions, *((each.name, each.line) for each in command.subcommands)]
    width = max((len(name) for name, _ in named), default=0)
    return [(name, f"      {name:<{width}}  {line}") for name, line in named]


def _action_line(name: str, line: str) -> str:
    """An action's or a subcommand's line in its command's help: two spaces, the name padded, two spaces, its one
    line."""
    return f"  {name:<{ACTION_WIDTH}}  {line}"


ENGINE = Command("engine", "see or stop this clone's engine, which serves every command",
                 ("Every tessr command is served by this clone's engine, a background process",
                  "that runs each write one at a time. The first command that needs it starts",
                  "it, and it stops itself after 10 minutes with no request",
                  "(TESSR_ENGINE_IDLE_SECONDS sets the period). Nothing needs starting by hand."),
                 (Command("status", "whether this clone's engine runs: its pid, version and uptime", ("Prints whether this clone's engine runs, with its process id, its version and", 'its uptime. It never starts one. With --kb, it is the engine of that knowledge', 'folder, inside a clone too.')),
                  Command("stop", "stop this clone's engine; the next command needing one starts it", ("Stops this clone's engine. The next command that needs one starts it again.", "With --kb, it stops the engine of that knowledge folder, inside a clone too:", "the folder is read when its engine starts, so a change to it takes effect", "then."))),
                 prints=False)
MCP = Command("mcp", "serve the read-only MCP door to an agent, or close and open it",
              ("The MCP door lets an agent read this repository's registries through the Model",
               "Context Protocol; it never writes. With no action, tessr system mcp serves it",
               "on standard input and output to the agent that launched it, and holds the",
               "terminal until that agent disconnects: it is not meant to be run by hand.",
               "Ctrl-C stops it. Started on a terminal, it says so on standard error, then",
               "serves. The Claude Code plugin, which tessr setup agents writes, launches it.",
               "",
               "Its log is mcp.log in the tessera folder of the Git directory of the clone it",
               "serves, beside engine.log: .git/tessera/mcp.log in a plain clone. It records",
               "the start, the agent admitted, each error, each request refused or slower than",
               "1 s, and the exit. An error also goes to standard error, which the agent's host",
               "shows."),
              actions=(("close", "close the MCP door at once: it refuses every request"),
                       ("open", "open the MCP door again"),
                       ("status", "print whether the MCP door is open or closed")),
              served="serve the MCP door on standard input and output")
LSP = Command("lsp", "serve the language server to the editor that starts it",
              ("The language server an editor starts. It speaks the Language Server Protocol on",
               "standard input and output to the editor that launched it, and holds the",
               "terminal until that editor disconnects: it is not meant to be run by hand.",
               "Ctrl-C stops it. Started on a terminal, it says so on standard error, then",
               "serves.",
               "",
               "Its log is lsp.log in the tessera folder of the Git directory of the clone it",
               "starts in, beside engine.log: .git/tessera/lsp.log in a plain clone. It records",
               "the start, the editor that connected, the folders it serves, each error, each",
               "request refused or slower than 1 s, and the exit. An error also goes to",
               "standard error, which an editor shows in its output panel.",
               "",
               "Editor setup: the Tessera extension for VS Code; the Claude Code plugin, which",
               "tessr setup agents writes; in any other editor, a stdio language server for",
               "Markdown that runs tessr system lsp."),
              prints=False, serves=True)
COMMANDS = _sections((
    ("Start a repository", (
        Command("init", "set up this repository: configuration, ledgers, commit hook", ('Sets up this repository for Tessera: drafts .tessera/registries.toml from the', 'folders it finds, asking what to do with the files of each, then creates each', "registry's ledger and installs the commit hook. On a terminal it asks each", 'question; --plan prints the draft and writes nothing. The configuration it', 'writes takes effect once it lands on the default branch. A hook it did not', 'write is never overwritten: it is kept, and init names the line to add.')),
        Command("setup", "declare, detect, validate, converge, hooks, agents, horizon, clear", subcommands=(
            Command("declare", "declare a registry over a folder of documents already there", ("Adds one registry to the working tree's .tessera/registries.toml, over a folder", 'of documents already there, or with --global the global registry, over the file', "whose table declares its names. It reads the default branch's configuration and", "writes the working tree's: the change takes effect once it lands on the default", 'branch. It never moves, renames or numbers a file; --plan prints the', 'declaration and writes nothing.')),
            Command("detect", "propose a configuration that fits the files already there", ('Reads the files already in the folders the registries declare, and writes into', "the working tree's configuration the forms and file-name templates that fit", 'them; --plan prints the proposal and writes nothing. It reads the default', "branch's configuration, and the change it writes takes effect once it lands", 'there. It never renames or edits a document.')),
            Command("validate", "check the configuration: the default branch's, or --worktree", ('Checks the configuration against its schema and its rules across keys: the', "default branch's, which every command reads, or with --worktree the one in your", 'working tree, before you commit it. It writes nothing.'), reads=True),
            Command("converge", "create each declared registry's ledger and storage folder", ("Creates what the default branch's configuration declares and this clone lacks:", "each registry's ledger and its storage folder. A command that needs them", 'converges first on its own, so it is rarely run by hand; --plan prints the', 'actions and performs none. It never removes a ledger, a folder or a file.')),
            Command("hooks", "install the hooks: tessr check on what you commit or merge", ("Installs this clone's git hooks, which run tessr check on what a commit or a", 'merge commits, so that no commit lands a citation that leads nowhere, and the', "fetch lines that make git pull bring the ledgers. It writes in this clone's", "git directory alone. A hook it did not write, such as husky's or lefthook's,", 'is never overwritten: it is kept, and the notice names the line to add.')),
            Command("agents", "write the instructions, skills and plugin for coding agents", ('Writes what coding agents read to use Tessera: the instruction block, llms.txt,', 'the Claude Code skills, and the tessera plugin with its marketplace, each from', "the working tree's configuration. A file the project already holds is edited", 'once you agree, or as --edit and --leave say; --plan prints each file and diff', 'and writes nothing. What it writes takes effect once it lands.')),
            Command("horizon", "move the horizon forward: the commit no read looks behind", ('Moves the horizon, the commit behind which no read of Tessera looks, forward to', "a commit of the default branch's first-parent history, and says each number", "the move leaves behind. It writes the new horizon into the working tree's", 'configuration, which takes effect once it lands on the default branch, alone;', '--plan prints what the move frees and writes nothing.')),
            Command("clear", "remove what Tessera installed, once you type the project", ('Removes what Tessera installed, in this repository and on the remote: the', 'configuration, the agent files, the hooks and every ledger. It changes no', 'document and frees no number: a reinstall reads the history again. --plan lists', 'what it would remove and its digest; it applies only with --confirm, the', "project's name typed, and that digest.")),
        ), prints=False),
    )),
    ("Every day", (
        Command("mint", "take the next number and write the entry's file, or declare a name", ("Takes the next number of a registry from its ledger and writes the new entry's", "file; given the global registry's key, it declares a name, with its aliases, in", 'a declaring file instead. A number it grants is never granted again. --also', 'adds a title of the same registry: the titles take the next numbers in the', 'order typed, all granted in one ledger commit or none. It reads the default', "branch's configuration; --plan prints each id and the bytes it would write,", 'and writes nothing.')),
        Command("check", "find what is broken: files with no number, citations to nowhere", ('Judges a tree: every file with no number, every citation that leads nowhere,', 'every link and every shape the configuration declares. It reads the default', "branch's configuration and writes nothing. Each finding prints with its next:", 'line, then a summary by code and by folder; --code and --path select the', 'findings printed, never the verdict or the exit. The commit hook runs it on', 'the staged tree.'), reads=True),
        Command("fix", "repair what check finds, or: renumber, confirm, name",
                ("With no action, tessr fix writes every rewrite a finding's next: line names",
                 "alone, outside the files citations.debt lists, and prints each file it wrote;",
                 "given paths, it writes inside the files they name alone, debt files included,",
                 "a folder naming every file under it. --plan prints them as a diff and writes",
                 "nothing. A finding that offers a choice is left to you: tessr check lists it."), operands="[<path>…]",
                subcommands=(
            Command("renumber", "rewrite citations of a moved section, recording where it went", ('Rewrites every refused citation of a section that moved, <from>, to its new', 'address, <to>, and records the move in .tessera/moves, so that a citation', "written later follows it too. It reads the default branch's configuration;", '--plan prints the diff and writes nothing.')),
            Command("confirm", "record that a renamed section is the one its citers meant", ('Records in .tessera/moves that each section renamed since its citers wrote', 'them is still the section they meant, so that their citations resolve again. It', "reads the default branch's configuration and rewrites no citation; --plan", 'prints the lines and writes nothing.')),
            Command("name", "rewrite citations of a retired name to its successor", ('Rewrites every refused citation of a retired name, <old>, to its successor,', "<new>. It reads the default branch's configuration; --plan prints the diff and", 'writes nothing.')),
        ), acts=True),
        Command("brief", "everything the repository declares about an address or a name", ('Prints everything the repository declares about an address or a declared name:', 'its node, its text, what it cites, what cites it, and how much lies beyond. It', "reads the tree --tree names under the default branch's configuration, and", "writes nothing. For a word of tessr's own output, ask tessr explain."), reads=True),
        Command("find", "search one registry by words, each hit in its entry",
                ("Searches one registry and prints each hit inside the entry that holds it, with",
                 "its address, its state and its successor; with --every-registry, words or one",
                 "pattern search every registry, ranked as one list. A query is narrowed in four",
                 "stages: the entries by number and title, their parts by section, heading,",
                 "depth and kind, then by a declared field, the state or the successor, then by",
                 "words or one pattern. --plan prints what the registry declares and what each",
                 "filter leaves; with no registry, it lists every registry. It reads the tree",
                 "--tree names under the default branch's configuration, and writes nothing."), reads=True),
        Command("status", "the registries and their counters, or one registry's entries", ("Lists each registry the default branch's configuration declares, with its key,", 'prefix, counter, pending drafts and epoch, then the global registry and every', "ledger no longer declared. With a registry's key, it lists that registry's", 'entries, each with its number, state and file, in the tree --tree names. It', 'writes nothing.'), reads=True),
        Command("explain", "what a word or an error code in tessr's output means",
                ("Prints what a word or an error code of tessr's output means, read from this",
                 "build alone: no repository, no engine, no network. A word prints its names,",
                 "its meaning, the commands that use it and where to read more; a code prints",
                 "its exit and its meaning. tessr explain cases lists the questions a user meets,",
                 "and UC-<n>.<k> prints one answer. Alone, it lists every word and code it",
                 "explains, then the cases."),
                prints=False, reads=True),
    )),
    ("Now and then", (
        Command("sync", "fetch, give drafts their numbers, rewrite citations that moved", ("Fetches the remote's ledgers and default branch. Gives each draft of the", 'working tree its final number and renames its file. Rewrites the citations of', 'what moved, as .tessera/moves records it. Records in the ledger each', "retirement, release and restore written in the default branch's .tessera/moves.", "It reads the default branch's configuration; --plan lists each grant, rewrite", 'and act, and ends with a digest that --digest applies.')),
        Command("retire", "end an entry; its number is never given to another", ('Ends an entry: its number is never given to another document, and every', 'citation of it reads it as retired; only tessr ledger restore returns it. It', 'writes a line of .tessera/moves, read as made in every tree that holds it,', 'which tessr sync records in the ledger once it lands; --now writes the ledger', 'at once. Name its successor with --by; with no successor, --force ends an', 'entry the default branch still binds. With --name it ends one name of a global', "entry. It reads the default branch's configuration; --plan prints what it", 'would record and writes nothing.')),
        Command("adopt", "give existing files a number, in place, without changing them", ("Gives files already in a registry's folder a number, in place: each file whose", 'name states a number is recorded under it in the ledger, and no file is renamed', "or edited. It reads the default branch's configuration; --plan prints the ids", 'it would record, and --provisional leaves each grant to tessr sync.')),
        Command("relink", "tie a file moved and edited in one step back to its number", ("Ties an entry's number to its file again when the file was moved and edited in", 'one commit, so that git cannot follow the move: it records the new path in', ".tessera/moves. It reads the default branch's configuration and edits no", 'document.')),
        Command("resolve", "the file and the lines one address points to", ('Prints the file and the lines an address points to in the tree --tree names,', "under the default branch's configuration, or refuses it and says why. It", 'writes nothing.'), reads=True),
        Command("draft", "draft every act of a branch, shared only once validated", subcommands=(
            Command("start", "draft every act of this tree from now on", ('Writes the line "drafting" at the head of .tessera/moves: from then on every', 'act of this tree is drafted, a number as a Provisional id, an adoption as its', 'adopt line, a name as its declaring row alone, an ending as its line, and', 'nothing the tree runs writes a ledger or the remote. tessr draft stop, the', 'validation, grants the drafts and ends it.')),
            Command("stop", "validate the draft: sync, then stop drafting", ('Validates the draft of this tree: runs tessr sync, which grants its drafts and', 'binds its names, then deletes the line "drafting" from .tessera/moves. Until', 'then nothing this tree runs writes a ledger or the remote. --plan prints what', 'it would write and a digest that --digest applies.')),
        ), prints=False),
        Command("registry", "move a registry's files, or migrate them to a new form", subcommands=(
            Command("move", "move a registry's files elsewhere, keeping every number", ("Moves a registry's files to a new folder or under a new file-name template,", "keeping every number, and writes the new storage into the working tree's", 'configuration, which takes effect once it lands on the default branch; --plan', 'prints the moves and the configuration diff, and writes nothing.')),
            Command("migrate", "rewrite a registry's documents into the declared form", ("Rewrites a registry's documents into the document form its declaration states,", "keeping every number and every section's address. It reads the configuration", 'of the working tree, whose change takes effect once it lands on the default', 'branch; --plan prints the diff and writes nothing.')),
        ), prints=False),
        Command("ledger", "reset, purge or restore a ledger, once you type the registry's key", subcommands=(
            Command("reset", "start a registry's bindings over, never giving a number twice", ("Starts a registry's bindings over, from the evidence of every number it ever", 'granted, so that no number is given twice. A reset cannot be undone. --plan', 'prints the reset, its witnesses, its floor and its digest; the reset applies', "only with --confirm, the registry's key typed, and that digest. It reads the", "default branch's configuration. It keeps a retired number retired, and does not", 'take the global registry.')),
            Command("purge", "delete a registry no longer declared, keeping its floor", ("Deletes the ledger of a registry no longer declared, the global registry's", 'included, and keeps a floor for each of its prefixes, so that no later registry', 'gives one of its numbers again. --plan prints the purge and its digest; it', "applies only with --confirm, the registry's key typed, and that digest.")),
            Command("restore", "return a retired entry, or a retired or released name", ('Returns a retired entry, or a retired or released name, to the holder the', 'ledger always recorded, never to another. --plan prints the act it undoes, the', 'successor it removes, the citations a name makes again and its digest. With', 'neither --plan nor --now it prints the plan and writes its line to', '.tessera/moves, which tessr sync records once it lands; with --now it writes', "the ledger at once, applied only with --confirm, the registry's key typed, and", 'that digest.')),
        ), prints=False),
        Command("kb", "export a knowledge base view; merge, verify, print or import files", subcommands=(
            Command("export", "write one view's knowledge base file at a commit, or --plan it",
                    ("Writes one view of this repository's knowledge base, as the view policy file",
                     "declares it, into one file read without git or an engine: a zip of its",
                     "reading instructions, its nodes, its citations and its text, at the commit",
                     "--tree names, under the clone's ledgers as last fetched. It refuses a commit",
                     "tessr check refuses, and a citation that leaves a view whose policy is block.",
                     "--plan writes nothing and lists, per registry, what the view shows and every",
                     "citation that leaves it.")),
            Command("merge", "merge a knowledge folder's files into one file",
                    ("Merges the knowledge base files of a folder into one file, under the folder's",
                     "trust file: each part kept whole with its signature, told apart by its scope,",
                     "and each citation one part's export verified judged again against the part it",
                     "cites. It reads the files alone, and writes nothing when it refuses one. The",
                     "folder defaults to the one TESSR_KB_DIR names, else .tessera/kb/ here or",
                     "above; the file, written outside the folder, to merged.kb.zip.")),
            Command("verify", "check a file: its digest, its members and its signature",
                    ("Checks a knowledge base file as the engine's import checks it, reading the",
                     "file alone: the zip whole, each member's size before it is inflated, and each",
                     "member's SHA-256 against its manifest. It prints the file's SHA-256 and its",
                     "content identity. --expect refuses a file whose SHA-256 is another; --trust",
                     "verifies its signature under that trust file and prints its publisher."), reads=True),
            Command("text", "print a file as one Markdown text",
                    ("Prints a knowledge base file as one Markdown text, its reading instructions",
                     "and index then its text, for an agent that takes pasted text alone. It reads",
                     "the file alone: no repository, no engine. Past 400 000 bytes it says so on",
                     "standard error."), reads=True),
            Command("import", "add a file to what a knowledge folder's engine serves",
                    ("Adds one knowledge base file to what the engine of a knowledge folder serves,",
                     "until that engine stops, under the folder's trust file, as if the file stood in",
                     "the folder; the folder is not written. The folder is the one --kb names, else",
                     "the one TESSR_KB_DIR names, else .tessera/kb/ here or above. Inside a clone,",
                     "only --kb names it; with no --kb, the clone's engine refuses the file.")),
        ), prints=False),
        Command("system", "what editors, agents, shells, the commit hook and CI run", subcommands=(
            MCP, LSP,
            Command("hint", "the declared addresses a text names: pointers for an agent", ('Prints the declared addresses a text names, each with its title: pointers an', "agent may read, never answers. With --hook, it reads an agent host's hook event", 'on standard input and never refuses. It reads the working tree under the', "default branch's configuration, and writes nothing.")),
            Command("graph", "one tree's knowledge graph in one read, for an exporter", ("Prints one tree's knowledge graph in one read, as JSON, for an exporter to", 'load: its nodes, its citations and its names. It reads the tree --tree names', "under the default branch's configuration, and writes nothing.")),
            Command("identity", "the repository's fingerprint, created once",
                    ("Prints the repository's fingerprint, the name a knowledge base file gives the",
                     "repository it was exported from. The first run creates it, a commit of random",
                     "bytes at refs/tessera/identity on the remote, or in this clone in Local mode;",
                     "every later run, in any clone, prints the same one and writes nothing.")),
            ENGINE,
            Command("index", "rebuild this clone's derived index, a cache",
                    subcommands=(Command("rebuild", "delete the derived index; answers are recomputed", ("Deletes this clone's derived index, a cache of what the engine computed from", 'the repository. No answer changes: the next ones are computed again.')),),
                    prints=False),
            Command("fetch", "bring the remote's ledgers and default branch to this clone", ("Fetches the remote's ledgers and its default branch into this clone, as each", 'command that needs them does on its own. In Local mode it has nothing to fetch.', '--plan prints the git fetch it would run, and runs nothing.')),
            Command("pre-commit", "run the commit hook: tessr check on what you commit", ("The commit hook's command: it runs tessr check on the staged tree, the content", 'the commit will hold, and refuses the commit when it finds anything. tessr', 'setup hooks installs it; it is not meant to be run by hand.'), prints=False),
            Command("pre-merge-commit", "run the merge hook: tessr check on what a merge commits",
                    ("The merge hook's command: it runs tessr check on the merge's staged tree and",
                     "refuses the merge when it finds anything that tree decides. It gives no",
                     "verdict that reads the commit that wrote a line, which the hook after the merge",
                     "gives. tessr setup hooks installs it; it is not meant to be run by hand."), prints=False),
            Command("post-merge", "run the post-merge hook: tessr check on the merge commit",
                    ("The command of the hook git runs after a merge: on a merge commit, it runs",
                     "tessr check --tree HEAD, as CI will, and prints what it finds with how to undo",
                     "the merge. It cannot refuse the merge, which is made. tessr setup hooks",
                     "installs it; it is not meant to be run by hand."), prints=False),
            Command("post-rewrite", "run the post-rewrite hook: what a rebase or an amend moved",
                    ("The command of the hook git runs once a rebase or an amend is made. It judges",
                     "HEAD as tessr check --tree HEAD --was <old tip> does, the old commits read on",
                     "its standard input, and prints only what tessr check does not find, each with",
                     "its repair. tessr setup hooks installs it; it is not meant to be run by hand."),
                    prints=False),
            Command("completion", "print the script your shell loads to complete tessr", ("Prints the script your shell loads to complete tessr's commands, options and", 'operands. The script asks tessr system complete for every candidate, so it', 'stays true to the build installed.'), prints=False),
            Command("complete", "the words that complete a command line, for that script", ("The completion script's callback: given the words after tessr, the last the", 'one to complete, it prints their candidates. The script runs it; it is not', 'meant to be run by hand.'), prints=False),
        ), prints=False, reads=True),
    )),
))
"""Every command of the command line, once, under its section, in the order the short help lists them, each word that
holds subcommands with them (ADR-26.2.1, AC-283). The parser is built from this table, so a command the table does not
declare cannot be parsed."""
ROOT_USAGE = "usage: tessr <command> [<arguments>]"
ROOT_ABOUT = ("Tessera keeps numbered, cross-referenced documents coherent, for people and\n"
              "agents: no two branches get the same id, and tessr check refuses a citation\n"
              "that leads nowhere. It reads its configuration, .tessera/registries.toml,\n"
              "from the default branch: a change to it takes effect once it lands there.")
ROOT_LAST = "tessr help --all lists every command; tessr <command> -h describes one."
ROOT_CASES = ("tessr explain cases lists the questions users ask, by situation;\n"
              "tessr explain UC-3.3 prints one answer.")
"""The short help's last line (ADR-32.2.7): where a reader who is lost looks first, and the one place that tells an
agent the User cases exist."""


def _root_help(paint: _Paint, every: bool = False) -> str:
    """The short help (ADR-26.2.2, AC-283), and with `every`, `tessr help --all`: under each word that holds
    subcommands, one line per subcommand, and under a subcommand that takes an action, one line per action, two
    spaces further in, with the line its own `-h` prints under `actions:` (ADR-26.2.24.11): so every command that
    has a manual entry is a line of it. Rendered from the command table, never by argparse's formatter, so its bytes
    are the same at any terminal width, in a pipe and on every Python; `paint` colours each heading bold and each
    name cyan (ADR-26.2.15)."""
    blocks = [ROOT_USAGE, ROOT_ABOUT]
    for heading, commands in COMMANDS:
        lines = [paint.span(BOLD, f"{heading}:")]
        for command in commands:
            lines.append(paint.named(_listed_line(command.name, command.line), command.name))
            if every:
                for sub in command.subcommands:
                    lines.append(paint.named(_sub_line(sub.name, sub.line), sub.name))
                    lines += [paint.named(text, name) for name, text in _nested_lines(sub)]
        blocks.append("\n".join(lines))
    return "\n\n".join([*blocks, ROOT_LAST]) + "\n" + ("" if every else ROOT_CASES + "\n")


def _angled(name: str) -> str:
    """A metavar as a help or a refusal names it: between `<` and `>`, or as written when it already shows its parts
    (`<when>`, `<from>=<to>`)."""
    return name if name.startswith("<") else f"<{name}>"


def _invocation(action: argparse.Action) -> str:
    """An option as a help written from the table names it: its option strings, then its metavar (`_angled`) when it
    takes a value."""
    names = ", ".join(action.option_strings)
    return f"{names} {_angled(action.metavar or action.dest)}" if action.nargs != 0 else names


def _table_help(parser: _Parser, command: Command, paint: _Paint) -> str:
    """The help of a command the table gives more than one line (ADR-26.2.2): its usage, its one line, what it is for,
    an `actions:` section listing its subcommands or its actions, then its options, its own before the two every
    command that prints takes, each help wrapped at `HELP_WIDTH`; `-h` is listed neither in the usage nor in the
    options, as in the short help. A word that acts alone and holds subcommands (`tessr fix`), and a command that
    serves with no action (`tessr system mcp`), have two usage lines: the word alone with its options, one it may
    leave out between brackets, then with an action. `paint` colours each heading bold and each action's name cyan, `(none)` left plain: it is no word you type
    (ADR-26.2.15)."""
    where = parser.location()
    declared = [action for action in parser._actions
                if action.option_strings and not isinstance(action, argparse._HelpAction)]
    own = [action for action in declared if _named(action) not in SHARED_OPTIONS]
    shared = [action for action in declared if _named(action) in SHARED_OPTIONS]
    if command.subcommands:
        lines = [" ".join([where, *([command.operands] if command.operands else []),
                           *(f"[{_invocation(option)}]" for option in [*own, *shared])])] if command.acts else []
        lines.append(f"{where} <action> [<arguments>]")
        usage = "\n".join([f"usage: {lines[0]}", *(f"       {line}" for line in lines[1:])])
    elif command.served is not None:
        usage = "\n".join([" ".join([f"usage: {where}", *(
            f"[{_invocation(option)}]" if getattr(option, "served_optional", False) else _invocation(option)
            for option in own)]),
                           " ".join([f"       {where} <action>", *(f"[{_invocation(option)}]" for option in shared)])])
    else:
        action = ["<action>"] if command.actions else []
        usage = " ".join([f"usage: {where}", *action, *(f"[{_invocation(option)}]" for option in [*own, *shared])])
    blocks = [usage, command.line]
    if command.about:
        blocks.append("\n".join(command.about))
    listed = [*(((SERVED, command.served),) if command.served is not None else ()), *command.actions,
              *((sub.name, sub.line) for sub in command.subcommands)]
    if listed:
        blocks.append("\n".join([paint.span(BOLD, "actions:"),
                                 *(_action_line(name, line) if name == SERVED else paint.named(_action_line(name, line), name)
                                   for name, line in listed)]))
    import textwrap  # here: only a help wraps text, and every command line pays for an import at the top

    lines = []
    for option in [*own, *shared]:
        lines += textwrap.wrap(option.help or "", HELP_WIDTH,
                               initial_indent=f"  {_invocation(option):<{OPTION_WIDTH}}  ",
                               subsequent_indent=" " * (OPTION_WIDTH + 4), break_on_hyphens=False)
    if lines:
        blocks.append("\n".join([paint.span(BOLD, "options:"), *lines]))
    return "\n\n".join(blocks) + "\n"


class _Formatter(argparse.HelpFormatter):
    """argparse's help at `HELP_WIDTH` whatever the terminal: every command's help but the short help and
    those the table renders."""

    def __init__(self, prog: str, **kwargs: Any) -> None:
        super().__init__(prog, width=HELP_WIDTH, **kwargs)

    def _fill_text(self, text: str, width: int, indent: str) -> str:
        """A description or an epilog as the table writes it, line by line: a line the shell runs as printed (the
        loading line of `tessr system completion -h`) is never wrapped."""
        return "\n".join(indent + line for line in text.splitlines())


UNCOLOURED_HELP = {"color": False} if sys.version_info >= (3, 14) else {}
"""argparse colours its help from Python 3.14 unless told not to, a keyword earlier versions refuse."""


class _Once(argparse.Action):
    """An option that holds one value, refused when it is given again."""

    def __call__(self, parser: argparse.ArgumentParser, namespace: argparse.Namespace, values: Any,
                 option_string: str | None = None) -> None:
        if getattr(namespace, self.dest) is not None:
            raise argparse.ArgumentError(self, f"given twice: {getattr(namespace, self.dest)}, then {values}")
        setattr(namespace, self.dest, values)


class _Unread(Exception):
    """A command line that argparse refuses, with argparse's words."""


class _Parser(argparse.ArgumentParser):
    """The command line's parser, one per word of the command table. It records each option string added to it, in a
    group or not, and whether the option takes a value, and the parser of each of its subcommands; a failed parse is
    refused `E-CLI-USAGE`, naming a dash-led token argparse could not take when the command line holds one, judged
    from those records alone. Each parse keeps the namespace argparse fills (`parsed`): after a refused parse it still
    holds what argparse read before refusing, the command and its `--color` among them, so the refusal is rendered
    from argparse's own reading."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.options: dict[str, bool] = {}
        self.names: dict[str, str] = {}
        self.required: list[list[str]] = []
        self.commands: dict[str, _Parser] = {}
        self.declared: Command | None = None
        self.root: _Parser | None = None
        self.path: tuple[str, ...] = ()
        self.reads = False
        self.words: tuple[str, ...] = ()
        self.parsed = argparse.Namespace()
        super().__init__(*args, **{"formatter_class": _Formatter, **kwargs, **UNCOLOURED_HELP})

    def location(self) -> str:
        """The command this parser reads, as a refusal locates it: `tessr`, then each word of its path."""
        return " ".join(["tessr", *self.path])

    def add_argument(self, *args: Any, kind: str | None = None, values: tuple[str, ...] = (),
                     **kwargs: Any) -> argparse.Action:
        """An operand or an option, recorded, with its completion kind (ADR-31.2.10): `kind`, one of `KINDS`, is
        required of an operand and of an option that takes a value, and refused of a flag; the build fails otherwise,
        naming the command and the argument. `values`, the closed set a `choice` completes to when the command checks
        it itself rather than through argparse's `choices` (`brief --list`, whose refusal names the next command)."""
        action = self._recorded(super().add_argument(*args, **kwargs))
        action.completion_values = tuple(action.choices or values)
        action = self._kinded(action, kind)
        if action.option_strings and action.required:
            self.required.append([_named(action)])
        return action

    def add_argument_group(self, *args: Any, **kwargs: Any) -> Any:
        return self._recording(super().add_argument_group(*args, **kwargs), None)

    def add_mutually_exclusive_group(self, *args: Any, **kwargs: Any) -> Any:
        group = super().add_mutually_exclusive_group(*args, **kwargs)
        slot: list[str] | None = [] if group.required else None
        if slot is not None:
            self.required.append(slot)
        return self._recording(group, slot)

    def _recorded(self, action: argparse.Action) -> argparse.Action:
        for option in action.option_strings:
            if option[1:2].isdigit() or option[1:2] == ".":
                raise ValueError(f"{option}: an option string argparse could read as a negative number")
            self.options[option] = action.nargs != 0
            self.names[option] = _named(action)
        return action

    def _kinded(self, action: argparse.Action, kind: str | None) -> argparse.Action:
        valued = not action.option_strings or action.nargs != 0
        if valued and kind not in KINDS or not valued and kind is not None:
            said = "no completion kind" if kind is None else f'the completion kind "{kind}"'
            raise ValueError(f"{self.location()}: {_named(action) if action.option_strings else action.dest} is "
                             f"declared with {said}; an operand and a valued option take one of {', '.join(KINDS)}")
        if kind == CHOICE and not getattr(action, "completion_values", ()):
            raise ValueError(f"{self.location()}: {_named(action) if action.option_strings else action.dest} is "
                             "declared a choice with no values")
        action.completion = kind
        return action

    def _recording(self, group: Any, slot: list[str] | None) -> Any:
        """`group`, its `add_argument` recording each option it adds into this parser; `slot`, for a required group,
        its entry among this parser's required options, to which the name of each option it adds is appended."""
        add = group.add_argument

        def recorded(*args: Any, kind: str | None = None, values: tuple[str, ...] = (), **kwargs: Any) -> argparse.Action:
            action = self._recorded(add(*args, **kwargs))
            action.completion_values = tuple(action.choices or values)
            action = self._kinded(action, kind)
            if slot is not None:
                slot.append(_named(action))
            return action
        group.add_argument = recorded
        return group

    def command(self, declared: Command, sub: Any) -> _Parser:
        """The parser of a command the table declares under this one, added to `sub` (this parser's subparsers) and
        recorded, its description the command's one line, its `path` this parser's and its name; the parse of its
        words sets `command_path` to that path, so the parsed namespace names the command run, however deep."""
        description = "\n\n".join([declared.line, *(("\n".join(declared.about),) if declared.about else ())])
        parser = sub.add_parser(declared.name, help=declared.line, description=description)
        parser.root = self.root or self
        parser.declared = declared
        parser.path = (*self.path, declared.name)
        parser.reads = self.reads or declared.reads
        parser.set_defaults(command_path=parser.path)
        self.commands[declared.name] = parser
        return parser

    def act(self) -> None:
        """The `action` operand of a command the table declares actions for, optional when the command serves with
        none."""
        declared = self.declared
        if declared is None or not declared.actions:
            raise ValueError(f"{self.prog}: the command table declares no action for it")
        self.add_argument("action", nargs="?" if declared.served is not None else None,
                          choices=[name for name, _ in declared.actions], kind=CHOICE)

    def format_help(self) -> str:
        return self.painted_help(UNPAINTED)

    def painted_help(self, paint: _Paint) -> str:
        """The short help, and the help of every command the table gives more than one line (a text, actions or
        subcommands), are rendered from the command table (ADR-26.2.2); every other command's is argparse's, at
        `HELP_WIDTH`, each heading of its groups painted bold (ADR-26.2.15)."""
        if self.root is None:
            return _root_help(paint)
        declared = self.declared
        if declared is not None and (declared.actions or declared.subcommands or self.optionless()
                                     and not _operands_of(self)):
            text = _table_help(self, declared, paint)
        else:
            headings = {f"{group.title}:" for group in self._action_groups if group.title}
            text = "\n".join(paint.span(BOLD, line) if line in headings else line
                             for line in super().format_help().split("\n"))
        if declared is None or declared.subcommands and not declared.acts:
            return text
        from .manual import help_tail  # here: only a help reads the examples

        tail = help_tail(self.location(), lambda heading: paint.span(BOLD, heading))
        return text + "\n" + tail if tail else text

    def print_help(self, file: Any = None) -> None:
        """`-h`: the help on `file`, standard output unless argparse names another, coloured as that stream gets
        colour by the `--color` argparse read before the `-h`, never when `--json` is written."""
        stream = sys.stdout if file is None else file
        flag = "never" if _json_written((self.root or self).words) else getattr(self.parsed, "color", "auto")
        stream.write(self.painted_help(_Paint(_coloured(stream, flag))))

    def parse_args(self, args: Any = None, namespace: Any = None) -> Any:
        """The one door of a command line: AC-268's defects are refused first, then a blank, then what else argparse
        refuses. `namespace` may hold the line as `typed`, where `args` is not all of it."""
        try:
            read = super().parse_args(args, namespace)
            _refuse_before_action(self)
        except _Unread as unread:
            _refuse_dash_led(self, self.words)
            _refuse_missing(self, self.words)
            _refuse_blank(self)
            raise fail("E-CLI-USAGE", "tessr", "the command line is not valid", "a valid tessr command",
                       str(unread), "tessr --help")
        _refuse_blank(self)
        return read

    def parse_known_args(self, args: Any = None, namespace: Any = None) -> Any:
        if self.root is None:
            self.words = tuple(sys.argv[1:] if args is None else args)
        self.parsed = argparse.Namespace() if namespace is None else namespace
        return super().parse_known_args(args, self.parsed)

    def error(self, message: str) -> NoReturn:
        raise _Unread(message)

    def option(self, word: str) -> tuple[bool, bool] | None:
        """For the option argparse takes `word` as: whether it takes a value, and whether `word` carries that value;
        None when argparse takes it as no option of this parser: unknown, mistyped, or an ambiguous abbreviation."""
        known = self.known(word)
        return None if known is None else (self.options[known[0]], known[1])

    def known(self, word: str) -> tuple[str, bool] | None:
        """The option string argparse takes `word` as, and whether `word` carries its value; None when argparse takes
        it as no option of this parser: unknown, mistyped, or an ambiguous abbreviation."""
        options = self.options
        if word in options:
            return word, False
        name, joined, _ = word.partition("=")
        if joined and name in options:
            return name, True
        if word.startswith("--"):
            matches = [known for known in options if known.startswith("--") and known.startswith(name)]
            return (matches[0], bool(joined)) if self.allow_abbrev and len(matches) == 1 else None
        if len(word) > 2 and word[:2] in options:
            return word[:2], True
        return None

    def optionless(self) -> bool:
        """Whether this parser takes no option but `-h` (`tessr system lsp`, `tessr setup`), so that a refusal of an
        option expects none."""
        return set(self.names.values()) <= {"--help"}

    def read(self, words: tuple[str, ...]) -> tuple[list[str], list[str]]:
        """`words`, written after this command, as argparse reads them from this parser's declarations: the operands,
        every word after `--` among them, and the name (`_named`) of each option given, in the order written. A
        dash-led word that is no option of this parser is neither; an option that takes a value takes the word after
        it, unless it carries it."""
        operands: list[str] = []
        given: list[str] = []
        at = 0
        while at < len(words):
            word = words[at]
            at += 1
            if word == "--":
                operands += words[at:]
                break
            if not self.dash_led(word):
                operands.append(word)
                continue
            known = self.known(word)
            if known is None:
                continue
            given.append(self.names[known[0]])
            if self.options[known[0]] and not known[1]:
                at += 1
        return operands, given

    def dash_led(self, word: str) -> bool:
        """Whether argparse reads `word` as an option string rather than as an operand: an option of this parser, its
        joined value with a space or not (`--reason=two words`), else as a parser that has no option and one optional
        operand reads it. That reading is this parser's: every CPython's argparse reads a word that looks like a
        negative number as an operand unless an option string looks like one, which `_recorded` refuses (each
        CPython's form starts with `-` and a digit, or `-.`)."""
        if self.known(word) is not None:
            return True
        probe = argparse.ArgumentParser(prog="tessr", add_help=False)
        probe.add_argument("operand", nargs="?")
        return probe.parse_known_args([word])[0].operand != word


def _operands_of(parser: _Parser) -> list[argparse.Action]:
    """The operands `parser` declares, its subcommands' word left out."""
    return [action for action in parser._actions
            if not action.option_strings and not isinstance(action, argparse._SubParsersAction)]


def _levels(root: _Parser, words: tuple[str, ...]) -> list[tuple[_Parser, tuple[str, ...]]]:
    """The command line read word by word down the command table, as argparse descends it: each parser met, from the
    root's, with the words written after its name up to the next subcommand's name, the last with every word after its
    name. At each parser the first word that is neither `--` nor dash-led (an option of that parser takes its value
    with it) names a subcommand when the parser holds one by that name; any other word, and `--`, ends the descent."""
    levels: list[tuple[_Parser, tuple[str, ...]]] = []
    parser, start = root, 0
    while True:
        at, child = start, None
        while at < len(words) and words[at] != "--":
            word = words[at]
            if parser.dash_led(word):
                known = parser.known(word)
                at += 2 if known is not None and parser.options[known[0]] and not known[1] else 1
                continue
            child = parser.commands.get(word)
            break
        if child is None:
            levels.append((parser, words[start:]))
            return levels
        levels.append((parser, words[start:at]))
        parser, start = child, at + 1


def _refuse_dash_led(root: _Parser, words: tuple[str, ...]) -> None:
    """Refuse the first token, before any `--`, that starts with `-` and that argparse took neither as an option of its
    command nor as an option's value: an operand needs `--` before it, an option's value its `=` form. A token before
    the command's place, the first word that is no option, is judged against `tessr`'s own options, which take no value:
    a command's options follow it, and a word in the command's place that names no command is argparse's to refuse. A
    token between a word that holds subcommands and the subcommand named after it is judged against that word's own
    options, and refused even when it is one (`tessr fix --plan renumber`): a subcommand's options follow it. After a
    word that holds subcommands, a word in the subcommand's place that names none is the first defect, refused by
    `_refuse_missing` before any token written after it."""
    for word in words:
        if word == "--" or not root.dash_led(word):
            break
        if root.option(word) is None:
            raise fail("E-CLI-USAGE", "tessr", f"{word} is no option of tessr", "an option of tessr, or a command",
                       word, "write the command first and its options after it; to list the commands: tessr --help")
    _refuse_before_action(root)
    levels = _levels(root, words)
    if len(levels) == 1:
        return
    parser, after = levels[-1]
    command = parser.location()
    at = 0
    while at < len(after) and after[at] != "--":
        word = after[at]
        at += 1
        if not parser.dash_led(word) and parser.commands:
            return
        if not parser.dash_led(word):
            continue
        option = parser.option(word)
        if option is None and parser.optionless():
            raise _usage(command, f"{word} is no option of {command}", "no option", word)
        if option is None:
            raise fail("E-CLI-USAGE", command, f"{word} is no option of {command}",
                       f"an option of {command}, or an operand written after --", word,
                       f"write -- before an operand that starts with -; to list the options: {command} --help")
        takes_value, carried = option
        if not takes_value or carried or at == len(after):
            continue
        value = after[at]
        if parser.dash_led(value) and parser.option(value) is None:
            raise fail("E-CLI-USAGE", command, f"the value of {word} starts with - and reads as an option",
                       f"a value of {word} joined to it by = when it starts with -", f"{word} {value}",
                       f"join the value to its option: {operand(f'{word}={value}')}")
        at += 1


def _refuse_before_action(root: _Parser) -> None:
    """Refuse a dash-led token written between a word that holds subcommands and the subcommand named after it,
    judged against that word's own options and refused even when it is one (`tessr fix --plan renumber`): a
    subcommand's options follow it, and argparse would let the subcommand's defaults overwrite it."""
    levels = _levels(root, root.words)
    for (parser, between), (child, _) in zip(levels[1:-1], levels[2:]):
        command = parser.location()
        for word in between:
            if parser.option(word) is None:
                raise _usage(command, f"{word} is no option of {command}", "no option" if parser.optionless()
                             else f"an option of {command}, or an action", word)
            raise _usage(command, f"{word} is an option of {command} alone, written before its action",
                         f"the options of {child.location()} written after it", word)


def _named(action: argparse.Action) -> str:
    """The name a refusal lists an option by: its first long option string, else its first."""
    return next((option for option in action.option_strings if option.startswith("--")), action.option_strings[0])


def _alternatives(names: list[str]) -> str:
    """`a`, `a or b`, `a, b or c`: what a refusal expects, in the help's order."""
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}"


def _least(positional: argparse.Action) -> int:
    """The fewest words an operand takes: one unless it is optional (`?`, `*`)."""
    return 0 if positional.nargs in ("?", "*") else 1


def _operand_name(positional: argparse.Action) -> str:
    """An operand as a refusal names it: its metavar (`_angled`)."""
    return _angled(positional.metavar or positional.dest)


def _refuse_missing(root: _Parser, words: tuple[str, ...]) -> None:
    """Refuse a missing or unknown command, an unknown subcommand, a missing or unknown action, a missing operand and
    a missing required option or group of options, each judged from the parser's declarations and `words`,
    never from argparse's message: the refusal names what the command takes, located at the command, `next` its help.
    The command is read down the table (`_levels`); `_refuse_dash_led` refused any dash-led word before it that is no
    option. A word in a subcommand's place that names none is refused as no action of the word that holds them, among
    its subcommands. Operands are matched to the command's in order, as argparse matches them, an optional one taking
    a word only when the later ones that need one are left theirs; an unknown action is judged first, then the operands
    missing, then the first word no operand takes, located at the action when the command takes one, then each
    required option in the order declared. A command line none of these fits is left to the generic refusal."""
    levels = _levels(root, words)
    if len(levels) == 1:
        place = next((word for word in words if word != "--" and not root.dash_led(word)), None)
        if place is None:
            raise _usage("tessr", "the command is missing", "a command", "none")
        raise _nearest(_usage("tessr", f"{place} is no command of tessr", "a command", place), root, place)
    parser, after = levels[-1]
    command = parser.location()
    operands, given = parser.read(after)
    if parser.commands:
        if operands:
            raise _nearest(_usage(command, f"{operands[0]} is no action of {command}",
                                  _alternatives(list(parser.commands)), operands[0]), parser, operands[0])
        return
    positionals = [action for action in parser._actions if not action.option_strings]
    actions = [action for action, _ in parser.declared.actions] if parser.declared is not None else []
    left = len(operands)
    at = command
    for index, positional in enumerate(positionals):
        later = sum(_least(each) for each in positionals[index + 1:])
        if positional.nargs is None:
            taken = min(left, 1)
        elif positional.nargs == "?":
            taken = 1 if left > later else 0
        else:
            taken = max(left - later, _least(positional) if left else 0)
        if taken < _least(positional):
            if positional.dest == "action" and actions:
                raise _usage(command, "the action is missing", _alternatives(actions), "none")
            missing = [_operand_name(each) for each in positionals[index:] if _least(each)]
            raise _usage(command, "an operand is missing", " ".join(missing), "none")
        word = operands[len(operands) - left] if taken else None
        if word is not None and positional.dest == "action" and actions and word not in actions:
            raise _usage(command, f"{word} is no action of {command}", _alternatives(actions), word)
        if word is not None and positional.dest == "action" and actions:
            at = f"{command} {word}"
        left -= taken
    if left:
        extra = operand(operands[len(operands) - left])
        taken_operands = [_operand_name(each) for each in positionals if each.dest != "action"]
        raise _usage(at, f"{extra} is no operand of {at}", " ".join(taken_operands) or "no operand", extra,
                     help_of=command)
    for slot in parser.required:
        if not set(given) & set(slot):
            raise _usage(command, "a required option is missing", _alternatives(slot), "none")


def is_blank(text: str) -> bool:
    """Whether `text` is a blank that a printed line left to fill in, `<title>` (ADR-26.2.24.2)."""
    bare = text.strip()
    within = bare[1:-1]
    return bare.startswith("<") and bare.endswith(">") and within != "" and "<" not in within and ">" not in within


def _values(parser: _Parser, words: Iterable[str]) -> Iterator[str]:
    """Each of `words`, the value alone where a word joins one to an option of `parser` (`--reason=<why>`)."""
    remaining = iter(words)
    for word in remaining:
        if word == "--":
            break
        known = parser.known(word)
        yield word.partition("=")[2] if known is not None and known[1] else word
    yield from remaining


def _refuse_blank(root: _Parser) -> None:
    """Refuse the first blank of the line as typed, given to a command that writes (AC-draft-48361a-1)."""
    found = _after(root)
    if found is None or found[0].reads:
        return
    parser, _ = found
    blank = next(filter(is_blank, _values(parser, getattr(root.parsed, "typed", root.words))), None)
    if blank is not None:
        named = pattern_in_next(visible(blank), [blank.strip()[1:-1]], "the blank named above", quotes=True)
        raise fail("E-CLI-USAGE", parser.location(), f"{literal(blank)} is a blank to fill in",
                   "your own words or value in its place", literal(blank),
                   f"write what {named} stands for, then run it again")


NEAREST_COMMANDS = 3
NEAREST_EDITS = 2


def _nearest(refused: TesseraError, parser: _Parser, word: str) -> TesseraError:
    """`refused`, the refusal of `word`, a word that is no command at its position, with a "did you mean" for each
    command of `parser` within `NEAREST_EDITS` edits of it (an insertion, a deletion, a substitution or a swap of two
    adjacent letters each counting 1), at most `NEAREST_COMMANDS`, nearest first, then by name (ADR-26.2.24.2); with
    none, `refused` itself."""
    from ..foundation.spelling import distance  # here: only a refusal counts edits, so a help loads no more
    near = sorted((distance(word, name), name) for name in parser.commands if distance(word, name) <= NEAREST_EDITS)
    if not near:
        return refused
    named = tuple({"argument": word, "address": f"{parser.location()} {name}", "title": None,
                   "why": COMMAND_SUGGESTION} for _, name in near[:NEAREST_COMMANDS])
    return TesseraError(replace(refused.diagnostics[0], suggestions=named))


def _usage(location: str, message: str, expected: str, found: str, help_of: str | None = None) -> TesseraError:
    """`E-CLI-USAGE` at `location`, a command line, `next` the help of `help_of`, the command, when the location is
    one of its actions, else of `location`."""
    return fail("E-CLI-USAGE", location, message, expected, found, f"{help_of or location} --help")


def _after(root: _Parser) -> tuple[_Parser, tuple[str, ...]] | None:
    """The parser of the command the words `root` last parsed name, read down the table (`_levels`), and the words
    written after it; None when they name no command."""
    levels = _levels(root, root.words)
    return levels[-1] if len(levels) > 1 else None


def _serves(root: _Parser) -> bool:
    """Whether the command line `root` last parsed serves a protocol on standard output: a command that only
    serves one (`tessr system lsp`), or a command that serves with no action given it (`tessr system mcp --client
    <name>`), judged from the words written, so that a misspelt action is no served door."""
    found = _after(root)
    if found is None or found[0].declared is None:
        return False
    parser, words = found
    if parser.declared.serves:
        return True
    return parser.declared.served is not None and not parser.read(words)[0]


def _json_refusal(root: _Parser) -> bool:
    """Whether a refusal of the command line `root` last parsed is written as one JSON object on standard output: the
    word `--json` written before any `--`, except after the name of a command that only serves a protocol (`tessr
    system lsp`): its standard output is the protocol's stream, so its refusal is text on standard error. A
    `--json` written before the command's name is the root's, refused there as JSON (the first defect)."""
    words = root.words[:root.words.index("--")] if "--" in root.words else root.words
    found = _after(root)
    if found is None or found[0].declared is None or not found[0].declared.serves:
        return "--json" in words
    return "--json" in words[:len(root.words) - len(found[1]) - 1]


def _refuse_served_options(root: _Parser) -> None:
    """Refuse `--json` and `--color` given a command that serves with no action (`tessr system mcp --client <name>`):
    they apply to its actions. The first of them written is named."""
    found = _after(root)
    if found is None or found[0].declared is None or found[0].declared.served is None:
        return
    parser, words = found
    operands, given = parser.read(words)
    written = [name for name in given if name in SHARED_OPTIONS]
    if not operands and written:
        command = parser.location()
        raise _usage(command, f"{written[0]} applies to an action of {command}",
                     _alternatives([name for name, _ in parser.declared.actions]), "none")


def _built(owner: _Parser, declared: tuple[Command, ...], commands: dict[str, _Parser], required: bool) -> None:
    """The parsers of `declared`, each a subcommand of `owner`, recorded in `commands` by path, each with its
    `--json` and `--color` when it prints, its `action` operand when it takes one, and its own subcommands, which a
    word that holds them may be given without (`tessr setup` prints its help)."""
    named = {"dest": "command"} if owner.root is None else {}
    sub = owner.add_subparsers(required=required, parser_class=_Parser, **named)
    for each in declared:
        cmd = owner.command(each, sub)
        commands[" ".join(cmd.path)] = cmd
        if each.prints:
            needs = WITH_AN_ACTION if each.served is not None else ""
            cmd.add_argument("--json", action="store_true", help=f"{needs}print the API response unchanged")
            cmd.add_argument("--color", choices=COLOR_CHOICES, default="auto", metavar="<when>", kind=CHOICE,
                             help=f"{needs}colour the text output: auto (default: on a terminal), always, never")
        if each.actions:
            cmd.act()
        if each.subcommands:
            _built(cmd, each.subcommands, commands, False)


def _parser() -> _Parser:
    parser = _Parser(prog="tessr")
    commands: dict[str, _Parser] = {}
    _built(parser, tuple(command for _, declared in COMMANDS for command in declared), commands, True)

    status = commands["status"]
    status.add_argument("registry", nargs="?", default=None, help="a declared registry: list its entries", kind=REGISTRY)
    status.add_argument("--tree", default=None, help="with a registry: default, worktree (default), staged, or a "
                                                      "revision", kind=TREE)
    status.add_argument("--offset", type=int, default=None,
                        help="with a registry: the position of the first number to list", kind=NONE)
    validate = commands["setup validate"]
    validate.add_argument("--worktree", action="store_true", help="validate the working-tree files instead of the default branch")
    check = commands["check"]
    check.add_argument("--tree", default=None, help="default, worktree (default), staged, or a revision", kind=TREE)
    commands["system post-rewrite"].add_argument("word", metavar="<word>", choices=("rebase", "amend"), kind=CHOICE,
                                                 help="what git made, as it tells the hook: rebase or amend")
    for judging in ("check", "fix", "fix renumber"):
        commands[judging].add_argument("--was", metavar="commit", default=None, action=_Once, kind=REVISION,
                                    help="the commit your work was at before a rebase, an amend or a squash rewrote it: "
                                         "judge its lines as the merge of the two would")
    check.add_argument("--changed", action="store_true", help="judge only what a change relative to HEAD can affect")
    check.add_argument("--debt", action="store_true", help="list each finding counted as debt, which never blocks a commit")
    check.add_argument("--fetched", action="store_true",
                       help="state that the ledgers were just fetched: an id above the fetched counter is then a "
                            "wrong id, not one to fetch")
    check.add_argument("--propose", metavar="PATH",
                       help="judge the bytes on standard input as PATH would hold them, as the commit would; write "
                            "nothing", kind=FILES)
    check.add_argument("--code", action="append", default=[], metavar="code",
                       help="print only the findings of this code, or of a family written E-CITE-* (repeatable); the "
                            "verdict, the summary and the exit stay the whole judgement's", kind=CODE)
    check.add_argument("--path", action="append", default=[], metavar="path",
                       help="print only the findings located in this file or under this folder (repeatable)", kind=FILES)
    brief = commands["brief"]
    brief.add_argument("term", help="an address, or a declared name", kind=TERM)
    brief.add_argument("--tree", default="worktree", help="default, worktree (default), staged, or a revision", kind=TREE)
    brief.add_argument("--short", action="store_true",
                       help="the neighbours and the coverage as counts, with the commands that list them")
    brief.add_argument("--list", dest="listed", metavar="block", values=tuple(BRIEF_LIST_WORDS),
                       help="cites, cited-by or outside-policy: that block of the long brief alone, 100 items a page", kind=CHOICE)
    brief.add_argument("--offset", metavar="n", help="with --list: the position of the page's first item", kind=NONE)
    find = commands["find"]
    find.add_argument("registry", nargs="?", default=None, kind=REGISTRY,
                      help="a declared registry, by its key or its prefix; with --plan and none, every registry")
    find.add_argument("--every-registry", dest="every", action="store_true",
                      help="search every registry by words or --regex: every operand is then a word")
    find.add_argument("words", nargs="*", metavar="word", kind=NONE,
                      help="a passage is kept when it holds every word; a quoted phrase is one word")
    find.add_argument("--n", metavar="ranges", kind=NONE, help="the entries of these numbers: 10..20,35,40..")
    find.add_argument("--title", metavar="pattern", kind=NONE, help="the entries whose title matches the pattern")
    find.add_argument("--section", action="append", default=[], metavar="selector", kind=NONE,
                      help="the part a declared section's title names, or what follows the id in its address, and "
                           "everything under it (repeatable)")
    find.add_argument("--heading", metavar="pattern", kind=NONE,
                      help="the headings whose title matches the pattern, and everything under them")
    find.add_argument("--depth", metavar="ranges", kind=NONE, help="the parts at these depths, the entry at 0: 1..2")
    find.add_argument("--kind", action="append", default=[], metavar="kind", values=wire.FIND_KINDS, kind=CHOICE,
                      help="entry, heading or item: the parts of this kind (repeatable)")
    find.add_argument("--where", action="append", default=[], metavar="predicate", kind=NONE,
                      help="'<name> <operator> <value>', '<name>' or '!<name>': a declared field, state or "
                           "superseded-by (repeatable)")
    find.add_argument("--regex", metavar="pattern", kind=NONE,
                      help="the passages one of whose lines matches the pattern, in place of words")
    find.add_argument("--any", action="store_true", help="keep a passage that holds one of the words")
    find.add_argument("--plan", action="store_true",
                      help="print what the registry declares and what each filter leaves; no text")
    find.add_argument("--list", dest="listed", action="store_true", help="print each hit's line, without its text")
    find.add_argument("--order", metavar="order", values=wire.FIND_ORDERS, kind=CHOICE,
                      help="rank (words) or address (everything else): the order of the hits")
    find.add_argument("--tree", default="worktree", help="default, worktree (default), staged, or a revision", kind=TREE)
    find.add_argument("--offset", metavar="n", kind=NONE, help="the position of the page's first hit")
    find.add_argument("--max-results", dest="max_results", metavar="n", kind=NONE,
                      help="the hits of one answer: 12, or 100 under --list; at most 100")
    find.add_argument("--max-bytes", dest="max_bytes", metavar="n", kind=NONE,
                      help="the bytes of the hits' text in one answer: 12000")
    commands["setup converge"].add_argument(
        "--plan", action="store_true", help="print the actions without performing them")
    commands["setup converge"].add_argument(
        "--new-ledger", dest="new_ledger", action="append", default=[], metavar="key", kind=REGISTRY,
        help="start this registry's missing ledger (repeatable): it passes on the word of whoever owns the numbers, and "
        "has no place in a script that runs twice")
    agents = commands["setup agents"]
    agents.add_argument("--plan", action="store_true",
                        help="print each file it would write, and the diff and question of each it would edit; "
                             "write nothing")
    agents.add_argument("--edit", action="append", default=[], metavar="path", kind=FILES,
                        help="add its block to this file the project holds, unasked (repeatable)")
    agents.add_argument("--leave", action="append", default=[], metavar="path", kind=FILES,
                        help="leave this file the project holds as it is, unasked (repeatable)")
    commands["system fetch"].add_argument("--plan", action="store_true",
                                          help="print the git fetch it would run; run nothing")
    commands["system fetch"].add_argument("--rebuild-marks", action="store_true",
                                          help="write a high-water file that does not read again, from this "
                                               "clone's ledger view, then fetch")
    mint = commands["mint"]
    mint.add_argument("registry", help="a registry's key, or the global registry's key to declare a name; tessr "
                                       "status lists both", kind=REGISTRY)
    mint.add_argument("title", help="the entry's title, or the global registry's name to declare", kind=NONE)
    mint.add_argument("--also", action="append", default=[], metavar="title",
                      help="another title of the same registry (repeatable): the titles take the next numbers in the "
                           "order typed, all granted together or none", kind=NONE)
    mint.add_argument("--provisional", action="store_true", help="take a Provisional id, final once tessr sync runs: required with the remote unreachable, a "
                           "choice to refactor otherwise")
    mint.add_argument("--alias", action="append", default=[], metavar="name",
                      help="the global registry: an alias bound with the name (repeatable)", kind=NONE)
    mint.add_argument("--in", dest="into", metavar="file", help="the global registry: the declaring file to write into", kind=FILES)
    mint.add_argument("--plan", action="store_true",
                      help="print the id and the bytes it would write, or for the global registry every citation "
                           "the names would make; write nothing")
    commands["system mcp"].add_argument(
        "--client", metavar="name",
        help="with no action, required: the client name the door is admitted on, from the plugin's declaration", kind=NONE)
    commands["system mcp"].add_argument(
        "--kb", metavar="dir",
        help="with no action: the knowledge folder the door serves, inside a clone too",
        kind=FOLDERS).served_optional = True
    init = commands["init"]
    init.add_argument("--preset", choices=["decisions", "planning", "full"], kind=CHOICE)
    init.add_argument("--plan", action="store_true",
                      help="print the draft and the bytes it would write, ask nothing, write nothing")
    init.add_argument("--defaults", action="store_true", help="take every default, ask nothing")
    adopt = commands["adopt"]
    adopt.add_argument("paths", nargs="*", metavar="path", help="a candidate file, or a storage directory", kind=FILES)
    adopt.add_argument("--plan", action="store_true", help="print the ids the adoption would record, write nothing")
    adopt.add_argument("--provisional", action="store_true",
                       help="write each file's or row's adopt line to .tessera/moves and grant nothing; tessr sync "
                            "adopts it in its turn")
    commands["sync"].add_argument("--plan", action="store_true",
                                  help="list each grant with the id it would get now, every rewrite and every drafted act "
                                       "it would record, then its digest; write nothing")
    commands["sync"].add_argument("--digest", metavar="hex", default=None, kind=NONE,
                                  help="apply only the plan of this digest, as --plan printed it")
    commands["draft stop"].add_argument("--plan", action="store_true",
                                        help="list what the validation would write, then its digest; write nothing")
    commands["draft stop"].add_argument("--digest", metavar="hex", default=None, kind=NONE,
                                        help="apply only the plan of this digest, as --plan printed it")
    relink = commands["relink"]
    relink.add_argument("id", kind=ENTRY)
    relink.add_argument("path", kind=FILES)
    relink.add_argument("--now", action="store_true",
                        help="record the new locator in the ledger at once, writing no line to .tessera/moves")
    retire = commands["retire"]
    retire.add_argument("id", nargs="?", default=None, kind=ENTRY)
    retire.add_argument("--name", default=None, help="a name of a global entry to retire, the entry kept", kind=NAME)
    retire.add_argument("--reason", default="", help="one line, recorded in the ledger", kind=NONE)
    retire.add_argument("--by", default=None,
                        help="the successor, recorded in the ledger: an address, or with --name a name", kind=TERM)
    retire.add_argument("--release", action="store_true",
                        help="release the name, or every name of the global entry, to plain words, never bound to another entry")
    retire.add_argument("--force", action="store_true",
                        help="withdraw an entry the default branch binds, with no successor")
    retire.add_argument("--now", action="store_true",
                        help="write the ledger at once, rather than a line of .tessera/moves that tessr sync records "
                             "once it lands")
    retire.add_argument("--plan", action="store_true",
                        help="print what it would record, write nothing")
    commands["explain"].add_argument("word", nargs="?", default=None, kind=EXPLAINED,
                                     help="a word of tessr's output, an error code, cases, or a case's address "
                                          "(UC-<n> or UC-<n>.<k>); none lists them all")
    resolve = commands["resolve"]
    resolve.add_argument("address", kind=ADDRESS)
    resolve.add_argument("--tree", default="worktree", help="default, worktree (default), staged, or a revision", kind=TREE)
    commands["fix"].add_argument("--plan", action="store_true",
                                 help="print the rewrites as a diff git apply applies, write nothing")
    migrate = commands["registry migrate"]
    migrate.add_argument("registry", kind=REGISTRY)
    migrate.add_argument("--plan", action="store_true", help="print the diff, write nothing")
    move = commands["registry move"]
    move.add_argument("registry", kind=REGISTRY)
    move.add_argument("--path", help="the new storage path", kind=FILES)
    move.add_argument("--template", help="the new file-name template (a directory registry)", kind=NONE)
    move.add_argument("--plan", action="store_true", help="print the moves and the configuration diff, write nothing")
    renumber = commands["fix renumber"]
    renumber.add_argument("pairs", nargs="+", metavar="<from>=<to>",
                          help="rewrite the refused citations of <from> and record where it went; <to> an address, "
                               "its entry, or - for a section dropped on purpose", kind=PAIR)
    renumber.add_argument("--plan", action="store_true", help="print the diff, write nothing")
    named = commands["fix name"]
    named.add_argument("names", nargs="*", metavar="name", help="<old> <new>: rewrite refused citations of <old>", kind=NAME)
    named.add_argument("--plan", action="store_true", help="print the diff, write nothing")
    confirm = commands["fix confirm"]
    confirm.add_argument("addresses", nargs="+", metavar="address", kind=ADDRESS)
    confirm.add_argument("--plan", action="store_true", help="print the lines, write nothing")
    reset = commands["ledger reset"]
    reset.add_argument("registry", kind=REGISTRY)
    reset.add_argument("--plan", action="store_true", help="print what the reset would do and its digest, write nothing")
    reset.add_argument("--include", action="append", default=[], metavar="sha",
                       help="a ledger history to join, by its head commit (repeatable)", kind=NONE)
    reset.add_argument("--floor", type=int, metavar="n", help="raise the next number above n", kind=NONE)
    reset.add_argument("--unknown", choices=["released"], help="release every number no reachable history records",
                       kind=CHOICE)
    reset.add_argument("--confirm", metavar="registry", help="the registry's key, typed: applies the reset", kind=NONE)
    reset.add_argument("--digest", metavar="hex", help="the digest of the plan being confirmed", kind=NONE)
    restored = commands["ledger restore"]
    restored.add_argument("id", nargs="?", default=None, kind=ENTRY)
    restored.add_argument("--name", default=None, help="a retired or released name to return to its entry", kind=NAME)
    restored.add_argument("--plan", action="store_true", help="print what the restore would return and its digest, "
                                                              "write nothing")
    restored.add_argument("--now", action="store_true", help="write the ledger at once, once confirmed")
    restored.add_argument("--confirm", metavar="registry", help="the registry's key, typed: applies the restore",
                          kind=NONE)
    restored.add_argument("--digest", metavar="hex", help="the digest of the plan being confirmed", kind=NONE)
    cleared = commands["setup clear"]
    cleared.add_argument("--plan", action="store_true", help="print what the clear would remove and its digest, write "
                                                             "nothing")
    cleared.add_argument("--confirm", metavar="project", help="the project's name, typed: applies the clear", kind=NONE)
    cleared.add_argument("--digest", metavar="hex", help="the digest of the plan being confirmed", kind=NONE)
    purge = commands["ledger purge"]
    purge.add_argument("registry", help="the key of the registry no longer declared", kind=NONE)
    purge.add_argument("--plan", action="store_true", help="print what the purge would do and its digest, write nothing")
    purge.add_argument("--confirm", metavar="registry", help="the registry's key, typed", kind=NONE)
    purge.add_argument("--digest", metavar="hex", help="the digest of the plan being confirmed", kind=NONE)
    exported = commands["kb export"]
    exported.add_argument("view", help="the view's name, a table [views.<name>] of the policy file", kind=NONE)
    exported.add_argument("--policy", default=POLICY_FILE, metavar="file",
                          help=f"the view policy file (default: {POLICY_FILE})", kind=FILES)
    exported.add_argument("--tree", default="default", kind=TREE,
                          help="default (default), or a revision; --plan also reads worktree and staged")
    exported.add_argument("--out", metavar="file", help="the file to write (default: <view>.kb.zip)", kind=FILES)
    exported.add_argument("--plan", action="store_true",
                          help="print what the view shows and every citation that leaves it, write nothing")
    commands["kb text"].add_argument("file", help="the knowledge base file", kind=FILES)
    merged = commands["kb merge"]
    merged.add_argument("folder", nargs="?", help="the knowledge folder (default: the one found)", kind=FOLDERS)
    merged.add_argument("--out", metavar="file", help="the file to write, outside the folder (default: merged.kb.zip)",
                        kind=FILES)
    for action in ("status", "stop"):
        commands[f"system engine {action}"].add_argument(
            "--kb", metavar="dir", help="the knowledge folder whose engine this is, inside a clone too", kind=FOLDERS)
    imported = commands["kb import"]
    imported.add_argument("file", help="the knowledge base file", kind=FILES)
    imported.add_argument("--kb", metavar="dir", help="the knowledge folder whose engine imports it", kind=FOLDERS)
    verified = commands["kb verify"]
    verified.add_argument("file", help="the knowledge base file", kind=FILES)
    verified.add_argument("--expect", metavar="sha256", help="the file's SHA-256 expected: refuse any other",
                          kind=NONE)
    verified.add_argument("--trust", metavar="file", help="the trust file to verify its signature under", kind=FILES)
    verified.add_argument("--max-load-bytes", type=int, metavar="n",
                          help="the bytes one member may inflate to (default: the trust file's, else 268435456)",
                          kind=NONE)
    commands["system graph"].add_argument("--tree", default="worktree", kind=TREE,
                                          help="default, worktree (default), staged, or a revision")
    hint = commands["system hint"]
    hint.add_argument("text", help="the text, or - to read it from standard input", kind=NONE)
    hint.add_argument("--hook", choices=["claude-code"], help="the agent host's hook door (reads its JSON on standard "
                                                               "input, never refuses)", kind=CHOICE)
    hint.add_argument("--session", action="store_true", help="with --hook: request an engine start, print nothing")
    declared = commands["setup declare"]
    declared.add_argument("path", help="the folder of documents, or with --global the declaring file, relative to "
                                       "the current directory", kind=FOLDERS)
    declared.add_argument("--global", dest="declares_global", action="store_true",
                          help="declare the global registry, whose names the file's table declares; the file is "
                               "created when absent; it joins a configuration that declares a registry, and the file "
                               "lies outside every registry's folder")
    declared.add_argument("--key", metavar="key", help="the registry's key; default: tessr's for a folder init "
                                                       "recognises, else the folder's name; lexicon with --global", kind=NONE)
    declared.add_argument("--prefix", metavar="PREFIX", help="the registry's prefix, taken for good once its ledger exists; "
                                                             "required for a folder init does not recognise; TERM "
                                                             "with --global", kind=NONE)
    declared.add_argument("--title", metavar="title", help="the registry's title; default: tessr's, or the key's "
                                                           "words; Lexicon with --global", kind=NONE)
    declared.add_argument("--column", metavar="header", help="with --global: the header cell of the column that holds "
                                                             "the names; default: Name, else Term", kind=NONE)
    declared.add_argument("--plan", action="store_true", help="print the declaration diff, write nothing")
    declared.add_argument("--debt", action="append", default=[], metavar="folder",
                          help="keep as debt each file of this folder that brings a finding, written to citations.debt: "
                               "judged and counted, never blocking", kind=FILES)
    declared.add_argument("--fix", action="append", default=[], metavar="folder",
                          help="fix the findings this folder brings: they block a commit until fixed", kind=FILES)
    declared.add_argument("--history", action="append", default=[], metavar="pattern",
                          help="record the files the pattern matches as history: read, never judged", kind=FILES)
    declared.add_argument("--exclude", action="append", default=[], metavar="pattern",
                          help="exclude the files the pattern matches: not read", kind=FILES)
    declared.add_argument("--record", action="append", default=[], metavar="file",
                          help="of the files that state one number, the record: kept a candidate, the others "
                               "excluded", kind=FILES)
    declared.add_argument("--candidates", choices=["named", "numbered", "all"],
                          help="named: the folder's candidates are the files its template names; numbered: the files whose "
                               "names hold a number, each its document's; all: every markdown "
                               "file (the default, but for the root and a folder holding a numbering of its own)",
                          kind=CHOICE)
    declared.add_argument("--reused", action="append", default=[], metavar="id",
                          help="a number history gave to two documents, declared reused: read from the deletion of "
                               "its earlier document", kind=NONE)
    moved = commands["setup horizon"]
    moved.add_argument("commit", help="the new horizon: a first-parent commit of the default branch, any revision git "
                                      "resolves", kind=REVISION)
    moved.add_argument("--plan", action="store_true", help="print what the move frees, write nothing")
    found = commands["setup detect"]
    found.add_argument("registries", nargs="*", metavar="registry", help="default: every declared registry", kind=REGISTRY)
    found.add_argument("--plan", action="store_true", help="print the declaration diff, write nothing")
    found.add_argument("--shape", action="store_true",
                       help="also propose the entry shape of a registry that declares none")
    for command in LISTED_BY_VERBOSE:
        commands[command].add_argument("--verbose", action="store_true", help=LISTED_HELP)
    for command in STAMPED:
        commands[command].add_argument("--verbose", action="store_true", help=VERBOSE_HELP)
    commands["system completion"].add_argument("shell", choices=SHELLS, kind=CHOICE,
                                               help="bash, zsh or fish: the shell whose script to print")
    commands["system completion"].epilog = "\n".join(
        ["load it in every new shell, and in this one, with the line of your shell:",
         *(f"  {shell}: {line}" for shell, line in LOADING.items())])
    commands["system complete"].add_argument("words", nargs="*", metavar="word", kind=NONE,
                                             help="after --: the words after tessr, the last the one to complete")
    return parser


OWN_REPOSITORY = ("init", "setup")
"""The commands that act on the git repository their folder lies in, whatever lies below it (ADR-37.2.1)."""
FOLDER_READS = ("brief", "resolve", "status", "check", "system hint")
KB_NAMED = ("kb import", "system engine status", "system engine stop")
"""The commands whose `--kb` names the knowledge folder they act on, inside a clone too (ADR-30.2.7): the engine a
file is sent to, and the engine whose state is read or which is stopped, since the folder is read when it starts."""
"""The commands a folder above its clone serves (ADR-37.2.3), with `tessr system mcp`'s door, which locates its clone
itself: every other command that needs a clone is refused there `E-ROOT-WRITE`."""


def _located(command: str, typed: list[str], kb: str | None = None) -> Located:
    """The working tree `command`, typed as `typed` in this process's folder, acts on: the folder's own repository for
    `init` and `setup`, `setup converge` outside any refused `E-KB-READONLY` by the engine of the knowledge folder
    found there, else the knowledge folder `kb`, the command's `--kb`, names, inside a clone too, else the Tessera
    clone the folder reads (`client.locate`), or outside a clone the knowledge folder read in its place
    (ADR-30.2.7); refused `E-ROOT-WRITE` when that clone lies below the folder and `command` is not one of
    `FOLDER_READS`."""
    from .client import Located, find_worktree, locate  # here: only a command that reaches the repository locates it

    if command.split(" ", 1)[0] in OWN_REPOSITORY:
        try:
            return Located(find_worktree(current_folder()))
        except TesseraError:
            if command != "setup converge":
                raise
            served = locate(current_folder(), kb)
            if served.kb is None:
                raise
            return served
    located = locate(current_folder(), kb)
    if located.clone is not None and command not in FOLDER_READS:
        raise fail("E-ROOT-WRITE", f"tessr {command}", f"this folder is no Tessera clone: tessr reads the one below "
                   f"it, {located.clone}, and changes nothing in it from here", "a read: tessr brief, resolve, status, "
                   "check, system hint or system mcp", f"tessr {command}",
                   f"cd {file_operand(located.clone)} && {' '.join(operand(word) for word in ['tessr', *typed])}")
    return located


def _merge_folder(named: str | None) -> tuple[Path, Folder]:
    """The knowledge folder `tessr kb merge` reads (ADR-30.2.8), and the same open and judged: the one it names, else the one
    found as every command finds it outside a clone (ADR-30.2.7). Inside a clone none is found, and `TESSR_KB_DIR` is not read there: refused
    `E-KB-IN-CLONE`, naming the folder to give."""
    from ..kb import kbfolder as folders
    from .client import Located, survey  # here: only a merge that names no folder looks for one

    if named is not None:
        folder = Path(named)
        held = folders.opened(folder)
        if held is None:
            raise fail("E-CLI-USAGE", named, "the knowledge folder is no directory", "a directory holding *.kb.zip "
                       "files and their trust.toml", named, "name a knowledge folder: tessr kb merge <folder>")
        return folder, held
    found = survey(current_folder())
    if isinstance(found, Located) and found.kb is not None:
        return found.kb, folders.entered(*folders.ASKED[found.kb])
    if isinstance(found, Located):
        raise fail("E-KB-IN-CLONE", str(found.worktree), "this folder reads a clone of a Tessera repository, so no "
                   "knowledge folder is found here", "a knowledge folder", str(found.worktree),
                   "name the knowledge folder: tessr kb merge <folder>")
    raise fail("E-CLI-USAGE", str(current_folder()), "no knowledge folder is found here", "a folder named by "
               "TESSR_KB_DIR, or .tessera/kb/ here or above", "none",
               "name the knowledge folder: tessr kb merge <folder>")


def _refuse_operands(args: argparse.Namespace, command: str, root: _Parser) -> None:
    """Refuse, before any engine is reached, what the parser's declarations cannot say: `tessr status`'s `--tree`,
    `--offset` and `--verbose` without a registry, whose entries they list and stamp (ADR-26.2.4, ADR-26.2.20);
    `check`'s `--code` and `--path` (`_refuse_filters`)."""
    if command == "check":
        _refuse_filters(args, root)
    if command == "fix" and args.fix_paths:
        worktree = _located(command, args.typed).worktree
        for path in args.fix_paths:
            refused = wire.fix_path_refusal(worktree, _path_from_cwd(path, worktree))
            if refused is not None:
                raise refused
    if command == "status" and args.registry is None:
        given = next((name for name, value in (("--tree", args.tree), ("--offset", args.offset)) if value is not None),
                     None)
        if given is not None:
            raise _usage("tessr status", f"{given} lists one registry's entries", "<registry>", "none")
        if args.verbose:
            raise _usage("tessr status", "--verbose prints the stamp of one registry's entries", "<registry>", "none")


FILTERS = ("--code", "--path")
"""`check`'s options that select which findings are printed, never which are judged (ADR-32.2.10)."""
FAMILY = "*"
"""The end of a `--code` value that names a family of codes, `E-CITE-*`: every code that starts with what precedes it."""
NEAR_CODE = 2
"""The edit distance within which a refused `--code` names the codes it may have meant."""


def _codes(value: str) -> list[str]:
    """The codes `tessr` raises (`CATALOG`) that a `--code` value names, compared without case: the code itself,
    or each code of its family; none when it names no code `tessr` raises."""
    wanted = value.upper()
    if wanted.endswith(FAMILY):
        return [code for code in CATALOG if code.startswith(wanted[:-len(FAMILY)])]
    return [wanted] if wanted in CATALOG else []


def _refuse_filters(args: argparse.Namespace, root: _Parser) -> None:
    """Refuse `check --code` or `--path` with `--json`, whose answer is the whole judgement at one stamp, its `next:`
    the command line without them; and a `--code` that names no code `tessr` raises, naming the codes within
    `NEAR_CODE` edits of it (ADR-32.2.10). Both before any judgement."""
    given = [name for name, values in zip(FILTERS, (args.code, args.path)) if values]
    kept = " ".join(["tessr", *map(operand, _without_filters(root.commands["check"], root.words))])
    if given and args.json:
        raise fail("E-CLI-USAGE", "tessr check", "--json answers with the whole judgement: --code and --path select "
                   "the findings a text check prints", "tessr check --json without --code or --path",
                   " and ".join(given), kept)
    for value in args.code:
        if _codes(value):
            continue
        from ..foundation.spelling import distance  # here: only a refusal counts edits, so a help loads no more

        near = sorted((distance(value.upper(), code), code) for code in CATALOG)
        named = [code for far, code in near if far <= NEAR_CODE]
        meant = f"; did you mean {', '.join(named)}" if named else ""
        raise fail("E-CLI-USAGE", "tessr check --code", f"{value} is no code tessr raises{meant}",
                   "a code tessr raises, or a family such as E-CITE-*", operand(value),
                   f"see the code of each finding: {kept}")


def _without_filters(check: _Parser, words: tuple[str, ...]) -> list[str]:
    """`words`, the command line as typed, without each `--code` and `--path` of `check`'s parser and the value each
    takes."""
    kept: list[str] = []
    at = 0
    while at < len(words):
        word = words[at]
        known = check.known(word) if check.dash_led(word) else None
        at += 1
        if known is not None and check.names[known[0]] in FILTERS:
            at += 0 if known[1] else 1
            continue
        kept.append(word)
    return kept


@dataclass(frozen=True)
class _Selection:
    """The findings a text `check` prints (ADR-32.2.10): those of one of `codes`, when any is given, located in or
    under one of `paths`, when any is given: repository paths, or, read from the folder above the clone, paths written
    from that folder as the answer's are (ADR-37.2.3). It selects lines; the verdict, the summary and the exit stay the
    whole judgement's."""

    codes: frozenset[str]
    paths: tuple[str, ...]

    @classmethod
    def of(cls, args: argparse.Namespace, worktree: Path, clone: str | None) -> _Selection | None:
        """The selection `args` give, their paths read from the current directory in the frame of the answer, whose
        `clone` names the clone below the folder, or None inside it."""
        if not (args.code or args.path):
            return None
        paths = (_path_from_cwd(path, worktree) for path in args.path)
        return cls(frozenset(code for value in args.code for code in _codes(value)),
                   tuple(paths if clone is None else (f"{clone}/{path}" if path else clone for path in paths)))

    def selects(self, code: str, path: str | None) -> bool:
        if self.codes and code not in self.codes:
            return False
        return not self.paths or path is not None and any(
            given == "" or path == given or path.startswith(given + "/") for given in self.paths)


def _brief_list(args: argparse.Namespace) -> dict[str, Any]:
    """The `list` and `offset` of `tessr brief <address> --list <block> [--offset n]` (ADR-10.2): a page of one
    neighbour block of the long brief. `--list` with `--short`, which counts that block, and `--offset` without
    `--list`, or other than a position, and a block of no such name, are refused `E-CLI-USAGE` before any request."""
    if args.listed is not None and args.listed not in BRIEF_LIST_WORDS:
        raise fail("E-CLI-USAGE", "tessr brief", "--list names one neighbour block of the brief",
                   "cites, cited-by or outside-policy", f"--list {args.listed}",
                   f"tessr brief {operand(args.term)} --list cited-by")
    if args.listed is not None and args.short:
        raise fail("E-CLI-USAGE", "tessr brief", "--list pages one block of the long brief, which --short counts",
                   "--list without --short", "--list with --short",
                   f"tessr brief {operand(args.term)} --list {args.listed}")
    if args.offset is not None and args.listed is None:
        raise fail("E-CLI-USAGE", "tessr brief", "--offset pages the block --list names", "--offset with --list",
                   "--offset without --list", f"tessr brief {operand(args.term)} --list cited-by --offset {args.offset}")
    from ..foundation.numbers import number_of  # here: no command but this one loads it

    if args.offset is not None and number_of(args.offset) is None:
        raise fail("E-CLI-USAGE", "tessr brief", "--offset is a position in the block", "--offset 0 or more",
                   f"--offset {args.offset}", f"tessr brief {operand(args.term)} --list {args.listed}")
    if args.listed is None:
        return {}
    return {"list": BRIEF_LIST_WORDS[args.listed], "offset": int(args.offset or 0)}


def _names_tree(typed: list[str]) -> bool:
    """Whether the command as typed names a tree."""
    return any(word == "--tree" or word.startswith("--tree=") for word in typed)


def _was(args: argparse.Namespace) -> dict[str, list[str]]:
    """The old tip `--was` names, as the engine reads it; nothing without it."""
    return {} if args.was is None else {"was": [args.was]}


def _request(args: argparse.Namespace, command: str, worktree: Path) -> tuple[str, str, dict[str, Any] | None]:
    """The engine request the command `command` (its path, `fix renumber`) sends for `args`."""
    if command == "kb import":
        return "POST", "/v1/kb/import", {"path": os.path.join(os.getcwd(), args.file)}
    if command == "status":
        if args.registry is None:
            return "GET", "/v1/status", dict(LAZY_FETCH)
        return "POST", "/v1/registry", {"registry": args.registry, "tree": args.tree or "worktree",
                                        **({"offset": args.offset} if args.offset else {}), **LAZY_FETCH}
    if command == "setup validate":
        return "POST", "/v1/validate", {"source": "worktree" if args.worktree else "default"}
    if command == "check":
        if args.propose is not None:
            if args.tree is not None:
                raise fail("E-CLI-USAGE", "tessr check", "--propose judges the working tree with the proposed file",
                           "tessr check --propose <path> without --tree", f"--tree {args.tree}",
                           "drop --tree: --propose judges as the commit of those bytes would")
            text = _stdin_text("tessr check", "the proposed bytes are not UTF-8", "pass the file's bytes as UTF-8")
            return "POST", "/v1/check", {"tree": "worktree", "changed": True, "fetched": args.fetched,
                                         "propose": {"path": _path_from_root(args.propose, worktree), "text": text},
                                         **_was(args),
                                         **({} if args.json else VERDICT_FILES)}
        tree = args.tree or "worktree"
        return "POST", "/v1/check", {"tree": tree, "changed": args.changed, "fetched": args.fetched, "first": True,
                                     **_was(args),
                                     "index_file": _index_file() if tree == "staged" else None,
                                     **({} if args.fetched else LAZY_FETCH),
                                     **({} if args.json else VERDICT_FILES)}
    if command == "fix":
        return "POST", "/v1/fix", {"plan": args.plan, **_was(args),
                                   "paths": [_path_from_cwd(path, worktree) for path in args.fix_paths]}
    if command == "brief":
        return "POST", "/v1/brief", {"term": args.term, "tree": args.tree, **({"short": True} if args.short else {}),
                                     **_brief_list(args), **LAZY_FETCH, **({} if args.json else NAMED)}
    if command == "find":
        registry, words = (None, [args.registry, *args.words] if args.registry is not None else args.words) \
            if args.every else (args.registry, args.words)
        asked = {"registry": registry, "words": words, "n": args.n, "title": args.title,
                 "section": args.section, "heading": args.heading, "depth": args.depth, "kind": args.kind,
                 "where": args.where, "regex": args.regex, "any": args.any, "plan": args.plan, "list": args.listed,
                 "order": args.order, "offset": args.offset, "max_results": args.max_results,
                 "max_bytes": args.max_bytes}
        return "POST", "/v1/find", {"tree": args.tree, **{name: value for name, value in asked.items()
                                                          if value not in (None, False, [])}}
    if command == "setup hooks":
        return "POST", "/v1/hooks", None
    if command == "draft start":
        return "POST", "/v1/draft", None
    if command == "draft stop":
        if args.plan and args.digest is not None:
            raise fail("E-CLI-USAGE", "--digest", "--plan writes nothing and --digest applies the plan of its digest",
                       "--plan or --digest", "both", "read the plan first: tessr draft stop --plan")
        return "POST", "/v1/draft/stop", {"plan": args.plan,
                                          **({"digest": args.digest} if args.digest is not None else {})}
    if command == "system hint":
        if args.text != "-":
            return "POST", "/v1/hint", {"text": args.text, "tree": "worktree"}
        text = _stdin_text("tessr system hint", "the text is not UTF-8", "pass the text as UTF-8")
        return "POST", "/v1/hint", {"text": text, "tree": "worktree"}
    if command == "setup converge":
        return "POST", "/v1/converge", {"plan": args.plan, **({"new_ledger": args.new_ledger} if args.new_ledger else {})}
    if command == "system fetch":
        if args.plan and args.rebuild_marks:
            raise fail("E-CLI-USAGE", "--rebuild-marks", "--rebuild-marks writes this clone's marks: it has no plan",
                       "--plan or --rebuild-marks", "both", "rebuild them: tessr system fetch --rebuild-marks")
        return "POST", "/v1/fetch", {"plan": args.plan, **({"rebuild": True} if args.rebuild_marks else {})}
    if command == "mint":
        body = {"registry": args.registry, "title": args.title, "provisional": args.provisional, "plan": args.plan}
        if args.also:
            body["also"] = args.also
        if args.alias:
            body["aliases"] = args.alias
        if args.into is not None:
            body["in"] = _path_from_cwd(args.into, worktree)
        return "POST", "/v1/mint", body
    if command == "sync":
        if args.plan and args.digest is not None:
            raise fail("E-CLI-USAGE", "--digest", "--plan writes nothing and --digest applies the plan of its digest",
                       "--plan or --digest", "both", "read the plan first: tessr sync --plan")
        return "POST", "/v1/sync", {"plan": args.plan, **({"digest": args.digest} if args.digest is not None else {})}
    if command == "init":
        return "POST", "/v1/init", {"preset": args.preset, "plan": args.plan, "defaults": args.defaults}
    if command == "setup agents":
        return "POST", "/v1/init", _agents_body(args, args.plan, worktree)
    if command == "setup detect":
        return "POST", "/v1/detect", _detect_body(args, None)
    if command == "setup declare":
        if args.column is not None and not args.declares_global:
            raise fail("E-CLI-USAGE", "tessr setup declare", "--column names the global registry's column of names",
                       "--column with --global", "--column without --global",
                       "add --global to declare the global registry, or drop --column")
        if args.candidates is not None and args.declares_global:
            raise fail("E-CLI-USAGE", "tessr setup declare", "--candidates names a folder's candidates",
                       "--candidates without --global", "--candidates with --global",
                       "drop --candidates: the global registry's names are the rows of its file's table")
        return "POST", "/v1/declare", _declare_body(args, worktree, None)
    if command == "setup horizon":
        return "POST", "/v1/horizon", {"commit": args.commit, "plan": args.plan}
    if command == "adopt":
        if not args.paths:
            raise fail("E-CLI-USAGE", "tessr adopt", "adopt takes at least one path", "tessr adopt <path>… [--plan]",
                       "no path", "name a candidate file or a storage directory")
        return "POST", "/v1/adopt", {"paths": [_path_from_cwd(path, worktree) for path in args.paths], "plan": args.plan,
                                     **({"provisional": True} if args.provisional else {})}
    if command == "relink":
        return "POST", "/v1/relink", {"id": args.id, "path": _path_from_cwd(args.path, worktree),
                                      **({"now": True} if args.now else {})}
    if command == "retire":
        if args.name is not None:
            if args.force:
                raise fail("E-CLI-USAGE", "--force", "a name's retirement is a rename's act, never the end of a record",
                           'tessr retire --name "<name>" [--by "<name>" | --release] [--plan]', "--force with --name",
                           f"tessr retire --name {quoted(args.name)}"
                           + (f" --by {quoted(args.by)}" if args.by is not None else "")
                           + (" --release" if args.release else "") + (" --plan" if args.plan else ""))
            if args.id is not None or args.reason:
                raise fail("E-CLI-USAGE", "--name", "a name is retired apart from its entry, with no reason",
                           'tessr retire --name "<name>" [--by "<name>" | --release] [--plan]',
                           f"{args.id} with --name" if args.id is not None else "--reason with --name",
                           'retire the entry by its id alone, or the name with --name alone')
            return "POST", "/v1/retire", {"name": args.name, "by": args.by, "plan": args.plan,
                                          **({"release": True} if args.release else {}),
                                          **({"now": True} if args.now else {})}
        if args.id is None:
            raise fail("E-CLI-USAGE", "tessr retire", "retire takes an entry id, or --name",
                       'tessr retire <id> [--by <address>] [--reason <text>] [--release] [--force] [--plan], or tessr retire '
                       '--name "<name>" [--by "<name>" | --release] [--plan]', "no id",
                       "name the entry by its id, or the name with --name")
        return "POST", "/v1/retire", {"id": args.id, "reason": args.reason, "by": args.by, "plan": args.plan,
                                      **({"release": True} if args.release else {}),
                                      **({"force": True} if args.force else {}),
                                      **({"now": True} if args.now else {})}
    if command == "resolve":
        return "POST", "/v1/resolve", {"address": args.address, "tree": args.tree, **LAZY_FETCH}
    if command == "system graph":
        return "POST", "/v1/graph", {"tree": args.tree}
    if command == "registry migrate":
        return "POST", "/v1/migrate", {"registry": args.registry, "plan": args.plan}
    if command == "registry move":
        body = {"registry": args.registry, "plan": args.plan}
        body.update({name: value for name, value in (("path", args.path), ("template", args.template)) if value is not None})
        return "POST", "/v1/move", body
    if command == "fix renumber":
        written = next((pair for pair in args.pairs if "=" not in pair), None)
        if written is not None:
            raise fail("E-CLI-USAGE", "tessr fix renumber", "a pair is written <from>=<to>", "<from>=<to>",
                       written, "write each pair <from>=<to>: tessr fix renumber --plan <from>=<to>")
        pairs = [dict(zip(("from", "to"), pair.split("=", 1))) for pair in args.pairs]
        return "POST", "/v1/renumber", {"plan": args.plan, "pairs": pairs, **_was(args)}
    if command == "fix name":
        if len(args.names) not in (0, 2):
            raise fail("E-CLI-USAGE", "tessr fix name", "fix name takes no name or exactly two",
                       '"<old name>" "<new name>", or nothing', " ".join(args.names),
                       'to rewrite one name\'s citations: tessr fix name --plan "<old name>" "<new name>"; to rewrite every '
                       "retired name's: tessr fix name --plan")
        pair = args.names or [None, None]
        return "POST", "/v1/readdress", {"plan": args.plan, "from": pair[0], "to": pair[1]}
    if command == "fix confirm":
        return "POST", "/v1/confirm", {"addresses": args.addresses, "plan": args.plan}
    if command == "system index rebuild":
        return "POST", "/v1/index", {"rebuild": True}
    if command == "system identity":
        return "POST", "/v1/identity", {}
    if command == "ledger reset":
        return "POST", "/v1/reset", _reset_body(args, args.plan, args.confirm, args.digest)
    if command == "ledger purge":
        return "POST", "/v1/purge", _purge_body(args, args.plan, args.confirm, args.digest)
    if command == "ledger restore":
        return "POST", "/v1/restore", _restore_body(args, args.plan, args.confirm, args.digest)
    if command == "setup clear":
        return "POST", "/v1/clear", {"plan": args.plan, "confirm": args.confirm, "digest": args.digest}
    if command == "system mcp":
        if args.client is not None:
            raise fail("E-CLI-USAGE", f"tessr system mcp {args.action}", "--client names the client of a served door",
                       f"tessr system mcp {args.action}", f"--client {args.client}",
                       f"drop --client: tessr system mcp {args.action}")
        if args.kb is not None:
            raise fail("E-CLI-USAGE", f"tessr system mcp {args.action}", "--kb names the knowledge folder of a served "
                       "door", f"tessr system mcp {args.action}", f"--kb {args.kb}",
                       f"drop --kb: tessr system mcp {args.action}")
        if args.action == "status":
            return "GET", "/v1/door", None
        return "POST", "/v1/door", {"door": "mcp", "state": "closed" if args.action == "close" else "open"}
    raise ValueError(command)


EACH_CHOICE = ("each choice above takes all of these lines: to repair some and keep the others, first write the "
               "expected address in each line to repair, and ")
"""The notice's words before its ending, `stage it` for a squash not committed, `commit it` for any other work."""


HOOK_ADOPT = {"staged_if_policy": True, "plan": False}
"""The body of the commit hook's adoption, its first step, less its `index_file`."""


def _index_file() -> str | None:
    """The index a commit records, by absolute path, when git names one (`GIT_INDEX_FILE`, inside a hook); else
    None, the repository's own index."""
    index_file = os.environ.get(INDEX_FILE_ENV)
    return os.path.abspath(index_file) if index_file else None


ANCHOR_NOTICE = "tessr: notice[anchor]"
HOOK_NOTICES = {"tessr: notice[squash]": 2, "tessr: notice[rewrite]": 2, ANCHOR_NOTICE: 1,
                "tessr: notice[draft]": 2, "tessr: notice[move]": 2, "tessr: notice[shape]": 1,
                "tessr: notice[sync]": 2, "tessr: notice[config]": 2, "tessr: notice[horizon]": 1,
                "tessr: notice[debt]": 1, "tessr: notice[scope]": 2, "tessr: notice[name]": 2,
                "tessr: notice[moves]": 1, "tessr: notice[ledger]": 2, "tessr: notice[title]": 1}
"""The first words of each notice `tessr system pre-commit` prints on a pass, and its lines: a draft notice,
a move notice, a sync notice, a configuration notice, a scope notice and a name notice, two each, and a shape notice, a
horizon notice and a debt notice, one each; a moves notice, one (ADR-26.2.24.13, ADR-5.2); a ledger notice, two
(ADR-2.2); a title notice, one (ADR-5.2); a notice of a squash or of a rewritten work, two, but for `ONE_LINE_NOTICES`,
and an Anchor's after it, one (ADR-6.2). A `next:` line that follows those goes with them."""
ONE_LINE_NOTICES = ("tessr: notice[squash]: this squash lists", f"tessr: notice[rewrite]: {EACH_CHOICE}",
                    "tessr: notice[unread]: ")
"""The first words of the notices that name nothing to run, so have one line."""


def _pre_commit(client: Client, colour: _Colour, history: bool = True) -> int:
    """`tessr system pre-commit` (ADR-26.2.6), the pre-commit hook's whole behaviour, as two engine calls, and, without
    `history`, `tessr system pre-merge-commit`'s (ADR-26.2.18), whose check gives no verdict that reads the commit that
    wrote a line (`"history": false`),
    painted by `colour` (`_Colour.hooked`). A commit that holds no configuration while none has landed, which the
    adoption answers `unjudged` (ADR-8.2), exits 0 with no check, printing nothing but the notice of each remote read
    as cloned, empty (`offline_notice`), which the adoption names: it reads the Desired state whenever the check
    does. The staged adoption when the default branch's policy asks for it first,
    printed as `tessr adopt` prints, a refusal ending the run with its code; then `tessr check --tree staged
    --changed`, its whole output, its verdict, its refusals then the rest of its standard output, as the hook's capture
    read it: printed on standard output when it exits other than 0, its trailing newlines become one; on a pass, only
    the lines of each notice of `HOOK_NOTICES`, a line's notice read with its colour removed. After a refusal that names
    an item a squash moved, `anchor_notice`, once for the items of `check`'s own too. Then, or on a
    pass, `left_notices`, and `unread_notice`. The exit code is `check`'s."""
    from .rewrite_hook import Left, left_tips

    index_file = _index_file()
    _, adopted = client.request("POST", "/v1/adopt", {**HOOK_ADOPT, "index_file": index_file})
    for remote in adopted.get("offline", []):
        print(offline_notice(visible(remote), colour.out))
    if adopted.get("unjudged") is True:
        return EXIT_OK
    code = _print(adopted, "adopt", False, colour)
    if code != EXIT_OK:
        return code
    captured = io.StringIO()
    positions: list[str] = []
    said: dict[str, Any] = {}
    left = left_tips(Git(client.worktree), client.runtime.dir.parent) if history else Left([])
    with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
        try:
            _, payload = client.request("POST", "/v1/check", {"tree": "staged", "changed": True, "first": True,
                                                               "hook": True, "index_file": index_file,
                                                               **({} if history else {"history": False}),
                                                               **({"left": left.tips} if left.tips else {}),
                                                               **LAZY_FETCH, **VERDICT_FILES})
            said, payload = _left_apart(payload, left.unread)
            said = shown_answer(said)
            positions = said.get("positions", [])
            code = _print(payload, "check", False, colour)
        except TesseraError as exc:
            print(colour.errors(str(exc)), file=sys.stderr)
            code = exc.exit_code
    lines = captured.getvalue().rstrip("\n").split("\n")
    if code != EXIT_OK:
        print("\n".join(line for line in lines if not SPAN.sub("", line).startswith(ANCHOR_NOTICE)))
        for notice in (*left_notices(said, colour.out), *([anchor_notice(positions, colour.out)] if positions else []),
                       *unread_notice(said, colour.out)):
            print(notice)
        return code
    shown: list[str] = []
    at = 0
    while at < len(lines):
        line = SPAN.sub("", lines[at])
        count = 1 if line.startswith(ONE_LINE_NOTICES) else next(
            (size for head, size in HOOK_NOTICES.items() if line.startswith(head)), 0)
        if count and at + count < len(lines) and SPAN.sub("", lines[at + count]).startswith("  next: "):
            count += 1
        shown.extend(lines[at:at + count])
        at += max(count, 1)
    told = left_notices(said, colour.out)
    if told:
        shown = [line for line in shown if not SPAN.sub("", line).startswith(ANCHOR_NOTICE)]
        told += [*([anchor_notice(positions, colour.out)] if positions else []), LEFT_COMMITTED]
    if shown or told or said.get("unread"):
        print("\n".join([*shown, *told, *unread_notice(said, colour.out)]))
    return code


def _left_apart(payload: dict[str, Any], unread: dict[str, Any] | None) -> tuple[dict[str, Any], dict[str, Any]]:
    """What `check`'s answer says of the commits a `git reset` left, which `left_notices` prints after the rest, and the
    answer without it. `unread`, what the hook itself could not read of them; not said where the check read no Citation,
    whose refusal says why."""
    said = payload.get("rewritten", {})
    alike = said.get("alike", [])
    kept = {**said, "alike": [item for item in alike if item["squash"]]}
    apart = {**said, "alike": [item for item in alike if not item["squash"]]}
    if unread is not None and "unread" not in said and "C4" in payload.get("arms_run", ()):
        apart["unread"] = unread
    return apart, {**payload, "rewritten": kept}


LEFT_COMMITTED = ("tessr: the commit is not stopped, and no later check repeats this: settle it before your next commit or "
                  "rebase, which can move the addresses above")
"""What ends the commit hook's notices of the lines written again after a `git reset` (ADR-6.2)."""


def left_notices(said: dict[str, Any], paint: _Paint) -> list[str]:
    """What the commit hook says of each line this commit writes again after a `git reset`, that cites another section
    here (ADR-6.2), each with its own choice, then of the lines alike that no commit left matches."""
    return [f"tessr: {paint.notice('rewrite')}: {item['location']}: {item['address']} cited {literal(item['meaning'])} in "
           f"{item['was'][:12]}, which you left, and cites {literal(item['now'])} in this commit\n"
           + paint.next(item["next"], "  ") for item in said.get("left", ())] + alike_notices(said, paint)


def unread_notice(said: dict[str, Any], paint: _Paint) -> list[str]:
    """What the commit hook says where the commits a `git reset` left could not be read (ADR-6.2): why, and the command
    that asks."""
    unread = said.get("unread")
    if unread is None:
        return []
    was = "<the commit you left>" if unread["was"] is None else unread["was"][:12]
    return [f"tessr: {paint.notice('rewrite')}: what a git reset may have moved is not checked: {unread['cause']}\n"
            + paint.next(f"if you reset this branch: tessr check --was {was}", "  ")]


POST_MERGE_REFUSED = "tessr: CI will refuse this merge commit; undo or repair it before you push"
POST_MERGE_NEXT = "undo the merge: git reset --keep ORIG_HEAD; or repair the finding and commit the repair"
"""What the `post-merge` hook prints after the findings of a merge commit CI will refuse (ADR-26.2.18). `--keep`, since `--merge`
deletes a new file that was staged for something else."""


def _post_merge(reached: Callable[[], Client], git: Git, colour: _Colour) -> int:
    """`tessr system post-merge` (ADR-26.2.18), the hook git runs after a merge, which cannot undo it: when `HEAD` is a
    merge commit whose first parent is `ORIG_HEAD`, `tessr check --tree HEAD`, every parent read, which is what CI
    judges; on a finding, its whole output, then `POST_MERGE_REFUSED` and `POST_MERGE_NEXT`. A merge holding no
    finding, and a fast-forward, which makes no merge commit, print nothing. Git ignores the exit code, which is
    `check`'s. The request is the one `tessr check --tree HEAD` sends, so the verdict is that command's. A squash, for
    which git runs this hook too, is `_squash_staged`'s."""
    from .rewrite_hook import holds_squash

    if holds_squash(git):
        return _squash_staged(reached, git, colour)
    read = git.run("rev-parse", "HEAD^1", "HEAD^2", "ORIG_HEAD")
    parents = read.text.split() if read.returncode == 0 else []
    if len(parents) != 3 or parents[0] != parents[2]:
        return EXIT_OK
    captured, payload = io.StringIO(), {}
    with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
        try:
            _, payload = reached().request("POST", "/v1/check", {"tree": "HEAD", "changed": False, "fetched": False,
                                                                  "first": True, "index_file": None, **LAZY_FETCH,
                                                                  **VERDICT_FILES})
            code = _print(payload, "check", False, colour)
        except TesseraError as exc:
            print(colour.errors(str(exc)), file=sys.stderr)
            code = exc.exit_code
    if code == EXIT_OK:
        _notice_unread(payload, colour)
        return code
    print(captured.getvalue().rstrip("\n"))
    print(POST_MERGE_REFUSED)
    print(colour.out.next(POST_MERGE_NEXT))
    return code


SQUASH_STAGED = ("tessr: the squash is staged: settle this before you reset, stash or switch branch, since git then "
                 "forgets the squash and no later check repeats this")
"""What ends the `post-merge` hook's findings of a squash (ADR-26.2.18)."""


def _squash_staged(reached: Callable[[], Client], git: Git, colour: _Colour) -> int:
    """What a squash moved, said by the `post-merge` hook as soon as git staged it (ADR-26.2.18), while `SQUASH_MSG` names
    the old commits: the findings the staged tree gets when it is told them and not without them, the notices beside
    them, then `SQUASH_STAGED`. A squash that stopped on a conflict has no whole tree to judge, which is said, and so is
    one of too many separate works."""
    from .rewrite_hook import brings_text, judged_tips, visiting

    def waiting(git: Git) -> tuple[list[str], list[str], int]:
        squash = squash_waiting(git)
        listed = [] if squash is None else squash.tips
        return listed, judged_tips(git, listed), 0 if squash is None else squash.works

    listed, tips, works = visiting(git, waiting)
    if works:
        print(many_works_notice(works, colour.out))
        return EXIT_OK
    if git.check("ls-files", "--unmerged", "-z").stdout:
        if tips or visiting(git, lambda git: brings_text(git, listed)):
            print(f"tessr: {colour.out.notice('squash')}: this squash stopped on a conflict: what it moved is not checked yet\n"
                  + colour.out.next("resolve it and stage it, then: tessr check --tree staged", "  "))
        return EXIT_OK
    if not tips:
        return EXIT_OK
    answer, code = _judged_rewrite(reached, tips, "squash", colour, "tessr: what this squash moved is not checked: once the "
                                   "above is settled, run: tessr check --tree staged --was {}")
    if answer is not None:
        said = shown_answer(answer.get("rewritten", {}))
        for notice in rewrite_notices(said, colour.out, said.get("positions", [])):
            print(notice)
        if answer["errors"]:
            print(SQUASH_STAGED)
    return code


def _judged_rewrite(reached: Callable[[], Client], tips: list[str], word: str, colour: _Colour, unchecked: str
                    ) -> tuple[dict[str, Any] | None, int]:
    """The answer of `/v1/rewritten` on the old tips `tips`, its findings printed, and the hook's exit code. Where
    nothing could be judged, or no engine be reached, its refusal and, per old tip, `unchecked`, the line that names the
    command which asks again; the answer is then None."""
    try:
        _, answer = reached().request("POST", "/v1/rewritten", {"was": tips, "rewrite": word, **LAZY_FETCH})
        errors, code = answer["error"] if "error" in answer else answer["errors"], answer["exit"]
        judged = answer.get("judged") is True
    except (TesseraError, Uninstalled) as caught:
        exc = caught if isinstance(caught, TesseraError) else uninstalled(caught)
        answer, judged, errors, code = {}, False, exc.to_json(), exc.exit_code
    if errors:
        print(colour.errors(rendered(errors, CHECK_SUGGESTS)))
    _notice_unread(answer, colour)
    if judged:
        return answer, code
    for tip in tips:
        print(unchecked.format(tip[:12]))
    return None, code


def anchor_notice(positions: list[str], paint: _Paint) -> str:
    """What is said once of the items that hold their Address by their place in a list, of those a hook's finding names
    or lines alike cite (ADR-6.2, ADR-26.2.18): the Anchor that would keep the citations on them."""
    first, others = positions[0], len(positions) - 1
    said = f"{first} and {others} more are positions in lists" if others else f"{first} is a position in a list"
    return (f"tessr: {paint.notice('anchor')}: {said}, so an item inserted above moves "
            f"{'them' if others else 'it'}: an Anchor, written {{#<name>}} before the item's text, keeps its citations "
            "on it")


def _post_rewrite(reached: Callable[[], Client], git: Git, colour: _Colour, word: str) -> int:
    """`tessr system post-rewrite <word>` (ADR-26.2.18), the hook git runs once a rebase or an amend is made: the
    findings `HEAD` gets when it is told the old tips and not without them (`/v1/rewritten`), the notices beside them,
    then one line that says whether a later check repeats them. It asks the engine nothing where git alone shows that no
    Citation moved, and prints nothing where nothing is found; where the engine cannot judge, or cannot be reached, its
    refusal and, per old tip, the command that asks again. Git shows the output and ignores the exit code."""
    from .rewrite_hook import judged_tips, old_tips, visiting

    tips = visiting(git, lambda git: judged_tips(git, old_tips(git, word, _given())))
    if not tips:
        return EXIT_OK
    answer, code = _judged_rewrite(reached, tips, word, colour, f"tessr: the {word} is made, and what it moved is not "
                                   "checked: once the above is settled, run: tessr check --was {}")
    if answer is None:
        return code
    said = shown_answer(answer.get("rewritten", {}))
    for notice in rewrite_notices(said, colour.out, said.get("positions", [])):
        print(notice)
    if answer["errors"]:
        print(f"tessr: the {word} is made, and no later check repeats this: settle it before you push" if answer["once"]
              else f"tessr: the {word} is made: settle this before you push")
    return code


def _given() -> bytes:
    """The standard input of a hook, read to its end; one that is closed, or not open for reading, gives nothing."""
    if sys.stdin is None:
        return b""
    try:
        return sys.stdin.buffer.read()
    except OSError:
        return b""


def _stdin_text(command: str, refused: str, next_action: str) -> str:
    """The standard input, read to its end as UTF-8; undecodable bytes are `E-CLI-USAGE`, `refused` its message."""
    try:
        return sys.stdin.buffer.read().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise fail("E-CLI-USAGE", command, refused, "UTF-8 text on standard input",
                   f"an undecodable byte at offset {exc.start}", next_action) from None


ASKING = ("ledger reset", "ledger purge", "ledger restore", "setup clear", "kb export", "init", "setup agents",
          "setup declare", "setup detect", "setup converge", "draft stop")
"""The commands that may ask a person at a terminal: `_run` loads `doorlog` for them before any request, since Python
drops an interrupt raised while it imports."""


def _typed_line(shown: str, question: str) -> str:
    """The line typed in answer to `question`, asked below `shown`, its line ending dropped (ADR-13); an interrupt from
    the first byte shown ends the command (`doorlog.Answers`), nothing sent."""
    from .doorlog import Answers

    with Answers() as typed:
        sys.stdout.write(shown)
        return typed.line(question).rstrip("\r\n")


def _reset_body(args: argparse.Namespace, plan: bool, confirm: str | None, digest: str | None) -> dict[str, Any]:
    return {"registry": args.registry, "plan": plan, "include": args.include, "floor": args.floor,
            "unknown": args.unknown, "confirm": confirm, "digest": digest}


def _prompted_reset(client: Client, args: argparse.Namespace, colour: _Colour) -> int:
    """The interactive confirmation: the plan computed now, then one typed line, sent with that
    plan's digest; the engine judges the line and the digest."""
    _, payload = client.request("POST", "/v1/reset", _reset_body(args, True, None, None))
    if "error" in payload:
        return _print(payload, "ledger reset", False, colour)
    shown = _human("ledger reset", payload, colour.out)
    typed = _typed_line(f"{shown}\n",
                        colour.out.span(RED, f"type the registry's key ({args.registry}) to apply this reset: "))
    _, payload = client.request("POST", "/v1/reset", _reset_body(args, False, typed, payload["digest"]))
    return _print(payload, "ledger reset", False, colour)


def _asked_init(client: Client, args: argparse.Namespace, colour: _Colour) -> int:
    """`tessr init` on a terminal (ADR-26.2.23): each question the engine asks, its default in brackets, answered on a
    line, Enter for the default; a refused answer's reason on its own line, then the question again. The answers so
    far go with each request, and the last one writes the draft, or runs the chain over a draft already there, which
    asks nothing. An end of input refuses `E-INIT-ASK`, naming the question it ended at, an interrupt ends with status 130; neither writes anything."""
    from .doorlog import Answers

    answers: list[str] = []
    body = {"preset": args.preset, "plan": False, "defaults": False, "asks": _asks_word(args, "init")}
    with Answers() as typed:
        while True:
            _, payload = client.request("POST", "/v1/init", {**body, "answers": answers})
            asked = shown_answer(payload.get("ask"))
            if "question" in payload:
                return _started(client, "/v1/init", {**body, "answers": answers}, payload, "init", args, colour)
            if asked is None:
                return _print(payload, "init", False, colour, args.verbose)
            del answers[asked["answered"]:]
            if asked["refused"] is not None:
                print(f"refused: {asked['refused']}")
            elif asked.get("before") is not None:
                print(asked["before"])
            line = typed.line(f"{asked['prompt']} ")
            if line == "":
                print()
                refusal = init_ask_refusal(args.preset, _question(asked["prompt"]))
                print(colour.errors(str(refusal)), file=sys.stderr)
                return refusal.exit_code
            _after_answer(asked)
            answers.append(line.rstrip("\r\n"))


STARTS = ("init", "setup converge", "draft stop")
"""The commands that ask a terminal before they start a missing Ledger (ADR-2.2)."""


def _asks_word(args: argparse.Namespace, command: str) -> bool:
    """Whether `command` may ask for the word that starts a Ledger (ADR-2.2): one of `STARTS` that writes, with standard
    input and standard error on a terminal, since the question is printed on the second; never where the answer is read by
    a program (`--json`) or every default is taken (`--defaults`)."""
    return (command in STARTS and not (args.json or args.plan or getattr(args, "defaults", False))
            and is_terminal(sys.stdin) and is_terminal(sys.stderr))


def _started(client: Client, path: str, body: dict[str, Any], payload: dict[str, Any], command: str,
             args: argparse.Namespace, colour: _Colour) -> int:
    """`payload`, the answer to `body` where it holds a `question`, asked on standard error (ADR-2.2) after the steps
    `init` made before it: `y` alone sends the request again with what the question speaks for, the `ledgers` to start as
    `answered`, those to put back as `returned`; any other answer, and the end of the input, send it with nobody to ask
    and the words given so far, which is refused, or by `init` goes on without them. A Ledger declared since is asked of
    apart. An interrupt ends with status 130."""
    from .doorlog import Answers

    unshown = done = payload.get("steps", [])
    typed, said = Answers(sys.stderr), {"answered": [], "returned": []}
    while "question" in payload:
        with typed:
            for step in unshown:
                print(_init_step(step, False, colour, args.verbose))
            sys.stdout.flush()
            unshown = []
            for shown in payload.get("history", ()):
                print(visible(shown), file=sys.stderr)
            line = typed.line(f"{visible(payload['question'])} ")
        if line == "":
            print(file=sys.stderr)
        if line.strip().lower() == "y":
            said["answered"] += payload.get("ledgers", [])
            said["returned"] += payload.get("returned", [])
            _, payload = client.request("POST", path, {**body, **said})
        else:
            _, payload = client.request("POST", path, {**body, **said, "asks": False})
    if "steps" in payload:
        return _init_printed(shown_answer(payload), colour, args.verbose, printed=len(done))
    return _print(payload, command, False, colour, getattr(args, "verbose", False))


def _purge_body(args: argparse.Namespace, plan: bool, confirm: str | None, digest: str | None) -> dict[str, Any]:
    return {"plan": plan, "registry": args.registry, "confirm": confirm, "digest": digest}


def _restore_body(args: argparse.Namespace, plan: bool, confirm: str | None, digest: str | None) -> dict[str, Any]:
    """`ledger restore`'s request (ADR-34.2.3): what it names, one entry by its id or one name, `--now` beside `--plan`
    refused as two answers to one question."""
    if args.plan and args.now:
        raise fail("E-CLI-USAGE", "--now", "--plan writes nothing and --now writes the ledger at once",
                   "--plan or --now", "both", "plan it first: tessr ledger restore "
                   + (operand(args.id) if args.id is not None else f"--name {quoted(args.name)}") + " --plan")
    if not args.now and (args.confirm is not None or args.digest is not None):
        raise fail("E-CLI-USAGE", "--confirm" if args.confirm is not None else "--digest",
                   "--confirm and --digest confirm a restore written to the ledger at once, with --now",
                   "--now beside --confirm and --digest", "no --now", "restore it at once: tessr ledger restore "
                   + (operand(args.id) if args.id is not None else f"--name {quoted(args.name)}")
                   + f" --now --confirm {operand(args.confirm) if args.confirm else '<registry>'} --digest {operand(args.digest) if args.digest else '<digest>'}")
    return {"id": args.id, "name": args.name, "plan": plan, "confirm": confirm, "digest": digest,
            **({"now": True} if args.now and not plan else {})}


def _prompted_restore(client: Client, args: argparse.Namespace, colour: _Colour) -> int:
    """The interactive confirmation (ADR-34.2.3), as a reset's: the plan computed now, then the
    registry's key typed, sent with that plan's digest; the engine judges both."""
    _, payload = client.request("POST", "/v1/restore", _restore_body(args, True, None, None))
    if "error" in payload:
        return _print(payload, "ledger restore", False, colour)
    shown = _human("ledger restore", {**payload, "next": []}, colour.out)
    typed = _typed_line(f"{shown}\n",
                        colour.out.span(RED, f"type the registry's key ({visible(payload['registry'])}) to apply this restore: "))
    _, payload = client.request("POST", "/v1/restore", _restore_body(args, False, typed, payload["digest"]))
    return _print(payload, "ledger restore", False, colour)


def _agents_body(args: argparse.Namespace, plan: bool, worktree: Path, edit: list[str] = (),
                 leave: list[str] = ()) -> dict[str, Any]:
    """`setup agents`'s request: `plan`, and the answers, those of the command line, each path made relative to the
    repository root, then `edit` and `leave`, given at a terminal (ADR-26.2.24.4)."""
    return {"agents": True, "plan": plan,
            "edit": [*(_path_from_cwd(path, worktree) for path in args.edit), *edit],
            "leave": [*(_path_from_cwd(path, worktree) for path in args.leave), *leave]}


def _asked_agents(client: Client, args: argparse.Namespace, colour: _Colour) -> int:
    """`tessr setup agents` on a terminal (ADR-26.2.24.4): its plan read first; for each file it would edit that the
    command line did not answer, in the order it prints its files, the lines it would add as a unified diff, then
    `Add this to <path>? [Y/n]`, Enter for yes, an answer that is no yes or no refused with its reason and the question
    asked again; then the run with every answer. An end of input refuses `E-AGENTS-ASK`, an interrupt ends with status
    130; neither writes anything."""
    from .doorlog import Answers

    _, payload = client.request("POST", "/v1/init", _agents_body(args, True, client.worktree))
    if "error" in payload:
        return _print(payload, "setup agents", False, colour)
    given = {*args.edit, *args.leave}
    edit: list[str] = []
    leave: list[str] = []
    with Answers() as typed:
        for question in payload["questions"]:
            shown = shown_answer(question)
            if question["path"] in given:
                continue
            print(shown["diff"], end="")
            while True:
                line = typed.line(f"{shown['prompt']} ")
                if line == "":
                    print()
                    refusal = agents_ask_refusal(question["path"], ended=True)
                    print(colour.errors(str(refusal)), file=sys.stderr)
                    return refusal.exit_code
                answer = line.strip() or "y"
                why = yes_no(answer)
                if why is None:
                    break
                print(f"refused: {why}")
            (edit if answered_yes(answer) else leave).append(question["path"])
    _, payload = client.request("POST", "/v1/init", _agents_body(args, False, client.worktree, edit, leave))
    code = _print(payload, "setup agents", False, colour)
    _notice_hook("setup agents", args, payload, client.worktree, colour)
    return code


def _declare_body(args: argparse.Namespace, worktree: Path, answers: list[str] | None,
                  ended: str | None = None) -> dict[str, Any]:
    """`setup declare`'s request: the folder relative to the repository root, the options as given, a terminal's
    answers so far, None with no terminal (ADR-26.2.25.4), and `ended`, the question its input ended at."""
    return {"path": _path_from_cwd(args.path, worktree), "key": args.key, "prefix": args.prefix, "title": args.title,
            "plan": args.plan, "debt": args.debt, "fix": args.fix, "history": args.history, "exclude": args.exclude,
            "record": [_path_from_cwd(path, worktree) for path in args.record], "reused": args.reused, "candidates": args.candidates, "answers": answers, **({"ended": ended} if ended is not None else {}), **({"global": True, "column": args.column} if args.declares_global else {})}


def _detect_body(args: argparse.Namespace, answers: list[str] | None, ended: str | None = None) -> dict[str, Any]:
    """`setup detect`'s request, with a terminal's `answers` so far and `ended`, as `_declare_body`'s."""
    return {"registries": args.registries, "plan": args.plan, **({"shape": True} if args.shape else {}),
            **({"answers": answers} if answers is not None else {}), **({"ended": ended} if ended is not None else {})}


def _asked_setup(client: Client, args: argparse.Namespace, colour: _Colour, command: str, path: str,
                 body: Callable[[list[str] | None, str | None], dict[str, Any]]) -> int:
    """`tessr setup declare` or `tessr setup detect` on a terminal (ADR-26.2.21, ADR-26.2.25.3): each question of the
    engine, as `init` asks it, the growth lines and the debt line printed once before the first folder's; an end of input
    refuses `E-DECLARE-ASK`, an interrupt ends with status 130; neither writes anything."""
    from .doorlog import Answers

    answers: list[str] = []
    with Answers() as typed:
        while True:
            _, payload = client.request("POST", path, body(answers, None))
            asked = shown_answer(payload.get("ask"))
            if asked is None:
                return _print(payload, command, False, colour, args.verbose)
            del answers[asked["answered"]:]
            if asked["refused"] is not None:
                print(f"refused: {asked['refused']}")
            elif asked.get("before") is not None:
                print(asked["before"])
            line = typed.line(f"{asked['prompt']} ")
            if line == "":
                print()
                _, payload = client.request("POST", path, body(None, _question(asked["prompt"])))
                return _print(payload, command, False, colour, args.verbose)
            _after_answer(asked)
            answers.append(line.rstrip("\r\n"))


def _after_answer(asked: dict[str, Any]) -> None:
    """The lines a question of `init` or `setup declare` prints once it is answered the first time, whatever the
    answer (ADR-26.2.24.7): each file of its debt unit that stays an unregistered candidate. A question asked again
    after a refused answer printed them already."""
    if asked["refused"] is None:
        for line in asked.get("after", ()):
            print(line)


def _question(prompt: str) -> str:
    """What a question of `init` asks, as `E-INIT-ASK` names it at an end of input (ADR-26.2.24.2): its prompt without
    its indent and without the default in brackets that ends its first line; the lines below it, the files a question
    of a number two files state lists (ADR-26.2.21), are left out."""
    asked = prompt.split("\n", 1)[0].strip()
    return asked[:asked.rindex(" [")] if asked.endswith("]") and " [" in asked else asked


def _prompted_purge(client: Client, args: argparse.Namespace, colour: _Colour) -> int:
    """The interactive confirmation: the plan computed now, then the typed name; the engine
    judges it and the digest."""
    _, payload = client.request("POST", "/v1/purge", _purge_body(args, True, None, None))
    if "error" in payload:
        return _print(payload, "ledger purge", False, colour)
    shown = "\n".join([_human("ledger purge", payload, colour.out), *floor_notices(shown_answer(payload), colour.out)])
    typed = _typed_line(f"{shown}\n",
                        colour.out.span(RED, f"type the registry's key ({args.registry}) to apply this purge: "))
    _, payload = client.request("POST", "/v1/purge", _purge_body(args, False, typed, payload["digest"]))
    return _print(payload, "ledger purge", False, colour)


def _purge_mistaken(payload: dict[str, Any], paint: _Paint) -> str:
    """The way back from a purge made by mistake, which its plan and its landing both print (ADR-34.2.6)."""
    return from_top(f"if this purge was a mistake: declare {payload['registry']} again and land it; then, in a clone that "
                    f"holds this Ledger: {payload['undo']}", paint.top)


def _purge_text(payload: dict[str, Any], paint: _Paint) -> str:
    """The plan, or the landed purge, the way back from a purge made by mistake (ADR-34.2.6), then
    its `next:`, the route that restarts its numbers, last."""
    name = payload["registry"]
    if not payload["plan"]:
        lines = [f"purge {name}: landed", *(f"deleted {ref}" for ref in payload["deleted"])]
        lines += [f"floor {item['prefix']} at {item['counter']}: {visible(item['ref'])} at {item['commit']}"
                  for item in payload["floors"]]
        if payload.get("undo") is not None:
            lines.append(_purge_mistaken(payload, paint))
        if payload["next"] is not None:
            lines.append(paint.next(payload["next"]))
        return "\n".join(lines)
    where = f"remote {payload['remote']}" if payload["mode"] == "remote" else "local mode"
    lines = [f"purge {name} ({where})", f"reads {payload['read']} on the default branch"]
    item, raised = payload["ledger"], payload["raises"]
    if item is not None:
        lines.append(f"delete {visible(item['ref'])} at {item['head']} (counter {item['counter']})")
    else:
        lines.append(f"no ledger held: raise the floor to this clone's mark, {raised['head']} at counter "
                     f"{raised['counter']}")
    lines += [f"delete {visible(item['ref'])} at {item['commit']} (counter {item['counter']})" for item in payload["resets"]]
    if payload["granted"] is False:
        lines.append("no number granted: no floor written")
    for item in payload["floors"]:
        held = f"child of {item['parent']} (at {item['was']})" if item["parent"] else "created"
        lines.append(f"floor {item['prefix']} at {item['counter']}: {visible(item['ref'])}, {held}")
    lines.append(f"forgets {quantity(len(payload['forgotten']), 'row', 'rows')}"
                 + (":" if payload["forgotten"] else ""))
    lines += [f"  {item['id']}\t{item['state']}\t{item['locator']}" for item in payload["forgotten"]]
    if payload.get("undo") is not None:
        lines.append(_purge_mistaken(payload, paint))
    lines.append(f"digest {payload['digest']}")
    return "\n".join(lines)


def _restore_text(payload: dict[str, Any], paint: _Paint) -> str:
    """A restore's plan in ADR-34.2.3's order, or the restore it landed: what it returns and the state it gives, the
    act it undoes, the successors it removes, what returns with it, each name's citations in the working tree with
    what each was, what stands, the digest, the configuration and the confirmed command."""
    what = (f'"{payload["name"]}" of {payload["id"]}' if payload["name"] is not None else payload["id"])
    if not payload["plan"]:
        returned = ", ".join(f'"{name}"' for name in payload["names"])
        with_it = [item for item in ([payload["id"]] if payload["entry"] and payload["name"] is not None else [])
                   + ([returned] if returned and payload["name"] is None else [])]
        return "\n".join([f"restored {what}: active, ledger {payload['ledger'][:CONFIGURATION_HEX]}"]
                         + [f"returned with it: {item}" for item in with_it])
    entry, names = payload["entry"], payload["names"]
    was = names[0]["state"] if payload["name"] is not None else entry["state"]
    lines = [f"restore {what}: {was} -> active"]
    act = payload["undoes"]
    if act is not None:
        recorded = ", ".join(item for item in (act["ledger"][:CONFIGURATION_HEX], act["day"], act["signer"]) if item)
        lines.append(f"undoes: {act['headline']} ({recorded})")
    removes = payload["removes"]
    if removes["successor"] is not None:
        lines.append(f"removes the successor of {payload['id']}: {removes['successor']}")
    if removes["name_successor"] is not None:
        lines.append(f'removes the successor of "{payload["name"]}": "{removes["name_successor"]}"')
    returns = ([payload["id"]] if payload["name"] is not None and entry is not None
               else [f'"{item["name"]}"' for item in names] if payload["name"] is None else [])
    lines.append(f"returns with it: {', '.join(returns) if returns else 'nothing'}")
    for item in names:
        lines.append(f'"{item["name"]}" makes {quantity(item["citations"], "citation", "citations")} in '
                     f'{quantity(item["files"], "file", "files")}')
        for line in item["lines"]:
            before = line["was"]
            lines += [f"  {line['path']}:{line['line']}:{line['column']}: {line['text']}",
                      "    was " + ("plain words" if before is None else f'"{before["name"]}" retired'
                                    if before["name"] == item["name"] else
                                    f'"{before["name"]}" ({before["address"]})')]
    for successor in (removes["successor"], removes["name_successor"]):
        if successor is not None:
            shown = successor if successor == removes["successor"] else f'"{successor}"'
            lines.append(f"stands: citations rewritten to {shown} stay as written")
    if "drafted" not in payload:
        lines.append(f"digest {payload['digest']}")
    if "configuration" in payload:
        lines.append(f"configuration: {_configured(payload)}")
    return "\n".join([*lines, *_drafted_lines(payload), *(paint.next(command) for command in payload["next"])])


HORIZON_HEX = 12
FURTHER = "to move it further: tessr setup horizon <commit>"


def _newest_horizon(payload: dict[str, Any]) -> list[str]:
    """A first draft's horizon line (ADR-6.2): the newest `[horizon] start` ever declared, which it wrote."""
    start = payload.get("horizon")
    return [] if start is None else [f"horizon: {start[:HORIZON_HEX]}, the newest ever declared on "
                                     f"{payload['default_branch']}"]


def _further(payload: dict[str, Any]) -> list[str]:
    """What a first draft that wrote a horizon prints before its `next:` (ADR-6.2): how to move it further."""
    return [] if payload.get("horizon") is None else [FURTHER]


def _prompted_clear(client: Client, args: argparse.Namespace, colour: _Colour) -> int:
    """The interactive confirmation (ADR-13): the plan computed now, then the project's name typed, sent with that
    plan's digest; the engine judges both."""
    _, payload = client.request("POST", "/v1/clear", {"plan": True})
    if "error" in payload or "refusal" in payload or payload["nothing"]:
        return _print(payload, "setup clear", False, colour)
    shown = _human("setup clear", payload, colour.out)
    typed = _typed_line(f"{shown}\n",
                        colour.out.span(RED, f"type the project's name ({visible(payload['project'])}) to apply this clear: "))
    _, payload = client.request("POST", "/v1/clear", {"plan": False, "confirm": typed, "digest": payload["digest"]})
    return _cleared(client, payload, False, colour)


def _cleared(client: Client, payload: dict[str, Any], as_json: bool, colour: _Colour) -> int:
    """A clear's answer printed, after the clone's last part once it applied (ADR-13): the engine stopped, then
    `$GIT_DIR/tessera/`, which the engine held while it ran, deleted. The clear has landed by then, so where that folder
    cannot be deleted the answer, each Ledger's way back in it, is printed all the same, its `runtime` null, and a notice
    on standard error names the folder; the exit stays the clear's."""
    kept = None
    if "error" not in payload and not payload["plan"] and payload["runtime"] is not None:
        from ..foundation.runtime import remove_tree, said

        folder = payload["runtime"]
        try:
            client.request("POST", "/v1/shutdown", None, start=False)
            remove_tree(Path(folder))
        except (OSError, TesseraError) as refusal:
            why = said(refusal) if isinstance(refusal, OSError) else refusal.diagnostics[0].message
            kept = (f"tessr: {colour.err.notice('clear')}: {visible(folder)} could not be deleted: {why}\n"
                    f"{colour.err.next('once this account can delete it, delete what is left: tessr setup clear --plan', '  ')}")
            payload = {**payload, "runtime": None}
    code = _print(payload, "setup clear", as_json, colour)
    if kept is not None:
        sys.stdout.flush()
        print(kept, file=sys.stderr)
    return code


def _declared_again(payload: dict[str, Any]) -> list[str]:
    """The way back of each Ledger a clear deletes, which its plan and its landing both print (ADR-34.2.6); where its
    key holds a character that is not printable, which no Registry's key does, that no command does."""
    return [f"if {payload['branch']} declares {visible(item['registry'])} again: "
            + (item["command"] if plain(item["command"]) else "no command names this key as printed")
            for item in payload.get("returns", ())]


def _clear_text(payload: dict[str, Any], paint: _Paint) -> str:
    """The clear's plan in ADR-13's order, its digest, then each ref the first run leaves waiting for the second
    (ADR-13.2); or the applied clear, its way back, the move that frees the numbers the second run recorded, and its
    `next:`."""
    if payload["nothing"]:
        return payload.get("until") or "nothing to clear"
    if not payload["plan"]:
        lines = ["clear: staged" if payload["phase"] == "tree" else "clear: landed"]
        lines += [f"deleted {visible(ref)}" for ref in payload["deleted"]]
        if payload["witness"] is not None:
            lines.append(f"{payload['witness']['ref']} at {payload['witness']['commit']}")
        lines += [f"deleted {visible(ref)}" for ref in payload["refs"]]
        lines += [f"deleted {path} (staged)" for path in payload["files"]]
        lines += [f"removed the block of {path}" for path in payload["blocks"]]
        lines += [f"deleted {path}" for path in payload["whole"]]
        lines += [f"deleted {path}" for path in payload["hooks"]]
        lines += [f"removed remote.{item['remote']}.fetch {item['value']}" for item in payload["fetch"]]
        if payload["runtime"] is not None:
            lines.append("deleted the runtime state once the engine stopped")
        lines += _declared_again(payload)
        if payload.get("undo") is not None:
            where = "" if payload["phase"] == "tree" else f", on an up-to-date {branch_in_next(payload['branch'])} with nothing uncommitted"
            lines.append(from_top(f"if this clear was a mistake{where}: {payload['undo']}", paint.top))
        lines += [f"no command puts back {visible(ref)}: none names it as printed" for ref in payload["deleted"]
                  if not plain(ref)]
        if payload.get("free") is not None:
            lines.append(payload["free"])
        return "\n".join([*lines, *([paint.next(payload["next"])] if payload["next"] is not None else [])])
    where = {"remote": f"remote {payload['remote']}", "local": "local mode"}.get(payload["mode"], "no configuration")
    lines = [f"clear {payload['project']} ({where})"]
    if payload["read"] is not None:
        lines.append(f"reads {payload['read']} on the default branch {payload['branch']}")
    lines += [f"delete {path}" for path in payload["files"]]
    for item in payload["blocks"]:
        if item["whole"]:
            lines.append(f"delete {item['path']}, which holds only the block {item['by']} wrote")
        else:
            lines.append(f"remove lines {item['first']} to {item['last']} of {item['path']}, the block {item['by']} wrote")
    lines += [f"delete {path}, which tessr setup agents wrote" for path in payload["whole"]]
    lines += [f"delete {path}, which tessr setup hooks wrote" for path in payload["hooks"]]
    lines += [f"remove remote.{item['remote']}.fetch {item['value']}, which tessr setup hooks wrote"
              for item in payload["fetch"]]
    if payload["runtime"] is not None:
        lines.append(f"delete {payload['runtime']}, once the engine stops")
    lines += [f"delete {visible(item['ref'])} at {item['head']}" for item in payload["refs"]]
    on = f" on {payload['remote']}" if payload["mode"] == "remote" else ""
    lines += [f"delete {visible(item['ref'])} at {item['head']}{on}" for item in payload["remote_refs"]]
    witness = payload["witness"]
    if witness is not None:
        made = f"advance {witness['ref']} from {witness['parent']}" if witness["parent"] else f"create {witness['ref']}"
        start = f"recording the horizon {witness['start']}" if witness["start"] else "recording no horizon"
        counted = witness.get("counters") or []
        if counted:
            start += (f" and the counter{'s' if len(counted) > 1 else ''} "
                      + ", ".join(f"{item['prefix']} {item['counter']}" for item in counted))
        lines.append(f"{made}{on} to {witness['commit']}, {start}")
    lines += [(f"the name \"{item['name']}\" of " if "name" in item else "") + f"{item['id']} {item['state']}, "
              f"{item['after']}" for item in payload["not_rebuilt"]]
    for item in payload["kept"]:
        lines.append(f"keep {item['path']}:{item['line']}: {item['text']}" if "line" in item
                     else f"keep {item['path']}: {item['why']}")
    lines += _declared_again(payload)
    lines.append(f"digest {payload['digest']}")
    after = f"after {payload['branch']} declares no registry: delete"
    lines += [f"{after} {visible(item['ref'])} at {item['head']}{on}" for item in payload.get("waiting", ())]
    return "\n".join(lines)


def _reset_step(item: dict[str, Any]) -> str:
    """One step a released document needs (UGD-18 item 7): a rename, a new row key, or a citing line."""
    if "rename" in item:
        return f"step: {item['rename']}"
    if "rekey" in item:
        return (f"step: {item['path']}:{item['line']}: change the row's key so it states no released number, then adopt "
                "the row under its new key")
    return f"step: {item['path']}:{item['line']}: rewrite {item['cites']} or remove it"


def _reset_parent(item: dict[str, Any]) -> str:
    """A reset plan's line of one parent (UGD-18): its commit, counter and source; for a parent that is no ledger
    commit, the commits its rows are read from instead, or that it gives none (ADR-34.2.5)."""
    if item.get("ledger", True):
        return f"parent {item['commit']} counter {item['counter']} ({item['source']})"
    read = (f"rows read from {', '.join(item['rows_from'])}" if item["rows_from"]
            else "no row: no ledger commit among its ancestors")
    return f"parent {item['commit']} not a ledger commit ({item['source']}): {read}"


def _joined_lines(payload: dict[str, Any]) -> list[str]:
    """What a reset of the Global registry's plan adds (ADR-34.2.4): each Entry's move to another number, each Entry
    two histories minted, each name granted twice and what it becomes, each name kept with neither of two successors,
    each Entry retired for its names, and each name a branch tip declares that no history binds; none for any other
    Registry."""
    if "moved" not in payload:
        return []
    unbound = {item["name"] for item in payload["unbound"]}
    return [*(f'{item["from"]} -> {item["to"]} "{item["name"]}"' for item in payload["moved"]),
            *(f"merged {entry}" for entry in payload["merged"]),
            *(f'"{name}" granted twice: {"unbound" if name in unbound else "released"}' for name in payload["twice"]),
            *(f'"{item["name"]}" two successors, none kept: ' + ", ".join(f'"{name}"' for name in item["successors"])
              for item in payload["successors"]),
            *(f"left with no name: {entry}" for entry in payload["nameless"]),
            *(f'"{name}" declared, bound by no history' for name in payload["declared"])]


def _reset_text(payload: dict[str, Any], paint: _Paint) -> str:
    """The plan in UGD-18's order, its `next:` lines aside, which `_human` prints last (ADR-26.2.24.7), or the landed
    reset."""
    if not payload["plan"]:
        lines = [f"reset {payload['registry']}: epoch {payload['epoch']} landed at {payload['ledger']}, counter "
                 f"{payload['counter']}", *(f"moved {visible(ref)}" for ref in payload["refs"])]
        lines.extend(f"released {item}" for item in payload["released"])
        return "\n".join(lines + [paint.next(command) for command in payload["next"]])
    where = f"remote {payload['remote']}" if payload["mode"] == "remote" else "local mode"
    lines = [f"reset {payload['registry']} ({where}): epoch {payload['epoch']}"]
    lines += [_reset_parent(item) for item in payload["parents"]]
    if not payload["parents"]:
        lines.append("parent none: no ledger history is known")
    lines.append("witnesses:")
    lines += [f"  {item['witness']} {item['name']}: " + ("none" if item["value"] is None
                                                       else f"{item['value']} ({item['source']})")
              for item in payload["witnesses"]]
    lines.append(f"floor {payload['floor']} (set by {payload['floor_set_by']})")
    if payload.get("counter", payload["floor"]) != payload["floor"]:
        lines.append(f"counter {payload['counter']}: the numbers the join gives above the floor")
    lines.append(f"kept {len(payload['kept'])}" + (": " + ", ".join(payload["kept"]) if payload["kept"] else ""))
    lines += [f"kept {item['id']}: its path holds {item['number']} ({item['path']})"
              for item in payload.get("kept_by_path", ())]
    lines += [f"kept {item['id']}: two histories gave it to {item['path']}, as " + " and as ".join(map(literal, item["titles"]))
              for item in payload.get("kept_twice", ())]
    lines.append(f"retired {len(payload['retired'])}" + (": " + ", ".join(payload["retired"]) if payload["retired"] else ""))
    if payload["removed"]:
        lines.append(f"removed, unchanged: {', '.join(payload['removed'])}")
    lines += _joined_lines(payload)
    lines.append(f"released {len(payload['released'])}" + (":" if payload["released"] else ""))
    lines += [f"  {item['id']}\t{item['path'] or 'no document'}\t{item['reason']}" for item in payload["released"]]
    if payload["already_released"]:
        lines.append(f"already released, unchanged: {', '.join(payload['already_released'])}")
    lines.append(f"citations of released ids on the default branch: {len(payload['citations'])}")
    lines += [f"  {item['path']}:{item['line']}:{item['column']}\t{item['address']}" for item in payload["citations"]]
    if "unseen" in payload:
        lines += [f"not listed: any entry given after {payload['last']}, the last number this reset knows; one whose "
                  "document states no number loses it",
                  f"citations on the default branch of numbers with no row: {len(payload['unseen'])}"]
        lines += [f"  {item['path']}:{item['line']}:{item['column']}\t{item['address']}" for item in payload["unseen"]]
    if payload["empty"]:
        lines.append("nothing to reset: applying this plan is refused")
    lines += [_reset_step(item) for item in payload["steps"]]
    lines.append(f"digest {payload['digest']}")
    return "\n".join(lines)


def _path_from_cwd(path: str, worktree: Path) -> str:
    """A command-line path, relative to the current directory, as git names it, relative to the repository root
    (`_as_listed`); a path on another drive than the repository's (Windows) is a usage error."""
    from ..foundation.listedname import from_top
    try:
        relative = from_top(worktree, path)
    except ValueError:
        raise fail("E-CLI-USAGE", path, "the path is on another drive than the repository",
                   f"a path inside {worktree.as_posix()}", path, "name a path inside the repository's working tree") from None
    return _as_listed(PurePosixPath(*Path(relative).parts).as_posix(), worktree) if relative != "." else ""


def _as_listed(path: str, worktree: Path) -> str:
    """`path`, a file, a folder or a row's Locator typed from the repository root, its file under the name git lists."""
    from ..foundation.listedname import listed_name
    file, mark, row = (path, "", "") if os.path.lexists(worktree / path) else path.partition("#")
    return listed_name(Git(worktree), file) + mark + row


def _configured(payload: dict[str, Any]) -> str:
    """The configuration a plan or a judgement read (UGD-7.1), as its line names it after `configuration: `, ending
    with the keys read from the judged tree as tightenings (ADR-8.2): `; tightened by the working tree: <key>, …`, the
    tree named as a reader says it (ADR-26.2.24.5), `the staged tree` for the staged tree. Then,
    on an outcome-only change, the tree whose outcome lists judged it (AC-141): `; outcome lists: <tree> (only the
    lists differ from the default branch)`."""
    configuration = payload["configuration"]
    line = _source_line(payload, configuration)
    if configuration.get("tightened"):
        tree = TREE_WORDS.get(configuration["tree"], f"the {configuration['tree']} tree")
        line += f"; tightened by {tree}: {', '.join(configuration['tightened'])}"
    if payload.get("outcome_lists") is not None:
        line += f"; outcome lists: {payload['outcome_lists']} (only the lists differ from the default branch)"
    return line


TREE_WORDS = {"worktree": "the working tree", "staged": "the staged tree"}
"""A judged tree's kind, as a sentence names it."""


def _source_line(payload: dict[str, Any], configuration: dict[str, Any]) -> str:
    """The configuration line's source (UGD-7.1): the working tree for `detect`, the judged tree's own configuration
    with its kind of change, or the default branch's commit with what else the verb read."""
    if configuration["source"] == "worktree":
        declared = configuration.get("declared_from")
        return "working tree (detect proposes against it)" + (
            f"; declared set from default branch at {declared[:CONFIGURATION_HEX]}" if declared is not None else "")
    if configuration["source"] == "tree":
        if "next" in configuration:
            return (f"{configuration['tree']} (this clone holds no default branch; to read the default branch's: "
                    f"{configuration['next']})")
        if "relocates" in configuration:
            return f"{configuration['tree']} (relocates {', '.join(configuration['relocates'])})"
        if "reforms" in configuration:
            return f"{configuration['tree']} (reforms {', '.join(configuration['reforms'])})"
        if "declares" in configuration:
            parts = "; ".join(f"{verb} {', '.join(configuration[verb])}"
                              for verb in ("declares", "redeclares", "edits", "removes") if configuration[verb])
            return f"{configuration['tree']} ({parts})"
        return (f"{configuration['tree']} (default branch at schema {configuration['default_schema']}, this tool "
                f"reads schema {configuration['tool_schema']})")
    line = f"default branch at {configuration['commit'][:CONFIGURATION_HEX]}"
    if configuration.get("target") == "worktree":
        line += ", target working tree"
    if configuration.get("registry_from") == "worktree":
        line += f", {', '.join(configuration.get('registries', [payload.get('registry')]))} as the working tree " \
            "declares it"
    return line + _differs(configuration)


def _in_flight(payload: dict[str, Any]) -> bool:
    """Whether a verb that prints its configuration line only when it matters read the default branch's configuration
    while the working tree's differs from it (ADR-32.2.11): `setup validate` of the default branch, and a `sync` that
    fetched nothing, then print the line `_differs` ends, so a configuration edit's delay is said where it is met."""
    configuration = payload.get("configuration")
    return configuration is not None and configuration["source"] == "default" and \
        REGISTRIES_FILE in configuration["worktree_differs"]


def _differs(configuration: dict[str, Any]) -> str:
    """What the configuration line adds when the working tree's files differ from the default branch's
    (ADR-32.2.11): `; your working tree's .tessera/registries.toml differs, and takes effect once it lands on <default
    branch>`, since the verb read the default branch's; `; your working tree differs (<paths>)` for any other file
    that differs (the ignore list); nothing when none does."""
    differs = configuration["worktree_differs"]
    others = [path for path in differs if path != REGISTRIES_FILE]
    said = (f"; your working tree's {REGISTRIES_FILE} differs, and takes effect once it lands on "
            f"{configuration['branch']}" if REGISTRIES_FILE in differs else "")
    return said + (f"; your working tree differs ({', '.join(others)})" if others else "")


LOCAL_FETCH = "local mode: this clone's ledgers are its own, nothing to fetch"
"""What `tessr system fetch` prints in Local mode."""


def _ref_move(before: str | None, after: str | None) -> str:
    """How one ref moved in a `tessr system fetch`: `<old12>..<new12>`, `unchanged`, `new` (held after, not before),
    `pruned` (held before, not after), or `absent` for a declared Ledger held neither before nor after."""
    if before == after:
        return "unchanged" if before is not None else "absent"
    if before is None:
        return "new"
    if after is None:
        return "pruned"
    return f"{before[:CONFIGURATION_HEX]}..{after[:CONFIGURATION_HEX]}"


def scope_fetched(item: dict[str, Any], paint: _Paint) -> str:
    """The line of a foreign scope `tessr system fetch` or `tessr sync` fetched (ADR-33.2.3): `fetched`; or, for a tip
    it kept out for its schema, the tip it kept and why, never `fetched`, then what brings a verdict, on the line
    below."""
    unread = item["unread"]
    if unread is None:
        return f"scope {item['scope']}: fetched"
    kept = f" kept at {item['kept'][:CONFIGURATION_HEX]}:" if item["kept"] is not None else ""
    return (f"scope {item['scope']}:{kept} its configuration at {unread['tip'][:CONFIGURATION_HEX]} is schema "
            f"{unread['schema']}, which this build does not read\n{paint.next(unread['next'], '  ')}")


def scope_fetch_notice(item: dict[str, Any], paint: _Paint) -> str:
    """The notice of a foreign scope `tessr system fetch` or `tessr sync` could not fetch (ADR-33.2.3): git's first line
    of error, credentials removed, then the fetch to run again once the scope answers."""
    return (f"tessr: {paint.notice('scope')}: {item['scope']}: fetching failed ({item['error']})\n"
            f"{paint.next(FETCH_NEXT, '  ')}")


def scope_notices(payload: dict[str, Any], paint: _Paint) -> list[str]:
    """The scope notices of `check`, and of a `resolve` or a `brief` of a foreign Address (ADR-33.2.3, ADR-33.2.4): one
    per foreign scope cited whose Citations are unverified, counting them and saying why, never fetched, its fetch
    failed, its configuration unreadable at its tip, or at a schema this build does not read at every tip fetched; one
    per scope cited whose last fetch failed while a store judged it, at its last coordinate; and one per scope whose
    last fetch kept a tip of another schema out, judged at its last readable tip. A failure the lazy fetch does not
    retry yet adds when it will. Each with the fetch as its `next:`, or, for a tip of a schema this build does not read,
    what brings a verdict; but the lazy fetch that took longer than a check waits, whose one line says to run it."""
    out = []
    for scope, item in sorted(payload.get("scopes", {}).items()):
        if item["failed"] == wire.SCOPE_TOO_LONG:
            out.append(f"tessr: {paint.notice('scope')}: {scope}: {wire.SCOPE_TOO_LONG}: run {FETCH_NEXT}")
            continue
        unverified = sum(1 for cited in item["citations"] if cited["verdict"] == "unverified")
        failed = f"fetching failed ({item['failed']})" if item["failed"] is not None else None
        unread = (f"its configuration at {item['unread']['tip'][:CONFIGURATION_HEX]} is schema "
                  f"{item['unread']['schema']}, which this build does not read" if item["unread"] is not None else None)
        counted = f"{quantity(unverified, 'citation', 'citations')} unverified"
        following = FETCH_NEXT if failed is not None or unread is None else item["unread"]["next"]
        if unverified and failed is None and unread is not None and item["tip"] is None:
            head = f"{scope}: {unread}; {counted}"
        elif unverified:
            head = f"{scope}: {counted}: {failed or item['problem'] or 'not fetched'}"
        elif failed is not None:
            head = f"{scope}: {failed}; judged at its last fetch, {item['tip'][:CONFIGURATION_HEX]}"
        elif unread is not None:
            head = f"{scope}: {unread}; judged at its last readable fetch, {item['tip'][:CONFIGURATION_HEX]}"
        else:
            continue
        if failed is not None and item["retry"] is not None:
            head += f"; not fetched again until {item['retry']}"
        out.append(f"tessr: {paint.notice('scope')}: {head}\n{paint.next(following, '  ')}")
    return out


def scope_lines(payload: dict[str, Any]) -> list[str]:
    """The stamp's line for each foreign scope `check` cited (ADR-33.2.4): `scope <scope> at <tip, 12 hex>, ledgers
    <digest>`, or `scope <scope> not fetched`."""
    return [f"scope {scope} at {item['tip'][:CONFIGURATION_HEX]}, ledgers {item['ledgers']}" if item["tip"] is not None
            else f"scope {scope} not fetched" for scope, item in sorted(payload.get("scopes", {}).items())]


def _fetch_text(payload: dict[str, Any], paint: _Paint) -> str:
    """`tessr system fetch`'s lines: the plan's command; under `--rebuild-marks`, each mark written and what
    was lost first (ADR-34.2.7); in Local mode, that there is nothing to fetch; else the
    default branch's move, or that none was fetched where the clone holds no default branch (ADR-1.2), then one line per Registry, its Ledger's move, the keys padded to one column. A plan's read
    of the remote, which moves no ref (ADR-26.2.24.3), says `read from <remote> (not fetched)` in place of `fetched
    from <remote>`. The repair of the lines of Tessera's in git's fetch configuration (ADR-2.2) is printed first, its
    `would` forms under a plan (`wire.fetch_lines_text`)."""
    fetched = [scope_fetched(item, paint) for item in payload.get("scopes", ()) if item["fetched"]]
    rebuilt = [f"mark {item['registry']} at {item['ledger']} (counter {item['counter']})"
               for item in payload.get("marks", ())] + ([payload["lost"]] if "lost" in payload else [])
    if payload.get("mode") == "local":
        return "\n".join([*rebuilt, LOCAL_FETCH, *fetched])
    repaired = (wire.fetch_lines_text(payload["fetch"], "command" in payload or bool(payload.get("read")), every=False)
                if "fetch" in payload else [])
    if "command" in payload:
        return "\n".join([*repaired, payload["command"]])
    branch = payload["default_branch"]
    how = f"read from {payload['remote']} (not fetched)" if payload.get("read") else f"fetched from {payload['remote']}"
    moved = (f"default branch {branch['branch']} {_ref_move(branch['before'], branch['after'])}" if branch is not None
             else "no default branch held, the ledgers alone")
    lines = [*rebuilt, *repaired, f"{how}: {moved}"]
    width = max((len(visible(item["registry"])) for item in payload["ledgers"]), default=0) + 2
    lines += [f"  {visible(item['registry']):<{width}}ledger {_ref_move(item['before'], item['after'])}"
              for item in payload["ledgers"]]
    return "\n".join([*lines, *fetched])


def _human(command: str, payload: dict[str, Any], paint: _Paint, verbose: bool = False, debt: str | None = None) -> str:
    """`payload`, the answer to `command`, as text; `verbose`, a stamped command's stamp in full (ADR-26.2.20);
    `debt`, how `check`'s `debt:` line reads (`_check_summary`). What it holds from outside is `visible`."""
    payload = shown_answer(payload)
    text = _text(command, payload, paint, verbose, debt)
    if command == "resolve" and not verbose:
        scoped = f"\n{payload['scope_stamp']}" if "scope_stamp" in payload else ""
        return f"{text}\n{stamp_line(None, payload, _ledgers_part(payload))}{scoped}"
    if command in CONFIGURED and "configuration" in payload:
        text = f"{text}\nconfiguration: {_configured(payload)}"
    if command == "setup detect" and payload.get("next") is not None:
        text = f"{text}\n{paint.next(payload['next'])}"
    if payload.get("plan") and payload.get("drafting"):
        text = f"{text}\n{wire.DRAFTED_MINT_PLAN if command == 'mint' else wire.DRAFTED_PLAN}"
    if command == "adopt" and "apply" in payload:
        text = f"{text}\n{paint.next(payload['apply'])}"
    if command == "ledger reset" and payload.get("plan"):
        text = "\n".join([text, *(paint.next(line) for line in payload["next"])])
    if command == "resolve":
        text = f"{text}\n{_ledger_line(payload)}"
    if command in ("resolve", "brief") and "scope_stamp" in payload:
        text = f"{text}\n{payload['scope_stamp']}"
    return text


def _ledger_line(payload: dict[str, Any]) -> str:
    """The last line of the stamp of `brief`, `resolve` and `status <registry>` in full (ADR-26.2.8): the digest of the ledger heads the answer read,
    then the clause of a run that fetched them."""
    return f"ledgers: {payload['ledger_digest']}" + (f" ({LEDGERS_FETCHED[payload['fetched']].strip()})"
                                                      if payload.get("fetched") else "")


def stamp_line(coordinate: dict[str, Any] | None, payload: dict[str, Any], ledgers: str) -> str:
    """The stamp in one line (ADR-26.2.20): `stamp: <tree> · <configuration> · <ledgers>`; the tree part of
    `coordinate`, absent for None (`resolve` prints none), the configuration part absent when the run stopped before
    choosing one; `ledgers`, the ledgers part as the command's answer gives it."""
    parts = [_tree_part(coordinate)] if coordinate is not None else []
    if "configuration" in payload:
        parts.append(_configuration_part(payload))
    return "stamp: " + " · ".join([*parts, ledgers])


def _tree_part(coordinate: dict[str, Any]) -> str:
    """The stamp line's tree (ADR-26.2.20): `commit <12 hex>`, or the tree and the first 12 hex digits of `HEAD`, the
    count and digest of the paths that differ when one does, then the file `check --propose` judged, or the old tip
    `--was` named."""
    if coordinate["tree"] == "commit":
        return coordinate_text(coordinate) if coordinate["commit"] is None \
            else f"commit {coordinate['commit'][:CONFIGURATION_HEX]}{wire.was_text(coordinate)}"
    text = f"{coordinate['tree']} {coordinate['head'][:CONFIGURATION_HEX]}"
    if coordinate["differ"]:
        text += f", {quantity(coordinate['differ'], 'path differs', 'paths differ')} ({coordinate['digest']})"
    proposed = coordinate.get("proposed")
    return text + (f", proposed {proposed['path']} {proposed['blob'][:CONFIGURATION_HEX]}" if proposed else "") \
        + wire.was_text(coordinate)


def _configuration_part(payload: dict[str, Any]) -> str:
    """The stamp line's configuration (ADR-26.2.20): the default branch's commit, and whether the working tree's
    configuration differs from it; or the judged tree's own, as its `configuration:` line writes it. A tightening and
    the list-only ignore list are named under `--verbose` alone."""
    configuration = payload["configuration"]
    if configuration["source"] != "default":
        return _source_line(payload, configuration)
    lands = (f", and takes effect once it lands on {configuration.get('branch')}"
             if REGISTRIES_FILE in configuration["worktree_differs"] else "")
    differs = f" (your working tree differs{lands})" if configuration["worktree_differs"] else ""
    return f"default branch {configuration['commit'][:CONFIGURATION_HEX]}{differs}"


def _ledgers_part(payload: dict[str, Any]) -> str:
    """The stamp line's ledgers (ADR-26.2.20) of `brief`, `resolve` and `status <registry>`: the digest the engine
    answered, then the clause of a run that fetched."""
    return f"ledgers {payload['ledger_digest']}" + STAMP_FETCHED.get(payload.get("fetched"), "")


def _check_ledgers_part(payload: dict[str, Any]) -> str:
    """The stamp line's ledgers of `check` (ADR-26.2.20): the digest of the heads its answer carries, as the engine
    computes `brief`'s, then the clause of its freshness; `ledgers none read` when it read none."""
    if not payload["ledgers"]:
        return "ledgers none read"
    return f"ledgers {ledger_digest(payload['ledgers'])}" + STAMP_FETCHED.get(payload["fetched"], "")


def _form_text(form: dict[str, Any]) -> str:
    return form["form"] if form["form"] != "label" else f'{form["on"]} {form["shape"]} "{form["syntax"]}"'


def _name_lines(entry: dict[str, Any]) -> list[str]:
    """The lines under a global entry (ADR-34.2.8): one per name of it that is not active, `  "<name>" · <state>`, then
    ` · succeeded by "<name>"` when its successor is recorded; none for any other entry."""
    return [f'  "{item["name"]}"' + _name_state(item) for item in entry.get("names", ())]


def _registry_text(payload: dict[str, Any], verbose: bool, paint: _Paint) -> str:
    """`tessr status <registry>` (ADR-26.2.4, AC-286): the Registry's line, then each of its numbers, then the stamp
    of the one answer they were read in, as one line, or under `verbose` in full: its coordinate, its configuration
    and the digest of its Ledger heads (ADR-26.2.20). A clone that never fetched the ledgers says so: the counter
    unknown, no count and no number, and the refresh as its last line (ADR-26.2.4). An absent Ledger is read as its
    projection, and the counter says so; one the projection leaves undecided has no counter, no count and no number
    (ADR-26.2.4 as amended on 2026-12-08)."""
    item = payload["kind"]
    counts = item["counts"]
    head = (f'{item["registry"]} {item["prefix"]} "{item["title"]}" · {item["lifetime"]} · {item["storage"]} '
            f'{item["path"]} · counter ')
    forms = " · forms: " + ", ".join(_form_text(form) for form in item["forms"])
    if item.get("fetched") is False:
        lines = [f"{head}unknown (ledgers not fetched){forms}"]
    elif item["counter"] is None:
        why = (": its numbers here only count the rows" if _names_missing(payload)
               else "; its initialisation does not decide everything")
        lines = [f"{head}none (no ledger{why}){forms}"]
    else:
        counter = f'{item["counter"]} ({PROJECTED})' if item.get("projected") else item["counter"]
        lines = [f'{head}{counter} · {counts["active"]} active, {counts["retired"]} retired, '
                 f'{counts["released"]} released, {counts["removed"]} removed{forms}']
        for entry in payload["entries"]:
            titled = f'{entry["address"]} "{entry["title"]}"' if entry["title"] is not None else entry["address"]
            lines.append(f'{titled} · {entry["state"]} · {entry["path"]}:{entry["line"]}' if entry["path"] is not None
                         else f'{titled} · {entry["state"]}')
            lines += _name_lines(entry)
        if not payload["entries"]:
            lines.append(f"no allocated number in registry {payload['registry']}")
    if not verbose:
        lines.append(stamp_line(payload["coordinate"], payload, _ledgers_part(payload)))
    else:
        lines += [_stamp(payload["coordinate"]), f"configuration: {_configured(payload)}",
                  _ledger_line(payload)]
    if payload.get("next") is not None:
        lines.append(paint.next(payload["next"]))
    return "\n".join(lines)


AGE_NEXT = "close it (remove its entry), or move what it holds to a durable registry"


def _age_notice_lines(notice: dict[str, Any], paint: _Paint) -> list[str]:
    """An age notice of `tessr status`: advisory, no error code, never on standard error. Its head names
    no commit: the configuration line does; `--json` carries it."""
    title = " " + literal(notice["title"]) if notice["title"] is not None else ""
    return [f'{paint.notice("age")}: {notice["address"]}{title}: granted {notice["granted"]}, '
            f'{quantity(notice["age_days"], "day", "days")} before the default branch ({notice["commit_date"]}); '
            f'limit {quantity(notice["max_age"], "day", "days")}',
            paint.next(AGE_NEXT, "  ")]


def _links_notice_lines(notice: dict[str, Any], paint: _Paint) -> list[str]:
    """A links notice of `tessr status` (UGD-7.1): advisory, no error code, never on standard error. Its head names
    neither the Registry's path nor the commit: the registries table and the configuration line do; `--json` carries
    both."""
    remove = f'remove check_links = false from [registries.{notice["registry"]}]'
    if not notice["refused"]:
        return [f'{paint.notice("links")}: {notice["registry"]}: no unjudged link would be refused',
                paint.next(f"{remove}: every link it holds lands", "  ")]
    return [f'{paint.notice("links")}: {notice["registry"]}: '
            f'{quantity(notice["refused"], "unjudged link", "unjudged links")} would be refused',
            paint.next(f"list them: tessr status --json; fix each, then {remove}", "  ")]


def _shape_notice_lines(notice: dict[str, Any], paint: _Paint) -> list[str]:
    """A shape notice of `tessr status`: advisory, no error code, never on standard error. Its head names
    neither the Registry's path, the baseline nor the commit; `--json` carries them. A count of 0 is left out."""
    entries, citations = notice["refused"]["entries"], notice["refused"]["citations"]
    settle = f'set enforce = "all" in [registries.{notice["registry"]}.shape]'
    if not entries and not citations:
        return [f'{paint.notice("shape")}: {notice["registry"]}: no grandfathered entry or citation would be refused',
                paint.next(f"{settle}: every entry fits", "  ")]
    (count, one, many), *rest = [item for item in ((entries, "entry", "entries"), (citations, "citation", "citations"))
                                 if item[0]]
    counted = quantity(count, f"grandfathered {one}", f"grandfathered {many}") + "".join(
        f" and {quantity(*item)}" for item in rest)
    return [f'{paint.notice("shape")}: {notice["registry"]}: {counted} would be refused',
            paint.next(f"list them: tessr status --json; fix each, then {settle}", "  ")]


def _detected_lines(report: dict[str, Any], paint: _Paint, verbose: bool = False) -> list[str]:
    """`detect`'s coverage of one registry (UGD-2): its file-name template, its files' outcomes, counted unless
    `verbose` (`_coverage`), its exclude patterns, the evidence lines of what the tree's evidence sets
    and the `held:` lines of what it does not (ADR-26.2.26), its document form and, when it was read, its entry
    shape; a file registry's shape alone, and nothing when no shape was read (ADR-26.2.24.12)."""
    shaped = _shape_lines(report["shape"]) if "shape" in report else []
    if report["kind"] == "file":
        return [f"{report['registry']}: a file registry, its declared rows read for a shape alone", *shaped] \
            if "shape" in report else []
    change = "unchanged" if report["template"] == report["declared"] else f"declared {report['declared']}"
    lines = [f"{report['registry']}: file_name {report['template']} ({change})", *_coverage(report["files"], verbose),
             *_naming_lines(report)]
    plain = report.get("not_numbered", ())
    if plain:
        one = len(plain) == 1
        named = report.get("candidates_next")
        lines.append(f"  hint: {quantity(len(plain), 'file', 'files')} of {report['path']} {'is' if one else 'are'} "
                     f"not numbered; if {'it is not a record' if one else 'they are not records'}"
                     + (f": {named}" if named is not None else ', declare candidates = "named"'))
    if "named_since" in report:
        lines.append(f"  candidates: named, since {report['named_since']} holds a numbering of its own")
    folders = report.get("entry_folders", ())
    if folders:
        lines.append(f'  candidates "named": every file the template does not name lies in an entry\'s own folder '
                     f"({folders[0]}/{' …' if len(folders) > 1 else ''})")
    unnamed = report.get("not_candidates", ())
    if unnamed:
        first = unnamed[0] if report["path"] == "." else unnamed[0][len(report["path"]) + 1:]
        lines.append(f"  not candidates: {quantity(len(unnamed), 'file', 'files')} the template does not name "
                     f"({first}{' …' if len(unnamed) > 1 else ''})")
    if report["exclude"]:
        lines.append("  exclude " + ", ".join(report["exclude"]))
    lines += [f"  {item['line']}" for item in (*report.get("evidence", ()), *report.get("held", ()))]
    for rule in report["rules"]:
        rest = (f"{rule['unmatched']} unmatched" if rule["unlabelled"] is None
                else f"{rule['unlabelled']} unlabelled, kept by the default form")
        lines.append(f"  document {rule['on']} {rule['shape']} \"{rule['syntax']}\": {rule['matched']} matched, {rest}")
    held = report["held_rule"]
    if held is not None:
        lines.append(f"  document {held['on']} {held['shape']} \"{held['syntax']}\": {held['matched']} matched, "
                     f"not proposed: {held['reason']}")
    if report["document"] is None:
        lines.append("  document form: the default (no document table)")
    if report["dropped"]:
        lines.append(f"  {quantity(report['dropped'], 'node', 'nodes')} addressable today would have no "
                     "address under the proposal")
    if report["form_next"] is not None:
        lines.append(paint.next(report["form_next"], "  "))
    return [*lines, *shaped]


def _shape_lines(shape: dict[str, Any] | None) -> list[str]:
    """`detect`'s coverage of an entry shape: the observed maxima, in lines, in bytes and in sections, the sections
    with no agreed place, the entries a proposal refuses, or each rule of a declared shape with the entries it
    refuses."""
    if shape is None:
        return ["  shape: no entry to read"]
    count = shape["entries"]
    lines = [f"  shape: {quantity(count, 'entry', 'entries')}, "
             f"the longest {quantity(shape['longest'], 'line', 'lines')}"]
    most = shape["most"]
    lines.append(f"  shape: the largest entry {quantity(most['bytes'], 'byte', 'bytes')}, the largest own text "
                 f"of a heading {quantity(most['own_text_bytes'], 'byte', 'bytes')}, the most direct child sections "
                 f"{most['sections']}")
    lines += [f"  shape: section {item['section']}, the longest {quantity(item['longest'], 'line', 'lines')}"
              for item in shape["sections"]]
    lines += [f"  shape: section {item['section']} has no agreed place: {', '.join(item['entries'])} disagree"
              for item in shape["unordered"]]
    if shape["rules"] is not None:
        lines += [f"  shape rule {item['rule']}: refuses {', '.join(item['refused']) or 'no entry'}"
                  for item in shape["rules"]]
    elif shape["not_proposed"] is not None:
        lines.append(f"  shape: not proposed: {shape['not_proposed']}")
    elif shape["proposed"] is None:
        lines.append("  shape: no field and no section is held by two entries, so none is proposed")
    lines += [f"  shape: enforce = \"new\" proposed, it refuses {item['entry']}: {item['code']} at line {item['line']}: "
              f"{item['message']}" for item in shape["refused"]]
    return lines


def name_notice_lines(notice: dict[str, Any], paint: _Paint) -> list[str]:
    """A name notice (ADR-5.2), of `tessr status`, and of `check` and the hook after `tessr: `: a file of a `"named"`
    storage whose name starts with a number its template does not name, and the rename that makes it a record, then
    the adoption's plan there; advisory, never a finding."""
    return [f'{paint.notice("name")}: ' + NAME_NOTICE.format(path=notice["path"], template=notice["template"],
                                                             held=name_holder(notice["holder"])),
            paint.next(notice["next"], "  ")]


def title_notice_lines(notice: dict[str, str], paint: _Paint) -> list[str]:
    """A title notice (ADR-5.2), of `check` and the hook after `tessr: `: an Entry that keeps its document under a title
    the branch changed. One line, and its `next:` where a squash or an amend would make `check` ask whose document it is;
    advisory, never a finding."""
    of = f", the title of {notice['of']}" if "of" in notice else ""
    was = f"was {literal(notice['was'])} on {notice['on']}" if "on" in notice else f"was given to {literal(notice['was'])}"
    then = ": once a squash or an amend of yours erases the first title, check asks whose document it is" \
        if "next" in notice else "; if this is another document, it needs a number of its own"
    return [f'{paint.notice("title")}: {notice["id"]} {was} and is {literal(notice["title"])} here{of}{then}',
            *([paint.next(notice["next"], "  ")] if "next" in notice else [])]


def _view_notice_lines(notice: dict[str, Any], paint: _Paint) -> list[str]:
    """A view notice of `tessr status`: advisory, no error code, never on standard error; its `next` is the
    engine's, printed unchanged. Its head names neither the Registry's path nor the commit; `--json` carries both."""
    return [f'{paint.notice("view")}: {notice["registry"]}: {notice["address"]} stands at the default branch, '
            f'{above_view(notice["counter"])} (still above after the fetch, it was never allocated: tessr adopt claims it)',
            paint.next(notice["next"], "  ")]


PROJECTED = "absent, judged as its initialisation"
"""What `status` says of a Registry whose Ledger is absent and read as its projection (ADR-26.2.4 as amended on
2026-12-08, ADR-8.2): its counter is the initial convergence's, which no Ledger holds yet."""


STATUS_COLUMNS = (("KEY", False), ("PREFIX", False), ("COUNTER", True), ("PENDING", True), ("EPOCH", True),
                  ("RESETS", False), ("PATH", False), ("TITLE", False))
"""The registries table of `tessr status`: each column's header and whether it is right-aligned."""
def _agents_notice_lines(notice: dict[str, Any], paint: _Paint) -> list[str]:
    """The agents notice of `tessr status` (ADR-26.2.21): advisory, no error code, never on standard error; the files
    `tessr setup agents` wrote that name another configuration than the working tree's, in the order it prints them,
    and its `next`, the engine's, printed unchanged."""
    return [f'{paint.notice("agents")}: {", ".join(notice["files"])} name another configuration',
            paint.next(notice["next"], "  ")]


STATUS_NOTICES = {"age": _age_notice_lines, "agents": _agents_notice_lines, "links": _links_notice_lines,
                  "name": name_notice_lines, "shape": _shape_notice_lines, "view": _view_notice_lines}


def _status_cells(reg: dict[str, Any]) -> dict[str, str]:
    """One row of the registries table, each cell by its column's header."""
    return {"KEY": reg["registry"], "PREFIX": reg["prefix"],
            "COUNTER": "unknown" if reg.get("fetched") is False else "-" if reg["counter"] is None
            else str(reg["counter"]),
            "PENDING": str(reg["provisional_pending"]), "EPOCH": str(reg["epoch"]),
            "RESETS": ", ".join(str(epoch) for epoch in reg["resets"]) or "-", "PATH": reg["path"],
            "TITLE": reg["title"]}


AGENTS_DRAFT = ('an agent that handles Tessera should draft: the block tells it to, and policy.draft = "all" on {branch} '
                "makes every branch draft")
"""What `tessr setup agents` tells its reader before its `next:` (ADR-34.2.11.8), `{branch}` the Default branch."""


DRAFTING_HELD = ("nothing here is shared before its owner validates the draft: tessr draft stop --plan, then tessr "
                 "draft stop --digest <digest>")
"""The line under `drafting: on` (ADR-34.2.11.7): where the validation is named, for the owner; no `next:`."""


def drafting_lines(drafting: dict[str, Any]) -> list[str]:
    """`tessr status`'s drafting line, after its configuration line (ADR-34.2.11.7), and while on, the line that names
    the validation, indented two spaces."""
    if not drafting["on"]:
        return ["drafting: off"]
    if drafting["by"] == "policy":
        return ["drafting: on (every branch, as policy.draft says)", f"  {DRAFTING_HELD}"]
    where = drafting["branch"] or "detached HEAD"
    state = ("" if drafting["committed"] and drafting["working_tree"] else ", not committed" if drafting["working_tree"]
             else ", the line deleted from the working tree and still committed")
    return [f"drafting: on ({where}){state}", f"  {DRAFTING_HELD}"]


KNOWLEDGE_MODE = "knowledge-base"
"""`tessr status`'s `mode` when the engine serves a knowledge folder (ADR-30.2.7)."""


def _part_line(part: dict[str, Any]) -> str:
    """One part of an imported knowledge base: its scope, its commit and the commit's date, its publisher, and
    whether its view withholds."""
    view = ", a view that withholds" if part["withholds"] else ""
    return f"{part['scope']}  commit {part['commit']}, committed {part['committed']}, from {part['publisher']}{view}"


def _knowledge_text(payload: dict[str, Any]) -> str:
    """`tessr status` over a knowledge folder: the mode, the folder, each part and each file the import refused, with
    its code."""
    lines = [f"mode: {KNOWLEDGE_MODE}", f"folder: {payload['folder']}", "parts:" if payload["parts"] else "parts: none"]
    lines += [f"  {part['file']}  {_part_line(part)}" for part in payload["parts"]]
    if payload["refused"]:
        lines += ["refused:", *(f"  {item['file']}  {item['code']}" for item in payload["refused"])]
    return "\n".join(lines)


def _status_text(payload: dict[str, Any], paint: _Paint) -> str:
    """`tessr status`: the mode, the configuration line, the registries table, the Global registry's row, the
    undeclared refs, then the notices. The table's columns are separated by two spaces and padded to their
    widest cell, header and both blocks included, widths counted in code points of the plain text; `PENDING`, `EPOCH`
    and `RESETS` stand only when a row needs one; `TITLE`, last, is never padded, so no line ends in a space. `paint`
    colours the header row bold after its indent and each row's key cyan (ADR-26.2.15)."""
    rows = [_status_cells(reg) for reg in payload["registries"]]
    needed = {"PENDING": any(reg["provisional_pending"] for reg in payload["registries"]),
              "EPOCH": any(reg["epoch"] for reg in payload["registries"]),
              "RESETS": any(reg["resets"] for reg in payload["registries"])}
    columns = [(name, right) for name, right in STATUS_COLUMNS if needed.get(name, True)]
    widths = {name: max(len(row[name]) for row in [{name: name for name, _ in columns}, *rows])
              for name, _ in columns}

    def line(cells: dict[str, str]) -> str:
        padded = [cells[name] if name == "TITLE" else cells[name].rjust(widths[name]) if right
                  else cells[name].ljust(widths[name]) for name, right in columns]
        return "  " + "  ".join(padded)

    declared = [paint.named(line(row), row["KEY"]) for reg, row in zip(payload["registries"], rows)
                if not reg.get("global")]
    named = [paint.named(line(row), row["KEY"]) for reg, row in zip(payload["registries"], rows) if reg.get("global")]
    header = line({name: name for name, _ in columns})
    lines = ["mode: " + (f"remote ({payload['remote']})" if payload["mode"] == "remote" else "local"),
             f"configuration: {_configured(payload)}", *drafting_lines(payload["drafting"])]
    lines += ["registries:", header[:2] + paint.span(BOLD, header[2:]), *declared]
    lines += [f"  {reg['registry']} {PROJECTED}" for reg in sorted(payload["registries"], key=lambda reg: reg["registry"])
              if reg.get("projected")]
    if named:
        lines += ["global registry:", *named]
    for ref in payload["undeclared"]:
        if not ref["is_ledger"]:
            lines.append(f"undeclared ref {visible(ref['ref'])}: not a Tessera ledger, left untouched")
        elif ref["status"] == "undeclared":
            lines.append(f"ledger {visible(ref['ref'])} at counter {ref['counter']}, no longer declared "
                         f"(prefixes {', '.join(ref['prefixes'])})")
        else:
            lines.append(f"undeclared ledger {visible(ref['ref'])} at counter {ref['counter']}")
        if ref["next"] is not None:
            lines.append(paint.next(ref["next"], "  "))
    declared_keys = {reg["registry"] for reg in payload["registries"]}
    for copy in payload.get("copies", ()):
        beyond = "" if copy["contained"] or not copy["of"] else (
            f" at counter {copy['counter']}, which {visible(wire.LEDGER_PREFIX + copy['of'])} does not contain")
        lines.append(f"{'' if copy['registry'] in declared_keys else 'undeclared '}ref {visible(copy['ref'])}: it holds the "
                     f"ledger of {visible(copy['of']) or 'no key'}{beyond}")
    if "debt" in payload:
        lines.append(status_debt_line(payload["debt"]))
    lines.extend(text for notice in payload["notices"] for text in STATUS_NOTICES[notice["kind"]](notice, paint))
    if "moves" in payload:
        lines.extend(moves_notice_lines(payload["moves"], paint))
    if payload.get("next") is not None:
        lines.append(paint.next(payload["next"]))
    return "\n".join(lines)


def status_debt_line(debt: dict[str, Any]) -> str:
    """`status`'s one debt line (ADR-26.2.25.6): the debt findings at the default branch's commit, the files listed,
    and how the findings moved since each file first became debt; with no count where no check can judge (as
    amended on 2026-12-08): the files listed alone when the default branch's commit is not judged, else for how many
    files the movement is unknown and why, never a partial sum."""
    files = quantity(debt["files"], "file", "files")
    if not debt["judged"]:
        return (f"debt: {files} listed, findings unknown (tessr check --tree default cannot judge the default "
                f"branch's commit)")
    if debt["since_adoption"] is None:
        causes = [(sum(1 for item in debt["by_file"] if item["unknown"] == cause), words) for cause, words in (
            (wire.DEBT_UNKNOWN_HISTORY, "beyond this clone's history"),
            (wire.DEBT_UNKNOWN_UNJUDGED, "whose adoption commit cannot be judged"))]
        causes = [(count, words) for count, words in causes if count]
        unknown = quantity(sum(count for count, _ in causes), "file", "files")
        why = f", {causes[0][1]}" if len(causes) == 1 else ": " + ", ".join(f"{count} {words}" for count, words in causes)
        moved = f"since adoption: unknown for {unknown}{why}"
    else:
        moved = f"{debt['since_adoption']:+d} since adoption"
    return f"debt: {quantity(debt['findings'], 'finding', 'findings')} in {files} ({moved})"


def _left_line(item: dict[str, Any]) -> str:
    """A line an adoption plan leaves citing a released id: adoption changes no file."""
    by = f"reset {item['epoch']}" if item["epoch"] is not None else "a reset"
    to = (f"rewrite it to {item['to']}" if item["to"] is not None
          else "rewrite it to the id its document is adopted under, or remove it")
    return f"would leave {item['path']}:{item['line']} citing {item['cites']}, released by {by}: {to}"


def _recorded_line(item: dict[str, Any]) -> str:
    """A number a plan's Ledger creation records removed (ADR-5.2): `would record <id>`, its path, then the commit that
    removed it and when, the fields separated by tabs."""
    return f"would record {item['id']}\t{item['path']}\t(removed by {item['commit'][:12]}, at ledger creation)"


def _skipped_line(plan: bool, item: dict[str, str]) -> str:
    """A run of numbers an adoption moves its Registry's counter past (ADR-5.2): `would skip`, or `skipped` once
    applied, its first id, `to` its last for several, then why the run matters, since the skip cannot be undone."""
    verb = "would skip" if plan else "skipped"
    if item["from"] == item["to"]:
        return f"{verb} {item['from']}: tessr mint never grants it; a file that states it is still adopted at it"
    return (f"{verb} {item['from']} to {item['to']}: tessr mint never grants them; a file that states one is still "
            "adopted at it")


def _skipped_lines(plan: bool, runs: list[dict[str, str]], verbose: bool) -> list[str]:
    """The numbers a convergence that creates a Ledger moves its counter past (ADR-26.2.24.12): one line for every
    range, `skipped <n> numbers of <PREFIX> in <r> ranges, <first range> …`, `would skip` in a plan; each range's own
    line (`_skipped_line`) under `verbose`, or when there is one range alone."""
    if verbose or len(runs) <= 1:
        return [_skipped_line(plan, item) for item in runs]
    prefix = runs[0]["from"].rsplit("-", 1)[0]
    count = sum(int(item["to"].rsplit("-", 1)[1]) - int(item["from"].rsplit("-", 1)[1]) + 1 for item in runs)
    first = runs[0]["from"] if runs[0]["from"] == runs[0]["to"] else f"{runs[0]['from']} to {runs[0]['to']}"
    return [f"{'would skip' if plan else 'skipped'} {count} numbers of {prefix} in {len(runs)} ranges, {first} …: "
            "tessr mint never grants them; a file that states one is still adopted at it"]


AT_WORDS = {"creation": "at ledger creation", "convergence": "at convergence"}
"""How `adopt` says an assignment its convergence wrote (ADR-8.2): the Ledger's creation, or the projection
of a Ledger that had granted no number."""


def _unread_said(payload: dict[str, Any], line: str) -> str:
    """What a drafted adoption adds to its `line` when the name of its file holds a number that nothing reads."""
    held = payload.get("holds", {}).get(line.split("\t")[-1])
    return f"\t(not numbered: the name holds {held})" if held is not None else ""


def _withheld_lines(withheld: Iterable[dict[str, Any]], paint: _Paint) -> list[str]:
    """What an adoption left aside: one line for each folder's files whose names hold a number that nothing reads, with the
    choice of their author, then one line for each other file, with its reason."""
    lines, unread = [], {}
    for item in withheld:
        if "holds" in item:
            unread.setdefault(item["folder"], []).append(item)
        else:
            lines.append(f"withheld\t{item['path']}\t({withheld_reason(item)})")
    said = []
    for folder, items in unread.items():
        said += [unread_line("withheld", folder, items[0]["template"], [(item["path"], item["holds"]) for item in items]),
                 paint.next(items[0]["next"], "  ")]
    return said + lines


def _adopted_line(plan: bool, row: dict[str, Any]) -> str:
    """One assignment of `adopt`: a plan's assignment stating a number above the ledger view is `may adopt`,
    in the view notice's words, since the plan cannot tell a number granted since from one written by hand. A dated
    name's assignment ends `(not numbered: a date)`, and one whose name holds a number that the declaration does not read `(not
    numbered: the name holds <n>)` (ADR-5.2)."""
    if "above_view" in row:
        return f"may adopt {row['id']}\t{row['path']}\t({above_view(row['above_view'])})"
    verb = "would adopt" if plan else "adopted"
    return (f"{verb} {row['id']}\t{row['path']}" + (f"\t({AT_WORDS[row['at']]})" if row.get("at") else "")
            + ("\t(not numbered: a date)" if row.get("dated") else "")
            + (f"\t(not numbered: the name holds {row['holds']})" if "holds" in row else ""))


def _text(command: str, payload: dict[str, Any], paint: _Paint, verbose: bool = False, debt: str | None = None) -> str:
    if command == "system hint":
        from .hint import note_text
        return note_text(payload)
    if command == "status" and payload.get("mode") == KNOWLEDGE_MODE:
        return _knowledge_text(payload)
    if command in PREVIEWING:
        _tell_texts(payload)
    if command == "kb import":
        return "\n".join([*(f"imported {_part_line(part)}" for part in payload["imported"]),
                          f"lasts: {payload['lasts']}", paint.next(payload["next"])])
    if command == "status":
        return _registry_text(payload, verbose, paint) if "entries" in payload else _status_text(payload, paint)
    if command == "setup validate":
        return "\n".join([f"valid ({payload['source']})",
                          *([f"configuration: {_configured(payload)}"] if _in_flight(payload) else [])])
    if command == "check":
        return _check_summary(payload, verbose, debt)
    if command == "brief":
        return brief_text(payload, paint, verbose)
    if command == "find":
        from .found import find_text
        return find_text(payload, paint.next, stamp_line(payload["coordinate"], payload, _ledgers_part(payload))
                         if "ledger_digest" in payload else None)  # several parts of a knowledge base share no stamp
    if command == "setup hooks":
        wrote = "would write" if payload.get("plan") else "wrote"
        return "\n".join([*(f"{wrote if hook['changed'] else 'unchanged'} {hook['path']}" for hook in payload["hooks"]),
                          *(foreign_hook_notice(path, paint, {item["path"]: item for item in payload.get("lost", ())},
                                                path in payload.get("crlf", ()),
                                                {item["path"]: item for item in payload.get("stops", ())})
                            for path in payload.get("foreign", ())),
                          *(wire.fetch_lines_text(payload["fetch"], bool(payload.get("plan")), every=True)
                            if "fetch" in payload else ()),
                          *([paint.next(payload["next"])] if payload.get("next") else [])])
    if command == "system fetch":
        return _fetch_text(payload, paint)
    if command == "setup converge":
        lines = _would_ask_lines(payload)
        for action in payload["actions"]:
            if action["action"] == "put-back-ledger":
                lines.append(_put_back_line(action, payload["plan"]))
                continue
            if action["action"] == "publish-floors":
                lines.append(_published_line(action, payload["plan"]))
                continue
            lines.append(f"{CONVERGED[action['action']][1 if payload['plan'] else 0]} {action['registry']}" +
                         (f" {action['path']}" if "path" in action else f" {action.get('ref', '')}") +
                         (f", counter {action['counter']} from {action['cleared']}" if "cleared" in action else ""))
            if "notice" in action:
                lines.append(f"tessr: {paint.notice('ledger')}: {action['notice']}")
            if action.get("adopted") and "names" not in action:
                lines.append(f"{'would adopt' if payload['plan'] else 'adopted'} {len(action['adopted'])} in "
                             f"{action['registry']}")
            if payload["plan"]:
                lines.extend(_creation_lines(action.get("names", ())))
        lines = lines or ["converged: no action"]
        lines.extend(_recorded_line(item) for item in payload.get("removed", ()))
        lines.extend(line for action in payload["actions"]
                     for line in _skipped_lines(payload["plan"], action.get("skipped", ()), verbose))
        if payload.get("next") is not None:
            lines.append(paint.next(payload["next"]))
        return "\n".join(lines)
    if command == "mint" and "names" in payload:
        lines = ([f"would bind into {payload['registry']}, row in {payload['path']}"] if payload["plan"]
                 else [f"{payload['id']}\t{payload['path']}\t(provisional)"] if payload.get("provisional")
                 else [f"{payload['id']}\t{payload['path']}"])
        return "\n".join(lines + _preview_lines(payload["names"], payload.get("plan", False)))
    if command == "mint" and payload.get("plan"):
        return "\n".join(line for entry in (payload, *payload.get("also", ()))
                         for line in (f"would mint {entry['id']}\t{entry['path']}", entry["bytes"].removesuffix("\n")))
    if command == "mint":
        return "\n".join(f"{entry['id']}\t{entry['path']}" + ("\t(provisional)" if entry["provisional"] else "")
                         for entry in (payload, *payload.get("also", ())))
    if command == "sync":
        fetched = [_fetch_text(payload["fetch"], paint)] if payload["fetch"] is not None else []
        fetched += [f"configuration: {_configured(payload)}"] if payload["fetch"] is not None or _in_flight(payload) \
            else []
        fetched += [scope_fetched(item, paint) for item in payload.get("scopes", ()) if item["fetched"]]
        return "\n".join([*fetched, _sync_plan_text(payload) if "grants" in payload else _synced_text(payload),
                          *([paint.next(payload["next"])] if payload.get("next") is not None else [])])
    if command == "setup agents" and payload.get("plan"):
        asked = {question["path"]: question for question in payload["questions"]}
        lines = []
        for item in payload["files"]:
            lines.append(f"{'would write' if item['changed'] else 'unchanged'} {item['path']}")
            if item["path"] in asked:
                lines += [asked[item["path"]]["diff"].removesuffix("\n"), asked[item["path"]]["prompt"]]
        return "\n".join(lines)
    if command == "setup agents":
        door = MCP_LINES[payload["mcp"]]
        return "\n".join([*(f"left {item['path']} unchanged" if item.get("left")
                            else f"{'wrote' if item['changed'] else 'unchanged'} {item['path']}"
                            for item in payload["files"]),
                          "load the Claude Code plugin for one session:", f"  {worded(_moved(payload['load']['session'], paint.top))}",
                          "or install it, to keep it:", *(f"  {worded(_moved(line, paint.top))}" for line in payload["load"]["install"]),
                          *([door.format(branch=payload["default_branch"])] if door else []),
                          AGENTS_DRAFT.format(branch=payload["default_branch"]),
                          *([paint.next(payload["next"])] if payload["next"] is not None else [])])
    if command == "init":
        if payload.get("nothing_declared"):
            return "\n".join(["nothing declared", paint.next(payload["next"])])
        if payload.get("plan"):
            return "\n".join([*([PLAN_QUESTIONS, *(f"  {question}" for question in payload["questions"])]
                                 if payload["questions"] else []),
                               *(_undeclared_line(proposal, True) for proposal in payload["proposals"]
                                 if not proposal["declared"]),
                               *(_off_template_line(proposal) for proposal in payload["proposals"]
                                 if proposal.get("off_template")),
                               *(_strict_line(proposal, True) for proposal in payload["proposals"]
                                 if proposal.get("cite_policy") == "strict"),
                               *(line for proposal in payload["proposals"] if proposal["declared"]
                                 for line in _naming_lines(proposal)),
                               *(item["line"] for proposal in payload["proposals"]
                                 for item in proposal.get("evidence", ()) if item["key"] != "prefix"),
                               *(item["line"] for proposal in payload["proposals"] for item in proposal.get("held", ())),
                               *(item["line"] for item in payload.get("held", ())),
                               *_one_document_lines(payload),
                               *_debt_questions(payload.get("debt"), wire.DEBT_INIT_SUBJECT),
                               *(_numbering_line(item) for item in payload.get("numbering", ())),
                               *([f"would write {REGISTRIES_FILE}:", payload["draft"].removesuffix("\n")]
                                 if payload["draft"] is not None
                                 else [PLAN_NOTHING, paint.next(payload["next"])])])
        if not payload["drafted"]:
            return f"unchanged {payload['path']}"
        lines = [*(f"drafted {path}" for path in payload["files"]), f"default branch: {payload['default_branch']}",
                 *_newest_horizon(payload)]
        for proposal in payload["proposals"]:
            if not proposal["declared"]:
                lines.append(_undeclared_line(proposal))
                continue
            how = {"added": " (added)", "moved": f" (moved from {proposal.get('from')})"}.get(proposal.get("drafted"), "")
            unjudged = ", links not judged" if proposal.get("check_links") is False else ""
            if proposal["path"] == ".":
                count = sum(1 for row in proposal["files"] if row["outcome"] == "numbered")
                lines.append(f"drafted: {proposal['registry']} at the repository root: "
                             f"{quantity(count, 'numbered document', 'numbered documents')} named by "
                             f"{proposal['template']}; the root's other markdown files are not candidates{unjudged}")
            else:
                count = sum(1 for row in proposal["files"] if row["outcome"] not in ("excluded", "zero"))
                lines.append(f"drafted {proposal['registry']} at {proposal['path']}{how}: "
                             f"{quantity(count, 'file', 'files')}, {proposal['template']}{unjudged}")
                lines.extend(_coverage(proposal["files"], verbose))
                lines.extend(_naming_lines(proposal))
            lines.extend(f"  {item['line']}" for item in proposal.get("evidence", ()))
            lines.extend(item["line"] for item in proposal.get("held", ()))
            if proposal.get("off_template"):
                lines.append(_off_template_line(proposal))
            if proposal.get("cite_policy") == "strict":
                lines.append(_strict_line(proposal))
        lines.extend(item["line"] for item in payload.get("held", ()))
        lines.extend(_one_document_lines(payload))
        if payload.get("debt") is not None and not payload["debt"]["computed"]:
            lines.extend(_debt_questions(payload["debt"], wire.DEBT_INIT_SUBJECT))
        lines.extend(_numbering_line(item) for item in payload.get("numbering", ()))
        if payload["next"] is not None:
            lines.extend(_further(payload))
            lines.append(paint.next(payload["next"]))
        return "\n".join(lines)
    if command == "setup detect":
        lines = [payload["diff"].rstrip("\n")] if payload["diff"] else ["no change to the configuration"]
        lines.extend(f"{'carried' if payload['written'] else 'would carry'} debt: {item['from']} -> {item['to']}"
                     for item in payload.get("debt_renames", ()))
        lines.extend(f"{'dropped' if payload['written'] else 'would drop'} debt: {path} (no finding left)"
                     for path in payload.get("debt_dropped", ()))
        if payload["written"]:
            lines.append("wrote the working-tree configuration (not committed)")
        lines.extend(f"would also propose {item['key']}: {item['shown']}, after this part lands"
                     for item in payload.get("deferred", ()))
        for report in payload["registries"]:
            lines.extend(_detected_lines(report, paint, verbose))
        return "\n".join(lines)
    if command == "setup declare" and payload["declared"].get("global"):
        return _global_declared_text(payload, paint)
    if command == "setup horizon":
        unread = any(item["commit"] is not None for item in payload.get("unread_files", ()))
        lines = [horizon_notice(item, paint) for item in payload["frees"]]
        if unread or not lines:
            lines.append(f"the horizon {payload['start'][:HORIZON_HEX]} " + (
                "may free a number that a version not read states" if unread else
                "would free no number" if payload["plan"] else "frees no number"))
        lines.extend(f"{'carried' if payload['written'] else 'would carry'} debt: {item['from']} -> {item['to']}"
                     for item in payload.get("debt_renames", ()))
        lines.extend(f"{'dropped' if payload['written'] else 'would drop'} debt: {path} (no finding left)"
                     for path in payload.get("debt_dropped", ()))
        lines.append("wrote the working-tree configuration (not committed)" if payload["written"]
                     else "would write the working-tree configuration")
        if payload["next"] is not None:
            lines.append(paint.next(payload["next"]))
        return "\n".join(lines)
    if command == "setup declare":
        declared = payload["declared"]
        lines = [f'{"would declare" if payload["plan"] else "declared"} {declared["key"]} at {declared["path"]}: '
                 f'prefix {declared["prefix"]}, title "{declared["title"]}"', *_newest_horizon(payload),
                 payload["diff"].rstrip("\n"),
                 *(wire.debt_growth_line(item) for item in payload["grown"])]
        if payload["plan"] or not payload["debt"]["computed"]:
            lines.extend(_debt_questions(payload["debt"], f"declaring {declared['key']} gives"))
        lines.extend(f"{'carried' if payload['written'] else 'would carry'} debt: {item['from']} -> {item['to']}"
                     for item in payload.get("debt_renames", ()))
        lines.extend(f"{'dropped' if payload['written'] else 'would drop'} debt: {path} (no finding left)"
                     for path in payload.get("debt_dropped", ()))
        if payload["written"]:
            lines.append("wrote the working-tree configuration (not committed)")
        for report in payload["registries"]:
            lines.extend(_detected_lines(report, paint, verbose))
        if "record_next" in payload:
            lines.append(f"  record: when one file of a duplicate is the record, name it: {payload['record_next']}")
        lines.append(f"configuration: {_configured(payload)}")
        hooks = payload.get("hooks")
        if hooks is not None:
            lines.append(_text("setup hooks", {**hooks, "next": None}, paint))
        lines.extend(_further(payload))
        if payload["next"] is not None:
            lines.append(paint.next(payload["next"]))
        return "\n".join(lines)
    if command == "adopt":
        if payload.get("policy") is False:
            return ""
        if payload.get("provisional") is True and payload.get("names"):
            return "\n".join([*(f"drafted {drafted}" for drafted in payload["lines"]),
                              "wrote .tessera/moves (not committed); tessr sync binds each in its turn"])
        if payload.get("provisional") is True:
            return "\n".join([*(f"appended to .tessera/moves: {_drafted_text(line)}{_unread_said(payload, line)}"
                                for line in payload["lines"]),
                              "wrote .tessera/moves (not committed); tessr sync adopts each in its turn",
                              *_withheld_lines(payload.get("withheld", ()), paint)])
        lines = []
        for item in payload.get("names", ()):
            entry = item["id"] or "the next number"
            verb = "would bind" if payload["plan"] else "bound"
            if "registry" not in item:
                where = item["path"] if item["row"] is None else f"{item['path']}:{item['row']}"
                lines.append(f"{verb} the row {where} to {entry}"
                             + (" (at ledger creation)" if item.get("at") == "creation" else ""))
            elif item.get("at") == "creation":
                lines.append(f"{verb} the registry {item['registry']} to {entry} (at ledger creation)")
            else:
                lines.append(f"{verb} the registry {item['registry']} at {item['path']}:{item['row']} to {entry}")
            lines.extend(_preview_lines(item["names"], payload["plan"]))
        lines.extend(f'{item["registry"]}: "{item["title"]}" is a display string, no name; list it in names to '
                     "declare it" for item in payload.get("display", ()))
        qualified = None
        for report in payload["registries"]:
            for row in report["adopted"]:
                lines.append(_adopted_line(payload["plan"], row))
                if "above_view" in row:
                    qualified = len(lines)
            lines.extend(_recorded_line(item) for item in report.get("removed", ()))
            lines.extend(_skipped_line(payload["plan"], item) for item in report.get("skipped", ()))
            if payload["plan"]:
                lines.append(f"{report['registry']}: computed against ledger {report['ledger'] or '(not created yet)'}")
        lines.extend(_withheld_lines(payload.get("withheld", ()), paint))
        lines.extend(_left_line(item) for item in payload.get("leave", ()))
        if "next" in payload:
            at = len(lines) if qualified is None else qualified
            lines[at:at] = [f"  {ABOVE_VIEW_PLAN_AFTER}", paint.next(payload["next"], "  ")]
        if "renumber" in payload:
            lines.append(paint.next(payload["renumber"], "  "))
        return "\n".join(lines) or "nothing to adopt"
    if command == "draft stop":
        if payload["already"]:
            return "drafting: .tessera/moves holds no line \"drafting\""
        if payload.get("validated") and payload.get("policy"):
            return "drafting: nothing to validate; this repository drafts every act, as policy.draft says"
        if payload.get("validated"):
            return "\n".join(["drafting: validated, not committed",
                              *([paint.next(payload["next"])] if payload["next"] is not None else [])])
        if payload["drafting"]:
            return _text("sync", payload["sync"], paint)
        synced = {**payload["sync"], "next": None}
        stopped = ("drafting: validated; this repository drafts every act, as policy.draft says" if payload.get("policy")
                   else "drafting: validated; this branch drafts every act until the commit below"
                   if payload.get("committed")
                   else "drafting: stopped; this tree drafts its endings alone from now on")
        endings = payload["sync"].get("endings", ())
        return "\n".join([_text("sync", synced, paint),
                          *([endings_line(len(endings), bool(payload["policy"]), payload["branch"])] if endings else []),
                          stopped,
                          *(f"wrote {path} (not committed)" for path in payload["written"]),
                          *(f"deleted {path} (not committed)" for path in payload["deleted"]),
                          *([paint.next(payload["sync"]["next"])] if payload["sync"].get("next") else [])])
    if command == "draft start":
        if payload.get("policy"):
            return "drafting: this repository drafts every act, as policy.draft says"
        then = [paint.next(payload["next"])] if payload.get("next") is not None else []
        if payload["already"]:
            return "\n".join(["drafting: .tessera/moves already holds the line \"drafting\"", *then])
        return "\n".join(["drafting: every act of this tree is drafted from now on",
                          *(f"wrote {path} (not committed)" for path in payload["written"]), *then])
    if command == "relink":
        if payload.get("recorded"):
            return f"{payload['id']}\t{payload['path']}\t(was {payload['previous']})\nrecorded in its ledger at once"
        return (f"{payload['id']}\t{payload['path']}\t(was {payload['previous']})\n"
                "relink line in .tessera/moves (not committed): stage it with the file")
    if command == "retire" and "name" in payload:
        lines = []
        if payload["names"]:
            verb = "would retire" if payload["plan"] else "retired"
            lines.append(f'{payload["id"]}\t{verb} "{payload["name"]}"'
                         + (f'\t(succeeded by "{payload["by"]}")' if payload["by"] is not None else ""))
            lines += _preview_lines(payload["names"], payload["plan"], payload["name"])
        if "release" in payload:
            lines += _release_lines(payload["id"], payload["release"], payload["plan"], paint)
        return "\n".join([*lines, *_drafted_lines(payload),
                          *([paint.next(payload["next"])] if payload.get("next") is not None else [])])
    if command == "retire":
        if payload.get("unchanged"):
            return "unchanged"
        planned = "configuration" in payload
        if planned and "releases" not in payload:
            lines = _retire_plan_lines(payload)
        else:
            lines = [f"{payload['id']}\t{'would be retired' if planned else 'retired'}"
                     + (f"\t{payload['reason']}" if payload["reason"] else "")
                     + (f"\t(superseded by {payload['by']})" if payload.get("by") else "")]
        lines += _preview_lines(payload.get("names", []), planned)
        for plan in payload.get("releases", []):
            lines += _release_lines(payload["id"], plan, planned, paint)
        return "\n".join(lines + _drafted_lines(payload))
    if command == "resolve":
        if payload["state"] == "retired":
            chain = "; ".join(f"superseded by {_hop(hop)}, {hop['state']}" for hop in payload.get("superseded_by", []))
            return (f"{payload['address']}\tretired" + (f"\t{payload['reason']}" if payload.get("reason") else "")
                    + (f"\t({chain})" if chain else ""))
        lines, spans = payload.get("lines"), payload.get("bytes")  # a knowledge base's view can hide both, and a card has no path
        moved = (f"\t(moved from {payload['followed_from']})" if "followed_from" in payload
                 else f"\t(recorded as {payload['recorded_as']}, until tessr sync)" if "recorded_as" in payload else "")
        return (f"{payload['address']}\t{payload['path'] or payload.get('text_absent', '')}"
                + (f":{lines[0]}-{lines[1]}" if lines else "") + (f"\tbytes {spans[0]}-{spans[1]}" if spans else "")
                + f"\t{payload['state']}{moved}")
    if command == "registry migrate":
        lines = [payload["diff"].rstrip("\n")] if payload["diff"] else ["nothing to migrate"]
        lines.extend(f"{_rewrote(payload)} {item['from']} -> {item['to']} at {item['path']}:{item['line']}:"
                     f"{item['column']}" for item in payload["rewrites"])
        verb = "would append" if payload["plan"] else "appended"
        lines.extend(f"{verb} to .tessera/moves: {line}" for line in payload.get("moves", []))
        lines.extend(f"wrote {path} (not committed)" for path in payload["written"])
        lines.extend(f"deleted {path} (not committed)" for path in payload.get("deleted", []))
        return "\n".join(lines)
    if command == "registry move":
        if not payload["diff"]:
            return "nothing to move"
        lines = [payload["diff"].rstrip("\n")]
        lines.extend([worded(renaming(True, [move["from"], move["to"]])) for move in payload["moves"]]
                     or ["no file to move"])
        lines.extend(f"pattern {item['list']} {item['pattern']} no longer matches {item['from']} -> {item['to']}"
                     for item in payload["patterns"])
        lines.extend(f"{_rewrote(payload) if link['rewritten'] else 'lists (history, excluded, or a moved entry: not rewritten)'} link "
                     f"{link['path']}:{link['line']}:{link['column']}: {link['from']} -> {link['to']}"
                     for link in payload["links"])
        lines.extend(f"{mention['path']}:{mention['line']} names an old path (not rewritten)"
                     for mention in payload["mentions"])
        lines.extend(f"{path} stays (untracked)" for path in payload["untracked"])
        lines.extend(f"stays: {path} (no entry: adopt it where its registry is, or move it yourself)"
                     for path in payload["stays"])
        lines.extend(f"not deleted: {visible(item['path'])} (the old text of {visible(item['of'])}: delete it yourself)"
                     for item in payload.get("kept", ()))
        lines.extend(f"staged {path} (not committed)" for path in payload["staged"] if not payload["plan"])
        if payload["next"] is not None:
            lines.append(paint.next(payload["next"]))
        return "\n".join(lines)
    if command == "fix renumber":
        lines = [payload["diff"].rstrip("\n")] if payload["diff"] else ["nothing to renumber"]
        lines.extend(f"{_rewrote(payload)} {item['from']} -> {item['to']} at {item['path']}:{item['line']}:"
                     f"{item['column']}" for item in payload["rewrites"])
        lines.extend(f"{'would record' if payload['plan'] else 'recorded'} {item['from']} -> {item['to']}"
                     for item in payload["pairs"])
        lines.extend(f"{'would record' if payload['plan'] else 'recorded'} released {item['from']} -> {item['to']}"
                     for item in payload["released"])
        lines.extend(f"left {item['address']} at {item['path']}:{item['line']}:{item['column']}: no rewrite is "
                     f"proven; {paint.next(item['next'])}" for item in payload["choices"])
        lines.extend(f"wrote {path} (not committed)" for path in payload["written"])
        return "\n".join(lines)
    if command == "fix name":
        lines = [payload["diff"].rstrip("\n")] if payload["diff"] else ["nothing to rewrite"]
        lines.extend(f'{_rewrote(payload)} "{item["from"]}" -> "{item["to"]}" at {item["path"]}:{item["line"]}:'
                     f'{item["column"]}' for item in payload["rewrites"])
        lines.extend(f"wrote {path} (not committed)" for path in payload["written"])
        return "\n".join(lines)
    if command == "fix confirm":
        verb = "would append" if payload["plan"] else "appended"
        lines = [f"{verb} to .tessera/moves: {line}" for line in payload["lines"]]
        if not payload["plan"]:
            lines.append("wrote .tessera/moves (not committed)")
        return "\n".join(lines)
    if command == "system index rebuild":
        return "derived index deleted; answers are recomputed on demand"
    if command == "system graph":
        return _graph_text(payload)
    if command == "system identity":
        return payload["identity"]
    if command == "ledger reset":
        return _reset_text(payload, paint)
    if command == "ledger purge":
        return _purge_text(payload, paint)
    if command == "ledger restore":
        return _restore_text(payload, paint)
    if command == "setup clear":
        return _clear_text(payload, paint)
    if command == "fix":
        return _fixed_text(payload, paint)
    if command == "system mcp":
        return payload["mcp"]
    raise ValueError(command)


def _rewrote(payload: dict[str, Any]) -> str:
    """The verb of a rewrite line of `fix renumber`, `fix name`, `registry migrate` and `registry move`
    (ADR-26.2.24.9): `would rewrite` under `--plan`, which writes nothing, and `rewrote` after the write."""
    return "would rewrite" if payload["plan"] else "rewrote"


def _graph_text(payload: dict[str, Any]) -> str:
    """`tessr system graph` as text (ADR-30.2.1): the counts its answer holds, then its stamp in one line; the answer
    itself is read with `--json`."""
    counts = (quantity(len(payload["nodes"]), "node", "nodes"), quantity(len(payload["citations"]), "citation",
                                                                         "citations"),
              quantity(len(payload["names"]), "name", "names"))
    return f"format {payload['format']}: {', '.join(counts)}\n" + stamp_line(payload["coordinate"], payload,
                                                                             _ledgers_part(payload))


def _global_declared_text(payload: dict[str, Any], paint: _Paint) -> str:
    """`tessr setup declare <file> --global`'s answer (ADR-32.2.12): the global registry by its key, its file, prefix,
    title and columns; the configuration's diff; the declaring file it creates, with its bytes; what it wrote; the
    configuration line; its `next:`."""
    declared, plan = payload["declared"], payload["plan"]
    aliases = f", aliases column {declared['aliases']}" if declared["aliases"] is not None else ""
    lines = [f'{"would declare" if plan else "declared"} the global registry {declared["key"]} over '
             f'{declared["path"]}: prefix {declared["prefix"]}, title "{declared["title"]}", names column '
             f'{declared["column"]}{aliases}', payload["diff"].rstrip("\n")]
    if payload["created"] is not None:
        lines += [f'{"would create" if plan else "created"} {payload["created"]}:', as_written(payload["file"]).rstrip("\n")]
    if payload["written"]:
        lines.append("wrote the working-tree configuration (not committed)")
    declared_from = payload["configuration"]["declared_from"]
    lines.append("configuration: working tree" + (f"; declared set from default branch at "
                                                   f"{declared_from[:CONFIGURATION_HEX]}" if declared_from else ""))
    if payload["next"] is not None:
        lines.append(paint.next(payload["next"]))
    return "\n".join(lines)


def _creation_lines(names: list[dict[str, Any]] | tuple[()]) -> list[str]:
    """Each name the Global registry's first Ledger commit would bind (ADR-23.2.6), as `init --plan` and `setup
    converge --plan` list them: `would bind "<name>" to <id>: <n> citations in <m> files`, indented under the
    creation's line."""
    return [f'  would bind "{item["name"]}" to {item["id"]}: {quantity(item["citations"], "citation", "citations")} '
            f'in {quantity(item["files"], "file", "files")}' for item in names]


PREVIEWING = ("mint", "adopt", "retire", "ledger restore")
"""The commands whose answer may preview the citations of names."""


def _tell_texts(payload: dict[str, Any]) -> None:
    """Give each citation that `payload` previews the text of its line: an answer writes it once, and names that
    citation in `same_as` of the line's others, which may be listed before it."""
    names = [name for item in payload.get("names", ()) if isinstance(item, dict) for name in item.get("names", (item,))]
    lines = [line for item in [*names, payload.get("release", {}), *payload.get("releases", ())]
             for line in item.get("lines", ())]
    texts = {(line["path"], f"{line['line']}:{line['column']}"): line["text"] for line in lines
             if line["text"] is not None}
    for line in lines:
        if line["text"] is None:
            line["text"] = texts[line["path"], line["same_as"]]


def _preview_lines(previews: list[dict[str, Any]], plan: bool, held: str | None = None) -> list[str]:
    """A declaration's preview: per name its counts, then at most 50 of its lines, the first-listed first;
    the name `held`, which a retirement ends, has its citations, which no act makes."""
    lines = []
    for preview in previews:
        verb = "has" if preview["name"] == held else "would make" if plan else "makes"
        lines.append(f'"{preview["name"]}" {verb} {quantity(preview["citations"], "citation", "citations")} in '
                     f'{quantity(preview["files"], "file", "files")}')
        lines.extend(f"  {item['path']}:{item['line']}:{item['column']}: {item['text'].strip()}"
                     for item in preview["lines"][:PREVIEW_LINES])
        if len(preview["lines"]) > PREVIEW_LINES:
            lines.append(f"  and {len(preview['lines']) - PREVIEW_LINES} more (--json lists every one)")
    return lines


def _release_lines(entry_id: str, plan: dict[str, Any], planned: bool, paint: _Paint) -> list[str]:
    """A release's plan (ADR-23.2.4): the name's counts, then at most 50 of its citations, each with what it becomes,
    plain words or a citation of a shorter name with the entry it cites and its verdict in a staged tree; then, on a
    plan, its next steps."""
    verb = "would release" if planned else "released"
    lines = [f'{entry_id}\t{verb} "{plan["name"]}": {quantity(plan["citations"], "citation", "citations")} in '
             f'{quantity(plan["files"], "file", "files")}']
    for item in plan["lines"][:PREVIEW_LINES]:
        lines.append(f"  {item['path']}:{item['line']}:{item['column']}: {item['text'].strip()}")
        becomes = [(f'a citation of {other["address"]}' if other["address"] is not None else "a match citing no entry")
                   + f' by "{other["name"]}" ({RELEASE_VERDICTS[other["verdict"]]})' for other in item["becomes"]]
        lines.append("    becomes " + ("; ".join(becomes) if becomes else "plain words"))
    if len(plan["lines"]) > PREVIEW_LINES:
        lines.append(f"  and {len(plan['lines']) - PREVIEW_LINES} more (--json lists every one)")
    if planned:
        lines.extend(paint.next(step, "  ") for step in plan["next"])
    return lines


def _stamp(coordinate: dict[str, Any]) -> str:
    return f"coordinate: {coordinate_text(coordinate)}"


def _path_from_root(path: str, worktree: Path) -> str:
    """A `--propose` path as git names it (`_as_listed`): from the repository root when relative, made relative to it
    when it is an absolute path inside the working tree."""
    if not os.path.isabs(path):
        return _as_listed(path, worktree)
    from ..foundation.listedname import spelled_below
    resolved, top = Path(os.path.normpath(path)), worktree.resolve()
    relative = str(resolved.relative_to(top)) if resolved.is_relative_to(top) else spelled_below(top, str(resolved))
    return path if relative is None else _as_listed(Path(relative).as_posix(), worktree)


BRIEF_LISTED = 50


def _listed(items: list[str]) -> str:
    """A coverage line's locations: at most 50, then how many more."""
    if not items:
        return "none"
    shown = ", ".join(items[:BRIEF_LISTED])
    more = len(items) - BRIEF_LISTED
    return shown + (f", and {more} more (--json lists every one)" if more > 0 else "")


_FILE_LINE = re.compile(r"[^\r\n]*(?:\r\n|\n|\r)|[^\r\n]+\Z")


def _file_lines(text: str) -> list[str]:
    """A table row's block as printed lines: each line of the file with its line ending, less the LF the
    rendering joins lines with, so a CR LF or bare CR ending is kept and an LF follows a line that has none."""
    return [line[:-1] if line.endswith("\n") else line for line in _FILE_LINE.findall(text)]


def _text_heading(node: dict[str, Any]) -> str | None:
    """The head of the brief's text section: `== text ==`; for a retired or removed node (ADR-10.2),
    `== text (retired) ==` for the judged tree's own bytes, else `== last text, <where> (<mark>) ==`, where its text
    was read, the commit's first 12 hex digits or `index`, marked `retired`, `removed by <sha12>`, or `removed` for a
    removal not yet committed; None for an ended node no state of the history held, which prints no text."""
    if node["state"] not in ("retired", "removed"):
        return "== text =="
    mark = "retired"
    if node["state"] == "removed":
        mark = f"removed by {node['removed_by'][:12]}" if node["removed_by"] is not None else "removed"
    source = node.get("text_from")
    if source is None:
        return f"== text ({mark}) ==" if node["text"] else None
    where = source if source == "index" else f"commit {source[:12]}"
    return f"== last text, {where} ({mark}) =="


def _hop(hop: dict[str, Any]) -> str:
    """A hop of a chain of successors: `<address> "<title>"`, or a global entry's `"<name>"`, never its number
    (ADR-23.2.10)."""
    if hop.get("name"):
        return f'"{hop["name"]}"'
    return hop["address"] + (f' "{hop["title"]}"' if hop["title"] is not None else "")


def _named_command(command: str, address: str, name: str | None) -> str:
    """`command`, a `tessr brief <address>…` the brief prints, with a global entry's name in place of its Address
    (ADR-23.2.10, AC-199); unchanged for any other entry."""
    if name is None:
        return command
    head = f"tessr brief {address}"
    return f"tessr brief {name}{command[len(head):]}" if command == head or command.startswith(head + " ") else command


NAMED = {"named": True}
"""What the text of `tessr brief` asks of the engine beside the brief: the Global registry's key and prefixes, so that
it names a global entry by its name, never its number (ADR-23.2.10); `--json` asks nothing more."""


def _global_name(payload: dict[str, Any], address: str | None, registry: str | None, title: str | None) -> str | None:
    """The name the text shows for a global entry of `payload` (its `global`, which the text asks for), by its
    `registry` key or its `address`'s prefix: its `title`, its primary name; None for any other entry, or a global
    entry with no name in the tree."""
    named = payload.get("global")
    if named is None or title is None:
        return None
    prefix = address.split(".", 1)[0].rpartition("-")[0] if address else None
    return title if registry == named["key"] or prefix in named["prefixes"] else None


def _name_state(held: dict[str, Any] | None) -> str:
    """What ends a brief's `resolved:` line for a name the tree does not read active (ADR-34.2.8): ` · <state>`, or `
    · restored from <state>` for a restore not in effect in the tree, then ` · succeeded by "<name>"` when its
    successor is recorded; empty for an active name."""
    if held is None:
        return ""
    state = held.get("state") if held.get("restored_from") is None else f"restored from {held['restored_from']}"
    return f" · {state}" + (f' · succeeded by "{held["successor"]}"' if held.get("successor") is not None else "")


def _brief_head(payload: dict[str, Any], verbose: bool) -> list[str]:
    """A brief's stamp, as one line or under `verbose` in full (ADR-26.2.20)."""
    if not verbose:
        return [stamp_line(payload["coordinate"], payload, _ledgers_part(payload))]
    lines = [_stamp(payload["coordinate"])]
    if "configuration" in payload:
        lines.append(f"configuration: {_configured(payload)}")
    return [*lines, _ledger_line(payload)]


def _shown_entry(payload: dict[str, Any], address: str, registry: str | None, title: str | None) -> str:
    """`<address> "<title>"`, or a global entry's name alone (`_global_name`, ADR-23.2.10)."""
    name = _global_name(payload, address, registry, title)
    if name is not None:
        return name
    return address + (f' "{title}"' if title is not None else "")


def _node_line(node: dict[str, Any], payload: dict[str, Any]) -> str:
    where = (f"{node['path']}:{node['lines'][0]}-{node['lines'][1]}" if node["lines"] is not None
             else node["path"] or "no file in this tree")
    shown = _shown_entry(payload, node["address"], node["registry"], node["title"])
    return f"node: {shown} · {node['registry']} ({node['registry_title']}) · {where} · {node['state']}"


def _cited_line(cited: dict[str, Any], payload: dict[str, Any]) -> str:
    """One item of the long brief's `== cites` block (UGD-4)."""
    if cited["code"] is not None:
        return f"{cited['address']} · {cited['code']}"
    at = cited["path"] or "no file in this tree"
    at += f":{cited['line']}" if cited["line"] is not None else ""
    return f"{_shown_entry(payload, cited['address'], cited['registry'], cited['title'])} · {cited['registry']} · {at} · " \
           f"{cited['state']}"


def _citer_line(item: dict[str, Any], payload: dict[str, Any]) -> str:
    """One citer of the long brief's `== cited by` blocks (UGD-4), under its cited Address; a link edge's ends
    `· link`, before a history Citer's `· history` (ADR-7.2)."""
    return ((f'  {_shown_entry(payload, item["address"], None, item["title"])} · {item["path"]}:{item["line"]}'
             if item["address"] else f"  {item['path']}:{item['line']} · {UNNUMBERED_CITER}")
            + (f' · by name "{visible(shown_span(as_written(item["span"])))}"' if item["kind"] == "name" else "")
            + (" · link" if item["kind"] == "link" else "")
            + (" · history" if item["history"] else ""))


def _citers_lines(items: list[dict[str, Any]], payload: dict[str, Any]) -> list[str]:
    """Flattened citers (`briefing.neighbours`), each under its cited Address, printed above the first item of each
    run of the same cited Address: the long brief's group lines, so a page of them reads alone (ADR-10.2)."""
    node = payload["node"]
    lines: list[str] = []
    previous = None
    for item in items:
        if item["cited"] != previous:
            title = node["title"] if item["cited"] == node["address"] else None
            lines.append(_global_name(payload, item["cited"], None, title) or item["cited"])
            previous = item["cited"]
        lines.append(_citer_line(item, payload))
    return lines


NEIGHBOUR_HEADINGS = {"cites": "cites", "cited_by": "cited by",
                      "outside_policy": "cited from outside its cite-from policy"}
"""The heading of each neighbour block of the brief (UGD-4), by its JSON field."""


UNNUMBERED_CITER = "not in a numbered document"
"""What the brief prints for a Citer with no Address (ADR-10.2): a file of no Registry, a file no Ledger row resolves
to, or a row of a Declaring file, a Global entry, which no numbered document holds."""


def _counted_block(counted: dict[str, Any]) -> list[str]:
    """A neighbour block of the short brief (ADR-10.2): one line per Registry, `  <key>: <count>`, then the count of no
    Registry, `  not in a numbered document: <count>`."""
    return [f"  {count['registry'] if count['registry'] is not None else UNNUMBERED_CITER}: {count['count']}"
            for count in counted["counts"]]


def _row_cite_line(item: dict[str, Any]) -> str:
    """One item of a row's short brief's `== cites` block (ADR-10.2): `  <address> · <title> · <registry> · <path> ·
    lines <a>-<b> · <n> bytes`, the ranges `tessr resolve` gives; an item given no range ends with its state in place
    of its path and ranges, one that does not resolve is `  <address> · <code>`, as the long brief prints it; a node
    with no title in the tree shows none."""
    if "code" in item:
        return f"  {item['address']} · {item['code']}"
    parts = [item["address"], *([item["title"]] if item["title"] is not None else []), item["registry"]]
    if "lines" in item:
        parts += [item["path"], f"lines {item['lines'][0]}-{item['lines'][1]}",
                  f"{item['bytes'][1] - item['bytes'][0]} bytes"]
    else:
        parts.append(item["state"])
    return "  " + " · ".join(parts)


def brief_text(payload: dict[str, Any], paint: _Paint, verbose: bool) -> str:
    """The long brief's text rendering (UGD-4) of the API response's fields, its stamp first, as one line or under
    `verbose` in full (ADR-26.2.20); a short brief (ADR-10.2) prints its node's outline in place of its text,
    one line per outlined node indented two spaces per depth, its neighbour blocks as counts per
    Registry, but a row's cites one line each (`_row_cite_line`), and its coverage's case variants and equal titles as counts with no location, a zero count as the long
    brief prints it, then its `list:` lines. A neighbour list's page (`tessr brief <address> --list`) prints that block
    alone (`brief_page_text`). `paint` colours its `next:` line, never the text it quotes."""
    if "page" in payload:
        return brief_page_text(payload, paint, verbose)
    resolved, node, coverage = payload["resolved"], payload["node"], payload["coverage"]
    lines = _brief_head(payload, verbose)
    if resolved["by"] == "name":
        lines.append(f'resolved: name "{resolved["name"]}"'
                     + ("" if _global_name(payload, resolved["address"], None, resolved["name"]) is not None
                        else f" -> {resolved['address']}") + _name_state(resolved.get("name_state")))
    else:
        lines.append(f"resolved: address {resolved['address']}")
    lines.append(_node_line(node, payload))
    if node.get("superseded_by"):
        lines += [f"superseded by: {_hop(hop)} · {hop['state']}" for hop in node["superseded_by"]]
        last = node["superseded_by"][-1]
        lines.append(paint.next(f"tessr brief {operand(last.get('name') or last['address'])}"))
    heading = _text_heading(node)
    if "outline" in node:
        lines += ["", f"== outline ({quantity(len(node['outline']) - 1, 'section', 'sections')}) =="]
        lines += [f"{'  ' * item['depth']}{item['address']} · {item['title']} · lines {item['lines'][0]}-"
                  f"{item['lines'][1]} · {item['bytes'][1] - item['bytes'][0]} bytes" for item in node["outline"]]
    elif node.get("text_absent") is not None:
        lines += ["", node["text_absent"]]
    elif node["text"] is None:
        lines += ["", f"last text: needs history this shallow clone lacks ({node.get('next', 'git fetch --unshallow')})"]
    elif heading is not None:
        lines += ["", heading]
        if node["table_header"] is not None:
            lines += _file_lines(node["table_header"]["text"]) + _file_lines(node["text"])
        else:
            text = node["text"][:-1] if node["text"].endswith("\n") else node["text"]
            lines += text.split("\n") if text else []
    short = isinstance(payload["cited_by"], dict)
    if short:
        for field in ("cites", "cited_by", "outside_policy"):
            counted = payload[field]
            if isinstance(counted, list):
                lines += ["", f"== {NEIGHBOUR_HEADINGS[field]} ({len(counted)}) =="] + [_row_cite_line(item)
                                                                                     for item in counted]
                continue
            if field == "outside_policy" and not counted["total"]:
                continue
            lines += ["", f"== {NEIGHBOUR_HEADINGS[field]} ({counted['total']}) =="] + _counted_block(counted)
    else:
        lines += ["", f"== cites ({len(payload['cites'])}) =="] + [_cited_line(cited, payload)
                                                                   for cited in payload["cites"]]
        for field in ("cited_by", "outside_policy"):
            items = [{"cited": group["address"], **item} for group in payload["cited_by"] for item in group["citers"]
                     if item["outside_policy"] == (field == "outside_policy")]
            if field == "outside_policy" and not items:
                continue
            lines += ["", f"== {NEIGHBOUR_HEADINGS[field]} ({len(items)}) =="] + _citers_lines(items, payload)
    beyond = coverage["beyond"]
    lines += ["", "== coverage ==",
              f"beyond one hop: {quantity(beyond['addresses'], 'address', 'addresses')} cited by neighbours, "
              f"{quantity(beyond['citers'], 'citer', 'citers')} of neighbours"]
    counted = isinstance(coverage["equal_titles"], int)
    variants = coverage["case_variants"]
    if variants is not None and counted:
        lines.append(f"case variants ({variants})" + ("" if variants else ": none"))
    elif variants is not None:
        located = [f"{item['path']}:{item['line']} " + ", ".join(f'"{shown_span(as_written(span))}"' for span in item["spans"])
                   + (" (excluded)" if item["excluded"] else "") + (f" (in {item['in']})" if item["in"] else "")
                   for item in variants]
        lines.append(f"case variants ({len(located)}): {_listed(located)}")
    if counted:
        equal = coverage["equal_titles"]
        lines.append(f"equal titles ({equal})" if equal else "equal titles: none")
    else:
        lines.append("equal titles: " + _listed([f'{item["address"]} "{item["title"]}" ({item["path"]})'
                                                  for item in coverage["equal_titles"]]))
    excluded = coverage["excluded"]
    mentioning = (f', {quantity(excluded["mentioning"], "holds", "hold")} case variants' if variants is not None
                  else "")
    lines.append(f"excluded from citation scope: {quantity(excluded['files'], 'file', 'files')}{mentioning}")
    named = _global_name(payload, node["address"], node["registry"], node["title"])
    lines += [f"list: {_named_command(command, node['address'], named)}" for command in payload.get("list", [])]
    return "\n".join(lines)


def brief_page_text(payload: dict[str, Any], paint: _Paint, verbose: bool) -> str:
    """A page of one neighbour list of the long brief (ADR-10.2): its stamp, its node line, the block's heading with
    the list's total, the page's items in the long brief's form, each group of citers under its cited Address, then,
    while items remain, the `next:` line that reads the next page."""
    page, node = payload["page"], payload["node"]
    field = page["field"]
    items = payload[field]
    lines = [*_brief_head(payload, verbose), _node_line(node, payload),
             f"== {NEIGHBOUR_HEADINGS[field]} ({page['total']}) =="]
    lines += [_cited_line(item, payload) for item in items] if field == "cites" else _citers_lines(items, payload)
    if page["next_offset"] is not None:
        word = field.replace("_", "-")
        lines.append(paint.next(suggested("tessr brief", [node["address"]], f"--list {word} --offset {page['next_offset']}")))
    return "\n".join(lines)



def _would_ask_lines(payload: dict[str, Any]) -> list[str]:
    """Each question a plan's command would ask, `asks` holding one a line."""
    return [f"would ask: {question}" for question in payload["asks"].splitlines()] if "asks" in payload else []


def _put_back_line(item: dict[str, Any], plan: bool) -> str:
    return f"{'would put back' if plan else 'put back'} ledger {item['registry']} at {item['ledger'][:12]}"


def _published_line(item: dict[str, Any], plan: bool) -> str:
    """The line of a floor or a clear's witness that Local mode wrote and a convergence publishes (ADR-13.2)."""
    said = CONVERGED[item["action"]][1 if plan else 0]
    return f"{said} " + (f"floor {item['prefix']} at {item['counter']}" if "prefix" in item else "the clear's witness")


def _known_lines(payload: dict[str, Any]) -> list[str]:
    """Each drafted adoption a sync grants nothing, its number given to that document before (ADR-2.2)."""
    return [f"already granted: {item['id']} {item['path']}" for item in payload.get("known", ())]


def _bound_line(verb: str, row: dict[str, Any]) -> str:
    """One row of names a sync binds, or would bind under its plan (ADR-34.2.9), with the id of its Entry."""
    return f"{verb} {', '.join(chr(34) + item['name'] + chr(34) for item in row['names'])} to {row['id']}"


def _waiting_lines(payload: dict[str, Any]) -> list[str]:
    """One line for each move that a sync leaves unrecorded, its plan included, until the file has another name."""
    return [f"not recorded: the move of {entry_id}, which waits for a file name in UTF-8"
            for entry_id in payload.get("waiting", ())]


def _synced_text(payload: dict[str, Any]) -> str:
    """`tessr sync`'s lines after its fetch: each grant and what it rewrote, the stale rewrites, the relink
    lines, the drafted acts recorded and each finding that kept a Registry's acts unrecorded, as `--plan` names it
    (`_sync_plan_text`), the moves and removals recorded, the relink lines deleted; `nothing to sync` when it did and
    named none."""
    lines = [_put_back_line(item, False) for item in payload.get("put_back", ())]
    for mapping in payload["mappings"]:
        named = mapping["provisional"] if mapping["adopt"] is None else f"adopt {mapping['adopt']}"
        lines.append(f"granted {named} -> {mapping['id']} {mapping['path']}")
        lines.extend(f"  rewritten in {path}" for path in mapping["rewritten"])
        lines.extend(f"  wrote {item['name']}: {item['day']} in {item['path']}" for item in mapping["days"])
        lines.extend(f"  link rewritten in {path}" for path in sorted(
            {link["path"] for link in mapping["links"]}, key=lambda path: path.encode("utf-8", "surrogateescape")))
    lines.extend(_known_lines(payload))
    lines.extend(f"rewrote stale {item['from']} -> {item['to']} at {item['path']}:{item['line']}:{item['column']}"
                 for item in payload["stale"])
    lines.extend(f"relinked {item['id']} {item['path']} (line in .tessera/moves)" for item in payload["relinks"])
    lines.extend(f"appended to .tessera/moves for the landing of {item['address']}: {item['line']}"
                 for item in _landing_lines(payload))
    lines.extend(_bound_line("bound", row) for row in payload.get("bound", ()))
    lines.extend(f"recorded {_drafted_text(item['line'])} in {item['registry']}" for item in payload.get("acts", ()))
    lines.extend(f"recorded nothing in its registry: {item['code']} at {item['location']}: {item['message']}"
                 for item in payload.get("refused", ()))
    lines.extend(f"recorded move {move['id']} {move['from']} -> {move['to']}" for move in payload["moves"])
    lines.extend(_waiting_lines(payload))
    lines.extend(f"recorded removal {item['id']} (removed by {item['commit'][:12]})" for item in payload["removed"])
    lines.extend(f"deleted drafted line {_drafted_text(item['line'])} (recorded)" if "line" in item
                 else f"deleted relink line {item['id']} {item['path']} (recorded)" for item in payload["deleted_lines"])
    return "\n".join(lines) or "nothing to sync"


def _with_apply(payload: dict[str, Any], args: argparse.Namespace, worktree: Path) -> dict[str, Any]:
    """An adoption plan of files or rows (ADR-26.2.24.7) with `"apply"`, the command that applies it, `tessr adopt`
    and its operands those typed, which only this door holds, written from the top of the working tree: the `next:` the
    plan ends on.
    A plan that adopts nothing, one of names whose configuration has not landed, whose command is refused until it
    has, a refusal, and any other answer are as they came."""
    named = payload.get("names") and payload.get("configuration", {}).get("source") == "default" \
        and not _in_flight(payload)
    if not payload.get("plan") or not (named or any(report["adopted"] for report in payload.get("registries", ()))):
        return payload
    return {**payload, "apply": suggested("tessr adopt", [_path_from_cwd(path, worktree) or "." for path in args.paths])}


def _drafted_lines(payload: dict[str, Any]) -> list[str]:
    """The lines a drafted act wrote to the working tree's Moves file (ADR-34.2.9), each as `drafted in
    .tessera/moves (not committed): <line>`."""
    return [f"drafted in .tessera/moves (not committed): {_drafted_text(line)}" for line in payload.get("drafted", ())]


def _drafted_text(line: str) -> str:
    """A drafted act's line of the Moves file as a command's output prints it (ADR-34.2.9): as the file holds it, its
    fields separated by tabs, so an empty field stays one."""
    return line


def _ending_line(item: dict[str, Any]) -> str:
    """One drafted ending of the validation's plan (ADR-34.2.11.7), an Entry by its id and its title, a name in
    double quotes."""
    act, key = item["act"], item["key"]
    entry = f'{key} "{item["title"]}"' if item.get("title") is not None else key
    if act == "retire":
        return (f"would retire {entry}" + (f", superseded by {item['successor']}" if item.get("successor") else "")
                + (f", reason {visible(quoted(item['reason']))}" if item.get("reason") else ""))
    if act == "retire-name":
        return f'would retire the name "{key}"' + (f', superseded by "{item["successor"]}"' if item.get("successor")
                                                    else "")
    if act == "release-name":
        return f'would release the name "{key}"'
    if act == "restore":
        return f"would restore {entry}"
    if act == "restore-name":
        return f'would restore the name "{key}"'
    return f"would relink {key} to {item['path']}"


def endings_line(count: int, policy: bool, branch: str) -> str:
    """The line after the drafted endings of a validation (ADR-34.2.11.7): how many land with the branch, and what
    records them after the landing."""
    acts = "1 drafted act lands" if count == 1 else f"{count} drafted acts land"
    them = "it" if count == 1 else "them"
    who = f"the validation on {branch}" if policy else f"tessr sync on {branch}"
    return f"endings: {acts} with this branch, written by no validation; {who} records {them} after the landing"


def _sync_plan_text(payload: dict[str, Any]) -> str:
    """`tessr sync --plan`: each Ledger its convergence would create, as `tessr setup converge --plan` prints
    it (ADR-34.2.11.4), then each grant in grant order with the id it would get now, then each run of numbers
    a stated number makes the counter skip, its ids written with the prefix the plan gives it, then each relink line
    it would write on this branch, then every Citation and link it would rewrite, then each grant day it would write
    on a draft's `granted` field line, then each stale rewrite, then each name it would bind, a drafted name's or a
    drafted rename's successor (ADR-34.2.9), then each
    move and removal it would record on the ledgers and each recorded `relink` line it would delete from the working
    tree, then each drafted act of the Default branch it would record and each finding that keeps a Registry's acts from
    being recorded (ADR-34.2.9), then each line of a drafted act it would delete, recorded by then, `(recorded)` as the
    applied sync prints it (`_synced_text`), then the ledger heads the plan read, and last its digest, which `tessr sync --digest`
    applies. With none of those, `nothing to sync`, followed, while the default
    branch states numbers above the ledgers, by their count and `claim`, the engine's command that claims them
    (ADR-26.2.21)."""
    lines = _would_ask_lines(payload)
    lines += [_put_back_line(item, True) for item in payload.get("put_back", ())]
    lines += [f"{CONVERGED['init-ledger'][1]} {action['registry']} {action['ref']}" for action in payload.get("ledgers", ())]
    lines += [f"would grant {grant['draft'] if 'draft' in grant else 'adopt ' + grant['adopt']} -> {grant['id']} "
              f"{grant['path']}"
              for grant in payload["grants"]]
    lines += _known_lines(payload)
    for gap in payload["gaps"]:
        prefix = gap["prefix"]
        lines.append(f"would leave {prefix}-{gap['from']} ungranted (a stated number skips it)" if gap["from"] == gap["to"]
                     else f"would leave {prefix}-{gap['from']} to {prefix}-{gap['to']} ungranted (a stated number skips "
                          "them)")
    lines += [f"would relink {item['id']} {item['path']}" for item in payload["relinks"]]
    lines += [f"would append to .tessera/moves for the landing of {item['address']}: {item['line']}"
              for item in _landing_lines(payload)]
    lines += [f"would rewrite {item['from']} -> {item['to']} {item['path']}:{item['line']}:{item['column']}"
              for item in payload["rewrites"]]
    lines += [f"would rewrite link {item['from']} -> {item['to']} {item['path']}:{item['line']}:{item['column']}"
              for item in payload["links"]]
    lines += [f"would write {item['name']}: {item['day']} {item['path']}:{item['line']}" for item in payload["days"]]
    lines += [f"would rewrite stale {item['from']} -> {item['to']} at {item['path']}:{item['line']}:{item['column']}"
              for item in payload["stale"]]
    lines += [_bound_line("would bind", row) for row in payload.get("bound", ())]
    lines += [f"would record {_drafted_text(item['line'])} in {item['registry']}" for item in payload["acts"]]
    lines += [f"would record nothing in its registry: {item['code']} at {item['location']}: {item['message']}"
              for item in payload["refused"]]
    lines += [f"would record move {item['id']} {item['from']} -> {item['to']}" for item in payload["moves"]]
    lines += _waiting_lines(payload)
    lines += [f"would record removal {item['id']}" for item in payload["removed"]]
    lines += [f"would delete drafted line {_drafted_text(item['line'])} (recorded)" if "line" in item
              else f"would delete relink line {item['id']}" for item in payload["deleted_lines"]]
    endings = payload.get("endings", ())
    lines += [_ending_line(item) for item in endings]
    if endings:
        lines.append(endings_line(len(endings), bool(payload["drafting"]["policy"]), payload["drafting"]["branch"]))
    above = payload.get("above", [])
    if len(lines) == 0 and above:
        stated = quantity(sum(item["count"] for item in above), "number stands", "numbers stand")
        lines.append(f"nothing to sync; {stated} above the ledgers with no grant: {payload['claim']}")
    elif len(lines) == 0:
        lines.append("nothing to sync")
    lines += [f"{key}: computed against ledger {head or '(not created yet)'}" for key, head in payload["heads"].items()]
    if payload.get("drafting"):
        line = payload["drafting"]["line"]
        deleted = f', which also deletes the line "drafting" at .tessera/moves:{line}' if line is not None else ""
        lines.append("drafting: nothing above is written until the draft is validated" + deleted)
    lines.append(f"digest {payload['digest']}")
    return "\n".join(lines)


CONVERGED = {"create-directory": ("created directory", "would create directory"),
             "init-ledger": ("created ledger", "would create ledger"),
             "adopt-ledger": ("adopted into ledger", "would adopt into ledger"),
             "publish-ledger": ("published ledger", "would publish ledger"),
             "publish-floors": ("published", "would publish"),
             "record-prefix": ("recorded prefix", "would record prefix"),
             "record-start": ("recorded start", "would record start"),
             "record-removed": ("recorded removed numbers", "would record removed numbers"),
             "merge-union": ("wrote union merge", "would write union merge")}
"""What `init` and `setup converge` print for each action of a convergence, by its kind (ADR-26.2.24.9): a verb in the
past tense and what it acted on after the write, and the same under `would` for a plan, as every other write of the
command line says what it did. The `--json` answer keeps the kind."""


def _retire_plan_lines(payload: dict[str, Any]) -> list[str]:
    """`retire --plan`'s lines: what it would retire, with its reason after a tab, and the successor it would
    record, with the one it replaces; a release's plan keeps its own lines."""
    def titled(address: str, title: str | None) -> str:
        return f'{address} "{title}"' if title is not None else address

    lines = []
    if payload.get("retiring"):
        lines.append(f"would retire {titled(payload['id'], payload.get('title'))}"
                     + (f"\treason: {payload['reason']}" if payload["reason"] else ""))
    if payload.get("by"):
        lines.append(f"would record {payload['id']} superseded by {titled(payload['by'], payload.get('by_title'))}"
                     + (f" (was {titled(payload['replaces'], payload.get('replaces_title'))})"
                        if payload.get("replaces") else ""))
    return lines


def move_notice(branch: str, item: dict[str, Any], default: str | None, paint: _Paint) -> str:
    """One move notice of `check --tree staged` on a branch other than the default: an entry the branch follows
    to a file a merge commit or a squash would leave unbound, and `sync`, which writes its relink line; `default` names
    the default branch where it still holds a file of that name."""
    moved = f"moves {item['id']} to a name {default} still holds" if item.get("held") else f"moves and edits {item['id']}"
    return (f"tessr: {paint.notice('move')}: branch {branch} {moved}: a merge or a squash will not follow it until "
            f"tessr sync writes its relink line\n{paint.next('tessr sync', '  ')}")


def _landing_lines(payload: dict[str, Any]) -> list[dict[str, str]]:
    """The distinct lines `sync` writes, or would write, for a branch's landing (ADR-6.2), one per line however many
    Citations need it, in the order given."""
    return list({item["line"]: item for item in payload.get("landing", ())}.values())


def landing_notice(branch: str, item: dict[str, str], paint: _Paint) -> str:
    """One landing notice of `check --tree staged` on a branch other than the default (ADR-6.2): a Citation the branch
    resolves or follows and a merge commit or a squash of it breaks, and `sync`, which writes the line that step
    needs."""
    verb = "renames" if item["kind"] == "confirm" else "moves"
    return (f"tessr: {paint.notice('move')}: branch {branch} {verb} {item['address']}, which {item['location']} cites: "
            f"a merge or a squash will not follow it until tessr sync writes its {item['kind']} line\n"
            f"{paint.next('tessr sync', '  ')}")


def held_shape_notice(item: dict[str, Any], paint: _Paint) -> str:
    """A shape notice of `check --tree staged` on a branch other than the default (ADR-8.2): a shape edit read
    from the default branch until it lands, and the entries it refuses then; one line."""
    return (f"tessr: {paint.notice('shape')}: this change edits registries.{item['registry']}.shape; read from the "
            f"default branch until it lands, then it refuses {', '.join(item['refuses'])}")


def config_notice(repair: dict[str, Any], paint: _Paint) -> str:
    """The configuration notice of `check` and of the commit hook (ADR-8.2): the default branch's configuration is
    refused, at the code and key of its first defect, and the judged tree, whose own configuration validates, repairs
    it; its `next:` the landing. It changes no exit code."""
    return (f"tessr: {paint.notice('config')}: the default branch's configuration is refused ({repair['code']} at "
            f"{repair['key']}), and this tree repairs it: land it\n{paint.next(repair['next'], '  ')}")


def outcome_notice(held: dict[str, Any], paint: _Paint) -> str:
    """The outcome notice of `check` and of the commit hook (UGD-7.1.10.1), printed before the findings it explains: the
    judged tree changes the outcome lists `held` names beside other files, so the Default branch's lists judge it, and
    each finding they leave stands, until the configuration lands alone; its `next:` that landing."""
    return (f"tessr: {paint.notice('config')}: this change edits {' and '.join(held['lists'])} beside other files, "
            f"so the default branch's lists judge it until {REGISTRIES_FILE} lands alone\n"
            f"{paint.next(held['next'], '  ')}")


def offline_notice(remote: str, paint: _Paint) -> str:
    """The configuration notice of the commit hook on a remote it read as cloned, empty, since it does not answer and
    the clone holds no ref of it (ADR-26.2.3): printed on every such commit, whatever its verdict."""
    return (f"tessr: {paint.notice('config')}: {remote} does not answer and this clone holds no ref of it: the hook "
            f"reads it as empty, as it was when this clone was made, so a configuration landed there since is not "
            f"seen\n{paint.next(f'once {in_next(remote, "the remote named above")} answers, record it: git fetch {operand(remote)}', '  ')}")


def first_config_notice(first: dict[str, Any], paint: _Paint) -> str:
    """The configuration notice of `check` and of the commit hook on the first configuration (ADR-8.2): the default
    branch holds none, and the judged tree, whose own configuration validates, declares it; its `next:` the landing the
    commit leaves, ADR-26.2.3's row of `.tessera` committed. Where the default branch cleared Tessera at the commit
    `cleared`, it says so, and its `next:` takes the clear first. A `branch` that the `next:` does not repeat is named here. It
    changes no exit code."""
    landing, cleared = first["next"], first.get("cleared")
    default = "the default branch" + (f" {literal(first['branch'])}" if "branch" in first else "")
    if cleared is not None:
        return (f"tessr: {paint.notice('config')}: {default} cleared Tessera at {cleared[:12]}, and this tree "
                f"still declares it\n{paint.next(landing, '  ')}")
    return (f"tessr: {paint.notice('config')}: {default} holds no configuration, and this tree declares the "
            f"first one: land it\n{paint.next(landing, '  ')}")


def sync_notice(count: int, paint: _Paint) -> str:
    """The sync notice of `check --tree staged` and of the commit hook (ADR-26.2.7): the numbers the default branch, as
    last fetched, states above this clone's ledger view, counted, and the refresh; it reads no network and changes no
    exit code."""
    stated = quantity(count, "number on the default branch is", "numbers on the default branch are")
    return (f"tessr: {paint.notice('sync')}: {stated} above this clone's ledger view (tessr status lists them)\n"
            f"{paint.next(SYNC_NOTICE_NEXT, '  ')}")


MOVES_NEXT = "tessr sync --plan"
"""The `next:` of `notice[moves]` (ADR-26.2.24.13): the plan that lists what `tessr sync` would record."""


def moves_notice_lines(notice: dict[str, Any], paint: _Paint) -> list[str]:
    """`notice[moves]` (ADR-26.2.24.13): the lines of the Default branch's Moves file `tessr sync` has not recorded,
    counted, then the plan that lists them; `status` prints it as its notices, `check` and the hook after `tessr: `."""
    count = quantity(notice["count"], "line", "lines")
    return [f"{paint.notice('moves')}: .tessera/moves holds {count} tessr sync has not recorded",
            paint.next(MOVES_NEXT, "  ")]


def old_line_notice(item: dict[str, Any], paint: _Paint) -> str:
    """`check`'s line, and the hook's, for a `relink` line of the tree's Moves file that counts for nothing (ADR-5.2, *A
    line met again*); it changes no exit code."""
    at = f"at {_place_said(item['at'])}" if item["at"] is not None else "at no place"
    return (f"tessr: {paint.notice('moves')}: .tessera/moves:{item['line']} puts {item['id']} at {_place_said(item['path'])}, where the "
            f"Ledger had it before; {item['id']} is {at} now, so the line counts for nothing, and tessr sync deletes it")


def _place_said(path: str) -> str:
    """A path in the words of a notice that asks for an act: as a `next:` writes it, or whole between double quotes where
    it is not plain (ADR-26.2.24.14)."""
    return in_next(path, literal(path))


def _in_words(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def lines_again_notice(items: list[dict[str, Any]], paint: _Paint) -> str:
    """`check`'s line, and the hook's, for the `relink` lines of an earlier exchange or turn that answer one again
    (ADR-5.2, *Lines that answer again*); it changes no exit code."""
    lines = _in_words([f".tessera/moves:{item['line']}" for item in items])
    moved = _in_words(list(dict.fromkeys(f"{item['id']} to {_place_said(item['path'])}" for item in items)))
    return (f"tessr: {paint.notice('moves')}: {lines} take {moved}, where the Ledger had them before; if nobody wrote these "
            "lines for this change, delete them, and tessr check asks")


def adopt_notice(count: int, paint: _Paint) -> str:
    """`check`'s line for the Unregistered candidates of the working tree the commit hook adopts under
    `policy.adopt_on_commit` (ADR-26.2.13): counted, neither listed nor refused; it changes no exit code."""
    return (f"tessr: {paint.notice('adopt')}: the commit hook adopts {quantity(count, 'candidate', 'candidates')} of "
            "this tree (policy.adopt_on_commit)")


SYNC_NOTICE_NEXT = f"fetch the ledgers: {FETCH_NEXT}; if this notice stays, see each number and its claim: tessr status"
"""The `next:` of `notice[sync]` (AC-288, ADR-26.2.21): the fetch, then where a number it leaves above is claimed, the
view notice of `tessr status`, which names each number and the claim that makes its file present first."""


COUNTED, LISTED = "counted", "listed"
"""How `check`'s `debt:` line reads (ADR-26.2.25.5): naming `--debt`, which lists the findings it counts, or, under
`--debt`, after the list."""


def debt_line(debt: list[dict[str, Any]], how: str) -> str:
    """`check`'s one line counting debt (ADR-26.2.25.5), printed whenever `citations.debt` lists a file, never under
    `--changed`: the findings counted as debt and the files they are in, which the verdict never counts. Each is a
    finding of C4 or C5, located at `<path>:<line>:<column>`, so its file is its location less the last two fields."""
    files = len({error["location"].rsplit(":", 2)[0] for error in debt})
    counted = (f"{quantity(len(debt), 'finding', 'findings')} in {quantity(files, 'file', 'files')}" if debt
               else "0 findings")
    return f"debt: {counted}, not counted in the verdict" + (" (tessr check --debt lists them)" if how == COUNTED else "")


def debt_grown_notice(coordinate: dict[str, Any], item: dict[str, Any], paint: _Paint) -> str:
    """One debt file whose debt the judged tree grows (ADR-8.2): the findings it adds, by identity against the base,
    and the file's totals at the base and in the judged tree; `this commit` the staged tree, `the working tree` the
    working tree, `commit <sha12>` a revision. It changes no exit code."""
    subject = {"worktree": "the working tree", "commit": f"commit {str(coordinate.get('commit'))[:12]}"}.get(
        coordinate["tree"], "this commit")
    return (f"tessr: {paint.notice('debt')}: {subject} adds {quantity(item['added'], 'finding', 'findings')} to the "
            f"debt of {item['path']} ({item['before']} → {item['after']})")


CHECK_SUGGESTS = "tessr brief"
"""The command of each address a finding of `check` suggests (ADR-26.2.24.8): its brief, which shows what that address
names, so that a `did you mean:` line runs as printed and is read before the citation is rewritten."""


def debt_notice(error: dict[str, Any]) -> str:
    """One finding counted as debt, listed by `check --debt` (ADR-26.2.25.5): rendered as its error is, `debt[<CODE>]`
    in place of `error[<CODE>]`, its `next:` below it; on standard error, after the findings and unfinished notices."""
    return rendered(error, CHECK_SUGGESTS).replace(f"error[{error['code']}]: ", f"debt[{error['code']}]: ", 1)


def unfinished_notice(error: dict[str, Any], paint: _Paint) -> str:
    """One unfinished notice of `check` on the working tree (ADR-8.2): a finding the working tree allows and a commit
    refuses, rendered as its error is, `notice[unfinished]: <CODE>: ` in place of `error[<CODE>]: `, its `next:` below
    it; on standard error, beside the findings."""
    head, newline, rest = rendered(error, CHECK_SUGGESTS).partition("\n")
    label = f"error[{error['code']}]: "
    return head.replace(label, f"{paint.notice('unfinished')}: {error['code']}: ", 1) + newline + rest


def floor_notices(payload: dict[str, Any], paint: _Paint) -> list[str]:
    """The `notice[floor]` of each floor ref holding no floor commit of its prefix that `payload`'s command read
    (ADR-13.2), one line each, printed on standard output after its answer: such a ref refuses every write under its
    prefix, and this command wrote none."""
    return [f"tessr: {paint.notice('floor')}: {visible(item['ref'])} holds {item['commit']}, which is no floor commit of "
            f"{item['prefix']}: every write under {item['prefix']} is refused until it is restored"
            for item in payload.get("floor_notices", ())]


def behind_notices(payload: dict[str, Any], paint: _Paint) -> list[str]:
    """The `notice[ledger]` of each Ledger `check`, the commit hook or `status` read at this clone's mark because the
    clone's view is behind it (ADR-2.2, rule 1), its `next:` what levels the view: `check` answers it
    (`"behind_next"`), and `status`, which answers its mode, has it derived (`level_next`)."""
    items = payload.get("behind", [])
    nexts = payload.get("behind_next") or [level_next(item, payload["mode"] == "local") for item in items]
    return [f"tessr: {paint.notice('ledger')}: {item['registry']}: this clone's view of the ledger, at "
            f"{item['view'][:12]}, is behind the newest head this clone saw, {item['mark'][:12]}, which this answer "
            f"reads\n{paint.next(then, '  ')}" for item, then in zip(items, nexts)]


def missing_notices(payload: dict[str, Any], paint: _Paint) -> list[str]:
    """The `notice[ledger]` of each Registry `check`, the commit hook or `status` judged by its files alone though a
    number landed after its declaration, which shows that a Ledger may be missing (ADR-2.2); not the Global registry's,
    whose rows show none (`unread_names`)."""
    explained = "tessr explain E-ALLOC-ABSENT"
    then = f"fetch the ledgers: tessr system fetch; if this notice stays: {explained}" if payload.get("remote") else explained
    return [f"tessr: {paint.notice('ledger')}: {item['registry']}: this clone holds no ledger of {item['registry']}, though "
            f"{item['landed']} landed after its declaration: this answer reads the files alone, where a retired entry "
            f"reads as bound\n{paint.next(then, '  ')}" for item in payload.get("missing", ()) if item["landed"] is not None]


def _names_missing(payload: dict[str, Any]) -> list[str]:
    """The key of the Global registry, where the answer lists it under `missing`: its item names no landed number. A
    hint's `missing` lists classes, its note printing no number."""
    return [item["registry"] for item in payload.get("missing", ()) if isinstance(item, dict) and item["landed"] is None]


def _unfetched(payload: dict[str, Any]) -> bool:
    """Whether `check` judged a remote's clone with no answer to the fetch that a missing Ledger starts."""
    return bool(payload.get("remote")) and payload.get("fetched") is None


def unread_names(payload: dict[str, Any], paint: _Paint) -> list[str]:
    """The `notice[ledger]` of a `check` that lacks the Ledger of the names because its fetch failed (ADR-23.2.6): once
    one answered, in Local mode, and of the staged tree, which starts none, `--json` alone says it."""
    if not _unfetched(payload) or payload["coordinate"]["tree"] == "staged":
        return []
    return [f"tessr: {paint.notice('ledger')}: {key}: this clone holds no ledger of {key}: this answer reads the files "
            f"alone, where a retired name reads as bound\n{paint.next(FETCH_NEXT, '  ')}"
            for key in _names_missing(payload)]


def names_notices(payload: dict[str, Any], text: str, paint: _Paint) -> list[str]:
    """The `notice[ledger]` of an answer whose `text` prints a name's number that is only counted, that was asked by one,
    or that finds none by `--n` (ADR-23.2.6), its `next:` a plan's own, else by whether the declaration landed and the
    run's fetch answered; and of one that leaves out names the Ledger does not hold (`unregistered`)."""
    lines = []
    uncertain, printed = _uncertain(payload), set(re.findall(r"[\w-]+", text))
    if uncertain and "resolved" in payload and payload["resolved"]["by"] == "address":
        printed.add(payload["resolved"]["address"])
    sought = (any(stage["filter"].startswith("--n ") for stage in payload.get("stages", ()))
              and not payload["total"]["entries"])
    for key in {*_names_missing(payload), *(key for key, item in payload.get("projected", {}).items() if "uncertain" in item)}:
        if not sought and uncertain.isdisjoint(printed):
            continue
        then = payload.get("missing_next") or wire.count_next(
            key not in payload.get("configuration", {}).get("declares", ()), _unfetched(payload))
        lines.append(f"tessr: {paint.notice('ledger')}: {key}: this clone holds no ledger of {key}: its numbers here only "
                     f"count the rows\n{paint.next(then, '  ')}")
    left = payload.get("unregistered")
    if left is not None:
        names, key = [literal(name) for name in left["names"]], left["registry"]
        rest = max(len(names) - 3, 0) + left.get("more", 0)
        listed = ", ".join(names[:3]) + (f" and {rest} more" if rest else "")
        files = left["next"].partition("tessr adopt ")[2].removesuffix(" --plan").removeprefix("--plan -- ")
        said = (f"holds no number for {listed}, which {files} declares" if names else
                f"does not hold every name that {files} declares, and this answer may leave one out")
        lines.append(f"tessr: {paint.notice('ledger')}: {key}: this clone's ledger of {key} {said}\n"
                     f"{paint.next(left['next'], '  ')}")
    return lines


def _uncertain(value: Any) -> set[str]:
    """Every number that an answer says is only counted."""
    if isinstance(value, dict):
        return {*value.get("uncertain", ()), *(number for item in value.values() for number in _uncertain(item))}
    return {number for item in value for number in _uncertain(item)} if isinstance(value, list) else set()


LACKED_NAMED = 5
"""The most commits a clone lacks that the notice of a squash names (ADR-6.2)."""


def many_works_notice(works: int, paint: _Paint) -> str:
    """The notice of a squash with more heads than are judged (ADR-6.2)."""
    return (f"tessr: {paint.notice('squash')}: this squash takes {works} separate works, more than {MOST_WORKS}: neither the "
            "citations it moved nor the documents of its numbers are checked against them\n" + paint.next(
                "ask for each branch that you squashed: tessr check --tree staged --was <branch>", "  "))


def alike_notices(said: dict[str, Any], paint: _Paint) -> list[str]:
    """The notice of each file with lines alike that are not checked (ADR-6.2): how many, why, and the comparison."""
    out = []
    for item in said.get("alike", ()):
        from ..foundation.landing import named_file  # here: only this notice names a file to git, so a door loads no more

        count, was = len(item["lines"]), [commit[:12] for commit in item["was"]]
        count_of = quantity(count, "line", "lines") + ("" if item.get("several") else " alike")
        why = (f"the history of {was[0]} cites more than one section on {'it' if count == 1 else 'each'}"
               if item.get("several") else f"{'it' if count == 1 else 'one of them'} is back as an earlier commit of "
               f"{was[0]} wrote it" if item.get("back") else f"two of the {'squashed' if item['squash'] else 'rewritten'} branches hold such lines" if len(was) > 1
               else f"{'their number' if count > 1 else 'the number of such lines'} differs from {was[0]}'s")
        files = " ".join(named_file(as_written(path)) for path in item["files"])
        out.append(f"tessr: {paint.notice('rewrite')}: {item['path']}: {count_of} "
                   f"{'is' if count == 1 else 'are'} not checked: {why}\n" + paint.next(
                       "compare them by hand: " + " && ".join(f"git diff {commit} -- {files}" for commit in was), "  "))
    return out


def rewrite_notices(said: dict[str, Any], paint: _Paint, positions: list[str] | None = None) -> list[str]:
    """What `check` and the hooks say beside the findings of a work git rewrote (ADR-6.2): that each choice takes every
    line; the lines not judged; the right lines a later check refuses; the commits a squash lists that this clone
    lacks; the lines it keeps; and the Anchor for `positions`, by default the items the lines not judged cite."""
    out = [f"tessr: {paint.notice('rewrite')}: {EACH_CHOICE}{said['whole']} it"] if said.get("whole") else []
    out += alike_notices(said, paint)
    for item in said.get("right", ()):
        out.append(f"tessr: {paint.notice('rewrite')}: {item['location']}: {item['address']} still names "
                   f'{literal(item["title"])}, as in {item["was"][:12]}, but every later check '
                   + (f"asks about it: nothing in your {item['word']} tells which section it means" if item.get("asked") else
                      f"refuses it and tessr fix would make it wrong: your {item['word']} put this line before the change that "
                      f'gives {literal(item["title"])} that address') + "\n" + paint.next("write this line with one more word, and commit it", "  "))
    if said.get("works"):
        out.append(many_works_notice(said["works"], paint))
    if said.get("absent"):
        named = ", ".join(commit[:12] for commit in said["absent"][:LACKED_NAMED])
        more = len(said["absent"]) - LACKED_NAMED
        out.append(f"tessr: {paint.notice('squash')}: this squash lists "
                   f"{named}{f' and {more} more' if more > 0 else ''}, which this clone does not hold: what it "
                   f"moved in the citations of {'that work' if len(said['absent']) == 1 else 'those works'} is not checked")
    for item in said.get("kept", ()):
        out.append(f"tessr: {paint.notice('squash')}: {quantity(item['lines'], 'line', 'lines')} that this squash moved "
                   f"{'is' if item['lines'] == 1 else 'are'} kept as written\n" + paint.next(
                       f"to be asked again: tessr check --tree staged --was {item['was'][:12]}", "  "))
    offered = said.get("unproved", []) if positions is None else positions
    return [*out, anchor_notice(offered, paint)] if offered else out


def held_by_name_lines(payload: dict[str, Any]) -> list[str]:
    """What a grant, or its plan, says of each number that it stepped over because the name of a file holds it (ADR-2.2)."""
    return [f"{item['first']} is not given: {_in_words([visible(path) for path in item['paths']])} "
            f"{'holds it in its name' if len(item['paths']) == 1 else 'hold it in their names'}"
            for item in payload.get("sync", payload).get("passed_over", ()) if "paths" in item]


def passed_lines(payload: dict[str, Any], paint: _Paint) -> list[str]:
    """The `notice[ledger]` of each run of numbers that a grant, or its plan, stepped over because a Ledger head git still
    holds records them (ADR-2.2); a validation's are its sync's."""
    lines = []
    for item in payload.get("sync", payload).get("passed_over", ()):
        if "paths" in item:
            continue
        key, first, last, head = item["registry"], item["first"], item["last"], item["head"]
        several = first != last
        passed, them, were = (f"{first} to {last} are", "them", "they were") if several else (f"{first} is", "it", "it was")
        joins = f"tessr ledger reset {operand(key)} --include {head} --plan"
        then = (f"if the ledger lost {them}, its owner joins {them}: {joins}; if {were} taken back on purpose, nothing is left "
                "to do")
        if item.get("beyond"):
            greater = ", ".join(run["first"] if run["first"] == run["last"] else f"{run['first']} to {run['last']}"
                                for run in item["beyond"])
            them = f"{them} and {greater}"
            then = (f"if the ledger lost them all, its owner joins them: {joins}; if some were taken back on purpose, its owner "
                    "joins the last commit before those, which this lists: git log --oneline "
                    f"{head}; if all were, nothing is left to do")
        lines.append(f"tessr: {paint.notice('ledger')}: {key}: {passed} passed over: {head[:12]}, a ledger head this clone "
                     f"holds, records {them}, and {item['remote'] or 'this clone'}'s ledger does not\n{paint.next(then, '  ')}")
    return lines


def horizon_notice(item: dict[str, Any], paint: _Paint) -> str:
    """One `notice[horizon]` (ADR-6.2): what a move of the horizon frees, printed by `tessr setup horizon`, and by
    `check` and the commit hook on the tree that moves it."""
    return f"tessr: {paint.notice('horizon')}: {horizon_text(item)}"


def draft_notice(drafts: dict[str, Any], paint: _Paint) -> str:
    """The draft notice of `check --tree staged` on a branch other than the default (ADR-34.2.9): its two
    lines, counting the drafts and the drafted acts; on a branch that drafts every act, saying so, its `next:` the
    validation's plan, named for its owner; first, for the commit that deletes the line `drafting` with no draft left to
    grant (ADR-34.2.11.3), the notice that the branch stops drafting, its `next:` the commit's landing."""
    if drafts.get("ends"):
        ending = (f"tessr: {paint.notice('draft')}: this commit deletes the line \"drafting\", and branch "
                  f"{drafts['branch']} stops drafting every act with it\n" + paint.next(drafts["ends"], "  "))
        rest = {key: value for key, value in drafts.items() if key != "ends"}
        return ending + ("\n" + draft_notice(rest, paint) if rest["count"] or rest.get("acts") else "")
    held = [quantity(count, *words) for count, words in ((drafts["count"], ("draft", "drafts")),
                                                         (drafts.get("acts", 0), ("drafted act", "drafted acts")))
            if count]
    if drafts.get("drafting"):
        return (f"tessr: {paint.notice('draft')}: branch {drafts['branch']} drafts every act"
                + (f" and holds {' and '.join(held)}" if held else "") + "\n"
                + paint.next(wire.DRAFT_PLAN_NEXT, "  "))
    if not drafts["count"]:
        return (f"tessr: {paint.notice('draft')}: branch {drafts['branch']} holds {held[0]}, read as made here; "
                f"tessr sync records {'it' if drafts['acts'] == 1 else 'them'} once the branch lands\n"
                + paint.next(f"land the branch, then record {'it' if drafts['acts'] == 1 else 'them'}: tessr sync",
                             "  "))
    tail = "; a draft lands only through tessr sync" + (", a drafted act once the branch lands" if len(held) > 1
                                                         else "")
    return (f"tessr: {paint.notice('draft')}: branch {drafts['branch']} holds {' and '.join(held)}{tail}\n"
            f"{paint.next('tessr sync --plan', '  ')}")


def _check_summary(payload: dict[str, Any], verbose: bool, debt: str | None = None) -> str:
    """The stamp in one line (ADR-26.2.20), or under `verbose` its block: the coordinate, the
    configuration that judged (UGD-7.1), then one line per ledger read; before it, a line naming the arms that did not
    run and why, `tessr fix`'s, whose answer holds no finding, deferring to `tessr check` (ADR-26.2.5), the records line
    and the untracked
    links line and the debt line (ADR-26.2.25.5) when `debt` names how it reads, `COUNTED` or `LISTED`; before
    them, for `tessr fix --plan`, the plan's diff and its counts, the parenthesis only
    when a finding is not planned, as `tessr fix` prints it (ADR-26.2.5); first, one line per ignored finding."""
    projected = payload.get("projected", {})

    def read(key: str, head: str | None) -> str:
        if head:
            return f"{key} {head}"
        if key in projected:
            item = projected[key]
            removed = f", removed {', '.join(item['removed'])}" if item.get("removed") else ""
            return (f"{key} absent, judged as its initialisation: counter {item['counter']}, adopted "
                    f"{', '.join(item['adopted']) or 'none'}{removed}")
        return f"{key} absent"

    lines = [f"ignored[{item['code']}]: {item['location']}: {item['message']}; reason: {item['reason']}"
             for item in payload.get("ignored", ())]
    if "fix_plan" in payload:
        plan = payload["fix_plan"]
        if plan["diff"]:
            lines.append(plan["diff"].rstrip("\n"))
        shaped = sum(1 for item in plan["shapes"] if len(item["rewrites"]) != 1)
        staged = (f", tessr check --tree staged the {quantity(shaped, 'shape finding', 'shape findings')}"
                  if shaped else "")
        why = f" (each offers a choice or no rewrite: tessr check lists them{staged})" if plan["not_planned"] else ""
        lines.append(f"fix: {plan['planned']} planned, {plan['not_planned']} not planned{why}"
                     f"{_scoped_clauses(plan, 'outside the paths', 'in debt not planned')}")
    skipped = [arm for arm, _ in CHECK_ARMS if arm not in payload["arms_run"]]
    if skipped and "errors" not in payload:
        lines.append(f"not run: {', '.join(skipped)} (tessr check says why)")
    elif skipped:
        skipped = [f"{arm} {word}" for arm, word in CHECK_ARMS if arm in skipped]
        codes = {error["code"] for error in payload["errors"]}
        why = ("this clone is shallow" if "E-CHECK-SHALLOW" in codes
               else "a schema bump changes more than the schema" if "E-CHECK-BUMP" in codes
               else "a relocation changes more than the storage" if "E-CHECK-RELOCATE" in codes
               else "a declaration changes more than the registries it adds" if "E-CHECK-DECLARE" in codes
               else "a form change changes more than the forms" if "E-CHECK-FORM" in codes
               else "the configuration cannot be read, or a ledger is absent")
        lines.append(f"not run: {', '.join(skipped)} ({why})")
    if "history" in payload:
        listed = payload["history"]
        files = len({item["path"] for item in listed})
        unresolved = sum(1 for item in listed if not item["resolves"])
        lines.append(f"history: {quantity(len(listed), 'citation', 'citations')} in "
                     f"{quantity(files, 'file', 'files')}, {quantity(unresolved, 'does', 'do')} not resolve "
                     "(tessr check --json lists them)")
    if payload.get("directives"):
        lines.append(directives_line(payload["directives"]))
    untracked = payload.get("untracked_links", [])
    if untracked:
        files = len({item["path"] for item in untracked})
        lines.append(f"untracked links: {quantity(len(untracked), 'link', 'links')} in "
                     f"{quantity(files, 'file', 'files')}, to paths links.untracked lists "
                     "(tessr check --json lists them)")
    if debt is not None:
        lines.append(debt_line(payload["debt"], debt))
    lines += _findings_summary(payload)
    if not verbose:
        lines.append(stamp_line(payload["coordinate"], payload, _check_ledgers_part(payload)))
        return "\n".join([*lines, *scope_lines(payload)])
    proposed = payload["coordinate"].get("proposed")
    lines.append(_stamp(payload["coordinate"]) + (f"; proposed: {proposed['path']} {proposed['blob']}" if proposed else ""))
    if "configuration" in payload:
        listed = (f"; ignore list: {payload['coordinate']['tree']} (only the list differs from the default branch)"
                  if payload.get("ignore_list") == "tree" else "")
        lines.append(f"configuration: {_configured(payload)}{listed}")
    if payload["ledgers"]:
        lines.append("ledgers:" + LEDGERS_FETCHED.get(payload["fetched"], ""))
        lines.extend(f"  {read(key, head)}" for key, head in sorted(payload["ledgers"].items()))
    else:
        lines.append("ledgers: none read")
    return "\n".join([*lines, *scope_lines(payload)])


def directives_line(directives: list[dict[str, Any]]) -> str:
    """The count of a run's directives (ADR-8.2), beside the history line: the lines they name, the files holding one
    and the things taken out on those lines, each counted once, as `--json`'s `directives` lists them."""
    lines = {(item["path"], item["target"]) for item in directives if item["target"] is not None}
    files = {item["path"] for item in directives}
    taken = {(item["path"], unread["kind"], unread["line"], unread["column"]) for item in directives
             for unread in item["unread"]}
    return (f"directives: {quantity(len(lines), 'line', 'lines')} unread in {quantity(len(files), 'file', 'files')}, "
            f"{quantity(len(taken), 'token', 'tokens')} on them (tessr check --json lists them)")


CHECK_ARMS = (("C1", "configuration"), ("C2", "entries"), ("C3", "unregistered"), ("C4", "citations"), ("C5", "links"),
              ("C6", "shapes"))
"""`check`'s six arms, each by its label and its word, as a line that names an arm writes it (ADR-32.2.8)."""
SUMMARY_FROM = 2
"""The findings from which a text `check` sums them up (ADR-32.2.10): one finding needs no summary."""
SUMMARY_FOLDERS = 10
"""The folder lines a summary prints; the rest are counted on one line."""
NO_FILE = "(no file)"
"""The summary's folder of a finding located in no file of the judged tree (a ref, a configuration key)."""


def _findings_summary(payload: dict[str, Any]) -> list[str]:
    """`check`'s summary (ADR-32.2.10), for a text answer of `SUMMARY_FROM` findings or more: `by code:`, every code
    with its count, by count descending then by code; `by folder:`, the folder holding each finding's path (`.` for the
    root, `NO_FILE` for none), by count descending then by path, at most `SUMMARY_FOLDERS` lines, then one line counting
    the rest. Each count is right-aligned to the widest of its block. It counts every finding the verdict counts,
    whatever `--code` and `--path` print."""
    errors = payload.get("errors", [])
    if len(errors) < SUMMARY_FROM or "paths" not in payload:
        return []
    codes: dict[str, int] = {}
    folders: dict[str, int] = {}
    for error, path in zip(errors, payload["paths"]):
        codes[error["code"]] = codes.get(error["code"], 0) + 1
        folder = NO_FILE if path is None else PurePosixPath(path).parent.as_posix()
        folders[folder] = folders.get(folder, 0) + 1
    by_code = sorted(codes.items(), key=lambda item: (-item[1], item[0]))
    by_folder = sorted(folders.items(), key=lambda item: (-item[1], item[0]))
    shown, rest = by_folder[:SUMMARY_FOLDERS], by_folder[SUMMARY_FOLDERS:]

    def block(heading: str, counted: list[tuple[str, int]]) -> list[str]:
        width = max(len(str(count)) for _, count in counted)
        return [heading, *(f"  {count:>{width}}  {visible(name)}" for name, count in counted)]

    lines = [*block("by code:", by_code), *block("by folder:", shown)]
    if rest:
        lines.append(f"  and {quantity(len(rest), 'more folder', 'more folders')}, "
                     f"{quantity(sum(count for _, count in rest), 'finding', 'findings')}")
    return lines


def _scoped_clauses(plan: dict[str, Any], outside: str, debt: str) -> str:
    """What `tessr fix [<path>…]` left for its scope alone (ADR-26.2.25.7): `, <o> <outside> (…)` when paths were
    given and it left a finding of the verdict in a file they do not name, then `, <d> <debt> (…)` when it left a debt
    finding in a debt file, each printed only when it is not 0."""
    clauses = []
    if plan.get("outside_left"):
        clauses.append(f", {plan['outside_left']} {outside} (each has one rewrite: tessr check lists them)")
    if plan.get("debt_left"):
        clauses.append(f", {plan['debt_left']} {debt} (each has one rewrite: tessr check --debt lists them)")
    return "".join(clauses)


def _fixed_text(payload: dict[str, Any], paint: _Paint) -> str:
    """`tessr fix` (ADR-26.2.5, AC-289): each file it wrote, then how many findings it rewrote and how many it left,
    the parenthesis only when it left one, then, when it wrote a file, the `next:` that stages them."""
    plan = payload["fix_plan"]
    left = plan["not_planned"]
    why = " (each offers a choice or no rewrite: tessr check lists them)" if left else ""
    return "\n".join([*(f"wrote {path} (not committed)" for path in payload["written"]),
                      f"fixed: {plan['planned']} rewritten, {left} left{why}"
                      f"{_scoped_clauses(plan, 'outside the paths', 'left in debt')}",
                      *([paint.next(payload["next"])] if payload["next"] is not None else [])])


def _naming_lines(report: dict[str, Any]) -> list[str]:
    """What a coverage says of the template it kept or proposed (ADR-26.2.21), in every mode: each number two files
    state that no Ledger row holds, `duplicate:`, in the order of the ids, `none numbered` until its owner names the
    record, which the line then names, and each file that is a redirect to another followed by its mark; and, when an
    incumbent stays though a challenger numbers more files, why that challenger was not proposed, `not proposed:`; then the
    `names:` line, the numbers that its files' names hold and that nobody took, and the `no entry:` line."""
    lines = []
    for item in report.get("duplicates", ()):
        redirects = {found["path"]: found["to"] for found in item["redirects"]}
        numbered = f"only {item['record']}" if "record" in item else "none"
        lines.append(f"  duplicate: {item['id']} is stated by {len(item['paths'])} files, {numbered} numbered: "
                     + ", ".join(marked(path, redirects) for path in item["paths"]))
    held = report.get("not_proposed")
    if held is not None:
        counted = f"not proposed: {held['template']} numbers {quantity(held['numbered'], 'file', 'files')} and "
        lines.append(f"  {counted}refuses {held['refused']} ({held['first_refused']}"
                     f"{' …' if held['refused'] > 1 else ''})" if held["refused"]
                     else f"  {counted}finds {held['duplicated']} duplicates of them")
    return lines + [f"  {report[name]['line']}" for name in ("names", "no_entry") if name in report]


def _one_document_lines(payload: dict[str, Any]) -> list[str]:
    """`init`'s line on the folders that hold one numbered document each (ADR-26.2.21), the first three shown."""
    folders = payload.get("one_document", ())
    if not folders:
        return []
    one = len(folders) == 1
    return [f"not proposed: {len(folders)} {'folder holds one numbered document' if one else 'folders hold one numbered document each'}"
            f" ({', '.join(folders[:3])}{', …' if len(folders) > 3 else ''}); to declare one: tessr setup declare <folder> "
            "--prefix <PREFIX>"]


COVERAGE_LABELS = {"numbered": "numbered", "not-numbered": "not numbered (unregistered until adopted)",
                   "refused": "refused (E-FORM-NAME)", "excluded": "excluded", "date": "not numbered (a date)",
                   "zero": "excluded (states 0, and an id's number is at least 1)"}
"""Each outcome of a file as a coverage prints it (UGD-2)."""
ZERO_RENAME = "  to give such a document an id, rename it to a number no file states before you declare"
"""What a coverage prints once after the files it excludes for stating 0 (ADR-4.2)."""


def _covered(row: dict[str, Any]) -> str:
    """A file as a coverage names it: its path, then `(holds <n>)` when its name holds a number that the declaration does
    not read (ADR-5.2)."""
    return f"{row['path']} (holds {row['holds']})" if "holds" in row else row["path"]


def _coverage(rows: list[dict[str, Any]], verbose: bool = False) -> list[str]:
    """A coverage (UGD-2, ADR-26.2.24.12): under `verbose`, one line per file, its id or its outcome; else one line
    per outcome that holds a file, in the table's order, with its count: the ids numbered, first to last, a count
    alone for the files excluded, and the first path of every other outcome, ` …` after it when it counts more than
    one; the `not numbered` line names three files whose names hold a number that it does not read, each `<path>
    (holds <n>)`, then the first other file (ADR-5.2). Either way, a coverage that excludes a file for stating 0
    ends with `ZERO_RENAME` (ADR-4.2)."""
    renamed = [ZERO_RENAME] if any(row["outcome"] == "zero" for row in rows) else []
    if verbose:
        return [f"  {_covered(row)}\t{_outcome(row, COVERAGE_LABELS)}" for row in rows] + renamed
    numbered = sorted((row["id"] for row in rows if row["id"]), key=lambda found: int(found.rsplit("-", 1)[1]))
    lines = []
    if numbered:
        lines.append(f"  {len(numbered)} numbered, {numbered[0]}" + (f" to {numbered[-1]}" if len(numbered) > 1 else ""))
    excluded = sum(1 for row in rows if row["outcome"] == "excluded")
    if excluded:
        lines.append(f"  {excluded} excluded")
    for outcome in ("not-numbered", "date", "refused", "zero"):
        found = [row for row in rows if not row["id"] and row["outcome"] == outcome and not row.get("stated")]
        if found:
            shown = [row for row in found if "holds" in row][:3]
            shown += [row for row in found if "holds" not in row][:1]
            lines.append(f"  {len(found)} {COVERAGE_LABELS[outcome]}: {', '.join(_covered(row) for row in shown)}"
                         f"{' …' if len(found) > len(shown) else ''}")
    stated = [row for row in rows if not row["id"] and row.get("stated")]
    if stated:
        lines.append(f"  {len(stated)} numbered by another template, not by the proposed "
                     f"{stated[0]['stated']['proposed']}: {stated[0]['path']}{' …' if len(stated) > 1 else ''}")
    return lines + renamed


def _outcome(row: dict[str, Any], labels: dict[str, str]) -> str:
    """A file's id, or, for a file the proposal does not number whose name another template numbers (UGD-2),
    that number and template beside the proposed one (ADR-26.2.24.5), else its outcome's label."""
    if row["id"]:
        return row["id"]
    stated = row.get("stated")
    if stated:
        return f"numbered {stated['number']} by {stated['template']}, not by the proposed {stated['proposed']}"
    return labels[row["outcome"]]


def _stop(client: Client, as_json: bool, colour: _Colour) -> int:
    """`tessr system engine stop`: the client returns once the engine lock is released, and fails `E-ENGINE-STOP` while
    it is held. It starts no engine: while the lock is held with no `engine.json` yet, an engine starting, it waits
    within the start deadline for the file, then stops that engine (`Client.request`, AC-270). With none running, its
    `--json` names the working tree as `tessr system engine status` does."""
    response = client.request("POST", "/v1/shutdown", None, start=False)
    if response is None:
        print(canonical_json({"engine": "not running", "worktree": client.worktree.as_posix()}).decode("utf-8")
              if as_json else "no engine running")
        return EXIT_OK
    _, payload = response
    return _print(payload, "system engine stop", as_json, colour)


ENGINE_STATE = ("GET", "/v1/engine")
BUILD_HEX = 12
"""The characters of a build `tessr system engine status` prints (its version line)."""


def _engine_status(client: Client, as_json: bool, colour: _Colour) -> int:
    """`tessr system engine status` (its three answers; AC-269): this clone's engine, never started to be reported on
    and never stopped.
    A directory in place of `engine.json` is refused first (`Client.refuse_directory`), then the engine lock is read, as
    every client reads it: free, no engine runs. Held, `engine.json` naming a key and another
    build: the file's build, and no request, since that engine refuses every request of this build but `shutdown`.
    Otherwise `GET /v1/engine`, a read that starts and replaces no engine (`Client.request`); its None means the lock
    was released or the file came to name another build meanwhile, so the state is read again."""
    from .client import keyed, other_build

    worktree = client.worktree.as_posix()
    while True:
        client.refuse_directory()
        if not client.engine_running():
            if as_json:
                print(canonical_json({"engine": "not running", "worktree": worktree}).decode("utf-8"))
            else:
                print(f"no engine running for {visible(worktree)}\n"
                      "  the next command that needs one starts it; nothing needs starting by hand")
            return EXIT_OK
        endpoint = client.endpoint()
        if endpoint is not None and keyed(endpoint) and other_build(endpoint):
            build = endpoint["build"]
            if as_json:
                print(canonical_json({"engine": "another build", "worktree": worktree, "build": build,
                                      "client_build": build_digest()}).decode("utf-8"))
            else:
                print("\n".join([f"engine running for {visible(worktree)}, of another build",
                                 f"  {'its build':<13}{build[:BUILD_HEX]}",
                                 f"  {'this tessr':<13}{build_digest()[:BUILD_HEX]}",
                                 "  the next command that needs the engine stops it and starts one of this build"]))
            return EXIT_OK
        response = client.request(*ENGINE_STATE, None, start=False)
        if response is not None:
            _, payload = response
            if as_json or "error" in payload:
                return _print(payload, "system engine status", as_json, colour)
            print(_engine_text(shown_answer(payload)))
            return EXIT_OK


def _engine_text(payload: dict[str, Any]) -> str:
    """The engine's answer as `tessr system engine status` prints it (its lines): its pid only when it is a number in
    this client's pid space."""
    pid = (str(payload["pid"]) if payload["pid_space"] == pid_space()
           else "not shown: the engine runs in another pid space")
    rows = (("pid", pid),
            ("version", f"{payload['engine_version']}, API {payload['api']}, build {payload['build'][:BUILD_HEX]}"),
            ("started", f"{payload['started']}, up {duration(payload['up_seconds'])}"),
            ("stops", f"after {duration(payload['idle_seconds'])} with no request; the next command starts it again"),
            ("log", payload["log"]),
            ("kept", _kept_text(**payload["kept"])),
            ("native", _native_text(payload["in_python"])))
    return "\n".join([f"engine running for {payload['worktree']}", *(f"  {label:<10}{value}" for label, value in rows)])


def _kept_text(proof: str | None, why: str | None) -> str:
    """What proved the answer of the last `find`, `brief` or hint, as the line `kept` says it (ADR-15.2.4)."""
    return "nothing asked yet" if proof is None else f"not kept: {why}"


def _native_text(in_python: dict[str, str]) -> str:
    """The parts that run native, or `none`, then each part that runs in Python with its reason (ADR-3.2.1)."""
    native = ", ".join(part for part in NATIVE_PARTS if part not in in_python) or "none"
    python = ", ".join(f"{part} ({in_python[part]})" for part in NATIVE_PARTS if part in in_python)
    return f"{native}; in Python: {python}" if python else native


def duration(seconds: float) -> str:
    """A duration as `tessr system engine status` writes it: `seconds` rounded down to an integer n, then the first
    rule that applies: under 60, `<n> s`; under 3 600, minutes then seconds; under 86 400, hours then minutes; else
    days then hours; a second part that is zero is left out (`10 min`, `1 d`)."""
    whole = int(seconds)
    if whole < 60:
        return f"{whole} s"
    if whole < 3600:
        parts = ((whole // 60, "min"), (whole % 60, "s"))
    elif whole < 86400:
        parts = ((whole // 3600, "h"), (whole % 3600 // 60, "min"))
    else:
        parts = ((whole // 86400, "d"), (whole % 86400 // 3600, "h"))
    return " ".join(f"{count} {unit}" for count, unit in parts if count)


INIT_STEPS = {"draft": "init", "validate": "setup validate", "converge": "setup converge", "hooks": "setup hooks"}
"""Each step of `tessr init`'s chain (ADR-26.2.3), by the command whose text prints its answer: the draft by `init`'s
own, every other by the `tessr setup` step that runs it alone."""
MCP_LINES = {
    "written": "[mcp] admits claude-code once this commit lands on {branch}",
    "declared": "",
    "withheld": "[mcp] does not list claude-code: the plugin's MCP server is refused until mcp.clients lists it",
    "deferred": "[mcp] not written: .tessera/registries.toml differs from {branch}; run tessr setup agents again once "
                "that change lands",
}
"""What `tessr setup agents` says of its `[mcp]` answer after the plugin's load lines (ADR-26.2.12), `{branch}` the
default branch; nothing for `declared`."""
PLAN_QUESTIONS = "init would ask, and this plan takes each default in brackets:"
PLAN_NOTHING = "would write nothing: no registry declared"
"""What `init --plan` prints in place of the bytes when the run taking its defaults would write nothing and refuse
`E-INIT-EMPTY` (ADR-26.2.21), before that refusal's `next:`."""
"""The line before the questions `init --plan` lists (ADR-26.2.24.3): the project's name, its scope, where each
Registry lives, each indented as the terminal's own lines are not, so the plan shows its owner every choice."""
AGENTS_GLOSS = "for coding agents: instructions, skills and the Claude Code plugin"
"""What `tessr init` says, on the line before its last `next:`, of the `tessr setup agents` that line names
(ADR-26.2.3): the `next:` holds the command alone, runnable as pasted."""


def _debt_questions(debt: dict[str, Any] | None, subject: str) -> list[str]:
    """The debt a plan prints (ADR-26.2.25.4): `debt: not computed: ` and the stop's cause, rendered from the record's
    `stop`, `wrapped` and `wrapped_next`, when it could not be computed (ADR-26.2.25.2, `wire.debt_unjudged_line`):
    the stop and what it found, or the finding it wraps, or the first of several, the others counted and routed to;
    else, when a unit holds a finding, the debt line, then each unit's question with its default, in the order asked,
    each followed by the line of each of its files that stays an unregistered candidate (ADR-26.2.24.7)."""
    if debt is None:
        return []
    if not debt["computed"]:
        return [wire.debt_unjudged_line(debt)]
    if not debt["units"]:
        return []
    return [wire.debt_stake_line(subject, debt["units"]),
            *(line for unit in debt["units"] for line in (wire.debt_question(unit), *wire.debt_candidate_lines(unit)))]


def _numbering_line(item: dict[str, Any]) -> str:
    """`init`'s line for a Registry the draft declares whose prefix the working tree numbers another way (ADR-2.2):
    what shows it, and that its first mint is refused until those records are numbered in it or classified."""
    return (f"another numbering of {item['prefix']}: {visible(item['found'])}; tessr mint {item['registry']} refuses its first "
            "grant until they are numbered in it, or listed in citations.history or citations.exclude")


def _off_template_line(proposal: dict[str, Any]) -> str:
    """`init`'s line for a Registry it drafts with `candidates = "named"` whose folder holds files that state its prefix
    off its template (ADR-26.2.21, RUL-183.2): how many, the first named, and that `tessr check` refuses each with its
    rename."""
    files = proposal["off_template"]
    return (f"off the template: {quantity(len(files), 'file states', 'files state')} {proposal['prefix']} and "
            f"{proposal['template']} does not name {'it' if len(files) == 1 else 'them'} ({files[0]}"
            f"{' …' if len(files) > 1 else ''}); tessr check refuses each with its rename")


def _strict_line(proposal: dict[str, Any], plan: bool = False) -> str:
    """`init`'s line for a Registry its draft makes `strict` (ADR-7.2, ADR-26.2.21): what shows another numbering of
    its prefix, and how to read every padding again; `would draft` under `--plan` (`plan`)."""
    prefix = proposal["prefix"]
    return (f'{"would draft" if plan else "drafted"} cite_policy = "strict" for {proposal["registry"]}: the tree holds '
            f"another numbering of {prefix} ({proposal['shown']}), so a padded id is refused, never read as {prefix}'s; "
            'set cite_policy = "relaxed" to read every padding')


def _undeclared_line(proposal: dict[str, Any], plan: bool = False) -> str:
    """`init`'s line for a folder it does not declare (ADR-26.2.21): a numbered folder it does not recognise, with the
    `tessr setup declare` that declares it, or, answered at a terminal, the exclusion the draft holds for it or
    judged as it stands; the numbered records at the repository root, with their move into a
    folder and its declaration; one whose titles number a drafted prefix a second time, with the exclusion
    the draft holds for it, `would exclude:` under `--plan` (`plan`), or, answered `judge`, judged as it stands; a
    folder recognised as a key the draft declares elsewhere, with why."""
    if proposal["reason"] == "second-numbering":
        if proposal["exclude"] is None:
            return f"judged as it stands: {proposal['path']}"
        return (f"{'would exclude' if plan else 'excluded'}: {proposal['path']} holds "
                f"{quantity(proposal['numbered'], 'numbered document', 'numbered documents')} titled under "
                f"{proposal['prefix']}, the prefix of {proposal['registry']} at {proposal['at']}: "
                f'"{proposal["exclude"]}" is in citations.exclude')
    if proposal["reason"] == "root":
        stated = f" ({proposal['prefix']})" if proposal["prefix"] is not None else ""
        return (f"not declared: the repository root holds "
                f"{quantity(proposal['numbered'], 'numbered document', 'numbered documents')}{stated}, and one "
                f"folder holds one Registry, beside another prefix's records; move them into a folder and declare it: "
                f"{proposal['command']}")
    if proposal["reason"] == "numbered" and "command" not in proposal:
        if proposal["exclude"] is None:
            return f"judged as it stands: {proposal['path']}"
        return (f"excluded: {proposal['path']} holds "
                f"{quantity(proposal['numbered'], 'numbered document', 'numbered documents')}: "
                f'"{proposal["exclude"]}" is in citations.exclude')
    if proposal["reason"] == "numbered":
        return (f"not declared: {proposal['path']} holds "
                f"{quantity(proposal['numbered'], 'numbered document', 'numbered documents')}: {proposal['command']}")
    return f"not declared: {proposal['registry']} at {proposal['path']} ({proposal['reason']})"


def _init_step(step: dict[str, Any], held: bool, colour: _Colour, verbose: bool) -> str:
    """One step of `init`'s chain as its own command prints it, but its `next:` where it is `held` to the end."""
    answer = step["answer"]
    return _human(INIT_STEPS[step["step"]], {**answer, "next": None} if held else answer, colour.out, verbose)


def _init_printed(payload: dict[str, Any], colour: _Colour, verbose: bool = False, printed: int = 0) -> int:
    """`tessr init`'s chain (ADR-26.2.3) as text: each step's answer as its own command prints it, in order, the
    convergence's and the hooks' but their `next:`; then, for a draft refused, the folders it did not declare, and the
    refusal that stopped the chain on standard error, the exit its code's; else, when the chain ran past the draft and the answer names one, its `next:` last: the commit of `.gitattributes`
    the convergence names (ADR-26.2.18), else `tessr setup agents` after its gloss. A draft that ends the chain prints
    its own `next:`. Under `--plan` (ADR-26.2.24.3), after the steps, the Global registry no step creates, under the
    line that says when the run would (`once … lands on <ref>`), with the names it would bind; then the configuration
    line the convergence's plan prints, held to the end; and no `next:`. The first `printed` steps stand already before
    the question a terminal was asked (`_started`). The registries whose Ledger waits (ADR-2.2) are its `notice[ledger]`,
    before the last `next:`, or last where the chain has none."""
    steps = payload["steps"]
    landing = len(steps) == 2 and steps[1]["step"] == "hooks"
    configured = None
    for step in steps[printed:]:
        answer = step["answer"]
        held = step["step"] in ("converge", "hooks") or step["step"] == "draft" and landing and answer.get("drafted")
        if step["step"] == "converge" and answer.get("plan"):
            answer, configured = {key: value for key, value in answer.items() if key != "configuration"}, answer
        print(_init_step({**step, "answer": answer}, held, colour, verbose))
    created = payload.get("creation")
    if created is not None:
        print("\n".join([f"once {REGISTRIES_FILE} lands on {created['lands_on']}, tessr init {CONVERGED['init-ledger'][1]} "
                         f"{created['registry']}", *_creation_lines(created["names"])]))
    if configured is not None:
        print(f"configuration: {_configured(configured)}")
    for proposal in payload.get("proposals", []):
        print(_undeclared_line(proposal))
    if "error" in payload:
        sys.stdout.flush()
        print(colour.errors(rendered(payload["error"], "tessr init")), file=sys.stderr)
        return payload["exit"]
    if landing:
        print("\n".join([*_further(steps[0]["answer"]), colour.out.next(payload["next"])]))
        return EXIT_OK
    for item in payload.get("not_adopted", ()):
        if item.get("included"):
            print(f"not adopted: {item['path']}, which {item['registry']}'s include lists, states no number; its "
                  "adoption gives it the next one")
            continue
        if "holds" in item:
            print(unread_line("not adopted:", item["folder"], item["template"], list(zip(item["files"], item["holds"]))))
            print(colour.out.next(item["next"], "  "))
            continue
        files, one = item["files"], len(item["files"]) == 1
        print(f"not adopted: {quantity(len(files), 'file', 'files')} of {item['folder']} {'is' if one else 'are'} not "
              f"numbered ({files[0]}{'' if one else ' …'}); if {'it is not a record' if one else 'they are not records'}"
              ', declare candidates = "named"')
    notice = payload.get("notice")
    if notice is not None:
        head, newline, rest = rendered(notice).partition("\n")
        said = head.replace(f"error[{notice['code']}]", colour.out.notice("ledger"), 1)
        print(said + newline + colour.out.next(notice["next"], "  "))
    if payload["next"] is not None and steps[-1]["step"] != "draft" and (notice is None
                                                                         or payload["next"] != notice["next"]):
        if payload["next"] == AGENTS_NEXT:
            print(AGENTS_GLOSS)
        print(colour.out.next(payload["next"]))
    return EXIT_OK


def _shown(payload: dict[str, Any], selection: _Selection | None) -> list[dict[str, Any]]:
    """The findings a text `check` prints: every one, or those `selection` selects by code and by located path."""
    errors = payload["errors"]
    if selection is None:
        return errors
    return [error for error, path in zip(errors, payload["paths"]) if selection.selects(error["code"], path)]


def _verdict(payload: dict[str, Any], shown: int | None = None) -> str:
    """`check`'s verdict (ADR-26.2.13): `✓ 0 findings` on exit 0; else the findings counted, each once, and the files
    the engine counted for them (`VERDICT_FILES`), `cannot judge: ` before them on exit 2; ` in <m> files` is left out
    when no file is counted. A parenthesis ends the line, its clauses joined by `; `: the unfinished findings the working
    tree allows and a commit refuses (ADR-8.2), ` (<d> unfinished findings, which a commit refuses)`; then, when the run
    judged untracked candidates (ADR-26.2.17), `<u> untracked files checked`. With no finding and `<d>` unfinished
    ones, the exit is 1 and the line `<d> unfinished findings in <m> files, which a commit refuses`, `<m>` their
    distinct paths, its parenthesis the untracked clause alone: `✓ 0 findings` is printed only where a commit of those
    bytes passes. With `shown`, the findings `--code` and `--path` print, `, <k> shown` follows the count
    (ADR-32.2.10)."""
    unfinished, judged = payload.get("unfinished", []), payload.get("untracked_judged", [])
    untracked = [f"{quantity(len(judged), 'untracked file', 'untracked files')} checked"] if judged else []
    if unfinished and not payload["errors"]:
        files = payload.get("unfinished_files", 0)
        return (quantity(len(unfinished), "unfinished finding", "unfinished findings")
                + (f" in {quantity(files, 'file', 'files')}" if files else "") + ", which a commit refuses"
                + (f" ({untracked[0]})" if untracked else ""))
    clauses = ([f"{quantity(len(unfinished), 'unfinished finding', 'unfinished findings')}, which a commit refuses"]
               if unfinished else []) + untracked
    clause = f" ({'; '.join(clauses)})" if clauses else ""
    if payload["exit"] == EXIT_OK:
        return VERDICT_PASSED + clause
    files = payload["files"]
    counted = quantity(len(payload["errors"]), "finding", "findings") + (
        f" in {quantity(files, 'file', 'files')}" if files else "") + (f", {shown} shown" if shown is not None else "")
    return (counted if payload["exit"] == EXIT_REFUSED else f"cannot judge: {counted}") + clause


def _reader_left(descriptor: int) -> None:
    """The reader of `descriptor`, a standard stream's, closed it (`tessr check | head -1` reads one line): what is
    left to print on it goes nowhere, and the run goes on to its exit."""
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, descriptor)
    os.close(devnull)


def _print(payload: dict[str, Any], command: str, as_json: bool, colour: _Colour, *told: Any, **asked: Any) -> int:
    """`_printed`, then what the answer says it leaves out (`_notice_unread`)."""
    code = _printed(payload, command, as_json, colour, *told, **asked)
    _notice_unread(payload, colour)
    return code


def _printed(payload: dict[str, Any], command: str, as_json: bool, colour: _Colour, verbose: bool = False,
             selection: _Selection | None = None, changed: bool = False, debt: bool = False) -> int:
    """`payload`, the answer to `command` (its path, `fix renumber`), printed: as JSON, a refusal on standard error, or
    its text, a stamped command's stamp in full under `verbose`, and `fix --plan`'s always (ADR-26.2.20); the exit
    code. `check` prints the findings on standard error and the rest on standard output, `fix --plan` its plan alone
    (AC-368), and both exit with the judgement's code; `check` prints its verdict first, written before any finding
    (ADR-26.2.13), and with a `selection` (`--code`, `--path`) only the findings it selects, the verdict counting them
    as `, <k> shown` (ADR-32.2.10); `fix` exits 0 when it left no finding, else 1 (ADR-26.2.5). A text holds nothing from
    outside that a terminal obeys (`shown_answer`)."""
    given, payload = payload, payload if as_json else shown_answer(payload)
    if command == "fix" and "error" not in payload and not payload["plan"]:
        if as_json:
            print(canonical_json(payload).decode("utf-8"))
        else:
            print(_text(command, payload, colour.out))
        plan = payload["fix_plan"]
        return EXIT_OK if plan["not_planned"] == 0 and not plan.get("outside_left") else EXIT_REFUSED
    if command == "init" and "steps" in payload and not as_json:
        return _init_printed(payload, colour, verbose)
    if command in ("check", "fix") and "error" not in payload:
        if as_json:
            print(canonical_json(payload).decode("utf-8"))
        else:
            shown = _shown(given, selection) if command == "check" else []
            if command == "check":
                print(colour.out.span(GREEN if payload["exit"] == EXIT_OK else RED,
                                      _verdict(payload, None if selection is None else len(shown))), flush=True)
            if shown and "outcome_held" in payload:
                print(outcome_notice(payload["outcome_held"], colour.out), flush=True)
            if shown:
                print(colour.errors(rendered(shown, CHECK_SUGGESTS)), file=sys.stderr)
            if command == "check" and payload.get("unfinished"):
                print(colour.errors("\n".join(unfinished_notice(error, colour.err) for error in payload["unfinished"])),
                      file=sys.stderr)
            if command == "check" and debt and payload.get("debt"):
                print(colour.errors("\n".join(debt_notice(error) for error in payload["debt"])), file=sys.stderr)
            if command == "check" and payload.get("debt_grown", {}).get("files"):
                print("\n".join(debt_grown_notice(payload["coordinate"], item, colour.err)
                                for item in payload["debt_grown"]["files"]), file=sys.stderr)
            if command == "check":
                for notice in rewrite_notices(payload.get("rewritten", {}), colour.out):
                    print(notice)
            if payload.get("drafts") is not None:
                print(draft_notice(payload["drafts"], colour.out))
            for item in payload.get("unfollowed", []):
                print(move_notice(payload["branch"], item, payload.get("default_branch"), colour.out) if "id" in item
                      else landing_notice(payload["branch"], item, colour.out))
            for item in payload.get("held_shapes", []):
                print(held_shape_notice(item, colour.out))
            for item in payload.get("name_notices", []):
                print("tessr: " + "\n".join(name_notice_lines(item, colour.out)))
            for item in payload.get("retitled", []):
                print("tessr: " + "\n".join(title_notice_lines(item, colour.out)))
            for item in payload.get("old_lines", []):
                print(old_line_notice(item, colour.out))
            if "lines_again" in payload:
                print(lines_again_notice(payload["lines_again"], colour.out))
            if "sync" in payload:
                print(sync_notice(payload["sync"]["count"], colour.out))
            if "adopt" in payload:
                print(adopt_notice(payload["adopt"]["count"], colour.out))
            if "moves" in payload:
                print("tessr: " + "\n".join(moves_notice_lines(payload["moves"], colour.out)))
            if "repair" in payload:
                print(config_notice(payload["repair"], colour.out))
            if "first" in payload and payload["exit"] == EXIT_OK:
                print(first_config_notice(payload["first"], colour.out))
            for item in payload.get("horizon", []):
                print(horizon_notice(item, colour.out))
            for notice in scope_notices(payload, colour.out):
                print(notice)
            for notice in [*behind_notices(payload, colour.out), *missing_notices(payload, colour.out)] \
                    if command == "check" else []:
                print(notice)
            how = None if command != "check" or changed or "debt" not in payload else LISTED if debt else COUNTED
            text = _human("check", payload, colour.out, verbose or command == "fix", how)
            for notice in names_notices(payload, text, colour.err) or (
                    unread_names(payload, colour.err) if command == "check" else []):
                print(notice, file=sys.stderr)
            print(text)
            for line in floor_notices(shown_answer(payload), colour.out):
                print(line)
        return payload["exit"]
    if as_json:
        print(canonical_json(payload).decode("utf-8"))
    elif "error" in payload:
        print(colour.errors(rendered(payload["error"], f"tessr {command}")), file=sys.stderr)
    elif command == "system engine stop":
        print("engine stopped")
    else:
        text = _human(command, payload, colour.out, verbose)
        if text:
            print(text)
        if command in ("system fetch", "sync"):
            for item in payload.get("scopes", ()):
                if not item["fetched"]:
                    print(scope_fetch_notice(item, colour.out))
        if command in ("resolve", "brief"):
            for notice in scope_notices(payload, colour.out):
                print(notice)
        for line in [*([*behind_notices(payload, colour.out), *missing_notices(payload, colour.out)]
                       if command == "status" else []),
                     *floor_notices(payload, colour.out), *held_by_name_lines(payload)]:
            print(line)
        for line in [*passed_lines(payload, colour.err),
                     *names_notices(payload, text, colour.err)]:
            print(colour.errors(line), file=sys.stderr)
        if "refusal" in payload:
            print(colour.errors(rendered(payload["refusal"], f"tessr {command}")), file=sys.stderr)
    return payload.get("exit", EXIT_OK) if "error" in payload or "refusal" in payload else EXIT_OK


def _utf8_streams() -> None:
    """Standard output and error written as UTF-8 with LF line ends whatever the locale, so a title outside the
    locale's code page prints and a piped `--json` is UTF-8 on every OS (a piped title outside cp1252 raised
    `UnicodeEncodeError` on Windows 11, CPython 3.12.10, surveyed 2026-10-28)."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors=stream.errors, newline="\n")


PROTOCOL_STREAMS = (["system", "lsp"], ["system", "mcp"])
"""The commands whose standard output is a protocol's stream (`tessr system lsp`, `tessr system mcp`): a client that
leaves is the door's own end, which the door reads, so their output is written as it is."""


def _reader_may_leave() -> None:
    """Standard output and standard error, each when it is the process's own descriptor, written through
    `_ReaderMayLeave`, so a reader that stops reading (`tessr brief ADR-26 | head -1`, `tessr check 2>&1 | head -1`)
    drops what is left at whatever write it leaves, never a traceback, and the exit stays the run's. Python opens a
    descriptor in one of two layouts, and both are wrapped: buffered, the default; and unbuffered, under `python -u`
    or `PYTHONUNBUFFERED`, where the text layer writes each print straight to the descriptor, with no buffer between
    them."""
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name)
        if type(stream) is not io.TextIOWrapper:
            continue
        buffered = type(stream.buffer) is io.BufferedWriter and type(stream.buffer.raw) is io.FileIO
        if not buffered and type(stream.buffer) is not io.FileIO:
            continue
        stream.flush()
        raw = _ReaderMayLeave(stream.fileno(), "w", closefd=False)
        setattr(sys, name, io.TextIOWrapper(io.BufferedWriter(raw) if buffered else raw, encoding="utf-8",
                                            errors=stream.errors, newline="\n",
                                            line_buffering=stream.line_buffering, write_through=not buffered))


class _ReaderMayLeave(io.FileIO):
    """A standard stream's descriptor, written as it is until its reader closes it (`tessr brief ADR-26 | head -1`):
    then what is left to print on it goes nowhere (`_reader_left`), whichever print or flush meets the closed pipe,
    and the run goes on to its exit, which stays the run's; standard output's reader leaving leaves the findings on
    standard error. A write that met the closed pipe reports its bytes written, so no buffer above it holds them for
    a second attempt. A closed pipe is `BrokenPipeError` on POSIX; on Windows a write to a pipe whose reader closed
    it fails `ERROR_NO_DATA`, which the C runtime gives Python as `EINVAL` (`OSError [Errno 22]`, Windows 11, CPython
    3.12.10), or `ERROR_BROKEN_PIPE`, its `EPIPE`."""

    def write(self, data: Any) -> int:
        try:
            return super().write(data)
        except OSError as exc:
            if not _closed_pipe(exc):
                raise
            _reader_left(self.fileno())
            return len(memoryview(data))


def _closed_pipe(exc: OSError) -> bool:
    """Whether a write failed with `exc` because the reader of its pipe closed it (`_ReaderMayLeave`)."""
    import errno

    return isinstance(exc, BrokenPipeError) or (os.name == "nt" and exc.errno == errno.EINVAL)


@dataclass(frozen=True)
class _Colour:
    """The paint of each stream: decided once, in this process, from the command line, the environment and
    the stream. Standard output's text is painted as it is rendered (`out`); the refusals and findings on standard
    error, rendered in the one message shape, are painted after (`errors`)."""

    out: _Paint
    err: _Paint

    @classmethod
    def decided(cls, flag: str) -> _Colour:
        return cls(_Paint(_coloured(sys.stdout, flag)), _Paint(_coloured(sys.stderr, flag)))

    @classmethod
    def hooked(cls) -> _Colour:
        """The commit hook's colour: it takes no `--color`, and prints its run's two streams as one, so
        both are painted only when both are coloured by the rules of `auto`. Under git, both are git's standard
        error; when either is a pipe or a file, the hook's bytes are the plain ones."""
        on = _coloured(sys.stdout, "auto") and _coloured(sys.stderr, "auto")
        return cls(_Paint(on), _Paint(on))

    def read_from(self, top: str | None) -> _Colour:
        """These paints for a reader who stands elsewhere than at `top` (`_elsewhere`)."""
        return _Colour(replace(self.out, top=top), replace(self.err, top=top))

    def errors(self, text: str) -> str:
        """Refusals and findings on standard error: each `error[<CODE>]` label red, each `next:` line's text bold and
        its commands run from the top."""
        if not self.err.on and self.err.top is None:
            return text
        text = ERROR_LABEL.sub(lambda match: f"tessr: {self.err.span(RED, match.group(1))}", text)
        return ERROR_NEXT.sub(lambda match: self.err.next(match.group(1), "  "), text)


NO_COLOUR = _Colour(UNPAINTED, UNPAINTED)


def _coloured(stream: Any, flag: str) -> bool:
    """The first rule that applies: `--color=always` or `never`; `NO_COLOR` set and not empty; `TERM=dumb`;
    then whether `stream` is a terminal, on Windows one whose virtual terminal processing turns on. `FORCE_COLOR` is
    not read."""
    if flag != "auto":
        return flag == "always"
    if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb" or not stream.isatty():
        return False
    return sys.platform != "win32" or _virtual_terminal(stream)


def _virtual_terminal(stream: Any) -> bool:
    """Whether the Windows console behind `stream` processes escape sequences, turned on here when it can be."""
    import ctypes
    import msvcrt

    enable = 0x0004  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = msvcrt.get_osfhandle(stream.fileno())
    mode = ctypes.c_uint32()
    if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
        return False
    return bool(mode.value & enable) or bool(kernel32.SetConsoleMode(handle, mode.value | enable))


def _color_flag(parser: _Parser) -> str:
    """The `--color` argparse read from the command line `parser` last parsed, whether that parse succeeded or was
    refused: the command's namespace holds the default `auto` until argparse takes a `--color`, written in full or as
    an abbreviation argparse resolves. A refusal before argparse reached it leaves `auto`."""
    found = _after(parser)
    return getattr(found[0].parsed, "color", "auto") if found is not None else "auto"


def _colour_of(parser: _Parser) -> _Colour:
    """The colour of the text output of the command line `parser` last parsed: none for a command line that serves a
    protocol (`_serves`); the commit hook's (`_Colour.hooked`) for the hook's command, a command the table declares
    `prints=False` with no subcommand, its refusals included; else by `--color` as argparse read it (`_color_flag`).
    Under `--json` nothing is painted: the answer and a refusal are JSON."""
    if _serves(parser):
        return NO_COLOUR
    found = _after(parser)
    if found is not None and found[0].declared is not None and not found[0].declared.prints \
            and not found[0].declared.subcommands:
        return _Colour.hooked()
    return _Colour.decided(_color_flag(parser))


def _json_written(words: tuple[str, ...] | list[str]) -> bool:
    return "--json" in (words[:words.index("--")] if "--" in words else words)


def uninstalled(missing: Uninstalled) -> TesseraError:
    """`E-INSTALL` (ADR-3.2): a copy of the package that was never installed states no version, and its first command
    refuses, exit 2, at the package directory."""
    return fail("E-INSTALL", missing.directory.as_posix(), "this copy of tessr was never installed, so it has no "
                "version", "an installed package", "a copy of the package with no metadata",
                "install it: pip install <the project directory>; for a checkout you edit: pip install -e <the project directory>")


SHELLS = ("bash", "zsh", "fish")
"""The shells `tessr system completion` prints a script for (ADR-31.2.2)."""
LOADING = {
    "bash": "grep -qxF 'source <(tessr system completion bash)' ~/.bashrc || echo 'source <(tessr system completion "
            "bash)' >> ~/.bashrc && source <(tessr system completion bash)",
    "zsh": "grep -qxF 'source <(tessr system completion zsh)' ~/.zshrc || echo 'source <(tessr system completion "
           "zsh)' >> ~/.zshrc && source <(tessr system completion zsh)",
    "fish": "mkdir -p ~/.config/fish/completions && tessr system completion fish > "
            "~/.config/fish/completions/tessr.fish",
}
"""The line that loads each shell's script, run as printed and twice harmlessly (ADR-31.2.9)."""
HELP = "help"
"""The word that prints a help (ADR-26.2.2): alone, the short help; with `--all`, every command and subcommand; with
the words of a command, what `tessr <command>… -h` prints."""


VERSION = "--version"
"""The one option written before any command (ADR-26.2.16): it prints the version and the build, and takes nothing
else."""
HOOK_READS = frozenset({"status", "check", "brief", "resolve"})
"""The reads that name `tessr setup hooks` in a clone with no pre-commit hook, on a terminal only (ADR-26.2.16)."""
HOOK_WRITES = frozenset({"mint", "sync", "adopt", "relink", "fix", "fix renumber", "fix confirm", "fix name",
                         "setup agents", "registry move", "registry migrate"})
"""The commands that write what a commit will carry, which name `tessr setup hooks` in a clone with no pre-commit hook
whether or not standard error is a terminal, and on a terminal only under `--plan`, which writes nothing
(ADR-26.2.24.5)."""
HOOK = "pre-commit"
UNHOOKED = "no pre-commit hook: its commits are not checked"
UNTOLD = "no post-rewrite hook: what a rebase moves is not checked"


def _refused_early(refused: TesseraError, words: list[str]) -> int:
    """A refusal of a command line read before the parser: as JSON under `--json`, else on standard error."""
    if "--json" in words:
        print(canonical_json({"error": refused.to_json(), "exit": refused.exit_code}).decode("utf-8"))
    else:
        print(_Colour.decided("auto").errors(str(refused)), file=sys.stderr)
    return refused.exit_code


GIVES = frozenset({"adopted", "also", "bound", "mappings", "names"})
"""The lists of an answer whose items each hold, as `id`, a number that the act gave or bound."""


def _ids_given(answer: dict[str, Any]) -> list[str]:
    """The ids that the answer of an act names as given, in its order, each once."""
    def within(value: Any, gives: bool) -> Iterator[str]:
        if isinstance(value, dict):
            if gives and isinstance(value.get("id"), str):
                yield value["id"]
            for key, held in value.items():
                yield from within(held, key in GIVES)
        elif isinstance(value, list):
            for item in value:
                yield from within(item, gives)

    return list(dict.fromkeys(within(answer, True)))


HOOKS_THAT_ADOPT = frozenset({"system pre-commit", "system pre-merge-commit"})
"""The commands that git runs, and nobody types, whose one act is `tessr adopt`'s."""


def _act_done(act: str, answer: dict[str, Any]) -> str:
    """What the engine had answered of `act`, for the refusal that takes the place of its answer."""
    if "error" in answer:
        errors = answer["error"] if isinstance(answer["error"], list) else [answer["error"]]
        return f"the engine refused {act}, {', '.join(dict.fromkeys(error['code'] for error in errors))}"
    ids = _ids_given(answer)
    return f"{act} was done" + (f", for {', '.join(ids)}" if ids else "")


def _broken(broken: deal.ContractError, words: list[str], acts: list[tuple[str, dict[str, Any]]]) -> int:
    """A contract that broke in this process: a defect of tessr, refused as the engine refuses one of its own. It says what the
    engine had answered of `acts`, so that nobody runs one twice."""
    called = broken.__traceback__
    while called.tb_next is not None and not called.tb_next.tb_frame.f_globals["__name__"].startswith(deal.__name__):
        called = called.tb_next
    where = f"{called.tb_frame.f_globals['__name__']}, line {called.tb_lineno}"
    return _refused_early(fail(
        "E-ENGINE-INTERNAL", "tessr", "the command failed unexpectedly", "a completed operation",
        f"a contract broken in {where}: {broken.message}; " + (
            "; ".join(dict.fromkeys(_act_done(*act) for act in acts)) or "the engine had answered no act"),
        "report this defect; do not run again an act that was done: tessr status && git status" if acts
        else "report this defect"), words[:words.index("--")] if "--" in words else words)


def _version(words: list[str]) -> int:
    """`tessr --version` (ADR-26.2.16): `tessr <version>, build <12 hex>`, the version and the build `tessr system
    engine status` prints, read from this process's package alone: no repository, no engine, no git."""
    if len(words) > 1:
        return _refused_early(_usage(f"tessr {VERSION}", f"{VERSION} takes nothing else", f"tessr {VERSION}",
                                     operand(words[1]), help_of="tessr"), words)
    try:
        print(f"tessr {product_version()}, build {build_digest()[:BUILD_HEX]}")
    except Uninstalled as missing:
        return _refused_early(uninstalled(missing), words)
    return EXIT_OK


def _unhooked(command: str, args: argparse.Namespace, payload: dict[str, Any], worktree: Path) -> str | None:
    """What this run says before it names `tessr setup hooks` after its output (ADR-26.2.16, ADR-26.2.24.5): a command of
    `HOOK_WRITES` that wrote, whatever standard error is; one of `HOOK_READS`, `check` not on the staged tree, or of
    `HOOK_WRITES` under `--plan`, with standard error a terminal; never under `--json` or after a refusal; `UNHOOKED` in
    a clone where git runs no `pre-commit` file, or one of a folder that Windows and git take for two
    (`hooksfolder.hook_path`), `UNTOLD` in one whose pre-commit hook is Tessera's and which has no post-rewrite hook, as an
    earlier build left it (ADR-26.2.18). None otherwise, and where git does not tell that folder, the act being done, or
    where root leaves it alone (ADR-3.2.2). The line is the CLI door's: no engine request carries it."""
    if args.json or "error" in payload or command not in HOOK_READS | HOOK_WRITES:
        return None
    wrote = command in HOOK_WRITES and not getattr(args, "plan", False)
    if not wrote and not is_terminal(sys.stderr):
        return None
    if command == "check" and args.tree == "staged":
        return None
    from ..foundation import hooksfolder, ownfiles

    try:
        hook = hooksfolder.hook_path(Git(worktree), HOOK)
    except hooksfolder.TwoFolders:
        return UNHOOKED
    except TesseraError:
        return None
    if beyond(hook):
        return None
    if not (clonefiles.is_file(hook) or clonefiles.is_link(hook)):
        return UNHOOKED
    told = hook.with_name(wire.POST_REWRITE)
    if clonefiles.is_file(told) or clonefiles.is_link(told):
        return None
    try:
        script = ownfiles.configured(worktree, hook)
    except TesseraError:
        return None
    return UNTOLD if script is not None and script.startswith(b"#!/bin/sh\n# Tessera pre-commit hook") else None


def _notice_unread(payload: dict[str, Any], colour: _Colour) -> None:
    """`notice[unread]` on standard error, after standard output is flushed (ADR-40.2.5): one for each file
    the answer leaves out because a reader failed on it, then for the first `UNREAD_NAMED` older versions of one, and the
    count of the others."""
    files = payload.get("unread_files", [])
    if files and not sys.stdout.closed:
        sys.stdout.flush()
    said = [f"{visible(item['path'])}: {visible(item['reason'])}; this answer leaves it out"
            for item in files if item["commit"] is None]
    older = [f"{visible(item['path'])} at {item['commit'][:12]}: {visible(item['reason'])}; what it would have shown is "
             "not checked" for item in files if item["commit"] is not None]
    said += older[:UNREAD_NAMED]
    if len(older) > UNREAD_NAMED:
        said.append(f"and {len(older) - UNREAD_NAMED} more (--json lists every one)")
    for line in said:
        print(f"tessr: {colour.err.notice('unread')}: {line}", file=sys.stderr)


UNREAD_NAMED = 5
"""How many older versions `notice[unread]` names."""


def _notice_hook(command: str, args: argparse.Namespace, payload: dict[str, Any], worktree: Path,
                 colour: _Colour) -> None:
    """`notice[hook]` on standard error, after standard output is flushed, when `_unhooked` says this run names it. The
    command has done its work: a hook or a clone that cannot be read gives no notice, and never another exit."""
    try:
        said = _unhooked(command, args, payload, worktree)
    except (OSError, TesseraError):
        return
    if said is not None:
        sys.stdout.flush()
        print(_hook_notice(said, colour.err), file=sys.stderr)


def foreign_hook_notice(path: str, paint: _Paint, lost: dict[str, dict[str, Any]] | None = None,
                        crlf: bool = False, stops: dict[str, dict[str, Any]] | None = None) -> str:
    """What `tessr setup hooks`, and every step that installs the hooks, prints at a hook Tessera did not write whose
    lines do not carry the gate's verdict (ADR-26.2.18): it is kept, and the notice names why and the one edit. A
    hook holding a carriage return, which git cannot run as written (`crlf`); a gate line that is not the hook's first
    command in an exact form (`lost`), named by its `line` and `runs` alone, the hook never read again; one that ends the
    hook at a finding, with commands below it (`stops`); else the line that runs the gate from that hook or its
    manager."""
    item = (lost or {}).get(path)
    if crlf:
        return (f"tessr: {paint.notice('hook')}: {path}: its lines end in CR LF, which the shell cannot run as written\n"
                f"{paint.next(wire.HOOK_CRLF_NEXT, '  ')}")
    hook = PurePosixPath(path).name
    if item is not None:
        return (f"tessr: {paint.notice('hook')}: {path}:{item['line']}: this line runs {item['runs']}, but only the "
                f"hook's first command, in an exact form, is known to run with its verdict\n"
                f"{paint.next(wire.hook_lost_next(hook), '  ')}")
    ending = (stops or {}).get(path)
    if ending is not None:
        return (f"tessr: {paint.notice('hook')}: {path}:{ending['line']}: this line ends the hook at a finding, and the "
                f"commands below it do not run\n{paint.next(wire.hook_stops_next(hook), '  ')}")
    return (f"tessr: {paint.notice('hook')}: {path}: a {hook} hook Tessera did not write, and tessr cannot see whether "
            f"it runs {wire.hook_run(hook)}: {wire.HOOK_CHECKS[hook]} checked here only if it does\n"
            f"{paint.next(wire.hook_gate_next(hook), '  ')}")


def _hook_notice(said: str, paint: _Paint) -> str:
    return (f"tessr: {paint.notice('hook')}: this clone has {said}\n"
            f"{paint.next('tessr setup hooks', '  ')}")


def _pages(root: _Parser) -> list[Any]:
    """Every help page of a command, in the order of `tessr help --all`, each with what `tessr explain`'s `used by:`
    reads of it: its help before its examples, and its examples' expected outputs (ADR-32.2.7)."""
    from .manual import Page, entry_of

    pages = []
    pending = [root]
    while pending:
        parser = pending.pop(0)
        children = [parser.commands[name] for name in parser.commands]
        pending[:0] = children
        declared = parser.declared
        if declared is None or declared.subcommands and not declared.acts:
            continue
        title = parser.location()
        text = parser.painted_help(UNPAINTED)
        text = text[:text.index("\nexamples:\n") + 1] if "\nexamples:\n" in text else text
        entry = entry_of(title)
        outputs = [] if entry is None else ["\n".join([*example.stdout, *example.stderr]) for example in entry.examples]
        pages.append(Page(title, (text, *outputs)))
    return pages


def _explain(root: _Parser, word: str | None) -> int:
    """`tessr explain [<word>]` (ADR-32.2.7): read from the package alone, printed on standard output, the cases first:
    `cases` and an Address of the cases Registry; a word nothing defines, or an Address naming no case or no question,
    is refused `E-EXPLAIN-UNKNOWN` on standard error."""
    from ..foundation.words import found, shipped_words
    from .manual import code_text, explained_case, index_text, unknown, word_text

    every = shipped_words()
    if word is None:
        sys.stdout.write(index_text(every))
        return EXIT_OK
    case = explained_case(word)
    if isinstance(case, str):
        sys.stdout.write(case)
        return EXIT_OK
    if case is not None:
        print(_Colour.decided("auto").errors(str(case)), file=sys.stderr)
        return case.exit_code
    answer = found(word, every)
    if isinstance(answer, str):
        sys.stdout.write(code_text(answer))
        return EXIT_OK
    if answer is not None:
        sys.stdout.write(word_text(answer, _pages(root), every))
        return EXIT_OK
    refused = unknown(word, every, _is_command(root, word))
    print(_Colour.decided("auto").errors(str(refused)), file=sys.stderr)
    return refused.exit_code


def _is_command(root: _Parser, word: str) -> bool:
    """Whether the words of `word` name a command or a word that holds commands, as `tessr help <word>` reads them."""
    parser = root
    for each in word.split():
        if each not in parser.commands:
            return False
        parser = parser.commands[each]
    return parser is not root


FIX_VALUED = ("--color", "--was")
"""The options of `tessr fix` that take a value, which is no path operand."""


def _fix_operands(words: list[str]) -> tuple[list[str], list[str]]:
    """`tessr fix [<path>…]`'s paths (ADR-26.2.25.7) taken out of `words`, the command line, before the parser reads
    the rest: argparse reads `fix`'s first operand as its action. A first operand that is an action's word
    (`renumber`, `confirm`, `name`) is the action, and nothing is taken; else every operand of `fix` is a path, and
    `./name` names a file called as an action. Any other command line is returned whole, with no path."""
    if words[:1] != ["fix"]:
        return words, []
    actions = {sub.name for _, declared in COMMANDS for command in declared if command.name == "fix"
               for sub in command.subcommands}
    kept, paths = ["fix"], []
    rest = iter(words[1:])
    for word in rest:
        if word.startswith("-"):
            kept.append(word)
            value = next(rest, None) if word in FIX_VALUED else None
            if value is not None:
                kept.append(value)
            continue
        if not paths and word in actions:
            return words, []
        paths.append(word)
    return kept, paths


def _find_operands(words: list[str], parser: _Parser) -> list[str]:
    """`tessr find`'s command line with its operands, the Registry then the words, moved after its options, behind
    `--`: argparse reads the operands written before an option and refuses those written after it, and a query is
    typed with its words wherever they come (`tessr find adr --section 2 ledger`). An option keeps its value, by the
    parser's own declarations; a word after `--` is an operand as written. Any other command line is returned as it
    is."""
    if words[:1] != ["find"]:
        return words
    find = parser.commands["find"]
    kept, operands = ["find"], []
    at = 1
    while at < len(words):
        word = words[at]
        at += 1
        if word == "--":
            operands += words[at:]
            break
        if not find.dash_led(word):
            operands.append(word)
            continue
        kept.append(word)
        known = find.known(word)
        if known is not None and find.options[known[0]] and not known[1] and at < len(words):
            kept.append(words[at])
            at += 1
    return [*kept, "--", *operands] if operands else kept


def _helped(words: list[str]) -> list[str] | None:
    """`tessr help …` as the command line it stands for (ADR-26.2.2): `tessr help <command>…` is `tessr <command>…
    -h`, `tessr help frob` refused as `tessr frob` is; None for any command line that does not start with `help`."""
    if words[:1] != [HELP]:
        return None
    return [*words[1:], "-h"]


def main(argv: list[str] | None = None) -> int:
    """The command line `argv` run, then standard output flushed: when its reader closed it first (`tessr check | head
    -1`), what is left unprinted is dropped (`_ReaderMayLeave`), and the exit stays the run's. A served door that
    closed standard output at its end (`tessr system mcp`) has nothing left to flush."""
    if argv is None:
        environments.in_utf8()
    reached: list[tuple[str, Client]] = []
    try:
        code = _run(argv, reached)
    except deal.ContractError as broken:
        with deal.unjudged():
            code = _broken(broken, sys.argv[1:] if argv is None else argv,
                           [(act, answer) for act, client in reached for answer in client.acts])
    if not sys.stdout.closed:
        sys.stdout.flush()
    return code


def _own_policy(client: Any) -> Callable[[Path], bytes]:
    """How `kb export` reads the policy file under Tessera's own name for it, which no option gave: refused where a link leads
    it out of the clone."""
    def read(path: Path) -> bytes:
        from ..foundation import ownfiles

        found = ownfiles.configured(client.worktree, current_folder() / path)
        if found is None:
            absent = errno.EISDIR if os.path.isdir(path) else errno.ENOENT
            raise OSError(absent, os.strerror(absent), str(path))
        return found
    return read


def _graph_read(client: Any) -> Callable[[str], dict[str, Any]]:
    """The graph a tree's `POST /v1/graph` answers, as `tessr system graph` asks it (ADR-30.2.2), for `tessr kb export`;
    an answer that refuses the read raised as the refusal it carries, printed as every refusal of `tessr` is."""
    def read(tree: str) -> dict[str, Any]:
        _, payload = client.request("POST", "/v1/graph", {"tree": tree})
        _notice_unread(payload, _Colour.decided("auto"))
        if "error" in payload:
            refused = payload["error"]
            raise TesseraError([Diagnostic.from_json(item) for item in refused] if isinstance(refused, list)
                               else Diagnostic.from_json(refused))
        return payload
    return read


def _run(argv: list[str] | None, clients: list[tuple[str, Client]]) -> int:
    """`main`'s run; `clients` gets each client it reaches the engine by, with the command whose acts it sends."""
    started = time.monotonic()
    _utf8_streams()
    words = list(argv if argv is not None else sys.argv[1:])
    typed = list(words)
    if words[:2] not in PROTOCOL_STREAMS:
        _reader_may_leave()
    if words[:2] == ["system", "hint"] and "--hook" in words:
        from .hint import hook
        return hook(words[2:], started)
    if words[:3] == ["system", "complete", "--"]:
        from .completion import run_callback
        return run_callback(words[3:], started)
    if words in ([], [HELP]):
        print(_root_help(_Colour.decided("auto").out), end="")
        return EXIT_OK
    if words == [HELP, "--all"]:
        print(_root_help(_Colour.decided("auto").out, every=True), end="")
        return EXIT_OK
    if words[:2] == [HELP, "--all"]:
        return _refused_early(_usage("tessr help", "--all takes no command word",
                                     "tessr help --all, or tessr help <command>…", operand(words[2]), help_of="tessr"),
                              words)
    if words[:1] == [VERSION]:
        return _version(words)
    words = _helped(words) or words
    words, paths = _fix_operands(words)
    parser = _parser()
    top = None
    try:
        args = parser.parse_args(_find_operands(words, parser), argparse.Namespace(fix_paths=paths, typed=typed))
        _refuse_served_options(parser)
        colour = _colour_of(parser)
        command = " ".join(args.command_path)
        found = _after(parser)
        if found is not None and found[0].commands and not found[0].declared.acts:
            print(found[0].painted_help(colour.out), end="")
            return EXIT_OK
        _refuse_operands(args, command, parser)
        if command == "system lsp":
            from .lsp import main as serve_lsp
            return serve_lsp()
        if command == "system complete":
            from .completion import run_callback
            return run_callback(args.words, started)
        if command == "system completion":
            from .completion import notice, printed
            sys.stdout.write(printed(args.shell))
            sys.stdout.flush()
            if is_terminal(sys.stdout):
                print(notice(args.shell, colour.err), file=sys.stderr)
            return EXIT_OK
        if command == "explain":
            return _explain(parser, args.word)
        if command == "kb text":
            from ..kb.text import text
            return text(args)
        if command == "kb verify":
            from ..kb.verify import verify
            return verify(args)
        if command == "kb merge":
            from ..kb.merge import command as merge
            return merge(args, *_merge_folder(args.folder))
        if command == "system mcp" and args.action is None:
            from .mcp import main as serve_mcp
            return serve_mcp(args.client, args.kb)
        from .client import Client, clone_header  # here: `--version`, `help` and a refusal never reach an engine

        located = _located(command, typed, args.kb if command in KB_NAMED else None)

        def reached() -> Client:
            client = Client(located.worktree, {**({DOOR_HEADER: HINT_DOOR} if command == "system hint" else {}),
                                               **clone_header(located.clone)}, located.kb, git_dir=located.git_dir)
            clients.append(("adopt" if command in HOOKS_THAT_ADOPT else command, client))
            return client

        top = _elsewhere(located.worktree) if located.kb is None else None
        colour = colour.read_from(top)
        if located.clone is not None and not args.json:
            print(f"clone: {in_next(located.clone, literal(located.clone))}, below this folder", flush=True)
        if command == "system post-merge":
            return _post_merge(reached, Git(located.worktree), colour)
        if command == "system post-rewrite":
            return _post_rewrite(reached, Git(located.worktree), colour, args.word)
        client = reached()
        if command == "system engine status":
            return _engine_status(client, args.json, colour)
        if command == "system engine stop":
            return _stop(client, args.json, colour)
        if command in ASKING and not (args.json or args.plan) and is_terminal(sys.stdin):
            import_module(".doorlog", __package__)
        prompted = {"ledger reset": _prompted_reset, "ledger purge": _prompted_purge, "ledger restore": _prompted_restore,
                    "setup clear": _prompted_clear}.get(command)
        if prompted is not None and not args.plan and args.confirm is None and not args.json and is_terminal(sys.stdin) \
                and (command != "ledger restore" or args.now):
            return prompted(client, args, colour)
        if command == "system pre-commit":
            return _pre_commit(client, colour)
        if command == "system pre-merge-commit":
            return _pre_commit(client, colour, history=False)
        if command == "kb export":
            from ..kb.export import export
            return export(args, _graph_read(client), _own_policy(client) if args.policy == POLICY_FILE else Path.read_bytes,
                          _typed_line)
        if command == "init" and not (args.json or args.plan or args.defaults) and is_terminal(sys.stdin) \
                and is_terminal(sys.stdout):
            return _asked_init(client, args, colour)
        if command == "setup agents" and not (args.json or args.plan) and is_terminal(sys.stdin) and is_terminal(sys.stdout):
            return _asked_agents(client, args, colour)
        if command == "setup declare" and not (args.json or args.plan) and is_terminal(sys.stdin) and is_terminal(sys.stdout):
            return _asked_setup(client, args, colour, command, "/v1/declare",
                                lambda answers, ended: _declare_body(args, client.worktree, answers, ended))
        if command == "setup detect" and not (args.json or args.plan) and is_terminal(sys.stdin) and is_terminal(sys.stdout):
            return _asked_setup(client, args, colour, command, "/v1/detect", lambda answers, ended: _detect_body(args, answers, ended))
        method, path, body = _request(args, command, client.worktree)
        if located.kb is not None and body is not None and not _names_tree(typed):
            body.pop("tree", None)  # an import holds one tree, its part's commit, which the engine reads by default
        if _asks_word(args, command):
            body = {**body, "asks": True}
        _, payload = client.request(method, path, body)
        if "question" in payload:
            return _started(client, path, body, payload, command, args, colour)
        if command == "adopt":
            payload = _with_apply(payload, args, client.worktree)
        if command == "setup clear":
            return _cleared(client, payload, args.json, colour)
        code = _print(payload, command, args.json, colour, command in (*STAMPED, *LISTED_BY_VERBOSE) and args.verbose,
                      _Selection.of(args, client.worktree, payload.get("clone")) if command == "check" else None,
                      changed=command == "check" and args.changed, debt=command == "check" and args.debt)
        _notice_hook(command, args, payload, client.worktree, colour)
        return code
    except (TesseraError, Uninstalled) as caught:
        exc = caught if isinstance(caught, TesseraError) else uninstalled(caught)
        listing = exc.listing
        if _json_refusal(parser):
            print(canonical_json({**(exc.extra if listing else {}), "error": exc.to_json(),
                                  "exit": exc.exit_code}).decode("utf-8"))
        else:
            print(_colour_of(parser).read_from(top).errors(str(exc)), file=sys.stderr)
            sys.stderr.write(listing)
        return exc.exit_code
