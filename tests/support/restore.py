"""The worlds of `tessr ledger restore`'s criteria (ADR-34.2.3): AC-445's, a Registry of numbered documents with
retired entries, and AC-446's, a Global registry whose names were retired, renamed and released; AC-447 reads both.

AC-445's (`decisions_fixture`): a remote whose `main` holds the directory Registry `decisions`, prefix `DEC`, with
DEC-1 to DEC-5, DEC-1 retired with the successor DEC-3, then DEC-3 retired with the successor DEC-5 and a reason, so a
chain runs through DEC-3; and a clone of it. A second Registry, `notes`, gives another key to type.

AC-446's (`names_fixture`): a remote whose Global registry `lexicon`, prefix `LEX`, declared in `docs/lexicon.md`,
binds, each minted by `tessr mint` in clone A:

- `LEX-1` "Ledger" with the alias "Allocation record", retired, its row standing: a Tombstone;
- `LEX-2` "Gate", renamed: "Gate" retired with the successor "Gateway", which the rename bound; the row reads
  `| Gateway | Gate |`, so "Gate" stands as a Tombstone;
- `LEX-3` "Floor" with the aliases "Horizon" and "Ledger view", each retired then released, its row reduced to
  `| Floor | |` and landed: "Horizon" is plain words in prose, and "the Ledger view" cites the shorter "Ledger";
- `LEX-4` "Fence" with the alias "Wall": "Wall" retired by an act of its own, then the Entry retired by its Address,
  which retired "Fence"; the row stands.

`docs/prose.md` writes each name in prose. Every act and every landing is pushed to the remote."""

from __future__ import annotations

from pathlib import Path

from support.view import ok
from support.world import run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

DECISIONS_REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "restore"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
DECISIONS = "refs/tessera/fetched/origin/decisions"
"""The clone's view of the remote's Ledger of `decisions`."""
REMOTE_DECISIONS = "refs/tessera/alloc/decisions"
DEC3 = "docs/decisions/DEC-3.md"


def decisions_fixture(world) -> tuple[Path, Path]:
    """AC-445's world: the remote and a clone, DEC-3 retired by DEC-5 with a reason, DEC-1 retired by DEC-3."""
    files = {f"docs/decisions/DEC-{n}.md": f"# DEC-{n} — Decision {n}\n\nBody.\n" for n in range(1, 6)}
    remote = world.seeded_remote(DECISIONS_REGISTRIES, {**files, "docs/notes/NOTE-1.md": "# NOTE-1 — Note\n\nBody.\n"})
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    ok(world.tessr(clone, "retire", "--now", "DEC-1", "--by", "DEC-3"), "retire DEC-1")
    ok(world.tessr(clone, "retire", "--now", "DEC-3", "--by", "DEC-5", "--reason", "superseded by the API decision"),
       "retire DEC-3")
    return remote, clone


def refs(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")


def untouched_clone(world, remote: Path, clone: Path) -> tuple[str, str, str, bytes]:
    """Every ref of the clone and of the remote, the clone's status and its index."""
    return refs(world, clone), refs(world, remote), world.git(clone, "status", "--porcelain=v1",
                                                               "--untracked-files=all"), (clone / ".git/index").read_bytes()


def plan_entry(world, clone: Path, *argv: str) -> dict:
    return ok(world.tessr(clone, "ledger", "restore", *argv, "--plan", "--json"), "restore --plan").json()


def apply_entry(world, clone: Path, entry: str, digest: str):
    return world.tessr(clone, "ledger", "restore", entry, "--now", "--confirm", "decisions", "--digest", digest,
                       "--json")


def row(world, repo: Path, number: int) -> list[str]:
    entries = world.ledger_file(repo, DECISIONS, "entries")
    return next(line.split("\t") for line in entries.splitlines() if line.split("\t")[0] == str(number))


def refused(result, code: str) -> dict:
    """The one error of a refusal, exit 1, `--json`."""
    assert result.code == 1, result.out + result.err
    error = result.error()
    assert error["code"] == code, error
    return error


NAMES_REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "names"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
LEXICON = "docs/lexicon.md"
PROSE = "docs/prose.md"
HEADER = "# Names\n\n| Name | Aliases |\n|---|---|\n"
TEXT = ("# Prose\n\nThe Ledger keeps the Allocation record.\n\nThe Gate opens, and the Gateway too.\n\n"
        "The Horizon moves.\n\nRead the Ledger view first.\n\nThe Fence and the Wall stand.\n")
LEXICON_REF = "refs/tessera/fetched/origin/lexicon"
REMOTE_LEXICON = "refs/tessera/alloc/lexicon"
SIGNER = "Test <test@example.invalid>"


def rows(repo: Path, *lines: str) -> None:
    write_lf(repo / LEXICON, HEADER + "".join(f"| {line} |\n" for line in lines))


def names_fixture(world) -> tuple[Path, Path]:
    """AC-446's repository: the remote and clone A, on `main`, every act pushed and every change landed."""
    remote = world.seeded_remote(NAMES_REGISTRIES, {LEXICON: HEADER, "docs/decisions/DEC-1.md": "# DEC-1 — One\n\nBody.\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    for argv in (("Ledger", "--alias", "Allocation record"), ("Gate",), ("Floor", "--alias", "Horizon", "--alias",
                                                                         "Ledger view"), ("Fence", "--alias", "Wall")):
        ok(world.tessr(a, "mint", "lexicon", *argv), f"mint {argv[0]}")
    write_lf(a / PROSE, TEXT)
    land(world, a, "four entries and their prose")
    for argv in (("--name", "Allocation record"), ("--name", "Gate", "--by", "Gateway"), ("--name", "Horizon"),
                 ("--name", "Ledger view"), ("--name", "Wall"), ("LEX-4", "--force")):
        ok(world.tessr(a, "retire", "--now", *argv), f"retire {argv}")
    rows(a, "Ledger | Allocation record", "Gateway | Gate", "Floor | ", "Fence | Wall")
    for name in ("Horizon", "Ledger view"):
        ok(world.tessr(a, "retire", "--now", "--name", name, "--release"), f"release {name}")
    land(world, a, "Gate renamed Gateway, Horizon and Ledger view released")
    return remote, a


def land(world, repo: Path, message: str) -> None:
    world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "HEAD:main")


def refs_of(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")


def untouched_repo(world, remote: Path, repo: Path) -> tuple[str, str, str]:
    return refs_of(world, repo), refs_of(world, remote), world.git(repo, "status", "--porcelain=v1", "--untracked-files=all")


def plan_name(world, repo: Path, name: str) -> dict:
    return ok(world.tessr(repo, "ledger", "restore", "--name", name, "--plan", "--json"), f"plan {name}").json()


def apply_name(world, repo: Path, name: str):
    digest = plan_name(world, repo, name)["digest"]
    return world.tessr(repo, "ledger", "restore", "--name", name, "--now", "--confirm", "lexicon", "--digest", digest,
                       "--json")


def names(world, repo: Path) -> dict[str, list[str]]:
    """The names record of the clone's view, by name: number, state, successor, and the fifth field when written."""
    record = world.ledger_file(repo, LEXICON_REF, "names") or ""
    return {fields[0]: fields[1:] for fields in (line.split("\t") for line in record.splitlines())}


def under(world, repo: Path, entry: str, *tree: str) -> list[str]:
    """The lines `tessr status lexicon` prints under `entry`: one per name of it that is not active."""
    listed = ok(world.tessr(repo, "status", "lexicon", *tree), "status lexicon").out.splitlines()
    at = next(at for at, line in enumerate(listed) if line.startswith(f"{entry} "))
    out = []
    for line in listed[at + 1:]:
        if not line.startswith("  "):
            break
        out.append(line)
    return out


def default_check(world, repo: Path) -> list[str]:
    """`tessr check --tree default`, below its stamp."""
    return [line for line in world.tessr(repo, "check", "--tree", "default").out.splitlines()
            if not line.startswith("stamp: ")]


def hand_commit(world, repo: Path, parent: str, files: dict[str, str | None], message: str = "Retire LEX-2") -> str:
    """A child of the Ledger commit `parent` whose files `files` replace its own, a file given None removed, by git's
    plumbing alone."""
    listed = world.git(repo, "ls-tree", parent).splitlines()
    tree = {line.split("\t")[1]: line.split()[2] for line in listed}
    for name, text in files.items():
        if text is None:
            tree.pop(name, None)
            continue
        tree[name] = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=repo, env=world.env,
                                 input=text.encode("utf-8"), capture_output=True).stdout.decode("ascii").strip()
    made = run_bounded(["git", "mktree"], cwd=repo, env=world.env, capture_output=True,
                       input="".join(f"100644 blob {oid}\t{name}\n" for name, oid in sorted(tree.items())).encode("utf-8"))
    return world.git(repo, "commit-tree", made.stdout.decode("ascii").strip(), "-p", parent, "-m", message)
