"""The site fixture of `studies/adoption/designs/site-links-contract.md`, whose criteria C1 to C11 hold no minted id yet, so
the tests name them `site-links C1` to `site-links C11`: a repository with a remote, `adr` at `docs/adr` holding one
record, and a site whose root is `site/content`; and the reading of the links arm's answers, link by link."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from subprocess import CompletedProcess
from typing import Any

from support.check import located
from support.world import Result, World, run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

CONFIG = ".tessera/registries.toml"
SITE = "site/content"
HOME = f"{SITE}/home.md"
ADR = "ADR"
RECORD = f"{ADR}-1.md"
"""The record's file name, spelled so that this file cites nothing."""
RECORD_TEXT = f"# {ADR}-1 — One\n\nText.\n"
START = "# Start\n\n## First run\n\nText.\n\n## Limits {#caps}\n\nText.\n"
PAGES = {f"{SITE}/guide/Start.md": START, f"{SITE}/guide/_index.md": "# Guide\n\n## Overview\n\nText.\n",
         f"{SITE}/bare/x.txt": "x\n", f"{SITE}/faq.md": "# Questions\n\nText.\n"}
"""The pages of the site, `home.md` aside, which each test fills with its links."""

Finding = tuple[str, str]
"""A finding's code and its location."""


def home(*destinations: str) -> str:
    """The text of `home.md` holding one link a line, the first on line 3, each at column 1."""
    return "# Home\n\n" + "".join(f"[x]({destination})\n" for destination in destinations)


def line_of(position: int) -> str:
    """Where `home` writes its link number `position`, from 0."""
    return f"{HOME}:{3 + position}:1"


def _listed(items: list[str]) -> str:
    return "[" + ", ".join(f'"{item}"' for item in items) + "]"


def configuration(sites: list[str] | None = None, untracked: list[str] | None = None, debt: list[str] | None = None,
                  storage: str = "docs/adr", title: str = "Decisions") -> str:
    """The configuration of the fixture, each list written when it is given."""
    lists = [(name, items) for name, items in (("sites", sites), ("untracked", untracked)) if items is not None]
    links = "\n[links]\n" + "".join(f"{name} = {_listed(items)}\n" for name, items in lists) if lists else ""
    citations = f"\n[citations]\ndebt = {_listed(debt)}\n" if debt is not None else ""
    return (f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "site"\n\n[allocator]\nremote = "origin"\n\n'
            f'[registries.adr]\nprefix = "{ADR}"\ntitle = "{title}"\ncounter_start = 1\n\n[registries.adr.storage]\n'
            f'kind = "directory"\npath = "{storage}"\n{links}{citations}')


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def clone_of(world: World, files: dict[str, str], name: str = "clone") -> Path:
    """A clone named `name` of a remote of its own, whose `main` holds `files`: no command of Tessera has run in it."""
    remote, seed = world.bare(f"{name}.git"), world.repo(f"{name}-seed")
    write(seed, files)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, name)


def ok(result: Result) -> Result:
    assert result.code == 0, shown(result)
    return result


def shown(result: Result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def project(world: World, config: str, files: dict[str, str], name: str = "clone") -> Path:
    """A clone whose Default branch holds `config` and `files`, its Ledger created and its commit hook installed."""
    repo = clone_of(world, {CONFIG: config, **files}, name)
    ok(world.tessr(repo, "init"))
    return repo


def site(world: World, *destinations: str, name: str = "clone", config: str | None = None,
         files: dict[str, str] | None = None) -> Path:
    """The site fixture landed, `home.md` holding `destinations`, `files` over its own; `config` when it is not the one
    that declares the site alone."""
    return project(world, config if config is not None else configuration([SITE]),
                   {f"docs/adr/{RECORD}": RECORD_TEXT, **PAGES, HOME: home(*destinations), **(files or {})}, name)


def found(result: Result) -> list[Finding]:
    """The findings of a `check --json` answer that block, in order."""
    return [(error["code"], error["location"]) for error in result.json()["errors"]]


def check(world: World, repo: Path, tree: str = "staged", *more: str) -> Result:
    result = world.tessr(repo, "check", "--tree", tree, *more, "--json")
    assert result.code == (1 if result.json()["errors"] else 0), shown(result)
    return result


def judged(world: World, repo: Path, *destinations: str) -> dict[str, dict[str, Any] | None]:
    """`home.md` holding `destinations` and nothing else, the whole working tree staged: each destination with its one
    finding in the staged tree, None when it has none. A finding elsewhere fails."""
    write_lf(repo / HOME, home(*destinations))
    world.git(repo, "add", "-A")
    answer = check(world, repo).json()
    at = {line_of(position): destination for position, destination in enumerate(destinations)}
    out: dict[str, dict[str, Any] | None] = dict.fromkeys(destinations)
    for error in answer["errors"]:
        assert error["location"] in at, f"a finding outside the links asked: {error}"
        assert out[at[error["location"]]] is None, f"two findings of one link: {error}"
        out[at[error["location"]]] = error
    return out


def codes(verdicts: dict[str, dict[str, Any] | None]) -> dict[str, str | None]:
    return {destination: error and error["code"] for destination, error in verdicts.items()}


def commit(world: World, repo: Path, message: str = "a change") -> CompletedProcess:
    """`git commit` of what is staged, through the hook `tessr init` installed."""
    assert (repo / ".git/hooks/pre-commit").is_file(), "no hook, so a commit proves nothing"
    return run_bounded(["git", "commit", "-q", "-m", message], cwd=repo, env=world.env, capture_output=True,
                       encoding="utf-8")


def passes(world: World, repo: Path, message: str = "a change") -> CompletedProcess:
    """The staged tree committed: the hook lets it through."""
    made = commit(world, repo, message)
    assert made.returncode == 0, f"{message}: {made.stdout}{made.stderr}"
    return made


def refused(world: World, repo: Path) -> list[Finding]:
    """The findings the hook prints as it refuses the staged tree's commit."""
    before = world.git(repo, "rev-parse", "HEAD")
    made = commit(world, repo)
    assert made.returncode != 0 and world.git(repo, "rev-parse", "HEAD") == before, "the hook let the commit through"
    return located(Result(made.returncode, made.stdout, made.stderr))


def lands(world: World, repo: Path, message: str = "a change") -> None:
    """The staged tree committed through the hook and pushed, the Default branch then green."""
    passes(world, repo, message)
    world.git(repo, "push", "-q", "origin", "main")
    green = check(world, repo, "default")
    assert found(green) == [], f"the Default branch after {message!r}: {found(green)}"


def lands_elsewhere(world: World, repo: Path, files: dict[str, str]) -> None:
    """`files` landed by another clone, where no hook was ever installed, and pulled here, whose tree is clean."""
    seed = world.root / f"{repo.name}-seed"
    world.git(seed, "pull", "-q", "origin", "main")
    write(seed, files)
    world.commit_all(seed, "landed from a clone with no hook")
    world.git(seed, "push", "-q", "origin", "main")
    world.git(repo, "pull", "-q", "origin", "main")


def table(repo: Path) -> dict[str, Any]:
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))


def debt_of(repo: Path) -> list[str]:
    return table(repo).get("citations", {}).get("debt", [])


def nexts(text: str) -> list[str]:
    return re.findall(r"^\s*next: (.*)$", text, re.M)
