"""An id and a name of another Scope between underscores that markdown shows as emphasis read, and are rewritten, as
between asterisks (ADR-7.2, ADR-33.2).

Tokens are spelled with `@` for the fixture's prefix, which this repository declares (`support.scopes.spelled`)."""

from __future__ import annotations

from support.scopes import landed, names_fixture, scopes_fixture, spelled
from support.underscores import SCORE, SPELLINGS, STAR, judged, write_both
from support.view import ok


def refused(world, repo, text: str) -> dict[str, list[tuple]]:
    """What `check` finds in `text`, in both spellings."""
    write_both(repo, {"a": spelled(text)})
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "another Scope cited, some of it wrongly")
    found = judged(world.tessr(repo, "check", "--json").json()["errors"])
    return {folder: names.get("a", []) for folder, names in found.items()}


def test_an_id_of_another_scope_is_read_and_rewritten_between_underscores(world):
    # refs: ADR-7.2, ADR-33.2, AC-draft-32c1f8-8
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    text = "# A\n\n~pub::@-1~, ~~see pub::@-9~~ and ~pub::@-1.7~\n\n~pub::@-1.2~ and ~~see pub::@-1.2~~\n"
    found = refused(world, scopes.priv, text)
    assert [(line, column) for line, column, *_ in found[STAR]] == [(3, 21), (3, 39)]
    assert found[SCORE] == found[STAR]
    ok(world.tessr(scopes.pub, "mint", "adr", "New engine"), "mint")
    landed(world, scopes.pub, {"docs/adr/@-3.md": "# @-3 — New engine\n\n## 1. First\n\nThe second section, moved.\n",
                               ".tessera/moves": "section\t@-1.2\tSecond\t@-3.1\tFirst\n"}, "pub: a section moves")
    ok(world.tessr(scopes.pub, "retire", "--now", spelled("@-1"), "--by", spelled("@-3")), "retire")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch again")
    world.tessr(scopes.priv, "fix")
    for folder, spell in SPELLINGS.items():
        written = (scopes.priv / f"docs/{folder}/a.md").read_text("utf-8")
        assert written.splitlines()[4] == spell(spelled("~pub::@-3.1~ and ~~see pub::@-3.1~~"))


def test_a_name_of_another_scope_is_read_and_rewritten_between_underscores(world):
    # refs: ADR-7.2, ADR-23.2.3, ADR-33.2, AC-draft-32c1f8-10
    scopes = names_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    found = refused(world, scopes.priv, "# A\n\n~pub::Ledger~, ~pub::Nobody~ and ~~the pub::Old name~~\n")
    assert [(line, column) for line, column, *_ in found[STAR]] == [(3, 17), (3, 40)]
    assert found[SCORE] == found[STAR]
    world.tessr(scopes.priv, "fix")
    for folder, spell in SPELLINGS.items():
        written = (scopes.priv / f"docs/{folder}/a.md").read_text("utf-8")
        assert written == spell("# A\n\n~pub::Ledger~, ~pub::Nobody~ and ~~the pub::New name~~\n")
