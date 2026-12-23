"""The command line's usage refusals: a mistyped option is refused `E-CLI-USAGE` naming it, as AC-254 refuses
a dash-led operand, and allocates nothing; a missing or unknown command, action, option or operand is refused naming what
the command takes (AC-268); and the options the parser records, from which it judges a dash-led word,
are exactly the options argparse renders in each command's help, so an option argparse took by another path than the
one recorded turns this file red rather than refusing a valid option. The names clauses of AC-254 are in
`tests/registries/test_names_declaring.py`."""

from __future__ import annotations

import argparse
import re
import sys

import pytest

from support.world import World, local_repo_with, run_bounded, unhooked
from tessr.doors import cli
from tessr.doors.cli import _color_flag, _operands_of, _parser
from tessr.foundation.errors import TesseraError
from tessr.foundation.lock import held

LEDGER = "refs/tessera/alloc/dec"
OPTION_LINE = re.compile(r"  (-\S.*?)(?:\s{2,}|$)")
"""An action's line in argparse's help: its invocation indented by two spaces, then its help after two or more."""


def test_a_mistyped_option_is_refused_naming_it_and_allocates_no_number(world):
    """`-plan` for `--plan`: argparse alone answered "the following arguments are required: title", naming no token."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n"}, adopt=("docs/dec",))
    before = world.git(repo, "rev-parse", LEDGER), world.ledger_file(repo, LEDGER, "counter")
    refused = world.tessr(repo, "mint", "dec", "-plan", "--json")
    assert (refused.code, refused.error()) == (1, {
        "code": "E-CLI-USAGE", "location": "tessr mint", "message": "-plan is no option of tessr mint",
        "expected": "an option of tessr mint, or an operand written after --", "found": "-plan",
        "next": "write -- before an operand that starts with -; to list the options: tessr mint --help"}), refused.out
    assert (world.git(repo, "rev-parse", LEDGER), world.ledger_file(repo, LEDGER, "counter")) == before, \
        "no number allocated, no ledger commit"
    assert world.git(repo, "status", "--porcelain") == "", "no file written"


def advertised(help_text: str) -> dict[str, bool]:
    """Each option string argparse's help lists, and whether a metavar follows it (the option takes a value)."""
    options = {}
    for line in help_text.splitlines():
        found = OPTION_LINE.match(line)
        for invocation in found.group(1).split(", ") if found else ():
            option, _, metavar = invocation.partition(" ")
            options[option] = bool(metavar)
    return options


def every_parser(parser) -> list:
    """Every parser under `parser`, each word that holds subcommands before them, in the table's order."""
    return [found for child in parser.commands.values() for found in (child, *every_parser(child))]


def test_every_command_records_exactly_the_options_argparse_renders():
    """Every command's help lists exactly the options its parser records, argparse's and those the command table
    renders (a word that holds subcommands, `fix`, `system mcp`, and a command taking no option and no operand,
    `system lsp` and `system pre-commit`) alike, the table's
    leaving out `-h` and `--help`; the root's, rendered from the table, lists commands and no option, while `tessr`
    takes `-h` and `--help` alone."""
    root = _parser()
    assert len(root.commands) == 19 and "fix" in root.commands, sorted(root.commands)
    assert (root.options, advertised(root.format_help())) == ({"-h": False, "--help": False}, {}), root.format_help()
    tabled = set()
    for parser in every_parser(root):
        recorded = dict(parser.options)
        declared = parser.declared
        if declared.actions or declared.subcommands or parser.optionless() and not _operands_of(parser):
            tabled.add(parser.location())
            assert (recorded.pop("-h"), recorded.pop("--help")) == (False, False), (parser.location(), parser.options)
        assert recorded == advertised(parser.format_help()), (parser.location(), parser.format_help())
    assert tabled == {"tessr setup", "tessr fix", "tessr draft", "tessr registry", "tessr ledger", "tessr kb", "tessr system",
                      "tessr system mcp",
                      "tessr system lsp", "tessr system engine", "tessr system index", "tessr system pre-commit",
                      "tessr system pre-merge-commit", "tessr system post-merge"}, \
        sorted(tabled)
    assert advertised(root.commands["mint"].format_help()) == {
        "-h": False, "--help": False, "--json": False, "--color": True, "--also": True, "--provisional": False,
        "--alias": True, "--in": True, "--plan": False}, "the help is read as argparse renders it"


def test_a_dash_led_token_before_the_command_is_refused_naming_it_as_every_usage_error_is(world):
    """`tessr -x status` and `tessr --json status`, a token before the command that is no option of `tessr`,
    are refused naming that token in the one message shape, as `tessr status -x` is (AC-254), never with argparse's
    "unrecognized arguments" in place of the token; `tessr -x`, with no command, likewise."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n"}, adopt=("docs/dec",))
    for words in (("-x", "status"), ("-x",)):
        refused = world.tessr(repo, *words)
        assert (refused.code, refused.out) == (1, ""), (words, refused.code, refused.out, refused.err)
        assert refused.err.splitlines() == [
            "tessr: error[E-CLI-USAGE]: tessr: -x is no option of tessr; expected an option of tessr, or a command, "
            "found -x.",
            "  next: write the command first and its options after it; to list the commands: tessr --help",
        ], (words, refused.err)
    misplaced = world.tessr(repo, "--json", "status")
    assert (misplaced.code, misplaced.error()) == (1, {
        "code": "E-CLI-USAGE", "location": "tessr", "message": "--json is no option of tessr",
        "expected": "an option of tessr, or a command", "found": "--json",
        "next": "write the command first and its options after it; to list the commands: tessr --help"}), misplaced.out
    unknown = world.tessr(repo, "relocate", "dec", "--plan")
    assert (unknown.code, unknown.err.splitlines()[0]) == (
        1, "tessr: error[E-CLI-USAGE]: tessr: relocate is no command of tessr; expected a command, found relocate."), \
        f"a word in the command's place that names no command is refused as such, not by the option after it: {unknown.err}"
    after = world.tessr(repo, "status", "-x")
    assert after.err.splitlines()[0] == ("tessr: error[E-CLI-USAGE]: tessr status: -x is no option of tessr status; "
                                         "expected an option of tessr status, or an operand written after --, found "
                                         "-x."), after.err


def test_an_unknown_option_that_carries_its_value_is_refused_as_any_unknown_option_is(world):
    # refs: AC-284
    """`tessr status --frob=x` names the word `--frob=x`, no option of the command, as `tessr status --frob` does."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n"}, adopt=("docs/dec",))
    refused = world.tessr(repo, "status", "--frob=x")
    assert (refused.code, refused.out) == (1, ""), (refused.code, refused.out, refused.err)
    assert refused.err.startswith("tessr: error[E-CLI-USAGE]: tessr status: --frob=x is no option of tessr status; "), \
        refused.err


@pytest.mark.parametrize("written, flag", [
    (("--col=always",), "always"), (("--col", "never"), "never"), (("--color=never",), "never"),
    (("--c=always",), "always")])
def test_an_abbreviated_color_reads_the_same_whether_the_parse_succeeds_or_is_refused(written, flag):
    """`--color` is read once, by argparse, from the namespace it fills; a refusal of the same command line is
    coloured as argparse read it before refusing, never by a second reading of the words that could drift from it."""
    accepted = _parser()
    accepted.parse_args(["status", *written])
    refused = _parser()
    with pytest.raises(TesseraError) as caught:
        refused.parse_args(["status", *written, "-x"])
    assert caught.value.diagnostics[0].code == "E-CLI-USAGE", caught.value
    assert (_color_flag(accepted), _color_flag(refused)) == (flag, flag), (written, accepted.parsed, refused.parsed)


@pytest.mark.parametrize("words", [
    ("ledger", "reset", "dec", "--co=always", "-x"), ("status", "--color=sometimes"), ("status", "adr", "--", "--color=always"),
    ("--color=always", "status")])
def test_a_color_argparse_did_not_take_leaves_auto(words):
    """An abbreviation argparse finds ambiguous (`--co`: `--color`, `--confirm`), a value it refuses, a word after `--`
    and an option before the command are not argparse's `--color`, so the refusal is coloured by `auto`."""
    parser = _parser()
    with pytest.raises(TesseraError):
        parser.parse_args(list(words))
    assert _color_flag(parser) == "auto", (words, parser.parsed)


def test_a_refused_abbreviated_color_colours_the_refusal_as_written(capsys):
    """`main` end to end, no repository needed: the parse refusal of `tessr status --col=always -x` carries its red
    label, and the same line with `--col=never` none, the refusal's bytes otherwise identical."""
    assert cli.main(["status", "--col=always", "-x"]) == 1
    coloured = capsys.readouterr()
    assert cli.main(["status", "--col=never", "-x"]) == 1
    plain = capsys.readouterr()
    assert (coloured.out, plain.out) == ("", ""), (coloured.out, plain.out)
    assert coloured.err.startswith("tessr: \x1b[31merror[E-CLI-USAGE]\x1b[0m: "), coloured.err
    assert re.sub("\x1b\\[[0-9;]*m", "", coloured.err) == plain.err, (coloured.err, plain.err)
    assert "\x1b" not in plain.err, plain.err


ADR_ONLY = """\
schema = 15

[project]
name = "usage"

[registries.adr]
prefix = "REC"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
"""AC-268's repository: one Registry, `adr`, in Local mode; its prefix, `REC`, is none this repository declares, so the
check of this file reads no citation in its entries' names."""
REFUSALS = [
    (("frob",), "tessr", "frob is no command of tessr; expected a command, found frob."),
    (("system", "engine", "start"), "tessr system engine",
     "start is no action of tessr system engine; expected status or stop, found start."),
    (("setup", "frob"), "tessr setup",
     "frob is no action of tessr setup; expected declare, detect, validate, converge, hooks, agents, horizon or clear, found frob."),
    (("fix", "renumber"), "tessr fix renumber", "an operand is missing; expected <from>=<to>, found none."),
    (("mint", "adr"), "tessr mint", "an operand is missing; expected <title>, found none."),
    (("mint",), "tessr mint", "an operand is missing; expected <registry> <title>, found none."),
    (("status", "adr", "extra"), "tessr status", "extra is no operand of tessr status; expected <registry>, found extra."),
    (("resolve", "REC-1", "extra"), "tessr resolve",
     "extra is no operand of tessr resolve; expected <address>, found extra."),
    (("system", "engine", "stop", "extra"), "tessr system engine stop",
     "extra is no operand of tessr system engine stop; expected no operand, found extra."),
    (("system", "lsp", "--color", "never"), "tessr system lsp",
     "--color is no option of tessr system lsp; expected no option, found --color."),
    (("system", "lsp", "--json"), "tessr system lsp",
     "--json is no option of tessr system lsp; expected no option, found --json."),
    (("system", "mcp", "--client", "claude-code", "--color", "never"), "tessr system mcp",
     "--color applies to an action of tessr system mcp; expected close, open or status, found none."),
]
"""AC-268's table, written out from the criterion, its cases that name a moved word or a bare group rewritten to the
surface AC-283 and AC-284 state (ADR-26.4.2): `tessr` alone and a word that holds subcommands alone print their help,
and `tessr status` takes a registry (AC-286); `tessr setup frob` and `tessr fix renumber` with no pair stand for the
words that hold subcommands. The command line, the location, the text. These are the bytes on
every Python of the CI matrix: each leg runs this file against them. The criterion's `tessr resolve ADR-1 extra` is
written with `REC-1`, an address of the fixture's own Registry, so this file cites no entry of this repository; the
refusal names the second operand whatever the first. `tessr system lsp --json` is text too: standard output is the protocol's
stream."""
AS_JSON = [row for row in REFUSALS if row[0][:2] != ("system", "lsp")]
"""The refusals written as one JSON object once `--json` follows the command: every one but `tessr system lsp`'s."""
NEXT: dict[str, str] = {}
"""The `next:` of a refusal located at an action of a command (`tessr system mcp close`): the command's help. None of
the cases above is: `tessr system engine stop` is a subcommand, with a help of its own."""


def next_line(location: str) -> str:
    return f"  next: {NEXT.get(location, location)} --help\n"


def words(line: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(word for word in line if word)


@pytest.fixture
def adr_repo(world: World):
    repo = world.repo("repo")
    world.write_config(repo, ADR_ONLY, remote="")
    world.commit_all(repo, "configuration")
    return repo


def no_engine(repo) -> None:
    """No engine runs, and none was started: the client opens `engine.log` before it spawns an engine (`Client._start`),
    in the command's own process, so a log absent after the command is a start never attempted, whereas a lock not yet
    held could be an engine still on its way to take it."""
    runtime = repo / ".git/tessera"
    lock = runtime / "engine.lock"
    assert not (lock.exists() and held(lock)), "an engine runs"
    assert not (runtime / "engine.json").exists(), "engine.json was written"
    assert not (runtime / "engine.log").exists(), "an engine was started: its log was opened"


@pytest.mark.parametrize("line, location, text", REFUSALS, ids=[" ".join(("tessr", *words(row[0]))) for row in REFUSALS])
def test_ac268_a_missing_or_unknown_argument_is_refused_naming_what_the_command_takes(world, adr_repo, line, location,
                                                                                      text):
    refused = world.tessr(adr_repo, *words(line))
    assert (refused.code, refused.out) == (1, ""), (refused.code, refused.out, refused.err)
    assert refused.err == f"tessr: error[E-CLI-USAGE]: {location}: {text}\n" + next_line(location), refused.err
    no_engine(adr_repo)


@pytest.mark.parametrize("line, location, text", AS_JSON,
                         ids=[" ".join(("tessr", *row[0], "--json")) for row in AS_JSON])
def test_ac268_with_json_after_the_command_the_refusal_is_one_json_object_on_standard_output(world, adr_repo, line,
                                                                                             location, text):
    refused = world.tessr(adr_repo, *line, "--json")
    assert (refused.code, refused.err) == (1, ""), (refused.code, refused.err)
    error = refused.error()
    message, _, rest = text.partition("; expected ")
    expected, _, found = rest[:-1].rpartition(", found ")
    assert {key: error.get(key) for key in ("code", "location", "expected", "found")} == {
        "code": "E-CLI-USAGE", "location": location, "expected": expected, "found": found}, error
    no_engine(adr_repo)


def test_ac268_bare_json_is_refused_as_no_option_of_tessr_the_first_defect_from_the_left(world, adr_repo):
    """`tessr --json` names no command too; the token before the command's place is the first defect, so it is the
    one refused, as JSON since `--json` is written."""
    refused = world.tessr(adr_repo, "--json")
    assert (refused.code, refused.err) == (1, ""), (refused.code, refused.err)
    assert refused.error() == {
        "code": "E-CLI-USAGE", "location": "tessr", "message": "--json is no option of tessr",
        "expected": "an option of tessr, or a command", "found": "--json",
        "next": "write the command first and its options after it; to list the commands: tessr --help"}, refused.out
    no_engine(adr_repo)


@pytest.mark.parametrize("line, refusal", [
    (("frob", "--", "--json"), "tessr: frob is no command of tessr; expected a command, found frob.\n"
                               "  next: tessr --help\n"),
    (("mint", "-x", "--", "--json"), "tessr mint: -x is no option of tessr mint; expected an option of tessr mint, or an "
                                     "operand written after --, found -x.\n  next: write -- before an operand that "
                                     "starts with -; to list the options: tessr mint --help\n")],
    ids=["tessr frob -- --json", "tessr mint -x -- --json"])
def test_ac268_after_a_double_dash_json_is_an_operand_and_the_refusal_is_text(world, adr_repo, line, refusal):
    refused = world.tessr(adr_repo, *line)
    assert (refused.code, refused.out, refused.err) == (1, "", "tessr: error[E-CLI-USAGE]: " + refusal), \
        (refused.code, refused.out, refused.err)
    no_engine(adr_repo)


def test_ac268_tessr_mint_adr_double_dash_json_names_the_title_json(world, adr_repo):
    """`tessr mint adr -- --json` is not refused for `--json`: it mints REC-1 titled `--json`, and prints text."""
    assert world.tessr(adr_repo, "setup", "converge").code == 0
    minted = world.tessr(adr_repo, "mint", "adr", "--", "--json")
    assert (minted.code, unhooked(minted.err), minted.out) == (0, "", "REC-1\tdocs/adr/REC-1.md\n"), minted
    assert (adr_repo / "docs/adr/REC-1.md").read_text("utf-8").startswith("# REC-1 — --json\n"), \
        (adr_repo / "docs/adr/REC-1.md").read_text("utf-8")


@pytest.mark.parametrize("line, location, text", REFUSALS, ids=[" ".join(("tessr", *words(row[0]))) for row in REFUSALS])
def test_ac268_the_refusal_is_judged_from_the_parsers_declarations_never_from_argparses_message(
        monkeypatch, capsys, adr_repo, line, location, text):
    """argparse's messages pass through `argparse._`, gettext: a Python that words them otherwise, or a locale that
    translates them, is this run, where every one of them is changed. The refusal's bytes do not move."""
    monkeypatch.chdir(adr_repo)
    monkeypatch.setattr(argparse, "_", lambda message: "traduit : " + message)
    assert cli.main(list(words(line))) == 1
    printed = capsys.readouterr()
    assert (printed.out, printed.err) == (
        "", f"tessr: error[E-CLI-USAGE]: {location}: {text}\n" + next_line(location)), printed


def test_ac268_tessr_mcp_refuses_color_and_json_as_one_json_object_naming_the_first(world, adr_repo):
    """`tessr system mcp --color never --json`, as the criterion writes it: the first written of the two options is the one
    named, as one JSON object."""
    refused = world.tessr(adr_repo, "system", "mcp", "--color", "never", "--json")
    assert (refused.code, refused.err) == (1, ""), (refused.code, refused.err)
    error = refused.error()
    assert {key: error.get(key) for key in ("code", "location", "message", "expected", "found")} == {
        "code": "E-CLI-USAGE", "location": "tessr system mcp", "message": "--color applies to an action of tessr system mcp",
        "expected": "close, open or status", "found": "none"}, error
    no_engine(adr_repo)


@pytest.mark.parametrize("line, refusal", [
    (("system", "pre-commit", "--json"), {"location": "tessr system pre-commit",
                                          "message": "--json is no option of tessr system pre-commit",
                                          "expected": "no option", "found": "--json"}),
    (("system", "mcp", "--client", "claude-code", "--json"), {
        "location": "tessr system mcp", "message": "--json applies to an action of tessr system mcp",
        "expected": "close, open or status", "found": "none"})],
    ids=["tessr system pre-commit --json", "tessr system mcp --client claude-code --json"])
def test_ac268_pre_commit_and_a_serving_mcp_refuse_json_as_one_json_object(world, adr_repo, line, refusal):
    """`tessr system pre-commit` takes no option, and `tessr system mcp` takes `--json` for its actions alone: written
    where it is not taken, it is refused as every command's refusal follows `--json`, one JSON object on standard
    output."""
    refused = world.tessr(adr_repo, *line)
    assert (refused.code, refused.err) == (1, ""), (refused.code, refused.out, refused.err)
    error = refused.error()
    assert {key: error.get(key) for key in ("code", *refusal)} == {"code": "E-CLI-USAGE", **refusal}, error
    no_engine(adr_repo)


@pytest.mark.parametrize("line, location, text", [
    (("system", "lsp", "--color", "never", "--json"), "tessr system lsp",
     "--color is no option of tessr system lsp; expected no option, found --color."),
    (("system", "lsp", "--json", "--color", "never"), "tessr system lsp",
     "--json is no option of tessr system lsp; expected no option, found --json.")],
    ids=["tessr system lsp --color never --json", "tessr system lsp --json --color never"])
def test_ac268_tessr_lsp_refuses_as_text_on_standard_error_whatever_json(world, adr_repo, line, location, text):
    """`tessr system lsp`'s standard output is the protocol's stream: a refusal of its command line, `--json` written or not,
    is text on standard error, standard output left empty."""
    refused = world.tessr(adr_repo, *line)
    assert (refused.code, refused.out) == (1, ""), (refused.code, refused.out, refused.err)
    assert refused.err == f"tessr: error[E-CLI-USAGE]: {location}: {text}\n" + next_line(location), refused.err
    no_engine(adr_repo)


def test_ac268_tessr_mcp_with_a_client_and_no_action_is_not_refused(world, adr_repo):
    """`tessr system mcp --client claude-code` serves the MCP door: no usage refusal stands before it. Its input ends at once,
    which ends its session: the repository declares no `[mcp]` table, and no request reached the door."""
    served = run_bounded([sys.executable, "-m", "tessr", "system", "mcp", "--client", "claude-code"], cwd=adr_repo,
                         env=world.env, capture_output=True, input=b"")
    assert b"E-CLI-USAGE" not in served.stderr + served.stdout, (served.stdout, served.stderr)
    assert served.returncode == 0, (served.returncode, served.stderr)


@pytest.mark.parametrize("line", [("system", "mcp", "status", "--json"), ("system", "mcp", "status", "--color=never")],
                         ids=["tessr system mcp status --json", "tessr system mcp status --color=never"])
def test_ac268_tessr_mcp_status_takes_json_and_color(world, adr_repo, line):
    answered = world.tessr(adr_repo, *line)
    assert "E-CLI-USAGE" not in answered.err + answered.out, (answered.out, answered.err)
    assert answered.code == 0, (answered.code, answered.err)


REMOVED_COMMAND = "validate"
"""A word removed from a command's place, the one AC-284's refusal of a removed command is read on."""
REMOVED_SUBCOMMAND = ("fix", "readdress")
"""A word removed from a subcommand's place, under the command that holds the subcommands."""
REMOVED_OPTION = (("check", "--fix-plan"), "--fix-plan", "tessr check")
"""A removed option, with the command it is refused at."""
NEW_PLACES = ("setup", "system", "fix", "registry", "ledger", "sync")


def recorded(world: World, repo) -> dict:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def test_ac284_a_removed_command_is_refused_as_frob_is_and_names_no_new_place(world, adr_repo):
    word = REMOVED_COMMAND
    frob = world.tessr(adr_repo, "frob")
    frob_json = world.tessr(adr_repo, "frob", "--json")
    for line in ((word,), (word, "-h"), (word, "adr")):
        refused = world.tessr(adr_repo, *line)
        assert (refused.code, refused.out, refused.err) == (1, "", frob.err.replace("frob", word)), (line, refused)
        as_json = world.tessr(adr_repo, *line, "--json")
        assert (as_json.code, as_json.err, as_json.out) == (1, "", frob_json.out.replace("frob", word)), (line, as_json)
        said = refused.err + as_json.out
        assert [place for place in NEW_PLACES if place in said.split()] == [], f"a refusal names where {word} went: {said}"
    no_engine(adr_repo)


def test_ac284_a_removed_subcommand_is_refused_as_frob_is_under_its_command(world, adr_repo):
    command, word = REMOVED_SUBCOMMAND
    frob = world.tessr(adr_repo, command, "frob")
    frob_json = world.tessr(adr_repo, command, "frob", "--json")
    refused = world.tessr(adr_repo, command, word)
    assert (refused.code, refused.out, refused.err) == (1, "", frob.err.replace("frob", word)), refused
    as_json = world.tessr(adr_repo, command, word, "--json")
    assert (as_json.code, as_json.err, as_json.out) == (1, "", frob_json.out.replace("frob", word)), as_json
    no_engine(adr_repo)


def test_ac284_a_removed_option_is_refused_as_no_option_of_its_command_and_writes_nothing(world, adr_repo):
    line, option, command = REMOVED_OPTION
    before = recorded(world, adr_repo)
    refused = world.tessr(adr_repo, *line, "--json")
    error = refused.error()
    assert (refused.code, error["code"], error["message"]) == (1, "E-CLI-USAGE", f"{option} is no option of {command}"), \
        refused.out
    assert recorded(world, adr_repo) == before, "a refused command line wrote"
    no_engine(adr_repo)


def test_ac284_no_command_subcommand_or_option_has_a_second_name():
    """An alias is a second name the parser maps to a command or an option it already holds: under every word, each
    name maps to a parser of its own whose path ends with that name, and no option takes two long forms. A removed word
    kept as an alias of its new place would be one."""
    def walk(parser) -> None:
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                named = list(action.choices.items())
                assert len({id(child) for _, child in named}) == len(named), \
                    f"{parser.prog}: two names reach one parser: {[name for name, _ in named]}"
                for name, child in named:
                    assert child.path[-1] == name, f"{parser.prog}: {name} reaches {' '.join(child.path)}"
                    walk(child)
            else:
                long = [string for string in action.option_strings if string.startswith("--")]
                assert len(long) <= 1, f"{parser.prog}: one option, {len(long)} long forms: {long}"

    walk(_parser())


def test_ac284_fix_renumber_takes_a_pair_and_status_takes_tree_and_offset_with_a_registry_alone(world, adr_repo):
    missing = world.tessr(adr_repo, "fix", "renumber", "--json").error()
    assert (missing["message"], missing["expected"]) == ("an operand is missing", "<from>=<to>"), missing
    for option in (("--tree", "HEAD"), ("--offset", "2")):
        refused = world.tessr(adr_repo, "status", *option, "--json")
        assert (refused.code, refused.error()["code"]) == (1, "E-CLI-USAGE"), (option, refused.out)
    no_engine(adr_repo)


@pytest.mark.parametrize("line, option", [(("fix", "--plan", "renumber", "REC-1.a=REC-1.b"), "--plan"),
                                          (("fix", "--json", "confirm", "REC-1"), "--json"),
                                          (("setup", "--frob", "hooks"), "--frob")],
                         ids=["fix --plan renumber", "fix --json confirm", "setup --frob hooks"])
def test_an_option_before_a_subcommand_is_refused_at_the_word_that_holds_it(world, adr_repo, line, option):
    """A subcommand's options follow it: `tessr fix --plan renumber` would let argparse give `--plan` to
    `fix` and then drop it for `renumber`'s default, a write where a preview was asked, so it is refused, writing
    nothing; any other token there is refused as no option of the word."""
    before = recorded(world, adr_repo)
    refused = world.tessr(adr_repo, *line, "--json")
    error = refused.error()
    assert (refused.code, error["code"], error["location"], error["found"]) == (
        1, "E-CLI-USAGE", f"tessr {line[0]}", option), refused.out
    assert recorded(world, adr_repo) == before, "a refused command line wrote"
    no_engine(adr_repo)
