"""What the language server answers for a served clone (ADR-25.2.1), and the Problems list beside the tokens
(ADR-25.2.6.1): a window opened through a link, a folder made after its buffer, a foreign Citation's range, a checkout
that takes the configuration away, and a fetch that brings a stricter policy."""

from __future__ import annotations

import queue
import time
from pathlib import Path

import pytest

from support.lsp import REFUSED_MODIFIER, Session, semantic_tokens
from support.scopes import PREFIX, initialised, scopes_fixture
from support.view import ok
from support.world import SYMLINKS, local_repo_with, strict_policy, write_lf

CITING = "docs/more.md"
UNKNOWN = "DEC-77"
WATCHING = {"didChangeWatchedFiles": {"dynamicRegistration": True, "relativePatternSupport": True},
            "semanticTokens": {"refreshSupport": True}}
QUIET = 4.0
"""Seconds with no diagnostics after which none is taken to come: a judgement here takes well under one."""


def citing(world) -> Path:
    """A clone whose `docs/more.md` cites an id no Ledger holds."""
    return local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n", CITING: f"See {UNKNOWN}.\n"},
                           adopt=("docs/dec",))


def last_diagnostics(session: Session, uri: str) -> list[dict] | None:
    """The last diagnostics published for `uri` once `QUIET` seconds pass with none; None when none was."""
    found, deadline = None, time.monotonic() + QUIET
    waiting = list(session.unread)
    session.unread.clear()
    while True:
        if waiting:
            message = waiting.pop(0)
        else:
            try:
                message = session.incoming.get(timeout=max(0.0, deadline - time.monotonic()))
            except queue.Empty:
                return found
            assert message is not None, "the server ended its output"
        if message.get("method") == "client/registerCapability":
            session.send({"id": message["id"], "result": None})
        if message.get("method") == "textDocument/publishDiagnostics" and message["params"]["uri"] == uri:
            found, deadline = message["params"]["diagnostics"], time.monotonic() + QUIET


def codes(found: list[dict] | None) -> list[str] | None:
    return None if found is None else [item["code"] for item in found]


def files(directory: Path) -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in directory.rglob("*") if path.is_file()}


def told(session: Session, before: dict[Path, bytes], after: dict[Path, bytes]) -> None:
    """The session told every path created (1), changed (2) or deleted (3) between two readings, as an editor does."""
    session.notify("workspace/didChangeWatchedFiles", {"changes": [
        {"uri": path.as_uri(), "type": 1 if path not in before else 3 if path not in after else 2}
        for path in sorted({*before, *after}) if before.get(path) != after.get(path)]})


@SYMLINKS
def test_a_window_opened_through_a_link_to_a_clone_is_served(world, tmp_path):
    # refs: ADR-25.2.1
    repo = citing(world)
    link = tmp_path / "link"
    link.symlink_to(repo, target_is_directory=True)
    session = Session(world, link)
    try:
        uri = session.open(CITING)
        assert codes(last_diagnostics(session, uri)) == ["E-CITE-UNKNOWN"]
        assert len(semantic_tokens(session, CITING)) == 1
    finally:
        session.close()


def test_a_buffer_opened_before_its_folder_exists_is_served_once_saved(world):
    # refs: ADR-25.2.1
    repo = citing(world)
    late, text = "docs/later/late.md", f"See {UNKNOWN}.\n"
    session = Session(world, repo, workspace=WATCHING)
    try:
        uri = session.open(late, text)
        last_diagnostics(session, uri)
        (repo / late).parent.mkdir(parents=True)
        write_lf(repo / late, text)
        world.git(repo, "add", late)
        session.notify("textDocument/didSave", {"textDocument": {"uri": uri}})
        session.notify("workspace/didChangeWatchedFiles", {"changes": [{"uri": uri, "type": 1}]})
        assert codes(last_diagnostics(session, uri)) == ["E-CITE-UNKNOWN"]
    finally:
        session.close()


@pytest.mark.parametrize("scope, code", [("zed", "E-CITE-SCOPE"), ("pub", "E-CITE-UNKNOWN")],
                         ids=["a scope not declared", "an id the scope does not hold"])
def test_an_error_at_a_foreign_citation_covers_it_whole(world, scope, code):
    # refs: AC-224, ADR-25.2.7
    priv = scopes_fixture(world).priv
    ok(world.tessr(priv, "system", "fetch"), "priv fetches pub")
    cited = f"{scope}::{PREFIX}-88"
    write_lf(priv / CITING, f"See {cited} here.\n")
    world.git(priv, "add", CITING)
    session = Session(world, priv)
    try:
        [found] = session.diagnostics(session.open(CITING))
        assert found["code"] == code, found
        at = found["range"]
        assert (at["start"]["character"], at["end"]["character"]) == (4, 4 + len(cited)), found
    finally:
        session.close()


def test_a_checkout_that_takes_the_configuration_away_clears_the_errors(world):
    # refs: ADR-25.2.6.1
    repo = citing(world)
    world.git(repo, "checkout", "-q", "-b", "older")
    world.git(repo, "rm", "-q", ".tessera/registries.toml")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "before Tessera")
    world.git(repo, "checkout", "-q", "main")
    session = Session(world, repo, workspace=WATCHING)
    try:
        uri = session.open(CITING)
        assert codes(last_diagnostics(session, uri)) == ["E-CITE-UNKNOWN"]
        before = files(repo)
        world.git(repo, "checkout", "-q", "older")
        told(session, before, files(repo))
        assert codes(last_diagnostics(session, uri)) == []
    finally:
        session.close()


def test_a_token_a_fetched_policy_refuses_has_its_reason_in_the_problems_list(world):
    # refs: ADR-25.2.6.1
    remote = world.bare("project.git")
    clone = initialised(world, remote, "clone")
    ok(world.tessr(clone, "mint", "adr", "First"), "mint")
    world.commit_all(clone, "an entry")
    world.git(clone, "push", "-q", "origin", "main")
    other = world.clone(remote, "other")
    config = other / ".tessera/registries.toml"
    write_lf(config, strict_policy(config.read_text("utf-8"), "adr"))
    world.git(other, "commit", "-q", "--no-verify", "-am", "a stricter policy")
    world.git(other, "push", "-q", "--no-verify", "origin", "main")
    write_lf(clone / CITING, f"See {PREFIX}-001.\n")
    world.git(clone, "add", CITING)
    session = Session(world, clone, workspace=WATCHING)
    try:
        uri = session.open(CITING)
        assert not last_diagnostics(session, uri)
        assert [token[3] & REFUSED_MODIFIER for token in semantic_tokens(session, CITING)] == [0]
        before = files(clone / ".git")
        world.git(clone, "fetch", "-q", "origin")
        told(session, before, files(clone / ".git"))
        found = last_diagnostics(session, uri)
        refused = [token for token in semantic_tokens(session, CITING) if token[3] & REFUSED_MODIFIER]
        assert not refused or found, f"refused tokens {refused}, diagnostics {found}"
    finally:
        session.close()
