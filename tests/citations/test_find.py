"""`tessr find` on the find fixture (ADR-36): one Registry a query (AC-496), every filter read from a declaration
(AC-497), a refusal for what a declaration proves empty and a count of 0 for what the tree leaves empty (AC-498), the
rows of the stages and the plan (AC-499), field values as `check` judges them (AC-500), and parts, hits and passages
(AC-501)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.appending import APPEND
from support.finding import (ADR, ADR_PATHS, COUNTER, GLO, KEYS, NOTE, NOTE_PATHS, RULE, RULINGS, addresses, answer,
                             counts, documents, find, finding_repo, fixture_parts, refusal, row_counts)
from support.world import SRC, local_repo_with, path_first, write_lf, write_sitecustomize

REGISTRIES_NAMED = ", ".join(f"{key} ({prefix})" for key, prefix in KEYS.items())
"""The four registries, each by key and prefix, as a refusal's `next:` names them."""


def stamped_out(payload: dict) -> dict:
    """An answer without its stamp: what a query, not a coordinate, decides."""
    return {name: value for name, value in payload.items()
            if name not in ("coordinate", "configuration", "ledger_digest", "engine_version")}


# -- AC-496: one Registry a query ---------------------------------------------------------------------------------

def test_ac496_a_registry_is_named_by_its_key_or_its_prefix(world):
    repo = finding_repo(world)
    by_key, by_prefix = find(world, repo, "adr"), find(world, repo, ADR)
    assert (by_key.code, by_prefix.code) == (0, 0), by_key.out + by_prefix.out
    assert by_key.out == by_prefix.out, "the key and the prefix name one registry, and print one answer"
    assert by_key.json()["registry"] == {"key": "adr", "prefix": ADR, "title": "Decisions"}


@pytest.mark.parametrize("argv,grep", [
    ((), False), (("adr,rulings",), False), (("decisions",), False), (("docs/adr",), True), (("src", "cache"), True)],
    ids=["none", "two", "undeclared", "a-folder-path", "a-path-and-a-word"])
def test_ac496_no_registry_a_second_one_an_undeclared_key_and_a_path_are_refused(world, argv, grep):
    error = refusal(world, finding_repo(world), *argv)
    assert error["code"] == "E-FIND-REGISTRY", error
    assert REGISTRIES_NAMED in error["next"], f"the next line names the four registries by key and prefix: {error}"
    assert ("grep" in error["next"]) is grep, \
        f"only a path's refusal says that grep searches code and undeclared files: {error['next']}"


def test_ac496_a_second_operand_is_a_word_never_a_second_registry(world):
    repo = finding_repo(world)
    found = answer(world, repo, "adr", "rulings")
    assert found["registry"]["key"] == "adr"
    assert found["stages"][-1] == {"stage": 4, "filter": "rulings", "entries": 0, "parts": 0, "passages": 0,
                                   "any_word": 0, "per_word": {"rulings": 0}}, found["stages"]


@pytest.mark.parametrize("key", list(KEYS))
def test_ac496_no_answer_holds_an_entry_of_another_registry(world, key):
    found = answer(world, finding_repo(world), key, "cache", "ledger", "--any", "--max-results", "100")
    assert found["hits"], f"the query finds something in {key}"
    assert {hit["entry"].split("-")[0] for hit in found["hits"]} == {KEYS[key]}, addresses(found)
    assert all(hit["path"].startswith("docs/") and hit["address"].startswith(hit["entry"]) for hit in found["hits"])


def test_ac496_a_plan_of_no_registry_lists_the_four_with_their_declarations_and_their_entries(world):
    repo = finding_repo(world)
    plan = answer(world, repo, "--plan")
    kinds = {row["registry"]: row for row in plan["registries"]}
    assert list(kinds) == list(KEYS), "the four registries, in the order of their keys"
    assert {key: (row["prefix"], row["title"], row["entries"]) for key, row in kinds.items()} == {
        "adr": (ADR, "Decisions", COUNTER), "glossary": (GLO, "Glossary", 2), "notes": (NOTE, "Notes", 2),
        "rulings": (RULE, "Rulings", 4)}
    assert all("declared" in row for row in kinds.values())
    assert "hits" not in plan and "stages" not in plan
    text = world.tessr(repo, "find", "--plan")
    assert text.code == 0 and all(f'{key} {prefix} "' in text.out for key, prefix in KEYS.items()), text.out
    assert "cache" not in text.out.lower().replace("docs/", ""), f"a plan prints no text of a document: {text.out}"


def test_ac496_a_plan_of_no_registry_takes_no_filter(world):
    error = refusal(world, finding_repo(world), "--plan", "--n", "1")
    assert error["code"] == "E-FIND-REGISTRY" and REGISTRIES_NAMED in error["next"], error


def test_ac496_words_with_no_registry_search_every_registry_each_hit_naming_its_own(world):
    """AC-496, amended on 2026-12-19: `--every-registry` with a word both `adr` and `rulings` hold answers hits of
    both, `registry` null, the first row `every registry` counting the four registries' entries, and each hit's
    `registry` its own key. Ranked across registries, the hits of one Registry keep the order a query of it alone
    gives them, since the score is counted over the whole tree."""
    repo = finding_repo(world)
    found = answer(world, repo, "--every-registry", "cache", "--max-results", "100")
    plan = answer(world, repo, "--plan")
    assert found["registry"] is None, found["registry"]
    assert (found["stages"][0]["filter"], found["stages"][0]["entries"]) == (
        "every registry", sum(row["entries"] for row in plan["registries"])), found["stages"][0]
    assert {"adr", "rulings"} <= {hit["registry"] for hit in found["hits"]}, addresses(found)
    assert all(hit["entry"].split("-")[0] == KEYS[hit["registry"]] for hit in found["hits"]), found["hits"]
    for key in KEYS:
        alone = answer(world, repo, key, "cache", "--max-results", "100")
        assert [hit["address"] for hit in found["hits"] if hit["registry"] == key] == addresses(alone), key


def test_ac496_in_address_order_every_registry_stands_in_the_order_kinds_lists_them_then_by_number(world):
    """`--plan` lists the registries as `kinds` does."""
    repo = finding_repo(world)
    found = answer(world, repo, "--every-registry", "cache", "--order", "address", "--max-results", "100")
    listed = [row["registry"] for row in answer(world, repo, "--plan")["registries"]]
    places = [(listed.index(hit["registry"]), int(hit["entry"].split("-")[1])) for hit in found["hits"]]
    assert len({place for place, _ in places}) > 1 and places == sorted(places), places


def test_ac496_in_address_order_the_cut_of_every_registry_keeps_the_first_registries(world):
    """With one result, Address order keeps the first hit of the first Registry `kinds` lists that holds the word."""
    repo = finding_repo(world)
    every = answer(world, repo, "--every-registry", "cache", "--order", "address", "--max-results", "100")["hits"]
    first = answer(world, repo, "--every-registry", "cache", "--order", "address", "--max-results", "1")["hits"]
    assert [hit["address"] for hit in first] == [every[0]["address"]], (first, every[:2])


def test_ac496_with_every_registry_every_operand_is_a_word(world):
    found = answer(world, finding_repo(world), "--every-registry", "adr")
    assert found["registry"] is None and found["stages"][-1]["filter"] == "adr", found["stages"]


@pytest.mark.parametrize("argv", [("--n", "1"), ("--where", "state = active"), ("--section", "2")],
                         ids=["n", "where", "section"])
def test_ac496_a_filter_of_stages_1_to_3_with_no_registry_is_refused(world, argv):
    error = refusal(world, finding_repo(world), "--every-registry", *argv, "cache")
    assert error["code"] == "E-FIND-REGISTRY" and REGISTRIES_NAMED in error["next"], error


def test_ac496_a_plan_of_words_with_no_registry_lists_every_registry_then_the_query_s_rows(world):
    repo = finding_repo(world)
    plan = answer(world, repo, "--every-registry", "--plan", "cache")
    assert [row["registry"] for row in plan["registries"]] == list(KEYS), plan["registries"]
    assert all("declared" in row for row in plan["registries"]) and "hits" not in plan, sorted(plan)
    assert [row["filter"] for row in plan["stages"]] == ["every registry", "cache"], plan["stages"]
    text = world.tessr(repo, "find", "--every-registry", "--plan", "cache")
    assert text.code == 0 and "every registry" in text.out, text.out


def test_ac496_a_run_changes_no_file_no_ref_and_starts_no_fetch(world, tmp_path):
    repo = finding_repo(world)
    shim = tmp_path / "shim"
    shim.mkdir()
    log = tmp_path / "git.log"
    write_sitecustomize(shim, GIT_SHIM)
    world.tessr(repo, "system", "engine", "stop")

    def state() -> tuple[str, str]:
        return world.git(repo, "status", "--porcelain", "--untracked-files=all"), world.git(repo, "for-each-ref")

    before = state()
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_GIT_LOG": str(log)}
    for argv in (("adr", "cache"), ("--plan",), ("rulings", "--where", "Date >= 2026-01-01"), ("src", "cache"),
                 ("--every-registry", "cache")):
        world.tessr(repo, "find", *argv, "--json", env=env)
    world.tessr(repo, "system", "engine", "stop")
    assert state() == before, "the tree, the Ledger refs and the remote-tracking refs are as they were"
    ran = [json.loads(line) for line in log.read_text("utf-8").splitlines()]
    assert ran, "the shim logged no git, so it did not run in the engine"
    assert not [call for call in ran if call["run"][:1] in (["fetch"], ["push"], ["ls-remote"])], ran


# -- AC-497: every filter is read from a declaration --------------------------------------------------------------

GIT_SHIM = APPEND + '''import json
import os

from tessr.foundation import gitio

_log = os.environ["TESSR_TEST_GIT_LOG"]
_run = gitio.Git.run
_objects = gitio.Git.objects


def _record(record):
    _append(_log, json.dumps(record) + "\\n")


def _logged_run(self, *args, input_bytes=None):
    _record({"run": list(args), "objects": []})
    return _run(self, *args, input_bytes=input_bytes)


def _logged_objects(self, specs):
    specs = list(specs)
    _record({"run": [], "objects": specs})
    return _objects(self, specs)


gitio.Git.run = _logged_run
gitio.Git.objects = _logged_objects
'''
"""An engine that logs every git process it runs and every object it asks git for, one JSON record a line."""

FIELD_NEXT = "Status (enum: proposed, accepted, superseded); state; superseded-by"

REFUSALS = [
    pytest.param(("adr", "--where", "Phase = done"), "E-FIND-FIELD", (FIELD_NEXT,), id="undeclared-field"),
    pytest.param(("adr", "--where", "status = accepted"), "E-FIND-FIELD", ("write the name as declared: Status",),
                 id="case-of-a-field"),
    pytest.param(("notes", "--where", "Status = accepted"), "E-FIND-FIELD",
                 ("notes declares no field", "tessr setup detect notes --shape --plan"), id="no-field-declared"),
    pytest.param(("adr", "--where", "Status = done"), "E-FIND-VALUE", ("proposed, accepted, superseded",),
                 id="value-outside-the-enum"),
    pytest.param(("adr", "--where", "Status > accepted"), "E-FIND-OP", ("=, !=, in",), id="operator-of-another-kind"),
    pytest.param(("rulings", "--where", "Date > yesterday"), "E-FIND-VALUE", ("a calendar date YYYY-MM-DD",),
                 id="no-date"),
    pytest.param(("rulings", "--where", f"Informs cites {GLO}-1"), "E-FIND-VALUE",
                 (f"adr, rulings: {ADR}-<n>, {RULE}-<n>",), id="address-of-a-registry-not-cited"),
    pytest.param(("adr", "--where", "state = done"), "E-FIND-VALUE", ("active, bound, followed",), id="no-state"),
    pytest.param(("adr", "--where", f"superseded-by = {RULE}-1"), "E-FIND-VALUE", (f"{ADR}-<n>",),
                 id="successor-of-another-registry"),
    pytest.param(("adr", "--where", "Status is accepted"), "E-FIND-WHERE",
                 ("<name> <operator> <value>", "<name> (the field is written)", "!<name> (the field is not written)"),
                 id="no-form"),
    pytest.param(("adr", "--where", "Status ="), "E-FIND-WHERE", ("<name> <operator> <value>",), id="no-value"),
    pytest.param(("adr", "--section", "7"), "E-FIND-SECTION", ("1 Context, 2 Decision",), id="undeclared-section"),
    pytest.param(("glossary", "--depth", "0"), "E-FIND-SECTION", ("a row is one node",), id="depth-of-a-row"),
    pytest.param(("glossary", "--kind", "entry"), "E-FIND-SECTION", ("a row is one node",), id="kind-of-a-row"),
    pytest.param(("adr", "--kind", "paragraph"), "E-FIND-KIND", ("entry, heading, item",), id="no-kind"),
    pytest.param(("adr", "--n", "2..x"), "E-FIND-RANGE", ("--n 10..20,35,40..",), id="no-range"),
    pytest.param(("adr", "--depth", "3..1"), "E-FIND-RANGE", ("--depth 10..20,35,40..",), id="reversed-range"),
    pytest.param(("adr", "--order", "score", "cache"), "E-FIND-ORDER", ("rank, address",), id="no-order"),
    pytest.param(("adr", "--order", "rank"), "E-FIND-ORDER", ("write the words",), id="rank-with-no-word"),
    pytest.param(("adr", "--regex", "cache", "ledger"), "E-FIND-QUERY", ("leave the words out, or --regex",),
                 id="words-with-a-pattern"),
    pytest.param(("adr", "--any"), "E-FIND-QUERY", ("write the words",), id="any-with-no-word"),
    pytest.param(("adr", "--title", "(a"), "E-FIND-PATTERN", ("write the pattern with literals",),
                 id="title-outside-the-dialect"),
]


@pytest.mark.parametrize("argv,code,named", REFUSALS)
def test_ac497_what_no_declaration_holds_is_refused_and_the_next_line_names_what_is_declared(world, argv, code, named):
    error = refusal(world, finding_repo(world), *argv)
    assert error["code"] == code, error
    assert all(text in error["next"] for text in named), f"the next line names {named}: {error['next']!r}"
    assert error["location"] == "tessr find" and error["expected"] and error["found"], error


@pytest.mark.parametrize("predicate", ["Status", "!Status", "state = active", "superseded-by", "!superseded-by",
                                       "state in retired,removed", f"superseded-by = {ADR}-3", "Status!=accepted",
                                       "Status in proposed, accepted"])
def test_ac497_a_predicate_on_a_declared_name_is_accepted(world, predicate):
    found = answer(world, finding_repo(world), "adr", "--where", predicate, "--list")
    assert found["stages"][1]["filter"] == f"--where {predicate}", found["stages"]


def test_ac497_a_declared_section_is_named_by_its_title_or_by_its_label(world):
    repo = finding_repo(world)
    by_title, by_label = find(world, repo, "adr", "--section", "Decision"), find(world, repo, "adr", "--section", "2")
    assert by_title.code == 0 and by_title.out == by_label.out, by_title.out + by_label.out
    assert addresses(by_title.json()) == [f"{ADR}-1.2", f"{ADR}-1.2.1", f"{ADR}-2.2", f"{ADR}-3.2", f"{ADR}-4.2"]


def test_ac497_a_refusal_is_printed_with_no_document_read(world, tmp_path):
    """Every refusal a declaration decides, on a commit, by an engine that logs each object it asks git for: none is
    a file of a Registry's storage. The same engine, asked a query it answers, reads them: the log would show one."""
    repo = finding_repo(world)
    shim = tmp_path / "shim"
    shim.mkdir()
    log = tmp_path / "git.log"
    write_sitecustomize(shim, GIT_SHIM)
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_GIT_LOG": str(log)}

    def documents_read(*argv: str) -> tuple[int, list[str]]:
        world.tessr(repo, "system", "engine", "stop")
        log.unlink(missing_ok=True)
        result = world.tessr(repo, "find", *argv, "--tree", "HEAD", "--json", env=env)
        world.tessr(repo, "system", "engine", "stop")
        asked = [spec for line in log.read_text("utf-8").splitlines() for spec in json.loads(line)["objects"]]
        assert asked, f"tessr find {argv}: the shim logged no object, so it did not run in the engine"
        return result.code, [spec for spec in asked if ":docs/" in spec]

    code, read = documents_read("adr", "cache")
    assert code == 0 and any(spec.endswith(ADR_PATHS[1]) for spec in read), \
        f"a query that is answered reads the documents, and the log shows it: {read}"
    for case in REFUSALS:
        argv = case.values[0]
        code, read = documents_read(*argv)
        assert (code, read) == (1, []), f"tessr find {' '.join(argv)} is refused with no document read: {read}"


# -- AC-498: a refusal for what a declaration proves empty, 0 for what the tree leaves empty ---------------------

def test_ac498_a_range_above_the_counter_counts_nothing(world):
    found = answer(world, finding_repo(world), "adr", "--n", "400..")
    assert found["stages"][1] == {"stage": 1, "filter": "--n 400..", "entries": 0, "parts": 0, "passages": 0}
    assert found["hits"] == [] and found["total"] == {"entries": 0, "parts": 0, "passages": 0}


def test_ac498_a_declared_value_no_entry_writes_counts_nothing_and_an_undeclared_one_is_refused(world):
    repo = finding_repo(world)
    write_lf(repo / ADR_PATHS[2], documents()[ADR_PATHS[2]].replace("superseded", "proposed"))
    found = answer(world, repo, "adr", "--where", "Status = superseded")
    assert row_counts(found["stages"][1]) == {"entries": 0, "parts": 0, "passages": 0}, found["stages"]
    assert refusal(world, repo, "adr", "--where", "Status = done")["code"] == "E-FIND-VALUE"


def test_ac498_a_section_no_document_holds_counts_nothing_under_an_open_shape_and_is_refused_under_a_closed_one(world):
    repo = finding_repo(world)
    found = answer(world, repo, "notes", "--section", "missing")
    assert found["stages"][1] == {"stage": 2, "filter": "--section missing", "entries": 0, "parts": 0, "passages": 0}
    assert refusal(world, repo, "adr", "--section", "7")["code"] == "E-FIND-SECTION"


def test_ac498_a_title_filter_counts_the_untitled_entries(world):
    repo = finding_repo(world)
    found = answer(world, repo, "notes", "--title", "cache")
    assert found["stages"][1] == {"stage": 1, "filter": "--title cache", "entries": 0, "parts": 0, "passages": 0,
                                  "untitled": 2}, "every Entry of notes is untitled"
    titled = answer(world, repo, "adr", "--title", "^key the", "--depth", "0", "--list")
    assert addresses(titled) == [f"{ADR}-2", f"{ADR}-3"] and titled["stages"][1]["untitled"] == 0, titled["stages"]


def test_ac498_no_hit_for_two_words_names_each_word_s_count_and_any(world):
    repo = finding_repo(world)
    found = answer(world, repo, "adr", "cache", "zebra")
    assert found["hits"] == []
    assert found["next"] == ("no passage holds every word (cache 9, zebra 0); to keep a passage that holds one of "
                             "them: tessr find adr --any cache zebra"), found["next"]
    widened = answer(world, repo, "adr", "--any", "cache", "zebra", "--order", "address", "--max-results", "100")
    assert len(widened["hits"]) == 9 and "next" not in widened
    assert "next" not in answer(world, repo, "adr", "zebra"), "one word that nothing holds names no --any"


# -- AC-499: the rows of the stages, and the plan -----------------------------------------------------------------

STAGED = ("adr", "--n", "2..9", "--section", "Decision", "--where", "Status != superseded", "cache")


def test_ac499_every_written_filter_leaves_one_row_and_the_test_counts_the_same_from_the_files(world):
    repo = finding_repo(world)
    found = answer(world, repo, *STAGED)
    stages = found["stages"]
    assert [(row["stage"], row["filter"]) for row in stages] == [
        (0, "registry adr"), (1, "--n 2..9"), (2, "--section 2"), (3, "--where Status != superseded"), (4, "cache")]
    parts = fixture_parts()["adr"]
    in_range = [part for part in parts if 2 <= part["entry"] <= 9]
    decided = [part for part in in_range if part["address"].split(".")[1:2] == ["2"]]
    kept = [part for part in decided if part["entry"] != 2]
    holding = [(part, passage) for part in kept for passage in part["passages"] if "cache" in passage[2].lower()]
    by_hand = [{**counts(parts), "entries": COUNTER}, counts(in_range), counts(decided), counts(kept),
               {"entries": len({part["entry"] for part, _ in holding}), "parts": len({part["address"] for part, _ in holding}),
                "passages": len(holding)}]
    assert [row_counts(row) for row in stages] == by_hand, "each row counts what the fixture's files hold"
    assert by_hand == [{"entries": 12, "parts": 13, "passages": 25}, {"entries": 3, "parts": 9, "passages": 17},
                       {"entries": 3, "parts": 3, "passages": 6}, {"entries": 2, "parts": 2, "passages": 4},
                       {"entries": 1, "parts": 1, "passages": 1}], by_hand
    for before, after in zip(stages, stages[1:]):
        assert all(after[name] <= before[name] for name in ("entries", "parts", "passages")), (before, after)
    assert found["total"] == row_counts(stages[-1])
    assert stages[0]["by_state"] == {"bound": 3, "pending": 8, "retired": 1}
    assert (stages[3]["not_written"], stages[3]["off_shape"]) == (1, 1), \
        f"of the three parts the predicate reads, {ADR}-3.2 writes no Status and {ADR}-4.2 one off its shape"
    assert (stages[4]["any_word"], stages[4]["per_word"]) == (1, {"cache": 1})
    assert addresses(found) == [f"{ADR}-3.2"]


def test_ac499_a_word_held_in_several_parts_of_an_entry_counts_each_part_once(world):
    # refs: AC-499
    """`cache` stands in more parts of `adr` than it has entries: the words' row counts each part that holds it, as
    the test counts them from the fixture's files."""
    holding = [(part, passage) for part in fixture_parts()["adr"] for passage in part["passages"]
               if "cache" in passage[2].lower()]
    by_hand = {"entries": len({part["entry"] for part, _ in holding}),
               "parts": len({part["address"] for part, _ in holding}), "passages": len(holding)}
    assert by_hand["parts"] > by_hand["entries"], f"the premise: {by_hand}"
    found = answer(world, finding_repo(world), "adr", "cache")
    assert row_counts(found["stages"][-1]) == by_hand, found["stages"]


def test_ac499_the_text_form_prints_the_same_rows_above_the_hits(world):
    repo = finding_repo(world)
    text = world.tessr(repo, "find", *STAGED)
    assert text.code == 0, text.out + text.err
    assert text.out.splitlines()[:8] == [
        "stage filter                        entries    parts passages",
        "0     registry adr                       12       13       25  by state: bound 3, pending 8, retired 1",
        "1     --n 2..9                            3        9       17",
        "2     --section 2                         3        3        6",
        "3     --where Status != superseded        2        2        4  not written 1, off shape 1",
        "4     cache                               1        1        1  any word 1; cache 1",
        f"1  {ADR}-3.2 · heading · depth 1 · bound · Status: not written · {ADR_PATHS[3]}:9-10",
        "    The cache key is the digest of the bytes read."], text.out
    assert text.out.splitlines()[-1].startswith("stamp: worktree "), text.out


def test_ac499_a_plan_holds_the_declarations_and_no_text(world):
    repo = finding_repo(world)
    result = find(world, repo, "adr", "--plan")
    plan = result.json()
    assert result.code == 0 and "hits" not in plan and "bounds" not in plan, result.out
    assert plan["declared"] == {
        "file_name": "{PREFIX}-{n}.md", "rows": None, "headings": "closed",
        "sections": [{"label": "1", "title": "Context", "required": True},
                     {"label": "2", "title": "Decision", "required": True}],
        "fields": [{"name": "Status", "value": "enum", "values": ["proposed", "accepted", "superseded"], "cites": [],
                    "required": False}],
        "cite_policy": "relaxed", "former": []}
    lines = [line.strip() for text in documents().values() for line in text.splitlines() if len(line.strip()) > 12]
    assert not [line for line in lines if line in result.out], "the bytes of a plan hold no line of a document's text"
    text = world.tessr(repo, "find", "adr", "--plan")
    assert text.out.splitlines()[:7] == [
        'adr ADR "Decisions" · durable · directory docs/adr',
        "declared:",
        "  1 Registry form   {PREFIX}-{n}.md  ->  --n, --title",
        '  2 Document form   heading number "{label}. "; sections: 1 Context, 2 Decision (closed)  ->  --section, '
        "--heading, --depth, --kind",
        "  3 Entry shape     Status (enum: proposed, accepted, superseded, optional); Ledger: state, superseded-by  "
        "->  --where",
        "  4 content         words, or --regex",
        "stage filter        entries    parts passages"], text.out


def test_ac499_a_plan_prints_the_rows_of_the_query_it_plans(world):
    repo = finding_repo(world)
    query = ("adr", "--section", "Decision", "cache")
    planned, run = answer(world, repo, *query, "--plan"), answer(world, repo, *query)
    assert planned["stages"] == run["stages"] and planned["total"] == run["total"]
    assert len(run["hits"]) == 3 and "hits" not in planned


@pytest.mark.parametrize("key", list(KEYS))
def test_ac499_the_declared_of_a_plan_is_what_kinds_answers(world, key):
    from support.mcp import engine_post

    repo = finding_repo(world)
    plan = answer(world, repo, key, "--plan")
    status, raw = engine_post(world, repo, "GET", "/v1/kinds", None, door=False)
    assert status == 200, raw
    row = next(row for row in json.loads(raw)["registries"] if row["registry"] == key)
    assert plan["declared"] == row["declared"] and plan["kind"] == row, (plan["kind"], row)


# -- AC-500: a field's value is the one check judges ---------------------------------------------------------------

def listed(world, repo: Path, key: str, *argv: str) -> list[str]:
    return addresses(answer(world, repo, key, *argv, "--depth", "0", "--list"))


def test_ac500_a_predicate_reads_the_value_an_entry_writes(world):
    repo = finding_repo(world)
    assert listed(world, repo, "adr", "--where", "Status = accepted") == [f"{ADR}-1"]
    assert listed(world, repo, "adr", "--where", "Status != superseded") == [f"{ADR}-1", f"{ADR}-3", f"{ADR}-4"]
    assert listed(world, repo, "adr", "--where", "!Status") == [f"{ADR}-3"]
    assert listed(world, repo, "adr", "--where", "Status") == [f"{ADR}-1", f"{ADR}-2", f"{ADR}-4"]
    assert listed(world, repo, "adr", "--where", "Status in accepted,superseded") == [f"{ADR}-1", f"{ADR}-2"]
    assert listed(world, repo, "adr", "--where", "Status = proposed") == []
    row = answer(world, repo, "adr", "--where", "Status != superseded", "--depth", "0", "--list")["stages"][2]
    assert (row["not_written"], row["off_shape"]) == (1, 1), row


def test_ac500_a_field_not_written_satisfies_only_the_negated_operators_and_the_not_written_form(world):
    repo = finding_repo(world)
    third = f"{ADR}-3"
    for predicate, kept in (("Status = accepted", False), ("Status in proposed,accepted,superseded", False),
                            ("Status", False), ("Status != accepted", True), ("!Status", True)):
        assert (third in listed(world, repo, "adr", "--where", predicate)) is kept, predicate
    unwritten = [f"{RULE}-3", f"{RULE}-4"]
    for predicate, kept in (("Informs ~ .", False), (f"Informs cites {ADR}-2", False), ("Informs", False),
                            ("Informs !~ .", True), ("!Informs", True)):
        found = listed(world, repo, "rulings", "--where", predicate)
        assert all((address in found) is kept for address in unwritten), (predicate, found)


def test_ac500_a_value_off_its_kind_is_carried_as_written_and_is_the_one_check_refuses(world):
    repo = finding_repo(world)
    fourth = answer(world, repo, "adr", "--n", "4", "--depth", "0")["hits"][0]
    assert fourth["fields"] == {"Status": {"value": "done", "from": None, "default": False, "off_shape": True}}
    unfinished = world.tessr(repo, "check", "--json").json()["unfinished"]
    refused = [error for error in unfinished if error["location"].startswith(ADR_PATHS[4])]
    assert [(error["code"], error["found"]) for error in refused] == [("E-SHAPE-FIELD", '"done"')], unfinished
    first = answer(world, repo, "adr", "--n", "1", "--depth", "0")["hits"][0]
    assert first["fields"]["Status"] == {"value": "accepted", "from": None, "default": False, "off_shape": False}
    third = answer(world, repo, "adr", "--n", "3", "--depth", "0")["hits"][0]
    assert third["fields"]["Status"] == {"value": None, "from": None, "default": False, "off_shape": False}


def test_ac500_a_date_is_the_value_check_judges_for_each_row(world):
    """The four rows: a date; one wrapped onto the line below, which `check` reads as no value, a `date` field's
    value standing on its line; one ending in a full stop, which `check` reads without it; and no date."""
    repo = finding_repo(world)
    hits = answer(world, repo, "rulings")["hits"]
    dates = {hit["address"]: (hit["fields"]["Date"]["value"], hit["fields"]["Date"]["off_shape"]) for hit in hits}
    assert dates == {f"{RULE}-1": ("2026-01-10", False), f"{RULE}-2": ("", True), f"{RULE}-3": ("2026-02-01", False),
                     f"{RULE}-4": ("someday", True)}
    unfinished = world.tessr(repo, "check", "--json").json()["unfinished"]
    judged = {error["message"]: error["found"] for error in unfinished if error["location"].startswith(RULINGS)}
    assert judged == {f"{RULE}-2's field Date holds no value": "no value; the lines below are read only for a text field",
                      f"the field Date of {RULE}-4 does not fit its shape": '"someday"'}, \
        f"check refuses the two rows find marks off shape, for the same values, and neither of the others: {judged}"


def test_ac500_an_ordering_keeps_no_value_that_is_no_date_and_counts_it_off_shape(world):
    repo = finding_repo(world)
    found = answer(world, repo, "rulings", "--where", "Date >= 2026-01-01", "--list")
    assert addresses(found) == [f"{RULE}-1", f"{RULE}-3"]
    assert (found["stages"][1]["not_written"], found["stages"][1]["off_shape"]) == (0, 2), found["stages"][1]
    assert listed(world, repo, "rulings", "--where", "Date < 2026-02-01") == [f"{RULE}-1"]
    assert listed(world, repo, "rulings", "--where", "Date = 2026-02-01") == [f"{RULE}-3"]


def test_ac500_cites_reads_the_citations_of_the_value_and_never_a_code_span(world):
    repo = finding_repo(world)
    assert listed(world, repo, "rulings", "--where", f"Informs cites {ADR}-2") == [f"{RULE}-1"], \
        f"{RULE}-1 cites a section of it, and {RULE}-2 writes its id in a code span alone"
    assert listed(world, repo, "rulings", "--where", f"Informs cites {ADR}-2.1") == [f"{RULE}-1"]
    assert listed(world, repo, "rulings", "--where", f"Informs cites {RULE}-1") == [f"{RULE}-2"]
    assert listed(world, repo, "rulings", "--where", f"Informs cites {ADR}-1") == []
    assert listed(world, repo, "rulings", "--where", "Informs !~ adr") == [f"{RULE}-3", f"{RULE}-4"], \
        "the two rows that write no Informs satisfy !~, and the two others hold the letters adr"
    assert listed(world, repo, "rulings", "--where", "Informs ~ key") == [f"{RULE}-2"]


# -- AC-501: parts, hits and passages ------------------------------------------------------------------------------

@pytest.mark.parametrize("key", list(KEYS))
def test_ac501_the_parts_of_an_entry_are_the_entry_and_each_node_resolve_answers_under_it(world, key):
    repo = finding_repo(world)
    by_hand = fixture_parts()[key]
    for number in sorted({part["entry"] for part in by_hand}):
        hits, offset = [], 0
        while offset is not None:
            page = answer(world, repo, key, "--n", str(number), "--order", "address", "--max-results", "2",
                          "--offset", str(offset))
            hits += page["hits"]
            record = next((item for item in page["bounds"]["truncated"] if "cap" not in item), None)
            offset = record["next_offset"] if record is not None else None
        expected = [part for part in by_hand if part["entry"] == number]
        assert [(hit["address"], hit["kind"], hit["depth"]) for hit in hits] == \
            [(part["address"], part["kind"], part["depth"]) for part in expected], f"the parts of {key} {number}"
        assert [hit["n"] for hit in hits] == list(range(1, len(hits) + 1)), "a place is counted across pages"
        for hit in hits:
            resolved = world.tessr(repo, "resolve", hit["address"], "--json")
            assert resolved.code == 0 and resolved.json()["path"] == hit["path"], resolved.out


@pytest.mark.parametrize("key", list(KEYS))
def test_ac501_every_line_of_an_entry_belongs_to_exactly_one_part_and_a_passage_to_the_deepest_node(world, key):
    """Every passage of the Registry, read with a pattern every line matches: each is answered once, under the part
    the fixture's own split gives it, with that split's lines; no two share a line, and together they hold every
    non-blank line of every Entry."""
    repo = finding_repo(world)
    by_hand = [(part["address"], first, last, text) for part in fixture_parts()[key]
               for first, last, text in part["passages"]]
    listed_all = answer(world, repo, key, "--regex", ".", "--list")
    assert listed_all["bounds"]["truncated"] == []
    assert [(hit["address"], *hit["lines"]) for hit in listed_all["hits"]] == [item[:3] for item in by_hand]
    lines = [(hit["path"], line) for hit in listed_all["hits"] for line in range(hit["lines"][0], hit["lines"][1] + 1)]
    assert len(lines) == len(set(lines)), "no line stands in two passages"
    held = {path: text.splitlines() for path, text in documents().items()}
    inside = {(part["path"], line) for part in fixture_parts()[key] for first, last, _ in part["passages"]
              for line in range(first, last + 1)}
    assert set(lines) == inside and all(held[path][line - 1].strip() for path, line in lines)
    shown = answer(world, repo, key, "--regex", ".", "--max-results", "100", "--max-bytes", "150000")
    assert [(hit["address"], hit["text"]) for hit in shown["hits"] if not hit["cut"]] == \
        [(address, text) for address, _, _, text in by_hand if len(text.encode("utf-8")) <= 1500]


def test_ac501_a_passage_under_a_heading_of_depth_2_is_answered_with_that_heading(world):
    repo = finding_repo(world)
    found = answer(world, repo, "adr", "expires")
    assert [(hit["address"], hit["entry"], hit["kind"], hit["depth"], hit["section"]) for hit in found["hits"]] == \
        [(f"{ADR}-1.2.1", f"{ADR}-1", "heading", 2, ["Cache reads", "Decision", "Expiry"])]
    lead = answer(world, repo, "adr", "--n", "1", "--regex", "Status")["hits"]
    assert [(hit["address"], hit["kind"], hit["depth"], hit["section"]) for hit in lead] == \
        [(f"{ADR}-1", "entry", 0, ["Cache reads"])], "a passage of the lead is answered with the Entry's Address"


def test_ac501_a_hit_names_its_node_its_state_its_fields_and_the_lines_that_hold_its_text(world):
    repo = finding_repo(world)
    found = answer(world, repo, "adr", "cache", "--max-results", "100")
    for hit in found["hits"]:
        assert set(hit) == {"n", "registry", "address", "entry", "kind", "depth", "state", "superseded_by", "fields",
                            "section", "path", "lines", "matched", "text", "cut"}, sorted(hit)
        assert hit["registry"] == "adr", hit
        assert hit["kind"] in ("entry", "heading", "item") and hit["matched"] == ["cache"]
        resolved = world.tessr(repo, "resolve", hit["address"], "--json").json()
        assert resolved["path"] == hit["path"], resolved
        held = (repo / hit["path"]).read_text("utf-8").splitlines()[hit["lines"][0] - 1:hit["lines"][1]]
        assert "\n".join(held) == hit["text"], f"the lines {hit['lines']} of {hit['path']} hold the hit's text"
        assert world.tessr(repo, "brief", hit["address"], "--short").code == 0
    assert {hit["depth"] for hit in found["hits"] if hit["address"].count(".") == 1} == {1}
    assert {hit["depth"] for hit in found["hits"] if hit["address"] == hit["entry"]} == {0}


def test_ac501_a_hit_of_a_retired_entry_holds_its_state_and_its_successor(world):
    repo = finding_repo(world)
    hits = answer(world, repo, "adr", "--n", "2..3", "--depth", "0")["hits"]
    assert [(hit["address"], hit["state"], hit["superseded_by"]) for hit in hits] == \
        [(f"{ADR}-2", "retired", f"{ADR}-3"), (f"{ADR}-3", "bound", None)]
    assert listed(world, repo, "adr", "--where", "state = retired") == [f"{ADR}-2"]
    assert listed(world, repo, "adr", "--where", "state = active") == [f"{ADR}-1", f"{ADR}-3", f"{ADR}-4"]
    assert listed(world, repo, "adr", "--where", "state != bound") == [f"{ADR}-2"]
    assert listed(world, repo, "adr", "--where", "superseded-by") == [f"{ADR}-2"]
    assert listed(world, repo, "adr", "--where", f"superseded-by = {ADR}-3") == [f"{ADR}-2"]
    assert listed(world, repo, "adr", "--where", f"superseded-by != {ADR}-3") == [f"{ADR}-1", f"{ADR}-3", f"{ADR}-4"]
    text = world.tessr(repo, "find", "adr", "--n", "2", "--depth", "0", "--list").out
    assert f"1  {ADR}-2 · entry · depth 0 · retired · superseded by {ADR}-3 · Status: superseded · " in text, text


def test_ac501_kind_depth_and_heading_keep_parts_of_the_document_form(world):
    repo = finding_repo(world)
    items = answer(world, repo, "notes", "--kind", "item")
    assert [(hit["address"], hit["kind"], hit["text"]) for hit in items["hits"]] == \
        [(f"{NOTE}-1.1", "item", "- the cache paper"), (f"{NOTE}-1.2", "item", "- the ledger paper")]
    assert addresses(answer(world, repo, "adr", "--depth", "0", "--list")) == [f"{ADR}-{n}" for n in range(1, 5)]
    assert addresses(answer(world, repo, "adr", "--depth", "2..", "--list")) == [f"{ADR}-1.2.1"]
    assert addresses(answer(world, repo, "adr", "--heading", "^Decision", "--list")) == \
        [f"{ADR}-1.2", f"{ADR}-1.2.1", f"{ADR}-2.2", f"{ADR}-3.2", f"{ADR}-4.2"], \
        "each heading so titled, with everything under it"
    assert addresses(answer(world, repo, "adr", "--heading", "^expiry$", "--list")) == [f"{ADR}-1.2.1"]
    assert addresses(answer(world, repo, "adr", "--kind", "entry", "--kind", "heading", "--depth", "0..1",
                            "--n", "1", "--list")) == [f"{ADR}-1", f"{ADR}-1.1", f"{ADR}-1.2"]
    assert addresses(answer(world, repo, "adr", "--section", "2.1", "--section", "Context", "--n", "1", "--list")) == \
        [f"{ADR}-1.1", f"{ADR}-1.2.1"]
    assert addresses(answer(world, repo, "notes", "--section", "2", "--list")) == [f"{NOTE}-1.2"]


def test_ac501_a_hit_with_no_content_filter_is_a_part_shown_with_its_opening_passage(world):
    repo = finding_repo(world)
    hits = answer(world, repo, "adr", "--n", "1")["hits"]
    assert [(hit["address"], hit["lines"], hit["text"]) for hit in hits] == [
        (f"{ADR}-1", [1, 1], f"# {ADR}-1 — Cache reads"), (f"{ADR}-1.1", [5, 5], "## 1. Context"),
        (f"{ADR}-1.2", [10, 10], "## 2. Decision"), (f"{ADR}-1.2.1", [14, 14], "### 2.1. Expiry")]
    assert all("matched" not in hit for hit in hits), "a hit of a query with no word matches none"
    bare = answer(world, repo, "adr", "--n", "1", "--list")["hits"]
    assert [hit["text"] for hit in bare] == [None] * 4, "--list answers no text"
    assert [(hit["address"], hit["lines"]) for hit in bare] == [(hit["address"], hit["lines"]) for hit in hits]


def test_ac501_a_phrase_is_one_word_and_its_white_space_matches_any_run(world):
    repo = finding_repo(world)
    assert addresses(answer(world, repo, "adr", "cache key")) == [f"{ADR}-2.2", f"{ADR}-3.2"]
    assert addresses(answer(world, repo, "adr", "CACHE KEY")) == [], "a word with an upper-case letter is exact"
    assert addresses(answer(world, repo, "adr", "Cache")) == [f"{ADR}-1"], "only the title writes Cache"
    assert addresses(answer(world, repo, "adr", "slow.\nA cache", "--order", "address")) == [f"{ADR}-1.1"], \
        "the white space of a phrase matches the line end between two lines of one passage"
    assert addresses(answer(world, repo, "adr", "--", "-cache")) == []


def test_ac504_a_long_passage_whose_match_is_near_its_start_is_cut_from_its_first_line(world):
    # refs: AC-504
    """The word stands on the passage's second line, the third passes the cap alone and the last is short: the hit
    shows the first two lines, whole, and says that it is cut."""
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], "An opening line.\nThe sentinel stands here.\n" + "filler " * 213 + "\nThe end.\n")
    world.commit_all(repo, "a note of one long passage")
    (hit,) = answer(world, repo, "notes", "sentinel")["hits"]
    assert (hit["text"], hit["lines"], hit["cut"]) == (
        "An opening line.\nThe sentinel stands here.", [1, 2], True), hit


def test_ac499_the_global_registrys_row_counts_a_name_whose_row_is_gone(world):
    # refs: AC-499
    """`Gate` is minted and its row then dropped: the Registry's row counts it as pending beside the bound name."""
    names = "# Names\n\n| Name | Meaning |\n|---|---|\n| Ledger | The record. |\n"
    registries = """\
schema = 15

[project]
name = "finding-names"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[global]
files = ["docs/names.md"]
prefix = "NAME"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
    repo = local_repo_with(world, {"docs/names.md": names}, registries=registries)
    minted = world.tessr(repo, "mint", "global", "Gate")
    assert minted.code == 0, minted.out + minted.err
    write_lf(repo / "docs/names.md", names)
    world.commit_all(repo, "the row of Gate dropped")
    found = answer(world, repo, "global", "record")
    assert found["stages"][0]["by_state"] == {"bound": 1, "pending": 1}, found["stages"]
    assert addresses(found) == ["NAME-1"], found["hits"]
