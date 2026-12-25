"""`tessr check` refuses what it must whatever stands in the clone: a view of its objects that something else wrote, settings and replace refs in the clone and in a Scope's store. Through the command line."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from support.hiding import NAME_GONE, NO_SECTION, NOTHING_CITED, UNKNOWN, hiding_fixture
from support.scopes import CITING, landed, scopes_fixture
from support.view import ok
from support.world import LONG_PATHS, World, index_root, removed, run_bounded, write_lf

COMMANDS = (("check", "--tree", "default"), ("find", "spec", "body", "--tree", "default"),
            ("brief", "SPEC-1", "--tree", "default"))
SETTINGS = {"log.follow": "true", "log.showRoot": "false", "log.diffMerges": "off", "log.showSignature": "true",
            "i18n.commitEncoding": "ISO-8859-1", "i18n.logOutputEncoding": "ISO-8859-1", "diff.ignoreSubmodules": "all",
            "core.useReplaceRefs": "true", "blame.showRoot": "true", "diff.algorithm": "histogram"}


def answers(world: World, repo: Path) -> dict[str, tuple[int, dict]]:
    found = {}
    for command in COMMANDS:
        result = world.tessr(repo, *command, "--json")
        found[command[0]] = (result.code, result.json())
    return found


def refused(answer: tuple[int, dict]) -> set[tuple[str, str]]:
    return {(error["code"], error["location"]) for error in answer[1].get("errors", [])}


def end_engine(world: World, repo: Path) -> None:
    world.tessr(repo, "system", "engine", "stop")


def as_expected(found: dict, wanted: dict, when: str) -> None:
    missed = refused(wanted["check"]) - refused(found["check"])
    assert not missed, f"check, {when}, passes {sorted(missed)}"
    for command, answer in wanted.items():
        assert found[command] == answer, f"{command}, {when}"


# -- where the view lies ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("length", [130, 180])
def test_a_clone_at_a_long_path_answers(world, length):
    # refs: ADR-29.2.5
    """Git for Windows ends with `'$GIT_DIR' too big` once that variable holds more than 220 characters, and a view lies
    83 characters below its clone. The first length is short enough for the clone, and not for the store of a Scope."""
    fixture = scopes_fixture(world)
    repo = world.root / ("r" * max(length - len(str(world.root)) - 1, 4))
    world.git(world.root, "clone", "-q", *LONG_PATHS, str(fixture.priv_remote), str(repo))
    world.clones.append(repo)
    assert len(str(repo)) >= length, repo
    ok(world.tessr(repo, "system", "fetch"), "the fetch of the Scope")
    result = world.tessr(repo, "check", "--tree", "default", "--json")
    assert "E-GIT" not in result.out + result.err, result


# -- a view that another wrote -----------------------------------------------------------------------------------


def views(repo: Path) -> list[Path]:
    """The object views of `repo`: the directories under `.git/tessera/view` that hold a `HEAD` (ADR-29.2.5)."""
    return sorted(path.parent for path in (repo / ".git/tessera/view").rglob("HEAD"))


def test_a_view_changed_while_no_engine_ran_is_not_trusted(world):
    # refs: AC-draft-81b0f7-1
    """With no engine running, each view of a clone cut behind nothing it reads gets a setting, loses its `shallow` and
    gains a replace ref over the cited document that says the bad Citations are none. The next check has an index emptied
    of what the first read, so it asks git again."""
    repo = hiding_fixture(world)
    wanted = answers(world, repo)
    assert {UNKNOWN, NO_SECTION, NAME_GONE} <= refused(wanted["check"])
    cut = repo / ".git/shallow"
    write_lf(cut, world.git(repo, "rev-list", "--max-parents=0", "HEAD").split()[0] + "\n")
    short = answers(world, repo)
    end_engine(world, repo)
    bad = world.git(repo, "rev-parse", "HEAD:docs/bad.md")
    write_lf(world.root / "nothing.md", NOTHING_CITED)
    nothing = world.git(repo, "hash-object", "-w", str(world.root / "nothing.md"))
    found = views(repo)
    assert found, "no view of the clone's objects under .git/tessera/view"
    assert any((view / "shallow").exists() for view in found)
    for view in found:
        config = view / "config"
        config.write_bytes(config.read_bytes() + b"[log]\n\tfollow = true\n\tshowRoot = false\n[user]\n\tname = planted\n")
        (view / "shallow").unlink(missing_ok=True)
        write_lf(view / "packed-refs", f"# pack-refs with: peeled fully-peeled sorted \n{nothing} refs/replace/{bad}\n")
    misled = run_bounded(["git", "cat-file", "blob", bad], cwd=found[0], capture_output=True, env={
        **world.env, "GIT_DIR": str(found[0]), "GIT_OBJECT_DIRECTORY": str(repo / ".git/objects")})
    assert misled.stdout == NOTHING_CITED.encode(), "the planted view hides nothing from git"
    removed(repo / ".git/tessera/index")
    as_expected(answers(world, repo), short, "with a view that something else changed")
    left = [str(view) for view in views(repo) if (view / "packed-refs").exists()
            or b"planted" in (view / "config").read_bytes()]
    assert left == [], left
    cut.unlink()
    as_expected(answers(world, repo), wanted, "once the clone is whole")


# -- two clones, one with everything that misleads git -------------------------------------------------------------


def spoiled(world: World, repo: Path, cited: str) -> Callable[[], None]:
    """Settings, a replace ref over the document `cited` and one over the commit before the tip, written in `repo` (a
    clone or a store); what takes them away."""
    tip = world.git(repo, "rev-parse", "refs/tessera/tip" if repo.name.endswith(".git") else "HEAD")
    document = world.git(repo, "rev-parse", f"{tip}:{cited}")
    write_lf(world.root / "other.md", "# Nothing at all\n")
    blob = world.git(repo, "hash-object", "-w", str(world.root / "other.md"))
    commits = world.git(repo, "rev-list", tip).split()
    commit = commits[min(1, len(commits) - 1)]
    root = world.git(repo, "commit-tree", world.git(repo, "rev-parse", f"{tip}^{{tree}}"), "-m", "a root")
    for name, value in SETTINGS.items():
        world.git(repo, "config", name, value)
    for old, new in ((document, blob), (commit, root)):
        world.git(repo, "replace", old, new)

    def undone() -> None:
        for old in (document, commit):
            world.git(repo, "replace", "-d", old)
        for name in SETTINGS:
            world.git(repo, "config", "--unset", name)

    return undone


def test_settings_and_replace_refs_change_no_record_and_no_key(world):
    # refs: AC-draft-81b0f7-1
    """A clone at one path and its copy at another, whose configuration and whose Scope's store hold settings and
    replace refs: their indexes hold the same records, byte for byte, under the same keys, and they answer alike."""
    plain = scopes_fixture(world).priv
    landed(world, plain, {CITING: "# Notes\n\nSee pub::@-1, pub::@-1.2, pub::@-9 and pub::@-1.7.\n"}, "notes")
    ok(world.tessr(plain, "system", "fetch"), "fetch")
    end_engine(world, plain)
    removed(plain / ".git/tessera/index")
    other = world.root / "elsewhere" / "deeper"
    shutil.copytree(plain, other, symlinks=True)
    world.clones.append(other)
    foreign = world.git(plain / ".git/tessera/scopes/pub.git", "ls-tree", "-r", "--name-only", "refs/tessera/tip",
                        "docs/adr").split()[0]
    undo = [spoiled(world, other, CITING), spoiled(world, other / ".git/tessera/scopes/pub.git", foreign)]
    asked = (("check", "--fetched", "--json"), ("check", "--tree", "HEAD", "--fetched", "--json"),
             ("system", "graph", "--tree", "default", "--json"), ("status", "--json"))

    def judged(repo: Path) -> list[tuple[int, str]]:
        return [(result.code, result.out) for result in (world.tessr(repo, *command) for command in asked)]

    def records(repo: Path) -> dict[str, bytes]:
        root = index_root(repo)
        return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.glob("*/*.json")}

    wanted, found = judged(plain), judged(other)
    assert "E-CITE-UNKNOWN" in wanted[0][1] and "E-CITE-SECTION" in wanted[0][1]
    assert found == wanted
    end_engine(world, plain)
    end_engine(world, other)
    one, two = records(plain), records(other)
    assert {"citations", "nodes", "scope"} <= {name.split("/")[0] for name in one}, sorted(one)
    assert set(one) == set(two), sorted(set(one) ^ set(two))
    assert [name for name in one if one[name] != two[name]] == []
    for step in undo:
        step()
    assert judged(other) == wanted, "with the settings and the replace refs taken away, the index kept"
