"""The language server's diagnostics follow a fetch made outside it, and the server never fetches (AC-521,
ADR-25.2.6.1).

Each test drives `tessr system lsp` over stdio, as VS Code does, in `priv` of the scopes fixture (AC-423): `pub`'s store
fetched, then `pub` granting `ADR-3`, which a file of `priv`'s working tree cites, and a second clone of `priv`'s remote
granting the number after `priv`'s, which the buffer cites too. `tessr system fetch` then runs in a terminal, outside
the session, and the session is told every path that fetch created, changed or deleted in `priv`'s git directory, read
from a snapshot of that directory before and after it, as an editor watching `**/*` reports them; the server learns of
the fetch from those events alone."""

from __future__ import annotations

import json
import queue
import time
from pathlib import Path

import pytest

from support.lsp import Session, uri_path
from support.scopes import PREFIX, scopes_fixture
from support.view import ok
from support.world import write_lf

WATCHING = {"didChangeWatchedFiles": {"dynamicRegistration": True, "relativePatternSupport": True},
            "semanticTokens": {"refreshSupport": True}}
"""A client that offers the watchers' registration with relative patterns, and token refresh, as VS Code does."""
MORE = "docs/more.md"
CREATED, CHANGED, DELETED = 1, 2, 3


def snapshot(git_dir: Path) -> dict[Path, tuple[int, int, bytes]]:
    """Every file below `git_dir`: its size, its modification time and its bytes."""
    return {path: (path.stat().st_size, path.stat().st_mtime_ns, path.read_bytes())
            for path in sorted(git_dir.rglob("*")) if path.is_file()}


def changes(before: dict[Path, tuple[int, int, bytes]], after: dict[Path, tuple[int, int, bytes]]) -> list[dict]:
    """The events an editor reports between two snapshots: each path created, changed or deleted, with its kind."""
    return [{"uri": path.as_uri(), "type": CREATED if path not in before else DELETED if path not in after else CHANGED}
            for path in sorted({*before, *after}) if before.get(path) != after.get(path)]


def is_refresh(message: dict) -> bool:
    return message.get("method") == "workspace/semanticTokens/refresh"


def until(session: Session, awaited: str, done) -> list[dict]:
    seen = []
    while not seen or not done(seen[-1]):
        seen.append(session.next_message(awaited))
    return seen


def quiet(session: Session, seconds: float) -> list[dict]:
    """Every message the server writes within `seconds`, none awaited."""
    seen = list(session.unread)
    session.unread.clear()
    deadline = time.monotonic() + seconds
    while (left := deadline - time.monotonic()) > 0:
        try:
            message = session.incoming.get(timeout=left)
        except queue.Empty:
            break
        assert message is not None, "the server ended its output"
        seen.append(message)
    return seen


def codes_at(diagnostics: list[dict], text: str) -> list[tuple[str, str]]:
    """Each diagnostic's code and the text of the buffer from its start to the end of that line."""
    lines = text.split("\n")
    return [(item["code"], lines[item["range"]["start"]["line"]][item["range"]["start"]["character"]:])
            for item in diagnostics]


class Fetched:
    """`priv` of the scopes fixture with `pub`'s store fetched, then `pub` granting `ADR-3` and a second clone of
    `priv`'s remote granting `ADR-<n>`, the number after the last one `priv`'s Ledger view holds, each landing its
    document on its default branch; `docs/more.md`
    citing `pub::@-3` added to `priv`'s index (only a tracked file is in the Citation scope, UG-4), and the text that
    cites `ADR-<n>` too."""

    def __init__(self, world):
        self.world = world
        fixture = scopes_fixture(world)
        self.priv, self.pub = fixture.priv, fixture.pub
        ok(world.tessr(self.priv, "system", "fetch"), "priv fetches pub's store")
        third = ok(world.tessr(self.pub, "mint", "adr", "Third", "--json"), "pub grants a third").json()["id"]
        assert third == f"{PREFIX}-3", third
        other = world.clone(fixture.priv_remote, "priv-other")
        granted = ok(world.tessr(other, "mint", "adr", "Other", "--json"), "another clone of priv grants").json()["id"]
        assert granted == f"{PREFIX}-2", f"priv's view holds {PREFIX}-1 alone: {granted}"
        for clone, landing in ((self.pub, third), (other, granted)):
            world.commit_all(clone, f"{landing}: landed")
            world.git(clone, "push", "-q", "origin", "main")
        self.foreign, self.local = f"pub::{third}", granted
        self.text = f"# More\n\nSee {self.foreign}.\n"
        self.cited = self.text + f"And {self.local}.\n"
        write_lf(self.priv / MORE, self.text)
        world.git(self.priv, "add", MORE)
        self.git_dir = self.priv / ".git"
        self.after_fetch = [("E-CITE-PENDING", f"{self.local}.")]
        """What the fetch leaves: no finding at `pub::@-3`, which `pub`'s default branch holds at its fetched tip,
        and `ADR-<n>` allocated, its document on `priv`'s remote's default branch and not yet in `priv`'s working tree,
        so pending until `priv` takes that branch (UG-4)."""

    def session(self, workspace: dict | None = WATCHING) -> tuple[Session, str]:
        """A session of `priv` whose buffer of `docs/more.md` cites both, each with its finding; its registration
        answered when it made one."""
        session = Session(self.world, self.priv, workspace=workspace)
        if workspace is not None:
            [registration] = until(session, "the watchers' registration", lambda message: "method" in message)
            assert registration["method"] == "client/registerCapability", registration
            session.send({"id": registration["id"], "result": None})
            self.registration = registration["params"]
        uri = session.open(MORE)
        assert codes_at(session.diagnostics(uri), self.text) == [("E-CITE-UNKNOWN", f"{self.foreign}.")]
        session.change(uri, self.cited, 2)
        found = codes_at(session.diagnostics(uri), self.cited)
        assert found == [("E-CITE-UNKNOWN", f"{self.foreign}."), ("E-CITE-UNKNOWN", f"{self.local}.")], found
        return session, uri

    def refs(self) -> tuple[str, str]:
        """`git for-each-ref` in `priv` and in `pub`'s store."""
        return (self.world.git(self.priv, "for-each-ref"),
                self.world.git(self.git_dir / "tessera/scopes/pub.git", "for-each-ref"))

    def fetch(self) -> list[dict]:
        """`tessr system fetch` in `priv`, outside the session: every path it created, changed or deleted in `priv`'s
        git directory."""
        before = snapshot(self.git_dir)
        ok(self.world.tessr(self.priv, "system", "fetch"), "priv fetches")
        return changes(before, snapshot(self.git_dir))


def published_then_refreshed(session: Session, uri: str) -> tuple[list[dict], float]:
    """The diagnostics the judgement publishes for `uri`, read before the refresh that follows it, which is answered;
    and how long they took."""
    began = time.monotonic()
    seen = until(session, "the refresh after the fetch's judgement", is_refresh)
    published = [message["params"] for message in seen if message.get("method") == "textDocument/publishDiagnostics"]
    assert [entry["uri"] for entry in published] == [uri], seen
    session.send({"id": seen[-1]["id"], "result": None})
    return published[0]["diagnostics"], time.monotonic() - began


def test_ac521_the_registration_watches_the_ledger_view_and_the_stores_relative_to_the_git_directory(
        world):
    fetched = Fetched(world)
    session, _ = fetched.session()
    base = fetched.git_dir.resolve().as_uri()
    assert fetched.registration == {"registrations": [{
        "id": "workspace/didChangeWatchedFiles", "method": "workspace/didChangeWatchedFiles",
        "registerOptions": {"watchers": [{"globPattern": "**/*", "kind": 7},
                                         *({"globPattern": {"baseUri": base, "pattern": pattern}, "kind": 7}
                                           for pattern in ("refs/tessera/**", "packed-refs", "tessera/scopes/**"))]}}]}
    session.close()


def test_ac521_no_request_of_the_session_moves_a_ref(world):
    """A hover, a completion and a judgement leave `git for-each-ref` byte-equal in `priv` and in `pub`'s store."""
    fetched = Fetched(world)
    before = fetched.refs()
    session, uri = fetched.session()
    session.request("textDocument/hover", session.at(MORE, 2, 6))
    session.request("textDocument/completion", session.at(MORE, 3, 6))
    session.change(uri, fetched.cited + "\n", 3)
    session.diagnostics(uri)
    session.close()
    assert fetched.refs() == before, "a request of the language server moved a ref"


SUBSETS = {
    "every path": lambda path, git_dir: True,
    "the store's paths": lambda path, git_dir: path.is_relative_to(git_dir / "tessera/scopes/pub.git"),
    "the Ledger view's paths": lambda path, git_dir: (path.is_relative_to(git_dir / "refs/tessera")
                                                      or path == git_dir / "packed-refs"),
}
"""Which of the fetch's paths the notification holds: an editor reports them in whatever batches it likes."""


@pytest.mark.parametrize("subset", list(SUBSETS))
def test_ac521_a_fetch_outside_the_session_clears_both_findings_with_no_buffer_change(world, subset):
    """Before the build, the events of the fetch's paths, all in the git directory, judged nothing, and both
    `E-CITE-UNKNOWN` stayed until the next change of a buffer. Here the session publishes `docs/more.md` again with no
    finding at `pub::@-3` and `ADR-<n>` pending, and refreshes the tokens after; it then judges nothing more, though
    the judgement's own writes in the git directory are reported to it, as are `engine.json` and both logs."""
    fetched = Fetched(world)
    session, uri = fetched.session()
    events = [event for event in fetched.fetch()
              if SUBSETS[subset](uri_path(event["uri"]), fetched.git_dir)]
    assert events, f"the fetch changed no path of {subset}"
    judged_from = snapshot(fetched.git_dir)
    session.notify("workspace/didChangeWatchedFiles", {"changes": events})
    diagnostics, took = published_then_refreshed(session, uri)
    assert codes_at(diagnostics, fetched.cited) == fetched.after_fetch, \
        f"after the fetch, with no buffer changed: {diagnostics}"
    own = changes(judged_from, snapshot(fetched.git_dir))
    runtime = fetched.git_dir / "tessera"
    session.notify("workspace/didChangeWatchedFiles", {"changes": [*own, *(
        {"uri": (runtime / name).as_uri(), "type": CHANGED} for name in ("engine.json", "engine.log", "lsp.log"))]})
    later = quiet(session, 1.0 + 3 * took)
    assert not [message for message in later if message.get("method") in (
        "textDocument/publishDiagnostics", "workspace/semanticTokens/refresh")], \
        f"the session judged its own writes {[event['uri'] for event in own]}: {later}"
    session.close()


def test_ac521_without_dynamic_registration_the_findings_stay_until_a_buffer_changes(world):
    fetched = Fetched(world)
    session, uri = fetched.session(workspace=None)
    fetched.fetch()
    later = quiet(session, 2.0)
    assert not [message for message in later if message.get("method") == "textDocument/publishDiagnostics"], later
    session.change(uri, fetched.cited, 3)
    assert codes_at(session.diagnostics(uri), fetched.cited) == fetched.after_fetch, \
        "the next change of the buffer publishes the fetch's verdicts"
    session.close()
    sent = [json.loads(body).get("method") for body in session.transcript]
    assert "client/registerCapability" not in sent, sent
