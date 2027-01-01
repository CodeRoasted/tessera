"""AC-438: the Global registry's first Ledger commit binds, after the registries' names, every row its declaring files
hold at the declaring commit, in `files` then row order; a row the tree refuses keeps its own finding and is not bound;
a row added once the Ledger exists, or in a declaring file added to `files` later, is bound by an act alone
(ADR-23.2.6, RUL-178.1)."""

from __future__ import annotations

from pathlib import Path

from support.check import offline
from support.world import write_lf

LEXICON = "docs/lexicon.md"
WORDS = "docs/words.md"
GLOSSARY = "docs/glossary.md"
HEADER = "| Name | Aliases | Meaning |\n|---|---|---|\n"
LEXICON_ROWS = ("| Ledger | Ledgers | the record |\n| Desired state |  | the configuration |\n"
                "| Floor |  | the lowest number |\n| Ledger |  | a duplicate |\n")
"""The lexicon's rows in order: `Ledger` with its alias `Ledgers`, `Desired state`, `Floor`, then `Ledger` again, the
duplicate, at line 6."""
DOCUMENTS = {
    "docs/adr/0001-a.md": "# A\n\nThe Ledger holds the Desired state; Ledgers are many.\n",
    "docs/adr/0002-b.md": "# B\n\nThe Floor of the Ledger, and the Engine.\n",
    LEXICON: HEADER + LEXICON_ROWS,
    WORDS: HEADER + "| Engine |  | what runs |\n",
}
GLOBAL = f"""
[global]
key = "lexicon"
prefix = "WORD"
title = "Lexicon"
files = ["{LEXICON}", "{WORDS}"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
ADR_TITLE = 'title = "Architecture decision records"\n'
CREATION = [("Decisions", "WORD-1", 0), ("Ledger", "WORD-2", 2), ("Ledgers", "WORD-2", 1),
            ("Desired state", "WORD-3", 1), ("Floor", "WORD-4", 1), ("Engine", "WORD-5", 1)]
"""What the creation binds, in its op lines' order, each name with its id and its count of citations, each in as many
files: the registry's name first, then the rows; `Ledger` cited in both records, the duplicate row's name cell
declaring and citing nothing."""
DUPLICATE = [("E-NAME-DUPLICATE", f"{LEXICON}:6:3")]
LEDGER = "refs/tessera/alloc/lexicon"


def adopter(world, name: str = "adopter") -> tuple[Path, Path]:
    """A clone of a remote whose `main` holds the two records and the two declaring files and no `.tessera/`, its
    HEAD recorded; the clone and the remote."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel, text in DOCUMENTS.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, name), remote


def declaring(world) -> tuple[Path, Path]:
    """AC-438's fixture: a clone whose default branch declares `adr`, drafted by `tessr init --defaults` and given the
    name `Decisions`, converged, and no Global registry; then the `[global]` table and its `rows` table over the two
    declaring files appended to its working tree's configuration, nothing else changed. The clone and the remote."""
    repo, remote = adopter(world)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, result.out + result.err
    config = repo / ".tessera/registries.toml"
    text = config.read_text("utf-8")
    assert text.count(ADR_TITLE) == 1, text
    write_lf(config, text.replace(ADR_TITLE, ADR_TITLE + 'names = ["Decisions"]\n'))
    pushed(world, repo, "Declare Tessera registries")
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    write_lf(config, config.read_text("utf-8") + GLOBAL)
    return repo, remote


def pushed(world, repo: Path, message: str) -> str:
    sha = world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "main")
    return sha


def declared_past_the_hook(world, repo: Path) -> str:
    """The declaring commit landed past the commit hook, which refuses it as the full check does: the duplicate row is a
    finding it brings (AC-74)."""
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "Declare the global registry")
    world.git(repo, "push", "-q", "origin", "main")
    return world.git(repo, "rev-parse", "HEAD")


def located(result) -> list[tuple[str, str]]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {result.out}{result.err}"
    return [(error["code"], error["location"]) for error in payload["errors"]]


def counted(count: int) -> str:
    """A name's counts as a plan and the creation's message write them, its citations in as many files."""
    return f"{count} citation{'' if count == 1 else 's'} in {count} file{'' if count == 1 else 's'}"


def creation(answer: dict) -> list[tuple[str, str, int]]:
    return [(item["name"], item["id"], item["citations"]) for item in answer["names"]]


def test_ac438_the_registries_plan_lists_every_name_the_creation_binds_and_writes_nothing(world):
    repo, remote = declaring(world)
    before = (world.git(repo, "status", "--porcelain"), world.git(repo, "for-each-ref"), world.remote_refs(remote))
    plan = world.tessr(repo, "adopt", ".tessera/registries.toml", "--plan")
    assert plan.code == 0, plan.out + plan.err
    listed = [line for line in plan.out.splitlines() if line.startswith(("would bind", '"'))]
    assert listed == ["would bind the registry adr to WORD-1 (at ledger creation)", f'"Decisions" would make {counted(0)}',
                      f"would bind the row {LEXICON}:3 to WORD-2 (at ledger creation)",
                      f'"Ledger" would make {counted(2)}', f'"Ledgers" would make {counted(1)}',
                      f"would bind the row {LEXICON}:4 to WORD-3 (at ledger creation)",
                      f'"Desired state" would make {counted(1)}',
                      f"would bind the row {LEXICON}:5 to WORD-4 (at ledger creation)", f'"Floor" would make {counted(1)}',
                      f"would bind the row {WORDS}:3 to WORD-5 (at ledger creation)",
                      f'"Engine" would make {counted(1)}'], plan.out
    assert (world.git(repo, "status", "--porcelain"), world.git(repo, "for-each-ref"),
            world.remote_refs(remote)) == before, "a plan writes nothing"


def test_ac438_init_plan_lists_every_name_the_creation_binds_and_writes_nothing(world):
    repo, remote = declaring(world)
    before = (world.git(repo, "status", "--porcelain"), world.git(repo, "for-each-ref"), world.remote_refs(remote))
    plan = world.tessr(repo, "init", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    answer = plan.json()["creation"]
    assert (answer["registry"], creation(answer)) == ("lexicon", CREATION), plan.out
    assert (world.git(repo, "status", "--porcelain"), world.git(repo, "for-each-ref"),
            world.remote_refs(remote)) == before, "a plan writes nothing"
    text = world.tessr(repo, "init", "--plan")
    shown = text.out.splitlines()
    once = next(at for at, line in enumerate(shown) if line.startswith("once .tessera/registries.toml lands on "))
    assert shown[once:-1] == [shown[once], *(f'  would bind "{name}" to {entry}: {counted(count)}'
                                             for name, entry, count in CREATION)] \
        and shown[once].endswith(", tessr init would create ledger lexicon"), text.out


def test_ac438_the_creation_binds_the_declaring_rows_in_file_then_row_order_and_two_clones_build_one_object(world):
    repo, remote = declaring(world)
    declared = declared_past_the_hook(world, repo)
    other = world.clone(remote, "other")
    planned = {}
    for clone in (repo, other):
        plan = world.tessr(clone, "setup", "converge", "--plan", "--json")
        assert plan.code == 0, plan.out + plan.err
        action, = [action for action in plan.json()["actions"] if action.get("registry") == "lexicon"
                   and action["action"] == "init-ledger"]
        assert creation(action) == CREATION, plan.out
        planned[clone.name] = action["commit"]
    assert planned["adopter"] == planned["other"], f"two clones build the same object: {planned}"
    text = world.tessr(repo, "setup", "converge", "--plan")
    assert '  would bind "Desired state" to WORD-3: 1 citation in 1 file' in text.out.splitlines(), text.out
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    head = world.remote_refs(remote)[LEDGER]
    assert head == planned["adopter"], "convergence writes the object the plan built"
    assert world.git(remote, "log", "-1", "--format=%an <%ae>", head) == "Tessera <tessera@invalid>"
    assert world.git(remote, "show", f"{head}:op").splitlines() == [
        "adopt 1 2 3 4 5", "bind 1 Decisions", "bind 2 Ledger", "bind 2 Ledgers", "bind 3 Desired state",
        "bind 4 Floor", "bind 5 Engine"]
    message = world.git(remote, "log", "-1", "--format=%B", head).splitlines()
    assert message[2:] == [f'bind "{name}" to {entry}: {counted(count)} at {declared}'
                           for name, entry, count in CREATION], message


def test_ac438_a_refused_row_keeps_its_finding_and_a_row_added_later_waits_for_an_act(world):
    repo, _ = declaring(world)
    declared_past_the_hook(world, repo)
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "Merge registry rows by union")
    world.git(repo, "push", "-q", "origin", "main")
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked)) == (1, DUPLICATE), f"the duplicate row alone: {checked.out}"
    write_lf(repo / LEXICON, HEADER + LEXICON_ROWS.replace("| Ledger |  | a duplicate |\n", ""))
    pushed(world, repo, "the duplicate row removed")
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked)) == (0, []), checked.out
    write_lf(repo / LEXICON, (repo / LEXICON).read_text("utf-8") + "| Valve |  | a gate |\n")
    world.git(repo, "add", LEXICON)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, [("E-NAME-UNREGISTERED", f"{LEXICON}:6:3")]), \
        f"a row added once the ledger exists waits for an act: {staged.out}"
    adopted = world.tessr(repo, "adopt", f"{LEXICON}#Valve", "--json")
    assert (adopted.code, [item["id"] for item in adopted.json()["names"]]) == (0, ["WORD-6"]), adopted.out
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (0, []), staged.out
    pushed(world, repo, "Valve")
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace(f'files = ["{LEXICON}", "{WORDS}"]',
                                                       f'files = ["{LEXICON}", "{WORDS}", "{GLOSSARY}"]'))
    write_lf(repo / GLOSSARY, HEADER + "| Gate |  | a valve |\n")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "a third declaring file")
    world.git(repo, "push", "-q", "origin", "main")
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked)) == (1, [("E-NAME-UNREGISTERED", f"{GLOSSARY}:3:3")]), \
        f"only the creation binds rows: {checked.out}"
    adopted = world.tessr(repo, "adopt", f"{GLOSSARY}#Gate", "--json")
    assert (adopted.code, [item["id"] for item in adopted.json()["names"]]) == (0, ["WORD-7"]), adopted.out


def test_ac438_the_row_of_a_declaring_file_that_a_change_adds_is_bound_by_the_act_its_refusal_names(world):
    # refs: AC-438, ADR-26.2.24
    """The hook refuses the commit that adds the file with its row, so the act its `next:` names must run before it."""
    repo, _ = declaring(world)
    declared_past_the_hook(world, repo)
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    write_lf(repo / LEXICON, HEADER + LEXICON_ROWS.replace("| Ledger |  | a duplicate |\n", ""))
    pushed(world, repo, "the duplicate row removed")
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace(f'files = ["{LEXICON}", "{WORDS}"]',
                                                       f'files = ["{LEXICON}", "{WORDS}", "{GLOSSARY}"]'))
    write_lf(repo / GLOSSARY, HEADER + "| Gate |  | a valve |\n")
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    [error] = staged.json()["errors"]
    assert (error["code"], error["location"], error["next"]) == (
        "E-NAME-UNREGISTERED", f"{GLOSSARY}:3:3", f"tessr adopt {GLOSSARY}#Gate --plan"), staged.out
    planned = world.tessr(repo, *error["next"].split()[1:])
    assert planned.code == 0, f"the act that the refusal names is refused: {planned.out}{planned.err}"


def test_ac438_the_declaring_commit_resolves_its_rows_and_refuses_the_duplicate_alone(world):
    """The declaring commit staged on a default branch whose `adr` has landed and converged: judged by its own
    configuration, against the creation it will make (ADR-8.2, ADR-23.2.6)."""
    repo, _ = adopter(world)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, result.out + result.err
    pushed(world, repo, "Declare Tessera registries")
    initialised = world.tessr(repo, "init")
    assert initialised.code == 0, initialised.out + initialised.err
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + GLOBAL)
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, DUPLICATE), staged.out
    plan = world.tessr(repo, "adopt", WORDS, "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert plan.out.splitlines()[:2] == [f"would bind the row {WORDS}:3 to WORD-4 (at ledger creation)",
                                         '"Engine" would make 1 citation in 1 file'], plan.out
    plan = world.tessr(repo, "adopt", LEXICON, "--plan", "--json")
    assert [(item["row"], item["id"]) for item in plan.json()["names"]] == [(3, "WORD-1"), (4, "WORD-2"), (5, "WORD-3")], \
        f"the duplicate row is no row the creation binds: {plan.out}"
    applied = world.tessr(repo, "adopt", WORDS, "--json")
    assert applied.code == 1 and applied.json()["error"]["code"] == "E-MINT-REGISTRY", applied.out + applied.err


def test_ac438_a_row_holding_a_refused_name_is_not_bound_and_its_other_names_are_not_unregistered(world):
    """A row whose alias breaks the grammar is refused `E-NAME-SHAPE` at that alias alone: the creation does not bind
    the row, and its primary name is no `E-NAME-UNREGISTERED`, the row's finding being its own (ADR-23.2.6)."""
    repo, _ = adopter(world)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, result.out + result.err
    pushed(world, repo, "Declare Tessera registries")
    initialised = world.tessr(repo, "init")
    assert initialised.code == 0, initialised.out + initialised.err
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + GLOBAL)
    write_lf(repo / WORDS, HEADER + "| Engine |  | what runs |\n| Valve | V@lve | a gate |\n")
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, sorted([*DUPLICATE, ("E-NAME-SHAPE", f"{WORDS}:4:11")])), staged.out
    plan = world.tessr(repo, "adopt", f"{WORDS}#Engine", "--plan", "--json")
    assert [(item["row"], item["id"], item.get("at")) for item in plan.json()["names"]] == [(3, "WORD-4", "creation")], \
        f"the creation binds Engine and not the refused row: {plan.out}"


def window_clones(world) -> tuple[Path, Path, Path]:
    """The window before the creation (ADR-23.2.6): a remote whose default branch declares `adr`, converged, then
    lands the `[global]` declaration over the lexicon, its duplicate row removed, and the two declaring files; a second
    clone, holding `adr`'s ledger, pulls the declaration and commits a row `Valve` before any clone converges; then
    the first clone converges, writing the creation from the declaring commit. The first clone, the second and the
    remote."""
    repo, remote = adopter(world)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, result.out + result.err
    pushed(world, repo, "Declare Tessera registries")
    initialised = world.tessr(repo, "init")
    assert initialised.code == 0, initialised.out + initialised.err
    other = world.clone(remote, "other")
    fetched = world.tessr(other, "system", "fetch")
    assert fetched.code == 0, fetched.out + fetched.err
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + GLOBAL)
    write_lf(repo / LEXICON, HEADER + LEXICON_ROWS.replace("| Ledger |  | a duplicate |\n", ""))
    pushed(world, repo, "Declare the global registry")
    world.git(other, "pull", "-q", "origin", "main")
    write_lf(other / LEXICON, (other / LEXICON).read_text("utf-8") + "| Valve |  | a gate |\n")
    world.commit_all(other, "Valve, before the creation")
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    assert world.git(other, "for-each-ref", "refs/tessera/fetched/origin/lexicon", LEDGER) == "", \
        "the second clone holds no global ledger yet"
    return repo, other, remote


def test_adr23_a_row_bound_only_through_the_projection_fetches_the_ledgers_once_and_is_judged_again(world):
    _, other, _ = window_clones(world)
    checked = world.tessr(other, "check", "--tree", "HEAD", "--json")
    assert (checked.code, located(checked), checked.json()["fetched"]) == \
        (1, [("E-NAME-UNREGISTERED", f"{LEXICON}:6:3")], "run"), \
        f"the written creation, fetched, does not bind Valve: {checked.out}"


def test_adr23_offline_the_projection_s_verdict_stands(world):
    _, other, _ = window_clones(world)
    with offline(world, other):
        checked = world.tessr(other, "check", "--tree", "HEAD", "--json")
    assert (checked.code, located(checked), checked.json()["fetched"]) == (0, [], None), checked.out


def test_adr23_rows_the_default_branch_holds_fetch_the_ledgers_too(world):
    """The default branch's tree, every row of which its commit holds: the projection binds them as convergence does, and
    `check` still fetches once, since the files alone do not show a bound name that lost its row."""
    _, other, _ = window_clones(world)
    checked = world.tessr(other, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked), checked.json()["fetched"]) == (0, [], "run"), checked.out


def test_adr23_a_declaration_not_landed_fetches_nothing_for_a_row_it_adds(world):
    """The tree declaring the global registry, adding a row `Gate` the default branch's commit does not hold: no ledger
    can hold the creation of a declaration not landed, so `check` reads the projection and fetches nothing."""
    repo, _ = adopter(world)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, result.out + result.err
    pushed(world, repo, "Declare Tessera registries")
    initialised = world.tessr(repo, "init")
    assert initialised.code == 0, initialised.out + initialised.err
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + GLOBAL)
    write_lf(repo / WORDS, HEADER + "| Engine |  | what runs |\n| Gate |  | a valve |\n")
    checked = world.tessr(repo, "check", "--json")
    assert (checked.code, located(checked), checked.json()["fetched"]) == (1, DUPLICATE, None), checked.out
