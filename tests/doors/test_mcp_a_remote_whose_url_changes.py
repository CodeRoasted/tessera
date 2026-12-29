"""What the engine's last fetch of the ledgers answers for, once the remote it was read from is another one (AC-560,
ADR-22.2.5): its URL changed by `git remote set-url`, by an `insteadOf` rule or while the fetch ran, or its name changed
at the same URL. On one engine, the next read fetches from the remote as it now is and gives the state its Ledger holds,
never `never allocated`. The login that a URL holds stands in nothing the engine writes or answers."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from support.mcp import Mcp
from support.unfetched import CONFIG, REGISTRIES, never_fetched, ok, published
from support.world import write_lf

FILES = {"docs/doc/DOC-1.md": "# DOC-1 — Harbour\n\nA text.\n", "docs/notes/NOTE-1.md": "# NOTE-1 — Tide\n\nA text.\n"}
A_SHELL = pytest.mark.skipif(sys.platform == "win32", reason="the remote's side is a shell script")
LOGIN = "robot:Wx7Qz-kept-private"


def granting(world) -> Path:
    """The first remote: it holds the Ledgers, and `DOC-2` is granted there and not landed."""
    remote = published(world, REGISTRIES, FILES)
    minted = ok(world.tessr(world.root / "first", "mint", "doc", "Quay", "--json")).json()
    assert minted["id"] == "DOC-2", minted
    return remote


def mirror_of(world, remote: Path) -> Path:
    """A remote that holds the same `main` and no Ledger."""
    mirror = world.bare("mirror.git")
    world.git(remote, "push", "-q", str(mirror), "main")
    world.git(mirror, "symbolic-ref", "HEAD", "refs/heads/main")
    return mirror


def refused(door: Mcp) -> str:
    answer = door.tool("brief", {"address": "DOC-2"})
    assert answer.get("isError") is True, f"DOC-2 stands in no file: {answer}"
    return answer["content"][0]["text"]


def held(door: Mcp) -> None:
    said = refused(door)
    assert "error[E-RESOLVE-PENDING]" in said, said
    assert [entry["address"] for entry in door.data("list", {"registry": "doc"})["entries"]] == ["DOC-1", "DOC-2"]


def served_by(world, clone: Path, first: str) -> Path:
    """`clone`'s fetches served by a script that runs `first` before it sends anything; the file that counts them."""
    log, script = world.root / "served", world.root / "serve.sh"
    write_lf(log, "")
    write_lf(script, f'#!/bin/sh\necho served >> "{log}"\n{first}\nexec git-upload-pack "$@"\n')
    script.chmod(0o755)
    world.git(clone, "config", "remote.origin.uploadpack", str(script))
    return log


@pytest.mark.parametrize("how", ["set-url", "insteadOf"])
def test_a_remote_whose_url_changed_is_asked_again(world, how):
    # refs: AC-560, ADR-22.2.5
    remote = granting(world)
    mirror = mirror_of(world, remote)
    clone = never_fetched(world, mirror)
    door = Mcp(world, clone)
    assert "error[E-RESOLVE-UNKNOWN]" in refused(door), "the premise: the mirror's fetch answered"
    if how == "set-url":
        world.git(clone, "remote", "set-url", "origin", str(remote))
    else:
        world.git(clone, "config", f"url.{remote}.insteadOf", world.git(clone, "config", "remote.origin.url"))
    held(door)
    assert door.close() == 0


@A_SHELL
def test_a_remote_whose_url_stays_is_asked_once(world):
    # refs: AC-560, ADR-22.2.5
    """The control: the mirror's fetch goes on answering while nothing changes."""
    clone = never_fetched(world, mirror_of(world, granting(world)))
    log = served_by(world, clone, ":")
    door = Mcp(world, clone)
    for _ in range(3):
        assert "error[E-RESOLVE-UNKNOWN]" in refused(door)
    assert (door.close(), log.read_text("utf-8").split()) == (0, ["served"])


@A_SHELL
@pytest.mark.parametrize("by", ["the door", "tessr system fetch"])
def test_a_url_changed_while_the_fetch_runs_is_asked_again(world, by):
    # refs: ADR-22.2.5
    """The mirror's own side of the fetch changes the URL, so the change always falls after the fetch began."""
    remote = granting(world)
    clone = never_fetched(world, mirror_of(world, remote))
    log = served_by(world, clone, f'env -u GIT_DIR git config --file "{clone}/.git/config" remote.origin.url "{remote}"')
    if by == "tessr system fetch":
        ok(world.tessr(clone, "system", "fetch"))  # before a door opens, whose first fetch would change the URL
    door = Mcp(world, clone)
    if by == "the door":
        door.tool("brief", {"address": "DOC-2"})
    assert world.git(clone, "remote", "get-url", "origin") == str(remote), "the premise: the URL changed"
    assert log.read_text("utf-8").split(), "the premise: a fetch ran"
    held(door)
    assert door.close() == 0


def test_a_second_remote_at_the_same_url_is_asked_for_itself(world):
    # refs: AC-560, ADR-22.2.5
    clone = never_fetched(world, granting(world))
    url = world.git(clone, "remote", "get-url", "origin")
    config = (clone / CONFIG).read_text("utf-8")
    assert config.count('remote = "origin"') == 1, config
    for name in ("second", "third"):
        world.git(clone, "remote", "add", name, url)
        assert world.git(clone, "for-each-ref", f"refs/remotes/{name}") == "", "the premise: no HEAD is recorded"
    write_lf(clone / CONFIG, config.replace('"origin"', '"second"'))
    door = Mcp(world, clone)
    held(door)
    marks = clone / ".git/tessera/high-water.json"
    assert marks.exists(), "the premise: the fetch wrote the marks"
    marks.unlink()
    write_lf(clone / CONFIG, config.replace('"origin"', '"third"'))
    held(door)
    assert "refs/tessera/fetched/third/" in world.git(clone, "for-each-ref", "refs/tessera/"), "third was not asked"
    assert door.close() == 0


@pytest.mark.parametrize("argv", [("resolve", "DOC-2"), ("brief", "DOC-2")], ids=" ".join)
def test_a_command_line_run_that_would_refuse_reads_its_own_fetch_and_not_the_engines_last(world, argv):
    # refs: ADR-22.2.5
    """The remote gains its Ledgers after the door's fetch found none, its URL and its `main` unchanged."""
    remote = published(world, REGISTRIES, FILES, ledgers=False)
    clone = never_fetched(world, remote)
    door = Mcp(world, clone)
    assert "error[E-RESOLVE-UNKNOWN]" in refused(door), "the premise: the door's fetch answered"
    colleague = world.clone(remote, "first")
    ok(world.tessr(colleague, "setup", "converge"))
    assert ok(world.tessr(colleague, "mint", "doc", "Quay", "--json")).json()["id"] == "DOC-2"
    said = world.tessr(clone, *argv)
    assert "error[E-RESOLVE-PENDING]" in said.err, said
    assert door.close() == 0


def test_a_status_that_would_not_refuse_reads_the_engine_s_last_fetch(world):
    # refs: ADR-22.2.5, ADR-26.2.8
    """`status` names no number that the answer lacks, so it starts no fetch: `tessr system fetch` shows the new Ledger."""
    remote = published(world, REGISTRIES, FILES, ledgers=False)
    clone = never_fetched(world, remote)
    ok(world.tessr(clone, "system", "fetch"))
    colleague = world.clone(remote, "first")
    ok(world.tessr(colleague, "setup", "converge"))
    ok(world.tessr(colleague, "mint", "doc", "Quay"))
    said = ok(world.tessr(clone, "status", "doc")).out
    assert "absent, judged as its initialisation" in said and "DOC-2" not in said, said
    ok(world.tessr(clone, "system", "fetch"))
    assert "DOC-2 · pending" in ok(world.tessr(clone, "status", "doc")).out


def holding(root: Path, text: bytes, but: set[Path]) -> list[str]:
    """Each file below `root` whose name or bytes hold `text`, those of `but` left out."""
    found = []
    for folder, _, names in os.walk(root):
        for path in (Path(folder, name) for name in names):
            if path not in but and path.is_file() and (text in path.read_bytes() or text in os.fsencode(path)):
                found.append(str(path))
    return found


@A_SHELL
@pytest.mark.parametrize("answers", [True, False], ids=["a-fetch-that-answers", "a-fetch-that-fails"])
def test_no_login_of_a_url_is_said_or_written(world, answers):
    # refs: ADR-22.2.5
    """The URL is an `ssh://` one with a login, its ssh a script that serves the mirror, or that fails."""
    mirror = mirror_of(world, granting(world))
    clone = never_fetched(world, mirror)
    ssh, log = world.root / "ssh.sh", world.root / "asked"
    serve = f'exec git-upload-pack "{mirror}"' if answers else "echo refused >&2; exit 255"
    write_lf(ssh, f'#!/bin/sh\necho "$@" >> "{log}"\n{serve}\n')
    ssh.chmod(0o755)
    world.git(clone, "config", "core.sshCommand", str(ssh))
    world.git(clone, "config", "ssh.variant", "ssh")
    world.git(clone, "remote", "set-url", "origin", f"ssh://{LOGIN}@host.invalid/acme.git")
    door = Mcp(world, clone)
    said = [refused(door), str(door.tool("list", {"registry": "doc"})), str(door.tool("check", {})),
            str(door.tool("hint", {"text": "see DOC-1"}))]
    assert ("E-RESOLVE-UNKNOWN" if answers else "E-CHECK-LEDGER") in said[0], said[0]
    for argv in (("system", "fetch"), ("system", "fetch", "--json"), ("find", "doc"), ("brief", "DOC-2"), ("check",),
                 ("status",), ("status", "--json"), ("system", "engine", "status")):
        done = world.tessr(clone, *argv)
        said.append(done.out + done.err)
    assert door.close() == 0
    secret = LOGIN.split(":")[1]
    assert secret in log.read_text("utf-8") and secret in (clone / ".git/config").read_text("utf-8"), "the premise"
    assert [text for text in said if secret in text] == []
    assert holding(world.root, secret.encode(), {log, clone / ".git/config"}) == []
