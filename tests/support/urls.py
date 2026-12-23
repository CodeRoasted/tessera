"""The fixtures of the URL keys, `links.urls` and `registries.<key>.urls` (ADR-draft-4ba790-1): the two Registries whose
documents the URLs name, the line each file of AC-draft-4ba790-2 holds, the landing of a configuration on the Default
branch, and the undeclared repository of AC-draft-4ba790-7 with its recorded outputs.

`PYTHONPATH=src:tests python3 tests/support/urls.py <directory>` writes those outputs with the build of `src/`: they are
recorded with the build before the first change that reads either key, and never again after it.

An id is spelled from its prefix where this repository declares the prefix, so that no line here cites its Entries."""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

from support.world import FIXTURES, World, configured, local_repo_with, write_lf

HOST = "https://git.example/acme/docs"
BLOB, TREE = f"{HOST}/blob/main/", f"{HOST}/tree/main/"
SITE = "https://docs.example/notes/"
CONFIG = ".tessera/registries.toml"

NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{n:04}-{title}.md"
"""
PLANS = """
[registries.plans]
prefix = "PLAN"
title = "Plans"
counter_start = 1

[registries.plans.storage]
kind = "directory"
path = "plans"
file_name = "{n}-{title}/README.md"
"""
HEAD = 'schema = 15\n\n[project]\nname = "urls"\n'
MCP = '\n[mcp]\nclients = ["claude-code"]\n'
PLAIN = HEAD + NOTES + PLANS + MCP
"""The two Registries, neither key declared."""


def listed(values) -> str:
    return "[" + ", ".join(json.dumps(value) for value in values) + "]"


def declaring(registries: str, links: list[str] | None = None, **urls: list[str]) -> str:
    """`registries` with `links.urls` as `links` and each Registry of `urls` given its `urls`, a key left out where it is
    None."""
    for key, values in urls.items():
        header = f"[registries.{key}]\n"
        assert registries.count(header) == 1, f"no single table [registries.{key}]"
        registries = registries.replace(header, f"{header}urls = {listed(values)}\n")
    return registries if links is None else f"{registries}\n[links]\nurls = {listed(links)}\n"


PATH_URLS = [BLOB + "{path}", f"{HOST}/blob/master/{{path}}", TREE + "{path}"]
NOTE_URLS = [f"{HOST}/pull/{{n}}", SITE + "{n}-{title}.html"]

WIRE = "docs/notes/0001-wire.md"
EDGES = {
    WIRE: f"# NOTE-1 — Wire\n\n[this one]({HOST}/pull/1)\n\n## Scope\n\nWhat it covers.\n",
    "docs/notes/0002-retry.md": f"# NOTE-2 — Retry\n\n[wire]({BLOB}{WIRE})\n",
    "docs/notes/0003-scoped.md": f"# NOTE-3 — Scoped\n\n[its scope]({BLOB}{WIRE}#scope)\n",
    "docs/notes/0004-defined.md": ("# NOTE-4 — Defined\n\n[wire][w], then [again][w].\n\n"
                                   f"[w]: http://GIT.example/acme/docs/blob/master/{WIRE}\n"),
    "docs/notes/0005-bare.md": f"# NOTE-5 — Bare\n\n(see {HOST}/pull/1/files).\n",
    "docs/notes/0006-page.md": f"# NOTE-6 — Page\n\n[page]({SITE}0001-an-old-title.html)\n",
    "docs/notes/0007-named.md": f"# NOTE-7 — Named\n\n[NOTE-1]({HOST}/pull/1)\n",
    "docs/notes/0008-pinned.md": (f"# NOTE-8 — Pinned\n\n[then]({HOST}/blob/0a1b2c3d/{WIRE}) and "
                                  f"`{HOST}/pull/1`\n"),
    "docs/notes/0009-folder.md": f"# NOTE-9 — Folder\n\n[cache]({TREE}plans/7-cache/)\n",
    "docs/notes/0010-lines.md": f"# NOTE-10 — Lines\n\n[lines]({BLOB}{WIRE}?plain=1#L3)\n",
    "docs/notes/0011-prose.md": f"# NOTE-11 — Prose\n\nsee {BLOB}{WIRE}, then stop.\n",
    "plans/7-cache/README.md": "# PLAN-7 — Cache\n",
    "src/wire.py": f"# {SITE}0001-wire.html\n",
}
"""The files of AC-draft-4ba790-2's fixture, each with its one line."""


def landed(world: World, repo: Path, registries: str, remote: str = "", message: str = "declare the URLs") -> None:
    """`registries` written as `repo`'s configuration and committed on its Default branch, pushed when `remote` names
    one; asserted valid first, so that a refused key is told as such and not by what comes after."""
    world.write_config(repo, registries, remote=remote)
    valid = world.tessr(repo, "setup", "validate", "--worktree")
    assert valid.code == 0, f"the configuration that declares the URLs is refused:\n{valid.err}"
    world.commit_all(repo, message)
    if remote:
        world.git(repo, "push", "-q", remote, "main")


def declared_repo(world: World, files: dict[str, str], registries: str, name: str = "urls",
                  adopt: tuple[str, ...] = ("docs/notes", "plans")) -> Path:
    """`files` committed and adopted under `registries` with neither key, then `registries` landed."""
    keyless = re.sub(r"^urls = .*\n", "", registries, flags=re.M)
    repo = local_repo_with(world, files, keyless, name=name, adopt=adopt)
    landed(world, repo, registries)
    return repo


def errors(result) -> list[dict]:
    return result.json()["errors"]


def located(result) -> list[tuple[str, str]]:
    """The findings of a `check --json`, each its code and its `path:line`."""
    return [(error["code"], error["location"].rsplit(":", 1)[0]) for error in errors(result)]


def edited(repo: Path, path: str, text: str) -> None:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    write_lf(repo / path, text)


def with_allocator(registries: str) -> str:
    return configured(registries, "")


# -- AC-draft-4ba790-7: the repository that declares neither key ----------------------------------------------------------

RECORDED = FIXTURES / "urls_undeclared"
UNDECLARED = {
    **EDGES,
    "README.md": (
        "# Readme\n\n"
        f'[a]({BLOB}{WIRE}?plain=1#L9999 "Wire")\n\n[b]({BLOB}docs/notes/0001-old.md)\n\n'
        f"[c]: {BLOB}docs/lost.md\n\n{BLOB}docs/lost.md and `{BLOB}docs/lost.md`\n\n"
        f"[d]({HOST}/pull/99)\n\n[e]({HOST}/blob/other/docs/lost.md)\n\n[f]({TREE}docs/) and [g]({TREE})\n\n"
        f"[h]({BLOB}docs/my%20page.md)\n\n[p]({TREE}plans/7-cache)\n"),
    "docs/my page.md": "# My page\n",
    "tools/fetch.sh": f"curl {BLOB}docs/${{NAME}}.json\n",
    "elsewhere.md": (
        "# Elsewhere\n\n"
        f"[NOTE-40]({HOST}/issues/40)\n\n[NOTE-41: a plan](https://other.example/notes/7)\n\n[NOTE-42]\n\n"
        f"[NOTE-42]: {HOST}/issues/42\n\n[NOTE-0043]({HOST}/issues/43)\n\n[NOTE-44.scope]({HOST}/issues/44)\n\n"
        f"[![NOTE-45](https://img.example/b.svg)]({HOST}/issues/45)\n"),
    "refused.md": (
        "# Refused\n\n## Notes\n\n"
        f"[NOTE-50]({HOST}/issues/51)\n\n[NOTE-52](https://git.example/acme/plans/52)\n\n"
        f"[NOTE-53]({BLOB}README.md)\n\n[NOTE-54](#notes)\n\nNOTE-55, see {HOST}/issues/55\n\n"
        f"![NOTE-56](https://img.example/b.svg)\n\n[NOTE-2]({HOST}/issues/2) and [NOTE-3]({HOST}/issues/3)\n\n"
        f"[NOTE-1](https://other.example/notes/1)\n\n[own]({BLOB}{WIRE}) {BLOB}{WIRE} <{BLOB}{WIRE}>\n"),
}
"""Every line of the files of the three criteria, in one repository that declares neither key."""
RECORDS = {
    "check": ("check",), "check-json": ("check", "--json"), "brief": ("brief", "NOTE-1"), "status": ("status",),
    "fix-plan": ("fix", "--plan"), "graph-json": ("system", "graph", "--json"),
}
UNCONFIGURED = {
    "init-plan": ("init", "--plan"),
    "declare-plan": ("setup", "declare", "docs/notes", "--prefix", "NOTE", "--plan"),
}
"""Run on the same files with no configuration at all."""
MASKED = ((re.compile(r"\b[0-9a-f]{64}\b"), "<sha256>"), (re.compile(r"\b[0-9a-f]{40}\b"), "<commit>"),
          (re.compile(r"\b[0-9a-f]{12}\b"), "<short>"),
          (re.compile(r"\b\d+\.\d+\.\d+\.dev\d+(?:\+\w+)?"), "<version>"),
          (re.compile(r"\b\d{4}-\d\d-\d\d(?:T[0-9:.]+Z?)?"), "<time>"))
"""What a run's commits, engine and day decide, each with the word written in its place."""


def recorded(world: World, name: str, argv: tuple[str, ...], repo: Path) -> str:
    """One command's exit, standard output and standard error, masked."""
    result = world.tessr(repo, *argv)
    text = f"$ tessr {' '.join(argv)}\nexit {result.code}\n-- stdout\n{result.out}-- stderr\n{result.err}"
    for pattern, word in MASKED:
        text = pattern.sub(word, text)
    return text.replace(str(world.root), "<root>").replace(world.root.as_posix(), "<root>")


def undeclared_outputs(world: World) -> dict[str, str]:
    repo = local_repo_with(world, UNDECLARED, PLAIN, name="undeclared", adopt=("docs/notes", "plans"))
    out = {name: recorded(world, name, argv, repo) for name, argv in RECORDS.items()}
    bare = world.repo("unconfigured")
    for path, text in UNDECLARED.items():
        edited(bare, path, text)
    world.commit_all(bare, "documents")
    out.update({name: recorded(world, name, argv, bare) for name, argv in UNCONFIGURED.items()})
    return out


def main() -> None:
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as root:
        world = World(Path(root))
        try:
            for name, text in undeclared_outputs(world).items():
                write_lf(target / f"{name}.txt", text)
        finally:
            world.stop_all()


if __name__ == "__main__":
    main()
