"""The rows an engine over a knowledge folder serves, and its import cache (ADR-30.2.6, 2.7), in this process: no
engine is started and no git is run.

- Every row of the endpoint table is either served or refused `E-KB-READONLY` before anything runs; a row added to
  the table is refused until it is named served.
- The import cache is keyed by the engine's build, the trust file's bytes and each file's name and bytes: a second
  import under the same key reads it, any of them changed builds again, and deleting it changes no answer."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
from concurrent.futures import Future
from pathlib import Path

import pytest

from support import kbimport
from support.kb import Exporter, canonical, manifest_with, public, raw_zip, unzipped
from support.kbrepos import Sandbox
from tessr.doors import mcp
from tessr.engine import engine as engine_module, kbservice
from tessr.engine.kbservice import SERVED, KnowledgeService
from tessr.foundation.errors import TesseraError, operand
from tessr.kb import trust as trusting
from tessr.foundation.wire import ENDPOINTS
from tessr import stated_version

ADR_30_SERVES = {("GET", "/v1/status"), ("GET", "/v1/kinds"), ("POST", "/v1/list"), ("POST", "/v1/registry"),
                 ("POST", "/v1/resolve"), ("POST", "/v1/cites"), ("POST", "/v1/citers"), ("POST", "/v1/brief"),
                 ("POST", "/v1/hint"), ("POST", "/v1/find"), ("POST", "/v1/session"), ("GET", "/v1/door"),
                 ("POST", "/v1/door/admit"), ("GET", "/v1/engine"), ("POST", "/v1/kb/import"), ("POST", "/v1/door"),
                 ("POST", "/v1/shutdown")}
"""ADR-30.2.6's served rows, `find`'s among them."""


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> Path:
    """A knowledge folder holding the canned view's file, marked trusted, and the service's environment."""
    (tmp_path / "out").mkdir()
    run = Exporter(tmp_path / "out", monkeypatch, capsys).run(public("remove"), "public")
    assert run.code == 0, run.err
    made = kbimport.folder(tmp_path / "kb", [run.file], kbimport.trust(trusted=(run.file.name,)))
    return made


def restart(folder: Path) -> str:
    """The clause every refusal of a folder's import ends its `next:` with (AC-581): the folder is read when its
    engine starts, so a fix takes effect once that engine is stopped."""
    return f", then stop the folder's engine: tessr system engine stop --kb {operand(folder.as_posix())}"


def service(folder: Path, cache: Path) -> KnowledgeService:
    made = KnowledgeService(folder, {"XDG_CACHE_HOME": str(cache), "HOME": str(cache)})
    made.load()
    return made


def test_ac582_every_row_of_the_table_is_served_or_refused_read_only(folder, tmp_path):
    assert SERVED == ADR_30_SERVES, SERVED ^ ADR_30_SERVES
    over = service(folder, tmp_path / "cache")
    table = {(row.method, row.path) for row in ENDPOINTS}
    assert ADR_30_SERVES <= table, ADR_30_SERVES - table
    wrong = []
    for row in sorted(table):
        try:
            over.refuse_unserved(*row)
            refused = None
        except TesseraError as refusal:
            refused = refusal.diagnostics[0]
        if row in SERVED:
            expected = refused is None
        else:
            expected = (refused is not None and refused.code == "E-KB-READONLY" and refused.location == row[1]
                        and refused.expected == "a clone of the repository" and refused.found == folder.as_posix())
        if not expected:
            wrong.append((row, refused))
    assert not wrong, f"rows neither served nor refused as ADR-30.2.6 states: {wrong}"
    assert len(table - ADR_30_SERVES) >= 30, "the table lost its writing rows: this proves nothing about them"


def test_check_s_refusal_says_each_part_was_judged_at_its_export(folder, tmp_path):
    over = service(folder, tmp_path / "cache")
    with pytest.raises(TesseraError) as caught:
        over.refuse_unserved("POST", "/v1/check")
    assert "each part was judged at its export" in caught.value.diagnostics[0].message
    with pytest.raises(TesseraError) as other:
        over.refuse_unserved("POST", "/v1/mint")
    assert "judged at its export" not in other.value.diagnostics[0].message


def test_a_second_import_under_the_same_key_reads_the_cache_and_answers_the_same(folder, tmp_path):
    cache = tmp_path / "cache"
    cold = service(folder, cache)
    assert cold.cache_hit is False
    held = list(cache.rglob(kbservice.CACHE_FILE))
    assert len(held) == 1 and folder not in held[0].parents, held
    warm = service(folder, cache)
    assert warm.cache_hit is True
    for ask in (lambda over: over.kinds(), lambda over: over.brief("ADR-1", "default"),
                lambda over: over.resolve("ADR-1.1", "default"), lambda over: over.status()):
        assert ask(warm) == ask(cold)
    held[0].unlink()
    again = service(folder, cache)
    assert again.cache_hit is False and again.brief("ADR-1", "default") == cold.brief("ADR-1", "default")


@pytest.mark.parametrize("change", ["trust", "file-bytes", "file-name", "build"])
def test_the_cache_is_not_read_once_what_keys_it_changed(folder, tmp_path, monkeypatch, change):
    cache = tmp_path / "cache"
    assert service(folder, cache).cache_hit is False
    assert service(folder, cache).cache_hit is True
    file = next(folder.glob("*.kb.zip"))
    if change == "trust":
        (folder / "trust.toml").write_bytes(kbimport.trust(trusted=(file.name,), extra="max_load_bytes = 1000000")
                                            .encode("utf-8"))
    elif change == "file-bytes":
        file.write_bytes(file.read_bytes() + b"\n")
    elif change == "file-name":
        shutil.move(file, folder / "renamed.kb.zip")
    else:
        monkeypatch.setattr(kbservice, "build_digest", lambda: "0" * 64)
    changed = service(folder, cache)
    assert changed.cache_hit is False, f"the cache was read though the {change} changed"
    if change in ("file-bytes", "file-name"):
        assert changed.status()["parts"] == [], "a file changed or renamed past its trust entry is still served"


def test_the_import_writes_its_cache_outside_the_folder_which_it_never_writes(folder, tmp_path):
    before = sorted((entry.name, entry.read_bytes()) for entry in folder.iterdir())
    over = service(folder, tmp_path / "cache")
    over.kinds()
    assert sorted((entry.name, entry.read_bytes()) for entry in folder.iterdir()) == before
    assert over.runtime.dir.parent == tmp_path / "cache" / "tessera" / "kb", over.runtime.dir


def rewritten(folder: Path, **stamp: object) -> None:
    """The folder's file written again with keys of its manifest's `stamp` changed, or its top-level keys when the
    name starts with `top_`, its members' digests stated again."""
    file = next(folder.glob("*.kb.zip"))
    members = unzipped(file.read_bytes())
    manifest = json.loads(members["manifest.json"])
    top = {name[4:]: value for name, value in stamp.items() if name.startswith("top_")}
    manifest["stamp"].update({name: value for name, value in stamp.items() if not name.startswith("top_")})
    members["manifest.json"] = canonical(manifest)
    file.write_bytes(raw_zip(list(manifest_with(members, **top).items())))


@pytest.mark.parametrize(("change", "trust", "code"), [
    ({"top_requires": ["future-feature", "withholds"]}, "", "E-KB-REQUIRES"),
    ({"top_format": 2}, "", "E-KB-FORMAT"),
    ({"top_format": 4}, "", "E-KB-FORMAT"),
    ({"committed": "2026-03-01T04:30:00Z"}, 'not_before = "2026-03-02"', "E-KB-STALE"),
    ({}, "max_load_bytes = 10", "E-KB-MEMBER"),
])
def test_a_file_the_import_cannot_read_or_admit_is_left_out_and_named_with_its_code(folder, tmp_path, change, trust,
                                                                                    code):
    """AC-327, AC-570, AC-580, engine side: what `tessr kb verify` refuses, the import leaves out under the same
    code."""
    file = next(folder.glob("*.kb.zip"))
    rewritten(folder, **change)
    (folder / "trust.toml").write_bytes(kbimport.trust(trusted=(file.name,), extra=trust).encode("utf-8"))
    over = service(folder, tmp_path / "cache")
    status = over.status()
    assert status["parts"] == [] and status["refused"] == [{"file": file.name, "code": code}], status
    with pytest.raises(TesseraError) as caught:
        over.kinds()
    refusal = caught.value.diagnostics[0]
    assert refusal.code == "E-KB-EMPTY" and refusal.found == f"{file.name} ({code})", refusal


def test_a_key_the_reader_does_not_know_is_read_past_and_changes_no_answer(folder, tmp_path):
    before = service(folder, tmp_path / "one")
    answers = [before.kinds(), before.brief("ADR-1", "default"), before.resolve("ADR-1.1", "default")]
    rewritten(folder, x="a key no reader declares")
    after = service(folder, tmp_path / "two")
    again = [after.kinds(), after.brief("ADR-1", "default"), after.resolve("ADR-1.1", "default")]

    def less(answer: dict) -> dict:
        return {key: value for key, value in answer.items() if key != "knowledge_base"}

    assert [less(answer) for answer in again] == [less(answer) for answer in answers]
    assert again[0]["knowledge_base"]["parts"][0]["identity"] != answers[0]["knowledge_base"]["parts"][0]["identity"]


def test_ac570_a_file_of_the_engine_s_own_version_is_not_said_to_be_newer(folder, tmp_path):
    # refs: AC-570
    rewritten(folder, tessera_version=stated_version())
    own = service(folder, tmp_path / "own")
    for answer in (own.kinds(), own.brief("ADR-1", "default")):
        assert [part["newer_tessera"] for part in answer["knowledge_base"]["parts"]] == [False], answer


def test_ac570_a_file_of_a_newer_tessera_is_served_and_said_to_be_newer(folder, tmp_path):
    own = service(folder, tmp_path / "own")
    assert [part["newer_tessera"] for part in own.kinds()["knowledge_base"]["parts"]] == [False]
    kept = tmp_path / "own-kb" / "kb"
    shutil.copytree(folder, kept)
    rewritten(folder, tessera_version="999.0.0")
    newer = service(folder, tmp_path / "newer")
    for answer in (newer.kinds(), newer.brief("ADR-1", "default"), newer.resolve("ADR-1", "default")):
        assert [part["newer_tessera"] for part in answer["knowledge_base"]["parts"]] == [True], answer
    box = Sandbox(tmp_path / "box")
    try:
        said = [kbimport.session(box, made.parent, [], "--kb", str(made))[0]["instructions"]
                for made in (kept, folder)]
    finally:
        kbimport.stop(box, kept)
        kbimport.stop(box, folder)
    assert said[0] == said[1] == f"{mcp.INSTRUCTIONS}\n\n{mcp.IMPORTED}", said


@pytest.mark.parametrize("trust", ['schema = 1\nsurprise = true\n', 'schema = 1\n[teams.app]\nscopes = ["app"]\n',
                                   'schema = 1\n[teams.app]\nkey = "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQ"\n'])
def test_ac583_a_trust_file_that_cannot_be_read_as_one_refuses_every_read_and_nothing_is_served(folder, tmp_path,
                                                                                               trust):
    (folder / "trust.toml").write_bytes(trust.encode("utf-8"))
    over = service(folder, tmp_path / "cache")
    for ask in (over.status, over.kinds, lambda: over.resolve("ADR-1", "default"), lambda: over.brief("ADR-1", "default"),
                lambda: over.policy("claude-code")):
        with pytest.raises(TesseraError) as caught:
            ask()
        refusal = caught.value.diagnostics[0]
        assert refusal.code == "E-KB-TRUST" and "trust.toml:" in refusal.location, refusal


def test_ac583_a_folder_with_no_trust_file_is_refused_at_its_path_and_no_file_is_refused_on_its_signature(folder,
                                                                                                         tmp_path):
    (folder / "trust.toml").unlink()
    over = service(folder, tmp_path / "cache")
    for ask in (over.status, over.kinds, lambda: over.resolve("ADR-1", "default"),
                lambda: over.policy("claude-code")):
        with pytest.raises(TesseraError) as caught:
            ask()
        refusal = caught.value.diagnostics[0]
        assert refusal.code == "E-KB-TRUST" and refusal.location == (folder / "trust.toml").as_posix(), refusal
        assert refusal.next == "place the deployment's trust file there" + restart(folder), refusal


def test_ac583_a_folder_that_holds_no_file_is_refused_as_empty_and_its_status_answers(folder, tmp_path):
    next(folder.glob("*.kb.zip")).unlink()
    over = service(folder, tmp_path / "cache")
    status = over.status()
    assert status["parts"] == [] and status["refused"] == [], status
    for ask in (over.kinds, lambda: over.resolve("ADR-1", "default"), lambda: over.brief("ADR-1", "default"),
                lambda: over.list_entries("adr", "default", 0)):
        with pytest.raises(TesseraError) as caught:
            ask()
        refusal = caught.value.diagnostics[0]
        assert (refusal.code, refusal.location, refusal.found) == ("E-KB-EMPTY", folder.as_posix(),
                                                                   "no *.kb.zip file"), refusal
        assert refusal.next == "place a knowledge base file and its .sig in the folder" + restart(folder), refusal


def test_the_hint_reads_the_parts_commit_alone_and_refuses_any_other_tree(folder, tmp_path):
    over = service(folder, tmp_path / "cache")
    commit = over.kinds()["knowledge_base"]["parts"][0]["commit"]
    for label in ("default", commit, over.kinds()["knowledge_base"]["parts"][0]["identity"]):
        answer = over.hint("what is ADR-1?", label)
        assert answer["coordinate"] == {"tree": "commit", "commit": commit} and answer["fetched"] is None, answer
    with pytest.raises(TesseraError) as caught:
        over.hint("what is ADR-1?", "worktree")
    assert caught.value.diagnostics[0].code == "E-KB-TREE" and commit in caught.value.diagnostics[0].message


def test_ac581_the_import_starts_once_the_engine_has_told_its_client_it_is_ready(folder, tmp_path, monkeypatch):
    """The import competes with nothing of the engine's own start (ADR-30.2.6, amended on 2026-12-16): it begins after
    the engine wrote its endpoint and its ready byte, so the handshake, which waits for nothing of the import, does not
    wait for an import holding the interpreter while the engine binds."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.delenv("TESSR_KB_DIR", raising=False)
    seen: dict[str, bool] = {}
    served: list[engine_module.Engine] = []
    told = tmp_path / "ready"
    # A file in place of the client's pipe: the ready byte is read off its size, on every OS (a pipe cannot be polled
    # on Windows, whose select reads sockets alone).
    write = os.open(told, os.O_WRONLY | os.O_CREAT | getattr(os, "O_BINARY", 0))
    started = engine_module.Engine.start

    def engine_started(self) -> None:
        served.append(self)
        started(self)

    def import_started(self) -> None:
        seen["endpoint"] = self.runtime.endpoint_path.exists()
        seen["ready"] = told.stat().st_size == 1
        served[0].queue.put((engine_module.Stop("the test has seen the import start"), Future(),
                             engine_module.Progress("shutdown")))

    monkeypatch.setattr(engine_module.Engine, "start", engine_started)
    monkeypatch.setattr(KnowledgeService, "start", import_started)
    try:
        assert engine_module.serve_knowledge(folder, write) == 0
    finally:
        with contextlib.suppress(OSError):  # the engine closes it once it told its client; a failed start does not
            os.close(write)
    assert seen == {"endpoint": True, "ready": True}, seen


def refusal_of(ask) -> object:
    with pytest.raises(TesseraError) as caught:
        ask()
    return caught.value.diagnostics[0]


def test_ac581_each_refusal_of_the_import_names_the_restart_after_its_fix(folder, tmp_path):
    """Every `E-KB-TRUST` and `E-KB-EMPTY` the engine's import raises ends its `next:` with the restart, after the fix
    AC-581 names for it: the trust file made readable, a file placed, the files the merge refuses fixed, or, for a
    refused line of the trust file, its `[mcp]` values included, the `next:` `tessr kb merge` prints for that line."""
    trust_path = folder / "trust.toml"
    kept = trust_path.read_bytes()
    trust_path.unlink()
    trust_path.mkdir()
    unreadable = refusal_of(service(folder, tmp_path / "a").status)
    assert (unreadable.code, unreadable.next) == ("E-KB-TRUST", "make the trust file readable" + restart(folder)), (
        unreadable)
    trust_path.rmdir()
    lines = {"unknown": b"schema = 1\nnot_a_key = 1\n", "mcp": b"schema = 1\n[mcp]\nmax_results = 0\n"}
    for case, data in lines.items():
        trust_path.write_bytes(data)
        over = service(folder, tmp_path / case)
        if case == "unknown":
            engine = refusal_of(over.status)
            merged = refusal_of(lambda: trusting.load(data, trust_path.as_posix()))
        else:
            engine = refusal_of(lambda: over.policy("claude-code"))
            merged = refusal_of(lambda: kbservice.mcp_policy(trusting.load(data, trust_path.as_posix()),
                                                             trust_path.as_posix(), "claude-code"))
        assert engine.code == "E-KB-TRUST" and engine.next == merged.next + restart(folder), (case, engine, merged)
    trust_path.write_bytes(kbimport.trust().encode("utf-8"))
    refused = refusal_of(lambda: service(folder, tmp_path / "none").kinds())
    out = operand((folder.parent / "merged.kb.zip").as_posix())
    assert (refused.code, refused.next) == (
        "E-KB-EMPTY", f"fix each file this merge refuses: tessr kb merge {operand(folder.as_posix())} --out {out}"
        + restart(folder)), refused
    trust_path.write_bytes(kept)
