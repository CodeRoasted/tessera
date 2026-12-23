"""Changes each thing an answer reads, under a warm engine, and compares its answers with a cold engine's.

    python3 tools/measure/kept_inputs.py [--src <tessr/src>] [--only <text>] [--part K/N] [--list] [--shown]

An engine may keep in memory, or in its Derived index, only what it can tell has changed (ADR-15.2.2, ADR-25.2.10). The
danger is a forgotten input: a file, a ref, a setting or a program that an answer reads and that nothing watches. This
script holds the list of those inputs, one `Input` each. For each it makes a clone in a throwaway directory, and:

1. asks an engine every question twice, so that whatever it keeps is kept;
2. makes the change, and asks the same engine again: the *warm* answers;
3. stops it, and asks a new engine: the *restarted* answers, which may come from the Derived index on the disk;
4. stops it, deletes the Derived index, and asks a new engine: the *cold* answers.

It prints one line an input: `same`, or `different` and the questions whose warm or restarted answer is not the cold
one; then the cold answers that the change moved. Four questions are answered from the graph that the engine keeps in
memory (`KEPT_GRAPH`): a line whose change moved none of them ends in `proves nothing of the kept graph`.
A difference that a record accepts names the record (`accepted`). It exits 1 when any other answer differs.

The questions are the requests that the doors send: `check` of three trees, `brief`, `find`, `status`, `resolve`,
`list`, `cites`, `citers` and the hint, and the editor's hover and tokens. The clone declares one Scope, whose store it
holds. The clone, its remote, the home directory and git's three configuration files are all below the throwaway
directory; nothing is read or written elsewhere. Linux only; it takes 4 to 15 s an input, as the machine is loaded.

What this script can see of a fault, tried on 2026-12-23: each item was taken out of the graph's key (`_warm_key` in
engine/service.py), one at a time in a private copy, and up to three of the inputs that change it were tried, those
that could go red first. Six go red:

- the refs (the Default branch as fetched moves);
- the bytes of each path that git lists as modified or untracked (a tracked document edited, and others);
- the attributes (`info/attributes`, and the files that git reads beside it);
- `shallow` and `info/grafts`; `objects/info/alternates` is read with them, but its two inputs move no answer;
- the configuration file (`.tessera/registries.toml` a symbolic link, whose own bytes stay);
- a Scope store's refs (the store loses its Ledgers).

The others cannot go red here. A fault there passes unseen:

- the listings of the modified and of the untracked paths, and the index file: each input that changes one also changes
  the bytes of a listed path, or the refs;
- git's configuration: what it decides of the answers shows in the listings, the attributes or the refs. The one input
  that changes it alone (`core.quotePath`) moves no answer;
- a remote's name, and the branch its `HEAD` record names: the refs change with them in both inputs. Two branches at one
  commit would change the record alone, and is not tried;
- `.tessera/moves`: git lists the file as untracked, so its bytes are in the key already, and its input moves no answer
  of the kept graph. A moves file that git ignores is not tried;
- the High-water file: the one input that changes it alone moves no answer;
- a Scope store's name, `HEAD`, configuration and history files: a store that appears brings its refs with it, and moves
  no answer of the kept graph. A user's setting changes the store's configuration with the clone's;
- an editor's unsaved text: no question sends any.

Not tried here: a change of the package on the disk, which `tests/engine/test_engine_package_changed.py` holds, and
the clone's own folder moved or copied, which `tests/doors/test_client_copied_clone.py` holds.
"""

from __future__ import annotations

import argparse
import json
import mmap
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PREFIX = "DEC"
CONFIG = f"""\
schema = 15

[project]
name = "kept"

[allocator]
remote = "origin"

[registries.dec]
prefix = "{PREFIX}"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[scopes.other]
url = "https://other.invalid/other.git"
"""
STORAGE = "docs/dec"
FIRST = f"{STORAGE}/{PREFIX}-1.md"
SECOND = f"{STORAGE}/{PREFIX}-2.md"
NOTES = "docs/notes.md"
LEDGER = "refs/tessera/fetched/origin/dec"
"""The Registry's Ledger, as this clone last fetched it."""
LOOSE = f"{STORAGE}/loose.md"
"""An untracked document in the Registry's folder: `check` refuses it as long as git lists it."""
EDITED = "docs/edited.md"
"""A tracked document whose bytes on the disk are not the index's."""
SCOPE_STORE = "tessera/scopes/other.git"
"""The store of the declared Scope, in the git directory. The Scope's repository is the clone's own remote: git's
`insteadOf` sends its address there."""
LEAD = "Only one engine has the lock."
"""What the hover shows of the first decision."""
QUESTIONS: tuple[tuple[str, str, str, dict[str, Any] | None], ...] = (
    ("status", "GET", "/v1/status", None),
    ("status dec", "POST", "/v1/registry", {"registry": "dec", "tree": "worktree"}),
    ("list", "POST", "/v1/list", {"registry": "dec", "tree": "worktree"}),
    ("check", "POST", "/v1/check", {"tree": "worktree", "changed": False, "fetched": False}),
    ("check staged", "POST", "/v1/check", {"tree": "staged", "changed": False, "fetched": False}),
    ("check HEAD", "POST", "/v1/check", {"tree": "HEAD", "changed": False, "fetched": False}),
    ("brief", "POST", "/v1/brief", {"term": f"{PREFIX}-1", "tree": "worktree"}),
    ("brief a section", "POST", "/v1/brief", {"term": f"{PREFIX}-1.rule", "tree": "worktree"}),
    ("find", "POST", "/v1/find", {"registry": "dec", "words": ["engine"], "tree": "worktree"}),
    ("resolve", "POST", "/v1/resolve", {"address": f"{PREFIX}-2.rule", "tree": "worktree"}),
    ("cites", "POST", "/v1/cites", {"address": f"{PREFIX}-2"}),
    ("citers", "POST", "/v1/citers", {"address": f"{PREFIX}-1"}),
    ("hint", "POST", "/v1/hint", {"text": f"what does {PREFIX}-1 say of the engine lock", "tree": "worktree"}),
    ("hover", "POST", "/v1/locate", {"path": NOTES, "line": 3, "character": 8, "overlay": {}}),
    ("tokens", "POST", "/v1/citations", {"path": NOTES, "overlay": {}}),
    ("tokens of the edited document", "POST", "/v1/citations", {"path": EDITED, "overlay": {}}),
)
KEPT_GRAPH = ("citers", "hover", "tokens", "tokens of the edited document")
"""The questions answered from the graph that the engine keeps in memory (`_lenient_graph` in engine/service.py). An
input that moves none of them says nothing of that graph's key."""
ENGINE_ENV = {"TESSR_ENGINE_IDLE_SECONDS": "120", "LANG": "C.UTF-8", "PYTHONUTF8": "1"}


@dataclass(frozen=True)
class Input:
    """`change` is made under the warm engine, `prepare` before that engine starts. `env` is what the command's
    environment holds from the change on. `accepted`: the record that says why a kept answer may differ."""

    name: str
    change: Callable[["Place"], None] = lambda place: None
    prepare: Callable[["Place"], None] = lambda place: None
    env: Callable[["Place"], dict[str, str]] | None = None
    accepted: str = ""


class Place:
    """The throwaway directory of one input: a clone at `repo`, its remote, and a home."""

    def __init__(self, root: Path, src: Path):
        self.root, self.src = root, src
        self.repo, self.remote, self.home = root / "repo", root / "remote.git", root / "home"
        self.git_dir = self.repo / ".git"
        self.outside = root / "outside"
        self.mounts: list[Path] = []
        self.env = {
            "PATH": os.pathsep.join([str(root / "bin"), os.environ["PATH"]]), "HOME": str(self.home),
            "GIT_CONFIG_SYSTEM": str(root / "system.gitconfig"), "PYTHONPATH": str(src), **ENGINE_ENV}

    def git(self, *args: str, cwd: Path | None = None, check: bool = True) -> str:
        done = subprocess.run(["git", *args], cwd=cwd or self.repo, env=self.env, capture_output=True,
                              encoding="utf-8")
        if check and done.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)}: {done.stderr.strip()}")
        return done.stdout.strip()

    def tessr(self, *args: str) -> str:
        done = subprocess.run([sys.executable, "-m", "tessr", *args], cwd=self.repo, env=self.env,
                              capture_output=True, encoding="utf-8")
        if done.returncode != 0:
            raise RuntimeError(f"tessr {' '.join(args)}: {done.stdout}{done.stderr}")
        return done.stdout

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def ask(self) -> dict[str, str]:
        """The answer to each question, asked by one process of the package under test, as a door asks."""
        done = subprocess.run([sys.executable, __file__, "--ask", str(self.repo)], env=self.env, cwd=self.root,
                              capture_output=True, encoding="utf-8")
        if done.returncode != 0:
            raise RuntimeError(done.stderr)
        return json.loads(done.stdout)

    def stop(self) -> None:
        self.tessr("system", "engine", "stop")

    def write(self, path: Path | str, text: str) -> None:
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def append(self, path: Path | str, text: str) -> None:
        with open(self.repo / path, "a", encoding="utf-8") as handle:
            handle.write(text)

    def unmount(self) -> None:
        while self.mounts:
            subprocess.run(["umount", str(self.mounts.pop())], check=False, capture_output=True)


def built(place: Place) -> None:
    """The clone every input starts from: two entries, a document that cites them, one edited and one untracked."""
    for directory in (place.home, place.outside, place.root / "bin"):
        directory.mkdir(parents=True)
    (place.root / "system.gitconfig").write_text("", encoding="utf-8")
    (place.home / ".gitconfig").write_text(
        "[user]\n\tname = Test\n\temail = test@example.invalid\n[init]\n\tdefaultBranch = main\n"
        "[protocol \"file\"]\n\tallow = always\n[include]\n\tpath = ~/included\n"
        f"[url \"{place.remote}\"]\n\tinsteadOf = https://other.invalid/other.git\n", encoding="utf-8")
    place.git("init", "-q", "--bare", str(place.remote), cwd=place.root)
    place.git("init", "-q", str(place.repo), cwd=place.root)
    place.git("remote", "add", "origin", str(place.remote))
    place.write(".tessera/registries.toml", CONFIG)
    place.commit("The configuration")
    place.git("push", "-q", "origin", "main")
    place.git("remote", "set-head", "origin", "--auto")
    place.tessr("mint", "dec", "The engine lock")
    place.tessr("mint", "dec", "The second engine")
    place.write(FIRST, f"# {PREFIX}-1 — The engine lock\n\n## Rule\n\nOne engine has the lock.\n")
    place.write(SECOND, f"# {PREFIX}-2 — The second engine\n\n## Rule\n\nIt ends, as {PREFIX}-1.rule says.\n")
    place.commit("Two decisions")
    place.write(NOTES, f"# Notes\n\nSee {PREFIX}-1.rule and {PREFIX}-2.rule here.\n\n"
                f"Not {PREFIX}-3, nor {PREFIX}-1.law. See other::{PREFIX}-2.\n")
    place.write(EDITED, "# Edited\n\nNothing yet.\n")
    place.commit("Notes that cite them")
    place.write(FIRST, f"# {PREFIX}-1 — The engine lock\n\n## Rule\n\n{LEAD}\n")
    place.commit("Say it better")
    place.git("push", "-q", "origin", "main")
    place.write(LOOSE, f"# Loose\n\nThis cites {PREFIX}-9, and {PREFIX}-1.\n")
    place.append(EDITED, f"\nNow it cites {PREFIX}-8 and {PREFIX}-1.\n")
    place.tessr("system", "fetch")


# -- the changes ----------------------------------------------------------------------------------------------------

def edit(path: str, old: str, new: str) -> Callable[[Place], None]:
    def change(place: Place) -> None:
        target = place.repo / path
        text = target.read_text("utf-8")
        assert old in text, (path, old)
        with open(target, "r+", encoding="utf-8") as handle:
            handle.write(text.replace(old, new, 1))
            handle.truncate()
    return change


def runs(*commands: tuple[str, ...]) -> Callable[[Place], None]:
    def change(place: Place) -> None:
        for command in commands:
            place.git(*command)
    return change


def writes(path: str, text: str, append: bool = False) -> Callable[[Place], None]:
    """`path` from the clone's root, or from the throwaway directory when it starts with `..`."""
    def change(place: Place) -> None:
        (place.append if append and (place.repo / path).exists() else place.write)(path, text)
    return change


def same_length(place: Place) -> None:
    target = place.repo / FIRST
    before = target.stat()
    edit(FIRST, LEAD, LEAD.replace("engine", "enginE"))(place)
    os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))


def replaced(place: Place) -> None:
    text = (place.repo / FIRST).read_text("utf-8").replace(LEAD, "The replaced engine.")
    place.write("docs/dec/.new", text)
    os.replace(place.repo / "docs/dec/.new", place.repo / FIRST)


def linked(place: Place) -> None:
    os.link(place.repo / FIRST, place.outside / "hard")


def through_link(place: Place) -> None:
    with open(place.outside / "hard", "r+", encoding="utf-8") as handle:
        text = handle.read().replace(LEAD, "The linked engine.")
        handle.seek(0)
        handle.write(text)
        handle.truncate()


def mapped(place: Place) -> None:
    with open(place.repo / FIRST, "r+b") as handle, mmap.mmap(handle.fileno(), 0) as memory:
        at = memory.rfind(b"engine")
        memory[at:at + 6] = b"ENGINE"


def symlinked(path: str) -> Callable[[Place], None]:
    """`path` made a symbolic link to a file outside the clone that holds its bytes."""
    def prepare(place: Place) -> None:
        target = place.outside / Path(path).name
        source = place.repo / path
        shutil.copyfile(source, target)
        source.unlink()
        source.symlink_to(target)
    return prepare


def moved_directory(place: Place) -> None:
    (place.outside / "in").mkdir()
    (place.outside / "in" / f"{PREFIX}-1-more.md").write_text(
        f"# More\n\nIt cites {PREFIX}-7 and {PREFIX}-1.\n", encoding="utf-8")
    os.rename(place.outside / "in", place.repo / STORAGE / "in")


def renamed_directory(place: Place) -> None:
    os.rename(place.repo / STORAGE, place.repo / "docs/other")
    edit(f"docs/other/{PREFIX}-1.md", LEAD, "The moved engine.")(place)
    os.rename(place.repo / "docs/other", place.repo / STORAGE)


def mounted(place: Place) -> None:
    other = place.outside / "mounted"
    shutil.copytree(place.repo / STORAGE, other)
    path = other / f"{PREFIX}-1.md"
    path.write_text(path.read_text("utf-8").replace(LEAD, "The mounted engine."), encoding="utf-8")
    subprocess.run(["mount", "--bind", str(other), str(place.repo / STORAGE)], check=True, capture_output=True)
    place.mounts.append(place.repo / STORAGE)


def another_commit(place: Place) -> str:
    """A commit whose first decision says something else, made on no branch."""
    place.git("stash", "-q")
    edit(FIRST, LEAD, "The other engine has it.")(place)
    place.git("commit", "-q", "-am", "Another")
    made = place.git("rev-parse", "HEAD")
    place.git("reset", "-q", "--hard", "HEAD~1")
    place.git("stash", "pop", "-q")
    place.git("update-ref", "refs/kept/other", made)
    return made


def ref_moved(ref: str) -> Callable[[Place], None]:
    return lambda place: place.git("update-ref", ref, "refs/kept/other") and None


def ledger_behind(place: Place) -> None:
    place.git("update-ref", LEDGER, f"{LEDGER}~1")


def fetched_mint(place: Place) -> None:
    """Another clone's mint, brought by a plain `git fetch` of the Ledgers."""
    other = place.root / "clone2"
    place.git("clone", "-q", str(place.remote), str(other), cwd=place.root)
    there = Place(place.root, place.src)
    there.repo, there.git_dir = other, other / ".git"
    there.tessr("mint", "dec", "From elsewhere")
    there.stop()
    place.git("fetch", "-q", "origin", f"+refs/tessera/alloc/dec:{LEDGER}")


def replace_head(place: Place) -> None:
    place.git("replace", "HEAD", "refs/kept/other")


def replace_blob(place: Place) -> None:
    place.git("replace", f"HEAD:{FIRST}", f"refs/kept/other:{FIRST}")


def grafted(place: Place) -> None:
    writes(".git/info/grafts", place.git("rev-parse", "HEAD") + "\n")(place)


def shallowed(place: Place) -> None:
    writes(".git/shallow", place.git("rev-parse", "HEAD") + "\n")(place)


def alternates(place: Place) -> None:
    writes(".git/objects/info/alternates", str(place.remote / "objects") + "\n")(place)


def borrowed(place: Place) -> None:
    """The clone's older objects are only in the store that `alternates` names."""
    store = place.outside / "store"
    shutil.copytree(place.git_dir / "objects", store)
    writes(".git/objects/info/alternates", str(store) + "\n")(place)
    blob = place.git("rev-parse", f"HEAD~2:{FIRST}")
    path = place.git_dir / "objects" / blob[:2] / blob[2:]
    if path.exists():
        path.chmod(0o644)
        path.unlink()


def lent_no_more(place: Place) -> None:
    (place.git_dir / "objects/info/alternates").unlink()


def high_water(place: Place) -> None:
    path = place.git_dir / "tessera/high-water.json"
    marks = json.loads(path.read_text("utf-8")) if path.exists() else {}
    marks["dec"] = {"ledger": marks.get("dec", {}).get("ledger", place.git("rev-parse", "HEAD")), "counter": 40}
    path.write_text(json.dumps(marks), encoding="utf-8")


def worktree_config(place: Place) -> None:
    place.git("config", "extensions.worktreeConfig", "true")


def nested(place: Place) -> None:
    place.write(f"{STORAGE}/nested/in.md", f"# In\n\nIt cites {PREFIX}-6 and {PREFIX}-1.\n")


def becomes_repository(place: Place) -> None:
    place.git("init", "-q", str(place.repo / STORAGE / "nested"))
    place.git("-C", str(place.repo / STORAGE / "nested"), "commit", "-q", "--allow-empty", "-m", "root")


def submodule(place: Place) -> None:
    other = place.outside / "sub"
    place.git("init", "-q", str(other), cwd=place.root)
    (other / "a.md").write_text("# A\n", encoding="utf-8")
    place.git("add", "-A", cwd=other)
    place.git("commit", "-q", "-m", "a", cwd=other)
    place.git("submodule", "--quiet", "add", str(other), "docs/sub")


def submodule_moves(place: Place) -> None:
    there = place.repo / "docs/sub"
    (there / "a.md").write_text(f"# A\n\nIt cites {PREFIX}-5 and {PREFIX}-1.\n", encoding="utf-8")
    place.git("commit", "-q", "-am", "b", cwd=there)


def filtered(place: Place) -> None:
    program = place.root / "bin/kept-filter"
    program.write_text(f"#!/bin/sh\nsed 's/{PREFIX}-8/{PREFIX}-1/'\n", encoding="utf-8")
    program.chmod(0o755)
    place.git("config", "filter.kept.clean", "kept-filter")
    writes(".git/info/attributes", "docs/edited.md filter=kept\n")(place)


def filter_program(place: Place) -> None:
    (place.root / "bin/kept-filter").write_text("#!/bin/sh\ncat\n", encoding="utf-8")


def remote_head_unrecorded(place: Place) -> None:
    place.git("push", "-q", "origin", "refs/kept/other:refs/heads/next")
    place.git("fetch", "-q", "origin")
    place.git("symbolic-ref", "-d", "refs/remotes/origin/HEAD")


def remote_head_moves(place: Place) -> None:
    place.git("symbolic-ref", "HEAD", "refs/heads/next", cwd=place.remote)


def scope_refs(place: Place) -> list[str]:
    return place.git("for-each-ref", "--format=%(refname)", "refs/tessera/alloc", cwd=place.git_dir / SCOPE_STORE
                     ).splitlines()


def scope_ledgers_lost(place: Place) -> None:
    lost = scope_refs(place)
    assert lost, "the Scope's store holds no Ledger"
    for ref in lost:
        place.git("update-ref", "-d", ref, cwd=place.git_dir / SCOPE_STORE)


def scope_store_away(place: Place) -> None:
    os.rename(place.git_dir / SCOPE_STORE, place.outside / "store.git")


def scope_store_back(place: Place) -> None:
    os.rename(place.outside / "store.git", place.git_dir / SCOPE_STORE)


def unmerged(place: Place) -> None:
    """The document's three sides in the index, as a merge that conflicts leaves them, and other text on the disk."""
    blob = place.git("rev-parse", f"HEAD:{NOTES}")
    entries = [f"0 {'0' * 40}\t{NOTES}", *(f"100644 {blob} {side}\t{NOTES}" for side in (1, 2, 3))]
    subprocess.run(["git", "update-index", "--index-info"], cwd=place.repo, env=place.env, check=True,
                   input="\n".join(entries) + "\n", encoding="utf-8")
    edit(NOTES, f"{PREFIX}-2.rule", f"{PREFIX}-4.rule")(place)


IGNORES = f"{LOOSE}\n"
ABSENT = "is outside every key: ADR-25.2.10"
FIXED = "the environment is fixed for an engine's life: ADR-25.2.10"

INPUTS = (
    Input("tracked document: edited in place", edit(FIRST, LEAD, "The edited engine has it.")),
    Input("tracked document: same length, modification time restored", same_length),
    Input("tracked document: replaced by a rename", replaced),
    Input("tracked document: written through a hard link elsewhere", through_link, linked),
    Input("tracked document: written through a shared memory mapping", mapped),
    Input("tracked document: deleted", lambda place: (place.repo / FIRST).unlink()),
    Input("tracked document: its mode changed", lambda place: (place.repo / FIRST).chmod(0o755)),
    Input("tracked document: a symbolic link, its target edited",
          lambda place: (place.outside / "notes.md").write_text(f"# Notes\n\nSee {PREFIX}-4.\n", encoding="utf-8"),
          symlinked(NOTES)),
    Input("tracked document: replaced by a symbolic link", symlinked(NOTES)),
    Input("untracked document: made", writes(f"{STORAGE}/new.md", f"# New\n\nIt cites {PREFIX}-7 and {PREFIX}-1.\n")),
    Input("untracked document: made in a folder that was empty",
          writes(f"{STORAGE}/empty/new.md", f"# New\n\nIt cites {PREFIX}-7 and {PREFIX}-1.\n"),
          lambda place: (place.repo / STORAGE / "empty").mkdir()),
    Input("untracked document: edited", edit(LOOSE, "# Loose", f"# {PREFIX}-6 — Loose, as {PREFIX}-1")),
    Input("untracked document: deleted", lambda place: (place.repo / LOOSE).unlink()),
    Input("folder: moved in with a document", moved_directory),
    Input("folder: removed", lambda place: shutil.rmtree(place.repo / STORAGE)),
    Input("folder: renamed, edited, renamed back", renamed_directory),
    Input("folder: another one mounted over it", mounted),
    Input("folder: becomes a repository of its own", becomes_repository, nested),
    Input("submodule: its commit and its files move", submodule_moves, submodule),
    Input("index: git add", runs(("add", LOOSE))),
    Input("index: assume-unchanged, then an edit",
          lambda place: (place.git("update-index", "--assume-unchanged", NOTES),
                         edit(NOTES, f"{PREFIX}-1.rule", f"{PREFIX}-4.rule")(place)) and None),
    Input("index: skip-worktree, then an edit",
          lambda place: (place.git("update-index", "--skip-worktree", NOTES),
                         edit(NOTES, f"{PREFIX}-1.rule", f"{PREFIX}-4.rule")(place)) and None),
    Input("index: sparse checkout set",
          lambda place: (place.git("stash", "-q"), place.git("sparse-checkout", "set", "docs/dec")) and None),
    Input("index: a document left unmerged", unmerged),
    Input("HEAD: another commit", lambda place: place.git("reset", "-q", "--soft", "refs/kept/other") and None,
          lambda place: another_commit(place) and None),
    Input("HEAD: another branch at the same commit", runs(("checkout", "-q", "-b", "elsewhere"))),
    Input("HEAD: detached", runs(("checkout", "-q", "--detach"))),
    Input("ref: the Default branch as fetched moves", ref_moved("refs/remotes/origin/main"),
          lambda place: another_commit(place) and None),
    Input("ref: a Ledger moves forward, by git fetch", fetched_mint),
    Input("ref: a Ledger moves back", ledger_behind),
    Input("ref: git pack-refs --all", runs(("pack-refs", "--all"))),
    Input("ref: git remote set-head to another branch",
          runs(("remote", "set-head", "origin", "next")),
          lambda place: (another_commit(place), place.git("push", "-q", "origin", "refs/kept/other:refs/heads/next"),
                         place.git("fetch", "-q", "origin")) and None),
    Input("ref: a replace ref for the commit of HEAD", replace_head, lambda place: another_commit(place) and None),
    Input("ref: a replace ref for a document's blob", replace_blob, lambda place: another_commit(place) and None),
    Input("git directory: shallow", shallowed),
    Input("git directory: info/grafts", grafted),
    Input("git directory: objects/info/alternates added", alternates),
    Input("git directory: objects/info/alternates removed, its objects with it", lent_no_more, borrowed),
    Input("git directory: git gc --prune=now", runs(("gc", "-q", "--prune=now"))),
    Input("git directory: info/exclude", writes(".git/info/exclude", IGNORES, append=True)),
    Input("git directory: info/exclude, info/ absent before",
          writes(".git/info/exclude", IGNORES), lambda place: shutil.rmtree(place.git_dir / "info")),
    Input("git directory: info/exclude a symbolic link, its target edited",
          writes("../outside/exclude", IGNORES), symlinked(".git/info/exclude")),
    Input("git directory: info/attributes",
          writes(".git/info/attributes", "docs/edited.md working-tree-encoding=UTF-16LE\n")),
    Input("git directory: a mark above the Ledger in high-water.json", high_water),
    Input("Scope: the store of a declared one appears", scope_store_back, scope_store_away),
    Input("Scope: the store of a declared one loses its Ledgers", scope_ledgers_lost),
    Input("configuration: core.excludesFile in config",
          runs(("config", "core.excludesFile", "../outside/ignore")),
          lambda place: ((place.outside / "ignore").write_text(IGNORES, encoding="utf-8"),
                         None)[1]),
    Input("configuration: core.excludesFile, the file it names edited", writes("../outside/ignore", IGNORES),
          lambda place: (writes("../outside/ignore", "")(place),
                         place.git("config", "core.excludesFile", str(place.outside / "ignore")))[0]),
    Input("configuration: core.attributesFile, the file it names edited",
          writes("../outside/attributes", "docs/edited.md working-tree-encoding=UTF-16LE\n"),
          lambda place: (writes("../outside/attributes", "")(place),
                         place.git("config", "core.attributesFile", str(place.outside / "attributes")))[0]),
    Input("configuration: config.worktree",
          lambda place: place.git("config", "--worktree", "core.excludesFile", str(place.outside / "ignore")) and None,
          lambda place: (worktree_config(place), writes("../outside/ignore", IGNORES)(place))[0]),
    Input("configuration: the user's file",
          lambda place: (writes("../outside/ignore", IGNORES)(place),
                         place.git("config", "--global", "core.excludesFile", str(place.outside / "ignore")))[0]),
    Input("configuration: an included file that did not exist",
          lambda place: (writes("../outside/ignore", IGNORES)(place),
                         writes("../home/included", f"[core]\n\texcludesFile = {place.outside}/ignore\n")(place))[0]),
    Input("configuration: the system's file",
          lambda place: (writes("../outside/ignore", IGNORES)(place),
                         writes("../system.gitconfig", f"[core]\n\texcludesFile = {place.outside}/ignore\n")(place))[0]),
    Input("configuration: ~/.config/git/ignore, which nothing names", writes("../home/.config/git/ignore", IGNORES)),
    Input("configuration: ~/.config/git/attributes, which nothing names",
          writes("../home/.config/git/attributes", "docs/edited.md working-tree-encoding=UTF-16LE\n")),
    Input("configuration: the remote renamed", runs(("remote", "rename", "origin", "elsewhere"))),
    Input("configuration: core.quotePath, core.ignoreCase and core.precomposeUnicode",
          runs(("config", "core.quotePath", "false"), ("config", "core.ignoreCase", "true"))),
    Input("tree: .gitignore", writes(".gitignore", IGNORES)),
    Input("tree: a .gitignore in a folder", writes(f"{STORAGE}/.gitignore", "loose.md\n")),
    Input("tree: .gitattributes", writes(".gitattributes", "docs/edited.md working-tree-encoding=UTF-16LE\n")),
    Input("tree: .tessera/moves", writes(".tessera/moves", f"section\t{PREFIX}-1.law\t{PREFIX}-1.rule\n", append=True)),
    Input("tree: .tessera/registries.toml",
          edit(".tessera/registries.toml", 'title = "Decisions"', 'title = "Decided"')),
    Input("tree: .tessera/registries.toml a symbolic link, its target edited",
          edit("../outside/registries.toml", 'title = "Decisions"', 'title = "Decided"'),
          symlinked(".tessera/registries.toml")),
    Input("tree: .tessera/ignore.toml",
          writes(".tessera/ignore.toml", 'schema = 1\n\n[[ignore]]\npath = "docs/edited.md"\n'
                                         'code = "E-CITE-UNKNOWN"\nreason = "Tried."\n')),
    Input("program: the one a clean filter names", filter_program, filtered,
          accepted=f"the program that a filter names {ABSENT}"),
    Input("remote: its HEAD names another branch, and the clone records none", remote_head_moves,
          lambda place: (another_commit(place), remote_head_unrecorded(place))[1],
          accepted="the branch is asked once and kept while the clone's refs stand: ADR-1.2"),
    Input("environment: HOME", env=lambda place: {"HOME": str(place.outside)},
          prepare=lambda place: writes("../home/.config/git/ignore", IGNORES)(place), accepted=FIXED),
    Input("environment: XDG_CONFIG_HOME", env=lambda place: {"XDG_CONFIG_HOME": str(place.outside)},
          prepare=lambda place: writes("../outside/git/ignore", IGNORES)(place), accepted=FIXED),
    Input("environment: GIT_CONFIG_GLOBAL", env=lambda place: {"GIT_CONFIG_GLOBAL": str(place.outside / "config")},
          prepare=lambda place: (writes("../outside/ignore", IGNORES)(place), writes(
              "../outside/config", f"[core]\n\texcludesFile = {place.outside}/ignore\n")(place))[0], accepted=FIXED),
    Input("environment: GIT_CONFIG_COUNT", env=lambda place: {
        "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.excludesFile",
        "GIT_CONFIG_VALUE_0": str(place.outside / "ignore")},
        prepare=lambda place: writes("../outside/ignore", IGNORES)(place), accepted=FIXED),
    Input("environment: GIT_NO_REPLACE_OBJECTS", env=lambda place: {"GIT_NO_REPLACE_OBJECTS": "1"},
          prepare=lambda place: (another_commit(place), replace_blob(place))[1], accepted=FIXED),
    Input("environment: LANG and TZ", env=lambda place: {"LANG": "C", "TZ": "Asia/Tokyo"}, accepted=FIXED),
)


# -- asking and comparing -------------------------------------------------------------------------------------------

def asked(repo: Path) -> dict[str, str]:
    """In a process of the package under test: each question's status and answer, a hint asked until it is whole."""
    from tessr.doors.client import Client
    from tessr.foundation.errors import TesseraError

    client, answers = Client(repo), {}
    for name, method, path, body in QUESTIONS:
        try:
            for _ in range(200):
                status, payload = client.request(method, path, body)
                if not (path == "/v1/hint" and payload.get("partial")):
                    break
        except TesseraError as error:
            status, payload = 0, {"refused": str(error)}
        answers[name] = json.dumps([status, payload], sort_keys=True)
    return answers


def differs(one: dict[str, str], other: dict[str, str]) -> list[str]:
    return [name for name in one if one[name] != other[name]]


def tried(item: Input, template: Path, root: Path, src: Path) -> tuple[bool, str, list[str]]:
    """Whether the input is kept right, its line, and the first differing answers."""
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(template, root, symlinks=True)
    place = Place(root, src)
    try:
        item.prepare(place)
        place.ask()
        before = place.ask()
        try:
            item.change(place)
        except (subprocess.CalledProcessError, OSError) as refused:
            return True, f"{item.name}: not tried ({refused})", []
        if item.env is not None:
            place.env.update(item.env(place))
        warm = place.ask()
        place.stop()
        restarted = place.ask()
        place.stop()
        shutil.rmtree(place.git_dir / "tessera/index", ignore_errors=True)
        cold = place.ask()
        from_memory, from_disk = differs(warm, cold), differs(restarted, cold)
        moved = differs(before, cold)
        effect = f"the change moved {', '.join(moved)}" if moved else "the change moved no answer"
        if not set(moved) & set(KEPT_GRAPH):
            effect += "; proves nothing of the kept graph"
        shown = [f"  {name}\n    warm {warm[name]}\n    restarted {restarted[name]}\n    cold {cold[name]}"
                 for name in dict.fromkeys(from_memory + from_disk)]
        if not shown:
            return True, f"{item.name}: same; {effect}", []
        where = "; ".join(f"{who}: {', '.join(names)}" for who, names in
                          (("in memory", from_memory), ("in the Derived index", from_disk)) if names)
        tail = f"; accepted, {item.accepted}" if item.accepted and not from_disk else ""
        return bool(tail), f"{item.name}: different ({where}); {effect}{tail}", shown
    finally:
        place.unmount()
        subprocess.run([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=place.repo, env=place.env,
                       capture_output=True, check=False)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--src", type=Path, default=Path(__file__).resolve().parents[2] / "src")
    parser.add_argument("--only", default="", help="the inputs whose name holds this text")
    parser.add_argument("--part", default="1/1", help="K/N: every N-th input, from the K-th")
    parser.add_argument("--list", action="store_true", help="name the inputs and try none")
    parser.add_argument("--shown", action="store_true", help="print each answer that differs")
    parser.add_argument("--scratch", type=Path, help="where to make the throwaway directory")
    parser.add_argument("--ask", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.ask is not None:
        print(json.dumps(asked(args.ask)))
        return 0
    part, parts = map(int, args.part.split("/"))
    chosen = [item for item in INPUTS if args.only in item.name][part - 1::parts]
    if args.list:
        print("\n".join(item.name for item in chosen))
        return 0
    if not chosen:
        parser.error(f"no input's name holds {args.only!r}")
    wrong = 0
    with tempfile.TemporaryDirectory(prefix="kept-inputs-", dir=args.scratch) as scratch:
        root, template = Path(scratch) / "w", Path(scratch) / "template"
        place = Place(root, args.src.resolve())
        root.mkdir()
        try:
            built(place)
        finally:
            place.stop()
        shutil.copytree(root, template, symlinks=True)
        for item in chosen:
            kept, line, shown = tried(item, template, root, args.src.resolve())
            wrong += not kept
            print(line, flush=True)
            if args.shown and shown:
                print("\n".join(shown), flush=True)
    print(f"{len(chosen)} inputs tried, {wrong} wrong")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
