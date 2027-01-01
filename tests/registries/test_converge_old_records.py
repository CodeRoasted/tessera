"""What builds up to `0.1.0.dev7` left of a deleted Ledger counts for ever (AC-130, ADR-13.2): each state that such a build
could leave on a remote, once, then the commands of this one. No build writes these records any more, so
`support.oldrecords` plants them. Every test ends on its fixture's own question: no command wrote or deleted a record.

`old`: a remote whose `main` declares `adr` (`ADR-1` given) and, until it was removed, `plan` (`PLN`)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from support import oldrecords as dev7
from support.ledgerstates import set_ref
from support.question import at_a_console
from support.unfetched import declared
from support.world import Result, write_lf

HEAD = 'schema = 15\n\n[project]\nname = "old"\n'
ADR, PLAN, NOTES = declared("adr", "ADR"), declared("plan", "PLN"), declared("notes", "PLN")
PLN, LEDGER = dev7.FLOOR + "PLN", dev7.ALLOC + "plan"
REFUSED = "E-ALLOC-REGRESSION"


class Old:
    def __init__(self, world):
        self.world = world
        self.remote = world.seeded_remote(HEAD + ADR + PLAN)
        self.a = world.clone(self.remote, "a")
        self.ok("setup", "converge")
        self.ok("mint", "adr", "One")
        self.left: dict[str, str] | None = None

    def run(self, *argv: str, at: Path | None = None) -> Result:
        return self.world.tessr(at or self.a, *argv)

    def ok(self, *argv: str, at: Path | None = None) -> Result:
        result = self.run(*argv, at=at)
        assert result.code == 0, f"tessr {' '.join(argv)}: exit {result.code}\n{result.out}{result.err}"
        return result

    def refused(self, code: str, ref: str, *argv: str, at: Path | None = None) -> dict:
        """The refusal of `tessr <argv>`, `code` at `ref`."""
        error = self.run(*argv, "--json", at=at).error()
        [told] = error if isinstance(error, list) else [error]
        assert (told["code"], told["location"]) == (code, ref), (argv, told)
        return told

    def give(self, count: int, key: str = "plan", at: Path | None = None) -> list[str]:
        """`count` numbers of `key` given in one grant, their files not kept."""
        titles = [f"T{n}" for n in range(count)]
        answer = self.ok("mint", key, titles[0], *(word for title in titles[1:] for word in ("--also", title)), "--json",
                         at=at).json()
        granted = [answer, *answer.get("also", [])]
        for item in granted:
            ((at or self.a) / item["path"]).unlink()
        return [item["id"] for item in granted]

    def land(self, tables: str, files: dict[str, str | None] | None = None, start: str | None = None) -> str:
        """`tables` declared, the Horizon at `start`, and `files` written, None for a deletion, landed by the clone `a`."""
        self.world.write_config(self.a, HEAD + (f'\n[horizon]\nstart = "{start}"\n' if start else "") + tables)
        for name, text in (files or {}).items():
            path = self.a / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink() if text is None else write_lf(path, text)
        commit = self.world.commit_all(self.a, "a change")
        self.world.git(self.a, "push", "-q", "origin", "main")
        return commit

    def recorded(self) -> None:
        """What stands on the remote now is what the earlier build left: the test's own question at its end."""
        self.left = dev7.records(self.world, self.remote)

    def purged(self, count: int = 7) -> dev7.Ended:
        """`plan` gave `count` numbers, was removed, and dev7 purged it."""
        assert len(self.give(count)) == count
        self.land(ADR)
        ended = dev7.purge(self.world, self.remote, "plan")
        self.recorded()
        return ended

    def counts(self, key: str) -> int:
        """The number that the next mint of `key` gives."""
        return int(self.give(1, key)[0].rpartition("-")[2])

    def held(self) -> dict[str, str]:
        return self.world.remote_refs(self.remote)


@pytest.fixture
def old(world) -> Iterator[Old]:
    scene = Old(world)
    yield scene
    if scene.left is not None:  # a test that stopped before its records stood has said why
        assert scene.left and dev7.records(world, scene.remote) == scene.left, "a command wrote a record, or deleted one"


# -- no number is given again ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key, table", [("plan", PLAN), ("notes", NOTES)], ids=["the-same-key", "another-key"])
@pytest.mark.parametrize("horizon", ["before", "at", "past"])
def test_a_number_that_a_purge_recorded_is_never_given_again_wherever_the_horizon_stands(old, horizon, key, table):
    # refs: AC-130
    before = old.world.git(old.remote, "rev-parse", "main")
    read = old.purged().read
    past = old.land(ADR, {"later.md": "Later.\n"})
    old.land(ADR + table, {f"docs/{key}/PLN-3.md": "# PLN-3 — By hand\n"}, {"before": before, "at": read, "past": past}[horizon])
    refusal = old.refused("E-ADOPT-FLOOR", f"docs/{key}/PLN-3.md", "setup", "converge")
    assert "PLN-3" in refusal["found"] + refusal["message"], refusal
    old.land(ADR + table, {f"docs/{key}/PLN-3.md": None}, {"before": before, "at": read, "past": past}[horizon])
    old.ok("setup", "converge")
    write_lf(old.a / f"docs/{key}/PLN-3.md", "# PLN-3 — By hand\n")
    old.refused("E-ADOPT-FLOOR", f"docs/{key}/PLN-3.md", "adopt", f"docs/{key}/PLN-3.md")
    (old.a / f"docs/{key}/PLN-3.md").unlink()
    assert old.counts(key) == 8


def test_a_registry_that_the_earlier_build_restarted_keeps_its_entries_and_counts_above_the_floor(old):
    # refs: AC-130
    read = old.purged().read
    floor = old.held()[PLN]
    old.ok("system", "fetch")
    set_ref(old.world, old.remote, PLN, None)  # dev7 read no floor behind the Horizon, so it counted from 1 again
    old.land(ADR + PLAN, start=read)
    old.world.first_ledgers(old.a, "plan")
    ids = [old.ok("mint", "plan", title, "--json").json()["id"] for title in ("One", "Two")]
    assert ids == ["PLN-1", "PLN-2"], "the premise: the numbers began again"
    old.land(ADR + PLAN, {"line.md": "See PLN-1 and PLN-2.\n"}, start=read)
    set_ref(old.world, old.remote, PLN, floor)
    assert old.ok("check", "--json").json()["errors"] == []
    assert [old.ok("resolve", entry, "--json").json()["state"] for entry in ids] == ["bound", "bound"]
    kept = old.ok("ledger", "reset", "plan", "--plan", "--json").json()
    assert not kept["released"], kept
    assert old.counts("plan") == 8


def test_a_cleared_registry_adopts_the_numbers_its_documents_state_and_counts_above_the_witness(old):
    # refs: AC-130, AC-352
    """PLN-2 was another document's, never landed: nobody can tell, and the file that states it has it (a stated limit)."""
    assert old.give(2) == ["PLN-1", "PLN-2"]
    for number in (3, 5):
        write_lf(old.a / f"docs/plan/PLN-{number}.md", f"# PLN-{number} — Of the history\n")
        old.ok("adopt", f"docs/plan/PLN-{number}.md")
    old.land(ADR + PLAN)
    assert old.give(2) == ["PLN-6", "PLN-7"]
    gone = old.land(ADR + PLAN, {"docs/plan/PLN-5.md": None})
    dev7.clear(old.world, old.remote)
    old.recorded()
    old.ok("system", "fetch")
    for tables, said in ((ADR, "docs/plan: a registry declared there from now on will not read the numbers 5 to 5, stated by "
                               f"1 files deleted behind the horizon {gone[:12]}"),
                         (ADR + PLAN, "plan: its first ledger will not read PLN-5 to PLN-5, stated by 1 files deleted behind "
                                      f"the horizon {gone[:12]}; an old id outside the repository can then point at a different "
                                      "document")):
        old.land(tables)
        told = old.ok("setup", "horizon", gone, "--plan")
        assert f"notice[horizon]: {said}" in told.out + told.err, told.out + told.err
    old.ok("setup", "converge")
    write_lf(old.a / "docs/plan/PLN-2.md", "# PLN-2 — By hand\n")
    old.ok("adopt", "docs/plan/PLN-2.md")
    states = [old.ok("resolve", f"PLN-{n}", "--json").json()["state"] for n in (2, 3)]
    assert states == ["bound", "bound"]
    assert old.counts("plan") == 8


# -- a clone that slept ------------------------------------------------------------------------------------------------

def test_a_mark_that_a_record_covers_is_dropped_without_a_word(old):
    # refs: AC-130
    """A mark at 5 and one at 7, where the floor's line or the witness records 7; the clone holds neither head, or its mark's
    head is on another history of `plan`."""
    ended = old.purged()
    sleeper = old.world.clone(old.remote, "sleeper")
    old.ok("system", "fetch", at=sleeper)
    other = dev7.commit(old.world, sleeper, {"counter": "7\n", "registry": "plan\n", "prefixes": "PLN\n"}, "Another history")
    assert old.world.git(sleeper, "cat-file", "-t", ended.head, check=False) == "", "the premise: it lacks the deleted head"
    wrong = []
    for record in ("floor", "witness"):
        if record == "witness":
            set_ref(old.world, old.remote, PLN, None)
            dev7.witness(old.world, old.remote, {LEDGER: ended.head}, {"PLN": 7}, ended.read)
            old.recorded()
        for head in (ended.head, other):
            for counter in (5, 7):
                if record == "witness" and head == ended.head and counter == 5:
                    continue  # a head has one counter, and the witness lists this one
                dev7.mark(sleeper, "plan", head, counter)
                told = old.run("system", "fetch", at=sleeper)
                if told.code or LEDGER in told.out + told.err or "plan" in dev7.marks(sleeper):
                    wrong.append((record, head == other, counter, told))
    assert not wrong, wrong


@pytest.mark.parametrize("state", ["removed", "declared", "another-history"])
def test_a_mark_above_the_record_is_a_lost_ledgers_and_a_person_puts_its_head_back(old, state):
    # refs: AC-130, AC-637
    """dev7 purged `plan` on a remote that had lost PLN-8 and PLN-9. The clone that gave them is refused until a `y` puts its
    head back, or, where a new Ledger stands, until a reset joins the two."""
    old.give(7)
    before = old.held()[LEDGER]
    assert old.give(2) == ["PLN-8", "PLN-9"]
    mine = old.held()[LEDGER]
    set_ref(old.world, old.remote, LEDGER, before)
    other = old.world.clone(old.remote, "other")
    dev7.purge(old.world, old.remote, "plan")
    old.recorded()
    if state == "removed":
        old.world.write_config(other, HEAD + ADR)
        old.world.commit_all(other, "plan is removed")
        old.world.git(other, "push", "-q", "origin", "main")
    if state == "another-history":
        old.ok("setup", "converge", at=other)
        assert old.give(1, at=other) == ["PLN-8"]
    told = old.refused(REFUSED, LEDGER, "system", "fetch")
    assert dev7.marks(old.a)["plan"] == {"ledger": mine, "counter": 9}, "the mark is the last record of two numbers"
    if state == "another-history":
        assert "tessr ledger reset plan --plan" in told["next"], told
        plan = old.ok("ledger", "reset", "plan", "--plan", "--json").json()
        old.ok("ledger", "reset", "plan", "--confirm", "plan", "--digest", plan["digest"])
    else:
        assert told["next"].endswith("at a terminal: tessr setup converge"), told
        answer = at_a_console(old.world, old.a, "setup", "converge", typed="n\n")
        assert answer.code and LEDGER not in old.held(), (answer.out, answer.err)
        answer = at_a_console(old.world, old.a, "setup", "converge", typed="y\n")
        assert answer.err.count("[y/N]") == 1 and old.held().get(LEDGER) == mine, answer.out + answer.err
    old.world.git(old.a, "pull", "-q")
    old.land(ADR + PLAN)
    old.ok("setup", "converge")
    assert old.counts("plan") == 10


def test_a_mark_of_another_registry_is_dropped_where_every_prefix_it_recorded_is_counted_and_kept_where_one_is_not(old):
    # refs: AC-130
    """No record names `ideas`. Its Ledger counted under `PLN`, whose floor is at 7; then under `QRS` too, which none counts."""
    old.purged()
    for prefixes, dropped in (("PLN\n", True), ("PLN\nQRS\n", False)):
        other = dev7.commit(old.world, old.a, {"counter": "5\n", "registry": "ideas\n", "prefixes": prefixes}, "Ledger ideas")
        held = dev7.mark(old.a, "ideas", other, 5)
        if dropped:
            told = old.ok("system", "fetch")
            assert "ideas" not in told.out + told.err and "ideas" not in dev7.marks(old.a), told
        else:
            refused = old.refused(REFUSED, dev7.ALLOC + "ideas", "system", "fetch")
            assert "purge" not in refused["next"] and dev7.marks(old.a)["ideas"] == held["ideas"], refused


# -- the prefix of a record --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("record", ["floor", "witness"])
def test_a_registry_that_gave_a_number_never_takes_the_prefix_of_a_record_and_one_that_gave_none_does(old, record):
    # refs: AC-130, AC-132
    ended = old.purged()
    read, name = ended.read, PLN
    if record == "witness":
        name = dev7.CLEARED
        set_ref(old.world, old.remote, PLN, None)
        dev7.witness(old.world, old.remote, {LEDGER: ended.head}, {"PLN": 7}, read)
        old.recorded()
    taking = HEAD + ADR.replace('"ADR"', '"PLN"')
    for start in (None, read):
        old.land(ADR.replace('"ADR"', '"PLN"'), start=start)
        before = old.held()
        for argv in (("setup", "converge"), ("mint", "adr", "Two")):
            told = old.refused("E-CONVERGE-PREFIX", "registries.adr.prefix", *argv)
            assert name in told["message"] + told["found"] and told["next"] == "choose another prefix", told
        assert old.held() == before, taking
    old.land(ADR + declared("ideas", "IDL"))
    old.ok("setup", "converge")
    old.land(ADR + declared("ideas", "PLN"))
    old.ok("setup", "converge")
    assert old.give(1, "ideas") == ["PLN-8"]


def test_a_prefix_that_a_ledger_gave_ids_under_is_taken_by_no_other_registry(old):
    # refs: AC-132
    """`plan`, removed, gave PLN-1; `adr` gave ADR-1, then became DEC: each keeps every prefix that it gave ids under."""
    old.give(1)
    old.ok("retire", "--now", "PLN-1", "--force", "--reason", "done")
    decisions = ADR.replace('"ADR"', '"DEC"')
    old.land(decisions)
    old.ok("setup", "converge")
    for tables, key, ref in ((ADR.replace('"ADR"', '"PLN"'), "adr", LEDGER),
                             (decisions + declared("ideas", "ADR"), "ideas", dev7.ALLOC + "adr")):
        old.land(tables)
        before = old.held()
        for argv in (("setup", "converge"), ("mint", key, "Two")):
            told = old.refused("E-CONVERGE-PREFIX", f"registries.{key}.prefix", *argv)
            assert ref in told["message"] + told["found"], told
        assert old.held() == before
    old.land(ADR)
    old.ok("setup", "converge")
    assert old.give(1, "adr") == ["ADR-2"]


def test_the_history_records_as_removed_a_number_above_the_floor_and_none_below(old):
    # refs: AC-338
    for number in (1, 2, 3):
        old.ok("mint", "plan", f"Plan {number}")
    old.land(ADR + PLAN)
    old.land(ADR, {f"docs/plan/PLN-{number}.md": None for number in (1, 2, 3)})
    dev7.purged(old.world, old.a, "plan")
    old.recorded()
    old.land(ADR, {"docs/plan/PLN-5.md": "# PLN-5 — Later\n"})
    old.land(ADR + PLAN, {"docs/plan/PLN-5.md": None})
    line = "plan absent, judged as its initialisation: counter 5, adopted none, removed PLN-5"
    assert line in [told.strip() for told in old.ok("check", "--verbose").out.splitlines()]
    old.ok("setup", "converge")
    rows = old.world.ledger_file(old.remote, LEDGER, "entries").splitlines()
    assert [row.split("\t")[:2] for row in rows] == [["5", "removed"]]
    assert old.counts("plan") == 6


# -- a record that does not read ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("damage", ["no-floor", "another-prefix", "a-line-of-three-fields", "a-witness-with-no-counter"])
def test_a_record_that_does_not_read_stops_each_write_it_may_speak_of_and_nothing_else(old, damage):
    # refs: AC-130
    ended = old.purged()
    old.land(ADR + PLAN)
    old.ok("setup", "converge")
    write_lf(old.a / "docs/plan/new.md", "# New\n")
    draft = old.ok("mint", "plan", "--provisional", "Drafted", "--json").json()
    reads = [("check",), ("status",), ("mint", "adr", "Two", "--plan")]
    sound = {argv: said(old.run(*argv)) for argv in reads}
    files = {"no-floor": {"note": "Nothing.\n"}, "another-prefix": {"prefix": "ADR\n", "counter": "7\n", "purged": ""},
             "a-line-of-three-fields": {"prefix": "PLN\n", "counter": "7\n", "purged": f"plan\t{ended.head}\t7\n"},
             "a-witness-with-no-counter": {"cleared": f"{LEDGER}\t{ended.head}\n", "counters": "PLN\n"}}[damage]
    name = dev7.CLEARED if "witness" in damage else PLN
    dev7.ref(old.world, old.remote, name, dev7.commit(old.world, old.remote, files, "Junk"))
    old.recorded()
    before = old.held(), old.world.git(old.a, "status", "--porcelain")
    wrong = {}
    for argv in (("setup", "converge"), ("mint", "plan", "x"), ("adopt", "docs/plan/new.md"), ("sync",)):
        for more in ((), ("--plan",)):
            error = old.run(*argv, *more, "--json").json().get("error") or {}
            error = error[0] if isinstance(error, list) else error
            found = error.get("code"), error.get("location"), error.get("next")
            if found != (REFUSED, name, f"restore {name} to its last commit, by a push"):
                wrong[(*argv, *more)] = found
    assert not wrong, wrong
    assert (old.held(), old.world.git(old.a, "status", "--porcelain")) == before, "a refusal wrote"
    if name == PLN:
        assert {argv: said(old.run(*argv)) for argv in reads} == sound, draft
        assert old.give(1, "adr") == ["ADR-2"]


def said(result: Result) -> tuple[int, str, str]:
    """An answer without its stamp, which names the refs that it read."""
    return result.code, "\n".join(line for line in result.out.splitlines() if "ledgers" not in line), result.err


def test_a_ref_under_floor_that_is_no_prefix_is_not_read(old):
    # refs: AC-130
    ended = old.purged()
    old.land(ADR + PLAN)
    old.ok("setup", "converge")
    commands = [("setup", "converge"), ("mint", "plan", "x", "--plan"), ("check",), ("status",), ("setup", "horizon", ended.read,
                                                                                                  "--plan")]
    alone = {argv: said(old.run(*argv)) for argv in commands}
    for name in ("plan", "ABCDEFGHI"):
        files = {"prefix": f"{name}\n", "counter": "99\n", "purged": f"plan\t{ended.head}\t99\t{ended.read}\n"}
        dev7.ref(old.world, old.remote, dev7.FLOOR + name, dev7.commit(old.world, old.remote, files, f"Floor {name} at 99"))
    old.recorded()
    assert {argv: said(old.run(*argv)) for argv in commands} == alone
    assert old.counts("plan") == 8


# -- what Local mode recorded ------------------------------------------------------------------------------------------

def local_clone(world) -> tuple[Path, Path, dev7.Ended]:
    """A clone in Local mode whose `plan` gave PLN-1 to PLN-9 and was purged there, then a clear's witness of its own; and the
    empty remote that it declares now, with `plan` declared again."""
    repo, remote = world.repo("local"), world.bare()
    world.write_config(repo, HEAD + PLAN, "")
    world.commit_all(repo, "configuration")
    assert world.tessr(repo, "setup", "converge").code == 0
    assert world.tessr(repo, "mint", "plan", "T", *(word for n in range(8) for word in ("--also", f"T{n}"))).code == 0
    world.git(repo, "clean", "-qfd", "docs")
    ended = dev7.purge(world, repo, "plan")
    dev7.unmarked(repo, "plan")
    dev7.witness(world, repo, {dev7.ALLOC + "ideas": ended.head}, {"IDL": 4}, ended.read)
    world.git(repo, "remote", "add", "origin", str(remote))
    world.write_config(repo, HEAD + PLAN)
    world.commit_all(repo, "a remote")
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "remote", "set-head", "origin", "main")
    return repo, remote, ended


@pytest.mark.parametrize("side", ["the-clones", "the-remotes"])
@pytest.mark.parametrize("name", [PLN, dev7.CLEARED])
def test_a_record_of_local_mode_that_does_not_read_on_either_side_stops_the_run(world, side, name):
    # refs: AC-130
    repo, remote, _ = local_clone(world)
    place = repo if side == "the-clones" else remote
    dev7.ref(world, place, name, dev7.commit(world, place, {"note": "Nothing.\n"}, "Junk"))
    before = world.remote_refs(repo), world.remote_refs(remote)
    told = world.tessr(repo, "setup", "converge", "--json").error()
    [told] = told if isinstance(told, list) else [told]
    assert (told["code"], told["location"]) == (REFUSED, name), told
    after = world.remote_refs(repo), world.remote_refs(remote)
    own = [{ref: oid for ref, oid in refs[0].items() if "fetched" not in ref} for refs in (before, after)]
    assert own[0] == own[1] and before[1] == after[1]
