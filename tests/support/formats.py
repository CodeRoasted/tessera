"""The fixture of the tests of documents outside Markdown: Registries named by a template that ends in `.md`, `.rst` or
`.adoc`, on a local bare remote and a clone whose Ledgers are converged. The shapes are those of python/peps (`peps`,
`pep-{n:04}.rst`) and jenkinsci/jep (`jep`, `{n}/README.adoc`), cut to a title and a line. `PEP`, `JEP`, `MPEP`, `MJEP`
and `WORD` are prefixes this repository does not declare, so no line of a test is a Citation of its own registries."""

from __future__ import annotations

from pathlib import Path

from support.view import ok
from support.world import write_lf

HEAD = 'schema = 15\n\n[project]\nname = "formats"\n'
RST = "pep-{n:04}.rst"
MD = "pep-{n:04}.md"
ADOC = "{n}/README.adoc"
NAMES = "docs/names.md"
GLOBAL = f"""
[global]
files = ["{NAMES}"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
NAMES_HEADER = "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"


def registry(key: str, prefix: str, file_name: str | None, *, path: str | None = None, candidates: str = "named",
             start: int = 1, keys: str = "", storage: str = "", tables: str = "") -> str:
    """One directory Registry: `keys` are lines of its own table, `storage` lines of its storage table, `tables` what
    follows. No `file_name` is the default template."""
    named = f'file_name = "{file_name}"\n' if file_name else ""
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{prefix} documents"\ncounter_start = {start}\n{keys}'
            f'\n[registries.{key}.storage]\nkind = "directory"\npath = "{path or key}"\ncandidates = "{candidates}"\n'
            f'{named}{storage}{tables}')


def peps(file_name: str = RST, **more) -> str:
    return registry("peps", "PEP", file_name, **more)


def jep(file_name: str = ADOC, **more) -> str:
    return registry("jep", "JEP", file_name, **more)


def rst(title: str, body: str = "") -> str:
    """A `.rst` document that opens with its underlined title."""
    return f"{title}\n{'=' * len(title)}\n{body}"


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def land(world, repo: Path, message: str = "land") -> str:
    """Every change of `repo`'s working tree committed and pushed to the default branch."""
    commit = world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    return commit


def landed(world, registries: str, files: dict[str, str], name: str = "clone") -> tuple[Path, Path]:
    """The remote whose `main` holds `registries` and `files`, and a clone of it whose first Ledgers `tessr setup
    converge` wrote, which adopts every candidate. On a build that refuses the declaration it fails here, with the
    refusal."""
    remote = world.seeded_remote(HEAD + registries, files)
    clone = world.clone(remote, name)
    ok(world.tessr(clone, "setup", "converge"), "converge")
    return remote, clone


def second(world, remote: Path, name: str = "second") -> Path:
    """Another clone, its Ledgers fetched."""
    clone = world.clone(remote, name)
    ok(world.tessr(clone, "system", "fetch"), f"fetch in {name}")
    return clone


def titles(world, repo: Path, key: str) -> dict[str, str]:
    """Each Entry's title as `tessr status <key>` gives it."""
    answer = ok(world.tessr(repo, "status", key, "--json"), f"status {key}").json()
    return {entry["address"]: entry["title"] for entry in answer["entries"]}


def counter(world, repo: Path, key: str) -> int:
    answer = ok(world.tessr(repo, "status", "--json"), "status").json()
    return next(row["counter"] for row in answer["registries"] if row["registry"] == key)


def brief(world, repo: Path, address: str) -> dict:
    return ok(world.tessr(repo, "brief", address, "--json"), f"brief {address}").json()


def citers(world, repo: Path, address: str) -> list[tuple[str, int]]:
    """Where `address` is cited, by path and line, as `tessr brief` lists it."""
    return sorted((item["path"], item["line"]) for group in brief(world, repo, address)["cited_by"]
                  for item in group["citers"])


def findings(world, repo: Path, *tree: str) -> list[dict]:
    """The findings of `tessr check --json` on `tree`, the staged one by default, whose verdict is the hook's."""
    if not tree:
        world.git(repo, "add", "-A")
        tree = ("--tree", "staged")
    return world.tessr(repo, "check", *tree, "--json").json()["errors"]


def located(errors: list[dict]) -> list[tuple[str, str]]:
    return sorted((error["code"], error["location"]) for error in errors)


def status_lines(world, repo: Path) -> str:
    return world.git(repo, "status", "--porcelain=v1", "--untracked-files=all")
