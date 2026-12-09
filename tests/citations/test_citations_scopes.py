"""AC-423, AC-424, AC-425 (ADR-33.2.1, ADR-33.2.2, ADR-33.2.3, ADR-33.2.7, RUL-171): a scope is declared, and `init`
derives it from the remote's URL, never from the folder; a foreign Citation is one token, and an id written after `::`
is never a local Citation; a repository cites only the scopes its `[scopes]` tables declare.

Tokens are spelled with `@` for the fixture's prefix, which this repository declares (`support.scopes.spelled`)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from support.scopes import CITING, configured, scopes_fixture, spelled
from support.view import ok
from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "local"

[registries.adr]
prefix = "@"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
""".replace("@", "ADR")


def staged(world, repo: Path, rel: str, text: str) -> None:
    """`text`, spelled, written at `rel` and staged: the working tree judges a tracked file's bytes."""
    write_lf(repo / rel, spelled(text))
    world.git(repo, "add", rel)


def drafted_scope(world, url: str, folder: str) -> str | None:
    """The `scope` line `tessr init --defaults` writes in a clone checked out as `folder` whose `origin` is `url`."""
    repo = world.repo(folder)
    world.git(repo, "remote", "add", "origin", url)
    world.git(repo, "commit", "-q", "--allow-empty", "-m", "root")
    bare = world.bare(f"{folder}.git")
    world.git(repo, "push", "-q", str(bare), "main:main")
    world.git(repo, "fetch", "-q", str(bare), "+refs/heads/main:refs/remotes/origin/main")
    world.git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    world.tessr(repo, "init", "--defaults")
    text = (repo / ".tessera/registries.toml").read_text("utf-8")
    project = text.split("[project]\n", 1)[1].split("\n\n", 1)[0]
    lines = [line for line in project.splitlines() if line.startswith("scope = ")]
    return lines[0] if lines else None


# -- AC-423 -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("url, folder", [("git@host:Org/My_Repo.git", "work"), ("https://host/org/my-repo", "x")])
def test_ac423_init_derives_the_scope_from_the_remotes_url_never_the_folder(world, url, folder):
    assert drafted_scope(world, url, folder) == 'scope = "my-repo"'


def test_ac423_with_no_remote_init_writes_no_scope_and_a_foreign_token_is_refused_naming_project_scope(world):
    repo = local_repo_with(world, {spelled("docs/adr/@-1.md"): "# One\n"}, REGISTRIES)
    assert "scope = " not in (repo / ".tessera/registries.toml").read_text("utf-8")
    staged(world, repo, "docs/notes.md", "# Notes\n\nSee pub::@-1.\n")
    found = world.tessr(repo, "check", "--json")
    (error,) = [item for item in found.json()["errors"] if item["code"] == "E-CITE-SCOPE"]
    assert (found.code, error["location"]) == (1, "docs/notes.md:3:5"), found.out
    assert "project.scope" in error["next"], error


def test_ac423_init_with_no_remote_drafts_no_scope(world):
    repo = world.repo("bare-local")
    world.git(repo, "commit", "-q", "--allow-empty", "-m", "root")
    world.tessr(repo, "init", "--defaults")
    assert "scope = " not in (repo / ".tessera/registries.toml").read_text("utf-8")


@pytest.mark.parametrize("value", ["My Repo", "-a", "a-", "a" * 65])
def test_ac423_validate_refuses_a_scope_outside_the_grammar_naming_the_key_and_the_grammar(world, value):
    repo = local_repo_with(world, {}, REGISTRIES)
    path = repo / ".tessera/registries.toml"
    write_lf(path, path.read_text("utf-8").replace('name = "local"\n', f'name = "local"\nscope = "{value}"\n'))
    refused = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    errors = refused.error() if isinstance(refused.error(), list) else [refused.error()]
    (error,) = [item for item in errors if item["location"].endswith("#project.scope")]
    assert refused.code != 0 and error["code"] == "E-CONFIG-SCHEMA", refused.out
    assert error["expected"] == "a scope: lowercase letters and digits, with inner -, 1 to 64 characters", error


def test_ac423_moving_the_folder_or_renaming_the_remote_changes_no_answer(world):
    """`priv`'s clone moved to another folder, and its repository renamed on its host (the bare remote moved, the
    clone's URL set to it): `check`, `brief` and `resolve` answer as before, the scope declared once."""
    fixture = scopes_fixture(world)
    priv = fixture.priv

    def answers(repo: Path) -> tuple:
        judged = world.tessr(repo, "check", "--json").json()
        briefed = world.tessr(repo, "brief", spelled("@-1"), "--json")
        brief = briefed.json()
        assert "node" in brief, briefed.out + briefed.err
        resolved = world.tessr(repo, "resolve", spelled("@-1"), "--json").json()
        return ([(error["code"], error["location"]) for error in judged["errors"]], judged["exit"],
                brief["node"]["address"], [group["citers"] for group in brief["cited_by"]], resolved["path"])

    before = answers(priv)
    world.tessr(priv, "system", "engine", "stop")
    moved = priv.parent / "elsewhere-folder"
    shutil.move(str(priv), str(moved))
    renamed = fixture.priv_remote.parent / "renamed-on-its-host.git"
    shutil.move(str(fixture.priv_remote), str(renamed))
    world.git(moved, "remote", "set-url", "origin", str(renamed))
    after = answers(moved)
    assert after[0:4] == before[0:4] and after[4] == before[4], (before, after)
    world.tessr(moved, "system", "engine", "stop")


# -- AC-424 -----------------------------------------------------------------------------------------------------------

def table_of(world, repo: Path, text: str) -> tuple[list[dict], dict]:
    """`docs/notes.md` holding `text` (spelled), then `check --json`'s findings, and `brief`'s answer for the local
    `@-1`."""
    staged(world, repo, CITING, text)
    judged = world.tessr(repo, "check", "--json").json()
    brief = world.tessr(repo, "brief", spelled("@-1"), "--json").json()
    return judged["errors"], brief


def citers_on(brief: dict, path: str) -> list[int]:
    return [item["line"] for group in brief["cited_by"] for item in group["citers"] if item["path"] == path]


def test_ac424_a_foreign_citation_is_one_token_and_no_local_citation(world):
    fixture = scopes_fixture(world)
    errors, brief = table_of(world, fixture.priv, "# Notes\n\nSee pub::@-1.2 here.\n")
    assert [error for error in errors if error["location"].startswith(CITING)] == [], errors
    assert citers_on(brief, CITING) == [], "the line of pub::@-1.2 cites no local @-1"


@pytest.mark.parametrize("text, scopes", [
    ("pub::@-1.", ["pub"]), ("pub::@-1x", []), ("x::@-1", ["x"]), ("UNKNOWN::@-1", []),
])
def test_ac424_where_a_foreign_token_ends_and_what_its_scope_is(world, text, scopes):
    fixture = scopes_fixture(world)
    errors, brief = table_of(world, fixture.priv, f"# Notes\n\nSee {text} here.\n")
    refused = [error["found"] for error in errors if error["code"] == "E-CITE-SCOPE"]
    assert refused == [spelled(f"{scope}::@-1") for scope in scopes if scope != "pub"], errors
    assert citers_on(brief, CITING) == [], f"{text} is no local citation"


def test_ac424_the_own_scope_written_is_a_local_citation(world):
    fixture = scopes_fixture(world)
    errors, brief = table_of(world, fixture.priv, "# Notes\n\nSee priv::@-1 here.\n")
    assert not [error for error in errors if error["location"].startswith(CITING)], errors
    assert citers_on(brief, CITING) == [3], brief["cited_by"]


def test_ac424_in_code_it_cites_nothing_and_in_a_link_destination_it_is_foreign(world):
    fixture = scopes_fixture(world)
    errors, _ = table_of(world, fixture.priv, "# Notes\n\nSee `other::@-1` and [it](other::@-1).\n")
    refused = [(error["code"], error["location"]) for error in errors if error["code"] == "E-CITE-SCOPE"]
    assert refused == [("E-CITE-SCOPE", f"{CITING}:3:29")], errors


def test_ac424_a_declared_name_inside_a_foreign_token_is_no_name_citation(world):
    fixture = scopes_fixture(world)
    priv = fixture.priv
    configured(world, priv, '\n[global]\nfiles = ["docs/names.md"]\nprefix = "TERMS"\ntitle = "Names"\n\n'
                            '[global.rows]\non = "table"\ncolumn = "Name"\n', "priv declares a Global registry")
    write_lf(priv / "docs/names.md", "# Names\n\n| Name | Meaning |\n|---|---|\n")
    world.commit_all(priv, "names")
    world.git(priv, "push", "-q", "origin", "main")
    assert world.tessr(priv, "mint", "global", "adrs").code == 0
    staged(world, priv, CITING, "# Notes\n\nSee adrs::@-1 there.\n\nAnd the adrs.\n")
    names = world.tessr(priv, "brief", "adrs", "--json").json()
    lines = [item["line"] for group in names["cited_by"] for item in group["citers"] if item["path"] == CITING]
    assert lines == [5], f"one citation of the name, the adrs in prose: {names['cited_by']}"


def test_ac424_the_language_server_gives_a_foreign_token_one_range(world):
    from support.lsp import Session

    fixture = scopes_fixture(world)
    session = Session(world, fixture.priv)
    try:
        uri = session.open(CITING)
        data = session.request("textDocument/semanticTokens/full", {"textDocument": {"uri": uri}})["data"]
    finally:
        session.close()
    tokens, line, column = [], 0, 0
    for index in range(0, len(data), 5):
        delta_line, delta_start, length = data[index:index + 3]
        line, column = line + delta_line, (column + delta_start if delta_line == 0 else delta_start)
        tokens.append((line, column, length))
    text = (fixture.priv / CITING).read_text("utf-8").splitlines()[2]
    token = spelled("pub::@-1.2")
    start = text.index(token)
    assert (2, start, len(token)) in tokens, tokens



def foreign_tokens(world, clone: Path, text: str, names: list[str],
                   published: bool) -> tuple[dict[str, int], dict[tuple[int, int], str]]:
    """The modifiers of the token at each of `names` (spelled, each one token of its own length) on the third line of
    `CITING`, which reads `text`, as the language server gives them; and the findings standing in `CITING`, by 0-based
    line and character: the diagnostics the session publishes where `published`, else the errors there of `check
    --fetched --json`, which fetches nothing, as a file with no finding is published nothing."""
    from support.lsp import tokens_and_diagnostics

    found, diagnostics = tokens_and_diagnostics(world, clone, CITING, published)
    line = text.split("\n")[2]
    starts = {line.index(spelled(name)): name for name in names}
    on_line = {column: (length, modifiers) for at, column, length, modifiers in found if at == 2}
    assert set(starts) <= set(on_line), f"tokens on the line: {on_line}"
    for column, name in starts.items():
        assert on_line[column][0] == len(spelled(name).rstrip(",")), (name, on_line[column])
    if diagnostics is None:
        errors = world.tessr(clone, "check", "--fetched", "--json").json()["errors"]
        standing = {(int(error["location"].split(":")[1]) - 1, int(error["location"].split(":")[2]) - 1): error["code"]
                    for error in errors if error["location"].startswith(CITING + ":")}
    else:
        standing = {(item["range"]["start"]["line"], item["range"]["start"]["character"]): item["code"]
                    for item in diagnostics}
    return {name: on_line[column][1] for column, name in starts.items()}, standing


@pytest.mark.parametrize("fetch", [True, False], ids=["fetched", "never fetched"])
def test_ac424_a_foreign_citation_check_refuses_carries_refused_under_its_diagnostic(world, fetch):
    """With `pub`'s store fetched, the token of `pub::@-9`, which `pub` never allocated, carries `refused` under the
    `E-CITE-UNKNOWN` the session publishes there, and the tokens of `pub::@-1`, `pub::@-1.2` and `pub::@-2` carry no
    modifier; with `pub` never fetched, no token of the file carries `refused` and no finding stands there."""
    from support.lsp import REFUSED_MODIFIER

    fixture = scopes_fixture(world)
    if fetch:
        ok(world.tessr(fixture.priv, "system", "fetch"), "fetch")
    text = (fixture.priv / CITING).read_text("utf-8")
    modifiers, standing = foreign_tokens(world, fixture.priv, text,
                                         ["pub::@-1,", "pub::@-1.2", "pub::@-9", "pub::@-2"], fetch)
    refused = REFUSED_MODIFIER if fetch else 0
    assert modifiers == {"pub::@-1,": 0, "pub::@-1.2": 0, "pub::@-9": refused, "pub::@-2": 0}, modifiers
    line = text.split("\n")[2]
    assert standing == ({(2, line.index(spelled("pub::@-9"))): "E-CITE-UNKNOWN"} if fetch else {}), standing


IGNORING = spelled('schema = 1\n\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "docs/notes.md"\naddress = "@-9"\n'
                   'reason = "A quoted number."\n')
"""An ignore list whose one entry names `E-CITE-UNKNOWN` in `CITING` at the Address the foreign Citation `pub::@-9`
holds. `check` keys a foreign Citation's refusal with no Address, since no local Citation stands at its location
(`ignore.apply`), so the entry ignores nothing there."""


def test_ac424_an_ignore_entry_naming_a_foreign_address_leaves_its_refusal_and_its_token_refused(world):
    """With `IGNORING` on the default branch and in the tree, `check` still refuses `pub::@-9` and the session
    publishes the refusal, and its token carries `refused`: the token applies the list as `check` does, never by the
    Address the foreign Citation holds."""
    from support.lsp import REFUSED_MODIFIER

    fixture = scopes_fixture(world)
    ok(world.tessr(fixture.priv, "system", "fetch"), "fetch")
    write_lf(fixture.priv / ".tessera/ignore.toml", IGNORING)
    world.git(fixture.priv, "add", ".tessera/ignore.toml")
    world.git(fixture.priv, "commit", "-q", "--no-verify", "-m", "an ignore entry")
    world.git(fixture.priv, "push", "-q", "origin", "main")
    world.git(fixture.priv, "fetch", "-q", "origin")
    errors = world.tessr(fixture.priv, "check", "--json").json()["errors"]
    assert [error["code"] for error in errors if error["location"].startswith(CITING + ":")] == ["E-CITE-UNKNOWN"], \
        errors
    text = (fixture.priv / CITING).read_text("utf-8")
    modifiers, standing = foreign_tokens(world, fixture.priv, text, ["pub::@-9"], True)
    line = text.split("\n")[2]
    assert modifiers == {"pub::@-9": REFUSED_MODIFIER}, modifiers
    assert standing == {(2, line.index(spelled("pub::@-9"))): "E-CITE-UNKNOWN"}, standing


def test_ac424_a_foreign_citation_in_a_history_file_carries_no_refused(world):
    """`CITING` made history (`citations.history`): `check` judges none of its foreign Citations, so with `pub`
    fetched no finding stands there and the token of `pub::@-9` carries no modifier."""
    fixture = scopes_fixture(world)
    ok(world.tessr(fixture.priv, "system", "fetch"), "fetch")
    path = fixture.priv / ".tessera/registries.toml"
    text = path.read_text("utf-8")
    history = f'history = ["{CITING}"]\n'
    write_lf(path, text.replace("\n[citations]\n", "\n[citations]\n" + history) if "\n[citations]\n" in text
             else text + "\n[citations]\n" + history)
    world.commit_all(fixture.priv, "the notes are history")
    world.git(fixture.priv, "push", "-q", "origin", "main")
    text = (fixture.priv / CITING).read_text("utf-8")
    modifiers, standing = foreign_tokens(world, fixture.priv, text, ["pub::@-9"], False)
    assert (modifiers, standing) == ({"pub::@-9": 0}, {}), (modifiers, standing)


def test_ac424_a_citation_of_an_undeclared_scope_carries_refused_under_its_diagnostic(world):
    """`other::@-1`, of a scope `priv` declares no table for: `E-CITE-SCOPE` stands at it and its token carries
    `refused`, beside `pub::@-1`, never fetched, which carries none."""
    from support.lsp import REFUSED_MODIFIER

    fixture = scopes_fixture(world)
    text = spelled("# Notes\n\nSee other::@-1 and pub::@-1 here.\n")
    staged(world, fixture.priv, CITING, text)
    modifiers, standing = foreign_tokens(world, fixture.priv, text, ["other::@-1", "pub::@-1"], True)
    assert modifiers == {"other::@-1": REFUSED_MODIFIER, "pub::@-1": 0}, modifiers
    assert standing == {(2, len("See ")): "E-CITE-SCOPE"}, standing


def test_ac424_where_check_stops_before_judging_citations_no_foreign_token_is_refused(world):
    """`pub` fetched and the working tree's configuration unreadable: `check` stops at C1 and locates no refusal at a
    Citation, so neither `pub::@-9` nor `other::@-1` carries `refused`, read with the default branch's configuration."""
    fixture = scopes_fixture(world)
    ok(world.tessr(fixture.priv, "system", "fetch"), "fetch")
    text = spelled("# Notes\n\nSee pub::@-9 and other::@-1 here.\n")
    staged(world, fixture.priv, CITING, text)
    write_lf(fixture.priv / ".tessera/registries.toml", "schema = [unreadable\n")
    from support.lsp import tokens_and_diagnostics

    found, _ = tokens_and_diagnostics(world, fixture.priv, CITING, False)
    line = text.split("\n")[2]
    on_line = {column: modifiers for at, column, _, modifiers in found if at == 2}
    assert on_line == {line.index(spelled("pub::@-9")): 0, line.index(spelled("other::@-1")): 0}, found

# -- AC-425 -----------------------------------------------------------------------------------------------------------

def test_ac425_a_scope_the_configuration_does_not_declare_is_refused_and_nothing_is_fetched(world):
    fixture = scopes_fixture(world)
    staged(world, fixture.pub, CITING, "# Notes\n\nSee priv::@-1.\n")
    refs = world.git(fixture.pub, "for-each-ref")
    found = world.tessr(fixture.pub, "check", "--json")
    (error,) = [item for item in found.json()["errors"] if item["code"] == "E-CITE-SCOPE"]
    assert (found.code, error["location"]) == (1, f"{CITING}:3:5"), found.out
    assert "[scopes.priv]" in error["next"], error
    assert world.git(fixture.pub, "for-each-ref") == refs, "no fetch is made"
    assert not (fixture.pub / ".git/tessera/scopes").exists()


def test_ac425_in_priv_another_scope_is_refused_and_the_declared_one_is_not(world):
    fixture = scopes_fixture(world)
    errors, _ = table_of(world, fixture.priv, "# Notes\n\nSee other::@-1 and pub::@-1.\n")
    refused = [error["found"] for error in errors if error["code"] == "E-CITE-SCOPE"]
    assert refused == [spelled("other::@-1")], errors


def test_ac425_no_direction_between_scopes_is_built_in(world):
    fixture = scopes_fixture(world)
    configured(world, fixture.pub, f'\n[scopes.priv]\nurl = "{fixture.priv_remote.as_posix()}"\n',
               "pub cites priv")
    staged(world, fixture.pub, CITING, "# Notes\n\nSee priv::@-1.\n")
    errors = world.tessr(fixture.pub, "check", "--json").json()["errors"]
    assert [error for error in errors if error["code"] == "E-CITE-SCOPE"] == [], errors


# -- AC-434: the foreign head before a fetch ---------------------------------------------------------------------------

def test_ac434_after_a_declared_scope_the_first_word_is_one_span_and_a_local_name_after_it_still_cites(world):
    """RUL-173, slice 2: in markdown prose, after a declared scope's `::`, the first word is the foreign head, one span,
    so `pub::Ledger` never cites `priv`'s own `Ledger`; `State` after `pub::Desired` cites `priv`'s `State`. Its
    verdict, unverified before a fetch, is slice 3's."""
    fixture = scopes_fixture(world)
    priv = fixture.priv
    configured(world, priv, '\n[global]\nkey = "words"\nfiles = ["docs/words.md"]\nprefix = "WORD"\ntitle = "Words"\n\n'
                            '[global.rows]\non = "table"\ncolumn = "Name"\n', "priv declares its words")
    write_lf(priv / "docs/words.md", "# Words\n\n| Name | Meaning |\n|---|---|\n")
    world.commit_all(priv, "words")
    world.git(priv, "push", "-q", "origin", "main")
    for name in ("State", "Ledger"):
        assert world.tessr(priv, "mint", "words", name).code == 0, name
    staged(world, priv, CITING, "# Notes\n\nSee pub::Desired State here.\n\nAnd pub::Ledger there.\n\n"
                                "Not std::State, a scope priv does not declare.\n")

    def cited(name: str) -> list[int]:
        briefed = world.tessr(priv, "brief", name, "--json").json()
        return [item["line"] for group in briefed["cited_by"] for item in group["citers"] if item["path"] == CITING]

    assert cited("State") == [3, 7], "State after the head pub::Desired cites priv's State, and only a declared " \
        "scope's head is claimed: std::State reads State"
    assert cited("Ledger") == [], "pub::Ledger is one span: no local Ledger inside it"
