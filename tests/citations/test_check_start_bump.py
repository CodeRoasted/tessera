"""A schema bump never moves the horizon (ADR-8.2, ADR-6.2, AC-352): a start declared beside it is refused before any
Citation is judged, since the reads it would bound are those the bump is judged through, and a section rewritten behind
that start would pass in silence. A tree that keeps the start it has, its own or the one it was forked with, moves none.

The Default branch is `support.upgrade.repository` at the released schema, `## 1. Errors`, which `README.md` cites,
rewritten by one commit, then one more commit."""

from __future__ import annotations

import pytest

from support.upgrade import (CITED_AT, CONFIG, MODES, NOTE_FOLDER, README, RELEASED, SPEC, TOOL, UNRELEASED,
                             Repository, at_schema, clean, given_twice, located, printed, repository, rewritten)

BOTH = pytest.mark.parametrize("mode", MODES)
FROM_RELEASED = pytest.mark.parametrize("schema", RELEASED)
START_AT = f"{CONFIG}#horizon.start"
BUMP_FIRST = {
    ("remote", "main"): "commit the schema bump alone and push it to origin main, then commit the move of the horizon and "
                        "push it",
    ("local", "main"): "commit the schema bump alone, then the move of the horizon",
    ("remote", "bump"): "land the schema bump alone on main (merge or pull request), then the move of the horizon",
    ("local", "bump"): "land the schema bump alone on main (merge or cherry-pick), then the move of the horizon",
}
"""The `next:` where the user stands (AC-343)."""


def start(commit: str) -> str:
    return f'\n[horizon]\nstart = "{commit}"\n'


def rewriting(world, mode: str, schema: int) -> tuple[Repository, dict[str, str]]:
    """The repository, and its two last commits by name: the one that rewrites the cited section, and the tip."""
    repo = repository(world, mode, schema)
    at = {"rewriting": repo.commit({SPEC: rewritten()}, "## 1. Errors rewritten"),
          "tip": repo.commit({"src/z.py": "z = 1\n"}, "one more commit")}
    return repo, at


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("where", ["rewriting", "tip"])
@pytest.mark.parametrize("branch", ["main", "bump"])
def test_a_bump_that_declares_a_start_is_refused_there_and_hides_no_rewritten_section(
        world, mode, schema, where, branch):
    # refs: AC-draft-3b2d9d-1, AC-352
    repo, at = rewriting(world, mode, schema)
    if branch != "main":
        repo.git("switch", "-q", "-c", branch)
    good = at_schema(repo.read(CONFIG), TOOL)
    repo.stage({CONFIG: good + start(at[where])})
    for argv in ((), ("--tree", "staged"), ("--tree", "staged", "--changed")):
        found = repo.check(*argv)
        assert located(found) == [("E-CHECK-START", START_AT)], (argv, found)
        assert found["errors"][0]["next"] == BUMP_FIRST[mode, branch], found
    hooked = repo.hooked()
    assert hooked.returncode != 0 and [said[:2] for said in printed(hooked)] == [("E-CHECK-START", START_AT)], hooked.stderr
    # Without the start, the same bump shows what the start hid.
    repo.stage({CONFIG: good})
    assert located(repo.check("--tree", "staged")) == [("E-CITE-IDENTITY", CITED_AT)]


def started(world, mode: str, schema: int, begins: str) -> tuple[Repository, dict[str, str]]:
    """The Default branch declaring its start at `begins`, by a build of `schema`, in a commit of its own."""
    repo, at = rewriting(world, mode, schema)
    repo.commit({CONFIG: repo.read(CONFIG) + start(at[begins])}, "the horizon")
    return repo, at


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("change", ["removed", "moved-back"])
def test_a_bump_that_drops_the_start_or_moves_it_back_is_refused_as_any_tree_and_fix_puts_it_back(
        world, mode, schema, change):
    # refs: AC-draft-3b2d9d-1, AC-352
    repo, at = started(world, mode, schema, "tip")
    text = at_schema(repo.read(CONFIG), TOOL)
    back = "" if change == "removed" else start(at["rewriting"])
    repo.stage({CONFIG: text.replace(start(at["tip"]), back)})
    found = repo.check("--tree", "staged")
    assert located(found) == [("E-CHECK-START", START_AT)], found
    assert found["errors"][0]["next"] == "tessr fix", found
    done = repo.tessr("fix")
    assert done.code == 0, done.out + done.err
    repo.git("add", "-A")
    clean(repo.check("--tree", "staged"), "the start put back")
    repo.passes_hook()


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("forked", ["after", "at-an-older-start"])
def test_control_a_bump_that_moves_no_start_is_judged_with_the_default_branch_s(world, mode, schema, forked):
    # refs: AC-draft-3b2d9d-1, AC-352
    """The start the Default branch declares, kept; or the older one that the branch's merge base declares, the Default
    branch's moved since. The Citation, introduced at that start, holds in each."""
    repo, at = rewriting(world, mode, schema)
    plain = repo.read(CONFIG)
    if forked == "at-an-older-start":
        repo.commit({CONFIG: plain + start(at["rewriting"])}, "the horizon")
    repo.git("branch", "bump")
    repo.commit({CONFIG: plain + start(at["tip"])}, "the horizon, moved")
    if forked == "after":
        repo.git("branch", "-f", "bump")
    repo.git("switch", "-q", "bump")
    repo.stage_bump()
    clean(repo.check("--tree", "staged"), "the bump staged")
    repo.passes_hook()


@BOTH
@FROM_RELEASED
def test_control_a_branch_forked_before_any_start_removes_none(world, mode, schema):
    # refs: AC-draft-3b2d9d-1, AC-352
    """It holds no start because its merge base holds none: no move, whatever its Citations are judged through."""
    repo, at = rewriting(world, mode, schema)
    repo.git("branch", "bump")
    repo.commit({CONFIG: repo.read(CONFIG) + start(at["tip"])}, "the horizon")
    repo.git("switch", "-q", "bump")
    repo.stage_bump()
    found = repo.check("--tree", "staged")
    assert "C4" in found["arms_run"] and "E-CHECK-START" not in [code for code, _ in located(found)], found


# -- Once the bump has landed -----------------------------------------------------------------------------------------

def cannot_be_declared(errors: list[dict], commit: str) -> str:
    """The one refusal of a start at `commit`, whose tree this build does not judge, so that it cannot vouch for what
    the start would put behind it; its `next:`."""
    assert [(error["code"], error["location"]) for error in errors] == [("E-CHECK-START", START_AT)], errors
    assert f"the horizon {commit[:12]} cannot be declared" in errors[0]["message"], errors
    return errors[0]["next"]


def refused_everywhere(repo: Repository, commit: str) -> str:
    """`tessr setup horizon <commit>` refuses, with `--plan` and without, and writes nothing; the same start written by
    hand is refused in every tree and by the hook. The one `next:` they all give, the tree as it was before."""
    held = repo.read(CONFIG)
    before = repo.ledgers(), repo.git("status", "--porcelain")
    said = set()
    for argv in (("--plan",), ()):
        done = repo.tessr("setup", "horizon", commit, *argv, "--json")
        assert done.code == 1, done.out + done.err
        error = done.json()["error"]
        said.add(cannot_be_declared(error if isinstance(error, list) else [error], commit))
        assert (repo.read(CONFIG), (repo.ledgers(), repo.git("status", "--porcelain"))) == (held, before)
    repo.stage({CONFIG: held + start(commit)})
    for argv in ((), ("--tree", "staged"), ("--tree", "staged", "--changed")):
        said.add(cannot_be_declared(repo.check(*argv)["errors"], commit))
    hooked = repo.hooked("the horizon moves")
    found = printed(hooked)
    assert hooked.returncode != 0 and [item[:2] for item in found] == [("E-CHECK-START", START_AT)], hooked.stderr
    said.add(found[0][2])
    repo.git("reset", "-q", "--hard", "HEAD")
    assert len(said) == 1, said
    return said.pop()


def command(line: str) -> list[str]:
    """The operands of the `tessr setup horizon` that a `next:` ends on."""
    named = line.rsplit(": ", 1)[-1]
    assert named.startswith("tessr setup horizon "), line
    return named.split()[1:]


def moved(repo: Repository, argv: list[str]) -> None:
    """The horizon moved by `tessr <argv>`, through the hook, and landed."""
    done = repo.tessr(*argv)
    assert done.code == 0 and argv[-1] in repo.read(CONFIG), done.out + done.err
    repo.git("add", "-A")
    clean(repo.check("--tree", "staged"), "the move staged")
    repo.passes_hook("the horizon moves")
    repo.push()
    clean(repo.check("--tree", "default"), "the move landed")


def bumped(repo: Repository) -> str:
    """The one-line bump landed on the Default branch by git alone, whatever `check` says of it; its commit."""
    return repo.commit({CONFIG: at_schema(repo.read(CONFIG), TOOL)}, "the bump")


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("where", ["rewriting", "tip"])
def test_a_start_before_the_landed_bump_is_refused_until_the_rewritten_section_is_answered_for(
        world, mode, schema, where):
    # refs: AC-352, AC-draft-3b2d9d-1
    """The commit of the older schema holds a finding, which its start would hide for good. The bump holds the same one,
    so no commit is a start yet and the `next:` names none; once a commit confirms the section, it names one that
    passes."""
    repo, at = rewriting(world, mode, schema)
    bump = bumped(repo)
    found = [("E-CITE-IDENTITY", CITED_AT)]
    assert located(repo.check("--tree", "default")) == found
    assert "tessr setup horizon" not in refused_everywhere(repo, at[where]), "every commit so far holds the finding"
    repo.stage({CONFIG: repo.read(CONFIG) + start(bump)})
    assert located(repo.check("--tree", "staged")) == [("E-CHECK-START", START_AT)]
    repo.git("reset", "-q", "--hard", "HEAD")
    assert located(repo.check("--tree", "default")) == found, "nothing hid the finding"
    confirmed = repo.tessr("fix", "confirm", "SPEC-1.1")
    assert confirmed.code == 0, confirmed.out + confirmed.err
    repo.git("add", "-A")
    repo.passes_hook("the section confirmed")
    repo.push()
    moved(repo, command(refused_everywhere(repo, at[where])))


@BOTH
@FROM_RELEASED
def test_a_start_at_a_clean_commit_before_the_landed_bump_is_refused_and_its_next_line_lands(world, mode, schema):
    # refs: AC-352, AC-draft-3b2d9d-1
    repo = repository(world, mode, schema)
    before = repo.git("rev-parse", "HEAD")
    bumped(repo)
    clean(repo.check("--tree", "default"), "the bump landed")
    moved(repo, command(refused_everywhere(repo, before)))


UNREADABLE = {"an-unreleased-schema": lambda text: at_schema(text, UNRELEASED),
              "a-key-no-schema-holds": lambda text: text.replace("counter_start = 1", "counter_start = 1\nbogus = 2"),
              "no-toml": lambda text: text + "\n[horizon\n"}


@BOTH
@pytest.mark.parametrize("damaged", UNREADABLE.values(), ids=UNREADABLE)
def test_a_start_at_a_configuration_no_reader_takes_is_refused(world, mode, damaged):
    # refs: AC-352, ADR-6.2
    repo = repository(world, mode, TOOL)
    good = repo.read(CONFIG)
    commit = repo.commit({CONFIG: damaged(good)}, "a configuration no reader takes")
    repo.commit({CONFIG: good}, "the configuration back")
    refused_everywhere(repo, commit)


# -- Where a number its history gave twice sends the user -------------------------------------------------------------

def sent_to(repo: Repository, ended: str) -> list[str]:
    """The move that the declaration of `note` is sent to: past the commit `ended`; the declaration then undone."""
    repo.stage({CONFIG: repo.read(CONFIG) + NOTE_FOLDER})
    found = repo.check("--tree", "staged")
    assert "E-HISTORY-NUMBER" in str(found["errors"]), found["errors"]
    sent = command(found["errors"][0]["next"])
    assert sent == ["setup", "horizon", ended], found["errors"]
    repo.git("reset", "-q", "--hard", "HEAD")
    return sent


def declares_note(repo: Repository) -> None:
    """The declaration passes the hook, lands, and `NOTE-1` is the document that states it now."""
    repo.stage({CONFIG: repo.read(CONFIG) + NOTE_FOLDER})
    clean(repo.check("--tree", "staged"), "the declaration staged")
    repo.passes_hook("note declared")
    repo.push()
    converged = repo.tessr("setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    clean(repo.check("--tree", "default"), "the declaration landed")
    assert "Palette" in repo.tessr("brief", "NOTE-1").out


@BOTH
@FROM_RELEASED
def test_a_number_given_twice_before_the_bump_is_cleared_by_the_next_lines_followed_to_the_end(world, mode, schema):
    # refs: AC-352, AC-draft-3b2d9d-1, RUL-159.4
    repo = repository(world, mode, schema)
    ended = given_twice(repo)
    bumped(repo)
    sent = sent_to(repo, ended)
    moved(repo, command(refused_everywhere(repo, sent[-1])))
    declares_note(repo)


@BOTH
@pytest.mark.parametrize("schema", [*RELEASED, TOOL])
def test_control_a_start_older_than_the_first_configuration_is_accepted_with_a_bump_landed_since_or_not(
        world, mode, schema):
    # refs: AC-352, RUL-159.4
    """Such a commit declares nothing, so no Citation of it is judged by any build: the move that `E-HISTORY-NUMBER`
    prints there is accepted, and clears it."""
    repo = repository(world, mode, schema)
    configured = {path: repo.read(path) for path in (CONFIG, SPEC, README)}
    repo.git("checkout", "-q", "--orphan", "rewritten")
    repo.git("rm", "-q", "-r", "-f", ".")
    ended = given_twice(repo)
    repo.commit(configured, f"the first configuration, at schema {schema}")
    repo.git("branch", "-M", "main")
    if mode == "remote":
        repo.git("push", "-q", "--force", "-u", "origin", "main")
    if schema != TOOL:
        bumped(repo)
    clean(repo.check("--tree", "default"), "before the declaration")
    moved(repo, sent_to(repo, ended))
    declares_note(repo)


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("where", ["bump", "later"])
def test_control_a_start_at_the_landed_bump_or_after_it_is_declared_and_lands(world, mode, schema, where):
    # refs: AC-352, AC-draft-3b2d9d-1
    repo = repository(world, mode, schema)
    at = {"bump": bumped(repo), "later": repo.commit({"src/z.py": "z = 1\n"}, "one more commit")}
    moved(repo, ["setup", "horizon", at[where]])


@BOTH
@FROM_RELEASED
def test_control_a_start_declared_before_the_bump_goes_on_holding_after_it(world, mode, schema):
    # refs: AC-352, AC-draft-3b2d9d-1
    """An upgrade changes no verdict: the start that a build of the older schema verified and landed is inherited by the
    bump and by every later tree, is recorded on the Ledger, and moves forward to the bump."""
    repo = repository(world, mode, schema)
    first = repo.git("rev-parse", "HEAD")
    repo.commit({CONFIG: repo.read(CONFIG) + start(first)}, "the horizon")
    repo.stage_bump()
    clean(repo.check("--tree", "staged"), "the bump staged")
    bump = repo.passes_hook()
    repo.push()
    clean(repo.check("--tree", "default"), "the bump landed")
    converged = repo.tessr("setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    repo.stage({"src/z.py": "z = 1\n"})
    clean(repo.check("--tree", "staged"), "a later commit staged")
    repo.passes_hook("a later commit")
    repo.push()
    clean(repo.check("--tree", "default"), "a later commit landed")
    moved(repo, ["setup", "horizon", bump])


@BOTH
def test_control_a_start_at_a_commit_whose_check_stops_at_an_absent_ledger_is_accepted(world, mode):
    # refs: AC-352, RUL-159.4
    """All at this tool's schema, no bump: `note` landed and never converged, and the commit that deletes the first
    `NOTE-1` also holds a file no name numbers, so its own check stops at the Ledger. No Citation is judged there, none
    is hidden: the move that `E-HISTORY-NUMBER` prints passes the hook and leaves the Default branch clean."""
    repo = repository(world, mode, TOOL)
    loose, note = "docs/note/loose.md", "docs/note/NOTE-1.md"
    repo.commit({CONFIG: repo.read(CONFIG) + NOTE_FOLDER, loose: "# Loose\n\nIt states no number.\n",
                 note: "# NOTE-1 — Retries\n\nThe first document speaks of retries and of clients.\n"}, "note declared")
    (repo.path / note).unlink()
    ended = repo.commit({}, "the first document deleted")
    (repo.path / loose).unlink()
    repo.commit({note: "# NOTE-1 — Palette\n\nAnother one, on colours: orange, blue, every shade.\n"}, "the second document")
    stopped = repo.check("--tree", ended)
    assert [error["code"] for error in stopped["errors"]] == ["E-CHECK-LEDGER"], stopped["errors"]
    found = repo.check("--tree", "default")
    assert "E-HISTORY-NUMBER" in str(found["errors"]), found["errors"]
    sent = command(found["errors"][0]["next"])
    assert sent == ["setup", "horizon", ended], found["errors"]
    moved(repo, sent)
