"""AC-328: a view shows only what it selects (ADR-30.2.4): deny by default, an exclusion over an inclusion, a withheld
section replaced by one marker line, every string that names nothing refused before anything is written, and a retired
node's card under `history` unset."""

from __future__ import annotations

import pytest

from support.kb import graph


def policy(*lines: str, dangling: str = "remove") -> str:
    return "\n".join(["schema = 1", "", "[views.v]", *lines, f'dangling = "{dangling}"']) + "\n"


def shown(run) -> list[str]:
    return [node["address"] for node in run.nodes()]


ADR = ["ADR-1", "ADR-1.1", "ADR-1.2", "ADR-2", "ADR-3"]


def test_ac328_a_view_with_no_include_shows_nothing(exporter):
    run = exporter.run(policy(), "v")
    assert run.code == 0, run.err
    assert shown(run) == [] and run.manifest()["registries"] == [], run.manifest()


def test_ac328_a_registry_covers_its_entries_and_sections_and_registries_counts_them(exporter):
    run = exporter.run(policy('include = ["adr"]'), "v")
    assert run.code == 0, run.err
    assert shown(run) == ADR, shown(run)
    registries = run.manifest()["registries"]
    kind = next(kind for kind in graph("view")["kinds"] if kind["registry"] == "adr")
    assert run.manifest()["stamp"]["view"]["withholds"] is True, run.manifest()["stamp"]
    assert registries == [{**kind, "counter": None, "ledger": None,
                           "counts": {"active": 2, "released": 0, "removed": 0, "retired": 1}}], registries


@pytest.mark.parametrize(("lines", "expected"), [
    (['include = ["adr"]', 'exclude = ["ADR-2"]'], ["ADR-1", "ADR-1.1", "ADR-1.2", "ADR-3"]),
    (['include = ["ADR-2"]', 'exclude = ["adr"]'], []),
    (['include = ["ADR-1"]'], ["ADR-1", "ADR-1.1", "ADR-1.2"]),
    (['include = ["Ledgers book", "tasks"]', 'exclude = ["JOB-2"]'], ["WORD-1", "JOB-1", "JOB-3"]),
], ids=["an-exclusion-over-an-inclusion", "a-registry-excluded-over-its-entry", "an-entry-covers-its-sections",
        "a-name-by-its-alias"])
def test_ac328_an_exclusion_wins_over_an_inclusion(exporter, lines, expected):
    run = exporter.run(policy(*lines), "v")
    assert run.code == 0, run.err
    assert shown(run) == expected, shown(run)


def test_ac328_a_withheld_section_is_one_marker_line_in_its_root_s_text(exporter):
    run = exporter.run(policy('include = ["adr"]', 'exclude = ["ADR-1.2"]'), "v")
    assert run.code == 0, run.err
    assert "ADR-1.2" not in shown(run), shown(run)
    source = next(node for node in graph("view")["nodes"] if node["address"] == "ADR-1")["text"].encode("utf-8")
    start, end = next(node for node in graph("view")["nodes"] if node["address"] == "ADR-1.2")["within"]
    assert run.served("ADR-1") == source[:start] + b"[withheld]\n" + source[end:], run.served("ADR-1")
    assert b"Inner" not in run.served("ADR-1") and b"inner part" not in run.served("ADR-1")


@pytest.mark.parametrize(("lines", "named"), [
    (['include = ["ADR-1.2"]'], 'include "ADR-1.2"'),
    (['include = ["notes"]'], 'include "notes"'),
    (['include = ["Vaults"]'], 'include "Vaults"'),
    (['include = ["adr"]', 'marker = "[gone]"'], "marker"),
    (['include = ["adr"]', 'open = ["nowhere"]'], 'open "nowhere"'),
    (['include = ["adr"]', 'open = "lib"'], "open"),
], ids=["a-section", "no-registry", "no-name", "an-unknown-key", "no-scope", "open-no-list"])
def test_ac328_a_string_that_names_nothing_is_refused_and_no_file_written(exporter, lines, named):
    run = exporter.run(policy(*lines), "v")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and f"view v: {named}" in run.err, run.err
    assert not run.file.exists(), "a refused view wrote a file"


def test_ac328_a_global_entry_s_number_is_refused_naming_its_name(exporter):
    run = exporter.run(policy('include = ["adr"]', 'exclude = ["WORD-2"]'), "v")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and 'view v: exclude "WORD-2"' in run.err, run.err
    assert 'next: write "Vault" in its place' in run.err, run.err
    assert not run.file.exists()


@pytest.mark.parametrize(("string", "unpadded"), [("ADR-001", "ADR-1"), ("ADR-02", "ADR-2"), ("ADR-001.2", "ADR-1.2")],
                         ids=["entry", "short-padding", "section"])
@pytest.mark.parametrize("key", ["include", "exclude"])
def test_adr30_2_4_a_padded_address_is_refused_naming_it_unpadded(exporter, string, unpadded, key):
    """An entry's folder is named with its number padded (`ADR-001-…`), its Address never is: `check` refuses a padded
    Citation, and a view, which names Addresses, refuses one too, its `next:` writing the Address to put instead."""
    lines = [f'include = ["{string}"]'] if key == "include" else ['include = ["adr"]', f'exclude = ["{string}"]']
    run = exporter.run(policy(*lines), "v")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and f'view v: {key} "{string}"' in run.err, run.err
    assert "an address is written with its number unpadded" in run.err, run.err
    assert f'next: write "{unpadded}" in its place' in run.err, run.err
    assert not run.file.exists()


def test_ac328_open_is_judged_against_the_declared_scopes_a_scope_judged_false_refused(exporter):
    """ADR-30.2.4, amended on 2026-12-13: `open` names a scope of the graph's `declared_scopes`; one declared
    `judged = false` makes no Citation, so `open` would keep none, and is refused too."""
    unjudged = graph("view")
    unjudged["declared_scopes"] = [{"scope": "adrs", "judged": False}]
    run = exporter.run(policy('include = ["adr"]', 'open = ["adrs"]'), "v", answer=unjudged)
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and 'view v: open "adrs"' in run.err, run.err
    assert "the scope is declared judged = false, so no citation of it is judged" in run.err, run.err
    assert not run.file.exists()


def test_ac328_open_naming_a_declared_scope_no_citation_cites_adds_nothing_to_the_file(exporter):
    declared = graph("view")
    declared["declared_scopes"] = [{"scope": "shared", "judged": True}]
    opened = exporter.run(policy('include = ["adr"]', 'open = ["shared"]'), "v",
                          answer=declared)
    assert opened.code == 0, opened.err
    assert opened.manifest()["stamp"]["scopes"] == {} and opened.manifest()["stamp"]["view"]["open"] == ["shared"]
    closed = exporter.run(policy('include = ["adr"]'), "v", answer=declared, out="c.kb.zip")
    assert closed.code == 0, closed.err
    assert {name: data for name, data in opened.members().items() if name not in ("manifest.json", "README.md")} == \
        {name: data for name, data in closed.members().items() if name not in ("manifest.json", "README.md")}


@pytest.mark.parametrize(("line", "dangling", "said"), [
    ('foreign_broken = "warn"', "remove", '"warn" is no foreign_broken policy'),
    ("history = false", "hide", '"hide" is no policy'),
    ("foreign_broken = 7", "remove", "7 is no foreign_broken policy"),
])
def test_a_policy_this_build_does_not_write_is_refused_never_written_as_another(exporter, line, dangling, said):
    run = exporter.run(policy('include = ["adr"]', line, dangling=dangling), "v")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and said in run.err, run.err
    assert not run.file.exists()


@pytest.mark.parametrize(("line", "found"), [
    ("history = 1979-05-27", "found 1979-05-27."),
    ('history = "yes"', 'found "yes".'),
    ('include = ["adr", 7, 1979-05-27]', 'found ["adr", 7, 1979-05-27].'),
    ('foreign_broken = "it\'s café"', 'found "it\'s café".'),
    ("open = true", "found true."),
    ("open = { lib = 1979-05-27 }", 'found {"lib": 1979-05-27}.'),
], ids=["a-toml-date", "a-string", "a-list", "a-quote-and-a-letter-past-ascii", "a-boolean", "a-table"])
def test_a_policy_value_is_quoted_as_every_message_quotes_a_value_it_read(exporter, line, found):
    """A refusal's found part writes a value the policy file gave as tessr's other messages do: a string between
    double quotes, a list and a number as JSON writes them, a TOML date as TOML writes it; never Python's quoting."""
    run = exporter.run(policy('include = ["adr"]', line) if not line.startswith("include") else policy(line), "v")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and found in run.err, run.err
    assert not run.file.exists()


def test_a_dangling_that_is_no_string_is_refused_naming_its_value(exporter):
    run = exporter.run('schema = 1\n\n[views.v]\ninclude = ["adr"]\ndangling = 7\n', "v")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and "7 is no policy" in run.err, run.err
    assert not run.file.exists()


def test_foreign_broken_block_is_the_default_and_may_be_written(exporter):
    run = exporter.run(policy('include = ["adr"]', 'foreign_broken = "block"'), "v")
    assert run.code == 0, run.err


def test_ac328_everything_shows_a_registry_declared_after_the_policy(exporter):
    run = exporter.run(policy('include = ["*"]'), "v", answer="view-notes")
    assert run.code == 0, run.err
    assert "NOTE-1" in shown(run), shown(run)
    assert "notes" in {kind["registry"] for kind in run.manifest()["registries"]}, run.manifest()["registries"]


def test_ac328_a_retired_entry_shows_its_card_unless_history_is_true(exporter):
    """As amended on 2026-12-13 (AC-569): a card holds no `reason` unless `history` is true."""
    run = exporter.run(policy('include = ["adr"]'), "v")
    adr_3 = next(node for node in run.nodes() if node["address"] == "ADR-3")
    source = next(node for node in graph("view")["nodes"] if node["address"] == "ADR-3")
    assert adr_3["text_bytes"] == 0 and adr_3["state"] == "retired" and adr_3["whole"] is False, adr_3
    assert (adr_3["title"], adr_3["superseded_by"]) == (source["title"], source["superseded_by"]), adr_3
    assert "reason" not in adr_3["resolve"] and "text" not in adr_3 and "text_from" not in adr_3, adr_3
    run = exporter.run(policy('include = ["adr"]', "history = true"), "v")
    assert run.served("ADR-3") == source["text"].encode("utf-8"), run.served("ADR-3")
    adr_3 = next(node for node in run.nodes() if node["address"] == "ADR-3")
    assert adr_3["resolve"]["reason"] == "superseded by the plan" and adr_3["whole"] is True, adr_3
