"""The verdict of `check --changed` and of the commit hook beside the full check's (ADR-8.2, AC-74): one staged change
over a `HEAD`, judged three ways. `REGISTRIES` declares one directory Registry, `adr`, in Local mode."""

from __future__ import annotations

import sys
from pathlib import Path

from support.world import local_repo_with, run_bounded, write_lf

CONFIGURATION, MOVES, IGNORE = ".tessera/registries.toml", ".tessera/moves", ".tessera/ignore.toml"
REC_1, REC_2, README, OTHER = "docs/adr/REC-1.md", "docs/adr/REC-2.md", "README.md", "notes.txt"
REGISTRIES = """\
schema = 15

[project]
name = "caused"

[registries.adr]
prefix = "REC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
ONE = "# REC-1 — One\n\n## 1. First\n\nText.\n"
TWO = "# REC-2 — Two\n\nSecond.\n"


def listed_debt(*paths: str) -> str:
    """The table that lists `paths` as `citations.debt`."""
    return "\n[citations]\ndebt = [" + ", ".join(f'"{path}"' for path in paths) + "]\n"


def item(code: str, path: str, address: str | None = None, count: int = 1) -> str:
    """One item of the ignore list."""
    named = "" if address is None else f'address = "{address}"\n'
    return f'\n[[ignore]]\ncode = "{code}"\npath = "{path}"\n{named}count = {count}\nreason = "Quoted."\n'


def ignoring(*items: str) -> str:
    return "schema = 1\n" + "".join(items)


def landed(world, files: dict[str, str] | None = None, registries: str = REGISTRIES, name: str = "repo") -> Path:
    """The repository, on `main`, holding `files` beside `REC-1`, its Ledgers converged, and what that wrote committed."""
    repo = local_repo_with(world, {REC_1: ONE, **(files or {})}, registries=registries, name=name)
    if world.git(repo, "status", "--porcelain"):
        world.commit_all(repo, "the union merge of the rows")
    return repo


NAMES_1, NAMES_2 = "docs/n1.md", "docs/n2.md"
HEADER = "# Names\n\n| Name | Meaning |\n|---|---|\n"
ENGINE = "| Engine | What answers. |\n"
NAMING = REGISTRIES + f"""
[global]
files = ["{NAMES_1}", "{NAMES_2}"]
prefix = "GLOBAL"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
"""`REGISTRIES` with a Global registry of two declaring files, each holding `HEADER` and its rows."""


def small(world) -> Path:
    """`landed` with `REC-2`, a `README.md` that cites nothing and two declaring files with no row, under `NAMING`: built
    once per session, and copied."""
    files = {REC_2: TWO, README: "# Readme\n", NAMES_1: HEADER, NAMES_2: HEADER}
    return world.from_template("repo", "caused-small", lambda builder, name: landed(builder, files, NAMING, name))


def write(repo: Path, files: dict[str, str | None]) -> None:
    """Each of `files` written in the working tree, or removed when its text is None."""
    for path, text in files.items():
        if text is None:
            (repo / path).unlink()
        else:
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            write_lf(repo / path, text)


def configure(world, repo: Path, registries: str) -> None:
    world.write_config(repo, registries, remote="")


def staged(world, repo: Path, files: dict[str, str | None]) -> None:
    write(repo, files)
    world.git(repo, "add", "-A")


def committed(world, repo: Path, files: dict[str, str | None], message: str = "past the hook") -> str:
    """`files` committed past the hook; the commit."""
    staged(world, repo, files)
    world.git(repo, "commit", "-q", "--no-verify", "-m", message)
    return world.git(repo, "rev-parse", "HEAD")


def judged(world, repo: Path, *argv: str, tree: str = "staged") -> tuple[int, list[dict]]:
    """The exit code and the errors of `check --tree <tree> <argv>`."""
    result = world.tessr(repo, "check", "--tree", tree, *argv, "--json")
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {result.out}{result.err}"
    return result.code, payload["errors"]


def path_of(error: dict) -> str:
    """The path `error` is located at; no path of these fixtures holds a `:` or a `#`."""
    return error["location"].split(":")[0].split("#")[0]


def placed(errors: list[dict]) -> list[tuple[str, str]]:
    return sorted((error["code"], path_of(error)) for error in errors)


def clean(world, repo: Path) -> None:
    """The full check passes `HEAD`, read as the staged tree while nothing is staged."""
    assert world.git(repo, "status", "--porcelain") == "", "the change is made after this"
    found = judged(world, repo)
    assert found == (0, []), f"the full check must pass HEAD, or the finding was there before: {found}"


def assert_hook(world, repo: Path, code: int, errors: list[dict]) -> None:
    """`tessr system pre-commit` exits `code` and prints each of `errors` and no other finding."""
    hook = world.tessr(repo, "system", "pre-commit")
    printed = hook.out + hook.err
    assert hook.code == code, f"the hook exits {hook.code}, expected {code}:\n{printed}"
    assert printed.count("tessr: error[") == len(errors) and \
        all(f"tessr: error[{error['code']}]: {error['location']}: " in printed for error in errors), \
        f"the hook prints other findings than {placed(errors)}:\n{printed}"


def assert_refused_alike(world, repo: Path, refused: list[tuple[str, str]], code: int = 1) -> list[dict]:
    """The full check of the staged tree gives `refused`, each a code and a path; `--changed` gives the same errors,
    byte for byte, and the hook refuses with them. Returns them."""
    full = judged(world, repo)
    assert (full[0], placed(full[1])) == (code, sorted(refused)), f"the full check: {full}"
    changed = judged(world, repo, "--changed")
    assert changed == full, f"--changed drops what the staged change causes:\n--changed: {changed}\nfull: {full}"
    assert_hook(world, repo, code, full[1])
    return full[1]


def assert_left_out(world, repo: Path, old: list[tuple[str, str]], kept: list[tuple[str, str]] = []) -> None:
    """The full check of the staged tree gives `old` and `kept`; `--changed` and the hook give `kept` alone."""
    full = judged(world, repo)[1]
    assert placed(full) == sorted([*old, *kept]), f"the full check: {full}"
    code, changed = judged(world, repo, "--changed")
    assert (code, placed(changed)) == (1 if kept else 0, sorted(kept)), \
        f"--changed is not the full check less the old findings {old}: {changed}"
    assert [error for error in full if error in changed] == changed, "a finding kept is the full check's own"
    assert_hook(world, repo, code, changed)


def assert_passes_as_debt(world, repo: Path) -> None:
    """The full check, `--changed` and the hook pass what is staged, and each says alike whether the debt grew (AC-389)."""
    assert judged(world, repo) == judged(world, repo, "--changed") == (0, [])
    said = []
    for argv in (("check", "--tree", "staged"), ("check", "--tree", "staged", "--changed"), ("system", "pre-commit")):
        run = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=repo, env=world.env, capture_output=True,
                          encoding="utf-8")
        printed = run.stdout + run.stderr
        assert run.returncode == 0 and "error[" not in printed, f"{argv} exits {run.returncode}:\n{printed}"
        said.append([line for line in printed.splitlines() if "notice[debt]" in line])
    assert said[0] == said[1] == said[2], f"the full check, --changed and the hook say of the debt: {said}"
