"""An answer read from a folder above its clone (ADR-37.2.3, `engine.folder`): every field the engine's read answers
write a path of the clone in is written from the folder, and nothing else changes. Each answer below is a shape the
engine builds (the inventory of the read endpoints' fields), planted, so a field no fixture of the end-to-end tests
reaches is still held to the rule."""

from __future__ import annotations

from tessr.engine.folder import written_from
from tessr.foundation.errors import CLONE, NOWHERE, Diagnostic


def from_widget(answer: dict) -> dict:
    token = CLONE.set("widget")
    try:
        return written_from(answer, "widget")
    finally:
        CLONE.reset(token)


def test_every_path_field_is_written_from_the_folder():
    answer = {
        "path": "docs/doc/DOC-1.md", "followed_from": "DOC-1.md", "recorded_as": "DOC-1.md#key",
        "node": {"path": "docs/doc/DOC-1.md", "address": "DOC-1"},
        "configuration": {"worktree_differs": [".tessera/registries.toml"]},
        "coordinate": {"proposed": {"path": "docs/new.md"}},
        "registries": [{"registry": "doc", "path": "docs/doc"},
                       {"registry": "lexicon", "global": True, "path": "docs/lexicon.md, docs/words.md"}],
        "notices": [{"kind": "agents", "files": ["AGENTS.md", "CLAUDE.md"]},
                    {"kind": "name", "path": "docs/doc/x.md", "target": "docs/doc/DOC-3-x.md",
                     "holder": {"path": "docs/doc/DOC-3.md"}},
                    {"kind": "links", "path": "docs/doc", "findings": []}],
        "untracked_links": [{"path": "docs/a.md", "resolved": "docs/b.md", "destination": "b.md"}],
        "horizon": [{"label": "notes/old", "prefix": None}, {"label": "doc", "prefix": "DOC"}],
        "debt_grown": {"base": "abc", "files": [{"path": "docs/a.md", "added": 1}]},
        "untracked_judged": ["docs/c.md"], "files": 2,
        "cites": [{"address": "foreign-one", "path": "docs/far/one.md", "scope": "other"},
                  {"address": "DOC-2", "path": "docs/doc/DOC-2.md", "scope": None}],
        "resolved": {"address": "DOC-1"},
    }
    assert from_widget(answer) == {
        **answer, "clone": "widget",
        "path": "widget/docs/doc/DOC-1.md",
        "node": {"path": "widget/docs/doc/DOC-1.md", "address": "DOC-1"},
        "configuration": {"worktree_differs": ["widget/.tessera/registries.toml"]},
        "coordinate": {"proposed": {"path": "widget/docs/new.md"}},
        "registries": [{"registry": "doc", "path": "widget/docs/doc"},
                       {"registry": "lexicon", "global": True, "path": "widget/docs/lexicon.md, widget/docs/words.md"}],
        "notices": [{"kind": "agents", "files": ["widget/AGENTS.md", "widget/CLAUDE.md"]},
                    {"kind": "name", "path": "widget/docs/doc/x.md", "target": "widget/docs/doc/DOC-3-x.md",
                     "holder": {"path": "widget/docs/doc/DOC-3.md"}},
                    {"kind": "links", "path": "widget/docs/doc", "findings": []}],
        "untracked_links": [{"path": "widget/docs/a.md", "resolved": "widget/docs/b.md", "destination": "b.md"}],
        "horizon": [{"label": "widget/notes/old", "prefix": None}, {"label": "doc", "prefix": "DOC"}],
        "debt_grown": {"base": "abc", "files": [{"path": "widget/docs/a.md", "added": 1}]},
        "untracked_judged": ["widget/docs/c.md"],
        "cites": [{"address": "foreign-one", "path": "docs/far/one.md", "scope": "other"},
                  {"address": "DOC-2", "path": "widget/docs/doc/DOC-2.md", "scope": None}],
    }


def test_a_read_of_another_repository_rewrites_only_this_clones_citers():
    answer = {"scope": "other", "node": {"path": "docs/far/one.md"},
              "coverage": {"equal_titles": [{"path": "docs/far/two.md"}]},
              "cited_by": [{"address": "foreign-one", "citers": [{"path": "docs/doc/DOC-1.md", "line": 3}]}],
              "citers": [{"path": "docs/doc/DOC-2.md"}],
              "configuration": {"worktree_differs": [".tessera/registries.toml"]}}
    assert from_widget(answer) == {
        **answer, "clone": "widget",
        "cited_by": [{"address": "foreign-one", "citers": [{"path": "widget/docs/doc/DOC-1.md", "line": 3}]}],
        "citers": [{"path": "widget/docs/doc/DOC-2.md"}],
        "configuration": {"worktree_differs": ["widget/.tessera/registries.toml"]}}


def test_a_finding_is_located_from_the_folder_only_in_a_file_of_the_tree():
    def located(location: str, path: str | None) -> str:
        token = CLONE.set("widget")
        try:
            return Diagnostic("E-X", location, "m", "e", "f", "n", path=path).to_json()["location"]
        finally:
            CLONE.reset(token)

    assert located("docs/doc/DOC-2.md:3:15", "docs/doc/DOC-2.md") == "widget/docs/doc/DOC-2.md:3:15"
    assert located(".tessera/registries.toml#mcp.clients", ".tessera/registries.toml") == \
        "widget/.tessera/registries.toml#mcp.clients"
    assert located("refs/remotes/origin/HEAD", NOWHERE) == "refs/remotes/origin/HEAD"
    assert located("DOC-9", None) == "DOC-9"
    assert located("other::docs/a.md:1:1", "docs/a.md") == "other::docs/a.md:1:1", \
        "a refusal of a read in a scope keeps its path and is located in that scope (citations.scopes._scoped)"
    assert Diagnostic("E-X", "docs/a.md:1:1", "m", "e", "f", "n", path="docs/a.md").to_json()["location"] == \
        "docs/a.md:1:1", "outside a request from the folder, nothing changes"


def test_a_foreign_citations_local_location_is_written_from_the_folder():
    """A foreign Citation's verdict and an unverified one locate it in this clone's file (ADR-33.2.4): from the
    folder, as a finding is."""
    from tessr.citations.citations import ForeignCitation
    from tessr.citations.scopes import Verdict, local_location

    citation = ForeignCitation("docs/doc/DOC-1.md", 3, 4, 17, "other", "THING-1")
    token = CLONE.set("widget")
    try:
        assert Verdict(citation, "verified").to_json()["location"] == f"widget/{citation.location}"
        assert local_location(citation) == f"widget/{citation.location}", "an unverified Citation of check"
    finally:
        CLONE.reset(token)
    assert Verdict(citation, "verified").to_json()["location"] == citation.location
