"""What the clone's last fetch of the ledgers found is the clone's (ADR-22.2.5, ADR-26.2.8): in a team whose remote holds no
Ledger, one fetch answers for every environment whose git gives the remote one URL, and a Ledger that a fetch brought is
never said not to exist.

The remote states `DOC-1`, which cites `DOC-2`, and `NOTE-1`. A read that takes the Ledger for one not started judges them
from the files; one that cannot tell is refused, and its hover shows no card. Each caller differs in `support.environment.
CALLER` and in `HOME`, and reaches the remote through the gate, which counts its fetches."""

from __future__ import annotations

import json
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from support.environment import (Gate, door_world, ended, left_running, made, patient, real_git, run, script, sent, started,
                                 stopped)
from support.lsp import Session
from support.unfetched import FILES, never_fetched, ok, published
from support.world import WAIT_SECONDS, path_first, run_bounded, write_lf

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the gate is a POSIX shell script")
CITING = "docs/doc/DOC-1.md"
MARKS = (".git/tessera/high-water.json", ".git/tessera/held.json")
"""What this clone keeps of the Ledger heads it saw, by which a read can refuse a Ledger that is gone: a test deletes it, so
that nothing but the answer of the last fetch is left to be right (a mark is not always written, ADR-2.2)."""
EARLIER = "(fetched earlier)"


class Team:
    """A clone whose remote holds no Ledger, its engine started by a caller whose fetch fails."""

    def __init__(self, world):
        self.world, self.gate, self.here = world, Gate(world), patient(world)
        self.remote = published(world, ledgers=False)
        self.clone = self.gate.behind(world, never_fetched(world, self.remote))
        ok(world.tessr(self.clone, "setup", "hooks"))
        stopped(world, self.clone)
        started(world, self.clone, {**self.caller("starter"), "GIT_SSH_COMMAND": "false"})

    def caller(self, name: str, **more: str) -> dict[str, str]:
        home = made(self.world.root / f"home-{name}")
        write_lf(home / ".gitconfig", "[user]\n\tname = Test\n\temail = test@example.invalid\n")
        return {**self.gate.caller(self.here, name), "HOME": str(home), **more}

    def of(self, repository: Path) -> dict[str, str]:
        """The variables that give the remote's name another URL, `repository`'s."""
        return {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{self.gate.url(repository)}.insteadOf",
                "GIT_CONFIG_VALUE_0": self.gate.url(self.remote)}

    def runs(self, name: str, *argv: str, **more: str):
        return run(self.world, self.clone, self.caller(name, **more), *argv)

    def asks(self, name: str, path: str, body: dict, **more: str) -> dict:
        status, text = sent(self.clone, "POST", path, {**body, "environment": self.caller(name, **more), "worktree": str(self.clone)})
        return {"status": status, **json.loads(text)}

    def card(self, name: str, **more: str) -> dict | None:
        """The card of a hover at `DOC-2`, None where the read is refused."""
        return self.asks(name, "/v1/locate", {"path": CITING, "line": 5, "character": 13}, **more).get("card")

    def projected(self, name: str, **more: str) -> dict:
        """The Ledgers that a judgement which never fetches takes for not started."""
        said = self.asks(name, "/v1/check", {"tree": "worktree", "changed": False, "fetched": False, "first": True}, **more)
        assert "E-ALLOC-REGRESSION" not in json.dumps(said), f"the premise: no mark is left to refuse the view: {said}"
        return said.get("projected") or {}

    def git(self, name: str, *argv: str):
        return run_bounded(["git", *argv], cwd=self.clone, env=self.caller(name), capture_output=True)

    def forgets_the_marks(self) -> None:
        for name in MARKS:
            (self.clone / name).unlink(missing_ok=True)

    def starts_the_ledgers(self) -> None:
        """Another clone starts them, and is granted `DOC-3`."""
        first = self.world.clone(self.remote, "first")
        ok(self.world.tessr(first, "setup", "converge"))
        assert ok(self.world.tessr(first, "mint", "doc", "Later", "--json")).json()["id"] == "DOC-3"
        ok(self.world.tessr(first, "system", "engine", "stop"))

    def commits(self, name: str, text: str):
        write_lf(self.clone / "NOTES.md", text)
        assert self.git(name, "add", "NOTES.md").returncode == 0
        return self.git(name, "commit", "-q", "-m", "notes")


@pytest.fixture
def team(world):
    return Team(world)


def hovered(team: Team, name: str) -> str:
    """What a language server started in the environment of `name` shows at `DOC-2`."""
    session = Session(door_world(team.world, team.caller(name)), team.clone)
    text = FILES[CITING]
    session.open(CITING, text)
    shown = session.request("textDocument/hover", session.at(CITING, 4, text.splitlines()[4].index("DOC-2") + 2))
    session.close()
    return json.dumps(shown)


def test_one_fetch_answers_every_read_of_another_environment(team):
    # refs: AC-draft-6aa761-1, ADR-22.2.5, ADR-26.2.8
    said = team.runs("one", "check")
    assert (said.code, team.gate.fetches("one")) == (0, 1), f"the premise: a check that fetches: {said}{team.gate.calls()}"
    before = len(team.gate.calls())
    assert (team.card("two") or {}).get("title") == "Quay", "a hover in another environment"
    hints = [team.asks(name, "/v1/hint", {"text": "see DOC-2"})["items"] for name in ("one", "two")]
    assert hints[0] and hints[0] == hints[1], hints
    for argv in (("check",), ("brief", "DOC-2"), ("resolve", "DOC-2")):
        said = team.runs("two", *argv)
        stamp = next(line for line in said.out.decode().splitlines() if line.startswith("stamp: "))
        assert said.code == 0 and stamp.endswith(EARLIER), f"{argv}: {said}"
        assert json.loads(team.runs("two", *argv, "--json").out)["fetched"] == "earlier", argv
    status = team.runs("two", "status")
    assert status.code == 0 and b"unknown" not in status.out, status
    team.runs("two", "system", "hint", "--hook", "claude-code", "--session")
    assert team.gate.calls()[before:] == [], f"fetches after the one that answered: {team.gate.calls()}"


def test_an_editor_of_another_environment_shows_what_a_terminal_s_fetch_found(team):
    # refs: AC-draft-6aa761-1, ADR-22.2.5
    """The language server never fetches."""
    assert "Quay" not in hovered(team, "editor"), "the premise: nothing has fetched yet"
    assert team.runs("terminal", "check").code == 0
    assert "Quay" in hovered(team, "editor")
    assert team.gate.fetches("editor") == 0, team.gate.calls()


def test_commits_and_a_merge_that_pass_fetch_nothing(team):
    # refs: AC-draft-6aa761-1, ADR-26.2.8
    assert team.runs("one", "check").code == 0
    before = len(team.gate.calls())
    for at in range(5):
        done = team.commits("two", f"# Notes\n\nIt follows DOC-{at % 2 + 1}, {at}.\n")
        assert done.returncode == 0, done.stderr.decode()
    for argv in (("switch", "-q", "-c", "side", "HEAD~1"), ("commit", "-q", "--allow-empty", "-m", "side"), ("switch", "-q", "main"),
                 ("merge", "-q", "--no-ff", "-m", "merged", "side")):
        done = team.git("two", *argv)
        assert done.returncode == 0 and b"tessr: error" not in done.stderr + done.stdout, (argv, done)
    assert team.world.git(team.clone, "rev-list", "--count", "--merges", "HEAD") == "1", "the premise: a merge commit"
    assert team.gate.calls()[before:] == [], f"a commit that passes fetched: {team.gate.calls()}"


def test_a_commit_that_would_be_refused_fetches_once_and_sees_a_ledger_started_meanwhile(team):
    # refs: AC-draft-6aa761-1, ADR-26.2.8
    """The second commit holds the document of the number that another clone was granted, since a citation of a number
    with no document here is refused `E-CITE-PENDING` whatever the Ledger holds."""
    assert team.runs("one", "check").code == 0
    done = team.commits("two", "# Notes\n\nIt follows DOC-3.\n")
    assert done.returncode != 0 and b"DOC-3" in done.stdout + done.stderr, done
    assert team.gate.fetches("two") == 1, f"one fetch, then the refusal: {team.gate.calls()}"
    team.starts_the_ledgers()
    shutil.copy(team.world.root / "first/docs/doc/DOC-3.md", team.clone / "docs/doc/DOC-3.md")
    assert team.git("two", "add", "docs/doc/DOC-3.md").returncode == 0
    done = team.commits("two", "# Notes\n\nIt follows DOC-3.\n")
    assert done.returncode == 0, done.stdout + done.stderr
    assert team.gate.fetches("two") == 2, team.gate.calls()


@pytest.mark.parametrize("change", ["a pull", "a URL set", "a new engine", "an environment of another URL"])
def test_one_more_fetch_answers_once_the_answer_no_longer_holds(team, change):
    # refs: AC-draft-6aa761-1, ADR-22.2.5
    more = {}
    assert team.runs("one", "check").code == 0
    if change == "a pull":
        other = team.world.clone(team.remote, "other")
        write_lf(other / "NOTES.md", "# Notes\n")
        team.world.git(other, "add", "-A")
        team.world.git(other, "commit", "-q", "--no-verify", "-m", "notes")
        team.world.git(other, "push", "-q", "origin", "main")
        assert team.git("hands", "pull", "-q").returncode == 0
    elif change == "a new engine":
        stopped(team.world, team.clone)
    else:
        copy = Path(shutil.copytree(team.remote, team.world.root / "copy.git"))
        if change == "a URL set":
            team.world.git(team.clone, "remote", "set-url", "origin", team.gate.url(copy))
        else:
            more = team.of(copy)
    for at in (1, 2):
        said = team.runs("two", "check", **more)
        assert (said.code, team.gate.fetches("two")) == (0, 1), f"check {at} after {change}: {said}{team.gate.calls()}"


# -- two environments, two URLs ----------------------------------------------------------------------------------------

@pytest.fixture
def apart(team):
    """`one`'s URL is a remote whose Ledgers are started, and `two`'s one that holds none."""
    none = Path(shutil.copytree(team.remote, team.world.root / "none.git"))
    team.starts_the_ledgers()
    return team, team.of(none)


def test_a_ledger_that_another_url_s_fetch_took_from_the_view_is_not_said_absent(apart):
    # refs: AC-draft-6aa761-1, ADR-22.2.5
    team, other = apart
    assert team.runs("one", "system", "fetch").code == 0
    assert (team.card("one") or {}).get("title") == "Quay" and team.projected("one") == {}, "the premise: the Ledger is held"
    team.forgets_the_marks()
    team.runs("two", "system", "fetch", **other)
    assert team.world.git(team.clone, "for-each-ref", "refs/tessera/fetched/") == "", "the premise: that fetch took the Ledgers away"
    team.forgets_the_marks()
    assert (team.projected("one"), team.card("one")) == ({}, None), "the first caller's Ledgers are said not to be started"


def test_a_ledger_just_fetched_is_seen_after_a_fetch_that_found_none(apart):
    # refs: AC-draft-6aa761-1, ADR-22.2.5
    """The other order, asked by each caller."""
    team, other = apart
    assert team.runs("two", "system", "fetch", **other).code == 0
    assert set(team.projected("two", **other)) == {"doc", "notes"}, "the premise: none is started where that fetch asked"
    assert (team.projected("one"), team.card("one")) == ({}, None), "another URL's fetch answers for the first caller"
    assert team.runs("one", "system", "fetch").code == 0
    for name, more in (("one", {}), ("two", other)):
        assert team.projected(name, **more) == {} and (team.card(name, **more) or {}).get("title") == "Quay", name


def test_a_ledger_is_not_said_absent_while_the_fetch_that_took_it_away_is_ending(apart):
    # refs: AC-draft-6aa761-1, ADR-22.2.5
    """The second caller's git is held once its fetch has written the view, before the engine reads that it ended."""
    team, other = apart
    ended_fetch, release = team.world.root / "fetch-ended", team.world.root / "release"
    slow = script(team.world.root / "slow/git", f"""case " $* " in *" fetch "*) "{real_git(team.world)}" "$@"; code=$?; touch "{ended_fetch}"
while [ ! -f "{release}" ]; do sleep 0.02; done; exit $code;; esac
exec "{real_git(team.world)}" "$@"
""")
    assert team.runs("two", "system", "fetch", **other).code == 0 and team.runs("one", "system", "fetch").code == 0
    assert team.projected("one") == {}, "the premise: the first caller's Ledgers are held"
    team.forgets_the_marks()
    env = team.caller("two", **other)
    held = left_running(team.world, team.clone, {**env, "PATH": path_first(slow.parent, env["PATH"])}, "system", "fetch")
    try:
        until = time.monotonic() + WAIT_SECONDS
        while not ended_fetch.exists():
            assert time.monotonic() < until and held.poll() is None, "the premise: a fetch that git has ended"
            time.sleep(0.01)
        assert team.world.git(team.clone, "for-each-ref", "refs/tessera/fetched/") == "", "the premise: the Ledgers are gone"
        team.forgets_the_marks()
        assert (team.projected("one"), team.card("one")) == ({}, None)
        assert (team.projected("two", **other), team.card("two", **other)) == ({}, None), "an answer that this fetch has not given yet"
    finally:
        release.touch()
    assert ended(held) is not None


# -- a read that a fetch crosses ----------------------------------------------------------------------------------------

def test_a_read_that_a_fetch_crosses_never_says_that_the_ledger_does_not_exist(team):
    # refs: AC-draft-6aa761-1, ADR-22.2.5
    """The reader's git holds the read before each of its calls up to the one that lists the view, then after that one, and
    another caller's fetch brings the Ledgers meanwhile."""
    root, real = made(team.world.root / "crossing"), real_git(team.world)
    program = script(root / "bin/git", f"""echo "$*" | tr '\\n' ' ' >> "{root}/calls"; echo >> "{root}/calls"
n=$(grep -c . "{root}/calls"); hold() {{ touch "{root}/reached"; while [ -f "{root}/$1" ]; do sleep 0.02; done; }}
if [ -f "{root}/before-$n" ]; then hold "before-$n"; fi
"{real}" "$@"; code=$?
if [ -f "{root}/after-$n" ]; then hold "after-$n"; fi
exit $code
""")
    more = {"PATH": path_first(program.parent, team.here["PATH"])}
    before = Path(shutil.copytree(team.remote, team.world.root / "before.git"))
    team.starts_the_ledgers()
    after = Path(shutil.copytree(team.remote, team.world.root / "after.git"))

    def remote_is(kept: Path) -> None:
        shutil.rmtree(team.remote)
        shutil.copytree(kept, team.remote)
        team.forgets_the_marks()

    def begun() -> None:
        """The last fetch, in the reader's environment, found no Ledger. A new engine each time: one keeps the marks that a file lost."""
        stopped(team.world, team.clone)
        for ref in team.world.git(team.clone, "for-each-ref", "--format=%(refname)", "refs/tessera/").splitlines():
            team.world.git(team.clone, "update-ref", "-d", ref)
        remote_is(before)
        assert team.runs("reader", "system", "fetch", **more).code == 0
        team.forgets_the_marks()
        assert set(team.projected("reader", **more)) == {"doc", "notes"}, "the premise: a Ledger that no fetch found is not started"
        for name in ("calls", "reached"):
            (root / name).unlink(missing_ok=True)

    begun()
    assert set(team.projected("reader", **more)) == {"doc", "notes"}, "the premise: the reader reads that answer"
    calls = (root / "calls").read_text("utf-8").splitlines()
    listing = next(at for at, call in enumerate(calls, 1) if "for-each-ref" in call and "refs/tessera/fetched/" in call)
    wrong = []
    for hold in (*(f"before-{at}" for at in range(1, listing + 1)), f"after-{listing}"):
        begun()
        remote_is(after)
        (root / hold).touch()
        with ThreadPoolExecutor(1) as beside:
            reading = beside.submit(team.projected, "reader", **more)
            try:
                until = time.monotonic() + WAIT_SECONDS
                while not (root / "reached").exists():
                    assert time.monotonic() < until and not reading.done(), f"the premise: {hold} is reached"
                    time.sleep(0.01)
                assert team.runs("fetcher", "system", "fetch").code == 0, hold
                team.forgets_the_marks()
            finally:
                (root / hold).unlink()
            if said := reading.result(WAIT_SECONDS):
                wrong.append((hold, calls[int(hold.split("-")[1]) - 1], said))
    assert not wrong, wrong
