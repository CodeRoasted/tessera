"""AC-387 and AC-390 (ADR-7.2, ADR-8.2, ADR-26.2.25.5): every file has one of four outcomes, exclude, history, debt or
normal; a debt file's citations and links are judged and counted apart from the verdict, never blocking a commit, while
a Provisional id and an Entry's shape stay findings; `check` prints the `debt:` line, `--debt` lists each debt finding,
`--json` carries `debt` whenever `citations.debt` lists a file, and the language server publishes debt as Information."""

from __future__ import annotations

import json
from pathlib import Path

from support.check import shim
from support.lsp import Session
from support.world import run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

LINE = "See NOTE-1, NOTE-9 and [x](missing.md).\n"
OUTCOMES = '[citations]\nexclude = ["ex.md"]\nhistory = ["hist.md"]\ndebt = ["debt.md"]\n'
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "outcomes"

{OUTCOMES}
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
FILES = {"docs/notes/NOTE-1.md": "# NOTE-1 — First\n\nThe first note.\n",
         **{name: LINE for name in ("ex.md", "hist.md", "debt.md", "plain.md")}}
HISTORY_LINE = "history: 2 citations in 1 file, 1 does not resolve (tessr check --json lists them)"
DEBT_LINE = "debt: 2 findings in 1 file, not counted in the verdict (tessr check --debt lists them)"
IGNORE_NOTE_9 = 'schema = 1\n\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "debt.md"\naddress = "NOTE-9"\n' \
                'reason = "an old note, never written"\n'


def outcomes_clone(world, name: str = "outcomes", registries: str = REGISTRIES,
                   files: dict[str, str] | None = None) -> Path:
    """The fixture of AC-387 on a remote: `notes` binding `NOTE-1`, and the four files each holding `LINE` (`NOTE-9`
    never allocated), each Ledger converged and pushed."""
    remote = world.seeded_remote(registries, {**FILES, **(files or {})})
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    return clone


def codes_at(items: list[dict]) -> list[tuple[str, str]]:
    return [(item["code"], item["location"].rsplit(":", 2)[0]) for item in items]


def removed_plain(world, clone: Path) -> None:
    world.git(clone, "rm", "-q", "plain.md")
    world.commit_all(clone, "plain.md removed")


def test_ac387_the_four_outcomes_on_the_default_branch(world):
    clone = outcomes_clone(world)
    checked = world.tessr(clone, "check", "--tree", "default")
    assert checked.code == 1, checked.out + checked.err
    lines = checked.out.splitlines()
    assert lines[0] == "2 findings in 1 file", checked.out
    assert HISTORY_LINE in lines and DEBT_LINE in lines, checked.out
    assert lines.index(HISTORY_LINE) < lines.index(DEBT_LINE) and lines[lines.index(DEBT_LINE) + 1] == "by code:", \
        f"the debt line stands after the history line and before the summary, which ends before the stamp: {checked.out}"
    payload = world.tessr(clone, "check", "--tree", "default", "--json").json()
    assert sorted(codes_at(payload["errors"])) == [("E-CITE-UNKNOWN", "plain.md"), ("E-LINK-TARGET", "plain.md")], \
        payload["errors"]
    assert codes_at(payload["debt"]) == [("E-CITE-UNKNOWN", "debt.md"), ("E-LINK-TARGET", "debt.md")], payload["debt"]
    assert all(set(item) - {"suggestions"} == set(payload["errors"][0]) - {"suggestions"} for item in payload["debt"]), \
        f"each debt finding has the fields of an item of errors, its suggestions when it has some: {payload['debt']}"
    assert {(item["path"], item["address"]) for item in payload["history"]} == {("hist.md", "NOTE-1"),
                                                                                ("hist.md", "NOTE-9")}, payload
    assert "hist.md" not in json.dumps([payload["errors"], payload["debt"], payload.get("untracked_links", [])]), \
        f"no link of hist.md is judged anywhere: {payload}"
    assert "ex.md" not in json.dumps(payload), f"an excluded file is in no list: {payload}"


def test_ac387_a_staged_tree_with_debt_alone_passes_and_brief_reads_every_outcome_but_exclude(world):
    clone = outcomes_clone(world)
    world.git(clone, "rm", "-q", "plain.md")
    staged = world.tessr(clone, "check", "--tree", "staged")
    assert (staged.code, staged.out.splitlines()[0], staged.err) == (0, "✓ 0 findings", ""), staged.out + staged.err
    assert DEBT_LINE in staged.out.splitlines(), staged.out
    world.git(clone, "reset", "-q", "--hard")
    brief = world.tessr(clone, "brief", "NOTE-1")
    citers = [line for line in brief.out.splitlines() if line.startswith("  ") and ".md:1" in line]
    assert sorted(line.split(" · ")[0].strip() for line in citers) == ["debt.md:1", "hist.md:1", "plain.md:1"], brief.out
    assert [line for line in citers if "hist.md:1" in line][0].endswith("· history"), brief.out
    assert not any(line.endswith("· history") for line in citers if "hist.md" not in line), brief.out


def test_ac387_a_path_both_excluded_and_history_is_excluded_and_history_and_debt_is_history(world):
    outcomes = '[citations]\nexclude = ["ex.md"]\nhistory = ["ex.md", "debt.md"]\ndebt = ["debt.md"]\n'
    clone = outcomes_clone(world, "precedence", REGISTRIES.replace(OUTCOMES, outcomes))
    payload = world.tessr(clone, "check", "--tree", "default", "--json").json()
    assert payload["debt"] == [], payload
    assert {item["path"] for item in payload["history"]} == {"debt.md"}, payload["history"]
    assert [(item["code"], item["found"]) for item in payload["errors"] if item["code"] == "E-DEBT-STALE"] == \
        [("E-DEBT-STALE", "a file citations.history matches")], payload["errors"]


def test_ac387_a_provisional_id_in_debt_is_refused_by_the_hook(world, tmp_path):
    clone = outcomes_clone(world)
    hooked = world.tessr(clone, "setup", "hooks", env=shim(tmp_path))
    assert hooked.code == 0, hooked.out + hooked.err
    write_lf(clone / "debt.md", LINE + "And NOTE-draft-abc123-1 too.\n")
    world.git(clone, "add", "debt.md")
    refused = run_bounded(["git", "commit", "-m", "a draft cited in debt"], cwd=clone,
                          env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert "error[E-CITE-PROVISIONAL]: debt.md:2:" in refused.stdout + refused.stderr, refused.stdout + refused.stderr
    payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert ("E-CITE-PROVISIONAL", "debt.md") in codes_at(payload["errors"]), payload["errors"]
    assert "E-CITE-PROVISIONAL" not in {item["code"] for item in payload["debt"]}, payload["debt"]


def test_ac387_a_shape_finding_in_a_debt_entry_stays_an_error(world):
    shaped = REGISTRIES.replace('debt = ["debt.md"]', 'debt = ["debt.md", "docs/notes/NOTE-1.md"]') + \
        '\n[[registries.notes.shape.fields]]\nname = "Status"\n'
    clone = outcomes_clone(world, "shaped", shaped)
    payload = world.tessr(clone, "check", "--tree", "default", "--json").json()
    assert ("E-SHAPE-FIELD", "docs/notes/NOTE-1.md") in [(code, path.rsplit("#", 1)[0])
                                                         for code, path in codes_at(payload["errors"])], payload
    assert all(item["code"].startswith(("E-CITE-", "E-LINK-")) for item in payload["debt"]), payload["debt"]


def test_ac387_an_ignore_entry_on_the_default_branch_applies_to_a_debt_finding(world):
    clone = outcomes_clone(world, "ignored", files={".tessera/ignore.toml": IGNORE_NOTE_9})
    removed_plain(world, clone)
    checked = world.tessr(clone, "check")
    assert checked.code == 0, checked.out + checked.err
    assert any(line.startswith("ignored[E-CITE-UNKNOWN]: debt.md:1:") for line in checked.out.splitlines()), checked.out
    assert "debt: 1 finding in 1 file, not counted in the verdict (tessr check --debt lists them)" in checked.out, \
        checked.out
    payload = world.tessr(clone, "check", "--json").json()
    assert codes_at(payload["debt"]) == [("E-LINK-TARGET", "debt.md")], payload["debt"]


def test_ac387_a_debt_files_citation_outside_its_cite_from_policy_is_debt_in_the_working_tree(world):
    policed = REGISTRIES + '\n[registries.notes.shape]\ncited_from = ["notes"]\n'
    clone = outcomes_clone(world, "policed", policed, {"plain.md": "Nothing cited.\n"})
    checked = world.tessr(clone, "check")
    assert "notice[unfinished]" not in checked.err, checked.err
    assert "unfinished" not in checked.out.splitlines()[0], checked.out
    payload = world.tessr(clone, "check", "--json").json()
    assert ("E-CITE-FROM", "debt.md") in codes_at(payload["debt"]), payload["debt"]
    assert "unfinished" not in payload, payload


def test_ac390_check_counts_debt_apart_and_lists_it_under_debt(world):
    clone = outcomes_clone(world, "counted")
    removed_plain(world, clone)
    plain = world.tessr(clone, "check")
    lines = plain.out.splitlines()
    assert (plain.code, lines[0], plain.err) == (0, "✓ 0 findings", ""), plain.out + plain.err
    assert lines[1:3] == [HISTORY_LINE, DEBT_LINE], plain.out
    listed = world.tessr(clone, "check", "--debt")
    assert listed.code == 0, listed.out + listed.err
    assert "debt: 2 findings in 1 file, not counted in the verdict" in listed.out.splitlines(), listed.out
    assert "(tessr check --debt lists them)" not in listed.out, listed.out
    notices = [line for line in listed.err.splitlines() if line.startswith("tessr: ")]
    assert [line.split(": ")[1].rsplit(":", 2)[0] for line in notices] == ["debt[E-CITE-UNKNOWN]", "debt[E-LINK-TARGET]"] \
        or [line[:len("tessr: debt[E-LINK-TARGET]: debt.md:1:")] for line in notices] == [
            "tessr: debt[E-CITE-UNKNOWN]: debt.md:1:"[:len("tessr: debt[E-LINK-TARGET]: debt.md:1:")],
            "tessr: debt[E-LINK-TARGET]: debt.md:1:"], listed.err
    assert listed.err.count("\n  next: ") + listed.err.startswith("  next: ") == 2, listed.err
    as_json = world.tessr(clone, "check", "--json")
    assert as_json.out == world.tessr(clone, "check", "--debt", "--json").out, "--debt changes no JSON"
    assert codes_at(as_json.json()["debt"]) == [("E-CITE-UNKNOWN", "debt.md"), ("E-LINK-TARGET", "debt.md")]
    changed = world.tessr(clone, "check", "--changed")
    assert not any(line.startswith("debt:") for line in changed.out.splitlines()), changed.out
    unchanged = world.tessr(clone, "check", "--changed", "--debt")
    assert "debt[" not in unchanged.err, unchanged.err
    assert world.tessr(clone, "check", "--changed", "--json").json()["debt"] == [], "debt.md is unchanged"
    write_lf(clone / "debt.md", LINE + "More.\n")
    touched = world.tessr(clone, "check", "--changed", "--debt")
    assert touched.err.count("tessr: debt[") == 2, touched.err
    assert len(world.tessr(clone, "check", "--changed", "--json").json()["debt"]) == 2, "debt.md is changed"
    assert not any(line.startswith("debt:") for line in touched.out.splitlines()), touched.out


def test_ac390_no_debt_list_prints_no_debt_line_and_no_json_key(world):
    clone = outcomes_clone(world, "undeclared", REGISTRIES.replace('debt = ["debt.md"]\n', ""))
    world.git(clone, "rm", "-q", "plain.md", "debt.md")
    world.commit_all(clone, "plain.md and debt.md removed")
    checked = world.tessr(clone, "check")
    assert checked.code == 0 and not any(line.startswith("debt:") for line in checked.out.splitlines()), checked.out
    assert "debt" not in world.tessr(clone, "check", "--json").json()


def test_ac390_the_help_line_of_debt(world):
    helped = world.tessr(world.repo("helped"), "check", "-h")
    flat = " ".join(helped.out.split())
    assert "--debt list each finding counted as debt, which never blocks a commit" in flat, helped.out


def test_ac390_the_language_server_publishes_debt_as_information(world):
    clone = outcomes_clone(world, "served")
    session = Session(world, clone)
    uri = session.open("debt.md", LINE)
    published = session.diagnostics(uri)
    session.close()
    assert sorted((item["code"], item["severity"]) for item in published) == [("E-CITE-UNKNOWN", 3),
                                                                              ("E-LINK-TARGET", 3)], published
    assert all(item["message"].startswith("tessr: error[") for item in published), published


def test_adr30_the_knowledge_graph_marks_a_citation_in_history(world):
    """ADR-30.2.1, ADR-26.2.25.5: each Citation of the Knowledge graph carries `history`, true when its file is
    history; no `record` field is left."""
    outcomes = OUTCOMES.replace('history = ["hist.md"]', 'history = ["hist.md", "docs/notes/NOTE-2.md"]')
    notes = {"docs/notes/NOTE-2.md": "# NOTE-2 — Second\n\nOnce NOTE-1 said so.\n",
             "docs/notes/NOTE-3.md": "# NOTE-3 — Third\n\nNOTE-1 says so.\n"}
    clone = outcomes_clone(world, "graphed", REGISTRIES.replace(OUTCOMES, outcomes), notes)
    graph = world.tessr(clone, "system", "graph", "--json")
    assert graph.code == 0, graph.err
    cited = {(item["root"], item["history"]) for item in graph.json()["citations"] if item["kind"] != "link"}
    assert cited == {("NOTE-2", True), ("NOTE-3", False)}, graph.out
    assert not any("record" in item for item in graph.json()["citations"]), graph.out
