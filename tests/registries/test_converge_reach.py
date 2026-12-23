"""A Registry whose reach grows: the numbers that its new places state or removed are recorded in the Ledger before
the next grant, once for every clone. Red until the mark `**/` is built (rule T5). On main, a Registry whose storage
changes mints a number that its new place deleted."""

from __future__ import annotations

import pytest

from support.folders import (Project, keps, ok, processes, project, read_lines, second_clone, shown, text)

NODE = "{n}-{title}/README.md"
FOUR = {f"keps/sig-node/{number}-{name}/README.md": text(name.capitalize())
        for number, name in enumerate(("one", "two", "three", "four"), 1)}
FIVE, SIX = "keps/sig-a/5-five/README.md", "keps/sig-a/6-six/README.md"
NOW_READ = "read: keps now reaches keps/**: 1 removed number recorded, counter 4 to 6"
ADOPTING = "\n[policy]\nadopt_on_commit = true\n"


def widened(world, files: dict[str, str] | None = None, deleted: dict[str, str] | None = None,
            tail: str = "") -> Project:
    """`KEP-1` to `KEP-4` adopted at `keps/sig-node`, `files` standing and `deleted` deleted in the other folders, then
    the widening to every folder below `keps` landed. No act has read the new places yet."""
    made = project(world, keps(NODE, path="keps/sig-node") + tail, {**FOUR, **({FIVE: text("Five")} if files is None else files)},
                   deleted={SIX: text("Six"), "keps/sig-a/3-old/README.md": text("Old")} if deleted is None else deleted)
    made.init()
    assert made.counter() == 4 and sorted(made.rows()) == [1, 2, 3, 4]
    made.configure(keps() + tail)
    made.land(message="widen it")
    return made


def test_the_next_mint_reads_the_new_places_first_and_grants_above_them(world):
    # refs: AC-draft-7a1c9d-12
    made = widened(world)
    before = made.refs()
    planned = ok(made.tessr("mint", "keps", "Next", "--in", "keps/sig-a", "--plan"))
    assert "would mint KEP-7\tkeps/sig-a/7-next/README.md" in planned.out.splitlines(), shown(planned)
    assert read_lines(planned) == [NOW_READ], shown(planned)
    assert made.refs() == before, "a plan moved a ref"
    minted = ok(made.tessr("mint", "keps", "Next", "--in", "keps/sig-a"))
    assert "KEP-7\tkeps/sig-a/7-next/README.md" in minted.out.splitlines(), shown(minted)
    assert read_lines(minted) == [NOW_READ], shown(minted)
    rows = made.rows()
    assert made.counter() == 7 and rows[6][0] == "removed" and 5 not in rows, rows
    assert rows[3][0] == "active" and rows[3][1].endswith("3-three/README.md"), "3 stays at the Entry it had"
    assert made.path_of("KEP-3") == "keps/sig-node/3-three/README.md"
    ok(made.tessr("adopt", FIVE))
    assert made.rows()[5] == ("active", "sig-a/5-five/README.md") and made.counter() == 7


@pytest.mark.parametrize("act", [("sync",), ("adopt", FIVE)], ids=lambda act: act[0])
def test_a_sync_or_an_adoption_that_comes_first_reads_them_too(world, act):
    # refs: AC-draft-7a1c9d-12
    made = widened(world)
    done = ok(made.tessr(*act))
    assert read_lines(done) == [NOW_READ], shown(done)
    assert made.counter() == 6 and made.rows()[6][0] == "removed", made.rows()
    assert (5 in made.rows()) is (act[0] == "adopt")
    minted = ok(made.tessr("mint", "keps", "Next", "--in", "keps/sig-a"))
    assert "KEP-7\t" in minted.out and read_lines(minted) == [], shown(minted)


def test_the_adoption_of_the_commit_hook_reads_them_first(world):
    # refs: AC-draft-7a1c9d-12
    made = widened(world, files={}, tail=ADOPTING)
    made.git("switch", "-q", "-c", "work")
    made.write({"keps/sig-a/8-eight/README.md": text("Eight")})
    made.git("add", "-A")
    committed = made.hooked_commit()
    assert committed.code == 0, shown(committed)
    assert made.rows()[6][0] == "removed" and made.rows()[8][0] == "active" and made.counter() == 8, made.rows()


def test_the_reach_is_read_once_for_every_clone_and_then_costs_nothing(world):
    # refs: AC-draft-7a1c9d-12
    """Against a Registry marked since its Ledger was created: the same documents, the same deleted 6."""
    grown = widened(world)
    never = project(world, keps(), {**FOUR, FIVE: text("Five")}, "never", {SIX: text("Six")})
    never.init()
    for made in (grown, never):
        ok(made.tessr("mint", "keps", "First", "--in", "keps/sig-a"))
        made.land()
    mint = ("mint", "keps", "Again", "--in", "keps/sig-a")
    here, cost = processes(grown, "grown", *mint)
    _, usual = processes(never, "never", *mint)
    assert ok(here) and read_lines(here) == [], shown(here)
    assert cost == usual, f"a second mint starts {cost}, and {usual} where the reach never changed"
    fresh, cost = processes(second_clone(grown, "grown-two"), "grown-two", *mint)
    _, usual = processes(second_clone(never, "never-two"), "never-two", *mint)
    assert ok(fresh) and read_lines(fresh) == [], shown(fresh)
    assert cost == usual, f"a fresh clone's mint starts {cost}, and {usual} where the reach never changed"


def test_a_change_of_exclude_is_read_once_each_way(world):
    # refs: AC-draft-7a1c9d-12
    made = widened(world)

    def mint(title: str) -> list[str]:
        return read_lines(ok(made.tessr("mint", "keps", title, "--in", "keps/sig-a")))

    assert mint("First") == [NOW_READ]
    for step, exclude in (("added", ("**/99-*/**",)), ("removed", ())):
        made.configure(keps(exclude=exclude))
        made.land()
        once, twice = mint(f"After {step}"), mint(f"Again {step}")
        assert len(once) == 1 and once[0].startswith("read: keps now reaches ") and twice == [], (step, once, twice)
    assert made.rows()[6][0] == "removed"


def test_a_number_the_new_places_gave_to_two_documents_stops_the_mint_until_it_is_declared(world):
    # refs: AC-draft-7a1c9d-12
    gone, now = "keps/sig-a/8-x/README.md", "keps/sig-b/8-y/README.md"
    made = widened(world, {now: text("Y", "It rules the ports.")}, {gone: text("X", "It names the pods.")})
    before = made.refs()
    refused = made.tessr("mint", "keps", "Next", "--in", "keps/sig-a", "--json")
    errors = refused.error() if isinstance(refused.error(), list) else [refused.error()]
    assert refused.code == 1 and [(error["code"], error["location"]) for error in errors] == [
        ("E-HISTORY-NUMBER", "KEP-8")], shown(refused)
    assert made.refs() == before, "a refused mint moved a ref"
    deletion = made.git("log", "-1", "--diff-filter=D", "--format=%H", "--", gone)
    made.configure(keps(reused={8: deletion}))
    made.land()
    minted = ok(made.tessr("mint", "keps", "Next", "--in", "keps/sig-a"))
    assert "KEP-9\t" in minted.out, shown(minted)
