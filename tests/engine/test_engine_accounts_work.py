"""Root's commands in the user's clone cost the user no work (ADR-3.2.2, "Another account"). Root's git leaves folders in
which the user cannot write: one command of the user's then fails and another does not, by the first byte of an id, and
a mint can lose its number. So the user is told before a number is taken, and what the `next` line says is run here as
it is printed, with the user's rights alone, in a clone that holds work found nowhere else."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from support.accounts import ASIDE, PYTHON, ROOT, Accounts, lines, refused
from support.accountwork import (DENIED, TWO_REGISTRIES, UNCOMMITTED, Work, answered, copied, denied, no_ledger_moved, repair, root_works,
                                 told_in_place, told_to_copy, work)


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def texts_of_each_first_byte() -> list[str]:
    """A text for each of the 256 folders that an object's id can fall in."""
    found: dict[int, str] = {}
    at = 0
    while len(found) < 256:
        text = f"text {at}\n"
        found.setdefault(hashlib.sha1(b"blob %d\0" % len(text) + text.encode()).digest()[0], text)
        at += 1
    return list(found.values())


def lost_objects(made: Work) -> int:
    """How many of the 256 texts the user's git cannot store."""
    source = ("import subprocess, sys\nprint(sum(subprocess.run([sys.argv[1], 'hash-object', '-w', '--stdin'], "
              "input=text.encode() + b'\\n', capture_output=True).returncode != 0 for text in sys.argv[2:]))")
    argv = [text.rstrip("\n") for text in texts_of_each_first_byte()]
    return int(made.two.ok(made.two.user, PYTHON, "-I", "-c", source, made.two.git_program, *argv, cwd=made.tree))


@pytest.mark.parametrize("place", ["the clone", "a linked worktree"])
def test_a_mint_of_the_user_s_that_root_s_folders_fail_is_refused_before_it_takes_a_number(two, place):
    # refs: AC-draft-6aa761-1
    """The user mints until a mint fails, as one must while folders of root's stand in `objects/`: that one must have
    moved no Ledger, so it is refused before it takes a number."""
    made = work(two, place)
    root_works(made)
    for _ in range(12):
        before = made.ledgers(made.remote), made.ledgers(made.git_dir)
        said = two.tessr(two.user, made.tree, "mint", "dec", "The user's")
        if said.code != 0:
            break
    else:
        raise AssertionError("the premise: root's folders fail one of twelve mints of the user's")
    no_ledger_moved(made, before)
    told_in_place(made, said)


@pytest.mark.parametrize("place", ["the clone", "a linked worktree"])
def test_what_root_s_git_left_is_put_right_by_the_user_and_no_work_is_lost(two, place):
    # refs: AC-draft-6aa761-1
    made = work(two, place)
    root_works(made)
    assert lost_objects(made), "the premise: the user's git cannot store some texts"
    before = made.ledgers(made.remote), made.ledgers(made.git_dir)
    told_in_place(made, two.tessr(two.user, made.tree, "mint", "dec", "Before"))
    commit = (two.git_program, "commit", "-q", "--allow-empty", "-m", "after root")
    line = told_in_place(made, two.run(two.user, *commit, cwd=made.tree))
    no_ledger_moved(made, before)
    assert made.holds() == made.held, "a refused command changed a branch or a stash"
    two.ok(two.user, "sh", "-c", line, cwd=made.tree)
    assert made.holds() == made.held, "a branch, a stash or a commit has another id, or is gone"
    two.ok(two.user, *commit, cwd=made.tree)
    said = two.tessr(two.user, made.tree, "mint", "dec", "After")
    assert said.code == 0, said
    made.git("fetch", "-q")
    assert lost_objects(made) == 0, "the user's git still cannot store some texts"
    assert (made.tree / "uncommitted.md").read_text("utf-8") == UNCOMMITTED
    made.git("fsck", "--connectivity-only")
    for argv in (("mint", "dec", "Again"), ("sync",)):
        said = two.tessr(two.user, made.tree, *argv)
        assert b"while no other git or tessr runs" not in said.out + said.err, f"a second run names a place again: {said}"
    two.ok(two.user, *commit, cwd=made.tree)


def test_a_copy_that_fails_leaves_the_clone_as_it_was(two):
    # refs: AC-draft-6aa761-1
    """A `cp` first on `PATH` stands in for a full disk: it writes one file, then fails."""
    made = work(two)
    root_works(made)
    line = told_in_place(made, two.tessr(two.user, made.tree, "mint", "dec", "Before"))
    copied = two.open_log("copied")
    failing = two.program("full/cp", f'''for last; do :; done
mkdir -p "$last" 2>/dev/null; echo partial > "$last/partial" 2>/dev/null || echo partial > "$last"
echo "$last" >> "{copied}"; echo "cp: No space left on device" >&2; exit 1
''')
    before = made.files()
    said = two.run(two.user, "sh", "-c", line, cwd=made.tree,
                   env=two.environment(two.user, PATH=f"{failing.parent}:{two.path}"))
    assert lines(copied), f"the premise: the line runs cp: {said}"
    assert said.code == 1, f"the line stops at the failed copy: {said}"
    after = made.files()
    changed = [path for path, digest in before.items() if after.get(path) != digest]
    assert not changed, f"files moved, changed or gone after a copy that failed: {changed[:5]}"
    assert made.holds() == made.held
    line = told_in_place(made, two.tessr(two.user, made.tree, "mint", "dec", "Between"))
    two.ok(two.user, "sh", "-c", line, cwd=made.tree)
    said = two.tessr(two.user, made.tree, "mint", "dec", "After")
    assert said.code == 0 and made.holds() == made.held, said


@pytest.mark.parametrize("place", ["the clone", "a linked worktree"])
def test_what_root_s_tessr_makes_in_the_user_s_working_tree_is_the_user_s(two, place):
    # refs: AC-draft-6aa761-1
    """Root's mint made the folder of a Registry, and an Entry in one that was there. The git directory is given back to
    the user here, so that the working tree alone is judged."""
    made = work(two, place)
    root_works(made)
    two.as_root("chown", "-R", f"{two.user}:{two.user}", str(made.git_dir))
    owned = [path for path, (_, owner, *_) in two.tree(made.tree).items() if owner == ROOT and not path.startswith(".git")]
    assert not owned, f"root's in the user's working tree: {owned}"
    entry = next((made.tree / "docs/dec").glob("DEC-2*"))
    two.ok(two.user, "sh", "-c", 'echo "The user writes here." >> "$1"', "sh", str(entry))
    said = two.tessr(two.user, made.tree, "mint", "rul", "The user's ruling")
    assert said.code == 0, f"the user mints where root made the folder: {said}"


def test_what_root_s_tessr_makes_in_root_s_working_tree_is_root_s(two):
    # refs: AC-draft-6aa761-1
    """A green control on a tool that gives no file away."""
    clone = two.clone(ROOT, registries=TWO_REGISTRIES)
    assert two.tessr(ROOT, clone, "mint", "rul", "Root's").code == 0
    tree = two.tree(clone / "docs")
    assert any(path.startswith("rul/") for path in tree) and {owner for _, owner, *_ in tree.values()} == {ROOT}, tree


# -- a file that the system denies ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("what", DENIED)
def test_what_the_system_denies_is_no_damage_and_is_not_remembered(two, what):
    # refs: AC-draft-6aa761-1
    made = work(two)
    path = denied(made, what)
    before = made.ledgers(made.remote), made.ledgers(made.git_dir)
    said = two.tessr(two.user, made.tree, *DENIED[what])
    no_ledger_moved(made, before)
    told_to_copy(made, said, path)
    running = two.engines()
    two.as_root("chown", f"{two.user}:{two.user}", str(path))
    said = two.tessr(two.user, made.tree, *DENIED[what])
    own = said.code == 1 and b"DEC-999" in said.err if "default" in DENIED[what] else said.code == 0
    assert own, f"the user's own answer, once the user can read it: {said}"
    assert set(running) <= set(two.engines()), "the engine that refused is the one that answers"


@pytest.mark.parametrize("what", DENIED)
def test_the_copy_holds_all_that_the_clone_alone_holds(two, what):
    # refs: AC-draft-6aa761-1
    """The user runs both commands as printed, then does what a further `next` says, the fetch of an object."""
    made = work(two)
    made.git("tag", "kept")
    made.git("notes", "add", "-m", "kept", "HEAD")
    two.write(two.user, made.tree / "staged.md", "Staged.\n")
    made.git("add", "staged.md")
    two.write(two.user, made.git_dir / "info/exclude", "ignored.md\n")
    two.write(two.user, made.tree / "ignored.md", "Ignored.\n")
    path = denied(made, what)
    told = told_to_copy(made, two.tessr(two.user, made.tree, *DENIED[what]), path)
    two.kill_engines()
    server, files = made.git("ls-remote", "origin"), made.files()
    copied(made, told, code=what != "a Registry's folder")
    there = told.there
    assert (made.files(), made.git("ls-remote", "origin")) == (files, server), "the clone or the remote has changed"

    def git(cwd: Path, *argv: str) -> str:
        return two.ok(two.user, two.git_program, *argv, cwd=cwd)

    said = answered(two, there, "check", "--tree", "default")
    assert said.code == 1 and b"DEC-999" in said.err, f"the user's own answer, in the copy: {said}"
    for asked in (("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/tags", "refs/notes"), ("stash", "list", "--format=%H"),
                  ("diff", "--cached", "--name-only"), ("config", "--local", "--list")):
        assert git(there, *asked) == made.git(*asked), f"git {' '.join(asked)}, in the copy"
    for name in ("uncommitted.md", "ignored.md", ".git/hooks/pre-commit"):
        assert (there / name).read_bytes() == (made.tree / name).read_bytes(), name
    git(there, "commit", "-q", "-m", "in the copy")
    said = two.tessr(two.user, there, "mint", "rul", "In the copy")
    assert said.code == 0 and b"RUL-2" in said.out, f"the number after the last one granted: {said}"


@pytest.mark.parametrize("name", ["packed-refs", "HEAD", "config", "index", "logs/refs/stash", "refs/heads/aside"])
def test_no_copy_is_offered_where_it_would_hide_a_loss(two, name):
    # refs: AC-draft-6aa761-1
    made = work(two)
    if name == "packed-refs":
        made.git("pack-refs", "--all")
    path = made.git_dir / name
    two.as_root("sh", "-c", 'test -f "$1" && chown 0:0 "$1" && chmod 0600 "$1"', "sh", str(path))
    before, wrong = (made.ledgers(made.remote), made.ledgers(made.git_dir)), []
    for argv in (("check",), ("mint", "dec", "Lost")):
        said = two.tessr(two.user, made.tree, *argv)
        try:
            refused(said, found=(str(path), "root"), code="E-GIT", following=(
                f"commit nothing here, nor in a copy: {path} holds what only this clone has, and only root can read it. "
                "Once your account can read it, run the command again"))
        except AssertionError as error:
            wrong.append(f"--- {argv[0]}: {error}")
    no_ledger_moved(made, before)
    assert not wrong, "\n".join(wrong)
    two.as_root("chown", f"{two.user}:{two.user}", str(path))
    assert two.tessr(two.user, made.tree, "check").code == 0, "answered once the user can read it"


# -- root repairs nothing in another account's clone ---------------------------------------------------------------------

@pytest.mark.parametrize("damage", ["an empty object", "a link in the place of a folder", "a pipe in the place of the log"])
def test_root_has_the_owner_repair_the_user_s_clone(two, damage):
    # refs: AC-draft-6aa761-1
    """Root's `next` is the usual line after `have <owner> run this: `. The user's own command says the first; the two
    others are what root reads in a clone of its own (`test_engine_accounts_files.py`)."""
    made = work(two)
    asked = ("check", "--tree", "default")
    denied(made, "an object")
    blob = made.git("rev-parse", "origin/main:docs/dec/DEC-1.md")
    file, runtime = made.git_dir / "objects" / blob[:2] / blob[2:], made.git_dir / "tessera"
    two.as_root("chown", f"{two.user}:{two.user}", str(file))
    have = f"have {two.user} run this: "
    if damage == "an empty object":
        two.ok(two.user, "sh", "-c", 'chmod u+w "$1" && : > "$1"', "sh", str(file))
        usual = refused(two.tessr(two.user, made.tree, *asked), code="E-GIT")
        two.kill_engines()
        two.ok(two.user, "rm", "-rf", str(runtime))
        said = two.tessr(ROOT, made.tree, *asked)
        assert refused(said, code="E-GIT") == have + usual
        two.ok(two.user, "rm", str(file))  # the line says to delete it first, then names the fetch, tested on its own
        two.ok(two.user, two.git_program, "-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "--no-tags",
               "--no-write-fetch-head", "origin", blob, cwd=made.tree)
    elif damage == "a link in the place of a folder":
        place, elsewhere = runtime / "index", two.root / f"clones-{two.user}/elsewhere"
        two.ok(two.user, "sh", "-c", 'mkdir "$2" && rm -rf "$1" && ln -s "$2" "$1"', "sh", str(place), str(elsewhere))
        said = two.tessr(ROOT, made.tree, *asked)
        assert two.tree(elsewhere) == {}, "root's tessr wrote through the user's link"
        told = refused(said, found=str(place))
        assert told.startswith(f"{have}make ") and told.endswith(" a folder of the clone, not a link, then run the command again")
        two.ok(two.user, "sh", "-c", 'rm "$1" && mkdir "$1"', "sh", str(place))
    else:
        place = runtime / "engine.log"
        two.ok(two.user, "sh", "-c", 'rm -f "$1" && mkfifo "$1"', "sh", str(place))
        said = two.tessr(ROOT, made.tree, *asked, seconds=10)
        told = refused(said, found="engine.log")
        usual = ASIDE.fullmatch(told.removeprefix(have))
        assert told.startswith(have) and usual is not None, told
        two.ok(two.user, "sh", "-c", f"mv {usual[1]} moved-aside", cwd=made.tree)
    two.kill_engines()
    said = two.tessr(ROOT, made.tree, *asked)
    assert said.code == 1 and b"DEC-999" in said.err, f"root is answered once the owner has repaired: {said}"


# -- the line that brings an object --------------------------------------------------------------------------------------

OLD_PACKS = """cd "$1" && for at in $(seq 60); do
  echo "$at" | git hash-object -w --stdin | git pack-objects -q objects/pack/pack > /dev/null || exit 1
done
git for-each-ref --format='%(objectname)' refs/heads | git pack-objects -q --revs objects/pack/pack > /dev/null
git prune-packed -q && find objects/pack -type f -exec touch -t 201601010000 {} +
echo 1111111111111111111111111111111111111111 > refs/heads/lacks
"""


@pytest.mark.parametrize("git", ["the newest git", "git 2.34.1"])
def test_the_line_that_fetches_from_a_folder_with_no_refs_loses_no_object(two, git):
    # refs: AC-draft-6aa761-1
    """To git, the clone's objects are reached from nothing there. Its upkeep after a fetch, due past 50 packs, deletes such
    objects once they are two weeks old: the control runs the same line without the word that forbids it."""
    made = work(two)
    first, program = made.clone.parent / "first", two.git_program
    if git == "git 2.34.1":
        program = two.released_git("2.34.1") or pytest.skip("no git 2.34.1 on this machine: TESSERA_TESTS_RELEASED_GITS names none")
    env = two.environment(two.user, PATH=f"{Path(program).parent}:{two.path}", GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="gc.autoDetach",
                          GIT_CONFIG_VALUE_0="false")
    two.write(two.user, first / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nIt cites DEC-999.\n")
    for argv in (("add", "docs/dec/DEC-1.md"), ("commit", "-q", "-m", "cites"), ("push", "-q", "origin", "main")):
        two.ok(two.user, two.git_program, *argv, cwd=first)
    made.git("-c", "fetch.unpackLimit=1000", "fetch", "-q")
    blob = made.git("rev-parse", "origin/main:docs/dec/DEC-1.md")
    two.ok(two.user, "rm", str(made.git_dir / "objects" / blob[:2] / blob[2:]))
    two.ok(two.user, "sh", "-c", OLD_PACKS, "sh", str(made.git_dir), env=env)

    def objects(clone: Path) -> set[str]:
        said = two.ok(two.user, str(program), "cat-file", "--batch-all-objects", "--batch-check=%(objectname)", cwd=clone, env=env)
        return set(said.splitlines())

    said = two.tessr(two.user, made.clone, "check", "--tree", "default", env=env)
    two.kill_engines()
    line = repair(said)
    assert line is not None and "no-refs" in line, f"the premise: a line that fetches apart from the refs: {said}"
    held = objects(made.clone)
    packs = [path for path in two.tree(made.git_dir / "objects/pack") if path.endswith(".pack")]
    assert len(packs) > 60 and blob not in held and made.git("rev-parse", "HEAD") in held, f"the premise: {len(packs)} packs"
    copy = made.clone.with_name("control")
    two.ok(two.user, "cp", "-a", str(made.clone), str(copy))
    done = two.run(two.user, "sh", "-c", line, cwd=made.clone, env=env)
    assert done.code == 0, f"the line, as printed: {line}\n{done}"
    lost = held - objects(made.clone)
    assert not lost, f"{len(lost)} of {len(held)} objects are gone"
    said = two.tessr(two.user, made.clone, "check", "--tree", "default", env=env)
    assert said.code == 1 and b"DEC-999" in said.err, f"answered once the object is there: {said}"
    if git == "git 2.34.1":
        clone, copied_to = (str(path).replace("'", "'\"'\"'") for path in (made.clone, copy))
        control = line.replace(" --no-auto-maintenance", "").replace(clone, copied_to)
        assert control != line and str(clone) not in control, control
        two.run(two.user, "sh", "-c", control, cwd=copy, env=env)
        assert held - objects(copy), "the control: without that word, git deletes objects of the clone"
