"""An engine left running while the history it read is cut, cut elsewhere, and made whole (ADR-29.2.5): at each step it
answers as an engine with an empty Derived index. And a view is there whole or not at all."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from support.cuts import CUTS, cold, judged, varied
from support.hiding import hiding_fixture, whole_clone
from support.hint import unhurried_hint
from support.identity import PLAN, RETITLED, write
from support.lacking import asked_of_the_door, forgotten
from support.scopes import CITING, PREFIX, landed, scopes_fixture
from support.view import ok
from support.world import WAIT_SECONDS, World, removed, run_bounded, write_lf

from tessr.foundation import gitio, objectview
from tessr.foundation.gitio import Git
from tessr.registries import ledger

HINT = b'{"hook_event_name": "UserPromptSubmit", "prompt": "what does SPEC-1.4.1 say of Notes, and what is a Ledger?"}'


def hinted(world: World, repo: Path) -> tuple[int, str]:
    """The Prompt hint, asked until the engine has read the tree's documents, which it does beside its answers."""
    until = time.monotonic() + WAIT_SECONDS
    while True:
        hint = world.tessr(repo, "system", "hint", "--hook", "claude-code", env=unhurried_hint(world), stdin=HINT)
        if "still reading" not in hint.out:
            return hint.code, hint.out
        assert time.monotonic() < until, hint


def asked(world: World, repo: Path) -> dict:
    return {**judged(world, repo), ("hint",): hinted(world, repo)}


def cold_asked(world: World, repo: Path) -> dict:
    """What an engine that starts with an empty index answers, the prompt hint included."""
    found = cold(world, repo)
    forgotten(world, repo)
    hint = hinted(world, repo)
    forgotten(world, repo)
    return {**found, ("hint",): hint}


@pytest.mark.parametrize("engine", ["left running", "ended"])
@pytest.mark.parametrize("whose", ["the Default branch's", "a Ledger's"])
@pytest.mark.parametrize("cut", CUTS)
def test_one_id_then_another_then_none_answers_as_an_empty_index(world, cut, whose, engine):
    # refs: AC-draft-81b0f7-1
    """The two ids have one length, so the cut's file changes its bytes alone."""
    repo, start = varied(world)
    of = start if whose == "the Default branch's" else "refs/tessera/alloc/global"
    first, second = world.git(repo, "rev-list", "-n", "2", of).split() if whose == "a Ledger's" else \
        (world.git(repo, "rev-parse", "HEAD"), start)
    line = repo / ".git" / cut
    states = [f"{first}\n", f"{second}\n", None]

    def put(state: str | None) -> None:
        line.parent.mkdir(exist_ok=True)
        line.unlink(missing_ok=True) if state is None else write_lf(line, state)

    wanted = []
    for state in states:
        put(state)
        wanted.append(cold_asked(world, repo))
    assert wanted[0] != wanted[2] or whose == "a Ledger's", "the first cut changes no answer: the fixture proves nothing"
    forgotten(world, repo)
    for at, state in enumerate(states):
        put(state)
        found = asked(world, repo)
        differ = [" ".join(argv) for argv in wanted[at] if found[argv] != wanted[at][argv]]
        assert differ == [], f"at step {at}, {cut} holding {state!r}"
        if engine == "ended":
            world.tessr(repo, "system", "engine", "stop")


@pytest.mark.parametrize("cut", CUTS)
def test_the_prefixes_a_ledger_owns_are_read_again_once_its_history_is_whole(world, monkeypatch, cut):
    # refs: AC-draft-81b0f7-1
    """Two requests of one process, as an engine left running serves them. The Ledger's newest act retires an Entry,
    which owns no prefix: cut there, the Ledger owns none. Two Ledgers that record one prefix are judged by this."""
    pub = scopes_fixture(world).pub
    ok(world.tessr(pub, "system", "fetch"), "fetch")
    head = world.git(pub, "for-each-ref", "--format=%(objectname)", "refs/tessera/fetched/origin/adr")
    assert head, "the clone holds no Ledger"
    world.sandbox_this_process(monkeypatch)
    git, line = Git(pub), pub / ".git" / cut
    line.parent.mkdir(exist_ok=True)

    def owned() -> frozenset[str]:
        return gitio.serve(lambda: ledger.owned_prefixes(git, head))

    write_lf(line, f"{head}\n")
    assert owned() == frozenset()
    line.unlink()
    assert owned() == {PREFIX}
    write_lf(line, f"{head}\n")
    assert owned() == frozenset()


def test_a_request_that_makes_the_clone_whole_reads_it_whole(world, monkeypatch):
    # refs: AC-draft-81b0f7-1
    source = hiding_fixture(world)
    count = int(world.git(source, "rev-list", "--count", "HEAD"))
    repo = whole_clone(world, source, "cut", 1)
    tip = world.git(repo, "rev-parse", "HEAD")
    world.sandbox_this_process(monkeypatch)
    git = Git(repo)

    def request() -> tuple[int, int, int]:
        def commits() -> int:
            return len(git.check("rev-list", tip).text.split())

        before, again = commits(), commits()
        git.check("fetch", "-q", "--unshallow", gitio.Repository("origin"))
        return before, again, commits()

    assert gitio.serve(request) == (1, 1, count)


def test_an_empty_shallow_makes_a_clone_shallow(world):
    # refs: AC-draft-81b0f7-1
    """As git says of it: `git rev-parse --is-shallow-repository`."""
    repo = hiding_fixture(world)
    wanted = judged(world, repo)
    check = ("check", "--tree", "default", "--json")
    assert "E-CHECK-SHALLOW" not in wanted[check][1]
    (repo / ".git/shallow").write_bytes(b"")
    assert world.git(repo, "rev-parse", "--is-shallow-repository") == "true"
    assert "E-CHECK-SHALLOW" in judged(world, repo)[check][1]
    (repo / ".git/shallow").unlink()
    assert judged(world, repo) == wanted


def test_a_replace_ref_after_the_horizon_cuts_nothing(world):
    # refs: AC-draft-81b0f7-1
    repo, start = varied(world)
    write_lf(repo / ".git/shallow", f"{start}\n")
    wanted = judged(world, repo)
    forgotten(world, repo)
    tip = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "replace", tip, world.git(repo, "commit-tree", f"{tip}^{{tree}}", "-p", f"{tip}^", "-m", "again"))
    assert judged(world, repo) == wanted


def test_a_view_of_a_scope_s_store_that_another_wrote_is_not_trusted(world):
    # refs: AC-draft-81b0f7-1
    """With no engine running, each view of the store gets a replace ref that gives the cited document the text of the
    citing one's needs, and the index is emptied. The bad citations of the Scope are refused all the same."""
    repo = scopes_fixture(world).priv
    landed(world, repo, {CITING: "# Notes\n\nSee pub::@-1, pub::@-1.2, pub::@-9 and pub::@-1.7.\n"}, "notes")
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    asks = ("check", "--fetched", "--tree", "default", "--json")
    wanted = world.tessr(repo, *asks)
    assert "E-CITE-SECTION" in wanted.out, wanted
    forgotten(world, repo)
    store = repo / ".git/tessera/scopes/pub.git"
    views = [path.parent for path in (store / "tessera/view").rglob("HEAD")]
    assert views, "no view in the Scope's store"
    line = world.git(store, "ls-tree", "-r", "refs/tessera/tip", "docs/adr").splitlines()[0].split()
    text = world.git(store, "cat-file", "blob", line[2]) + "\n\n## 7. There after all\n\nBody.\n\n## 7 There after all\n\nBody.\n"
    write_lf(world.root / "other.md", text)
    other = world.git(store, "hash-object", "-w", str(world.root / "other.md"))
    for view in views:
        write_lf(view / "packed-refs", f"# pack-refs with: peeled fully-peeled sorted \n{other} refs/replace/{line[2]}\n")
    shown = run_bounded(["git", "cat-file", "blob", line[2]], cwd=store, capture_output=True, env={
        **world.env, "GIT_DIR": str(views[0]), "GIT_OBJECT_DIRECTORY": str(store / "objects")}).stdout
    assert b"There after all" in shown, "the planted view hides nothing from git"
    found = world.tessr(repo, *asks)
    assert (found.code, found.out) == (wanted.code, wanted.out)
    assert not list((store / "tessera/view").rglob("packed-refs"))


@pytest.mark.parametrize("what", ["a file", "a link to a folder"])
def test_whatever_stands_in_the_place_of_the_views_the_engine_answers(world, what):
    # refs: AC-draft-81b0f7-1
    repo = hiding_fixture(world)
    wanted = judged(world, repo)
    forgotten(world, repo)
    folder, kept = repo / ".git/tessera/view", world.root / "kept"
    removed(folder)
    kept.mkdir()
    write_lf(kept / "mine.md", "kept\n")
    write_lf(folder, "x\n") if what == "a file" else folder.symlink_to(kept, target_is_directory=True)
    assert judged(world, repo) == wanted
    assert folder.is_dir() and not folder.is_symlink()
    assert [path.name for path in kept.iterdir()] == ["mine.md"], "the folder that the link names was touched"


def test_an_engine_that_does_not_get_the_lock_leaves_the_views_as_they_are(world):
    # refs: AC-draft-81b0f7-1
    """While one engine serves the clone, a second is started, and `shallow` holds bytes that no view has yet. The second
    ends without the lock: it wrote no view and deleted none. Started once the first has ended, the same command deletes
    what it finds and writes that view."""
    repo = hiding_fixture(world)
    judged(world, repo)
    folder = repo / ".git/tessera/view"
    write_lf(folder / "planted", "of the test\n")
    write_lf(repo / ".git/shallow", world.git(repo, "rev-list", "--max-parents=0", "HEAD") + "\n")

    def files() -> dict[str, bytes]:
        return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}

    before = files()
    assert len(before) > 1, "the first engine wrote no view"
    with open(world.root / "second.log", "wb") as log:
        second = subprocess.Popen([sys.executable, "-m", "tessr.engine.engine", "--repo", str(repo)], cwd=repo,
                                  env=world.env, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        assert second.wait(WAIT_SECONDS) == 1, "the second engine served the clone"
    assert b"another engine already serves" in (world.root / "second.log").read_bytes()
    assert files() == before
    world.tessr(repo, "system", "engine", "stop")
    assert (folder / "planted").exists(), "an engine that ends deletes the views: the next start proves nothing"
    judged(world, repo)
    after = files()
    assert "planted" not in after and any(name.endswith("/shallow") for name in after), sorted(after)


def test_a_view_is_there_whole_or_not_at_all(world):
    # refs: AC-draft-81b0f7-1
    """One thread is held as it writes the last file of a view that is not there yet, and seven ask for that view
    meanwhile: each finds every file. Were the view written in its place, they would find it with a file missing."""
    repo = hiding_fixture(world)
    write_lf(repo / ".git/shallow", world.git(repo, "rev-list", "--max-parents=0", "HEAD") + "\n")
    store = Git(repo).store()
    held, go = threading.Event(), threading.Event()

    def slow(event: str, args: tuple) -> None:
        """The first file `shallow` opened below a view's folder waits, whichever function writes it."""
        if event == "open" and not held.is_set() and isinstance(args[0], str | os.PathLike):
            path = Path(os.fsdecode(args[0]))
            if "shallow" in path.name and "view" in path.parts:
                held.set()
                go.wait(60)

    sys.addaudithook(slow)
    found: list[set[str]] = []

    def ask() -> None:
        view = objectview.current(store)
        found.append({path.relative_to(view.path).as_posix() for path in view.path.rglob("*") if path.is_file()})

    first = threading.Thread(target=ask)
    first.start()
    assert held.wait(60), "no view was written"
    others = [threading.Thread(target=ask) for _ in range(7)]
    for thread in others:
        thread.start()
    for thread in others:
        thread.join(60)
    go.set()
    first.join(60)
    assert found == [{"HEAD", "config", "shallow"}] * 8, found


def test_a_folder_beside_a_file_of_its_name_is_read_where_git_puts_it(world):
    # refs: AC-draft-81b0f7-1
    """In a tree of git `a.md` comes before the folder `a`, as `a/`. A section is retitled after each of three files
    cited it; each file is then edited below its citation, which git still credits to the older commit. So each citation
    is refused, staged as well as once committed. A tree out of git's order would credit the judged commit with it."""
    repo = hiding_fixture(world)
    world.git(repo, "reset", "-q", "--hard", "HEAD~2")
    paths = ("docs/a/one.md", "docs/a.md", "docs/a-b.md")
    write(repo, dict.fromkeys(paths, PLAN))
    world.commit_all(repo, "a beside a.md")
    write(repo, {"docs/spec/SPEC-1.md": RETITLED})
    world.commit_all(repo, "a section retitled")
    write(repo, dict.fromkeys(paths, PLAN + "One line more.\n"))
    world.git(repo, "add", "-A")

    def refused(tree: str) -> set[str]:
        errors = world.tessr(repo, "check", "--tree", tree, "--json").json()["errors"]
        return {error["location"] for error in errors if error["code"] == "E-CITE-IDENTITY"}

    staged = refused("staged")
    assert {f"{path}:3:5" for path in paths} <= staged, staged
    world.git(repo, "commit", "-q", "--no-verify", "-m", "landed")
    assert refused("HEAD") == staged


def test_a_name_resolves_to_nothing_in_the_view(world):
    # refs: AC-draft-81b0f7-1
    """A ref's name is no question of the object reader."""
    repo = hiding_fixture(world)
    assert asked_of_the_door(world, repo, ["HEAD", "main"]) == ["E-ENGINE-INTERNAL"] * 2
