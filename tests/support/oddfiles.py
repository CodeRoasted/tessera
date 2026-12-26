"""A small repository beside a file nobody expects: nested very deep, an id of 5,000 digits, a NUL byte, or one that
the reader of markdown fails on. The tests of each share the repository, the readings of `check` and of `brief`, and
the shim that makes the reader fail."""

from __future__ import annotations

from pathlib import Path

from support.world import SRC, local_repo_with, path_first, run_bounded, write_lf, write_sitecustomize
from tessr.config.config import SCHEMA_VERSION

LONG = "1" + "0" * 4_999
"""A number of 5,000 digits, more than any id holds."""
NOTES = "notes.md"
CONFIG = ".tessera/registries.toml"
IGNORE = ".tessera/ignore.toml"
MOVES = ".tessera/moves"
ONE, TWO = "docs/adr/DEC-1.md", "docs/adr/DEC-2.md"
FILES = {ONE: "# DEC-1 — One\n\n## Scope\n\nThe harbour.\n", TWO: "# DEC-2 — Two\n\nThe quay.\n",
         "docs/words.md": "# Names\n\n| Id | Name |\n|---|---|\n",
         "docs/jobs.md": "# Jobs\n\n## JOB-1 — Seed\n\nOpen.\n"}
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "odd"

[global]
key = "words"
files = ["docs/words.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.empty]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.empty.storage]
kind = "directory"
path = "docs/notes"

[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
on = "heading"
level = 2
"""


def odd_repo(world, citations: str = "") -> Path:
    """A repository in Local mode whose `main` holds DEC-1, DEC-2 and JOB-1, a Global registry of no name and the
    Registry `empty` of no Entry; `citations` are the lines of its `[citations]` table."""
    return local_repo_with(world, FILES, REGISTRIES + (f"\n[citations]\n{citations}\n" if citations else ""))


def put(world, repo: Path, files: dict[str, str | bytes]) -> None:
    """Each file written, and staged, so that the working tree's scope holds it."""
    for path, held in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        if isinstance(held, bytes):
            (repo / path).write_bytes(held)
        else:
            write_lf(repo / path, held)
    world.git(repo, "add", "-A")


def listed(errors: list[dict]) -> list[tuple[str, str]]:
    return sorted((error["code"], error["location"]) for error in errors)


def judged(world, repo: Path, *argv: str) -> tuple[int, list[tuple[str, str]]]:
    """`check <argv>`: its exit code, and the code and the place of each of its errors, sorted."""
    result = world.tessr(repo, "check", *argv, "--json")
    answer = result.json()
    errors = answer["errors"] if "errors" in answer else [answer["error"]]
    return result.code, listed(errors)


def in_each_tree(world, repo: Path) -> dict[str, tuple[int, list[tuple[str, str]]]]:
    """`judged` of the working tree, of the staged tree, and of the commit that then holds it."""
    found = {"worktree": judged(world, repo), "staged": judged(world, repo, "--tree", "staged")}
    world.git(repo, "commit", "-q", "--no-verify", "-m", "odd files")
    return {**found, "commit": judged(world, repo, "--tree", "HEAD")}


def citers(world, repo: Path, address: str) -> list[str]:
    """The `<path>:<line>` of each citer that the brief of `address` lists, the brief answered."""
    result = world.tessr(repo, "brief", address, "--json")
    assert result.code == 0, (result.out + result.err)[-600:]
    return sorted(f"{citer['path']}:{citer['line']}" for cited in result.json()["cited_by"]
                  for citer in cited["citers"])


def held(world, *repos: Path) -> dict[str, str]:
    """What a refused command leaves as it was: each ref of each repository, and in a clone each file of the index and
    of the working tree."""
    out = {}
    for repo in repos:
        for line in world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)").splitlines():
            ref, _, commit = line.partition(" ")
            out[f"{repo.name} {ref}"] = commit
        if not (repo / ".git").is_dir():
            continue
        for line in world.git(repo, "ls-files", "-s").splitlines():
            entry, _, path = line.partition("\t")
            out[f"{repo.name} index {path}"] = entry
        out.update((f"{repo.name} {path.relative_to(repo).as_posix()}", repr(path.read_bytes()))
                   for path in repo.rglob("*") if path.is_file() and path.relative_to(repo).parts[0] != ".git")
    return out


def tree_with(world, repo: Path, files: dict[str, bytes], base: str | None = None) -> str:
    """The tree of the commit `base`, none by default, `files` in place of its own, by git's plumbing alone."""
    held = dict(reversed(line.split(" ", 2)[2].split("\t")) for line in
                (world.git(repo, "ls-tree", base).splitlines() if base else []))
    held.update((name, _written(world, repo, "blob", data)) for name, data in files.items())
    listed = "".join(f"100644 blob {blob}\t{name}\n" for name, blob in sorted(held.items()))
    made = run_bounded(["git", "mktree"], cwd=repo, env=world.env, input=listed.encode(), capture_output=True,
                       check=True)
    return made.stdout.decode().strip()


PLAIN, FAR = "1767312000", "253402300800"
"""Seconds since 1970: a day of 2026, and the first second of the year 10000, which no calendar here holds."""


def commit_of(world, repo: Path, tree: str, parent: str | None = None, authored: str = PLAIN,
              committed: str = PLAIN) -> str:
    """A commit of `tree` signed on the dates given, whatever they are: git's own command writes no such date."""
    who = "Test <test@example.invalid>"
    text = (f"tree {tree}\n" + (f"parent {parent}\n" if parent else "") + f"author {who} {authored} +0000\n"
            f"committer {who} {committed} +0000\n\nBy hand\n")
    return _written(world, repo, "commit", text.encode())


def _written(world, repo: Path, kind: str, data: bytes) -> str:
    made = run_bounded(["git", "hash-object", "--literally", "-w", "-t", kind, "--stdin"], cwd=repo, env=world.env,
                       input=data, capture_output=True, check=True)
    return made.stdout.decode().strip()


UNREADABLE = "unreadable-here"
"""The word whose presence in a markdown file makes its reader fail (`failing_reader`)."""
FAILS_ENV = "TESSR_TEST_READER_FAILS"
PARSER = "tessr.documents.markdown:_BlockParser.parse"
ROWS, ROW_KEYS = "tessr.documents.rows:read_rows", "tessr.documents.rows:row_keys"
HEADINGS = "tessr.documents.markdown:top_headings"
NODES = "tessr.documents.forms:node_table"
MASKED = "tessr.documents.markdown:masked_form"
"""The readers of a markdown file that a test makes fail, each `<module>:<name>`."""
REASON = "a defect nobody has met"
FAILING_READER = f"""import builtins, importlib, os, time, types

_kept = {{}}


def _holds(value):
    if isinstance(value, (bytes, str)):
        return "{UNREADABLE}" in (value if isinstance(value, str) else value.decode("utf-8", "replace"))
    return any("{UNREADABLE}" in line.text for line in getattr(value, "source", ()))


def _failing(name, given, named):
    flag = os.environ["{FAILS_ENV}"]
    if os.path.exists(flag) and any(map(_holds, (*given, *named.values()))):
        time.sleep(float(os.environ["{FAILS_ENV}_AFTER"]))
        with open(flag, encoding="utf-8") as held:
            raise getattr(builtins, held.read())("{REASON}")
    return _kept[name](*given, **named)


builtins._tessr_test_failing = _failing
for _name in os.environ["{FAILS_ENV}_IN"].split():
    _module, _, _path = _name.partition(":")
    _found = importlib.import_module(_module)
    for _part in _path.split("."):
        _found = getattr(_found, _part)
    _kept[_name] = types.FunctionType(_found.__code__, _found.__globals__, _found.__name__, _found.__defaults__)
    _kept[_name].__kwdefaults__ = _found.__kwdefaults__
    _space = {{}}
    exec("def replaced(*given, **named):\\n    import builtins\\n"
         "    return builtins._tessr_test_failing(%r, given, named)" % _name, _space)
    _found.__code__, _found.__defaults__, _found.__kwdefaults__ = _space["replaced"].__code__, None, None
"""
"""Each reader's code is replaced in the function itself, so a module that imported it by its name meets the failure
too."""
ERROR = f"RuntimeError: {REASON}"
"""The failure in one line, as a notice and `unread_files` give it."""


def left_out(path: str) -> str:
    """The notice of a file of the judged tree."""
    return f"tessr: notice[unread]: {path}: {ERROR}; this answer leaves it out"


def unchecked(path: str, commit: str) -> str:
    """The notice of an older version of a file."""
    return f"tessr: notice[unread]: {path} at {commit[:12]}: {ERROR}; what it would have shown is not checked"


def item(path: str, commit: str | None = None) -> dict:
    """What `unread_files` holds of either."""
    return {"path": path, "commit": commit, "reason": ERROR}


def failing_reader(world, error: str = "RuntimeError", readers: tuple[str, ...] = (PARSER,), after: float = 0) -> Path:
    """From here on, each engine this world starts fails to read a markdown file that holds `UNREADABLE`, with the
    builtin exception `error`, in each of `readers`, `after` seconds from its start, while the file this returns
    exists."""
    flag = world.root / "reader-fails"
    write_sitecustomize(world.root / "failing-reader", FAILING_READER)
    world.env["PYTHONPATH"] = path_first(world.root / "failing-reader", str(SRC))
    world.env.update({FAILS_ENV: str(flag), f"{FAILS_ENV}_IN": " ".join(readers), f"{FAILS_ENV}_AFTER": str(after)})
    write_lf(flag, error)
    return flag


def committed(world, repo: Path, files: dict[str, str]) -> str:
    """`files` committed past the hooks; the commit."""
    put(world, repo, files)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "a change")
    return world.git(repo, "rev-parse", "HEAD")
