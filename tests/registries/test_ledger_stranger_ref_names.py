"""ADR-29.2.4: no ref's name stops a command. Whoever may push names a ref, and git lets the name hold U+0085, U+2028,
U+2029, which Python cuts lines at, and bytes that are no UTF-8.

A stranger's ref is pushed under one of the two namespaces every clone fetches; each command is judged against the same
command over a ref named `x;y` in its place, holding the same commit: a commit of the default branch, or that of a Ledger
which granted no number, which makes the ref a copy of it."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

from support.restore import hand_commit
from support.view import ok
from support.world import World, write_lf

HARMLESS = "x;y"
NAMES = {"U+0085": "a\u0085b", "U+2028": "a\u2028b", "U+2029": "a\u2029b", "byte 0xFF": "a\udcffb"}
WRITTEN = {"U+0085": r"a\x85b", "U+2028": r"a\u2028b", "U+2029": r"a\u2029b", "byte 0xFF": r"a\udcffb"}
"""The forms of UGD-20.1."""
LEDGERS, FLOORS = "refs/tessera/alloc/", "refs/tessera/floor/"
PUSHED = {"a commit under alloc": (LEDGERS, "refs/heads/main"), "a commit under floor": (FLOORS, "refs/heads/main"),
          "a commit under reset": ("refs/tessera/reset/dec/", "refs/heads/main"),
          "a Ledger's copy under alloc": (LEDGERS, LEDGERS + "rulings")}
COMMANDS = {"fetch": ("system", "fetch"), "status": ("status",), "status --json": ("status", "--json"),
            "check": ("check",), "mint": ("mint", "dec", "Two"), "clear": ("setup", "clear", "--plan"),
            "sync": ("sync",), "reset": ("ledger", "reset", "dec", "--plan"), "converge": ("setup", "converge")}


def pushed(world: World, where: str, name: str) -> tuple[dict[str, tuple[int, list[str]]], str]:
    """The exit and the refusals of each command, in a clone that had converged before the ref was pushed; `converge` is
    the first command of a clone made after. Then what `status` printed."""
    namespace, held = PUSHED[where]
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    ok(world.tessr(clone, "mint", "dec", "One"), "mint")
    commit = world.git(remote, "rev-parse", held)
    world.git(remote, "update-ref", namespace + name, commit)
    late = world.clone(remote, "late")
    found, shown = {}, ""
    for title, argv in COMMANDS.items():
        run = world.tessr(late if title == "converge" else clone, *argv)
        found[title] = (run.code, re.findall(r"error\[([A-Z-]+)\]", run.err + run.out))
        shown = run.out if title == "status" else shown
    assert world.git(remote, "rev-parse", "--verify", namespace + name) == commit, "the stranger's ref was written"
    return found, shown


@pytest.fixture(scope="module")
def harmless(tmp_path_factory: pytest.TempPathFactory):
    """A function: what `pushed` answers over a ref named `x;y`, run once for each place it is pushed at."""
    kept = {}

    def of(where: str):
        if where not in kept:
            world = World(tmp_path_factory.mktemp("harmless"))
            try:
                kept[where] = pushed(world, where, HARMLESS)
            finally:
                world.stop_all()
        return kept[where]

    return of


@pytest.mark.parametrize("where", PUSHED)
@pytest.mark.parametrize("name", NAMES)
def test_a_stranger_s_ref_stops_no_command(world, harmless, where, name):
    # refs: AC-610, ADR-29.2.4
    if name == "byte 0xFF" and sys.platform != "linux":
        pytest.skip("this system's files have no name that is not UTF-8")
    meant, listed = harmless(where)
    assert {title: answer for title, answer in meant.items() if answer != (0, [])} == {}
    found, shown = pushed(world, where, NAMES[name])
    assert found == meant
    assert all(char.isprintable() or char == "\n" for char in shown), repr(shown)
    purge = "tessr ledger purge"
    assert (listed.count(purge), shown.count(purge)) == (listed.count(f'{purge} "{HARMLESS}"'), 0), shown
    assert shown.count(WRITTEN[name]) == listed.count(HARMLESS) - listed.count(purge), shown
    assert shown.count("next: rename what is written above with an escape, then run the command again") == listed.count(purge), shown
    assert shown.count("refs/tessera/") == listed.count("refs/tessera/"), shown


def undeclared(world: World) -> tuple[Path, Path]:
    """A remote whose Ledger of `dec` granted DEC-1 and whose default branch declares `dec` no more, and its clone."""
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    ok(world.tessr(clone, "mint", "dec", "One"), "mint")
    config = clone / ".tessera/registries.toml"
    dec = r"(?ms)^\[registries\.dec[].].*?(?=^\[(?!registries\.dec[].])|\Z)"
    write_lf(config, re.sub(dec, "", config.read_text("utf-8")))
    world.git(clone, "rm", "-rq", "--cached", "--ignore-unmatch", "docs/dec")
    world.git(clone, "add", ".tessera")
    world.git(clone, "commit", "-qm", "dec is no longer declared")
    world.git(clone, "push", "-q", "origin", "HEAD:main")
    return remote, clone


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("namespace", [LEDGERS, FLOORS])
def test_a_stranger_s_ref_stops_no_purge(world, namespace, name):
    # refs: ADR-29.2.4
    if name == "byte 0xFF" and sys.platform != "linux":
        pytest.skip("this system's files have no name that is not UTF-8")
    remote, clone = undeclared(world)
    commit = world.git(remote, "rev-parse", "refs/heads/main")
    world.git(remote, "update-ref", namespace + NAMES[name], commit)
    ok(world.tessr(clone, "system", "fetch"), "fetch")
    planned = ok(world.tessr(clone, "ledger", "purge", "dec", "--plan", "--json"), "plan").json()
    ok(world.tessr(clone, "ledger", "purge", "dec", "--confirm", "dec", "--digest", planned["digest"]), "purge")
    assert world.git(remote, "rev-parse", "--verify", namespace + NAMES[name]) == commit


@pytest.mark.skipif(sys.platform != "linux", reason="this system's files have no name that is not UTF-8")
@pytest.mark.parametrize("button", [("ledger", "purge", "dec"), ("setup", "clear")], ids=["purge", "clear"])
def test_a_ref_that_ends_as_the_default_branch_s_stops_no_purge_and_no_clear(world, button):
    # refs: ADR-29.2.4
    """Both read the default branch on the remote by its name, and `git ls-remote` lists each ref that ends with it."""
    remote, clone = undeclared(world)
    stranger = "refs/a\udcff/refs/heads/main"
    commit = world.git(remote, "rev-parse", "refs/heads/main^")
    world.git(remote, "update-ref", stranger, commit)
    planned = ok(world.tessr(clone, *button, "--plan", "--json"), "plan").json()
    confirmed = "dec" if button[-1] == "dec" else planned["project"]
    ok(world.tessr(clone, *button, "--confirm", confirmed, "--digest", planned["digest"]), "apply")
    assert world.git(remote, "rev-parse", "--verify", stranger) == commit


def test_the_way_back_of_a_clear_writes_a_stranger_s_ref_escaped(world):
    # refs: ADR-29.2.4
    """Whoever may push writes a Ledger that names the key they chose, and that granted a number: the clear deletes it, and
    names it in the line that puts it back. A copy, which names another key, has no such line."""
    remote, clone = undeclared(world)
    world.git(clone, "rm", "-rq", ".tessera")
    world.git(clone, "commit", "-qm", "nothing is declared")
    world.git(clone, "push", "-q", "origin", "HEAD:main")
    own = hand_commit(world, remote, world.git(remote, "rev-parse", LEDGERS + "dec"), {"registry": f"{NAMES['U+0085']}\n"})
    world.git(remote, "update-ref", LEDGERS + NAMES["U+0085"], own)
    shown = ok(world.tessr(clone, "setup", "clear", "--plan"), "the clear's plan").out
    assert "if main declares dec again: " in shown, shown
    assert f"if main declares {WRITTEN['U+0085']} again: " in shown, repr(shown)
    assert all(char.isprintable() or char == "\n" for char in shown), repr(shown)


def reset_plan(world: World) -> tuple[Path, Path, tuple[str, ...], str]:
    remote, clone = granted(world)
    return clone, remote, ("ledger", "reset", "dec", "--plan"), "refs/heads/main"


def lost_reset_plan(world: World) -> tuple[Path, Path, tuple[str, ...], str]:
    """The Ledger of `dec` is gone from the remote, and the clone that was given DEC-1 puts it back."""
    remote, clone = granted(world)
    world.git(remote, "update-ref", "-d", LEDGERS + "dec")
    return clone, remote, ("ledger", "reset", "dec", "--floor", "5", "--plan"), "refs/heads/main"


def granted(world: World) -> tuple[Path, Path]:
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    ok(world.tessr(clone, "mint", "dec", "One"), "mint")
    return remote, clone


def unstarted(world: World) -> tuple[Path, Path, Path]:
    """`origin`, which holds no Ledger, a clone of it, and `upstream`, another remote of that clone, a copy of `origin`."""
    origin = world.seeded_remote(started=False)
    upstream = world.root / "upstream.git"
    world.git(world.root, "clone", "-q", "--bare", str(origin), str(upstream))
    clone = world.clone(origin, "clone")
    world.git(clone, "remote", "add", "upstream", str(upstream))
    return origin, clone, upstream


def mint_beside(world: World) -> tuple[Path, Path, tuple[str, ...], str]:
    """`upstream` holds the Ledger of `dec`, and the refusal of a mint in `origin` names it."""
    _, clone, upstream = unstarted(world)
    world.git(upstream, "update-ref", LEDGERS + "dec", "refs/heads/main")
    return clone, upstream, ("mint", "dec", "One"), LEDGERS + "dec"


def mint_plan(world: World) -> tuple[Path, Path, tuple[str, ...], str]:
    origin, clone, _ = unstarted(world)
    return clone, origin, ("mint", "dec", "One", "--plan"), LEDGERS + "dec"


def adopt_plan(world: World) -> tuple[Path, Path, tuple[str, ...], str]:
    origin, clone, _ = unstarted(world)
    (clone / "docs/dec").mkdir(parents=True)
    write_lf(clone / "docs/dec/loose.md", "# Loose\n")
    return clone, origin, ("adopt", "docs/dec/loose.md", "--plan"), LEDGERS + "dec"


UPSTREAM = "next: git remote rename origin fork && git remote rename upstream origin && tessr system fetch"
ASKING = {reset_plan: (0, ""), lost_reset_plan: (0, ""), mint_beside: (1, UPSTREAM),
          mint_plan: (1, "error[E-ALLOC-ABSENT]"), adopt_plan: (1, "error[E-ALLOC-ABSENT]")}


@pytest.mark.skipif(sys.platform != "linux", reason="this system's files have no name that is not UTF-8")
@pytest.mark.parametrize("asking", ASKING, ids=lambda asking: asking.__name__)
def test_a_ref_that_ends_as_the_one_asked_for_changes_no_answer(world, asking):
    # refs: ADR-29.2.4
    """Each command asks a remote for one ref by its name, and `git ls-remote` lists each ref that ends with it."""
    clone, remote, argv, asked = asking(world)
    code, said = ASKING[asking]
    before = world.tessr(clone, *argv)
    assert before.code == code and said in before.out + before.err, before.out + before.err
    stranger = f"refs/a\udcff/{asked}"
    world.git(remote, "update-ref", stranger, "refs/heads/main")
    after = world.tessr(clone, *argv)
    assert (after.code, after.out, after.err) == (before.code, before.out, before.err)
    assert world.git(remote, "rev-parse", "--verify", stranger) == world.git(remote, "rev-parse", "refs/heads/main")


def test_a_remote_whose_ref_only_ends_as_the_ledger_s_is_not_named_as_its_holder(world):
    # refs: AC-460, ADR-2.2, ADR-29.2.4
    _, clone, upstream = unstarted(world)
    world.git(upstream, "update-ref", f"refs/a/{LEDGERS}dec", "refs/heads/main")
    refused = world.tessr(clone, "mint", "dec", "One")
    assert refused.code == 1 and "error[E-ALLOC-ABSENT]" in refused.err, refused.out + refused.err
    assert "upstream" not in refused.err, refused.err
    world.git(upstream, "update-ref", f"{LEDGERS}dec", "refs/heads/main")
    assert UPSTREAM in world.tessr(clone, "mint", "dec", "One").err, "the control: a remote that holds the Ledger is named"
