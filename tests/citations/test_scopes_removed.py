"""A scope whose table is removed leaves nothing behind: read from the store's folder, without a fetch."""

from __future__ import annotations

from types import SimpleNamespace

from support.world import run_bounded
from tessr.citations.scopes import last_failure, last_unread, undeclared_stores
from tessr.foundation.gitio import Git


def test_a_scope_no_table_declares_leaves_with_the_record_of_its_failed_fetch_and_of_the_tip_it_kept_out(tmp_path):
    """A record left there would stop the lazy fetch of the scope once it is declared again, at an address that
    answers, for as long as a failure is remembered."""
    run_bounded(["git", "init", "-q", str(tmp_path / "repo")], check=True, capture_output=True)
    git = Git(tmp_path / "repo")
    stores = git.git_dir() / "tessera" / "scopes"
    for scope in ("pub", "kept"):
        (stores / f"{scope}.git").mkdir(parents=True)
        (stores / f"{scope}.git.failed").write_bytes(b"1.000\nfatal: no such repository\n")
        (stores / f"{scope}.git.unread").write_bytes(b"%s 99\n" % (b"0" * 40))
    assert last_failure(git, "pub") is not None and last_unread(git, "pub") is not None, "the records are not read"
    assert undeclared_stores(git, SimpleNamespace(scopes={"kept": "https://example.test/kept"})) == ["pub"]
    assert (last_failure(git, "pub"), last_unread(git, "pub")) == (None, None)
    assert sorted(path.name for path in stores.iterdir()) == ["kept.git", "kept.git.failed", "kept.git.unread"]
