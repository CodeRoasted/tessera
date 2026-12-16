"""AC-577: a public repository's Knowledge base file holds no byte of a private repository that the public tree does not
hold itself.

The two repositories are built here as Tessera's two are related: `private`, the scoped fixture, cites the public
repository `lib` through the scope `lib`, as Tessera's private repository cites the public one through `tessera`; it
holds a line of its own, `PRIVATE`, and a line `lib` holds too, `SHARED`. The public file is `lib` exported under
`[views.public] include = ["*"]`. The check (support/privatebytes.py) gathers the private repository's candidates at
its commit, drops each one the public tree holds, and looks for every other one in each member of the file.

A view that shows everything withholds nothing, so the view proves nothing here: the check does. That is why the check
is proved twice to fail, on the two ways a private line reaches a public text: copied into a shown Entry, and written in
a section a view must withhold, where a view that failed to withhold it (the mutant of `Selection.selects` that reads no
`exclude`) publishes it. In both the public tree the check compares against stays the public commit `P`, the tree whose
file is published, as AC-577 states it.

Every commit of the sandbox is dated (support/kbrepos.py); the fingerprints `tessr system identity` draws are random,
and the check reads them as candidates, never as an order."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from support.kbimport import trust
from support.kbrepos import ADR_1_MOVED, LIB, LINE, SECONDS, Sandbox, foreign, scoped_fixture, variant
from support.privatebytes import Candidate, candidates, check, dropped, members, report, tracked

PRIVATE = "This sentence stands in the private repository, and in no public file."
"""A line of the private repository alone, of 40 bytes or more."""
SHARED = "Both repositories hold this sentence, so it is no private byte at all."
"""A line both repositories hold: a candidate the public tree drops."""
PUBLIC_VIEW = 'schema = 1\n[views.public]\ninclude = ["*"]\n'
INTERNAL_VIEW = f'schema = 1\n[views.internal]\ninclude = ["*"]\nopen = ["{LIB}"]\n'
DEC_1 = "docs/dec/DEC-1.md"
DEC_1_HEADING = "# DEC-1 — Shared rule\n"


@dataclass
class Pair:
    """The two repositories: each clone, the public commit `P` and the private commit `Q`, the public file exported at
    `P`, and what the check reads of each repository."""

    box: Sandbox
    private: Path
    public: Path
    p: str
    q: str
    file: Path
    graph: dict[str, Any]
    private_files: dict[str, bytes]
    remote: str
    public_files: dict[str, bytes]

    def git(self, clone: Path):
        def run(*args: str) -> bytes:
            return subprocess.run(["git", *args], cwd=clone, env=self.box.env, capture_output=True, check=True,
                                  timeout=SECONDS).stdout
        return run

    def export(self, clone: Path, policy: str, view: str, tree: str, name: str) -> Path:
        policy_file = self.box.root / f"{name}.views.toml"
        self.box.write(policy_file, policy)
        file = self.box.root / f"{name}.kb.zip"
        self.box.tessr(clone, "kb", "export", view, "--policy", str(policy_file), "--tree", tree, "--out", str(file))
        return file

    def checked(self, file: Path) -> tuple[list[Candidate], list[Candidate], list[tuple[Candidate, str]]]:
        """AC-577's check of `file` against the private repository at `Q` and the public tree at `P`."""
        return check(self.graph, self.private_files, self.remote, self.public_files, file)


@pytest.fixture(scope="module")
def pair(tmp_path_factory: pytest.TempPathFactory):
    box = Sandbox(tmp_path_factory.mktemp("private-bytes") / "sandbox")
    try:
        private = scoped_fixture(box)
        public = box.root / "lib-clone"
        box.write(public / "README.md", f"# lib\n\n{SHARED}\n")
        p = box.commit_all(public, "lib: a readme")
        box.push(public)
        box.tessr(private, "system", "fetch")
        q = variant(box, private, "q", {ADR_1_MOVED: (LINE, LINE + f"It follows {foreign(LIB, 'DEC-1')}.\n")},
                    "the private repository cites lib's DEC-1 and keeps notes of its own",
                    added={"docs/internal.md": f"# Internal\n\n{PRIVATE}\n\n{SHARED}\n"})
        made = Pair(box, private, public, p, q, Path(), json.loads(box.graph(private, q)), {}, "", {})
        made.file = made.export(public, PUBLIC_VIEW, "public", p, "public")
        made.private_files = tracked(made.git(private), q)
        made.remote = made.git(private)("remote", "get-url", "origin").decode("utf-8").strip()
        made.public_files = tracked(made.git(public), p)
        yield made
    finally:
        box.stop()
        shutil.rmtree(box.root, ignore_errors=True)


def texts(candidates: list[Candidate]) -> set[str]:
    return {candidate.text for candidate in candidates}


PLANTED_GRAPH = {
    "nodes": [{"address": "ZZ-1", "title": "Secret plan"}, {"address": "ZZ-1.1-x", "title": "Short"}],
    "names": [{"address": "WORD-1", "names": ["Strongbox", "Vault"],
               "ended": [{"name": "Old strongbox", "state": "released"}]}],
    "identity": None, "coordinate": {"commit": "c" * 40}, "ledger_digest": "d" * 12}
"""A graph of every source of candidates: a section, a name below the floor, an ended name, and no fingerprint."""


def test_ac577_the_candidates_are_each_source_at_its_floor_and_a_crlf_line_is_its_lf_line():
    files = {"docs/notes/a-long-name.md": b"# A\r\n" + PRIVATE.encode() + b"  \r\nshort line\r\n",
             "x.bin": b"\0" + SHARED.encode(), "docs/b.md": b"\xff" + SHARED.encode()}
    found = {candidate.text: candidate.source for candidate in candidates(PLANTED_GRAPH, files, "https://e.invalid/r")}
    assert found == {
        "ZZ-1": "address", "Secret plan": "title of ZZ-1", "ZZ-1.1-x": "address",
        "Strongbox": "name of WORD-1", "Old strongbox": "name of WORD-1",
        "docs/b.md": "path", "docs/notes/a-long-name.md": "path", "a-long-name.md": "last segment of "
        "docs/notes/a-long-name.md", PRIVATE: "line 2 of docs/notes/a-long-name.md", "x.bin": "path",
        "c" * 40: "commit", "d" * 12: "Ledger digest", "https://e.invalid/r": "remote URL"}, found
    kept, held = dropped(candidates(PLANTED_GRAPH, files, ""), {"README.md": PRIVATE.encode() + b"\n",
                                                                "docs/b.md": b""})
    assert texts(held) == {PRIVATE, "docs/b.md"}, texts(held)


def test_ac577_no_candidate_of_the_private_repository_reaches_the_public_file(pair):
    kept, held, leaks = pair.checked(pair.file)
    print(report(kept, held, leaks))
    assert PRIVATE in texts(kept) and SHARED in texts(held), "the check keeps or drops what it should not"
    assert {pair.graph["identity"], pair.q, pair.graph["ledger_digest"], pair.remote} <= texts(kept), texts(kept)
    assert leaks == [], report(kept, held, leaks)


def test_ac577_a_private_line_copied_into_the_first_entry_is_named_with_its_member(pair):
    copied = variant(pair.box, pair.public, "copied", {DEC_1: (DEC_1_HEADING, f"{DEC_1_HEADING}\n{PRIVATE}\n")},
                     "lib: a line copied from the private repository")
    kept, held, leaks = pair.checked(pair.export(pair.public, PUBLIC_VIEW, "public", copied, "copied"))
    assert [(candidate.text, member) for candidate, member in leaks] == [(PRIVATE, "text.md")], \
        report(kept, held, leaks)
    assert f'leak: "{PRIVATE}" (line 3 of docs/internal.md) in text.md' in report(kept, held, leaks)


def test_ac577_a_private_line_in_a_section_the_view_withholds_reaches_no_member(pair):
    """The line stands in the public tree exported, in a section the view excludes: the cut keeps it out of every
    member, and a view that kept it would be named a leak, which the mutant of `Selection.selects` reading no `exclude`
    shows."""
    written = variant(pair.box, pair.public, "withheld",
                      {DEC_1: (DEC_1_HEADING, f"{DEC_1_HEADING}\n## 1. Internal\n\n{PRIVATE}\n")},
                      "lib: a section the public view withholds")
    section = next(node["address"] for node in json.loads(pair.box.graph(pair.public, written))["nodes"]
                   if node["parent"] == "DEC-1" and node["title"].endswith("Internal"))
    file = pair.export(pair.public, PUBLIC_VIEW + f'exclude = ["{section}"]\n', "public", written, "withheld")
    kept, held, leaks = pair.checked(file)
    assert PRIVATE in texts(kept) and leaks == [], report(kept, held, leaks)
    unzipped = members(file)
    assert json.loads(unzipped["manifest.json"])["stamp"]["view"]["withholds"] is True, "the view withheld nothing"
    assert b"[withheld]" in unzipped["text.md"], "the section was not cut"


def test_ac577_the_public_part_of_the_merged_file_is_the_public_file_byte_for_byte(pair):
    private_file = pair.export(pair.private, INTERNAL_VIEW, "internal", pair.q, "internal")
    folder = pair.box.root / "kb"
    folder.mkdir()
    for file in (private_file, pair.file):
        shutil.copy(file, folder / file.name)
    pair.box.write(folder / "trust.toml", trust(trusted=(private_file.name, pair.file.name)))
    merged = pair.box.root / "merged.kb.zip"
    pair.box.tessr(pair.box.root, "kb", "merge", str(folder), "--out", str(merged))
    public = members(pair.file)
    part = {name[len(f"parts/{LIB}/"):]: data for name, data in members(merged).items()
            if name.startswith(f"parts/{LIB}/") and not name.endswith(".sig")}
    assert part == public, sorted(name for name in {*part, *public} if part.get(name) != public.get(name))


def test_ac577_the_public_view_withholds_nothing_and_its_export_passed_the_residue_gate(pair):
    """The export of the module's fixture exited 0, so `check` and the residue gate passed; `withholds` is `false`: the
    view carries no proof, and AC-569's non-interference holds of a view that withholds nothing as of any."""
    stamp = json.loads(members(pair.file)["manifest.json"])["stamp"]
    assert stamp["view"]["withholds"] is False and stamp["commit"] == pair.p, stamp
