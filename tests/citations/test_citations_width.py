"""AC-516 (ADR-4.2, ADR-7.2; RUL-199.7): a Registry that declares `id_width` has every id Tessera writes at that width, and its
numbers are read as before, whatever their padding.

Placement: the commands, both doors and the Knowledge base file on one local fixture, the criterion's: `proposals`,
prefix `SE`, its names padded to four digits, as swift-evolution's are. Determinism: every file and number is fixed."""

from __future__ import annotations

import pytest

from support.fixing import offered
from support.ids import (NAMES, NAMES_FILE, NAMING, NOTES, answers, citers, config, declared, findings, ledger_tree, lines_of, off_form,
                         prefix_changed, reconfigured, registry, silent_on, suggested, unchanged_by_fix)
from support.view import ok
from support.world import write_lf

WIDTH = "id_width = 4"
LABEL = ("token", "[{label}] ")


def proposals(*keys: str, prefix: str = "SE", start: int = 1) -> str:
    return registry("proposals", prefix, "{n:04}-{title}.md", *keys, label=LABEL, start=start)


TEXT = "# Notes\n\nSE-0296\n\nSE-296\n\nSE-0296.motivation\n"
FILES = {"proposals/0001-first.md": "# First\n\nSome text.\n",
         "proposals/0296-second.md": "# Second\n\nIt follows SE-0001.\n\n## [motivation] Motivation\n\nMore text.\n",
         NOTES: TEXT}
NARROW = r"SE-\d{1,3}(?!\d)"
"""An id of the Registry off its declared width."""


def fixture(world, *keys: str, text: str = TEXT, name: str = "repo"):
    return declared(world, {**FILES, NOTES: text}, config(proposals(*keys)), ("proposals",), name)


def test_ac516_both_spellings_name_one_entry_and_list_the_three_tokens(world):
    repo = fixture(world, WIDTH)
    short, padded = (ok(world.tessr(repo, "brief", written), written).out for written in ("SE-296", "SE-0296"))
    assert short == padded and 'node: SE-0296 "Second"' in padded, padded
    whole, narrow, section = lines_of(TEXT, "SE-0296", "SE-296", "SE-0296.motivation")
    assert citers(world, repo, "SE-296") == {"SE-0296": [(NOTES, whole), (NOTES, narrow)],
                                             "SE-0296.motivation": [(NOTES, section)]}


def test_ac516_every_answer_writes_the_declared_width(world):
    repo = fixture(world, WIDTH)
    held = answers(world, repo, "proposals", "SE-296", "SE-296.motivation", "SE-296")
    assert off_form(held, NARROW) == {}
    assert silent_on(held, "SE-0296", *NAMING, "tessr brief SE-296", "tessr brief SE-296 --json",
                     "tessr resolve SE-296 --json", "tessr status proposals") == []


def test_ac516_a_rewriter_keeps_the_digits_of_a_token_and_a_finding_names_the_entry_at_the_width(world):
    repo = declared(world, {rel: text.replace("SE-", "OLD-") for rel, text in FILES.items()},
                    config(proposals(WIDTH, prefix="OLD")), ("proposals",))
    prefix_changed(world, repo, config(proposals(WIDTH)))
    assert (repo / NOTES).read_text("utf-8") == TEXT, "the rewrites of the change itself keep each token's digits"
    write_lf(repo / NOTES, "OLD-296\n\nOLD-0296\n")
    world.commit_all(repo, "two tokens of the former prefix")
    found = offered(world, repo)
    assert [(error["code"], error["location"], [rewrite["new"] for rewrite in error["rewrites"]]) for error in found] == [
        ("E-CITE-STALE", f"{NOTES}:1:1", ["SE-296"]), ("E-CITE-STALE", f"{NOTES}:3:1", ["SE-0296"])], found
    assert {error["next"] for error in found} == {"tessr fix"}, found
    ok(world.tessr(repo, "fix"), "the next: of both findings")
    assert (repo / NOTES).read_text("utf-8") == "SE-296\n\nSE-0296\n"
    assert findings(world, repo) == []


def test_ac516_a_token_of_no_entry_is_the_one_finding_named_at_the_width(world):
    repo = fixture(world, WIDTH, text=TEXT + "\nSE-0999\n")
    checked = world.tessr(repo, "check", "--json").json()
    line, = lines_of(TEXT + "\nSE-0999\n", "SE-0999")
    assert [(error["code"], error["location"], error["found"], error["expected"]) for error in checked["errors"]] == [
        ("E-CITE-UNKNOWN", f"{NOTES}:{line}:1", "SE-0999", "an id up to SE-0296")], checked["errors"]
    assert checked["exit"] == 1 and "SE-999" not in checked["errors"][0]["message"], checked["errors"]
    assert world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]["rewrites"] == []


def test_ac516_a_mint_and_a_validated_draft_are_written_at_the_width(world):
    repo = fixture(world, WIDTH)
    assert ok(world.tessr(repo, "mint", "proposals", "Next"), "mint").out == "SE-0297\tproposals/0297-next.md\n"
    assert (repo / "proposals/0297-next.md").read_text("utf-8").splitlines()[0] == "# SE-0297 — Next"
    draft = ok(world.tessr(repo, "mint", "proposals", "--provisional", "Later", "--json"), "draft").json()["id"]
    assert draft.startswith("SE-draft-"), draft
    write_lf(repo / NOTES, f"{TEXT}\n{draft}\n")
    write_lf(repo / "docs/other.md", f"See {draft}.\n")
    world.git(repo, "add", "-A")
    ok(world.tessr(repo, "sync"), "sync")
    assert (repo / NOTES).read_text("utf-8") == f"{TEXT}\nSE-0298\n"
    assert (repo / "docs/other.md").read_text("utf-8") == "See SE-0298.\n"


def test_ac516_a_number_longer_than_the_width_is_written_whole(world):
    repo = declared(world, {"proposals/12345-long.md": "# Long\n", NOTES: "SE-12345\n"}, config(proposals(WIDTH)),
                    ("proposals",))
    assert ok(world.tessr(repo, "resolve", "SE-12345", "--json"), "resolve").json()["address"] == "SE-12345"
    assert citers(world, repo, "SE-12345") == {"SE-12345": [(NOTES, 1)]}
    assert ok(world.tessr(repo, "mint", "proposals", "Next"), "mint").out == "SE-12346\tproposals/12346-next.md\n"


def test_ac516_a_registry_of_rows_writes_its_rows_at_the_width(world):
    rows = ("[registries.rules]\nprefix = \"RL\"\ntitle = \"Rules\"\ncounter_start = 1\n" + WIDTH + "\n\n"
            "[registries.rules.storage]\nkind = \"file\"\npath = \"docs/rules.md\"\n\n[registries.rules.rows]\n"
            "on = \"heading\"\nlevel = 2\nsyntax = \"{id} — {title}\"\n\n")
    repo = declared(world, {**FILES, "docs/rules.md": "# Rules\n\n## RL-1 — One\n\nText.\n"},
                    config(proposals(WIDTH), rows), ("proposals", "docs/rules.md"))
    assert ok(world.tessr(repo, "mint", "rules", "Two"), "mint a row").out.startswith("RL-0002\t")
    assert "## RL-0002 — Two" in (repo / "docs/rules.md").read_text("utf-8").splitlines()


def test_ac516_the_ledger_holds_the_number_alone_and_the_key_goes_in_a_commit_of_its_own(world):
    repo, bare = fixture(world, WIDTH), fixture(world, name="without")
    assert ledger_tree(world, repo, "proposals") == ledger_tree(world, bare, "proposals")
    ok(world.tessr(repo, "setup", "hooks"), "hooks")
    refs = world.git(repo, "for-each-ref", "refs/tessera/")
    reconfigured(world, repo, config(proposals()))
    world.commit_all(repo, "the width goes")
    assert world.git(repo, "status", "--porcelain") == "", "the commit hook let the commit through"
    assert 'node: SE-296 "Second"' in ok(world.tessr(repo, "brief", "SE-0296"), "brief").out
    ok(world.tessr(repo, "setup", "converge"), "converge")
    assert world.git(repo, "for-each-ref", "refs/tessera/") == refs


def test_ac516_neither_spelling_is_a_finding_and_no_file_is_changed(world):
    repo = fixture(world, WIDTH)
    assert findings(world, repo) == []
    unchanged_by_fix(world, repo)


@pytest.mark.parametrize("typed", ["SE-297", "SE-0297"])
def test_ac516_a_suggestion_and_its_command_name_the_entry_at_the_width(world, typed):
    repo = declared(world, {**FILES, **NAMES_FILE}, config(proposals(WIDTH), NAMES), ("proposals",))
    assert suggested(world, repo, "brief", typed) == "SE-0296"
