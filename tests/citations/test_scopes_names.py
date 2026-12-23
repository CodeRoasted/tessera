"""AC-434, AC-435, AC-436, AC-437, AC-533 (ADR-33.2.11, RUL-173): a foreign name is read after a declared scope in
markdown prose and ends at the longest name of that scope, case folded, or at its head before a fetch; it is verified,
refused or unverified at its scope's fetched coordinate; its number is refused as a local one is; and declaring a scope
imports none of its names.

Tokens of an Address are spelled with `@` for the fixture's prefix, which this repository declares
(`support.scopes.spelled`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.scopes import NUMBER, TERM, edit_row, names_fixture, spelled
from support.view import ok
from support.world import write_lf
from tessr.citations.directives import IGNORE, NEXT_LINE

NOTES = "docs/names.md"


@pytest.fixture
def scopes(world):
    return names_fixture(world)


def written(world, clone: Path, text: str, path: str = NOTES) -> None:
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


QUOTED = "pub::Ledger, pub::Ledgr, priv::State and pub::@-1"
"""A name of `pub`, a head no name of `pub` matches, `priv`'s own name after its scope, and an Address of `pub`."""

OUT_OF_SCOPE = {
    "a block quote": "# Names\n\n> {quoted}\n",
    "a nested block quote": "# Names\n\n> > {quoted}\n",
    "a block quote's lazy line": "# Names\n\n> First words,\n{quoted}\n",
    "a block quote in a list item": "# Names\n\n- An item\n\n  > {quoted}\n",
    "a list in a block quote": "# Names\n\n> - An item\n>   1. {quoted}\n",
    "the front matter": "---\ntitle: {quoted}\n---",
}
"""Each document, the control line appended after a blank line; after the front matter, on the first body line."""


@pytest.mark.parametrize("fetch", [True, False], ids=["fetched", "not fetched"])
@pytest.mark.parametrize("where", sorted(OUT_OF_SCOPE))
def test_ac434_out_of_the_name_scope_a_scoped_name_is_plain_words_and_an_address_still_cites(world, scopes, where,
                                                                                            fetch):
    """ADR-33.2.11 reads a foreign name, and a local name after the own scope, where a local name is read: never in a
    block quote, however nested or held in a list, nor in the front matter (ADR-23.2.1). An Address is read there as
    anywhere in markdown prose (ADR-33.2.2). The last line, outside, is the control that a name of `pub` still cites,
    at its own location. The fixture's own `docs/notes.md` refuses `pub::@-9`, so the exit is 1 by design: the answer
    holding its findings, none in this file, is what says the engine judged the tree."""
    if fetch:
        fetched(world, scopes)
    text = spelled(OUT_OF_SCOPE[where].format(quoted=QUOTED) + "\nOutside: pub::Ledger.\n")
    control = f"{NOTES}:{len(text.splitlines())}:10"
    written(world, scopes.priv, text)
    answer = judged(world, scopes.priv)
    shown = f"{where}, {'fetched' if fetch else 'not fetched'}, the file:\n{text}\n"
    assert "errors" in answer and located(answer) == [], shown + f"the answer: {answer}"
    cited = sorted((item["token"], item["verdict"], item["location"]) for scope in answer["scopes"].values()
                   for item in scope["citations"] if item["location"].startswith(NOTES + ":"))
    verdict = "verified" if fetch else "unverified"
    assert [(token, judged_as) for token, judged_as, _ in cited] == sorted(
        [("pub::Ledger", verdict), (spelled("pub::@-1"), verdict)]), shown + f"cited: {cited}"
    assert dict((token, at) for token, _, at in cited)["pub::Ledger"] == control, \
        shown + f"pub::Ledger is not cited at the control's {control} alone: {cited}"
    assert sorted(unverified(answer)) == ([] if fetch else sorted(["pub::Ledger", spelled("pub::@-1")])), \
        shown + f"unverified: {answer['unverified']}"
    assert local_names(world, scopes.priv) == [], shown + "priv::State is out of the name scope too"


SENTENCE = "Read pub::Desired State first."
"""A line holding a foreign name, `pub`'s `Desired state`, whose span holds `priv`'s own `State`."""
DIRECTED = {"line": f"# Names\n\n{SENTENCE} <!-- {IGNORE} a quoted sentence -->\n",
            "next-line": f"# Names\n\n<!-- {NEXT_LINE} a quoted sentence -->\n{SENTENCE}\n"}
"""The sentence taken out by a directive on its own line, and by one on the line above it."""


@pytest.mark.parametrize("fetch", [True, False], ids=["fetched", "not fetched"])
@pytest.mark.parametrize("form", sorted(DIRECTED))
def test_ac533_a_directive_on_a_foreign_name_takes_out_what_the_line_would_cite_each_once(world, scopes, form, fetch):
    """AC-533 (ADR-7.2, ADR-8.2, RUL-206): a directive's line reads no name, foreign or local, and `check` counts what
    the line would cite were it read, each once. Fetched, that is the one foreign name `pub::Desired State`, its span
    claiming the `State` inside it; before a fetch, its head alone, `pub::Desired`, and the local `State` after it, as
    the line read would cite them. No head is read on the directive's line, so the engine never judges one (a head read
    there as empty text was an `E-ENGINE-INTERNAL`, exit 2). Fetched, the fixture's own `docs/notes.md` refuses
    `pub::@-9`, so the exit is 1 by design; before a fetch it is unverified, and the exit 0."""
    if fetch:
        fetched(world, scopes)
    written(world, scopes.priv, DIRECTED[form])
    target = 3 if form == "line" else 4
    shown = f"{form}, {'fetched' if fetch else 'not fetched'}, the file:\n{DIRECTED[form]}\n"
    text = world.tessr(scopes.priv, "check", "--tree", "staged")
    answer = judged(world, scopes.priv)
    assert text.code == (1 if fetch else 0) and "errors" in answer, shown + text.out + text.err
    assert located(answer) == [] and foreign(answer) == [] and unverified(answer) == [], shown + f"{answer}"
    taken = [("pub::Desired State", 6)] if fetch else [("pub::Desired", 6), ("State", 19)]
    counted = [line for line in text.out.splitlines() if line.startswith("directives:")]
    assert counted == [f"directives: 1 line unread in 1 file, {len(taken)} token{'s' if len(taken) > 1 else ''} on "
                       "them (tessr check --json lists them)"], shown + text.out
    listed = [item for item in answer["directives"] if item["path"] == NOTES]
    assert [(item["target"], [(one["kind"], one["line"], one["written"], one["column"]) for one in item["unread"]])
            for item in listed] == [(target, [("name", target, written, column) for written, column in taken])], \
        shown + json.dumps(listed, indent=1)
    assert local_names(world, scopes.priv) == [], shown + "brief State lists a citer on the directive's line"
    if fetch:
        brief = ok(world.tessr(scopes.priv, "brief", "pub::Desired state", "--tree", "staged", "--json"), "brief")
        citers = [citer for group in brief.json()["cited_by"] for citer in group["citers"] if citer["path"] == NOTES]
        assert citers == [], shown + f"brief pub::Desired state lists a citer on the directive's line: {citers}"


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
    answer = judged(world, scopes.priv)
    assert located(answer) == [("E-CITE-PENDING", f"{NOTES}:3:5")]
    (pending,) = [error for error in answer["errors"] if error["location"].startswith(NOTES)]
    assert pending["next"] == "cite it once pub binds it, then tessr system fetch", pending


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



@pytest.mark.parametrize("fetch", [True, False], ids=["fetched", "never fetched"])
def test_ac435_the_language_server_marks_refused_each_refused_name_under_its_diagnostic(world, scopes, fetch):
    """With `pub` fetched, the token of `pub::Old name`, on each line it covers, and the token at `pub::Ledgr`, one
    piece covering the head, carry `refused`, each under the diagnostic the session publishes there; `pub::Ledger`,
    `pub::desired` and `pub::Knowledge base` carry none. With `pub` never fetched, each is its head alone, none carries
    `refused`, and no finding stands."""
    from support.lsp import REFUSED_MODIFIER, tokens_and_diagnostics

    if fetch:
        fetched(world, scopes)
    text = "# Names\n\nSee pub::Old\nname, pub::Ledgr, pub::Ledger, pub::desired and pub::Knowledge base.\n"
    written(world, scopes.priv, text)
    found, diagnostics = tokens_and_diagnostics(world, scopes.priv, NOTES, fetch)
    second = text.split("\n")[3]
    pieces = {(2, len("See ")): len("pub::Old"), **({(3, 0): len("name")} if fetch else {}),
              **{(3, second.index(name)): len(name) for name in ("pub::Ledgr", "pub::Ledger", "pub::desired")},
              (3, second.index("pub::Knowledge base")): len("pub::Knowledge base" if fetch else "pub::Knowledge")}
    held = {(line, column): (length, modifiers) for line, column, length, modifiers in found if line in (2, 3)}
    assert held == {at: (length, held.get(at, (None, None))[1]) for at, length in pieces.items()}, held
    refused = {at for at, (_, modifiers) in held.items() if modifiers == REFUSED_MODIFIER}
    ledgr = (3, second.index("pub::Ledgr"))
    assert refused == ({(2, len("See ")), (3, 0), ledgr} if fetch else set()), held
    if fetch:
        standing = {(item["range"]["start"]["line"], item["range"]["start"]["character"]): item["code"]
                    for item in diagnostics}
        assert standing == {(2, len("See ")): "E-CITE-NAME-RETIRED", ledgr: "E-CITE-UNKNOWN"}, diagnostics
    else:
        answer = world.tessr(scopes.priv, "check", "--fetched", "--json").json()
        assert located(answer) == [], answer["errors"]


@pytest.mark.parametrize("word", ["Ledgers", "Ledgerdomain"])
def test_a_word_a_foreign_name_only_begins_is_refused_once_the_scope_is_fetched(world, scopes, word):
    # refs: ADR-33.2.11
    """Unverified before the fetch, the token is refused after it, since no name of the scope matches there whole: a
    Citation never leaves the judgement because its scope was read."""
    written(world, scopes.priv, f"# Names\n\nThe pub::{word} stand.\n")
    assert unverified(judged(world, scopes.priv)) == [f"pub::{word}"]
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch pub")
    answer = judged(world, scopes.priv)
    assert located(answer) == [("E-CITE-UNKNOWN", f"{NOTES}:3:5")], (located(answer), foreign(answer), unverified(answer))
