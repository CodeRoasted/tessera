"""AC-draft-bcc7b7-3: an id of a Registry that left is refused where it stands, and a branch answers for its own change
alone. `plan` gave PLN-1 and PLN-2, both cited by `docs/c.md`, which also cites DEC-1."""

from __future__ import annotations

import pytest

from support.unfetched import declared
from support.world import write_lf

HEAD = 'schema = 15\n\n[project]\nname = "left"\n\n[citations]\nhistory = ["docs/log.md"]\n{debt}'
ADR, PLAN, RUN = declared("adr", "DEC"), declared("plan", "PLN"), declared("run", "RUN")
NUMBERED = """
[registries.{key}.document]
kind = "markdown"

[[registries.{key}.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
"""
UNKNOWN = "E-CITE-UNKNOWN"
AGAIN = "take it out, write it as code, or declare [registries.plan] again"
CITING = "It follows PLN-1.\n\nIt follows PLN-2.\n"


def left(number: int, place: str) -> tuple[str, str, str, str]:
    return (UNKNOWN, place, f"PLN-{number} is an id of registry plan, which this configuration no longer declares", AGAIN)


BOTH = [left(1, "docs/c.md:1:12"), left(2, "docs/c.md:3:12")]


class Scene:
    def __init__(self, world):
        self.world = world
        self.remote = world.seeded_remote(HEAD.format(debt="") + ADR + PLAN, {"docs/start.md": "Nothing is cited.\n"})
        self.a = world.clone(self.remote, "a")
        self.ok("setup", "converge")
        for key, title in (("plan", "First"), ("plan", "Second"), ("adr", "One")):
            self.ok("mint", key, title)
        self.write("docs/c.md", CITING)
        self.land()

    def ok(self, *argv: str):
        ran = self.world.tessr(self.a, *argv)
        assert ran.code == 0, f"tessr {' '.join(argv)}: exit {ran.code}\n{ran.out}{ran.err}"
        return ran

    def git(self, *argv: str) -> str:
        return self.world.git(self.a, *argv)

    def write(self, path: str, text: str) -> None:
        write_lf(self.a / path, text)
        self.git("add", "-A")

    def declare(self, *tables: str, debt: str = "") -> None:
        self.world.write_config(self.a, HEAD.format(debt=debt) + "".join(tables))
        self.git("add", "-A")

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "--no-verify", "-m", "a change")

    def land(self) -> None:
        self.commit()
        self.git("push", "-q", "origin", "HEAD:main")

    def ended(self, *kept: str) -> None:
        """Each Entry of `plan` retired, its file and its table taken out, `kept` declared, staged."""
        for number in (1, 2):
            self.ok("retire", "--now", f"PLN-{number}", "--force", "--reason", "done")
            (self.a / f"docs/plan/PLN-{number}.md").unlink()
        self.declare(*(kept or (ADR,)))

    def found(self, tree: str = "staged") -> list[tuple[str, str, str, str]]:
        ran = self.world.tessr(self.a, "check", "--tree", tree, "--json")
        errors = ran.json()["errors"]
        assert ran.code == (1 if errors else 0), ran.out
        return [(error["code"], error["location"], error["message"], error["next"]) for error in errors]

    def places(self, tree: str = "staged") -> list[tuple[str, str]]:
        return [(code, place) for code, place, _, _ in self.found(tree)]


@pytest.fixture
def scene(world) -> Scene:
    return Scene(world)


def test_each_id_left_behind_is_refused_and_each_way_out_passes(scene):
    # refs: AC-draft-bcc7b7-3, AC-129
    scene.ended()
    assert scene.found() == BOTH
    for text in ("It follows nothing.\n", "It follows `PLN-1` and `PLN-2`.\n"):
        scene.write("docs/c.md", text)
        assert scene.found() == [], text
    scene.write("docs/c.md", CITING)
    scene.declare(ADR, PLAN)
    assert scene.found() == []


def test_it_is_refused_for_good_and_blocks_neither_history_nor_debt(scene):
    # refs: AC-draft-bcc7b7-3
    """PLN-7 is an id that no Ledger gave, written once the removal is on the Default branch."""
    scene.ended()
    scene.write("docs/c.md", "It follows nothing.\n")
    scene.land()
    assert scene.found("HEAD") == [], "the premise"
    scene.write("docs/log.md", "PLN-7 shipped.\n")
    assert scene.found() == []
    scene.write("docs/late.md", "See PLN-7.\n")
    assert scene.found() == [left(7, "docs/late.md:1:5")]
    scene.declare(ADR, debt='debt = ["docs/late.md"]\n')
    assert scene.found() == []


@pytest.fixture
def behind(scene) -> Scene:
    """The branch `behind` holds a line of its own. Since it left, the Default branch took `plan` out with its citations, and
    added `run`, which gave RUN-1."""
    scene.git("checkout", "-q", "-b", "behind")
    scene.write("docs/own.md", "It follows PLN-1. RUN-9 is a word.\n")
    scene.commit()
    scene.git("checkout", "-q", "main")
    scene.ended()
    scene.declare(ADR, RUN)
    scene.write("docs/c.md", "It follows nothing.\n")
    scene.land()
    scene.ok("setup", "converge", "--new-ledger", "run")
    scene.ok("mint", "run", "Started")
    scene.land()
    assert scene.found("HEAD") == [], "the premise"
    return scene


def test_a_branch_that_is_behind_is_refused_nothing_that_it_did_not_change(behind):
    # refs: AC-draft-bcc7b7-3
    behind.git("checkout", "-q", "behind")
    assert behind.found("worktree") == []
    behind.ok("setup", "hooks")
    behind.write("docs/own.md", "It follows PLN-1. RUN-9 is a word, and RUN-8.\n")
    behind.git("commit", "-q", "-m", "the hook judges it")
    behind.ok("status")


@pytest.mark.parametrize("way", ["main into the branch", "the branch into main", "squash", "rebase"])
def test_its_landing_gives_one_verdict_whichever_way_it_lands(behind, way):
    # refs: AC-draft-bcc7b7-3
    """The tree that results declares `run` and no `plan`, so PLN-1 is left behind, and RUN-9 is an id that no Ledger gave."""
    if way == "the branch into main":
        behind.git("merge", "-q", "--no-ff", "--no-verify", "--no-edit", "behind")
    elif way == "squash":
        behind.git("merge", "-q", "--squash", "behind")
        behind.commit()
    else:
        behind.git("checkout", "-q", "behind")
        behind.git(*(("rebase", "-q", "main") if way == "rebase" else ("merge", "-q", "--no-verify", "--no-edit", "main")))
    found = behind.found("HEAD")
    assert found[0] == left(1, "docs/own.md:1:12") and len(found) == 2, found
    assert found[1][:2] == (UNKNOWN, "docs/own.md:1:19"), found


def test_only_the_change_that_takes_the_table_out_is_refused_for_an_entry_that_is_active(scene):
    # refs: AC-draft-bcc7b7-3
    scene.git("checkout", "-q", "-b", "without")
    scene.git("checkout", "-q", "main")
    scene.declare(ADR, PLAN, RUN)
    scene.land()
    scene.ok("setup", "converge", "--new-ledger", "run")
    scene.ok("mint", "run", "Started")
    scene.land()
    scene.git("checkout", "-q", "without")
    assert scene.found("worktree") == [], "the branch never had `run`"
    scene.git("checkout", "-q", "main")
    scene.git("rm", "-q", "-r", "docs/run")
    scene.declare(ADR, PLAN)
    assert [code for code, _ in scene.places()] == ["E-CONVERGE-REMOVED"]


def test_a_draft_under_the_prefix_that_an_empty_registry_left_is_refused_at_each_line(scene):
    # refs: AC-draft-bcc7b7-3
    scene.declare(ADR, PLAN, RUN)
    scene.land()
    scene.ok("setup", "converge", "--new-ledger", "run")
    scene.git("checkout", "-q", "-b", "drafting")
    made = scene.ok("mint", "run", "Later", "--provisional", "--json").json()
    page, draft = made["path"], made["id"]
    scene.write("docs/c.md", f"It follows {draft}.\n")
    assert UNKNOWN not in [code for code, _ in scene.places()], "the premise"
    scene.commit()
    scene.declare(ADR, PLAN, RUN.replace('"RUN"', '"GO"'))
    said, way = f"{draft} is an id of registry run, whose prefix is GO", f"write {draft.replace('RUN-', 'GO-')}, or write it as code"
    assert sorted(scene.found()) == sorted([(UNKNOWN, "docs/c.md:1:12", said, way), (UNKNOWN, f"{page}:1:3", said, way)])
    for path in ("docs/c.md", page):
        scene.write(path, (scene.a / path).read_text("utf-8").replace("RUN-", "GO-"))
    assert scene.found() == []


def test_an_id_left_behind_is_refused_by_its_name_where_a_person_asks_for_it(scene):
    # refs: AC-draft-bcc7b7-3, AC-draft-bcc7b7-6
    """PLN-2 of `plan`, which left, and RUN-9 of the empty `run`, now under GO."""
    scene.declare(ADR, PLAN, RUN)
    scene.land()
    scene.ended(ADR, RUN.replace('"RUN"', '"GO"'))
    left_by = "which this configuration no longer declares"
    for entry, said, way in (("PLN-2", f"PLN-2 is an id of registry plan, {left_by}", "declare [registries.plan] again"),
                             ("RUN-9", "RUN-9 is an id of registry run, whose prefix is GO", "tessr {} GO-9")):
        for verb in ("resolve", "brief"):
            told = scene.world.tessr(scene.a, verb, entry, "--json").error()
            assert (told["code"], told["message"], told["next"]) == ("E-RESOLVE-ADDRESS", said, way.format(verb)), told
        hint = scene.world.tessr(scene.a, "system", "hint", "-", "--json", stdin=f"What of {entry}?\n".encode()).json()
        assert [(item["address"], item["class"], item["why"]) for item in hint["items"]] == [(entry, "unresolved", said)], hint


@pytest.mark.parametrize("plan", ["declared", "gone"])
def test_a_line_whose_old_registry_left_is_asked_about(scene, plan):
    # refs: AC-draft-bcc7b7-3
    """`docs/c.md` cited a section of PLN-1, which moved to DEC-1, and the line with it, as the Moves file says.
    Another title then took its place."""
    plan_page, adr_page = "docs/plan/PLN-1.md", "docs/adr/DEC-1.md"
    adr = ADR + NUMBERED.format(key="adr")
    scene.declare(adr, PLAN + NUMBERED.format(key="plan"))
    scene.write(plan_page, "# PLN-1 — First\n\n## 1. Aim\n\nAn aim.\n\n## 2. Scope\n\nThe scope.\n")
    scene.write("docs/c.md", "It follows PLN-1.2.\n")
    scene.land()
    assert scene.found("HEAD") == [], "the premise"
    moved = "# DEC-1 — One\n\n## 1. Cost\n\nA cost.\n\n## 2. Scope\n\nThe scope.\n"
    scene.write(plan_page, "# PLN-1 — First\n\n## 1. Aim\n\nAn aim.\n")
    scene.write(adr_page, moved)
    scene.ok("fix", "renumber", "PLN-1.2=DEC-1.2")
    assert (scene.a / "docs/c.md").read_text("utf-8") == "It follows DEC-1.2.\n", "the premise"
    if plan == "gone":
        scene.ended(adr)
    scene.write(adr_page, moved.replace("2. Scope\n\nThe scope.", "2. Price\n\nA price."))
    found = scene.found()
    assert [(code, place) for code, place, _, _ in found] == [("E-CITE-STALE", "docs/c.md:1:12")], found
    assert '"Price"' in found[0][2] and '"Scope"' in found[0][2], found
