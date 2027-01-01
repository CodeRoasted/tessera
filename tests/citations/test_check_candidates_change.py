"""AC-125 as amended on 2026-12-07 (ADR-8.2, UGD-7.1.3.4): `storage.candidates` decides which files are the
Registry's, as its path, kind and template do, so a tree that changes it is a relocation, or a redeclaration while the
Registry holds no Entry: judged by its own configuration, whatever else the commit holds.

The fixture is the case the amendment was read from: a Registry `ercs` declared with `check_links = false`, whose folder
also holds `eip-1.md`, a file of another numbering with a dead link. Under `candidates = "all"` the link is the
Registry's, and not judged; once `candidates = "named"` takes it out, the link is judged as any file's, and the change
that takes it out is the commit refused for it, never the next commit on the Default branch."""

from __future__ import annotations

import subprocess
from pathlib import Path

from support.asked import loosened
from support.check import shim, stamp_block
from support.world import run_bounded, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "ercs"

[registries.ercs]
prefix = "ERC"
title = "ERCs"
counter_start = 1
check_links = false

[registries.ercs.storage]
kind = "directory"
path = "ERCS"
file_name = "erc-{n}.md"
"""
FILES = {"ERCS/erc-20.md": "# ERC-20 — Token\n\nBody.\n", "ERCS/erc-721.md": "# ERC-721 — NFT\n\nBody.\n",
         "ERCS/eip-1.md": "# EIP-1 — Purpose\n\nSee [EIP-5](./eip-5.md).\n"}
TEMPLATE = 'file_name = "erc-{n}.md"\n'
NAMED = TEMPLATE + 'candidates = "named"\n'
DEAD_LINK = ("E-LINK-TARGET", "ERCS/eip-1.md:3:5")


def adopted(world, ledger: bool = True) -> Path:
    """A clone of a remote whose `main` declares `ercs`; with `ledger`, its Ledger binds ERC-20 and ERC-721,
    which its creation adopts: an adoption starts no Ledger (ADR-2.2)."""
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, "clone")
    if ledger:
        result = world.tessr(clone, "setup", "converge")
        assert result.code == 0, f"converge:\n{result.out}{result.err}"
        rows = world.ledger_file(remote, "refs/tessera/alloc/ercs", "entries").splitlines()
        assert [row.split("\t")[:3] for row in rows] == [["20", "active", "erc-20.md"], ["721", "active", "erc-721.md"]], rows
    return clone


def configure(clone: Path, old: str, new: str) -> None:
    path = clone / ".tessera/registries.toml"
    text = path.read_text("utf-8")
    assert old in text, text
    write_lf(path, text.replace(old, new))


def staged(world, clone: Path) -> tuple[int, list[tuple[str, str]], str | None, dict]:
    """`check --tree staged`: its exit, its findings, its stamp's configuration line and its JSON payload."""
    text = world.tessr(clone, "check", "--tree", "staged", "--verbose")
    payload = world.tessr(clone, "check", "--tree", "staged", "--json")
    findings = [(error["code"], error["location"]) for error in payload.json()["errors"]]
    assert text.code == payload.code, f"text and JSON agree on the exit:\n{text.out}{text.err}\n{payload.out}"
    return payload.code, findings, stamp_block(text.out).configuration, payload.json()


def commit(world, clone: Path, tmp_path: Path, message: str) -> subprocess.CompletedProcess:
    return run_bounded(["git", "commit", "-q", "-m", message], cwd=clone, env={**world.env, **shim(tmp_path)},
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")


def test_ac125_adding_candidates_named_is_a_relocation_refused_for_the_link_it_brings_into_judgement(world, tmp_path):
    clone = adopted(world)
    assert world.tessr(clone, "setup", "hooks").code == 0
    configure(clone, TEMPLATE, NAMED)
    world.git(clone, "add", ".tessera/registries.toml")
    code, findings, configuration, _ = staged(world, clone)
    assert (code, findings) == (1, [DEAD_LINK]), \
        f"judged by its own configuration, eip-1.md's link is judged:\n  actual: {(code, findings)!r}"
    assert configuration == "configuration: staged (relocates ercs)", configuration
    refused = commit(world, clone, tmp_path, "candidates named")
    assert refused.returncode != 0 and "error[E-LINK-TARGET]: ERCS/eip-1.md:3:5" in refused.stdout, \
        f"the hook refuses the commit, exit {refused.returncode}:\n{refused.stdout}"


def test_ac125_with_the_file_in_history_landed_first_the_relocation_passes_and_lands_green(world, tmp_path):
    clone = adopted(world)
    configure(clone, TEMPLATE, TEMPLATE + '\n[citations]\nhistory = ["ERCS/eip-1.md"]\n')
    world.commit_all(clone, "eip-1.md records history")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "setup", "hooks").code == 0
    configure(clone, TEMPLATE, NAMED)
    world.git(clone, "add", ".tessera/registries.toml")
    code, findings, configuration, _ = staged(world, clone)
    assert (code, findings, configuration) == (0, [], "configuration: staged (relocates ercs)"), \
        f"actual: {(code, findings, configuration)!r}"
    passed = commit(world, clone, tmp_path, "candidates named")
    assert passed.returncode == 0, f"the hook passes the commit:\n{passed.stdout}"
    world.git(clone, "push", "-q", "origin", "main")
    landed = world.tessr(clone, "check", "--tree", "default", "--json")
    assert (landed.code, landed.json()["errors"]) == (0, []), f"the Default branch stays green:\n{landed.out}"


def test_ac125_a_candidates_change_beside_another_configuration_change_is_judged_the_same_way(world):
    clone = adopted(world)
    configure(clone, TEMPLATE, NAMED)
    configure(clone, 'title = "ERCs"', 'title = "Proposals"')
    world.git(clone, "add", ".tessera/registries.toml")
    code, findings, configuration, _ = staged(world, clone)
    assert (code, findings) == (1, [DEAD_LINK]), f"actual: {(code, findings)!r}"
    assert configuration == "configuration: staged (edits ercs; relocates ercs)", configuration


def test_ac125_with_the_file_in_history_in_the_same_commit_the_relocation_passes_and_tells_it(world):
    # refs: AC-125, AC-draft-2b4b1f-1
    clone = adopted(world)
    configure(clone, TEMPLATE, NAMED + '\n[citations]\nhistory = ["ERCS/eip-1.md"]\n')
    world.git(clone, "add", ".tessera/registries.toml")
    code, findings, _, payload = staged(world, clone)
    assert (code, findings) == (0, []), f"actual: {(code, findings)!r}"
    assert ("citations.history", "+= ERCS/eip-1.md") in loosened(payload), payload["configuration"]


def test_ac125_before_the_ledger_exists_the_change_is_a_redeclaration_projected_under_named(world):
    clone = adopted(world, ledger=False)
    configure(clone, TEMPLATE, NAMED)
    world.git(clone, "add", ".tessera/registries.toml")
    code, findings, configuration, payload = staged(world, clone)
    assert (code, findings) == (1, [DEAD_LINK]), f"actual: {(code, findings)!r}"
    assert configuration == "configuration: staged (redeclares ercs)", configuration
    projected = payload["projected"]["ercs"]
    assert (projected["counter"], projected["adopted"]) == (721, ["ERC-20", "ERC-721"]), \
        f"the projection is made under candidates = \"named\", eip-1.md no candidate:\n{projected}"
