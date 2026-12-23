"""A URL never leaves a view, and an export lists its edge only between two shown nodes (AC-draft-4ba790-6), over a
repository of its own exported with `tessr kb export`, then read as a knowledge folder."""

from __future__ import annotations

from pathlib import Path

import pytest

from support import kbimport
from support.kb import Run
from support.kbrepos import CONFIG, Sandbox
from support.urls import declaring

HOST = "https://git.example/acme/docs"
KIND = "ADR"
REGISTRIES = f"""\
schema = 15

[project]
name = "exported"

[registries.adr]
prefix = "{KIND}"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{{n:03}}-{{title}}.md"

[mcp]
clients = ["claude-code"]
"""
DECLARED = declaring(REGISTRIES, [HOST + "/blob/main/{path}"], adr=[HOST + "/pull/{n}"])
FIRST, SECOND, THIRD = "docs/adr/001-first.md", "docs/adr/002-second.md", "docs/adr/003-third.md"
UNGRANTED = f"[{KIND}-98]({HOST}/pull/98)\n"
"""An id with no document, which only the declared key keeps from being a finding of the tree."""
BODY = (f"# {KIND}-1 — First\n\n[third]({HOST}/pull/3)\n\n[second]({HOST}/pull/2)\n\n{HOST}/pull/2 in prose\n\n"
        f"[a source file]({HOST}/blob/main/src/x.py)\n\n[no document]({HOST}/pull/99)\n")
POLICIES = [None, "block", "remove", "allow", "redact"]


@pytest.fixture
def box(tmp_path: Path):
    made = Sandbox(tmp_path / "box")
    try:
        yield made
    finally:
        made.stop()


def cloned(box: Sandbox, registries: str, body: str) -> Path:
    """A clone of a remote whose Default branch holds `registries`, `body` as the first document and two more, adopted."""
    remote = box.bare("urls.git")
    clone = box.clone(remote, "urls")
    config = REGISTRIES + '\n[allocator]\nremote = "origin"\n'
    for path, text in {"README.md": "# Readme\n", "src/x.py": "X = 1\n", CONFIG: config, FIRST: body,
                       SECOND: f"# {KIND}-2 — Second\n", THIRD: f"# {KIND}-3 — Third\n"}.items():
        box.write(clone / path, text)
    box.commit_all(clone, "documents")
    box.push(clone)
    box.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    box.git(clone, "remote", "set-head", "origin", "--auto")
    box.tessr(clone, "init")
    box.identity(clone)
    box.tessr(clone, "adopt", "docs/adr")
    if registries != REGISTRIES:
        box.write(clone / CONFIG, registries + '\n[allocator]\nremote = "origin"\n')
        valid = box.tessr(clone, "setup", "validate", "--worktree", check=False)
        assert valid.returncode == 0, f"the configuration that declares the URLs is refused:\n{valid.stderr}"
        box.commit_all(clone, "declare the URLs", "--no-verify")
        box.push(clone)
    box.tessr(clone, "system", "fetch")
    return clone


def policy(dangling: str | None) -> str:
    lines = ["schema = 1", "[views.public]", 'include = ["adr"]', f'exclude = ["{KIND}-2"]']
    return "\n".join([*lines, *([f'dangling = "{dangling}"'] if dangling else [])]) + "\n"


def export(box: Sandbox, clone: Path, dangling: str | None) -> Run:
    out = box.root / f"out-{dangling}"
    box.write(out / "views.toml", policy(dangling))
    file = out / "public.kb.zip"
    done = box.tessr(clone, "kb", "export", "public", "--policy", str(out / "views.toml"), "--tree", "HEAD", "--out",
                     str(file), check=False)
    return Run(done.returncode, done.stdout, done.stderr, file)


def test_a_url_stays_as_written_under_every_policy_and_only_the_shown_edge_is_listed(box):
    # refs: AC-draft-4ba790-6
    text = BODY + "\n" + UNGRANTED
    clone = cloned(box, DECLARED, text)
    for dangling in POLICIES:
        run = export(box, clone, dangling)
        assert run.code == 0, f"dangling {dangling}: {run.err}"
        assert run.served(f"{KIND}-1").decode("utf-8").rstrip("\n") == text.rstrip("\n"), f"dangling {dangling}"
        items = run.citations()
        assert [(item["root"], item["kind"], item["to"]) for item in items] == [(f"{KIND}-1", "link", f"{KIND}-3")], items
        assert destination(items[0], text) == f"{HOST}/pull/3", items
        assert sorted({node["address"] for node in run.nodes()}) == [f"{KIND}-1", f"{KIND}-3"], run.nodes()
    trusted = export(box, clone, "block")
    folder = kbimport.folder(box.root / "reader/kb", [trusted.path], kbimport.trust(trusted=(trusted.path.name,)))
    try:
        brief = kbimport.cli(box, folder.parent, "brief", f"{KIND}-3", env={"TESSR_KB_DIR": str(folder)})
        assert brief.returncode == 0, brief.stderr
        citer = [line for line in brief.stdout.splitlines() if line.startswith(f"  {KIND}-1 ")]
        assert len(citer) == 1 and citer[0].endswith(" · link"), brief.stdout
    finally:
        kbimport.stop(box, folder)


def destination(item: dict, text: str) -> str:
    """The URL of an item's `destination`: itself, or the bytes of the served text that the range it holds today names."""
    held = item["destination"]
    return held if isinstance(held, str) else text.encode("utf-8")[held[0]:held[1]].decode("utf-8")


@pytest.mark.parametrize("keys", ["neither", "both"])
def test_a_link_by_url_to_a_withheld_document_still_refuses_the_export(box, keys):
    """With neither key this is the export of today. The line of the ungranted id is left out of that tree, which `check`
    would refuse for it before the residue is read."""
    # refs: AC-draft-4ba790-6
    link = f"\n[the second]({HOST}/blob/main/{SECOND})\n"
    clone = cloned(box, *((REGISTRIES, BODY + link) if keys == "neither" else (DECLARED, BODY + link + "\n" + UNGRANTED)))
    for dangling in POLICIES:
        run = export(box, clone, dangling)
        assert run.code == 1 and "error[E-KB-RESIDUE]" in run.err, f"dangling {dangling}: {run.out}{run.err}"
