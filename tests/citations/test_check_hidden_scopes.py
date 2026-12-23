"""`tessr check` refuses a bad foreign Citation whatever a replace ref, a setting or a cut in the Scope's store makes git
say: while it stands there, and once it is taken away. The Scope is fetched into a store of its own, on
`support.scopes`'s fixture."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.scopes import CITING, ENGINE, landed, scopes_fixture, spelled
from support.view import ok
from support.world import World, removed, run_bounded, write_lf

FOREIGN = spelled("docs/adr/@-1.md")
CHECK = ("check", "--fetched", "--json")
BAD = {("E-CITE-UNKNOWN", f"{CITING}:3:31"), ("E-CITE-SECTION", f"{CITING}:3:43")}
"""`pub::@-9`, never allocated, and `pub::@-1.7`, a section its document does not hold."""
SETTINGS = (("log.follow", "true"), ("log.showRoot", "false"), ("log.diffMerges", "off"), ("log.showSignature", "true"),
            ("core.useReplaceRefs", "true"), ("i18n.logOutputEncoding", "UTF-16"))


def cited_scope(world: World) -> tuple[Path, Path]:
    """The clone that cites `pub`, two of its Citations bad, and the store `pub` is fetched into."""
    priv = scopes_fixture(world).priv
    landed(world, priv, {CITING: "# Notes\n\nSee pub::@-1, pub::@-1.2, pub::@-9, pub::@-1.7 and pub::@-2.\n"}, "notes")
    ok(world.tessr(priv, "system", "fetch"), "fetch")
    store = priv / ".git/tessera/scopes/pub.git"
    assert world.git(store, "rev-parse", "refs/tessera/tip")
    return priv, store


def judged(world: World, clone: Path) -> tuple[int, dict]:
    result = world.tessr(clone, *CHECK)
    return result.code, result.json()


def refused(answer: tuple[int, dict]) -> set[tuple[str, str]]:
    return {(error["code"], error["location"]) for error in answer[1]["errors"]}


def end_engine(world: World, clone: Path) -> None:
    world.tessr(clone, "system", "engine", "stop")


def section_added(world: World, store: Path) -> dict[str, tuple[str, str]]:
    """By what is replaced in the store: the object git holds and the one it would give instead, in which the cited
    section exists."""
    write_lf(world.root / "there.md", spelled(ENGINE) + "\n## 7. Seventh\n\nThere.\n")
    env = {**world.env, "GIT_INDEX_FILE": str(world.root / "scope-index")}

    def git(*args: str) -> str:
        done = run_bounded(["git", *args], cwd=store, env=env, capture_output=True, encoding="utf-8")
        assert done.returncode == 0, f"git {args}: {done.stderr}"
        return done.stdout.strip()

    tip = git("rev-parse", "refs/tessera/tip")
    blob = git("hash-object", "-w", str(world.root / "there.md"))
    git("read-tree", tip)
    git("update-index", "--cacheinfo", f"100644,{blob},{FOREIGN}")
    tree = git("write-tree")
    return {"document": (git("rev-parse", f"{tip}:{FOREIGN}"), blob),
            "tree": (git("rev-parse", f"{tip}^{{tree}}"), tree),
            "commit": (tip, git("commit-tree", tree, "-m", "another tip"))}


@pytest.mark.parametrize("what", ["document", "tree", "commit"])
def test_a_replace_ref_in_a_scopes_store_hides_nothing_while_it_stands_nor_after(world, what):
    # refs: AC-draft-81b0f7-1
    priv, store = cited_scope(world)
    wanted = judged(world, priv)
    assert BAD == refused(wanted), wanted
    end_engine(world, priv)
    removed(priv / ".git/tessera/index")
    old, new = section_added(world, store)[what]
    world.git(store, "replace", old, new)
    assert "Seventh" in world.git(store, "show", f"refs/tessera/tip:{FOREIGN}"), "the replace ref shows git nothing else"
    standing = judged(world, priv)
    assert not BAD - refused(standing), f"check passes {BAD - refused(standing)} with the foreign {what} replaced"
    assert standing == wanted, f"with the foreign {what} replaced"
    world.git(store, "replace", "-d", old)
    assert judged(world, priv) == wanted, "the same engine, the replace ref gone"
    end_engine(world, priv)
    assert judged(world, priv) == wanted, "a new engine, the replace ref gone"


def test_the_settings_of_a_scopes_store_change_no_verdict(world):
    # refs: AC-draft-81b0f7-1
    priv, store = cited_scope(world)
    wanted = judged(world, priv)
    assert BAD == refused(wanted), wanted
    end_engine(world, priv)
    removed(priv / ".git/tessera/index")
    for name, value in SETTINGS:
        world.git(store, "config", name, value)
    assert judged(world, priv) == wanted, "with settings in the Scope's store"
    end_engine(world, priv)
    for name, _ in SETTINGS:
        world.git(store, "config", "--unset", name)
    assert judged(world, priv) == wanted, "a new engine, the settings gone"


def test_a_scope_that_moves_on_is_judged_at_its_new_tip(world):
    # refs: AC-draft-81b0f7-1
    """Each fetch cuts the store at another commit: what was read at the old tip is not said of the new one."""
    scopes = scopes_fixture(world)
    landed(world, scopes.priv, {CITING: "# Notes\n\nSee pub::@-1.2 and pub::@-1.7.\n"}, "notes")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    assert refused(judged(world, scopes.priv)) == {("E-CITE-SECTION", f"{CITING}:3:22")}
    landed(world, scopes.pub, {"docs/adr/@-1.md": "# @-1 — Engine\n\n## 7. Seventh\n\nThere.\n"}, "pub: other sections")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch again")
    assert refused(judged(world, scopes.priv)) == {("E-CITE-SECTION", f"{CITING}:3:5")}
