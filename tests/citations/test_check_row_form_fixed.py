"""AC-282, *A Row form*: what gives a row its key never changes once the File registry gave a number. In each document below
the two rows exchange their numbers under the other form, and no other finding says so."""

from __future__ import annotations

from typing import NamedTuple

import pytest

from support.world import write_lf

HEAD = ('schema = 15\n\n[project]\nname = "coins"\n\n[registries.coins]\nprefix = "COIN"\ntitle = "Coins"\ncounter_start = 1\n\n'
        '[registries.coins.storage]\nkind = "file"\npath = "docs/coins.md"\n\n[registries.coins.rows]\n')
NAMES = 'on = "table"\ncolumn = "Name"\nkey = "text"\n'
IDS = 'on = "table"\ncolumn = "Id"\nkey = "id"\ntitle_column = "Name"\n'
LEVEL = 'on = "heading"\nlevel = 2\n'
TABLE = "# Coins\n\n| Id | Name |\n|---|---|\n"
CROSSED = TABLE + "| COIN-2 | Alpha |\n| COIN-1 | Beta |\n"
AT, NEXT = "registries.coins.rows", "put back the keys of [registries.coins.rows]"


class Change(NamedTuple):
    before: str
    after: str
    page: str
    edited: str | None = None
    """The page that the change writes with the form, None for the same."""


CHANGES = {
    "words to ids": Change(NAMES, IDS, CROSSED),
    "one column of words to another": Change(NAMES, NAMES.replace("Name", "Id"), TABLE + "| Beta | Alpha |\n| Alpha | Beta |\n"),
    "heading level": Change(LEVEL, LEVEL.replace("2", "3"),
                            "# Coins\n\n## Alpha\n\nA.\n\n### Beta\n\nIn Alpha.\n\n## Beta\n\nB.\n\n### Alpha\n\nIn Beta.\n",
                            "# Coins\n\n**Alpha**\n\nA.\n\n### Beta\n\nIn Alpha.\n\n**Beta**\n\nB.\n\n### Alpha\n\nIn Beta.\n"),
    "heading syntax": Change(LEVEL + 'syntax = "{id}: {title}"\n', LEVEL + 'syntax = "{id} - {title}"\n',
                             "# Coins\n\n## COIN-2 - Alpha\n\nA.\n\n## COIN-1 - Beta\n\nB.\n"),
}


class Scene:
    """`coins` declared with the Row form `rows`, converged, its file holding `page`."""

    def __init__(self, world, rows: str, page: str = TABLE):
        self.world = world
        self.remote = world.seeded_remote(HEAD + rows, {"docs/coins.md": page})
        self.a = world.clone(self.remote, "a")
        self.ok("setup", "converge", "--new-ledger", "coins")

    def ok(self, *argv: str) -> None:
        ran = self.world.tessr(self.a, *argv)
        assert ran.code == 0, f"tessr {' '.join(argv)}: exit {ran.code}\n{ran.out}{ran.err}"

    def git(self, *argv: str) -> str:
        return self.world.git(self.a, *argv)

    def declare(self, rows: str) -> None:
        self.world.write_config(self.a, HEAD + rows)
        self.git("add", "-A")

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "--no-verify", "-m", "a change")

    def number(self) -> None:
        """COIN-1 is the row Alpha, and COIN-2 the row Beta where the page holds it, landed."""
        self.ok("adopt", "docs/coins.md")
        self.commit()
        self.git("push", "-q", "origin", "HEAD:main")
        self.ok("sync")

    def found(self, tree: str = "staged") -> list[tuple[str, str, str]]:
        ran = self.world.tessr(self.a, "check", "--tree", tree, "--json")
        errors = ran.json()["errors"]
        assert ran.code == (1 if errors else 0), ran.out
        return [(error["code"], error["location"].removeprefix(".tessera/registries.toml:"), error["next"]) for error in errors]


REFUSED = [("E-CONFIG-SEMANTIC", AT, NEXT)]


@pytest.mark.parametrize("change", CHANGES.values(), ids=CHANGES)
def test_a_row_form_is_fixed_once_a_row_has_a_number_and_free_before(world, change):
    # refs: AC-282
    scene = Scene(world, change.before, change.page)
    scene.declare(change.after)
    assert "E-CONFIG-SEMANTIC" not in [code for code, _, _ in scene.found()], "it gave no number yet"
    scene.declare(change.before)
    scene.number()
    assert scene.found() == [], "the premise"
    write_lf(scene.a / "docs/coins.md", change.edited or change.page)
    scene.declare(change.after)
    assert scene.found() == REFUSED, "COIN-1 and COIN-2 exchange their rows"
    write_lf(scene.a / "docs/coins.md", change.page)
    scene.declare(change.before)
    assert scene.found() == []


def test_the_hook_refuses_it_and_no_later_commit_passes_it_while_the_column_of_the_titles_is_free(world):
    # refs: AC-282
    scene = Scene(world, IDS, "# Coins\n\n| Id | Name | Long |\n|---|---|---|\n| COIN-1 | Alpha | The first |\n")
    scene.number()
    for rows, code in ((IDS.replace("Name", "Long"), 0), (NAMES, 1)):
        scene.declare(rows)
        hook = world.tessr(scene.a, "system", "pre-commit")
        assert hook.code == code and (NEXT in hook.out + hook.err) == bool(code), hook.out + hook.err
    for passed in ("the hook", "a later commit"):
        scene.commit()
        assert scene.found("HEAD") == REFUSED, f"once past {passed}"


# -- on two branches ---------------------------------------------------------------------------------------------------

@pytest.fixture
def apart(world) -> Scene:
    """`coins` gave no number when the branch `behind` left."""
    scene = Scene(world, NAMES)
    scene.git("branch", "behind")
    return scene


def give(scene: Scene) -> None:
    """COIN-1 is given to a row of the branch where the clone stands."""
    scene.ok("mint", "coins", "Alpha")
    scene.commit()


def merged(scene: Scene) -> list[tuple[str, str, str]]:
    """`behind`, a commit of its own on it, once it merged the Default branch."""
    scene.git("checkout", "-q", "behind")
    write_lf(scene.a / "docs/own.md", "A line.\n")
    scene.commit()
    assert scene.found("HEAD") == [], "the branch answers for its own change"
    scene.git("merge", "-q", "--no-verify", "--no-edit", "main")
    return scene.found("HEAD")


def test_a_branch_that_is_behind_merges_a_form_that_changed_before_the_first_number(apart):
    # refs: AC-282
    apart.declare(IDS)
    apart.commit()
    apart.git("push", "-q", "origin", "HEAD:main")
    give(apart)
    apart.git("push", "-q", "origin", "HEAD:main")
    assert merged(apart) == []


def test_a_form_changed_on_a_branch_while_the_default_branch_gives_a_number_is_refused_at_the_merge(apart):
    # refs: AC-282
    apart.git("checkout", "-q", "behind")
    apart.declare(IDS)
    apart.commit()
    apart.git("checkout", "-q", "main")
    give(apart)
    apart.git("push", "-q", "origin", "HEAD:main")
    assert merged(apart) == REFUSED


def test_a_form_is_fixed_by_a_number_that_the_branch_alone_holds(apart):
    # refs: AC-282
    """The commit that the branch left holds no row: the one before the change does."""
    apart.git("checkout", "-q", "behind")
    give(apart)
    apart.declare(IDS)
    assert apart.found() == REFUSED
