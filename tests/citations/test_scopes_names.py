"""AC-434, AC-435, AC-436, AC-437 (ADR-33.2.11, RUL-173): a foreign name is read after a declared scope in markdown
prose and ends at the longest name of that scope, case folded, or at its head before a fetch; it is verified, refused
or unverified at its scope's fetched coordinate; its number is refused as a local one is; and declaring a scope imports
none of its names.

Tokens of an Address are spelled with `@` for the fixture's prefix, which this repository declares
(`support.scopes.spelled`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.scopes import NUMBER, TERM, edit_row, names_fixture, spelled
from support.view import ok
from support.world import write_lf

NOTES = "docs/names.md"


@pytest.fixture
def scopes(world):
    return names_fixture(world)


def written(world, clone: Path, text: str, path: str = NOTES) -> None:
    """`text` written at `path` and staged."""
    (clone / path).parent.mkdir(parents=True, exist_ok=True)
    write_lf(clone / path, text)
    world.git(clone, "add", path)


def judged(world, clone: Path, *argv: str) -> dict:
    found = world.tessr(clone, "check", "--tree", "staged", "--json", *argv)
    return found.json()


def foreign(answer: dict, path: str = NOTES) -> list[tuple[str, str]]:
    """Each foreign Citation of `path`, in order: its token and its verdict."""
    return [(item["token"], item["verdict"]) for scope in answer.get("scopes", {}).values()
            for item in scope["citations"] if item["location"].startswith(path + ":")]


def located(answer: dict, path: str = NOTES) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in answer["errors"] if error["location"].startswith(path)]


def unverified(answer: dict, path: str = NOTES) -> list[str]:
    return [item["token"] for item in answer["unverified"] if item["location"].startswith(path + ":")]


def local_names(world, clone: Path, path: str = NOTES) -> list[tuple[int, int]]:
    """Where `priv`'s own `State` is cited in `path` (line, column), from `brief State`'s citers."""
    answer = world.tessr(clone, "brief", "State", "--tree", "staged", "--json")
    assert answer.code == 0, answer.out + answer.err
    return [(citer["line"], citer["span"]) for group in answer.json()["cited_by"] for citer in group["citers"]
            if citer["path"] == path]


def fetched(world, scopes) -> None:
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")


# -- AC-434 -----------------------------------------------------------------------------------------------------------

def test_ac434_a_foreign_name_ends_at_the_longest_name_of_the_scope(world, scopes):
    fetched(world, scopes)
    written(world, scopes.priv, "# Names\n\nSee pub::Ledger. Also pub::Node.js and pub::Knowledge base, then "
                                "pub::Knowledge graph.\n")
    assert foreign(judged(world, scopes.priv)) == [
        ("pub::Ledger", "verified"), ("pub::Node.js", "verified"), ("pub::Knowledge base", "verified"),
        ("pub::Knowledge", "verified")]


@pytest.mark.parametrize("phrase", ["pub::Desired State", "pub::desired state", "pub::DESIRED STATE",
                                    "pub::Desired\nstate"])
def test_ac434_a_name_is_matched_case_folded_across_a_line_and_no_local_name_inside_it(world, scopes, phrase):
    fetched(world, scopes)
    written(world, scopes.priv, f"# Names\n\nRead {phrase} first.\n")
    assert foreign(judged(world, scopes.priv)) == [("pub::Desired state", "verified")]
    assert local_names(world, scopes.priv) == []


@pytest.mark.parametrize("phrase", ["pub::Strasse", "pub::STRASSE", "pub::Straße"])
def test_ac434_a_name_folds_with_full_case_folding_the_span_ending_after_the_folded_match(world, scopes, phrase):
    fetched(world, scopes)
    written(world, scopes.priv, f"# Names\n\nRead {phrase} now, not pub::Strassen.\n")
    answer = judged(world, scopes.priv)
    assert foreign(answer) == [("pub::Straße", "verified")], answer.get("scopes")
    assert located(answer) == [], "N2 refuses Strassen as Ledger-2 is refused: no Citation, no finding"
    brief = ok(world.tessr(scopes.priv, "brief", "pub::Strasse", "--tree", "staged", "--json"), "brief").json()
    spans = [citer["span"] for group in brief["cited_by"] for citer in group["citers"] if citer["path"] == NOTES]
    assert brief["resolved"]["address"] == f"{TERM}-{NUMBER['Straße']}" and spans == [phrase], brief["cited_by"]


def test_ac434_the_exact_case_of_an_alias_wins(world, scopes):
    fetched(world, scopes)
    written(world, scopes.priv, "# Names\n\nRead pub::desired first.\n")
    assert foreign(judged(world, scopes.priv)) == [("pub::desired", "verified")]


def test_ac434_a_name_followed_by_a_dash_and_digit_is_none_and_an_address_comes_first(world, scopes):
    fetched(world, scopes)
    written(world, scopes.priv, spelled("# Names\n\nSee pub::Ledger-2 and pub::@-1.\n"))
    assert foreign(judged(world, scopes.priv)) == [(spelled("pub::@-1"), "verified")]


def test_ac434_a_file_read_whole_code_an_unknown_scope_and_std_cite_nothing(world, scopes):
    fetched(world, scopes)
    written(world, scopes.priv, "fn x() { pub::Ledger }\n", "src/x.rs")
    written(world, scopes.priv, "# Names\n\n`pub::Ledger` and std::fmt and tesera::Ledger.\n")
    answer = judged(world, scopes.priv)
    assert foreign(answer) == [] and foreign(answer, "src/x.rs") == [], answer.get("scopes")
    assert located(answer) == [] and located(answer, "src/x.rs") == [], answer["errors"]


def test_ac434_the_own_scope_written_cites_the_local_name(world, scopes):
    written(world, scopes.priv, "# Names\n\nSee priv::State and priv::state.\n")
    assert local_names(world, scopes.priv) == [(3, "State"), (3, "state")]


def test_ac434_before_a_fetch_the_head_alone_is_claimed_and_after_it_the_whole_name(world, scopes):
    written(world, scopes.priv, "# Names\n\nRead pub::Desired State first.\n")
    before = judged(world, scopes.priv)
    assert unverified(before) == ["pub::Desired"]
    assert local_names(world, scopes.priv) == [(3, "State")]
    fetched(world, scopes)
    after = judged(world, scopes.priv)
    assert foreign(after) == [("pub::Desired state", "verified")]
    assert local_names(world, scopes.priv) == []
    stamp = world.tessr(scopes.priv, "check", "--tree", "staged").out.splitlines()
    assert "scope pub not fetched" not in stamp and any(line.startswith("scope pub at ") for line in stamp), stamp


# -- AC-435 -----------------------------------------------------------------------------------------------------------

def test_ac435_a_retired_name_is_refused_with_its_rewrite_which_fix_writes_in_priv_alone(world, scopes):
    fetched(world, scopes)
    written(world, scopes.priv, "# Names\n\nSee pub::Old name.\n")
    found = world.tessr(scopes.priv, "check", "--json")
    (error,) = [error for error in found.json()["errors"] if error["location"].startswith(NOTES)]
    assert (found.code, error["code"], error["location"]) == (1, "E-CITE-NAME-RETIRED", f"{NOTES}:3:5"), found.out
    assert "unfinished" not in found.json(), "a foreign refusal is no unfinished finding: the working tree drafts no rename"
    assert "pub::New name" in error["next"], error
    pub_status = world.git(scopes.pub, "status", "--porcelain")
    fixed = world.tessr(scopes.priv, "fix")
    assert "wrote docs/names.md" in fixed.out, fixed.out
    assert (scopes.priv / NOTES).read_text("utf-8") == "# Names\n\nSee pub::New name.\n"
    assert world.git(scopes.pub, "status", "--porcelain") == pub_status


@pytest.mark.parametrize("name", ["Gone", "Epoch"])
def test_ac435_a_name_retired_with_none_or_released_is_refused_with_the_words(world, scopes, name):
    fetched(world, scopes)
    written(world, scopes.priv, f"# Names\n\nSee pub::{name}.\n")
    found = world.tessr(scopes.priv, "check", "--json")
    (error,) = [error for error in found.json()["errors"] if error["location"].startswith(NOTES)]
    assert error["code"] == "E-CITE-NAME-RETIRED", error
    assert error["next"] == "write the words you mean", error
    plan = world.tessr(scopes.priv, "fix", "--plan", "--json").json()
    assert plan["fix_plan"]["diff"] == "", plan["fix_plan"]


def test_ac435_an_unknown_name_is_refused_at_its_head_with_did_you_mean(world, scopes):
    fetched(world, scopes)
    written(world, scopes.priv, "# Names\n\nSee pub::Ledgr now.\n")
    found = world.tessr(scopes.priv, "check")
    assert "tessr: error[E-CITE-UNKNOWN]: docs/names.md:3:5: pub::Ledgr" in found.err, found.err
    assert "  did you mean: tessr brief pub::Ledger" in found.err.splitlines(), found.err


def test_ac435_a_name_declared_before_its_ledger_act_is_pending_until_bound_and_fetched(world, scopes):
    path = scopes.pub / "docs/lexicon.md"
    write_lf(path, path.read_text("utf-8") + "| New row |  | Not bound yet. |\n")
    world.git(scopes.pub, "add", "docs/lexicon.md")
    world.git(scopes.pub, "commit", "-q", "--no-verify", "-m", "a row before its Ledger act")
    world.git(scopes.pub, "push", "-q", "origin", "main")
    fetched(world, scopes)
    written(world, scopes.priv, "# Names\n\nSee pub::New row.\n")
    assert located(judged(world, scopes.priv)) == [("E-CITE-PENDING", f"{NOTES}:3:5")]


def test_ac435_a_rename_in_pub_stays_verified_until_priv_fetches_then_is_refused_and_never_blocks_the_hook(world, scopes):
    fetched(world, scopes)
    written(world, scopes.priv, "# Names\n\nSee pub::Ledger.\n")
    world.commit_all(scopes.priv, "priv cites Ledger")
    ok(world.tessr(scopes.pub, "retire", "--now", "--name", "Ledger", "--by", "Journal"), "rename Ledger")
    edit_row(scopes.pub, "docs/lexicon.md", "Ledger", "Journal")
    world.commit_all(scopes.pub, "Ledger becomes Journal")
    world.git(scopes.pub, "push", "-q", "origin", "main")
    assert located(world.tessr(scopes.priv, "check", "--fetched", "--json").json()) == []
    fetched(world, scopes)
    after = world.tessr(scopes.priv, "check", "--json").json()
    (error,) = [error for error in after["errors"] if error["location"].startswith(NOTES)]
    assert (error["code"], "pub::Journal" in error["next"]) == ("E-CITE-NAME-RETIRED", True), error
    write_lf(scopes.priv / "docs/other.md", "# Other\n")
    world.git(scopes.priv, "add", "docs/other.md")
    world.git(scopes.priv, "commit", "-q", "-m", "an unrelated file")


def test_ac435_never_fetched_each_is_unverified_with_no_finding(world, scopes):
    written(world, scopes.priv, "# Names\n\nSee pub::Ledger, pub::Old name and pub::Ledgr.\n")
    answer = judged(world, scopes.priv)
    assert located(answer) == [] and answer["exit"] == 0, answer["errors"]
    assert unverified(answer) == ["pub::Ledger", "pub::Old", "pub::Ledgr"]


# -- AC-436 -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("path", [NOTES, "src/x.py"])
def test_ac436_a_foreign_names_number_is_refused_naming_the_name_with_its_scope(world, scopes, path):
    fetched(world, scopes)
    old = NUMBER["Old name"]
    written(world, scopes.priv, f"# Names\n\nSee pub::{TERM}-1, pub::{TERM}-{old} and pub::{TERM}-99.\n", path)
    answer = judged(world, scopes.priv)
    errors = [error for error in answer["errors"] if error["location"].startswith(path)]
    assert [error["code"] for error in errors] == ["E-CITE-NAME-NUMBER"] * 3, errors
    assert [error["next"] for error in errors] == [
        "write the name pub::Ledger in its place", "write the name pub::New name in its place",
        "write the words you mean: a name is never cited by a number"]
    plan = world.tessr(scopes.priv, "fix", "--plan", "--json").json()
    assert plan["fix_plan"]["diff"] == "", plan["fix_plan"]


def test_ac436_not_fetched_a_names_number_is_an_unverified_foreign_address(world, scopes):
    written(world, scopes.priv, f"# Names\n\nSee pub::{TERM}-1.\n")
    answer = judged(world, scopes.priv)
    assert located(answer) == [] and unverified(answer) == [f"pub::{TERM}-1"]


# -- AC-437 -----------------------------------------------------------------------------------------------------------

def test_ac437_a_bare_foreign_name_cites_nothing_and_brief_names_the_scoped_brief(world, scopes):
    fetched(world, scopes)
    written(world, scopes.priv, "# Names\n\nThe Ledger moves.\n")
    assert located(judged(world, scopes.priv)) == []
    refused = world.tessr(scopes.priv, "brief", "Ledger")
    assert refused.code == 1 and "E-BRIEF-TERM" in refused.err, refused.err
    assert "did you mean: tessr brief pub::Ledger" in refused.err, refused.err
    assert "next: tessr explain Ledger" in refused.err, refused.err


def test_ac437_a_row_redeclaring_a_foreign_name_is_an_ordinary_row(world, scopes):
    fetched(world, scopes)
    ok(world.tessr(scopes.priv, "mint", "words", "Ledger"), "mint Ledger in priv")
    path = scopes.priv / "docs/words.md"
    text = path.read_text("utf-8")
    write_lf(path, "".join(line.rstrip("|").rstrip() + " See pub::Ledger. |\n" if line.startswith("| Ledger |")
                           else line + "\n" for line in text.splitlines()))
    world.git(scopes.priv, "add", "docs/words.md")
    written(world, scopes.priv, "# Names\n\nThe Ledger moves.\n")
    answer = judged(world, scopes.priv)
    assert located(answer) == [] and located(answer, "docs/words.md") == [], answer["errors"]
    assert ("pub::Ledger", "verified") in foreign(answer, "docs/words.md"), answer.get("scopes")


def test_ac434_the_language_server_gives_a_foreign_name_one_token(world, scopes):
    from support.lsp import Session

    fetched(world, scopes)
    written(world, scopes.priv, "# Names\n\nRead pub::Desired State first.\n")
    session = Session(world, scopes.priv)
    try:
        uri = session.open(NOTES)
        data = session.request("textDocument/semanticTokens/full", {"textDocument": {"uri": uri}})["data"]
    finally:
        session.close()
    tokens, line, column = [], 0, 0
    for index in range(0, len(data), 5):
        delta_line, delta_start, length = data[index:index + 3]
        line, column = line + delta_line, (column + delta_start if delta_line == 0 else delta_start)
        tokens.append((line, column, length))
    assert (2, 5, len("pub::Desired State")) in tokens and not [item for item in tokens if item[0] == 2
                                                                and item != (2, 5, len("pub::Desired State"))], tokens
