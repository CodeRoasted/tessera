"""AC-627: no Ledger starts without a person's word, the first or a later one, and no message gives that word
for them (ADR-2.2). Every remote is a local bare repository, made with `started=False`: the harness gives no word here
(`World._worded`).

`numbered`: the upstream `U` declares `adr` and `notes` and holds both ledgers; DOC-1 landed with the declaration, DOC-2
and DOC-3 were minted and never landed. `copied`: a clone of `M`, a `git clone --bare` of `U`, which holds the branches
alone. `lost`: `U` with one Ledger deleted, and a fresh clone of it."""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import sys
from pathlib import Path

import pytest

from support.check import shim
from support.mcp import CLIENT, Mcp
from support.question import at_a_console, meanwhile, on_a_terminal
from support.view import ok
from support.world import SRC, Result, command_shim, path_first, run_bounded
from support.world import write_lf as _write_lf

ALLOC = "refs/tessera/alloc/"
ADR, NOTES = f"{ALLOC}adr", f"{ALLOC}notes"
BOTH = {ADR, NOTES}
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
CONFIG = ".tessera/registries.toml"
IN_LOCAL_MODE = 'name = "acme"\ndefault_branch = "main"\n\n[allocator]\nremote = ""\n'
DRAFT_ALL = '\n[policy]\ndraft = "all"\n'
CONVERGE, STOP_PLAN = "tessr setup converge", "tessr draft stop --plan"
PLACEHOLDER = "<the URL of the repository you forked>"
ROUTE = (f"git remote rename origin fork && git remote add origin {PLACEHOLDER} && git fetch origin && git remote "
         "set-head origin --auto && tessr system fetch")
KNOWN = "git remote rename origin fork && git remote rename upstream origin && tessr system fetch"
ANSWER = "[y/N]"


def owner_starts(*keys: str, command: str = CONVERGE) -> str:
    return (f"if a ledger ever gave numbers of {', '.join(keys)}: tessr explain E-ALLOC-ABSENT; if none did, the owner of "
            f"these numbers starts one at a terminal: {command}")


def question(where: str, *keys: str) -> str:
    """The question of ADR-2.2 for `keys`, `where` a remote's `origin (<URL>)` or `this clone`."""
    return (f"{where} holds no ledger of {', '.join(keys)}. Start their numbers "
            f"{'here' if where == 'this clone' else 'there'}? Answer no in a fork or a copy, or while a clone may "
            "hold a lost ledger: a new one gives its numbers again. Only the owner of these numbers answers: an agent stops and asks its user. "
            f"{ANSWER}")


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


def declared(repo: Path, more: str) -> dict[str, str]:
    """The configuration of `repo` with `more` at its end."""
    return {CONFIG: (repo / CONFIG).read_text("utf-8") + more}


def numbered(world, files: dict[str, str] | None = None, horizon: bool = False, policy: str = "") -> Path:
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
    if files or policy:
        landed(world, a, {**(files or {}), **(declared(a, policy) if policy else {})})
    return remote


def copied(world, remote: Path, name: str = "f") -> tuple[Path, Path]:
    """`M` and a clone of it."""
    copy = world.root / f"{name}-copy.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(copy))
    assert world.git(copy, "for-each-ref", "refs/tessera/") == ""
    return copy, world.clone(copy, name)


def lost(world, key: str, policy: str = "") -> tuple[Path, Path]:
    """`U` whose Ledger of `key` is deleted, and a clone made since, which never saw it."""
    remote = numbered(world, policy=policy)
    world.git(remote, "update-ref", "-d", f"{ALLOC}{key}")
    return remote, world.clone(remote, "fresh")


def local(world, name: str = "local", schema: str = REGISTRIES) -> Path:
    """A repository in Local mode that never had a remote, DOC-1 landed with its configuration, no Ledger started."""
    repo = world.repo(name, started=False)
    world.write_config(repo, schema.replace('name = "acme"\n', IN_LOCAL_MODE), None)
    write_lf(repo / "docs/adr/DOC-1.md", "# DOC-1 — One\n")
    world.commit_all(repo, "configuration")
    return repo


def unstarted(result: Result, *keys: str, then: str | None = None, where: str = "origin") -> str | None:
    """What differs, in one line, from the refusal for `keys` (their `next:` `then` when it is another one); None when
    nothing does. It reads the text or the JSON form."""
    said = (result.err + result.out).replace('\\"', '"')
    refusals = said.count("error[E-ALLOC-ABSENT]") + said.count('"code":"E-ALLOC-ABSENT"')
    if result.code != 1 or refusals != 1:
        return f"exit {result.code}, {refusals} refusals: {said[:400]}"
    for held in (f"{ALLOC}{keys[0]}", f"{where} holds no ledger of {', '.join(keys)},", "ask the repository's owner"):
        if held not in said:
            return f"no {held!r}: {said[:500]}"
    if "--new-ledger" in said:
        return f"it names the option: {said[-400:]}"
    found = re.search(r'(?:next: |"next":")(.*?)(?:"|$)', said[said.index("E-ALLOC-ABSENT"):], re.M)
    if found is None or found[1] != (then or owner_starts(*keys)):
        return f"another next: {found and found[1]}"
    return None


def noticed(result: Result, *keys: str, then: str | None = None, where: str = "origin") -> str | None:
    """What differs, in one line, from a `tessr init` that did the rest and says that `keys` wait: exit 0, the refusal's
    message and `next:` once as `notice[ledger]`, before the chain's last `next:` at the latest."""
    lines = (result.err + result.out).splitlines()
    at = [number for number, line in enumerate(lines) if line.startswith("tessr: notice[ledger]: ")]
    if result.code != 0 or len(at) != 1 or any("error[" in line for line in lines):
        return f"exit {result.code}, {len(at)} notices: {lines}"
    said, then = lines[at[0]], f"next: {then or owner_starts(*keys)}"
    for held in (f"{ALLOC}{keys[0]}", f"{where} holds no ledger of {', '.join(keys)},", "ask the repository's owner"):
        if held not in said:
            return f"no {held!r}: {said}"
    if at[0] + 1 == len(lines) or lines[at[0] + 1].strip() != then:
        return f"another next: {lines[at[0] + 1:]}"
    after = [line for line in lines[at[0] + 2:] if line.strip().startswith("next: ")]
    return f"{len(after)} next lines after it: {after}" if len(after) > 1 else None


def state_of(world, clone: Path, remote: Path) -> tuple[str, str, str]:
    """What a refusal leaves as it was: the clone's files and commit, and every ref of the repository that numbers."""
    return (world.git(clone, "status", "--porcelain"), world.git(clone, "rev-parse", "HEAD"),
            world.git(remote, "for-each-ref"))


ONE_REGISTRY = [("mint", "adr", "x"), ("mint", "adr", "x", "--plan"), ("adopt", "docs/adr/new.md"),
                ("adopt", "docs/adr/new.md", "--plan"), ("sync",), ("sync", "--plan")]
EVERY_REGISTRY = [("setup", "converge"), ("setup", "converge", "--json")]
INIT = [("init",), ("init", "--json"), ("init", "--defaults")]
CITING = {"cited": "", "cited-in-debt": '\n[citations]\ndebt = ["NOTES.md"]\n',
          "cited-in-history": '\n[citations]\nhistory = ["NOTES.md"]\n',
          "cited-excluded": '\n[citations]\nexclude = ["NOTES.md"]\n'}


def purged(world, remote: Path) -> None:
    """A Registry `later` declared, numbered, removed and purged in `U`, whose floor of its prefix is then `U`'s."""
    a = world.root / "a"
    before = (a / CONFIG).read_text("utf-8")
    landed(world, a, declared(a, LATER))
    ok(world.tessr(a, "setup", "converge", "--new-ledger", "later"), "the word for later")
    ok(world.tessr(a, "mint", "later", "x"), "LAT-1")
    world.git(a, "clean", "-qfd")
    landed(world, a, {CONFIG: before})
    plan = ok(world.tessr(a, "ledger", "purge", "later", "--plan", "--json"), "purge plan").json()
    ok(world.tessr(a, "ledger", "purge", "later", "--confirm", "later", "--digest", plan["digest"]), "purge")


def reset_once(world, remote: Path) -> None:
    a = world.root / "a"
    plan = ok(world.tessr(a, "ledger", "reset", "adr", "--floor", "10", "--plan", "--json"), "reset plan").json()
    ok(world.tessr(a, "ledger", "reset", "adr", "--floor", "10", "--confirm", "adr", "--digest", plan["digest"]), "reset")


def evidence(world, state: str) -> tuple[Path, Path, dict]:
    """The repository that numbers, a clone where `adr` waits, and what its refusal is expected to hold."""
    if state == "local":
        repo = local(world)
        return repo, repo, {"where": "this clone"}
    if state == "lost-beside-another":
        remote, clone = lost(world, "adr")
        return remote, clone, {"every": ("adr",)}
    files = {"NOTES.md": "See DOC-3.\n"} if state in CITING else None
    remote = numbered(world, files, horizon=state == "past-the-horizon", policy=CITING.get(state, ""))
    kept = {"floor": (purged, "refs/tessera/floor/LAT"), "reset": (reset_once, "refs/tessera/reset/adr/1")}.get(state)
    if kept is not None:
        kept[0](world, remote)
    copy, clone = copied(world, remote)
    if kept is not None:
        world.git(remote, "push", "-q", str(copy), f"{kept[1]}:{kept[1]}")
        assert set(world.remote_refs(copy)) == {kept[1]}, "the premise: the copy holds that ref alone"
    if state == "fingerprint":
        ok(world.tessr(clone, "system", "identity"), "identity")
        assert set(world.remote_refs(copy)) == {"refs/tessera/identity"}, "the premise"
    if state == "holder-known":
        world.git(clone, "remote", "add", "upstream", str(remote))
        return copy, clone, {"then": KNOWN}
    return copy, clone, {}


@pytest.mark.parametrize("state", ["a-copy", "past-the-horizon", "fingerprint", "floor", "reset", *CITING,
                                   "lost-beside-another", "holder-known", "local"])
def test_every_command_that_would_start_a_ledger_is_refused_alike_and_writes_nothing(world, state):
    # refs: AC-627
    remote, clone, expected = evidence(world, state)
    every = expected.pop("every", ("adr", "notes"))
    ok(world.tessr(clone, "mint", "adr", "--provisional", "A draft"), "a draft of adr, for sync")
    write_lf(clone / "docs/adr/new.md", "# New\n")
    before = state_of(world, clone, remote)
    found = {" ".join(argv): unstarted(world.tessr(clone, *argv), *keys, **expected)
             for commands, keys in ((ONE_REGISTRY, ("adr",)), (EVERY_REGISTRY, every)) for argv in commands}
    assert not {told: why for told, why in found.items() if why}, json.dumps(found, indent=1)
    assert state_of(world, clone, remote) == before
    if state == "holder-known":
        asked = at_a_console(world, clone, "setup", "converge", typed="y\n")
        assert ANSWER not in asked.err and unstarted(asked, *every, **expected) is None, asked.err
        assert state_of(world, clone, remote) == before
        asked = at_a_console(world, clone, "init", typed="y\n")
        assert ANSWER not in asked.err + asked.out and noticed(asked, *every, **expected) is None, asked.err + asked.out
    else:
        assert noticed(world.tessr(clone, "init"), *every, **expected) is None, world.tessr(clone, "init").out
    assert world.git(remote, "for-each-ref") == before[2], "an init that goes on started a Ledger"


def test_a_landed_number_shows_the_numbers_are_taken_and_nobody_is_asked(world):
    # refs: AC-627
    copy, clone = copied(world, numbered(world, {"docs/adr/DOC-2.md": "# DOC-2 — Two\n"}))
    before = state_of(world, clone, copy)
    asked = at_a_console(world, clone, "setup", "converge", typed="y\n")
    assert asked.code == 1 and "E-ALLOC-ABSENT" in asked.err and f"next: {ROUTE}\n" in asked.err, asked.err
    assert ANSWER not in asked.err + asked.out
    assert state_of(world, clone, copy) == before
    going = at_a_console(world, clone, "init", typed="y\n")
    said = going.err + going.out
    assert going.code == 0 and ANSWER not in said and "error[" not in said, said
    assert said.count("notice[ledger]") == 1 and said.count(f"next: {ROUTE}\n") == 1, said
    assert world.remote_refs(copy) == {}


@pytest.mark.parametrize("between", ["a-bump", "no-toml", "no-toml-then-a-bump"])
def test_a_bump_or_a_broken_configuration_declares_nothing(world, between):
    # refs: AC-627
    """D stays the commit that declared the registries, so DOC-4, landed after it, still shows that they were taken."""
    seed = world.repo("seed", started=False)
    current = REGISTRIES.replace('name = "acme"\n', 'name = "acme"\n\n[allocator]\nremote = "origin"\n')
    older = current.replace("schema = 15\n", "schema = 14\n")
    assert len({REGISTRIES, current, older}) == 3, "the premise: the configuration states its schema"

    def commit(files: dict[str, str], message: str) -> str:
        for name, text in files.items():
            write_lf(seed / name, text)
        return world.commit_all(seed, message)

    declaring = commit({CONFIG: current if between == "no-toml" else older,
                        "docs/adr/DOC-1.md": "# DOC-1 — One\n"}, "declared")
    four = commit({"docs/adr/DOC-4.md": "# DOC-4 — Four\n"}, "DOC-4")
    if between != "a-bump":
        commit({CONFIG: current + "\n[registries.adr\n"}, "a configuration that is no TOML")
    commit({CONFIG: current}, "the configuration this build reads")
    remote = world.bare(started=False)
    world.git(seed, "push", "-q", str(remote), "HEAD:main")
    clone = world.clone(remote, "f")
    before = state_of(world, clone, remote)
    named = f"though the default branch added DOC-4 at {four[:12]} after declaring the registry at {declaring[:12]}:"
    for asked in (world.tessr(clone, "mint", "adr", "x"), at_a_console(world, clone, "setup", "converge", typed="y\n")):
        assert (asked.code, asked.err.count("error[E-ALLOC-ABSENT]")) == (1, 1) and named in asked.err, asked.err
        assert ANSWER not in asked.err + asked.out and f"next: {ROUTE}\n" in asked.err, asked.err
        assert state_of(world, clone, remote) == before


@pytest.mark.parametrize("missing, works, given", [("notes", "adr", "DOC-4"), ("adr", "notes", "NOT-1")])
def test_a_registry_that_waits_holds_up_no_other(world, missing, works, given):
    # refs: AC-627
    remote, clone = lost(world, missing, "\n[policy]\nadopt_on_commit = true\n")
    assert ok(world.tessr(clone, "mint", works, "x", "--json"), "mint").json()["id"] == given
    write_lf(clone / f"docs/{works}/new.md", "# New\n")
    ok(world.tessr(clone, "adopt", f"docs/{works}/new.md"), "adopt")
    world.git(clone, "switch", "-qc", "work")
    ok(world.tessr(clone, "mint", works, "--provisional", "Drafted"), "a draft")
    ok(world.tessr(clone, "sync", "--plan"), "sync --plan")
    assert "-draft-" in " ".join(path.name for path in (clone / f"docs/{works}").iterdir())
    ok(world.tessr(clone, "sync"), "sync")
    assert "-draft-" not in " ".join(path.name for path in (clone / f"docs/{works}").iterdir()), "sync granted the draft"
    ok(world.tessr(clone, "setup", "hooks"), "hooks")
    counter = world.git(remote, "rev-parse", f"{ALLOC}{works}")
    write_lf(clone / f"docs/{works}/by-hook.md", "# By the hook\n")
    world.commit_all(clone, "the hook adopts")
    assert world.git(remote, "rev-parse", f"{ALLOC}{works}") != counter, "the hook granted a number"
    assert set(world.remote_refs(remote)) == {f"{ALLOC}{works}"}, "a Ledger was started with no word"
    assert unstarted(world.tessr(clone, "mint", missing, "x"), missing) is None, "the control: the other one waits"


def test_check_is_not_refused_for_a_ledger_that_waits_and_promises_no_adoption(world):
    # refs: AC-627, AC-134
    """A read judges the missing Ledger as its initialisation, exit 0, though the hook that would adopt the file under it
    is refused for want of the word; so `notice[adopt]`, which says that the hook adopts, is not printed."""
    remote, clone = lost(world, "notes", "\n[policy]\nadopt_on_commit = true\n")
    ok(world.tessr(clone, "setup", "hooks"), "hooks")
    write_lf(clone / "docs/notes/NOT-1.md", "# NOT-1 — A note\n")
    answer = ok(world.tessr(clone, "check", "--json"), "check").json()
    assert "adopt" not in answer, answer
    assert "notice[adopt]" not in ok(world.tessr(clone, "check"), "check").out
    world.git(clone, "add", "-A")
    commit = run_bounded(["git", "commit", "-q", "-m", "x"], cwd=clone, env=world.env, capture_output=True,
                         encoding="utf-8")
    assert commit.returncode != 0 and "error[E-ALLOC-ABSENT]" in commit.stdout + commit.stderr, commit
    assert set(world.remote_refs(remote)) == {f"{ALLOC}adr"}


@pytest.mark.parametrize("state", ["decided", "undecided", "cited"])
def test_no_read_gives_the_word_and_a_decided_tree_is_answered(world, state):
    # refs: AC-627
    files = {"undecided": {"docs/notes/draft.md": "# A draft\n"}, "cited": {"NOTES.md": "See DOC-3.\n"}}.get(state)
    copy, clone = copied(world, numbered(world, files))
    ok(world.tessr(clone, "setup", "hooks"), "hooks")
    before = state_of(world, clone, copy)
    reads = [("check",), ("check", "--tree", "default"), ("check", "--tree", "staged"), ("system", "pre-commit"),
             ("resolve", "DOC-1"), ("brief", "DOC-1"), ("status",)]
    said = {" ".join(argv): ran(world, clone, *argv) for argv in reads}
    if state == "decided":
        assert {told: result.code for told, result in said.items()} == {told: 0 for told in said}, said
    texts = {told: result.err + result.out for told, result in said.items()}
    with_door = Mcp(world, clone)
    try:
        for name, arguments in (("check", {}), ("resolve", {"address": "DOC-1"}), ("brief", {"address": "DOC-3"})):
            texts[f"mcp {name}"] = json.dumps(with_door.tool(name, arguments))
    finally:
        with_door.close()
    assert not {told: text for told, text in texts.items() if "--new-ledger" in text}, "a read gives the word"
    assert state_of(world, clone, copy) == before


ASKING = pytest.mark.parametrize("argv", [("setup", "converge"), ("init",)], ids=" ".join)


def answered_no(result: Result) -> Result:
    """`result` without its question, whose words the refusal shares."""
    return Result(result.code, result.out, re.sub(r"[^\n]* holds no ledger of [^\n]*\[y/N\] ?", "", result.err, count=1))


def waiting(argv: tuple[str, ...], result: Result, *keys: str, **expected) -> str | None:
    """`noticed` for an `init`, which goes on, and `unstarted` for any other command."""
    return (noticed if argv[0] == "init" else unstarted)(result, *keys, **expected)


@ASKING
@pytest.mark.parametrize("terminals", ["stdin,stderr,stdout", "stdin,stderr"])
def test_one_y_at_a_terminal_starts_every_ledger_and_the_question_comes_once(world, argv, terminals):
    # refs: AC-627
    copy, clone = copied(world, numbered(world))
    asked = question(f"origin ({copy})", "adr", "notes")
    planned = ok(world.tessr(clone, *argv, "--plan"), "the plan").out
    assert planned.count(f"would ask: {asked}\n") == 1, planned
    assert planned.index(ANSWER) < planned.index("would create ledger adr") < planned.index("would create ledger notes")
    assert world.git(copy, "for-each-ref", "refs/tessera/") == "", "a plan wrote"
    started = at_a_console(world, clone, *argv, typed="y\n", terminals=terminals)
    assert started.code == 0 and started.err.count(asked) == 1, started.err + started.out
    assert (started.err + started.out).count(ANSWER) == 1, started.err + started.out
    assert set(world.remote_refs(copy)) == BOTH

    other = world.clone(copy, "other")
    write_lf(other / "docs/adr/new.md", "# New\n")
    for command in (*ONE_REGISTRY, *EVERY_REGISTRY, *INIT):
        assert "E-ALLOC-ABSENT" not in (said := world.tessr(other, *command)).err + said.out, command
    world.git(other, "clean", "-qfd")
    world.git(other, "checkout", "-q", "--", ".")
    landed(world, other, declared(other, LATER))
    assert unstarted(world.tessr(other, "mint", "later", "x"), "later") is None, "a later Registry waits for its own word"
    ok(world.tessr(other, "mint", "adr", "x"), "and holds up no other")
    world.git(clone, "checkout", "-q", "--", ".")
    world.git(clone, "clean", "-qfd")
    world.git(clone, "pull", "-q", "--ff-only")
    later = at_a_console(world, clone, *argv, typed="y\n")
    assert later.code == 0 and later.err.count(question(f"origin ({copy})", "later")) == 1, later.err
    assert set(world.remote_refs(copy)) == BOTH | {f"{ALLOC}later"}
    again = at_a_console(world, clone, *argv, typed="y\n")
    assert (again.code, ANSWER in again.err + again.out) == (0, False), again.err


@ASKING
def test_a_first_ledger_in_local_mode_is_asked_for_too(world, argv):
    # refs: AC-627
    repo = local(world)
    asked = question("this clone", "adr", "notes")
    refused = at_a_console(world, repo, *argv, typed="n\n")
    assert refused.err.count(asked) == 1, refused.err
    assert waiting(argv, answered_no(refused), "adr", "notes", where="this clone") is None, refused.err + refused.out
    assert world.remote_refs(repo) == {}
    assert f"would ask: {asked}\n" in ok(world.tessr(repo, *argv, "--plan"), "the plan").out
    started = at_a_console(world, repo, *argv, typed="y\n")
    assert started.code == 0 and started.err.count(asked) == 1, started.err
    assert set(world.remote_refs(repo)) == BOTH
    assert ok(world.tessr(repo, "mint", "adr", "x", "--json"), "a mint").json()["id"] == "DOC-2"


@ASKING
def test_any_answer_but_y_and_any_stream_that_is_no_terminal_starts_nothing(world, argv):
    # refs: AC-627
    copy, clone = copied(world, numbered(world))
    ok(world.tessr(clone, "init"), "what an init writes, before the count of what a refusal writes")
    ok(world.tessr(clone, "mint", "adr", "--provisional", "A draft"), "a draft of adr, for sync")
    write_lf(clone / "docs/adr/new.md", "# New\n")
    before = state_of(world, clone, copy)
    for typed in ("n\n", "\n", "", "yes\n", "yes please\n", "y y\n"):
        refused = at_a_console(world, clone, *argv, typed=typed)
        assert refused.err.count(ANSWER) == 1, (typed, refused.err)
        assert waiting(argv, answered_no(refused), "adr", "notes") is None, (typed, refused.err + refused.out)
        assert state_of(world, clone, copy) == before, typed
    for terminals, options in (("stdin,stdout", ()), ("stderr,stdout", ()), ("stdin,stderr,stdout", ("--json",)),
                               *((("stdin,stderr,stdout", ("--defaults",)),) if argv == ("init",) else ())):
        refused = at_a_console(world, clone, *argv, *options, typed="y\n", terminals=terminals)
        assert ANSWER not in refused.err + refused.out, (terminals, options, refused.err)
        if argv == ("init",) and options == ("--json",):
            assert (refused.code, refused.json()["waiting"]) == (0, ["adr", "notes"]), refused.out + refused.err
        else:
            assert waiting(argv, refused, "adr", "notes") is None, (terminals, options, refused.err + refused.out)
        assert state_of(world, clone, copy) == before, (terminals, options)
    for other in ONE_REGISTRY:
        refused = at_a_console(world, clone, *other, typed="y\n")
        assert ANSWER not in refused.err + refused.out and unstarted(refused, "adr") is None, (other, refused.err)
        assert state_of(world, clone, copy) == before, other


@ASKING
@pytest.mark.parametrize("typed", ["Y\n", " y \n", "\tY  \n"], ids=["capital", "spaces", "both"])
def test_a_y_counts_in_either_case_and_with_spaces_around_it(world, argv, typed):
    # refs: AC-627
    copy, clone = copied(world, numbered(world))
    started = at_a_console(world, clone, *argv, typed=typed)
    assert started.code == 0 and started.err.count(ANSWER) == 1, started.err
    assert set(world.remote_refs(copy)) == BOTH


def fetch_lines(world, clone: Path) -> str:
    return world.git(clone, "config", "--get-all", "remote.origin.fetch")


def test_an_init_with_ledgers_that_wait_does_all_the_rest_and_says_who_starts_them(world):
    # refs: AC-627
    """The control is an `init` of the upstream, where nothing waits: the hook and the fetch lines are the same."""
    remote = numbered(world)
    settled = world.clone(remote, "settled")
    ok(world.tessr(settled, "init"), "init where nothing waits")
    copy, plain = copied(world, remote)
    clones = {"plain": plain, **{name: world.clone(copy, name) for name in ("json", "defaults", "answered-no")}}
    told = {"plain": world.tessr(clones["plain"], "init"), "defaults": world.tessr(clones["defaults"], "init", "--defaults"),
            "answered-no": answered_no(at_a_console(world, clones["answered-no"], "init", typed="n\n"))}
    assert {name: noticed(result, "adr", "notes") for name, result in told.items()} == dict.fromkeys(told), told
    as_json = ok(world.tessr(clones["json"], "init", "--json"), "init --json").json()
    assert as_json["waiting"] == ["adr", "notes"], as_json
    last = [line.strip() for line in told["plain"].out.splitlines() if line.strip().startswith("next: ")][-1]
    assert f"next: {as_json['next']}" == last, (as_json, told["plain"].out)
    hook = (settled / ".git/hooks/pre-commit").read_bytes()
    for name, clone in clones.items():
        assert (clone / ".git/hooks/pre-commit").read_bytes() == hook, name
        assert fetch_lines(world, clone) == fetch_lines(world, settled), name
    assert world.remote_refs(copy) == {}
    assert "waiting" not in ok(world.tessr(settled, "init", "--json"), "nothing waits").json()


@pytest.mark.skipif(os.name == "nt" or not os.geteuid(), reason="this account enters every folder")
@pytest.mark.parametrize("mode", [0o000, 0o500])
def test_an_init_refused_after_a_ledger_that_waits_says_that_refusal(world, mode):
    # refs: AC-627
    copy, clone = copied(world, numbered(world))
    shut = clone.parent / "shut"
    shut.mkdir()
    world.git(clone, "config", "core.hooksPath", str(shut))
    shut.chmod(mode)
    try:
        told, as_json = world.tessr(clone, "init"), world.tessr(clone, "init", "--json")
    finally:
        shut.chmod(0o755)
    assert told.code == 1 and f"error[E-CONVERGE-PATH]: {shut.as_posix()}: " in told.err, told.out + told.err
    answer = as_json.json()
    assert (as_json.code, answer["refused"], answer["error"]["code"]) == (1, "hooks", "E-CONVERGE-PATH"), as_json
    assert world.remote_refs(copy) == {}
    assert noticed(world.tessr(clone, "init"), "adr", "notes") is None, "the premise: two ledgers wait"


def test_a_teammates_init_beside_a_lost_ledger_goes_on_and_its_mints_do(world):
    # refs: AC-627
    _, clone = lost(world, "notes")
    assert noticed(world.tessr(clone, "init"), "notes") is None, world.tessr(clone, "init").out
    assert (clone / ".git/hooks/pre-commit").is_file()
    assert ok(world.tessr(clone, "mint", "adr", "x", "--json"), "mint").json()["id"] == "DOC-4"


def test_a_convergence_that_waits_for_a_word_has_converged_every_other_registry(world):
    # refs: AC-627
    remote, clone = lost(world, "notes")
    landed(world, clone, {CONFIG: (clone / CONFIG).read_text("utf-8").replace('"DOC"', '"DEC"')})
    before = world.git(remote, "rev-parse", ADR)
    assert unstarted(world.tessr(clone, "setup", "converge"), "notes") is None
    assert world.git(remote, "rev-parse", ADR) != before, "adr was not converged"
    assert ok(world.tessr(clone, "mint", "adr", "x", "--json"), "mint").json()["id"] == "DEC-4"
    assert set(world.remote_refs(remote)) == {ADR}


@ASKING
def test_a_real_terminal_is_asked_with_the_output_sent_elsewhere(world, argv):
    # refs: AC-627
    copy, clone = copied(world, numbered(world))
    started = on_a_terminal(world, clone, *argv, typed="y\n")
    assert started.code == 0 and started.err.count(ANSWER) == 1 and ANSWER not in started.out, started.err
    assert set(world.remote_refs(copy)) == BOTH


def test_a_ledger_started_while_the_question_waits_is_used_as_it_stands(world):
    # refs: AC-627
    copy, clone = copied(world, numbered(world))
    other = world.clone(copy, "other")

    def the_owner_starts_it_elsewhere() -> None:
        world.first_ledgers(other, "adr", "notes")
        assert ok(world.tessr(other, "mint", "adr", "Elsewhere", "--json"), "mint").json()["id"] == "DOC-2"

    started = meanwhile(world, clone, "setup", "converge", act=the_owner_starts_it_elsewhere, typed="y\n")
    assert started.code == 0, started.err
    assert ok(world.tessr(clone, "mint", "adr", "Here", "--json"), "mint").json()["id"] == "DOC-3", "given once"


def validation(world, clone: Path) -> tuple[str, Result]:
    """The digest `draft stop --plan` prints, and that plan."""
    planned = ok(world.tessr(clone, *STOP_PLAN.split()[1:]), "draft stop --plan")
    return re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1], planned


POLICY = pytest.mark.parametrize("policy", ["", DRAFT_ALL], ids=["a-branch-that-drafts", "every-act-drafted"])


def drafting(world, clone: Path, policy: str, registry: str) -> None:
    world.git(clone, "switch", "-qc", "work")
    if not policy:
        ok(world.tessr(clone, "draft", "start"), "draft start")
    ok(world.tessr(clone, "mint", registry, "Drafted"), "a mint while drafting")
    world.commit_all(clone, "a draft")


@POLICY
def test_a_validation_asks_for_the_ledgers_it_writes_in_and_grants_on_y(world, policy):
    # refs: AC-627, AC-275
    remote, clone = lost(world, "adr", policy)
    drafting(world, clone, policy, "adr")
    asked = question(f"origin ({remote})", "adr")
    before = state_of(world, clone, remote)
    digest, planned = validation(world, clone)
    assert planned.out.count(f"would ask: {asked}\n") == 1, planned.out
    assert "adr: computed against ledger (not created yet)" in planned.out.splitlines(), planned.out
    apply = ("draft", "stop", "--digest", digest)
    then = owner_starts("adr", command=STOP_PLAN)
    assert unstarted(world.tessr(clone, *apply), "adr", then=then) is None, world.tessr(clone, *apply).err
    refused = at_a_console(world, clone, *apply, typed="n\n")
    assert refused.err.count(asked) == 1 and unstarted(refused, "adr", then=then) is None, refused.err
    assert state_of(world, clone, remote) == before
    granted = at_a_console(world, clone, *apply, typed="y\n")
    assert granted.code == 0 and granted.err.count(asked) == 1, granted.err + granted.out
    assert set(world.remote_refs(remote)) == BOTH
    assert (clone / "docs/adr/DOC-2.md").is_file(), sorted((clone / "docs/adr").iterdir())


@POLICY
def test_an_init_in_a_tree_that_drafts_asks_nothing_and_names_the_validation(world, policy):
    # refs: AC-627
    remote, clone = lost(world, "adr", policy)
    drafting(world, clone, policy, "adr")
    (clone / ".git/hooks/pre-commit").unlink(missing_ok=True)
    then = owner_starts("adr", command=STOP_PLAN)
    planned = ok(world.tessr(clone, "init", "--plan"), "init --plan")
    assert "would ask: " not in planned.out + planned.err and noticed(planned, "adr", then=then) is None, planned.out
    assert not (clone / ".git/hooks/pre-commit").exists(), "a plan wrote"
    asked = at_a_console(world, clone, "init", typed="y\n")
    assert ANSWER not in asked.err + asked.out and noticed(asked, "adr", then=then) is None, asked.err + asked.out
    assert (clone / ".git/hooks/pre-commit").is_file() and set(world.remote_refs(remote)) == {NOTES}


@POLICY
def test_a_drafting_tree_with_a_ledger_that_waits_names_the_validation_and_drafts_an_ending(world, policy):
    # refs: AC-627
    remote, clone = lost(world, "adr", policy)
    drafting(world, clone, policy, "adr")
    planned = world.tessr(clone, "sync", "--plan")
    assert unstarted(planned, "adr", then=owner_starts("adr", command=STOP_PLAN)) is None, planned.err + planned.out
    refused = world.tessr(clone, "retire", "DOC-1", "--now", "--force", "--reason", "x")  # DOC-1 is bound
    assert refused.code == 1 and "error[E-DRAFT-SHARED]" in refused.err and "E-ALLOC-ABSENT" not in refused.err, refused.err
    line = refused.err.splitlines()[-1].removeprefix("  next: ")
    command = line[line.index("tessr retire DOC-1"):]
    assert "--now" not in line and "--reason" in command, line
    drafted = run_bounded(["sh", "-c", command], cwd=clone, env={**world.env, **shim(world.root)}, capture_output=True,
                          encoding="utf-8")
    assert drafted.returncode == 0, f"{command}: {drafted.stdout}{drafted.stderr}"
    assert "DOC-1" in (clone / ".tessera/moves").read_text("utf-8"), "the retirement is drafted"
    assert set(world.remote_refs(remote)) == {NOTES}


@pytest.mark.parametrize("shape", ["a-branch-that-drafts", "every-act-drafted", "one-registry"])
def test_an_unnumbered_file_is_drafted_and_granted_where_the_ledger_waits(world, shape):
    # refs: AC-627
    """In a repository of one Registry, nothing but the validation's own fetch shows that the Ledger is absent."""
    policy = DRAFT_ALL if shape == "every-act-drafted" else ""
    if shape == "one-registry":
        remote = world.seeded_remote(REGISTRIES[:REGISTRIES.index("[registries.notes]")],
                                     {"docs/adr/DOC-1.md": "# DOC-1 — One\n"}, started=False)
        clone = world.clone(remote, "fresh")
    else:
        remote, clone = lost(world, "adr", policy)
    world.git(clone, "switch", "-qc", "work")
    if not policy:
        ok(world.tessr(clone, "draft", "start"), "draft start")
    write_lf(clone / "docs/adr/new.md", "# New\n")
    [found] = [error for error in world.tessr(clone, "check", "--json").json()["errors"] if "docs/adr/new.md" in
               json.dumps(error)]
    assert "tessr adopt docs/adr/new.md --plan" in found["next"] and "setup converge" not in found["next"], found
    planned = ok(world.tessr(clone, "adopt", "docs/adr/new.md", "--plan"), "adopt --plan")
    assert re.search(r"^drafted: ", planned.out, re.M), planned.out
    ok(world.tessr(clone, "adopt", "docs/adr/new.md"), "adopt")
    checked = world.tessr(clone, "check", "--json").json()
    assert not [error for error in checked["errors"] if "docs/adr" in json.dumps(error)], checked["errors"]
    world.commit_all(clone, "a drafted adoption")
    digest, stop = validation(world, clone)
    assert re.search(r"DOC-2\b", stop.out) and ANSWER in stop.out, stop.out
    ok(at_a_console(world, clone, "draft", "stop", "--digest", digest, typed="y\n"), "the validation")
    assert ok(world.tessr(clone, "resolve", "DOC-2", "--json"), "resolve").json()["state"] == "bound"


@POLICY
def test_a_validation_that_writes_nothing_in_a_registry_that_waits_asks_nothing(world, policy):
    # refs: AC-627
    remote, clone = lost(world, "adr", policy)
    drafting(world, clone, policy, "notes")
    digest, planned = validation(world, clone)
    assert ANSWER not in planned.out + planned.err
    granted = at_a_console(world, clone, "draft", "stop", "--digest", digest, typed="y\n")
    assert granted.code == 0 and ANSWER not in granted.err + granted.out, granted.err + granted.out
    assert (clone / "docs/notes/NOT-1.md").is_file() and set(world.remote_refs(remote)) == {NOTES}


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
    # refs: AC-627
    copy, clone = copied(world, numbered(world))
    world.git(clone, "remote", "set-url", "origin", SECRET_URL)
    real = shutil.which("git", path=world.env["PATH"])
    shims = world.root / "serving-git"
    command_shim(shims, "git", SERVING_GIT.format(copy=copy.as_posix(), url=SECRET_URL, git=Path(real).as_posix()))
    env = {"PATH": path_first(shims, world.env["PATH"])}
    asked = at_a_console(world, clone, "setup", "converge", typed="n\n", env=env)
    assert asked.err.count(ANSWER) == 1 and "example.invalid/r" in asked.err, asked.err
    planned = world.tessr(clone, "setup", "converge", "--plan", env=env)
    assert "would ask: " in planned.out and "example.invalid/r" in planned.out, planned.out + planned.err
    for result in (asked, planned, world.tessr(clone, "mint", "adr", "x", env=env)):
        assert "s3cret" not in result.out + result.err, result.err


def test_the_option_is_the_word_for_the_registry_it_names_alone(world):
    # refs: AC-627
    copy, clone = copied(world, numbered(world))
    before = state_of(world, clone, copy)
    alone = ("setup", "converge", "--new-ledger", "adr")
    said = world.tessr(clone, *alone)
    assert unstarted(said, "notes") is None, said.err
    refused = at_a_console(world, clone, *alone, typed="n\n")
    assert refused.err.count(question(f"origin ({copy})", "notes")) == 1 and unstarted(refused, "notes") is None, refused.err
    assert state_of(world, clone, copy) == before, "the run lacked the word for notes, and started adr"
    ok(world.tessr(clone, *alone, "--new-ledger", "notes"), "both words")
    assert set(world.remote_refs(copy)) == BOTH


def test_the_option_and_a_y_each_give_their_word(world):
    # refs: AC-627
    copy, clone = copied(world, numbered(world))
    started = at_a_console(world, clone, "setup", "converge", "--new-ledger", "adr", typed="y\n")
    assert started.code == 0 and started.err.count(question(f"origin ({copy})", "notes")) == 1, started.err
    assert set(world.remote_refs(copy)) == BOTH


@pytest.mark.parametrize("words", [("adr",), ("adr", "notes")], ids="-".join)
def test_the_option_is_refused_for_a_registry_that_has_its_ledger(world, words):
    # refs: AC-627
    remote, clone = lost(world, "notes")
    before = state_of(world, clone, remote)
    options = [part for key in words for part in ("--new-ledger", key)]
    for _ in range(2):  # the first run has fetched nothing yet, the second has
        told = world.tessr(clone, "setup", "converge", *options, "--json").error()
        assert (told["code"], told["location"], told["next"]) == (
            "E-CLI-USAGE", "--new-ledger", "run it again without --new-ledger adr") and "adr" in told["message"], told
    assert state_of(world, clone, remote) == before, "notes was started, or a file written"


CHANGES = {
    "a-schema-bump": lambda text: text.replace("schema = 14", "schema = 15"),
    "a-new-prefix": lambda text: text.replace('"DOC"', '"DEC"'),
    "a-new-title": lambda text: text.replace('"Decisions"', '"Choices"'),
    "a-new-folder": lambda text: text.replace('"docs/adr"', '"docs/decisions"'),
    "a-new-template": lambda text: text.replace('path = "docs/adr"\n',
                                                'path = "docs/adr"\nfile_name = "{PREFIX}-{n}-{title}.md"\n'),
    "a-scope": lambda text: text.replace('name = "acme"\n', 'name = "acme"\nscope = "acme"\n'),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_change_that_starts_no_numbers_asks_nothing(world, change):
    # refs: AC-627
    changed = CHANGES[change]
    remote = world.seeded_remote(REGISTRIES, {"README.md": "Nothing.\n"}, started=False)
    a = world.clone(remote, "a")
    world.first_ledgers(a, "adr", "notes")
    text = (a / CONFIG).read_text("utf-8")
    if change == "a-schema-bump":  # what the default branch holds before the bump: this build reads no schema 14
        text = text.replace("schema = 15", "schema = 14")
        landed(world, a, {CONFIG: text})
    assert changed(text) != text, "the premise: the configuration changes"
    landed(world, a, {CONFIG: changed(text)})
    for argv in (("setup", "converge"), ("init",)):
        said = at_a_console(world, a, *argv, typed="y\n")
        assert said.code == 0 and ANSWER not in said.err + said.out, said.err + said.out
    assert set(world.remote_refs(remote)) == BOTH
    ok(world.tessr(a, "mint", "adr", "x"), "the same Ledger goes on")


def test_a_second_clone_and_a_draft_ask_nothing(world):
    # refs: AC-627
    remote = numbered(world)
    copy, clone = copied(world, remote)
    second = world.clone(remote, "second")
    said = [at_a_console(world, second, "init", typed="y\n")]
    for repo in (second, clone):
        world.git(repo, "switch", "-qc", "work")
        said += [at_a_console(world, repo, *argv, typed="y\n")
                 for argv in (("mint", "adr", "--provisional", "x"), ("draft", "start"), ("mint", "adr", "y"))]
    for result in said:
        assert result.code == 0 and ANSWER not in result.err + result.out, result.err + result.out
    assert world.remote_refs(copy) == {}


def test_a_registry_declared_on_a_branch_asks_nothing_until_it_lands(world):
    # refs: AC-627
    remote = numbered(world)
    clone = world.clone(remote, "second")
    ok(world.tessr(clone, "setup", "hooks"), "hooks")
    world.git(clone, "switch", "-qc", "work")
    ok(world.tessr(clone, "draft", "start"), "draft start")
    ok(world.tessr(clone, "mint", "notes", "Drafted"), "a draft of another Registry")
    for name, text in declared(clone, LATER).items():
        write_lf(clone / name, text)
    world.commit_all(clone, "later, declared on a branch")
    said = [at_a_console(world, clone, "check", typed="y\n")]
    digest, planned = validation(world, clone)
    said += [planned, at_a_console(world, clone, "draft", "stop", "--digest", digest, typed="y\n")]
    for result in said:
        assert result.code == 0 and ANSWER not in result.err + result.out, result.err + result.out
    assert set(world.remote_refs(remote)) == BOTH


def test_a_local_repository_publishes_its_ledgers_to_an_empty_remote_and_is_asked_nothing(world):
    # refs: AC-627
    repo = local(world)
    world.first_ledgers(repo, "adr", "notes")
    assert ok(world.tessr(repo, "mint", "adr", "Two", "--json"), "mint").json()["id"] == "DOC-2"
    bare = world.bare("empty.git", started=False)
    world.git(repo, "remote", "add", "origin", str(bare))
    world.write_config(repo, REGISTRIES)
    world.commit_all(repo, "a remote")
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "remote", "set-head", "origin", "--auto")
    published = at_a_console(world, repo, "setup", "converge", typed="n\n")
    assert (published.code, ANSWER in published.err + published.out) == (0, False), published.err
    assert set(world.remote_refs(bare)) == BOTH
    assert ok(world.tessr(repo, "mint", "adr", "Three", "--json"), "mint").json()["id"] == "DOC-3"


def test_the_way_out_of_a_copy_runs_as_printed(world):
    # refs: AC-627
    remote = numbered(world)
    copy, clone = copied(world, remote)
    before = world.git(copy, "for-each-ref")
    assert unstarted(world.tessr(clone, "mint", "adr", "x"), "adr") is None, "the premise: the refusal names explain"
    explained = " ".join(ok(world.tessr(clone, "explain", "E-ALLOC-ABSENT"), "explain").out.split())
    assert ROUTE in explained, explained
    command = ROUTE.replace(PLACEHOLDER, remote.as_posix())
    done = run_bounded(["sh", "-c", command], cwd=clone, env=world.env, capture_output=True, encoding="utf-8")
    assert done.returncode == 0, f"{command}: {done.stdout}{done.stderr}"
    assert ok(world.tessr(clone, "mint", "adr", "Four", "--json"), "mint").json()["id"] == "DOC-4"
    assert world.git(clone, "rev-parse", "--abbrev-ref", "@{u}") == "fork/main"
    assert world.git(copy, "for-each-ref") == before


COMMAND = re.compile(r"converge\b[^`\n]*--new-ledger|^\s*tessr\b.*--new-ledger", re.M)


def test_no_text_of_the_package_names_the_option_as_a_command(world):
    # refs: AC-627
    """`next:` lines and explained codes are string constants of the source, docstrings apart. An example and a case
    are Markdown."""
    named = []
    for path in sorted((SRC / "tessr").rglob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        lone = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
        named += [f"{path.name}:{node.lineno}" for node in ast.walk(tree)
                  if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in lone
                  and COMMAND.search(node.value)]
    for path in sorted((SRC / "tessr/manual").rglob("*.md")):
        named += [path.name] if "--new-ledger" in path.read_text("utf-8") else []
    assert named == []
    anywhere = world.repo("any")
    assert "--new-ledger" not in ok(world.tessr(anywhere, "explain", "E-ALLOC-ABSENT"), "explain").out
    helped = " ".join(ok(world.tessr(anywhere, "setup", "converge", "--help"), "help").out.split())
    option = helped.partition("options:")[2].partition("--new-ledger ")[2]
    assert "owns" in option and "script" in option, helped
