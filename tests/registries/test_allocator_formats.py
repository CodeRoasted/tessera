"""A mint into a Registry of `.rst` or `.adoc` files writes the title line of the format and nothing else; its draft
keeps that first line until it is validated."""

from __future__ import annotations

import re

import pytest

from support.formats import counter, jep, land, landed, peps, rst, status_lines
from support.view import ok
from support.world import write_lf

FILES = {"peps/pep-0008.rst": rst("Style"), "jep/200/README.adoc": "= Switch the list\n"}


def underline(line: str) -> str:
    """The criterion's rule: one `=` for each character of the line, two for each from U+1100 up. The em dash is
    U+2014, so it counts for two."""
    return "=" * sum(2 if ord(character) >= 0x1100 else 1 for character in line)


@pytest.fixture
def both(world):
    return landed(world, peps() + jep(), FILES)[1]


@pytest.mark.parametrize("title", ["Use queues", "Règles d'usage", "Use 日本 queues", "Ship \U0001f680 now"])
def test_an_rst_mint_writes_the_title_line_over_its_underline(world, both, title):
    # refs: AC-draft-198223-4
    line = f"PEP-9 — {title}"
    expected = f"{line}\n{underline(line)}\n"
    plan = ok(world.tessr(both, "mint", "peps", title, "--plan", "--json"), "plan").json()
    assert (plan["path"], plan["bytes"]) == ("peps/pep-0009.rst", expected), plan
    minted = ok(world.tessr(both, "mint", "peps", title, "--json"), "mint").json()
    assert (minted["id"], minted["path"]) == ("PEP-9", "peps/pep-0009.rst"), minted
    assert (both / "peps/pep-0009.rst").read_bytes() == expected.encode("utf-8")
    assert status_lines(world, both) == "?? peps/pep-0009.rst"


def test_an_adoc_mint_writes_the_title_line_alone(world, both):
    # refs: AC-draft-198223-4
    ok(world.tessr(both, "mint", "jep", "Use queues"), "mint")
    assert (both / "jep/201/README.adoc").read_bytes() == "= JEP-201 — Use queues\n".encode("utf-8")
    assert status_lines(world, both) == "?? jep/201/README.adoc"
    world.git(both, "add", "-A")
    assert world.tessr(both, "check", "--tree", "staged").code == 0


DRAFTS = [("peps", "PEP", ".rst", "", 9, "peps/pep-0009.rst"), ("jep", "JEP", ".adoc", "= ", 201, "jep/201/README.adoc")]


def drafted(world, clone, key: str) -> tuple[str, str]:
    """A branch that drafts one mint into `key`, committed and pushed: the draft's Provisional id and its path."""
    world.git(clone, "checkout", "-q", "-b", "work")
    ok(world.tessr(clone, "draft", "start"), "draft start")
    minted = ok(world.tessr(clone, "mint", key, "Drafted one", "--json"), "mint").json()
    world.commit_all(clone, "draft")
    world.git(clone, "push", "-q", "origin", "work")
    return minted["id"], minted["path"]


def validated(world, clone):
    plan = ok(world.tessr(clone, "draft", "stop", "--plan"), "draft stop --plan")
    digest = re.search(r"tessr draft stop --digest (\S+)", plan.out)
    assert digest, plan.out
    return ok(world.tessr(clone, "draft", "stop", "--digest", digest[1]), "draft stop")


@pytest.mark.parametrize("key, prefix, ending, lead, number, final", DRAFTS, ids=["rst", "adoc"])
def test_a_draft_is_named_by_the_format_and_its_validation_writes_the_id_on_the_first_line(
        world, both, key, prefix, ending, lead, number, final):
    # refs: AC-draft-198223-4
    ident, path = drafted(world, both, key)
    assert path == f"{key}/{ident}{ending}", path
    first, *rest = (both / path).read_text("utf-8").splitlines()
    assert first == f"{lead}{ident} — Drafted one"
    assert rest == ([underline(first)] if ending == ".rst" else [])
    write_lf(both / path, "\n".join([first, *rest, "", f"See {ident} again.", ""]))
    world.commit_all(both, "a body")
    world.git(both, "push", "-q", "origin", "work")
    validated(world, both)
    assert not (both / path).exists()
    lines = (both / final).read_text("utf-8").splitlines()
    assert lines[0] == f"{lead}{prefix}-{number} — Drafted one"
    assert lines[1:-2] == rest and lines[-1] == f"See {prefix}-{number} again.", lines


@pytest.mark.parametrize("key, prefix, ending, lead, number, final", DRAFTS, ids=["rst", "adoc"])
@pytest.mark.parametrize("edit", ["a header above", "a Markdown lead"])
def test_a_draft_whose_first_line_changed_is_refused_before_any_grant_and_its_next_repairs_it(
        world, both, key, prefix, ending, lead, number, final, edit):
    # refs: AC-draft-198223-4
    ident, path = drafted(world, both, key)
    before, whole = counter(world, both, key), (both / path).read_text("utf-8")
    write_lf(both / path, f"{prefix}: 1\nTitle: Drafted\n\n{whole}" if edit == "a header above"
             else f"# {whole.removeprefix(lead)}")
    world.commit_all(both, edit)
    world.git(both, "push", "-q", "origin", "work")
    refused = world.tessr(both, "draft", "stop", "--plan")
    assert refused.code == 1 and f"error[E-SYNC-CONFLICT]: {path}" in refused.err, refused.out + refused.err
    assert f'restore the first line "{lead}{ident} — <title>"' in refused.err, refused.err
    assert counter(world, both, key) == before
    body = whole.split("\n", 1)[1]
    write_lf(both / path, f"{lead}{ident} — Another title\n{body}")
    world.commit_all(both, "the next: followed")
    world.git(both, "push", "-q", "origin", "work")
    validated(world, both)
    assert (both / final).read_text("utf-8").splitlines()[0] == f"{lead}{prefix}-{number} — Another title"


def test_the_validated_documents_land_and_check_finds_nothing(world, both):
    # refs: AC-draft-198223-4
    drafted(world, both, "peps")
    validated(world, both)
    land(world, both, "validated")
    world.git(both, "fetch", "-q", "origin")
    checked = world.tessr(both, "check", "--tree", "default")
    assert (checked.code, checked.err) == (0, ""), checked.out + checked.err
