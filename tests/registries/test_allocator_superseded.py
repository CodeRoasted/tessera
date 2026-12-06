"""AC-494: a write of a Ledger that landed is won when another clone's write stands on it at the read-back
(ADR-2.2, *Never twice*).

Each test runs a command in clone `a` through the CLI, its engine injected (`support.superseded`): right after its
first push of the Ledger lands, clone `b` mints in that Ledger, on top of the commit `a` pushed, before `a` reads the
ref back. Read by identity alone, that head was a loss: the mint retried and took another number, leaving a row no
command returned, and every other act was computed again on a head that already held it and refused against its own
write. The allocator-level case, and the case where `a` pushes first, are in test_allocator.py and
test_allocator_turns.py."""

from __future__ import annotations

from pathlib import Path

from support.drafted import drafted_fixture, second
from support.restore import LEXICON
from support.superseded import superseding
from support.view import ok
from support.world import write_lf


def ledger_ref(registry: str) -> str:
    return f"refs/tessera/alloc/{registry}"


def origin(world, clone: Path) -> Path:
    return Path(world.git(clone, "remote", "get-url", "origin"))


def superseded(world, tmp_path: Path, a: Path, b: Path, registry: str, *command: str):
    """`tessr <command>` in `a`, `b` minting "Rival" in `registry` between `a`'s first push of that Ledger and its
    read-back. Answers the result and the remote's Ledger log, newest first, one `<commit> <subject>` a line, after
    checking that `b`'s grant is the head and stands on the commit `a`'s push landed."""
    world.tessr(a, "system", "engine", "stop")
    env, landed_file = superseding(tmp_path / "superseding", a, registry, b, "mint", registry, "Rival")
    result = world.tessr(a, *command, env=env)
    log = world.git(origin(world, a), "log", "--format=%H %s", ledger_ref(registry))
    landed = landed_file.read_text("utf-8") if landed_file.exists() else ""
    assert landed, f"{' '.join(command)}: no push of {registry} landed before the injection:\n{result.out}{result.err}"
    head, parent = log.splitlines()[:2]
    assert head.split(" ", 1)[1].startswith("Mint ") and parent.split(" ", 1)[0] == landed, \
        f"{' '.join(command)}: the other clone's grant does not stand on the push that landed:\n{log}"
    return result, log


def granted(world, a: Path, registry: str) -> list[str]:
    """The Ledger `registry`'s rows on the remote, as `<number> <state> <locator>`."""
    entries = world.ledger_file(origin(world, a), ledger_ref(registry), "entries")
    return [" ".join(line.split("\t")[:3]) for line in entries.splitlines()]


def subjects(log: str) -> list[str]:
    return [line.split(" ", 1)[1] for line in log.splitlines()]


def test_ac494_a_mint_that_landed_and_was_built_upon_returns_its_number_and_writes_its_entry(world, tmp_path):
    remote = world.seeded_remote()
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    for clone in (a, b):
        ok(world.tessr(clone, "setup", "converge"), "converge")
    result, log = superseded(world, tmp_path, a, b, "dec", "mint", "dec", "Victim")
    assert result.code == 0, result.out + result.err
    assert result.out.split("\t")[0] == "DEC-1", f"the number the push granted: {result.out}\n{log}"
    assert (a / "docs/dec/DEC-1.md").read_text("utf-8").startswith("# DEC-1 — Victim"), log
    assert subjects(log) == ["Mint DEC-2", "Mint DEC-1", "Initialise ledger dec"], f"one push of a's:\n{log}"
    assert granted(world, a, "dec") == ["1 active DEC-1.md", "2 active DEC-2.md"], f"a row no mint returned:\n{log}"
    assert world.ledger_file(remote, ledger_ref("dec"), "counter") == "2\n", log


def test_ac494_a_name_declared_by_a_push_that_landed_and_was_built_upon_is_bound_and_written(world, tmp_path):
    remote, a = drafted_fixture(world)
    b = second(world, remote)
    result, log = superseded(world, tmp_path, a, b, "lexicon", "mint", "lexicon", "Victim")
    assert result.code == 0 and "E-NAME-TAKEN" not in result.err, result.out + result.err
    assert result.out.split("\t")[0] == "LEX-3", f"the number the push granted: {result.out}\n{log}"
    assert "| Victim |" in (a / LEXICON).read_text("utf-8"), "the declaring file holds no row for the name"
    names = world.ledger_file(origin(world, a), ledger_ref("lexicon"), "names")
    bound = [line.split("\t") for line in names.splitlines()]
    assert ["Victim", "3"] in [line[:2] for line in bound], f"the name is not bound to the number returned:\n{names}"
    assert subjects(log)[:2] == ["Mint LEX-4", "Mint LEX-3"], log


def test_ac494_a_retirement_that_landed_and_was_built_upon_is_recorded_once(world, tmp_path):
    remote, a = drafted_fixture(world)
    b = second(world, remote)
    result, log = superseded(world, tmp_path, a, b, "decisions", "retire", "DEC-3", "--force", "--now")
    assert result.code == 0, result.out + result.err
    assert subjects(log)[:2] == ["Mint DEC-6", "Retire DEC-3"] and subjects(log).count("Retire DEC-3") == 1, log
    assert "3 retired DEC-3.md" in granted(world, a, "decisions"), granted(world, a, "decisions")


def test_ac494_a_names_retirement_that_landed_and_was_built_upon_is_recorded_once(world, tmp_path):
    remote, a = drafted_fixture(world)
    b = second(world, remote)
    result, log = superseded(world, tmp_path, a, b, "lexicon", "retire", "--name", "Wall", "--now")
    assert result.code == 0, result.out + result.err
    retired = 'Retire "Wall" of LEX-2'
    assert subjects(log)[:2] == ["Mint LEX-3", retired] and subjects(log).count(retired) == 1, log


def test_ac494_a_relink_that_landed_and_was_built_upon_is_recorded_once(world, tmp_path):
    remote, a = drafted_fixture(world)
    world.git(a, "checkout", "-q", "-b", "never-landed")
    ok(world.tessr(a, "mint", "decisions", "Six"), "mint DEC-6")
    world.commit_all(a, "DEC-6")
    world.git(a, "checkout", "-q", "main")
    write_lf(a / "docs/decisions/six.md", "# DEC-6 — Six\n\nBody.\n")
    b = second(world, remote)
    result, log = superseded(world, tmp_path, a, b, "decisions", "relink", "DEC-6", "docs/decisions/six.md",
                                     "--now")
    assert result.code == 0, result.out + result.err
    assert subjects(log)[:2] == ["Mint DEC-7", "Relink DEC-6"] and subjects(log).count("Relink DEC-6") == 1, log
    assert "6 active six.md" in granted(world, a, "decisions"), granted(world, a, "decisions")


def test_ac494_an_adoption_that_landed_and_was_built_upon_is_recorded_once(world, tmp_path):
    remote, a = drafted_fixture(world)
    write_lf(a / "docs/decisions/later.md", "# Later\n\nBody.\n")
    b = second(world, remote)
    result, log = superseded(world, tmp_path, a, b, "decisions", "adopt", "docs/decisions/later.md")
    assert result.code == 0, result.out + result.err
    assert subjects(log)[:2] == ["Mint DEC-7", "Adopt 1 in decisions"], log
    assert [row for row in granted(world, a, "decisions") if row.endswith("later.md")] == ["6 active later.md"], \
        granted(world, a, "decisions")


def test_ac494_a_restore_that_landed_and_was_built_upon_is_recorded_once(world, tmp_path):
    remote, a = drafted_fixture(world)
    b = second(world, remote)
    plan = ok(world.tessr(a, "ledger", "restore", "DEC-2", "--plan", "--json"), "restore --plan").json()
    result, log = superseded(world, tmp_path, a, b, "decisions", "ledger", "restore", "DEC-2", "--now",
                                     "--confirm", "decisions", "--digest", plan["digest"])
    assert result.code == 0, result.out + result.err
    assert subjects(log)[:2] == ["Mint DEC-6", "Restore DEC-2"] and subjects(log).count("Restore DEC-2") == 1, log
    assert "2 active DEC-2.md" in granted(world, a, "decisions"), granted(world, a, "decisions")
