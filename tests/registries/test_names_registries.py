"""AC-259: a registry is an entry of the global registry under the names its configuration lists, and its title is no
name (ADR-23.2.6).

Every clause runs the CLI. The first two groups start from the names fixture of AC-252 built with `dec` declaring
`names = ["Decisions", "DR"]` and a description (`support.names.named_fixture`), so its creation commit binds
"Decisions" and "DR" to `GLOBAL-1`; the group of a registry declared beside the global registry starts from the plain
fixture, where "Decisions", the one name `dec`'s `names` lists, is `GLOBAL-1`'s only name and the nine minted entries
end at `GLOBAL-10`, so `log` is `GLOBAL-11`. What an act writes, or must not write, is read from the ledger itself: its
head, its counter, its op lines and its names record, never from the act's own words."""

from __future__ import annotations

import re
import shlex
from pathlib import Path

import pytest

from support.asked import loosened
from support.check import stamp_block
from support.names import (ENTRIES, LEDGER_REF, NAMES, NAMES_HEADER, clone_state, counter,
                           ledger_commit, ledger_head, name_bindings, name_citers, named_fixture, names_configuration,
                           names_fixture)
from support.world import write_lf

CONFIG = ".tessera/registries.toml"
PROSE = "# A\n\nThe Decisions hold it.\n\nThe DR holds it.\n\nDEC is a prefix.\n"
"""`docs/a.md` of the first groups: "Decisions" on line 3, "DR" on line 5, the prefix `DEC` on line 7."""
LOG = """
[registries.log]
prefix = "LOG"
title = "Journal"
names = ["Journal", "JR"]
counter_start = 1

[registries.log.storage]
kind = "directory"
path = "docs/log"
"""
JOURNAL = "# A\n\nThe Journal holds it.\n"
LOG_ID = "GLOBAL-11"
RETITLE = 'tessr retire --name "Decisions" --by "Records" --plan'


def line_of(repo: Path, text: str, path: str = CONFIG) -> int:
    """The 1-based line of `path` that holds `text`, which it holds once."""
    lines = (repo / path).read_text(encoding="utf-8").splitlines()
    found = [number for number, line in enumerate(lines, start=1) if text in line]
    assert len(found) == 1, (text, found)
    return found[0]


def at(repo: Path, text: str, column: int) -> str:
    """The location `check` gives a name `text`'s line of the configuration holds, at `column`."""
    return f"{CONFIG}:{line_of(repo, text)}:{column}"


def edit(repo: Path, old: str, new: str, path: str = CONFIG) -> None:
    text = (repo / path).read_text(encoding="utf-8")
    assert text.count(old) == 1, (old, text)
    write_lf(repo / path, text.replace(old, new))


def ok(result) -> None:
    assert result.code == 0, result.out + result.err


def staged(world, repo: Path, *flags: str):
    world.git(repo, "add", "-A")
    return world.tessr(repo, "check", "--tree", "staged", *flags, "--json")


def judged(world, repo: Path, tree: str, *flags: str):
    return world.tessr(repo, "check", "--tree", tree, *flags, "--json")


def errors(result) -> list[tuple[str, str, str, str]]:
    return [(error["code"], error["location"], error.get("found", ""), error.get("next", ""))
            for error in result.json()["errors"]]


def configured(world, repo: Path, tree: str) -> str | None:
    return stamp_block(world.tessr(repo, "check", "--verbose", "--tree", tree).out).configuration


def ledger_commits(world, repo: Path, before: str) -> list[str]:
    return world.git(repo, "rev-list", f"{before}..{LEDGER_REF}").splitlines()


def prose(world, repo: Path, text: str = PROSE) -> None:
    write_lf(repo / "docs/a.md", text)
    world.commit_all(repo, "docs/a.md")


# -- the creation commit binds every registry by its names ---------------------------------------------------------


def selection(configuration: dict) -> dict:
    """`check --json`'s configuration less its `baseline`, which `check` alone reports (UGD-7.1) and which is null on
    this fixture: the configuration a plan names is the one `check` selects."""
    assert configuration["baseline"] is None, configuration
    return {key: value for key, value in configuration.items() if key != "baseline"}

def test_the_ledgers_creation_binds_a_registry_by_its_names_and_the_prefix_cites_nothing(world):
    repo = named_fixture(world)
    root = world.git(repo, "rev-list", "--max-parents=0", LEDGER_REF)
    assert world.git(repo, "show", f"{root}:op") == "adopt 1\nbind 1 Decisions\nbind 1 DR", "the creation's op lines"
    assert world.git(repo, "log", "-1", "--format=%an <%ae>", root) == "Tessera <tessera@invalid>"
    prose(world, repo)
    expected = [("docs/a.md", 3, "Decisions"), ("docs/a.md", 5, "DR")]
    for term in ("Decisions", "DR", "GLOBAL-1"):
        assert name_citers(world, repo, term, "HEAD") == expected, (term, "the prefix DEC on line 7 cites nothing")
    ok(judged(world, repo, "HEAD"))


def test_the_creation_records_the_blob_of_each_registrys_names_line(world):
    # refs: AC-257, ADR-23.2.6
    repo = named_fixture(world)
    root = world.git(repo, "rev-list", "--max-parents=0", LEDGER_REF)
    row = world.git(repo, "show", f"{root}:entries").splitlines()[0].split("\t")
    write_lf(world.root / "line", 'names = ["Decisions", "DR"]\n')
    assert row == ["1", "active", f"{CONFIG}#dec", world.git(repo, "hash-object", str(world.root / "line"))], row


def test_brief_prints_a_registrys_description_at_its_line(world):
    repo = named_fixture(world)
    line = line_of(repo, 'description = "The decision records."')
    text = world.tessr(repo, "brief", "Decisions")
    ok(text)
    assert "\n== text ==\nThe decision records.\n" in text.out, text.out
    assert f"node: Decisions · global (Names) · {CONFIG}:{line}-{line} · bound" in text.out, text.out
    node = world.tessr(repo, "brief", "Decisions", "--json").json()["node"]
    assert (node["text"], node["path"], node["lines"]) == ("The decision records.", CONFIG, [line, line]), node


def test_list_names_lists_the_registry_first_at_its_names_line_then_the_nine(world):
    repo = named_fixture(world)
    line = line_of(repo, 'names = ["Decisions", "DR"]')
    titles = ["Decisions", *(name for name, _ in ENTRIES)]
    listed = world.tessr(repo, "status", "global")
    ok(listed)
    rows = [row for row in listed.out.splitlines() if row.startswith("GLOBAL-")]
    assert [row.split(" · ")[0] for row in rows] == [f'GLOBAL-{n} "{t}"' for n, t in enumerate(titles, start=1)], rows
    assert rows[0] == f'GLOBAL-1 "Decisions" · bound · {CONFIG}:{line}', rows[0]
    entries = world.tessr(repo, "status", "global", "--json").json()["entries"]
    assert [(entry["address"], entry["title"]) for entry in entries] == [
        (f"GLOBAL-{n}", t) for n, t in enumerate(titles, start=1)], entries
    assert (entries[0]["state"], entries[0]["path"], entries[0]["line"]) == ("bound", CONFIG, line), entries[0]


# -- a registry edited or removed is judged by its own configuration -----------------------------------------------

def written(world, name: str = "repo") -> Path:
    repo = named_fixture(world, name)
    prose(world, repo)
    return repo


def test_a_first_name_changed_with_no_ledger_act_is_refused_naming_its_retirement(world):
    repo = written(world)
    before = ledger_head(world, repo)
    edit(repo, 'names = ["Decisions", "DR"]', 'names = ["Records", "DR"]')
    line = line_of(repo, 'names = ["Records", "DR"]')
    checked = staged(world, repo)
    assert checked.code == 1, checked.out
    assert sorted((code, location, nxt) for code, location, _, nxt in errors(checked)) == [
        ("E-NAME-UNBOUND", CONFIG, RETITLE), ("E-NAME-UNREGISTERED", f"{CONFIG}:{line}:11", RETITLE)], checked.out
    found = {code: f for code, _, f, _ in errors(checked)}
    assert '"Decisions"' in found["E-NAME-UNBOUND"] and "Records" in found["E-NAME-UNREGISTERED"], found
    assert configured(world, repo, "staged") == "configuration: staged (edits dec)"
    assert ledger_head(world, repo) == before, "a check writes no ledger commit"


def test_a_first_name_retired_by_its_successor_is_readdressed_and_lands(world):
    repo = written(world)
    edit(repo, 'names = ["Decisions", "DR"]', 'names = ["Records", "DR"]')
    world.git(repo, "add", "-A")
    ok(world.tessr(repo, "retire", "--now", "--name", "Decisions", "--by", "Records", "--json"))
    ok(judged(world, repo, "main"))
    checked = staged(world, repo)
    assert [(code, location, nxt) for code, location, _, nxt in errors(checked)] == [
        ("E-CITE-NAME-RETIRED", "docs/a.md:3:5", "tessr fix name --plan")], checked.out
    assert '"Records"' in checked.json()["errors"][0]["message"] + errors(checked)[0][2], checked.out
    ok(world.tessr(repo, "fix", "name", "--json"))
    assert (repo / "docs/a.md").read_text(encoding="utf-8").splitlines()[2] == "The Records hold it."
    ok(staged(world, repo))
    world.commit_all(repo, "dec renamed Records")
    ok(judged(world, repo, "HEAD"))


def test_an_alias_added_is_bound_alone_by_adopt_and_the_counter_does_not_move(world):
    repo = written(world)
    edit(repo, 'names = ["Decisions", "DR"]', 'names = ["Decisions", "DR", "DX"]')
    line = line_of(repo, 'names = ["Decisions", "DR", "DX"]')
    checked = staged(world, repo)
    assert (checked.code, [(c, loc) for c, loc, _, _ in errors(checked)]) == (
        1, [("E-NAME-UNREGISTERED", f"{CONFIG}:{line}:30")]), checked.out
    before, granted = ledger_head(world, repo), counter(world, repo)
    ok(world.tessr(repo, "adopt", f"{CONFIG}#DX", "--json"))
    assert len(ledger_commits(world, repo, before)) == 1, "one ledger commit"
    assert ledger_commit(world, repo)[1] == "bind 1 DX\n", ledger_commit(world, repo)
    assert counter(world, repo) == granted, "an alias allocates no number"
    ok(staged(world, repo))
    ok(judged(world, repo, "main"))


def test_a_name_is_located_at_its_line_below_a_title_that_holds_an_escaped_backslash_and_quote(world):
    # refs: AC-259
    repo = named_fixture(world)
    edit(repo, 'title = "Decisions"', r'title = "The \\\"log\\\", kept"')
    edit(repo, 'names = ["Decisions", "DR"]', 'names = ["Decisions", "DR", "DX"]')
    refused = staged(world, repo)
    column = 'names = ["Decisions", "DR", "DX"]'.index("DX") + 1
    assert (refused.code, [error[:2] for error in errors(refused)]) == (
        1, [("E-NAME-UNREGISTERED", at(repo, '"DX"', column))]), refused.out


def test_a_name_is_located_at_its_line_in_an_array_that_writes_a_blank_before_its_commas(world):
    # refs: AC-259
    repo = named_fixture(world)
    written = 'names = ["Decisions" , "DR" , "DX"]'
    edit(repo, 'names = ["Decisions", "DR"]', written)
    refused = staged(world, repo)
    assert (refused.code, [error[:2] for error in errors(refused)]) == (
        1, [("E-NAME-UNREGISTERED", at(repo, written, written.index("DX") + 1))]), refused.out


def test_an_alias_removed_is_unbound_until_retired_then_its_prose_is_refused(world):
    repo = written(world)
    edit(repo, 'names = ["Decisions", "DR"]', 'names = ["Decisions"]')
    checked = staged(world, repo)
    assert (checked.code, [(c, loc) for c, loc, _, _ in errors(checked)]) == (
        1, [("E-NAME-UNBOUND", CONFIG)]), checked.out
    assert '"DR"' in errors(checked)[0][2], checked.out
    assert 'tessr retire --name "DR"' in errors(checked)[0][3], f"the next: names the retirement AC-259 runs: {checked.out}"
    ok(world.tessr(repo, "retire", "--now", "--name", "DR", "--json"))
    ok(judged(world, repo, "main"))
    checked = staged(world, repo)
    assert (checked.code, [(c, loc) for c, loc, _, _ in errors(checked)]) == (
        1, [("E-CITE-NAME-RETIRED", "docs/a.md:5:5")]), checked.out
    edit(repo, "The DR holds it.", "The `DR` holds it.", "docs/a.md")
    ok(staged(world, repo))


def test_a_description_edit_alone_needs_no_ledger_act(world):
    repo = written(world)
    before = ledger_head(world, repo)
    edit(repo, 'description = "The decision records."', 'description = "The records of a decision."')
    ok(staged(world, repo))
    assert configured(world, repo, "staged") == "configuration: staged (edits dec)"
    assert ledger_head(world, repo) == before


def test_a_name_changed_beside_a_citations_exclude_change_is_judged_as_each_alone(world):
    # refs: ADR-8.2
    repo = written(world)
    edit(repo, 'names = ["Decisions", "DR"]', 'names = ["Records", "DR"]')
    write_lf(repo / CONFIG, (repo / CONFIG).read_text(encoding="utf-8") + '\n[citations]\nexclude = ["drafts/**"]\n')
    checked = staged(world, repo)
    assert (checked.code, [(c, loc) for c, loc, _, _ in errors(checked)]) == (
        1, [("E-NAME-UNBOUND", CONFIG), ("E-NAME-UNREGISTERED", at(repo, 'names = ["Records", "DR"]', 11))]), checked.out
    assert loosened(checked.json()) == [("citations.exclude", "+= drafts/**"), ("registries.dec.names", "-= Decisions")]


# -- a registry declared beside a global registry that has a ledger ------------------------------------------------

def declaring_log(world, name: str = "repo") -> Path:
    """The plain names fixture with `docs/a.md` writing "The Journal holds it." on `main`, and a commit staged that
    declares `log` (title "Journal", `names = ["Journal", "JR"]`) and nothing else."""
    repo = names_fixture(world, name)
    prose(world, repo, JOURNAL)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text(encoding="utf-8") + LOG)
    world.git(repo, "add", "-A")
    return repo


def test_a_registry_declared_with_no_ledger_act_is_unregistered_staged_and_allowed_in_the_working_tree(world):
    repo = declaring_log(world)
    checked = staged(world, repo)
    assert (checked.code, [(c, loc, nxt) for c, loc, _, nxt in errors(checked)]) == (1, [
        ("E-NAME-UNREGISTERED", at(repo, 'names = ["Journal", "JR"]', 11),
         f"tessr adopt {CONFIG}#Journal --plan"),
        ("E-NAME-UNREGISTERED", at(repo, 'names = ["Journal", "JR"]', 22), f"tessr adopt {CONFIG}#JR --plan"),
    ]), checked.out
    assert configured(world, repo, "staged") == "configuration: staged (declares log)"
    worktree = judged(world, repo, "worktree")
    assert "E-NAME-UNREGISTERED" not in {code for code, *_ in errors(worktree)}, worktree.out


def test_the_suggested_adopt_of_a_two_word_name_runs_as_written_when_pasted(world):
    """The `next:` of a registry named with two words quotes its operand, so a shell reads it back as one
    argument (`shlex.split` reads it as a POSIX shell does) and the pasted suggestion runs as written."""
    repo = names_fixture(world)
    prose(world, repo, JOURNAL)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text(encoding="utf-8")
             + LOG.replace('names = ["Journal", "JR"]', 'names = ["Field notes", "JR"]'))
    checked = staged(world, repo)
    suggested = [nxt for code, _, found, nxt in errors(checked)
                 if (code, found) == ("E-NAME-UNREGISTERED", 'the unregistered name "Field notes"')]
    assert len(suggested) == 1, checked.out
    words = shlex.split(suggested[0])
    assert words == ["tessr", "adopt", f"{CONFIG}#Field notes", "--plan"], (suggested[0], words)
    before = clone_state(world, repo)
    pasted = world.tessr(repo, *words[1:])
    ok(pasted)
    assert '"Field notes" would make 0 citations' in pasted.out and '"JR" would make 0 citations' in pasted.out, \
        pasted.out
    assert clone_state(world, repo) == before, "the suggested plan writes nothing"


def test_adopt_plan_lists_both_names_with_their_citations_and_writes_nothing(world):
    repo = declaring_log(world)
    before = clone_state(world, repo)
    c12 = world.git(repo, "rev-parse", "main")[:12]
    plan = world.tessr(repo, "adopt", f"{CONFIG}#JR", "--plan")
    ok(plan)
    assert '"Journal" would make 1 citation in 1 file' in plan.out.splitlines(), plan.out
    assert '"JR" would make 0 citations' in plan.out, plan.out
    assert "docs/a.md:3" in plan.out, f"The Journal holds it. is among the citations of Journal: {plan.out}"
    assert (f"configuration: default branch at {c12}, log as the working tree declares it; your working tree's "
            f"{CONFIG} differs, and takes effect once it lands on main") in plan.out.splitlines(), plan.out
    assert clone_state(world, repo) == before, "a plan writes nothing"


def test_mint_and_retire_name_preview_under_the_configuration_check_selects_during_a_declaration(world):
    """UGD-7.1: during a declaration in flight, `mint --plan` and `retire --name --plan` read the working tree under the
    configuration `check --tree worktree` selects, as a release does, never the desired state's: each plan names that
    configuration, and a name the working tree's declaration already holds ("Journal", a name `log` declares) is
    refused as the check of a tree holding it refuses it (the second producer), not previewed as free."""
    repo = declaring_log(world)
    before = clone_state(world, repo)
    selected = selection(judged(world, repo, "worktree").json()["configuration"])
    assert (selected["source"], selected.get("declares")) == ("tree", ["log"]), selected
    for words in (("mint", "global", "Gazette", "--plan"), ("retire", "--name", "Decisions", "--by", "Records", "--plan")):
        plan = world.tessr(repo, *words, "--json")
        ok(plan)
        assert plan.json()["configuration"] == selected, (words, plan.json()["configuration"], selected)
    for words in (("mint", "global", "Journal", "--plan"), ("retire", "--name", "Decisions", "--by", "Journal", "--plan")):
        refused = world.tessr(repo, *words, "--json")
        error = refused.error()
        assert (refused.code, error.get("code")) == (1, "E-NAME-DUPLICATE"), (words, refused.out)
        assert 'a name of registry log' in error["message"], (words, refused.out)
    assert clone_state(world, repo) == before, "a plan and a refusal write nothing"
    write_lf(repo / NAMES, (repo / NAMES).read_text(encoding="utf-8") + "| Journal | | A row of its own. |\n")
    checked = judged(world, repo, "worktree")
    assert "E-NAME-DUPLICATE" in [code for code, *_ in errors(checked)], \
        f"a row declaring Journal beside the declaration is the verdict the mint plan refuses: {checked.out}"


ROWS = "| Gazette | | A row of its own. |\n| Journal | | A row of its own. |\n"
"""The two rows AC-259 adds by hand to `docs/names.md` beside the declaration of `log`: "Journal" is `log`'s first
name."""


def test_every_name_act_reads_the_working_tree_under_the_configuration_check_selects_during_a_declaration(world):
    """AC-259, UGD-7.1: during a declaration in flight, with the rows "Gazette" and "Journal" written by hand, `mint`,
    `retire --name` and `adopt <file>#<name>` read the working tree under the configuration `check --tree worktree`
    selects, never the desired state's: each plan prints that configuration and carries the one check selects (the
    second producer), and "Journal" is refused by each as a name of registry `log`, the verdict `check --tree
    worktree` gives the row; nothing writes a ledger commit or a file."""
    repo = declaring_log(world)
    selected = selection(judged(world, repo, "worktree").json()["configuration"])
    assert (selected["source"], selected.get("declares")) == ("tree", ["log"]), selected
    write_lf(repo / NAMES, (repo / NAMES).read_text(encoding="utf-8") + ROWS)
    before = clone_state(world, repo)
    for words in (("mint", "global", "Almanac", "--plan"), ("retire", "--name", "Decisions", "--by", "Records", "--plan"),
                  ("adopt", f"{NAMES}#Gazette", "--plan")):
        printed = world.tessr(repo, *words)
        ok(printed)
        assert "configuration: worktree (declares log)" in printed.out.splitlines(), (words, printed.out)
        plan = world.tessr(repo, *words, "--json")
        ok(plan)
        assert plan.json()["configuration"] == selected, (words, plan.json()["configuration"], selected)
    for words in (("mint", "global", "Journal", "--plan"), ("retire", "--name", "Decisions", "--by", "Journal", "--plan"),
                  ("adopt", f"{NAMES}#Journal", "--plan"), ("adopt", f"{NAMES}#Journal")):
        refused = world.tessr(repo, *words, "--json")
        error = refused.error()
        assert (refused.code, error.get("code")) == (1, "E-NAME-DUPLICATE"), (words, refused.out)
        assert 'the name "Journal" collides with "Journal", a name of registry log, at ' in error["message"], \
            (words, refused.out)
    assert clone_state(world, repo) == before, "a plan and a refusal write nothing"
    checked = judged(world, repo, "worktree")
    assert (checked.code, [(code, location) for code, location, *_ in errors(checked)]) == (
        1, [("E-NAME-DUPLICATE", f"{NAMES}:{line_of(repo, '| Journal |', NAMES)}:3")]), checked.out


@pytest.mark.parametrize("printed", [False, True], ids=["json", "text"])
def test_retire_of_a_global_entry_previews_its_names_under_the_configuration_check_selects(world, printed):
    """AC-259, UGD-7.1: during a declaration in flight, `retire <global id>` without `--release` previews its active
    names in the working tree under the configuration `check --tree worktree` selects, never the desired state's: where
    the declared registry's name "Ledger book" holds the retired name "Ledger", the longer name takes the prose, so
    "Ledger" cites only its own line there, as `brief "Ledger" --tree worktree` lists (the second producer), in its
    answer and in what it prints, and the ledger commit's message records that count."""
    repo = names_fixture(world)
    prose(world, repo, "# A\n\nThe Ledger book holds it.\n\nThe Ledger holds it.\n")
    write_lf(repo / CONFIG, (repo / CONFIG).read_text(encoding="utf-8")
             + LOG.replace('names = ["Journal", "JR"]', 'names = ["Ledger book", "JR"]'))
    world.git(repo, "add", "-A")
    selected = selection(judged(world, repo, "worktree").json()["configuration"])
    assert (selected["source"], selected.get("declares")) == ("tree", ["log"]), selected
    cited = name_citers(world, repo, "Ledger", "worktree")
    assert cited == [("docs/a.md", 5, "Ledger")], cited
    retired = world.tessr(repo, "retire", "--now", "GLOBAL-2", "--force", "--reason", "folded into the journal",
                          *(() if printed else ("--json",)))
    ok(retired)
    if printed:
        lines = retired.out.splitlines()
        shown = lines.index('"Ledger" makes 1 citation in 1 file')
        assert [line.split(": ", 1)[0].strip() for line in lines[shown + 1:] if line.startswith("  ")] == [
            f"{path}:{line}:5" for path, line, _ in cited], retired.out
    else:
        (preview,) = retired.json()["names"]
        assert (preview["name"], [(line["path"], line["line"]) for line in preview["lines"]]) == (
            "Ledger", [(path, line) for path, line, _ in cited]), (preview, cited)
    message = ledger_commit(world, repo)[2]
    assert 'retire "Ledger": 1 citation in 1 file at ' in message, message


def adopted_log(world, name: str = "repo") -> Path:
    repo = declaring_log(world, name)
    ok(world.tessr(repo, "adopt", f"{CONFIG}#JR", "--json"))
    return repo


def test_adopt_binds_a_declared_registry_in_one_signed_commit_and_refuses_a_second_time(world):
    repo = declaring_log(world)
    before, granted = ledger_head(world, repo), counter(world, repo)
    ok(world.tessr(repo, "adopt", f"{CONFIG}#JR", "--json"))
    assert len(ledger_commits(world, repo, before)) == 1, "one ledger commit"
    author, ops, message = ledger_commit(world, repo)
    signer = world.git(repo, "var", "GIT_AUTHOR_IDENT").rsplit(" ", 2)[0]
    n = granted + 1
    assert (author, ops) == (signer, f"adopt {n}\nbind {n} Journal\nbind {n} JR\n"), (author, ops)
    head_commit = world.git(repo, "rev-parse", "HEAD")
    assert re.search(rf'\nbind "Journal" to GLOBAL-{n}: 1 citation in 1 file at worktree at {head_commit}, 1 path '
                     r'differs \(digest [0-9a-f]{12}\)\n', message), message
    head = ledger_head(world, repo)
    again = world.tessr(repo, "adopt", f"{CONFIG}#JR", "--json")
    assert (again.code, again.error()["code"]) == (1, "E-ADOPT-KNOWN"), again.out
    assert ledger_head(world, repo) == head, "a refused adopt writes no ledger commit"
    for flags in ((), ("--changed",)):
        ok(staged(world, repo, *flags))
    ok(judged(world, repo, "main"))
    pending = world.tessr(repo, "resolve", LOG_ID, "--tree", "main", "--json")
    assert (pending.code, pending.error()["code"]) == (1, "E-RESOLVE-PENDING"), pending.out
    assert pending.error()["next"] == "merge the branch that declares its row first", \
        f"main never declared the entry's names, so its next: is no merge of main: {pending.out}"


def test_a_declared_registry_landed_is_cited_by_its_name_and_converges_binding_no_name(world):
    repo = adopted_log(world)
    world.commit_all(repo, "log declared")
    ok(judged(world, repo, "HEAD"))
    assert name_citers(world, repo, LOG_ID, "HEAD") == [("docs/a.md", 3, "Journal")]
    head = ledger_head(world, repo)
    converged = world.tessr(repo, "setup", "converge", "--new-ledger", "log", "--json")
    ok(converged)
    assert ("init-ledger", "log") in [(a["action"], a["registry"]) for a in converged.json()["actions"]], converged.out
    assert ledger_head(world, repo) == head, "convergence binds no name"


def test_a_registry_removed_with_no_ledger_act_is_refused_then_retired_and_withdrawn(world):
    repo = adopted_log(world)
    world.commit_all(repo, "log declared")
    ok(world.tessr(repo, "setup", "converge", "--new-ledger", "log", "--json"))
    ok(world.tessr(repo, "mint", "log", "First", "--json"))
    world.commit_all(repo, "LOG-1")
    text = (repo / CONFIG).read_text(encoding="utf-8")
    write_lf(repo / CONFIG, text.replace(LOG, ""))
    checked = staged(world, repo)
    retire = f"tessr retire {LOG_ID}"
    assert checked.code == 1, checked.out
    found = errors(checked)
    assert sorted((c, loc) for c, loc, _, _ in found) == sorted([
        ("E-CONVERGE-REMOVED", CONFIG), ("E-ENTRY-UNBOUND", CONFIG), ("E-NAME-UNBOUND", CONFIG),
        ("E-NAME-UNBOUND", CONFIG)]), checked.out
    removed = next(item for item in found if item[0] == "E-CONVERGE-REMOVED")
    assert "LOG-1" in removed[2] + checked.json()["errors"][found.index(removed)]["message"], removed
    unbound = [item for item in found if item[0] != "E-CONVERGE-REMOVED"]
    assert all(retire not in nxt and nxt == f"restore its registry in {CONFIG}" for *_, nxt in unbound), \
        f"main declares the registry: no next: but E-CONVERGE-REMOVED's retires it (ADR-5.2)\n{unbound}"
    assert sorted(f for code, _, f, _ in unbound if code == "E-NAME-UNBOUND") == [
        'no registry declares "JR"', 'no registry declares "Journal"'], unbound
    entry = next(index for index, item in enumerate(found) if item[0] == "E-ENTRY-UNBOUND")
    assert LOG_ID in checked.json()["errors"][entry]["message"], checked.out
    assert configured(world, repo, "staged") == "configuration: staged (removes log)"
    for address in ("LOG-1", LOG_ID):
        ok(world.tessr(repo, "retire", "--now", address, "--force", "--json"))
    ok(judged(world, repo, "main"))
    checked = staged(world, repo)
    assert (checked.code, [(c, loc) for c, loc, _, _ in errors(checked)]) == (
        1, [("E-CITE-NAME-RETIRED", "docs/a.md:3:5")]), checked.out
    write_lf(repo / "docs/a.md", "# A\n")
    ok(staged(world, repo))
    world.commit_all(repo, "log removed")
    ok(world.tessr(repo, "setup", "converge", "--json"))
    status = world.tessr(repo, "status", "--json")
    assert [(item["registry"], item["status"]) for item in status.json()["undeclared"]] == [("log", "undeclared")], \
        status.out


def test_a_declaration_and_a_first_name_change_compose_and_adopt_binds_each_part_alone(world):
    repo = declaring_log(world)
    edit(repo, 'names = ["Decisions"]', 'names = ["Records"]')
    world.git(repo, "add", "-A")
    assert configured(world, repo, "staged") == "configuration: staged (declares log; edits dec)"
    c12 = world.git(repo, "rev-parse", "main")[:12]
    plan = world.tessr(repo, "adopt", f"{CONFIG}#Journal", "--plan")
    ok(plan)
    assert (f"configuration: default branch at {c12}, log, dec as the working tree declares it; your working tree's "
            f"{CONFIG} differs, and takes effect once it lands on main") in plan.out.splitlines(), plan.out
    granted = counter(world, repo)
    ok(world.tessr(repo, "adopt", f"{CONFIG}#Journal", "--json"))
    n = granted + 1
    assert ledger_commit(world, repo)[1] == f"adopt {n}\nbind {n} Journal\nbind {n} JR\n", ledger_commit(world, repo)
    checked = staged(world, repo)
    assert (checked.code, sorted((c, loc, nxt) for c, loc, _, nxt in errors(checked))) == (1, [
        ("E-ENTRY-UNBOUND", CONFIG, RETITLE), ("E-NAME-UNBOUND", CONFIG, RETITLE),
        ("E-NAME-UNREGISTERED", at(repo, 'names = ["Records"]', 11), RETITLE)]), checked.out
    before, granted = ledger_head(world, repo), counter(world, repo)
    ok(world.tessr(repo, "adopt", f"{CONFIG}#Records", "--json"))
    assert len(ledger_commits(world, repo, before)) == 1 and ledger_commit(world, repo)[1] == "bind 1 Records\n", \
        ledger_commit(world, repo)
    assert counter(world, repo) == granted, "a kept registry's new first name allocates no number"
    assert name_bindings(world, repo)["Records"] == (1, "active")
    checked = staged(world, repo)
    assert (checked.code, [(c, loc) for c, loc, _, _ in errors(checked)]) == (1, [("E-NAME-UNBOUND", CONFIG)]), \
        checked.out
    assert '"Decisions"' in errors(checked)[0][2], checked.out
    ok(world.tessr(repo, "retire", "--now", "--name", "Decisions", "--by", "Records", "--json"))
    ok(staged(world, repo))


def test_adr23_2_6_a_kept_key_whose_title_is_no_name_binds_a_new_first_name_to_its_entry(world):
    """ADR-23.2.6: a name no row binds is bound to the Entry the Desired state's declaration of the same key is bound
    to. `dec`, retitled "Decision records" on the default branch, is bound to `NAMES-1` by its one name "Decisions"
    alone, its title bound to nothing; renamed "Records" in the working tree, the adoption binds "Records" to `NAMES-1`
    and grants no number."""
    repo = names_fixture(world)
    edit(repo, 'title = "Decisions"', 'title = "Decision records"')
    world.commit_all(repo, "Retitle dec")
    edit(repo, 'names = ["Decisions"]', 'names = ["Records"]')
    world.git(repo, "add", "-A")
    before, granted = ledger_head(world, repo), counter(world, repo)
    ok(world.tessr(repo, "adopt", f"{CONFIG}#Records", "--json"))
    assert len(ledger_commits(world, repo, before)) == 1 and ledger_commit(world, repo)[1] == "bind 1 Records\n", \
        ledger_commit(world, repo)
    assert counter(world, repo) == granted, "a kept registry's new first name allocates no number"
    assert name_bindings(world, repo)["Records"] == (1, "active")


def journal_registry(key: str, prefix: str) -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "Journal"\nnames = ["Journal"]\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n')


def test_two_clones_declaring_one_name_the_second_is_refused_and_the_merge_is_a_duplicate(world):
    """Two clones of one remote holding the fixture's configuration, its declaring table empty: clone `a` declares
    `log` named "Journal" and adopts it, its ledger pushed; clone `b`, which has not fetched since it was cloned,
    declares `diary` named "Journal" and adopts it."""
    remote = world.bare()
    seed = world.repo("seed")
    names_configuration(world, seed, remote="origin")
    (seed / "docs").mkdir()
    write_lf(seed / NAMES, NAMES_HEADER)
    world.commit_all(seed, "the names fixture's configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    for clone in (a, b):
        ok(world.tessr(clone, "setup", "converge", "--json"))
    for clone, key, prefix in ((a, "log", "LOG"), (b, "diary", "DIA")):
        write_lf(clone / CONFIG, (clone / CONFIG).read_text(encoding="utf-8") + journal_registry(key, prefix))
        world.git(clone, "add", "-A")
    ok(world.tessr(a, "adopt", f"{CONFIG}#Journal", "--json"))
    granted = world.ledger_file(remote, LEDGER_REF, "counter")
    assert granted == "2\n", granted
    second = world.tessr(b, "adopt", f"{CONFIG}#Journal", "--json")
    error = second.error()
    assert (second.code, error["code"]) == (1, "E-NAME-TAKEN"), second.out
    assert ("bound to GLOBAL-2 (active), which the default branch does not declare; no number was allocated"
            in error["message"]), error
    assert error["next"] == ("declare another name; for the same meaning, drop this declaration and cite GLOBAL-2 "
                             "once the default branch declares it"), error
    assert world.ledger_file(remote, LEDGER_REF, "counter") == granted, "the second allocated no number"
    write_lf(b / "docs/a.md", JOURNAL)
    ok(staged(world, b))
    assert name_citers(world, b, "GLOBAL-2", "staged") == [("docs/a.md", 3, "Journal")], "\"Journal\" is the first's"
    world.commit_all(a, "log")
    world.git(a, "push", "-q", "origin", "main")
    world.commit_all(b, "diary")
    world.git(b, "fetch", "-q", "origin", "main")
    world.git(b, "merge", "-q", "--no-commit", "origin/main", check=False)
    write_lf(b / CONFIG, (b / CONFIG).read_text(encoding="utf-8").split("<<<<<<<")[0]
             + journal_registry("diary", "DIA") + journal_registry("log", "LOG"))
    checked = staged(world, b)
    assert (checked.code, [c for c, *_ in errors(checked)]) == (1, ["E-NAME-DUPLICATE"]), checked.out
    assert '"Journal"' in errors(checked)[0][2] + checked.json()["errors"][0]["message"], checked.out


# -- the global registry declared in a project that has registries -------------------------------------------------

TWO = """\
schema = 15

[project]
name = "two"

[registries.b]
prefix = "BB"
title = "Beta"
names = ["Beta"]
counter_start = 1

[registries.b.storage]
kind = "directory"
path = "docs/b"

[registries.a]
prefix = "AA"
title = "Alpha"
names = ["Alpha", "AL"]
counter_start = 1

[registries.a.storage]
kind = "directory"
path = "docs/a"

[registries.c]
prefix = "CC"
title = "Gamma"
counter_start = 1

[registries.c.storage]
kind = "directory"
path = "docs/c"
"""
DEFAULT_GLOBAL = """
[global]
files = ["docs/names.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
GLOBAL = "refs/tessera/alloc/global"


def declaring_global(world) -> Path:
    """A repository whose `main` declares `b`, `a` and `c` (no `names`) and no global registry, converged, `docs/a.md`
    writing `Alpha and Beta run.`; a commit staged adds `[global]` with its defaults and `docs/names.md` its header
    alone."""
    repo = world.repo("repo")
    world.write_config(repo, TWO, remote="")
    (repo / "docs").mkdir()
    write_lf(repo / "docs/a.md", "# A\n\nAlpha and Beta run.\n")
    world.commit_all(repo, "a and b")
    ok(world.tessr(repo, "setup", "converge", "--json"))
    world.write_config(repo, TWO + DEFAULT_GLOBAL, remote="")
    write_lf(repo / NAMES, NAMES_HEADER)
    world.git(repo, "add", "-A")
    return repo


def test_a_global_registry_declared_beside_registries_projects_their_creation(world):
    repo = declaring_global(world)
    checked = staged(world, repo)
    ok(checked)
    projected = checked.json()["projected"]["global"]
    assert (projected["counter"], projected["adopted"]) == (2, ["GLOBAL-1", "GLOBAL-2"]), projected
    assert name_citers(world, repo, "Alpha", "staged") == [("docs/a.md", 3, "Alpha")]
    before = clone_state(world, repo)
    plan = world.tessr(repo, "adopt", CONFIG, "--plan")
    ok(plan)
    assert [line for line in plan.out.splitlines() if not line.startswith(("  ", "configuration: ", "coordinate: "))] \
        == ["would bind the registry a to GLOBAL-1 (at ledger creation)", '"Alpha" would make 1 citation in 1 file',
            '"AL" would make 0 citations in 0 files', "would bind the registry b to GLOBAL-2 (at ledger creation)",
            '"Beta" would make 1 citation in 1 file',
            'c: "Gamma" is a display string, no name; list it in names to declare it'], plan.out
    refused = world.tessr(repo, "adopt", CONFIG, "--json")
    assert (refused.code, refused.error().get("code")) == (1, "E-MINT-REGISTRY"), refused.out
    assert world.git(repo, "for-each-ref", GLOBAL) == "" and clone_state(world, repo)[2:] == before[2:], \
        "neither the plan nor the refusal writes"
    write_lf(repo / NAMES, NAMES_HEADER + "| Ledger |  |  |\n")
    checked = staged(world, repo)
    ok(checked)
    assert checked.json()["projected"]["global"]["adopted"] == ["GLOBAL-1", "GLOBAL-2", "GLOBAL-3"], \
        f"the creation binds the declaring row after the registries: {checked.out}"


def test_a_name_the_name_grammar_refuses_fails_the_projection(world):
    repo = declaring_global(world)
    edit(repo, 'names = ["Beta"]', 'names = ["Beta (old)"]')
    checked = staged(world, repo)
    found = errors(checked)
    assert (checked.code, [code for code, *_ in found]) == (2, ["E-CHECK-LEDGER"]), checked.out
    line = line_of(repo, 'names = ["Beta (old)"]')
    assert found[0][2].startswith(f"E-NAME-SHAPE at {CONFIG}:{line}:11"), found


def test_a_name_two_registries_list_fails_the_projection_and_creates_no_ledger(world):
    # refs: AC-257
    """AC-257's title: a name is never granted twice, by the Ledger's creation either."""
    repo = declaring_global(world)
    edit(repo, 'names = ["Beta"]', 'names = ["Alpha"]')
    checked = staged(world, repo)
    found = errors(checked)
    assert (checked.code, [code for code, *_ in found]) == (2, ["E-CHECK-LEDGER"]), checked.out
    line = line_of(repo, 'names = ["Alpha"]')
    assert found[0][2].startswith(f"E-NAME-DUPLICATE at {CONFIG}:{line}:11"), found
    world.commit_all(repo, "one name, two registries")
    refused = world.tessr(repo, "setup", "converge", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-NAME-DUPLICATE"), refused.out
    assert world.git(repo, "for-each-ref", GLOBAL) == ""


def test_the_landed_global_registry_converges_to_its_projected_creation(world):
    repo = declaring_global(world)
    landed = world.commit_all(repo, "the global registry")
    checked = judged(world, repo, "HEAD")
    ok(checked)
    projected = checked.json()["projected"]["global"]["commit"]
    ok(world.tessr(repo, "setup", "converge", "--json"))
    assert world.git(repo, "rev-parse", GLOBAL) == projected, "convergence writes the projected commit"
    assert world.git(repo, "rev-list", GLOBAL).splitlines() == [projected], "the global ledger's first commit"
    assert world.git(repo, "log", "-1", "--format=%an <%ae>", GLOBAL) == "Tessera <tessera@invalid>"
    assert world.ledger_file(repo, GLOBAL, "op") == "adopt 1 2\nbind 1 Alpha\nbind 1 AL\nbind 2 Beta\n"
    message = world.git(repo, "log", "-1", "--format=%B", GLOBAL)
    assert f'bind "Alpha" to GLOBAL-1: 1 citation in 1 file at {landed}' in message, message
    ok(judged(world, repo, "HEAD"))
    kind = world.tessr(repo, "status", "global", "--json").json()["kind"]
    assert (kind["prefix"], kind["title"]) == ("GLOBAL", "Names"), kind
    names = world.tessr(repo, "brief", "Names", "--json")
    assert (names.code, names.error()["code"]) == (1, "E-BRIEF-TERM"), "the title Names is no name"
    write_lf(repo / "docs/a.md", "# A\n\nAlpha and Beta run.\n\nGamma runs.\n")
    world.commit_all(repo, "Gamma written")
    ok(judged(world, repo, "HEAD"))
    gamma = world.tessr(repo, "brief", "Gamma", "--json")
    assert (gamma.code, gamma.error()["code"]) == (1, "E-BRIEF-TERM"), "c lists no names: Gamma is no Citation"


def test_init_writes_no_global_table(world):
    repo = world.repo("fresh")
    ok(world.tessr(repo, "init", "--defaults", "--json"))
    assert "[global" not in (repo / CONFIG).read_text(encoding="utf-8")

