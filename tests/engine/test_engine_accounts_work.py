"""Root's commands in the user's clone cost the user no work (ADR-3.2.2, "Another account"). Root's git leaves folders in
which the user cannot write: one command of the user's then fails and another does not, by the first byte of an id, and
a mint can lose its number. So the user is told before a number is taken, and what the `next` line says is run here as
it is printed, with the user's rights alone, in a clone that holds work found nowhere else."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.accounts import ASIDE, IN_PLACE, PYTHON, ROOT, Accounts, lines, refused
from support.environment import REGISTRIES

TWO_REGISTRIES = REGISTRIES.replace("[mcp]", """[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "directory"
path = "docs/rul"

[mcp]""")
UNCOMMITTED = "Found nowhere else.\n"
NEW_CLONE = ("save first what only this clone holds. Clone the repository again beside it, then from here: "
             "GIT_ALTERNATE_OBJECT_DIRECTORIES=<new clone>/.git/objects git push <new clone> "
             "'refs/heads/*:refs/heads/old/*', adding 'stash@{<n>}:refs/heads/old/stash-<n>' for each stash. Copy your "
             "uncommitted files, then work in the new clone")
DIGESTS = """import hashlib, json, os, sys
out = {}
for folder, _, files in os.walk(sys.argv[1]):
    for name in files:
        path = os.path.join(folder, name)
        if not os.path.islink(path):
            with open(path, "rb") as file:
                out[os.path.relpath(path, sys.argv[1])] = hashlib.sha256(file.read()).hexdigest()
print(json.dumps(out))
"""


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


@dataclass
class Work:
    """The user's clone that root's commands run in, the tree the user works in, and what must be there at the end."""

    two: Accounts
    clone: Path
    tree: Path
    remote: Path
    held: str

    @property
    def git_dir(self) -> Path:
        return self.clone / ".git"

    def git(self, *argv: str) -> str:
        return self.two.ok(self.two.user, self.two.git_program, *argv, cwd=self.tree)

    def holds(self) -> str:
        """Each branch, each stash and the tip of the working tree, by its id."""
        return "\n".join((self.git("for-each-ref", "refs/heads"), self.git("stash", "list", "--format=%H"),
                          self.git("rev-parse", "HEAD")))

    def remote_given_back(self) -> None:
        """What root pushed is the user's in the remote, as on a server, which writes with one account."""
        self.two.as_root("chown", "-R", f"{self.two.user}:{self.two.user}", str(self.remote))

    def ledgers(self, where: Path) -> str:
        return self.two.as_root(self.two.git_program, "-c", "safe.directory=*", "--git-dir", str(where), "for-each-ref",
                                "--format=%(refname) %(objectname)", "refs/tessera")

    def files(self) -> dict[str, str]:
        """The SHA-256 of each file of the git directory, what lies under `tessera/` aside."""
        found = json.loads(self.two.script_as_root(DIGESTS, str(self.git_dir)))
        return {path: digest for path, digest in found.items() if not path.startswith("tessera")}


def work(two, place: str = "the clone") -> Work:
    """A clone that never fetched its ledgers, whose path holds a space and a quote, with the commit hook; a commit, a
    branch and two stashes that were never pushed, and an uncommitted file. Its remote has a new commit. The user works
    in the clone itself, or in a linked worktree."""
    first = two.clone(two.user, "first", registries=TWO_REGISTRIES)
    remote, clone = first.parent / "first.git", first.parent / "it's a clone"
    git = two.git_program

    def run(cwd: Path, *argv: str) -> None:
        two.ok(two.user, git, *argv, cwd=cwd)

    run(first.parent, "clone", "-q", f"file://{remote}", str(clone))
    for text in ("one", "two"):
        two.write(two.user, clone / "stashed.md", f"Stash {text}.\n")
        run(clone, "stash", "push", "-q", "-u", "-m", text)
    tree = clone
    if place != "the clone":
        tree = clone.with_name("it's linked")
        run(clone, "worktree", "add", "-q", "-b", "linked", str(tree))
    run(tree, "branch", "aside")
    two.write(two.user, tree / "committed.md", "Never pushed.\n")
    run(tree, "add", "committed.md")
    run(tree, "commit", "-q", "-m", "never pushed")
    assert two.tessr(two.user, clone, "setup", "hooks").code == 0
    two.kill_engines()
    two.ok(two.user, "rm", "-rf", str(clone / ".git/tessera"))
    two.write(two.user, tree / "uncommitted.md", UNCOMMITTED)
    two.write(two.user, first / "new.md", "New on the remote.\n")
    for argv in (("add", "new.md"), ("commit", "-q", "-m", "new"), ("push", "-q", "origin", "main")):
        run(first, *argv)
    refs = two.ok(two.user, git, "for-each-ref", "refs/tessera", cwd=clone)
    for ref in (line.split()[-1] for line in refs.splitlines()):
        run(clone, "update-ref", "-d", ref)
    two.trusts(clone, tree, remote)
    made = Work(two, clone, tree, remote, "")
    made.held = made.holds()
    return made


def root_works(made: Work) -> None:
    """Root's `check`, a mint in each Registry and a fetch, its engine ended. The user has the folder `tessera/` of
    the git directory back, or of the worktree's: its own way out is tested where it is alone."""
    two = made.two
    for argv in (("check",), ("mint", "dec", "Root's decision"), ("mint", "rul", "Root's ruling"), ("system", "fetch")):
        said = two.tessr(ROOT, made.tree, *argv)
        assert said.code == 0, f"root's {' '.join(argv)}: {said}"
    two.kill_engines()
    made.remote_given_back()
    two.as_root("find", str(made.git_dir), "-name", "tessera", "-type", "d", "-not", "-path", "*/refs/*", "-not", "-path",
                "*/logs/*", "-exec", "chown", "-R", f"{two.user}:{two.user}", "{}", "+")
    left = [path for path, (_, owner, *_) in two.tree(made.git_dir).items()
            if owner == ROOT and path.startswith(("objects/", "refs/"))]
    assert left, "the premise: root's git left files of root's in the git directory"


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


def told_in_place(made: Work, said) -> str:
    """The user's command is `E-GIT`, names a path of the git directory and root, and gives the line that copies."""
    following = refused(said, found="root", code="E-GIT")
    told = IN_PLACE.fullmatch(following)
    assert told is not None, f"`next` copies what is in the way, then puts the copy in its place: {following!r}"
    return told[1]


def no_ledger_moved(made: Work, before: tuple[str, str]) -> None:
    after = (made.ledgers(made.remote), made.ledgers(made.git_dir))
    assert after == before, f"a Ledger moved for a command that failed:\n{before}\n{after}"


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
        assert b"while no other git runs" not in said.out + said.err, f"a second run names a place again: {said}"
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

DENIED = {"an object": ("check", "--tree", "default"), "a pack": ("check", "--tree", "default"),
          "the refs": ("check",), "a Registry's folder": ("mint", "rul", "Denied")}


def denied(made: Work, what: str) -> Path:
    """A path of the clone made root's, with no right for anyone else, and the folders around it left as they are. The
    remote's branch holds one document that no commit of the user's does: the object is that document's."""
    two = made.two
    two.write(two.user, made.clone.parent / "first/docs/dec/DEC-1.md", "# DEC-1 — First\n\nIt cites DEC-999.\n")
    for argv in (("add", "docs/dec/DEC-1.md"), ("commit", "-q", "-m", "cites"), ("push", "-q", "origin", "main")):
        two.ok(two.user, two.git_program, *argv, cwd=made.clone.parent / "first")
    made.git("-c", f"fetch.unpackLimit={1 if what == 'a pack' else 1000}", "fetch", "-q")
    assert two.tessr(two.user, made.tree, "system", "fetch").code == 0
    two.kill_engines()
    two.ok(two.user, "rm", "-rf", str(made.git_dir / "tessera/index"))
    blob = made.git("rev-parse", "origin/main:docs/dec/DEC-1.md")
    objects = made.git_dir / "objects"
    if what == "a pack":
        packs = two.ok(two.user, "sh", "-c", f'for i in pack/*.idx; do "{two.git_program}" show-index < "$i" | '
                       f'grep -q {blob} && echo "$i"; done; :', cwd=objects).splitlines()
        assert len(packs) == 1, f"the premise: one pack holds the document: {packs}"
        path = objects / packs[0].replace(".idx", ".pack")
    else:
        path = {"an object": objects / blob[:2] / blob[2:], "the refs": made.git_dir / "refs/tessera",
                "a Registry's folder": made.tree / "docs/rul"}[what]
    if what == "a Registry's folder":
        two.ok(two.user, "mkdir", str(path))
    two.as_root("sh", "-c", 'test -e "$1" && chown 0:0 "$1" && chmod go-rwx "$1"', "sh", str(path))
    return path


@pytest.mark.parametrize("what", DENIED)
def test_what_the_system_denies_is_no_damage_and_is_not_remembered(two, what):
    # refs: AC-draft-6aa761-1
    made = work(two)
    path = denied(made, what)
    before = made.ledgers(made.remote), made.ledgers(made.git_dir)
    said = two.tessr(two.user, made.tree, *DENIED[what])
    no_ledger_moved(made, before)
    refused(said, found=(str(path), "root"), following=NEW_CLONE, code="E-GIT")
    running = two.engines()
    two.as_root("chown", f"{two.user}:{two.user}", str(path))
    said = two.tessr(two.user, made.tree, *DENIED[what])
    own = said.code == 1 and b"DEC-999" in said.err if "default" in DENIED[what] else said.code == 0
    assert own, f"the user's own answer, once the user can read it: {said}"
    assert two.engines() == running, "the same engine answers"


@pytest.mark.parametrize("what", ["an object", "a pack"])
def test_the_new_clone_receives_all_that_the_old_one_alone_holds(two, what):
    # refs: AC-draft-6aa761-1
    """The person does what `next` says: the command in it is run as printed, `<new clone>` and `<n>` filled in."""
    made = work(two)
    denied(made, what)
    following = refused(two.tessr(two.user, made.tree, *DENIED[what]), code="E-GIT")
    assert following == NEW_CLONE
    server = made.git("ls-remote", "origin")
    new = made.clone.with_name("new")
    two.ok(two.user, two.git_program, "clone", "-q", f"file://{made.remote}", str(new))
    command, _, adding = following.partition("then from here: ")[2].partition(", adding ")
    stash = adding.partition(" for each stash")[0]
    push = " ".join([command, *(stash.replace("<n>", str(at)) for at in (0, 1))]).replace("<new clone>", str(new))
    two.ok(two.user, "sh", "-c", push, cwd=made.tree)
    two.ok(two.user, "cp", str(made.tree / "uncommitted.md"), str(new))
    refs = two.ok(two.user, two.git_program, "for-each-ref", "--format=%(objectname) %(refname)", "refs/heads/old", cwd=new)
    moved = {name.removeprefix("refs/heads/old/"): one for one, name in (line.split() for line in refs.splitlines())}
    heads = made.git("for-each-ref", "--format=%(objectname) %(refname:lstrip=2)", "refs/heads")
    wanted = {name: one for one, name in (line.split() for line in heads.splitlines())}
    wanted |= {f"stash-{at}": one for at, one in enumerate(made.git("stash", "list", "--format=%H").splitlines())}
    assert len(wanted) == 4 and moved == wanted, "each branch and each stash, under the id that it had"
    two.ok(two.user, two.git_program, "fsck", "--connectivity-only", cwd=new)
    assert made.git("ls-remote", "origin") == server, "the remote has a new ref"
    assert two.tessr(two.user, new, "setup", "hooks").code == 0
    two.ok(two.user, two.git_program, "add", "uncommitted.md", cwd=new)
    two.ok(two.user, two.git_program, "commit", "-q", "-m", "in the new clone", cwd=new)
    said = two.tessr(two.user, new, "mint", "dec", "In the new clone")
    assert said.code == 0, said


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
