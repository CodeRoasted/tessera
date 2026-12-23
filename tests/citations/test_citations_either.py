"""AC-527 (ADR-4.2, ADR-7.2, ADR-8.2; RUL-203): a Registry that declares `cite_separator = "either"` reads an id with the
dash and without it, and no rewriter changes the separator a writer chose.

Placement: `check`, `brief`, `fix` and `mint` on one local fixture, the criterion's: `notes`, prefix `NOTE`. The
criterion's change of the prefix is made in the configuration and rewritten by `tessr fix`, since `tessr registry
migrate` refuses one (`E-MIGRATE-STATE`). Determinism: every file and number is fixed."""

from __future__ import annotations

from support.fixing import offered
from support.ids import (NAMES, NAMES_FILE, NOTES, citers, config, declared, findings, lines_of, prefix_changed,
                         reconfigured, registry, suggested, tokens_in, unchanged_by_fix)
from support.view import ok
from support.world import write_lf

EITHER = 'cite_separator = "either"'
BARE = 'id_separator = ""'
CODE = "test_notes.py"


def notes(*keys: str, prefix: str = "NOTE") -> str:
    return registry("notes", prefix, "NOTE-{n:03}-{title}.md", *keys, label=("token", "[{label}] "))


CITED = ("NOTE-12", "NOTE12", "NOTE-012", "NOTE7", "NOTE12.intro")
TEXT = "# Notes\n\nNOTE-12\n\nNOTE12\n\nNOTE-012\n\nNOTE012\n\nNOTE7\n\nNOTE12.intro\n"
FILES = {"notes/NOTE-007-seven.md": "# Seven\n", "notes/NOTE-012-twelve.md": "# Twelve\n\n## [intro] Intro\n\nText.\n",
         NOTES: TEXT, CODE: "NOTE12 = [1]\n"}


def fixture(world, *keys: str, text: str = TEXT):
    return declared(world, {**FILES, NOTES: text, **NAMES_FILE}, config(notes(*keys), NAMES), ("notes",))


def test_ac527_both_spellings_cite_and_the_other_form_is_read_at_the_exact_digits(world):
    repo = fixture(world, EITHER)
    assert findings(world, repo) == []
    assert tokens_in(world, repo, NOTES, CODE) == [list(CITED), ["NOTE12"]]
    dashed, bare, padded, section, seven = lines_of(TEXT, "NOTE-12", "NOTE12", "NOTE-012", "NOTE12.intro", "NOTE7")
    assert citers(world, repo, "NOTE-12") == {
        "NOTE-12": [(NOTES, dashed), (NOTES, bare), (NOTES, padded), (CODE, 1)], "NOTE-12.intro": [(NOTES, section)]}
    assert citers(world, repo, "NOTE-7") == {"NOTE-7": [(NOTES, seven)]}


def test_ac527_an_argument_is_read_in_both_and_a_mint_is_written_in_the_declared_form(world):
    repo = fixture(world, EITHER)
    bare, dashed = (ok(world.tessr(repo, "brief", typed), typed).out for typed in ("NOTE12", "NOTE-12"))
    assert bare == dashed and 'node: NOTE-12 "Twelve"' in dashed, dashed
    assert ok(world.tessr(repo, "mint", "notes", "Next"), "mint").out == "NOTE-13\tnotes/NOTE-013-next.md\n"


def test_ac527_fix_plans_no_rewrite_and_changes_no_byte(world):
    unchanged_by_fix(world, fixture(world, EITHER))


def test_ac527_a_token_of_a_former_prefix_keeps_its_separator_and_its_digits(world):
    old = {rel: text.replace("NOTE", "OLD") for rel, text in FILES.items() if not rel.startswith("notes/")}
    held = {rel: text for rel, text in FILES.items() if rel.startswith("notes/")}
    repo = declared(world, {**held, **old}, config(notes(EITHER, prefix="OLD")), ("notes",))
    prefix_changed(world, repo, config(notes(EITHER)))
    write_lf(repo / NOTES, "OLD12\n\nOLD-012\n")
    world.commit_all(repo, "two tokens of the former prefix")
    found = offered(world, repo)
    assert [(error["code"], [rewrite["new"] for rewrite in error["rewrites"]], error["next"]) for error in found] == [
        ("E-CITE-STALE", ["NOTE12"], "tessr fix"), ("E-CITE-STALE", ["NOTE-012"], "tessr fix")], found
    ok(world.tessr(repo, "fix"), "the next: of both findings")
    assert (repo / NOTES).read_text("utf-8") == "NOTE12\n\nNOTE-012\n"


def test_ac527_a_change_of_the_prefix_rewrites_each_token_in_its_own_spelling(world):
    repo = fixture(world, EITHER)
    prefix_changed(world, repo, config(notes(EITHER, prefix="MEMO"), NAMES))
    renamed = TEXT.replace("NOTE", "MEMO").replace("MEMO012", "NOTE012")
    assert (repo / NOTES).read_text("utf-8") == renamed
    assert (repo / CODE).read_text("utf-8") == "MEMO12 = [1]\n"


def test_ac527_beside_an_empty_id_separator_the_same_tokens_are_read_and_ids_written_without_the_dash(world):
    repo = fixture(world, EITHER, BARE)
    assert tokens_in(world, repo, NOTES) == [list(CITED)]
    assert 'node: NOTE12 "Twelve"' in ok(world.tessr(repo, "brief", "NOTE-12"), "brief").out
    assert ok(world.tessr(repo, "mint", "notes", "Next"), "mint").out == "NOTE13\tnotes/NOTE-013-next.md\n"


def test_ac527_a_branch_that_adds_the_key_is_judged_under_it(world):
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", "topic")
    reconfigured(world, repo, config(notes(EITHER), NAMES))
    write_lf(repo / NOTES, TEXT + "\nNOTE99\n")
    world.commit_all(repo, "read either separator")
    line, = lines_of(TEXT + "\nNOTE99\n", "NOTE99")
    assert findings(world, repo) == [("E-CITE-UNKNOWN", f"{NOTES}:{line}:1")]


def test_ac527_a_branch_that_drops_its_reading_is_judged_under_the_default_branch_s(world):
    repo = fixture(world, EITHER)
    world.git(repo, "checkout", "-q", "-b", "topic")
    reconfigured(world, repo, config(notes(BARE), NAMES))
    write_lf(repo / NOTES, TEXT + "\nNOTE-99\n")
    world.commit_all(repo, "drop the dash, and its finding with it")
    line, = lines_of(TEXT + "\nNOTE-99\n", "NOTE-99")
    found = world.tessr(repo, "check", "--json").json()["errors"]
    assert [(error["code"], error["location"], error["found"]) for error in found] == [
        ("E-CITE-UNKNOWN", f"{NOTES}:{line}:1", "NOTE-99")], found


def test_ac527_the_width_is_the_exact_digits_of_the_other_form(world):
    repo = fixture(world, EITHER, "id_width = 3")
    assert tokens_in(world, repo, NOTES) == [["NOTE-12", "NOTE-012", "NOTE012"]]
    assert 'node: NOTE-012 "Twelve"' in ok(world.tessr(repo, "brief", "NOTE-12"), "brief").out


def test_ac527_without_the_key_the_other_form_is_text_and_its_argument_is_refused_with_the_written_one(world):
    repo = fixture(world)
    assert findings(world, repo) == [] and tokens_in(world, repo, NOTES, CODE) == [["NOTE-12", "NOTE-012"], []]
    assert suggested(world, repo, "brief", "NOTE12") == "NOTE-12"
