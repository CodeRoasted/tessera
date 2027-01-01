"""A scope whose table is removed leaves nothing behind."""

from __future__ import annotations

import shutil
from types import SimpleNamespace

from support.scopes import landed, scopes_fixture
from support.view import ok
from support.world import run_bounded
from tessr.citations.scopes import last_unread, undeclared_stores
from tessr.foundation.gitio import Git


def test_a_scope_no_table_declares_leaves_with_the_record_of_the_tip_it_kept_out(tmp_path):
    """Read from the store's folder, without a fetch."""
    run_bounded(["git", "init", "-q", str(tmp_path / "repo")], check=True, capture_output=True)
    git = Git(tmp_path / "repo")
    stores = git.git_dir() / "tessera" / "scopes"
    for scope in ("pub", "kept"):
        (stores / f"{scope}.git").mkdir(parents=True)
        (stores / f"{scope}.git.unread").write_bytes(b"%s 99\n" % (b"0" * 40))
    assert last_unread(git, "pub") is not None, "the record is not read"
    assert undeclared_stores(git, SimpleNamespace(scopes={"kept": "https://example.test/kept"})) == ["pub"]
    assert last_unread(git, "pub") is None
    assert sorted(path.name for path in stores.iterdir()) == ["kept.git", "kept.git.unread"]


def test_a_scope_declared_again_is_fetched_whatever_failed_before_it_was_removed(world):
    # refs: ADR-33.2.3
    """The first address does not answer. The scope's table is taken away, `tessr system fetch` deletes its store, and the
    table then comes back with an address that answers: the next check fetches there."""
    clone, name = scopes_fixture(world).priv, ".tessera/registries.toml"
    declared = (clone / name).read_text("utf-8")
    table = declared[declared.index("[scopes.pub]"):]
    store = clone / ".git/tessera/scopes/pub.git"
    ok(world.tessr(clone, "system", "engine", "stop"), "the engine that fetched the scope")
    shutil.rmtree(store, ignore_errors=True)
    landed(world, clone, {name: declared.replace("/pub.git", "/gone.git")}, "an address that does not answer")
    for _ in range(2):
        said = world.tessr(clone, "check")
    assert "not fetched again until" in said.out + said.err, f"the premise: the failure is remembered: {said.out}{said.err}"
    citing = (clone / "docs/notes.md").read_text("utf-8")
    landed(world, clone, {name: declared.replace(table, ""), "docs/notes.md": "# Notes\n"}, "no scope, and nothing that cites it")
    world.tessr(clone, "system", "fetch")
    assert not store.exists(), "the premise: the store is deleted"
    landed(world, clone, {name: declared, "docs/notes.md": citing}, "the scope again")
    said = world.tessr(clone, "check")
    assert "not fetched again until" not in said.out + said.err, f"the scope is not fetched: {said.out}{said.err}"
    assert (store / "HEAD").exists(), "the scope has no store"
