"""AC-draft-ac9003-1: a remote that holds no ref of Tessera's gets its first Ledger on somebody's word alone, and no
message starts one for a reader (ADR-2.2). Every remote is a local bare repository.

`numbered`: the upstream `U` declares `adr` and `notes` and holds both ledgers; DOC-1 landed with the declaration, DOC-2
and DOC-3 were minted and never landed. `copied`: a clone of `M`, a `git clone --bare` of `U`, which holds the branches
alone."""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import sys
from pathlib import Path

import pytest

from support.mcp import CLIENT, Mcp
from support.question import at_a_console, on_a_pty
from support.view import ok
from support.world import REPO, SRC, Result, command_shim, path_first, run_bounded
from support.world import write_lf as _write_lf

ADR = "refs/tessera/alloc/adr"
BOTH = {ADR, "refs/tessera/alloc/notes"}
REGISTRIES = f"""\
schema = 15

[project]
name = "acme"

[mcp]
clients = ["{CLIENT}"]

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.notes]
prefix = "NOT"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
LATER = """
[registries.later]
prefix = "LAT"
title = "Later"
counter_start = 1

[registries.later.storage]
kind = "directory"
path = "docs/later"
"""
PLACEHOLDER = "<the URL of the repository you forked>"
ROUTE = ("if its numbers are taken on another remote: git remote rename origin fork && git remote add origin "
         f"{PLACEHOLDER} && git fetch origin && git remote set-head origin --auto && tessr system fetch")
QUESTION = ("if nobody has numbered this repository yet, its owner starts the first ledger at a terminal; " + ROUTE)
CITED = "if DOC-3 was never taken, correct the id and land it; "
KNOWN = "git remote rename origin fork && git remote rename upstream origin && tessr system fetch"
ASKED = "Only the owner of its numbers answers: an agent stops and asks its user. [y/N]"


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


def ran(world, repo: Path, *argv: str) -> Result:
    """`world.tessr`, and the commit hook's own command, which prints its refusal on standard output."""
    if argv != ("system", "pre-commit"):
        return world.tessr(repo, *argv)
    done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=repo, env=world.env, capture_output=True, input=b"")
    return Result(done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8"))


def landed(world, repo: Path, files: dict[str, str], message: str = "land") -> None:
    for name, text in files.items():
        write_lf(repo / name, text)
    world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    world.git(repo, "fetch", "-q", "origin")


def numbered(world, files: dict[str, str] | None = None, horizon: bool = False) -> Path:
    """`U`, `files` landed after the numbers were taken, and the horizon moved past DOC-1 when asked."""
    remote = world.seeded_remote(REGISTRIES, {"docs/adr/DOC-1.md": "# DOC-1 — One\n"}, started=False)
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge", "--new-ledger", "adr", "--new-ledger", "notes"), "the word in U")
    if horizon:
        ok(world.tessr(a, "setup", "horizon", "HEAD"), "horizon")
        landed(world, a, {}, "horizon")
    for title in ("Two", "Three"):
        ok(world.tessr(a, "mint", "adr", title), title)
    (a / "docs/adr/DOC-2.md").unlink()
    (a / "docs/adr/DOC-3.md").unlink()
    if files:
        landed(world, a, files)
    return remote


def copied(world, remote: Path, name: str = "f") -> tuple[Path, Path]:
    """`M` and a clone of it."""
    copy = world.root / f"{name}-copy.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(copy))
    assert world.git(copy, "for-each-ref", "refs/tessera/") == ""
    return copy, world.clone(copy, name)


def unstarted(result, then: str, message: str = "ask the repository's owner", code: str = "E-ALLOC-ABSENT",
              exit_code: int = 1) -> str | None:
    """What differs, in one line, from one refusal of `code` at the ledger of `adr` with the `next:` `then`; None when
    nothing does. It reads the text or the JSON form."""
    said = result.err + result.out
    refusals = said.count(f"error[{code}]") + said.count(f'"code":"{code}"')
    if result.code != exit_code or refusals != 1 or message not in said:
        return f"exit {result.code}: {said[:300]}"
    if ADR not in said or then not in said.replace('\\"', '"'):
        return f"another next: {said[-500:]}"
    return None


def quiet(world, copy: Path, clone: Path, before: tuple[str, str]) -> None:
    assert world.git(copy, "for-each-ref", "refs/tessera/") == "", "a ledger was started on the copy"
    assert (world.git(clone, "status", "--porcelain"), world.git(clone, "rev-parse", "HEAD")) == before, "a file moved"


def state_of(world, clone: Path) -> tuple[str, str]:
    return world.git(clone, "status", "--porcelain"), world.git(clone, "rev-parse", "HEAD")


CONVERGING = [("mint", "adr", "x"), ("mint", "adr", "x", "--plan"), ("sync",), ("sync", "--plan"),
              ("adopt", "docs/adr/new.md"), ("adopt", "docs/adr/new.md", "--plan"), ("setup", "converge"),
              ("setup", "converge", "--json"), ("init",), ("init", "--json"), ("init", "--defaults")]


@pytest.mark.parametrize("state", ["a-copy", "a-copy-past-the-horizon", "a-landed-citation", "the-holder-is-known"])
def test_every_command_that_converges_is_refused_on_a_remote_with_no_ref_and_writes_nothing(world, state):
    cites = {"NOTES.md": "See DOC-3.\n"} if state == "a-landed-citation" else None
    remote = numbered(world, cites, horizon=state == "a-copy-past-the-horizon")
    copy, clone = copied(world, remote)
    message, then = "ask the repository's owner", QUESTION
    if cites:
        message, then = "NOTES.md:1:5 cites DOC-3", CITED + ROUTE
    if state == "the-holder-is-known":
        world.git(clone, "remote", "add", "upstream", str(remote))
        then = KNOWN
    write_lf(clone / "docs/adr/new.md", "# New\n")
    before = state_of(world, clone)
    found = {" ".join(argv): unstarted(world.tessr(clone, *argv), then, message) for argv in CONVERGING}
    assert not {told: why for told, why in found.items() if why}, json.dumps(found, indent=1)
    if state == "the-holder-is-known":
        assert "if " not in world.tessr(clone, "mint", "adr", "x", "--json").error()["next"], "the known route is alone"
    quiet(world, copy, clone, before)
    if cites:
        asked = at_a_console(world, clone, "init", typed="y\n")
        assert ASKED not in asked.err and unstarted(asked, then, message) is None, asked.err
        quiet(world, copy, clone, before)


def test_the_validation_of_a_draft_is_refused_and_a_draft_is_not(world):
    copy, clone = copied(world, numbered(world))
    ok(world.tessr(world.clone(copy, "g"), "mint", "adr", "--provisional", "x"), "a provisional mint")
    world.git(clone, "switch", "-qc", "work")
    ok(world.tessr(clone, "draft", "start"), "draft start")
    ok(world.tessr(clone, "mint", "adr", "Drafted"), "a mint while drafting")
    world.commit_all(clone, "a draft")
    before = state_of(world, clone)
    for argv in (("draft", "stop", "--plan"), ("draft", "stop", "--digest", "0" * 16)):
        assert unstarted(world.tessr(clone, *argv), QUESTION) is None, (
            argv, world.tessr(clone, *argv).err, world.tessr(clone, "check").out)
    quiet(world, copy, clone, before)


def test_the_way_out_of_a_copy_runs_as_printed(world):
    remote = numbered(world)
    copy, clone = copied(world, remote)
    then = world.tessr(clone, "mint", "adr", "x", "--json").error()["next"]
    command = then.rpartition(": ")[2].replace(PLACEHOLDER, remote.as_posix())
    ran = run_bounded(["sh", "-c", command], cwd=clone, env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"{command}: {ran.stdout}{ran.stderr}"
    assert ok(world.tessr(clone, "mint", "adr", "Four", "--json"), "mint").json()["id"] == "DOC-4"
    assert world.git(clone, "rev-parse", "--abbrev-ref", "@{u}") == "fork/main"
    assert world.git(copy, "for-each-ref", "refs/tessera/") == ""


@pytest.mark.parametrize("state", ["undecided", "cited", "decided"])
def test_no_read_of_a_copy_advises_a_start_and_a_decided_tree_is_answered(world, state):
    files = {"undecided": {"docs/notes/draft.md": "# A draft\n"}, "cited": {"NOTES.md": "See DOC-3.\n"}}.get(state)
    copy, clone = copied(world, numbered(world, files))
    ok(world.tessr(clone, "setup", "hooks"), "hooks")
    before = state_of(world, clone)
    reads = [("check",), ("check", "--tree", "default"), ("check", "--tree", "staged"), ("system", "pre-commit"),
             ("resolve", "DOC-1"), ("brief", "DOC-1"), ("resolve", "NOT-1"), ("status",)]
    said = {" ".join(argv): ran(world, clone, *argv) for argv in reads}
    wrong = {told: result.err + result.out for told, result in said.items()
             if "setup converge" in result.err + result.out or "--new-ledger" in result.err + result.out}
    assert not wrong, f"a read names what starts a ledger: {json.dumps(wrong, indent=1)[:1500]}"
    if state == "decided":
        assert {told: result.code for told, result in said.items() if told != "resolve NOT-1"} == {
            told: 0 for told in said if told != "resolve NOT-1"}
    else:
        then = QUESTION if state == "undecided" else CITED + ROUTE
        asked = ["resolve NOT-1"] if state == "undecided" else ["resolve DOC-1", "brief DOC-1"]
        for told in ["check", "check --tree default", "check --tree staged", "system pre-commit", *asked]:
            result = said[told]
            assert result.code in (1, 2) and "E-CHECK-LEDGER" in result.err + result.out \
                and f"next: {then}" in result.err + result.out, (told, result.code, result.err + result.out)
        assert said["status"].code == 0 and then in said["status"].out, said["status"].out
    with_door = Mcp(world, clone)
    try:
        for name, arguments in (("check", {}), ("resolve", {"address": "DOC-1"}), ("brief", {"address": "DOC-3"})):
            told = json.dumps(with_door.tool(name, arguments))
            assert "setup converge" not in told and "--new-ledger" not in told, (name, told)
    finally:
        with_door.close()
    quiet(world, copy, clone, before)


@pytest.mark.parametrize("argv", [("setup", "converge"), ("init",)], ids=" ".join)
@pytest.mark.parametrize("terminals", ["stdin,stderr,stdout", "stdin,stderr"])
def test_a_y_at_a_terminal_starts_every_ledger_and_the_question_is_asked_once(world, argv, terminals):
    copy, clone = copied(world, numbered(world))
    planned = ok(world.tessr(clone, *argv, "--plan"), "the plan").out
    assert "would ask: " in planned and ASKED in planned, planned
    assert planned.index(ASKED) < planned.index("would create ledger adr") and "would create ledger notes" in planned
    assert world.git(copy, "for-each-ref", "refs/tessera/") == "", "a plan wrote"
    started = at_a_console(world, clone, *argv, typed="y\n", terminals=terminals)
    assert (started.code, started.err.count(ASKED), started.out.count(ASKED)) == (0, 1, 0), started.err + started.out
    assert f"origin ({copy}) holds no ledger. Does this repository take its numbers there? Answer no if it is a fork " \
        "or a copy." in started.err, started.err
    assert BOTH <= set(world.remote_refs(copy)), world.remote_refs(copy)

    other = world.clone(copy, "other")
    assert ok(world.tessr(other, "mint", "adr", "x", "--json"), "a mint in another clone").json()["id"] == "DOC-2"
    world.git(other, "clean", "-qfd")
    landed(world, other, {".tessera/registries.toml": (other / ".tessera/registries.toml").read_text("utf-8") + LATER})
    assert ok(world.tessr(other, "mint", "later", "x", "--json"), "a later registry").json()["id"] == "LAT-1"
    world.git(clone, "pull", "-q", "--ff-only")
    again = at_a_console(world, clone, *argv)
    assert (again.code, ASKED in again.err + again.out) == (0, False), again.err


@pytest.mark.parametrize("argv", [("setup", "converge"), ("init",)], ids=" ".join)
def test_any_answer_but_y_and_any_stream_that_is_no_terminal_starts_nothing(world, argv):
    copy, clone = copied(world, numbered(world))
    before = state_of(world, clone)
    for typed in ("n\n", "\n", "", "yes please\n"):
        refused = at_a_console(world, clone, *argv, typed=typed)
        assert refused.err.count(ASKED) == 1 and unstarted(refused, QUESTION) is None, (typed, refused.err)
        quiet(world, copy, clone, before)
    for terminals, options in (("stdin,stdout", ()), ("stderr,stdout", ()), ("stdin,stderr,stdout", ("--json",)),
                               *((("stdin,stderr,stdout", ("--defaults",)),) if argv == ("init",) else ())):
        refused = at_a_console(world, clone, *argv, *options, typed="y\n", terminals=terminals)
        assert ASKED not in refused.err + refused.out and unstarted(refused, QUESTION) is None, \
            (terminals, options, refused.err)
        quiet(world, copy, clone, before)
    for other in (("mint", "adr", "x"), ("sync",)):
        refused = at_a_console(world, clone, *other, typed="y\n")
        assert ASKED not in refused.err + refused.out and unstarted(refused, QUESTION) is None, (other, refused.err)
        quiet(world, copy, clone, before)


@pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal")
@pytest.mark.parametrize("argv", [("setup", "converge"), ("init",)], ids=" ".join)
def test_a_real_terminal_is_asked_with_the_output_sent_elsewhere(world, argv):
    copy, clone = copied(world, numbered(world))
    started = on_a_pty(world, clone, *argv, typed="y\n")
    assert started.code == 0 and started.err.count(ASKED) == 1 and ASKED not in started.out, started.err
    assert BOTH <= set(world.remote_refs(copy)), world.remote_refs(copy)


SECRET_URL = "https://ada:s3cret@example.invalid/r"
SERVING_GIT = """import subprocess
import shutil
import sys

argv = sys.argv[1:]
network = {{"fetch", "push", "ls-remote"}} & set(argv)
served = ["-c", "url.{copy}.insteadOf={url}"] if network else []
sys.exit(subprocess.run(["{git}", *served, *argv]).returncode)
"""
"""A `git` that serves `url` from the folder `copy` to the commands that read or write a remote, and tells every other
one the URL as the clone's configuration holds it."""


def test_the_question_shows_the_url_without_its_credentials(world):
    copy, clone = copied(world, numbered(world))
    world.git(clone, "remote", "set-url", "origin", SECRET_URL)
    real = shutil.which("git", path=world.env["PATH"])
    shims = world.root / "serving-git"
    command_shim(shims, "git", SERVING_GIT.format(copy=copy.as_posix(), url=SECRET_URL, git=Path(real).as_posix()))
    env = {"PATH": path_first(shims, world.env["PATH"])}
    asked = at_a_console(world, clone, "setup", "converge", typed="n\n", env=env)
    assert asked.err.count("[y/N]") == 1 and "example.invalid/r" in asked.err, asked.err
    planned = world.tessr(clone, "setup", "converge", "--plan", env=env)
    assert "would ask: " in planned.out and "example.invalid/r" in planned.out, planned.out + planned.err
    for result in (asked, planned, world.tessr(clone, "mint", "adr", "x", env=env)):
        assert "s3cret" not in result.out + result.err, result.err


def test_the_option_is_the_word_for_every_registry_and_says_what_it_overrides(world):
    copy, clone = copied(world, numbered(world, {"NOTES.md": "See DOC-3.\n"}))
    started = ok(world.tessr(clone, "setup", "converge", "--new-ledger", "adr"), "the word typed")
    assert BOTH <= set(world.remote_refs(copy)), world.remote_refs(copy)
    assert ("tessr: notice[ledger]: adr: a new ledger, though NOTES.md:1:5 cites DOC-3: a number granted there and never "
            "landed may be granted again") in started.out.splitlines(), started.out


def test_a_remote_that_holds_a_floor_alone_is_asked_nothing(world):
    """The floor is the one a purge writes, moved to a remote that holds nothing else. AC-461's reinstall proves the
    witness of a clear (`test_converge_never_twice.py`)."""
    remote = numbered(world)
    a = world.root / "a"
    declared = (a / ".tessera/registries.toml").read_text("utf-8")
    landed(world, a, {".tessera/registries.toml": declared + LATER})
    ok(world.tessr(a, "mint", "later", "x"), "LAT-1")
    world.git(a, "clean", "-qfd")
    landed(world, a, {".tessera/registries.toml": declared})
    plan = ok(world.tessr(a, "ledger", "purge", "later", "--plan", "--json"), "purge plan").json()
    ok(world.tessr(a, "ledger", "purge", "later", "--confirm", "later", "--digest", plan["digest"]), "purge")
    copy, clone = copied(world, remote)
    world.git(remote, "push", "-q", str(copy), "refs/tessera/floor/LAT:refs/tessera/floor/LAT")
    assert ok(world.tessr(clone, "mint", "notes", "x", "--json"), "a mint beside the floor").json()["id"] == "NOT-1"
    assert BOTH <= set(world.remote_refs(copy))


@pytest.mark.parametrize("state", ["cited", "in-debt", "no-citation"])
def test_a_ledger_lost_beside_another_is_refused_for_a_landed_citation_alone(world, state):
    remote = numbered(world, {"NOTES.md": "See DOC-3.\n"} if state != "no-citation" else None)
    if state == "in-debt":
        a = world.root / "a"
        text = (a / ".tessera/registries.toml").read_text("utf-8")
        landed(world, a, {".tessera/registries.toml": text + '\n[citations]\ndebt = ["NOTES.md"]\n'}, "debt")
    world.git(remote, "update-ref", "-d", ADR)
    fresh = world.clone(remote, "fresh")
    if state != "cited":
        assert ok(world.tessr(fresh, "mint", "adr", "x", "--json"), "mint").json()["id"] == "DOC-2"
        return
    then = CITED + "if it was: tessr explain E-ALLOC-ABSENT"
    for argv in (("mint", "adr", "x"), ("setup", "converge")):
        assert unstarted(world.tessr(fresh, *argv), then, "NOTES.md:1:5 cites DOC-3") is None, (
            argv, world.tessr(fresh, *argv).err)
    checked = world.tessr(fresh, "check")
    assert checked.code == 2 and f"next: {then}" in checked.err, checked.err
    assert ADR not in world.remote_refs(remote)


def test_a_repository_with_no_remote_is_asked_nothing_and_its_clone_is(world):
    repo = world.repo("local")
    local = REGISTRIES.replace('name = "acme"\n', 'name = "acme"\ndefault_branch = "main"\n\n[allocator]\nremote = ""\n')
    world.write_config(repo, local, None)
    write_lf(repo / "NOTES.md", "See DOC-9.\n")
    world.commit_all(repo, "configuration")
    started = at_a_console(world, repo, "init")
    assert (started.code, ASKED in started.err) in ((0, False), (1, False)), started.err
    assert BOTH <= set(world.remote_refs(repo)), started.err + started.out
    checked = world.tessr(repo, "check", "--json")
    assert (checked.code, [error["code"] for error in checked.json()["errors"]]) == (1, ["E-CITE-UNKNOWN"]), checked.out

    clone = world.clone(repo, "local-clone")
    refused = world.tessr(clone, "mint", "notes", "x", "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-ALLOC-ABSENT", refused.out + refused.err

    write_lf(repo / "NOTES.md", "Nothing.\n")
    world.commit_all(repo, "no citation")
    plain = world.clone(repo, "plain-clone")
    refused = world.tessr(plain, "mint", "notes", "x", "--json").error()
    assert refused["next"] == ("if nobody has numbered this repository yet, its owner starts the first ledger at a "
                               "terminal; if this is a copy, work in the clone that holds this repository's ledgers"), refused

    bare = world.bare("empty.git", started=False)
    world.git(repo, "remote", "add", "origin", str(bare))
    world.write_config(repo, REGISTRIES)
    world.commit_all(repo, "a remote")
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "remote", "set-head", "origin", "--auto")
    published = at_a_console(world, repo, "setup", "converge")
    assert (published.code, ASKED in published.err) == (0, False), published.err
    assert BOTH <= set(world.remote_refs(bare))


COMMAND = re.compile(r"converge\b[^`\n]*--new-ledger|^\s*tessr\b.*--new-ledger", re.M)


@pytest.mark.reads_repository
def test_no_text_of_the_package_or_the_guides_names_the_option_as_a_command(world):
    """`next:` lines and explained codes are string constants of the source, docstrings apart. An example, a case and
    a step a guide replays are Markdown."""
    named = []
    for path in sorted((SRC / "tessr").rglob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        said = {id(node.body[0].value) for node in ast.walk(tree)
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and node.body
                and isinstance(node.body[0], ast.Expr)}
        lone = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
        named += [f"{path.name}:{node.lineno}" for node in ast.walk(tree)
                  if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in said | lone
                  and COMMAND.search(node.value)]
    for path in sorted((SRC / "tessr/manual").rglob("*.md")):
        named += [path.name] if "--new-ledger" in path.read_text("utf-8") else []
    replayed = re.compile(r"^ *```.*?^ *```|<!--.*?-->", re.M | re.S)
    for folder in ("docs/user-guide", "docs/user-guide-depth"):
        for path in sorted((REPO / folder).glob("*.md")):
            named += [path.name for block in replayed.findall(path.read_text("utf-8")) if COMMAND.search(block.replace("[", ""))
                      and "[--new-ledger <key>]" not in block]  # the synopsis UGD-15 documents runs nothing
    assert named == []
    assert "--new-ledger" not in ok(world.tessr(world.repo("any"), "explain", "E-ALLOC-ABSENT"), "explain").out
    helped = " ".join(ok(world.tessr(world.root / "any", "setup", "converge", "--help"), "help").out.split())
    assert "--new-ledger" in helped and "owns" in helped.partition("--new-ledger <key>")[2] + helped, helped
