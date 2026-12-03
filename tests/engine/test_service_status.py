"""`tessr status` reports each registry's counter, ledger and epoch from the ledger heads the clone holds as last
fetched, the view `check` judges against (UG-20.1's status row: registries with counter and last-seen ledger SHA)."""

from __future__ import annotations

from support.world import FETCH_LEDGERS, write_lf



def test_status_in_a_fresh_clone_reads_the_counters_git_fetched(world):
    """A clone whose ledger refs were fetched by git alone, before any tessr verb ran in it, holds the heads and no
    high-water mark: status names every registry's counter and ledger as the clone that minted them does."""
    remote = world.seeded_remote()
    minter = world.clone(remote, "minter")
    for registry, title in (("dec", "First"), ("dec", "Second"), ("wip", "Only")):
        minted = world.tessr(minter, "mint", registry, title, "--json")
        assert minted.code == 0, f"mint {registry} {title!r}: exit {minted.code}\n{minted.out}{minted.err}"
    expected = world.tessr(minter, "status", "--json").json()["registries"]
    fresh = world.clone(remote, "fresh")
    world.git(fresh, "fetch", "-q", "origin", *FETCH_LEDGERS)
    fetched = world.git(fresh, "for-each-ref", "--format=%(refname:lstrip=4) %(objectname)", "refs/tessera/fetched/origin/")
    heads = dict(line.split(" ") for line in fetched.splitlines())
    assert not (fresh / ".git/tessera/high-water.json").exists(), "the fresh clone must hold no high-water mark yet"
    status = world.tessr(fresh, "status", "--json")
    assert status.code == 0, f"status exited {status.code}\n{status.out}{status.err}"
    found = status.json()["registries"]
    rows = [(row["registry"], row["counter"], row["ledger"], row["epoch"]) for row in found]
    assert rows == [(row["registry"], row["counter"], row["ledger"], row["epoch"]) for row in expected], \
        f"the fresh clone's status rows {rows}, the minting clone's {expected}"
    assert {row["registry"]: row["ledger"] for row in found} == heads, \
        f"status names the ledgers {[(row['registry'], row['ledger']) for row in found]}, the fetched refs are {heads}"
    counters = {row["registry"]: row["counter"] for row in found}
    assert (counters["dec"], counters["wip"]) == (2, 1) and None not in counters.values(), rows
    human = world.tessr(fresh, "status").out
    printed = {line.split()[0]: line.split()[2] for line in human.splitlines()
               if line.startswith("  ") and not line.startswith(("  KEY ", "  next: "))}
    assert printed == {registry: str(counter) for registry, counter in counters.items()}, \
        f"status printed another counter than its --json, or an unknown one (-):\n{human}"


def _counters(world, repo, verb: str) -> dict[str, int | None]:
    """Each declared registry's counter as `tessr status` lists it, or, for `kinds`, as `tessr status <registry>`
    prints its row, the row the engine's `kinds` lists (ADR-26.2.4)."""
    result = world.tessr(repo, "status", "--json")
    assert result.code == 0, f"status exited {result.code}\n{result.out}{result.err}"
    listed = {row["registry"]: row["counter"] for row in result.json()["registries"]}
    if verb == "status":
        return listed
    rows = {key: world.tessr(repo, "status", key, "--json") for key in listed}
    assert all(row.code == 0 for row in rows.values()), {key: row.out + row.err for key, row in rows.items()}
    return {key: row.json()["kind"]["counter"] for key, row in rows.items()}


def test_status_and_kinds_name_the_same_counter_for_every_registry(world):
    """`status` (the service's `status`) and `status <registry>` (its `kinds` row, through the ledger view a judgement
    reads) are two
    code paths over one ledger view: in a fresh clone whose ledgers git fetched, and after a mint in that clone, they
    name the same counter for every declared registry, including one never minted."""
    remote = world.seeded_remote()
    minter = world.clone(remote, "minter")
    for registry, title in (("dec", "First"), ("dec", "Second"), ("wip", "Only")):
        minted = world.tessr(minter, "mint", registry, title, "--json")
        assert minted.code == 0, f"mint {registry} {title!r}: exit {minted.code}\n{minted.out}{minted.err}"
    fresh = world.clone(remote, "fresh")
    world.git(fresh, "fetch", "-q", "origin", *FETCH_LEDGERS)
    steps = []
    for step, act in (("a fresh clone", None), ("a mint of dec", ("dec", "Third")),
                      ("a first mint of rulings", ("rulings", "First"))):
        if act is not None:
            minted = world.tessr(fresh, "mint", *act, "--json")
            assert minted.code == 0, f"{step}: exit {minted.code}\n{minted.out}{minted.err}"
        status, kinds = _counters(world, fresh, "status"), _counters(world, fresh, "kinds")
        steps.append((step, status, kinds))
        assert status == kinds, f"after {step}: status names the counters {status}, kinds {kinds}"
    counters = [(step, status["dec"], status["wip"], status["rulings"]) for step, status, _ in steps]
    assert counters == [("a fresh clone", 2, 1, 0), ("a mint of dec", 3, 1, 0),
                        ("a first mint of rulings", 3, 1, 1)], f"the counters at each step: {counters}"


def _withdraw_wip(world, clone) -> None:
    declaration = ('[registries.wip]\nprefix = "WIP"\ntitle = "Work in progress"\ncounter_start = 1\n\n'
                   '[registries.wip.storage]\nkind = "directory"\npath = "docs/wip"\n\n')
    path = clone / ".tessera/registries.toml"
    text = path.read_text("utf-8")
    assert declaration in text, f"registries.toml declares no wip: {text}"
    write_lf(path, text.replace(declaration, ""))
    world.commit_all(clone, "withdraw wip")
    world.git(clone, "push", "-q", "origin", "main")
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, converged.err


def test_a_ledger_that_granted_nothing_names_its_purge(world):
    """An undeclared ledger whose head is a root commit holding no row granted no number: its status line names
    `tessr ledger purge <key>`, which purges it with nothing to keep (UG-16.5, UG-18.3)."""
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    _withdraw_wip(world, clone)
    undeclared = world.tessr(clone, "status", "--json").json()["undeclared"]
    assert [(item["ref"], item["status"], item["counter"], item["next"]) for item in undeclared] == [
        ("refs/tessera/alloc/wip", "empty", 0, "tessr ledger purge wip")], undeclared
    lines = world.tessr(clone, "status").out.splitlines()
    at = lines.index("undeclared ledger refs/tessera/alloc/wip at counter 0")
    assert lines[at + 1] == "  next: tessr ledger purge wip", lines


def test_a_withdrawn_ledger_that_granted_numbers_names_no_purge(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "mint", "wip", "Only").code == 0
    assert world.tessr(clone, "retire", "--now", "WIP-1").code == 0
    _withdraw_wip(world, clone)
    undeclared = world.tessr(clone, "status", "--json").json()["undeclared"]
    assert [(item["ref"], item["status"], item["counter"], item["next"]) for item in undeclared] == [
        ("refs/tessera/alloc/wip", "undeclared", 1, None)], undeclared
    human = world.tessr(clone, "status").out
    assert "ledger refs/tessera/alloc/wip at counter 1, no longer declared (prefixes WIP)" in human, human
    assert "next: tessr ledger purge" not in human, human
