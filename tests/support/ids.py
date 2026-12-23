"""The spelling fixtures (ADR-4.2, ADR-7.2; RUL-199, RUL-203, RUL-210): a configuration built from its parts, the keys
`id_width`, `id_separator` and `cite_separator` among them, accepted before anything else runs; and the readers of one
clone's answers, over every surface that prints an id, that the width, separator and space tests share.

This repository declares the prefix `ADR` and reads its tests whole, so a fixture spells it from `P`, and no line of
a test file cites anything."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from support.lsp import Session, semantic_tokens
from support.mcp import Mcp, declare_mcp
from support.view import ok
from support.world import World, write_lf
from tessr.config.config import SCHEMA_VERSION

P = "A" + "DR"
"""The prefix of the records' fixtures, built apart."""
CONFIG = ".tessera/registries.toml"
NOTES = "docs/notes.md"
"""The document that writes a fixture's tokens, each on a line of its own."""


def registry(key: str, prefix: str, file_name: str, *keys: str, path: str = "", label: tuple[str, str] | None = None,
             start: int = 1) -> str:
    """One directory Registry at `path` (its key by default), `keys` lines of its own table, `label` the shape and the
    syntax of its one heading rule."""
    lines = [f"[registries.{key}]", f'prefix = "{prefix}"', f'title = "{key.capitalize()}"', f"counter_start = {start}",
             *keys, "", f"[registries.{key}.storage]", 'kind = "directory"', f'path = "{path or key}"',
             f'file_name = "{file_name}"', ""]
    if label is not None:
        lines += [f"[registries.{key}.document]", 'kind = "markdown"', "", f"[[registries.{key}.document.labels]]",
                  'on = "heading"', f'shape = "{label[0]}"', f'syntax = "{label[1]}"', ""]
    return "\n".join(lines) + "\n"


def config(*tables: str, project: str = "") -> str:
    """A configuration of `tables`, at the schema the build under test reads, `project` lines of its `[project]`."""
    return f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "spelling"\n{project}\n' + "".join(tables)


NAMES = """\
[global]
files = ["docs/names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"

"""
"""A Global registry, which a refusal of `brief` needs to suggest an address (AC-39)."""
NAMES_FILE = {"docs/names.md": "| Name |\n|---|\n| Quorum |\n"}


def validated(world: World, repo: Path):
    """`tessr setup validate` of the working tree's configuration."""
    return world.tessr(repo, "setup", "validate", "--worktree", "--json")


def refusals(result) -> list[tuple[str, str]]:
    """Each refusal of a configuration, its code and the key it is located at."""
    error = result.error()
    return [(item["code"], item["location"].partition("#")[2]) for item in (error if isinstance(error, list) else [error])]


def accepted(world: World, repo: Path) -> None:
    """The working tree's configuration holds the contract's keys, and is read."""
    result = validated(world, repo)
    assert result.code == 0, f"the contract accepts this configuration, and it is refused: {refusals(result)}"


def written(world: World, repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def declared(world: World, files: dict[str, str], registries: str, adopt: tuple[str, ...], name: str = "repo") -> Path:
    """A local-mode repository of `registries`, accepted first, holding `files` on main, its folders `adopt` adopted."""
    repo = world.repo(name)
    world.write_config(repo, registries, remote="")
    accepted(world, repo)
    written(world, repo, files)
    world.commit_all(repo, "configuration and documents")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    ok(world.tessr(repo, "adopt", *adopt), "adopt")
    if world.git(repo, "status", "--porcelain"):
        world.commit_all(repo, "what the first run wrote")
    return repo


def reconfigured(world: World, repo: Path, registries: str) -> None:
    """The working tree's configuration replaced by `registries`, accepted, neither staged nor committed."""
    world.write_config(repo, registries, remote="")
    accepted(world, repo)


def prefix_changed(world: World, repo: Path, registries: str) -> None:
    """The change of a prefix landed on main: `registries` declares the new one, `tessr fix` rewrites the tokens of the
    old one in the same commit, and convergence records the new prefix, so the old one is a Former prefix."""
    reconfigured(world, repo, registries)
    world.git(repo, "add", "-A")
    ok(world.tessr(repo, "fix"), "fix after a change of the prefix")
    world.commit_all(repo, "the prefix changes")
    ok(world.tessr(repo, "setup", "converge"), "converge after a change of the prefix")


def lines_of(text: str, *tokens: str) -> list[int]:
    """The 1-based line of `text` that holds each of `tokens` and nothing else."""
    lines = text.split("\n")
    return [lines.index(token) + 1 for token in tokens]


def tokens_in(world: World, repo: Path, *paths: str) -> list[list[str]]:
    """The citations of each of `paths` as written, in order: what the language server gives a semantic token."""
    session = Session(world, repo)
    try:
        found = []
        for rel in paths:
            session.open(rel)
            lines = (repo / rel).read_text("utf-8").split("\n")
            found.append([lines[line][start:start + length] for line, start, length, _ in semantic_tokens(session, rel)])
        return found
    finally:
        session.close()


def findings(world: World, repo: Path, *argv: str) -> list[tuple[str, str]]:
    """Each finding of `tessr check`, its code and its location."""
    return [(error["code"], error["location"]) for error in world.tessr(repo, "check", *argv, "--json").json()["errors"]]


def citers(world: World, repo: Path, address: str) -> dict[str, list[tuple[str, int]]]:
    """What `tessr brief <address>` lists under each address, each Citer's path and line."""
    briefed = ok(world.tessr(repo, "brief", address, "--json"), f"brief {address}").json()
    return {group["address"]: [(item["path"], item["line"]) for item in group["citers"]]
            for group in briefed["cited_by"]}


def suggested(world: World, repo: Path, *argv: str) -> str:
    """The first address a refusal of `argv` suggests, its command then run as printed."""
    refused = world.tessr(repo, *argv, "--json")
    assert refused.code == 1, f"tessr {argv}: exit {refused.code}, expected a refusal\n{refused.out}"
    suggestions = refused.error().get("suggestions", [])
    assert suggestions, f"tessr {argv} is refused with no suggestion: {refused.out}"
    printed = [line.removeprefix("  did you mean: ") for line in world.tessr(repo, *argv).err.split("\n")
               if line.startswith("  did you mean: ")]
    assert printed and printed[0].startswith(f"tessr {argv[0]} "), printed
    ok(world.tessr(repo, *printed[0].split()[1:]), printed[0])
    return suggestions[0]["address"]


def exported(world: World, repo: Path, key: str) -> str:
    """The Knowledge base file of a view of the Registry `key` at `HEAD`, its members' text."""
    policy, out = world.root / f"{repo.name}-views.toml", world.root / f"{repo.name}.kb.zip"
    write_lf(policy, f'schema = 1\n\n[views.public]\ninclude = ["{key}"]\n')
    ok(world.tessr(repo, "system", "identity"), "the fingerprint an export names")
    ok(world.tessr(repo, "kb", "export", "public", "--policy", str(policy), "--tree", "HEAD", "--out", str(out)),
       "kb export")
    with zipfile.ZipFile(out) as archive:
        return "\n".join(archive.read(name).decode("utf-8") for name in archive.namelist())


def answers(world: World, repo: Path, key: str, entry: str, section: str, hover: str,
            typed: str | None = None) -> dict[str, str]:
    """Every answer that prints an id of the Registry `key`, by the surface that gives it: the commands' text and JSON,
    the MCP door's tools, the language server's hover on the token `hover` of `NOTES` and its completion after the prefix of
    the token `typed` (`hover` by default), and the Knowledge base file. `check` passes the committed tree, as the export asks."""
    held: dict[str, str] = {}
    for argv in (("brief", entry), ("brief", section), ("resolve", entry), ("resolve", section), ("status", key),
                 ("status",), ("check",), ("find", key, "text")):
        for flags in ((), ("--json",)):
            held[" ".join(("tessr", *argv, *flags))] = ok(world.tessr(repo, *argv, *flags), " ".join(argv)).out
    held["kb export"] = exported(world, repo, key)
    declare_mcp(world, repo)
    door = Mcp(world, repo)
    try:
        for tool, asked in (("resolve", {"address": section}), ("cites", {"address": entry}),
                            ("citers", {"address": entry}), ("brief", {"address": entry}), ("check", {}),
                            ("list", {"registry": key}), ("kinds", {}), ("find", {"registry": key, "words": ["text"]}),
                            ("hint", {"text": f"what does {hover} say"})):
            held[f"mcp {tool}"] = json.dumps(door.data(tool, asked), ensure_ascii=False)
    finally:
        assert door.close() == 0
    session = Session(world, repo)
    try:
        session.open(NOTES)
        lines = (repo / NOTES).read_text("utf-8").split("\n")
        at = session.at(NOTES, lines.index(hover), 1)
        held["lsp hover"] = json.dumps(session.request("textDocument/hover", at), ensure_ascii=False)
        typed = typed or hover
        after = len(re.match(r"[A-Z]+-?", typed).group())
        listed = session.request("textDocument/completion", session.at(NOTES, lines.index(typed), after))
        held["lsp completion"] = json.dumps([[item["label"], item["detail"]] for item in listed["items"]],
                                            ensure_ascii=False)
    finally:
        session.close()
    return held


def off_form(held: dict[str, str], pattern: str, *quoted: str) -> dict[str, list[str]]:
    """The ids of another form each answer prints, `pattern` matching one, once `quoted`, the texts of the documents
    an answer quotes, are taken out."""
    found = {}
    for surface, text in held.items():
        for text_quoted in quoted:
            text = text.replace(text_quoted, "")
        if matches := re.findall(pattern, text):
            found[surface] = sorted(set(matches))
    return found


def silent_on(held: dict[str, str], entry: str, *surfaces: str) -> list[str]:
    """The answers of `surfaces` that do not name `entry`: a search for a wrong form passes an empty answer."""
    return [surface for surface in surfaces if entry not in held[surface]]


NAMING = ("mcp cites", "mcp citers", "mcp brief", "mcp list", "mcp kinds", "mcp hint", "mcp resolve", "mcp find", "lsp hover",
          "lsp completion", "kb export")
"""The answers of the doors and of the export, each of which names an Entry of its fixture."""


def ledger_tree(world: World, repo: Path, key: str) -> str:
    """The Ledger of `key` as git names its bytes: the tree of its head commit."""
    return world.git(repo, "rev-parse", f"refs/tessera/alloc/{key}^{{tree}}")


def unchanged_by_fix(world: World, repo: Path) -> None:
    """`tessr fix --plan` plans no rewrite, and `tessr fix` leaves every tracked file byte for byte what it was."""
    plan = world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]
    assert (plan["rewrites"], plan["diff"]) == ([], ""), plan
    world.tessr(repo, "fix")
    assert world.git(repo, "status", "--porcelain") == "", world.git(repo, "diff")


def landed_scope(world: World, name: str, registries: str, files: dict[str, str], adopt: tuple[str, ...]) -> Path:
    """The bare remote `<name>.git` holding `registries` and `files` on main, its Ledgers created and `adopt` adopted
    from the clone `<name>`."""
    remote, seed = world.bare(f"{name}.git"), world.repo(f"{name}-seed")
    world.write_config(seed, registries)
    world.git(seed, "remote", "add", "origin", str(remote))
    written(world, seed, files)
    world.commit_all(seed, "configuration and documents")
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    clone = world.clone(remote, name)
    accepted(world, clone)
    ok(world.tessr(clone, "setup", "converge"), f"converge {name}")
    ok(world.tessr(clone, "adopt", *adopt), f"adopt in {name}")
    return remote
