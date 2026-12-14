"""The rows an engine over a knowledge folder serves, and its import cache (ADR-30.2.6, 2.7), in this process: no
engine is started and no git is run.

- Every row of the endpoint table is either served, refused by name as not built over an import, or refused
  `E-KB-READONLY` before anything runs; a row added to the table is refused until it is named served.
- The import cache is keyed by the engine's build, the trust file's bytes and each file's name and bytes: a second
  import under the same key reads it, any of them changed builds again, and deleting it changes no answer."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from support import kbimport
from support.kb import Exporter, public
from tessr.engine import kbservice
from tessr.engine.kbservice import SERVED, UNBUILT, KnowledgeService
from tessr.foundation.errors import TesseraError
from tessr.foundation.wire import ENDPOINTS

ADR_30_SERVES = {("GET", "/v1/status"), ("GET", "/v1/kinds"), ("POST", "/v1/list"), ("POST", "/v1/registry"),
                 ("POST", "/v1/resolve"), ("POST", "/v1/cites"), ("POST", "/v1/citers"), ("POST", "/v1/brief"),
                 ("POST", "/v1/hint"), ("POST", "/v1/session"), ("GET", "/v1/door"), ("POST", "/v1/door/admit"),
                 ("GET", "/v1/engine"), ("POST", "/v1/kb/import"), ("POST", "/v1/door"), ("POST", "/v1/shutdown")}
"""ADR-30.2.6's served rows that this branch's endpoint table declares (`find`'s row is declared by its own slice)."""


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> Path:
    """A knowledge folder holding the canned view's file, marked trusted, and the service's environment."""
    (tmp_path / "out").mkdir()
    run = Exporter(tmp_path / "out", monkeypatch, capsys).run(public("remove"), "public")
    assert run.code == 0, run.err
    made = kbimport.folder(tmp_path / "kb", [run.file], kbimport.trust(trusted=(run.file.name,)))
    return made


def service(folder: Path, cache: Path) -> KnowledgeService:
    made = KnowledgeService(folder, {"XDG_CACHE_HOME": str(cache), "HOME": str(cache)})
    made.load()
    return made


def test_every_row_of_the_table_is_served_named_unbuilt_or_refused_read_only(folder, tmp_path):
    assert SERVED | set(UNBUILT) == ADR_30_SERVES, (SERVED | set(UNBUILT)) ^ ADR_30_SERVES
    assert not SERVED & set(UNBUILT)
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
        elif row in UNBUILT:
            expected = refused is not None and refused.code != "E-KB-READONLY" and "does not answer" in refused.message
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
