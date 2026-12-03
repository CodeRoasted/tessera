"""AC-422: the public half is the cut `tools/cut.py` makes of a commit from its declaration `private/cut.toml`
(ADR-33.2.10). On the commit under test, the cut exits 0 (in the public half, whose tree holds no declaration, the
cut declares nothing private and is the tree itself), declares `scope = "tessera"` and no Measurements, Audits,
Baselines, Design notes or Tasks registry, no `[scopes]` and no `[identity]`, keeps no path the declaration lists, no
file of it holds a token of those registries' prefixes, with or without a scope, nor the row of an entry the
declaration leaves out, no line of it opens with the label of a field the declaration leaves out, its configuration
declares no such field, and no agent file lists those registries. It carries the declared guide in place of the one
the commit holds, byte for byte, its depth a registry of its own: every path of a guide chapter written in any file of
the cut, a `see:` line's included, names a chapter of the new guide or its depth and a heading anchor that chapter
holds; no file names a chapter of the old guide; every address of the guide or its depth outside the citation
exclusions names a chapter and a section the new guide holds; each declared replacement stands in its file, and no
file names the private repository by its path; and no line of the cut holds a left-out field's label, wherever it
stands in the line, nor the rulings a block quote.
On a small repository, the cut removes a declared row with the blank line after it, a declared path and a declared
field with its value and its table of the shape, rewrites the configuration, a dropped registry's key leaving the
`cites` list of a kept registry's field, writes again the agent files `tessr setup agents` wrote, and refuses a
public file that cites what it leaves out, holds a dropped registry's token or opens a line with a left-out field's
label, naming the file and line; and a declared guide replaces the old, each link of an old chapter and each address of
an old section written as the home COVERAGE.md gives it."""

from __future__ import annotations

import fnmatch
import json
import os
import re
import sys
import tomllib
from pathlib import Path

import pytest

from support.world import REPO, SRC, clone_under_test, fetch_origin_ledgers, local_repo_with, run_bounded

pytestmark = pytest.mark.reads_repository

CUT = REPO / "tools" / "cut.py"
PRIVATE_PREFIXES = ("MEAS", "AUD", "BASE", "DNOTE", "TASK")
AGENT_FILES = ["AGENTS.md", "llms.txt", ".claude/skills/tessera/SKILL.md"]
"""The files `tessr setup agents` writes that list the registries: the cut writes them again from its configuration."""
TESSR = {**os.environ, "PYTHONPATH": str(REPO / "src")}
TOKEN = re.compile(rf"(?<![A-Za-z0-9_-])(?:[a-z0-9][a-z0-9-]*::)?(?:{'|'.join(PRIVATE_PREFIXES)})-[0-9]")
CHAPTER = re.compile(r"^[0-9]{3}-[^/]+[.]md$")
NUMBERED = re.compile(r"^#{2,6}[ \t]+([0-9]+(?:[.][0-9]+)*)[.][ \t]")


def cut(cwd: Path, out: Path, env: dict[str, str] | None = None):
    return run_bounded([sys.executable, str(CUT), "HEAD", str(out)], cwd=cwd, env=env, capture_output=True,
                       encoding="utf-8")


@pytest.fixture(scope="module")
def clone(tmp_path_factory, launcher_environment):
    """A clone of the commit under test with the origin's ledgers fetched once, as the dogfood test reads them; its
    engine is stopped afterwards."""
    path = tmp_path_factory.mktemp("cut") / "tessr"
    clone_under_test(path)
    fetch_origin_ledgers(path, launcher_environment)
    yield path
    run_bounded([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=path, capture_output=True, env=TESSR)


@pytest.fixture(scope="module")
def public(clone, tmp_path_factory):
    """The cut of the commit under test, made once: its tree, its summary and the declaration it was made from."""
    out = tmp_path_factory.mktemp("public") / "public"
    run = cut(clone, out)
    assert run.returncode == 0, f"cut: exit {run.returncode}: {run.stderr}"
    declaration = clone / "private/cut.toml"
    declared = {"paths": [], "entries": [], "names": [], "rows": {}, "fields": {}, "guide": {}, "replace": [],
                **(tomllib.loads(declaration.read_text("utf-8")) if declaration.is_file() else {})}
    return out, json.loads(run.stdout), declared


def text_files(root: Path):
    """Every file under `root` that reads as UTF-8, with its path relative to `root` and its text."""
    for path in sorted(root.rglob("*")):
        if path.is_file():
            try:
                yield path.relative_to(root).as_posix(), path.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                continue


def chapter_sections(path: Path) -> dict[str, str]:
    """A guide chapter's numbered sections, each with its heading's anchor (GitHub's, by tessr's own reading), and its
    other headings' anchors, each under its own `#anchor`."""
    sys.path.insert(0, str(SRC))
    from tessr.documents.anchors import heading_anchors

    data = path.read_bytes()
    lines = data.decode("utf-8").split("\n")
    found = {}
    for line, anchor in heading_anchors(data):
        number = NUMBERED.match(lines[line - 1])
        found[number[1] if number else f"#{anchor}"] = anchor
    return found


def test_ac422_the_cut_of_the_commit_under_test_holds_nothing_private(clone, public):
    out, summary, declared = public
    config = tomllib.loads((out / ".tessera/registries.toml").read_text("utf-8"))
    assert config["project"]["scope"] == "tessera", config["project"]
    prefixes = {registry["prefix"] for registry in config["registries"].values()}
    assert prefixes.isdisjoint(PRIVATE_PREFIXES), f"the cut declares a private registry: {sorted(prefixes)}"
    assert "scopes" not in config and "identity" not in config, sorted(config)
    listed = [f"{path}: {prefix}" for path in AGENT_FILES for prefix in PRIVATE_PREFIXES
              if f"`{prefix}`" in (out / path).read_text("utf-8")]
    assert listed == [], f"agent files of the cut listing a private registry: {listed}"
    left = [path for path in declared["paths"] if (out / path.rstrip("/")).exists()]
    assert left == [], f"declared paths the cut kept: {left}"
    tokens = [f"{path.relative_to(out)}:{number}: {match[0]}" for path in sorted(out.rglob("*")) if path.is_file()
              for number, line in enumerate(path.read_bytes().decode("utf-8", "replace").split("\n"), 1)
              for match in TOKEN.finditer(line)]
    assert tokens == [], f"files of the cut holding a private registry's token: {tokens}"
    for key, names in declared["fields"].items():
        label = re.compile(r"[ \t>*+-]*\*\*(?:" + "|".join(map(re.escape, names)) + r")\s*:\*\*")
        opened = [f"{path.relative_to(out)}:{number}" for path in sorted(out.rglob("*")) if path.is_file()
                  for number, line in enumerate(path.read_bytes().decode("utf-8", "replace").split("\n"), 1)
                  if label.match(line)]
        assert opened == [], f"lines of the cut opening a field of {key} the cut leaves out: {opened}"
        kept = [field["name"] for field in config["registries"][key].get("shape", {}).get("fields", [])]
        assert set(kept).isdisjoint(names), f"{key}: the cut's configuration declares a field it leaves out: {kept}"
        assert sorted(summary["fields"][key]) == sorted(names) and all(summary["fields"][key].values()), summary["fields"]
    declared_count = len(declared["entries"]) + len(declared["names"]) + sum(map(len, declared["rows"].values()))
    assert len(set(summary["entries"])) == declared_count, (summary["entries"], declared_count)
    for entry in summary["entries"]:
        answer = json.loads(run_bounded([sys.executable, "-m", "tessr", "resolve", entry, "--tree", "HEAD", "--json"],
                                        cwd=clone, capture_output=True, encoding="utf-8", env=TESSR).stdout)
        start, end = answer["bytes"]
        row = (clone / answer["path"]).read_bytes()[start:end]
        public = out / answer["path"]
        assert not public.exists() or row not in public.read_bytes(), f"{entry}: its row is in the cut"


def test_ac422_the_cut_carries_the_declared_guide_and_every_link_and_address_of_it_resolves(clone, public):
    out, summary, declared = public
    guide = declared["guide"]
    if not guide:
        pytest.skip("the commit under test declares no guide for its cut: its guide is its own")
    depth = guide["depth"]
    source = clone / guide["source"]
    old = tomllib.loads((clone / ".tessera/registries.toml").read_text("utf-8"))["registries"][guide["registry"]]
    old_path = old["storage"]["path"]
    config = tomllib.loads((out / ".tessera/registries.toml").read_text("utf-8"))
    assert config["registries"][guide["registry"]]["storage"]["path"] == guide["path"], config["registries"]
    assert (config["registries"][depth["key"]]["prefix"], config["registries"][depth["key"]]["storage"]["path"]) == \
        (depth["prefix"], depth["path"]), config["registries"][depth["key"]]
    rewritten = {*summary["guide"]["files"], *summary["configuration"].get("repository", {}),
                 *summary["configuration"].get("replaced", [])}
    """The files the cut wrote anew after placing the guide: a chapter among them differs from its source by those."""
    homes = {}
    for prefix, directory, written in ((old["prefix"], source, guide["path"]),
                                       (depth["prefix"], source / "depth", depth["path"])):
        chapters = {path.name: path for path in sorted(directory.iterdir()) if CHAPTER.match(path.name)}
        assert sorted(path.name for path in (out / written).iterdir()) == sorted(chapters), written
        for name, path in chapters.items():
            assert (out / written / name).read_bytes() == path.read_bytes() or \
                f"{written}/{name}" in rewritten, f"{written}/{name}: not the declared guide's"
            homes[(written, name)] = (prefix, int(name[:3]), chapter_sections(out / written / name))
    assert not (out / old_path).exists(), f"the old guide is in the cut: {old_path}"
    old_names = "|".join(re.escape(path.name) for path in (clone / old_path).iterdir() if CHAPTER.match(path.name))
    stale = re.compile(rf"{re.escape(old_path)}/(?:{old_names})")
    link = re.compile(r"(" + "|".join(re.escape(path) for path in (guide["path"], depth["path"])) +
                      r")/([0-9]{3}-[^)#\s`\"'\]]+[.]md)(?:#([^)\s`\"'\]]*))?")
    address = re.compile(rf"(?<![A-Za-z0-9_-])(?<!::)({old['prefix']}|{depth['prefix']})-([0-9]+)((?:[.][0-9]+)*)"
                         r"(?![0-9])")
    by_prefix = {(prefix, number): sections for prefix, number, sections in homes.values()}
    exclude = config.get("citations", {}).get("exclude", [])
    dead, old_links, unknown, see, links = [], [], [], 0, 0
    for rel, text in text_files(out):
        old_links += [f"{rel}: {match[0]}" for match in stale.finditer(text)]
        for match in link.finditer(text):
            links += 1
            see += rel == "src/tessr/foundation/errors.py"
            home = homes.get((match[1], match[2]))
            if home is None or (match[3] and match[3] not in home[2].values()):
                dead.append(f"{rel}: {match[0]}")
        if any(fnmatch.fnmatchcase(rel, pattern) for pattern in exclude):
            continue
        for match in address.finditer(text):
            sections = by_prefix.get((match[1], int(match[2])))
            if sections is None or (match[3] and match[3][1:] not in sections):
                unknown.append(f"{rel}: {match[0]}")
    assert old_links == [], f"files of the cut naming a chapter of the old guide: {old_links[:20]}"
    assert dead == [], f"links into the new guide naming no chapter or anchor of it: {dead[:20]}"
    assert unknown == [], f"addresses naming no chapter or section of the new guide: {unknown[:20]}"
    assert see > 0 and links >= see and summary["guide"]["links"] > 0 and summary["guide"]["addresses"] > 0, \
        (see, links, summary["guide"])
    for item in declared["replace"]:
        text = (out / item["path"]).read_text("utf-8")
        assert item["new"] in text and item["old"] not in text, item["path"]
    if declared.get("repository"):
        private = re.compile(rf"(?<![A-Za-z0-9_.:-]){re.escape(declared['repository']['from'])}(?![A-Za-z0-9_-])")
        named = [f"{rel}:{number}" for rel, text in text_files(out) for number, line in enumerate(text.split("\n"), 1)
                 if private.search(line)]
        assert named == [], f"lines of the cut naming the private repository by its path: {named[:20]}"


def test_ac422_the_cut_carries_none_of_the_left_out_fields_words(public):
    out, _, declared = public
    names = sorted({name for names in declared["fields"].values() for name in names})
    if not names:
        pytest.skip("the commit under test declares no field the cut leaves out")
    label = re.compile(r"\*\*(?:" + "|".join(map(re.escape, names)) + r")\s*:\*\*")
    held = [f"{rel}:{number}" for rel, text in text_files(out) for number, line in enumerate(text.split("\n"), 1)
            if label.search(line)]
    assert held == [], f"lines of the cut holding a left-out field's label: {held}"
    quoted = [number for key in declared["fields"] for number, line in enumerate(
        (out / tomllib.loads((out / ".tessera/registries.toml").read_text("utf-8"))["registries"][key]["storage"]
         ["path"]).read_text("utf-8").split("\n"), 1) if line.startswith(">")]
    assert quoted == [], f"block quotes left in the rulings: lines {quoted}"


SMALL = """\
schema = 14

[project]
name = "small"

[registries.note]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.note.storage]
kind = "file"
path = "docs/notes.md"

[registries.note.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[[registries.note.shape.fields]]
name = "Words"
required = false

[[registries.note.shape.fields]]
name = "Informs"
required = false
cites = ["note", "ms"]

[registries.ms]
prefix = "MS"
title = "Measures"
counter_start = 1

[registries.ms.storage]
kind = "file"
path = "docs/ms.md"

[registries.ms.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[citations]
exclude = ["docs/ms/raw/**", "tests/fixtures/**"]
"""
NOTES = ("# Notes\n\n## NOTE-1 — One\n\nFirst.\n\n## NOTE-2 — Two\n\nSecond, private.\n\n## NOTE-3 — Three\n\n"
         "**Words:**\n\n> Said so,\n> in two lines.\n\n**Informs:** NOTE-1.\n\nThird.\n")
SCOPED = "other" "::MS-1"
"""A dropped prefix's token with a foreign scope, written in two literals so this file itself cites no scope."""
DECLARATION = """\
scope = "small"
paths = ["docs/ms.md", "docs/ms/", "private/"]
registries = ["ms"]
tables = ["identity", "scopes"]
entries = []
rows = {note = [2]}
names = []
fields = {note = ["Words"]}
"""


def small(world, name: str, readme: str) -> Path:
    files = {"docs/notes.md": NOTES, "docs/ms.md": "# Measures\n\n## MS-1 — A run\n\nIt cites NOTE-1.\n",
             "docs/readme.md": readme, "private/cut.toml": DECLARATION}
    return local_repo_with(world, files, SMALL, name, adopt=("docs/notes.md", "docs/ms.md"))


def test_ac422_the_cut_removes_a_row_a_path_and_the_private_configuration(world, tmp_path):
    repo = small(world, "cut-small", "# Readme\n\nSee NOTE-1 and NOTE-3.\n")
    agents = world.tessr(repo, "setup", "agents", "--json")
    assert agents.code == 0, agents.out
    world.commit_all(repo, "agents")
    assert "`MS`" in (repo / "AGENTS.md").read_text("utf-8")
    out = tmp_path / "public"
    run = cut(repo, out, world.env)
    assert run.returncode == 0, f"cut: exit {run.returncode}: {run.stderr}"
    assert (out / "docs/notes.md").read_text("utf-8") == \
        "# Notes\n\n## NOTE-1 — One\n\nFirst.\n\n## NOTE-3 — Three\n\n**Informs:** NOTE-1.\n\nThird.\n"
    assert not (out / "docs/ms.md").exists() and not (out / "private").exists()
    config = tomllib.loads((out / ".tessera/registries.toml").read_text("utf-8"))
    assert config["project"]["scope"] == "small", config["project"]
    assert sorted(config["registries"]) == ["note"] and config["citations"]["exclude"] == ["tests/fixtures/**"], config
    assert config["registries"]["note"]["shape"]["fields"] == [{"name": "Informs", "required": False,
                                                                "cites": ["note"]}], config["registries"]["note"]
    summary = json.loads(run.stdout)
    assert (summary["fields"], summary["configuration"]["fields"]) == \
        ({"note": {"Words": 1}}, ["registries.note.shape.fields: Words"]), summary
    assert (summary["entries"], summary["paths"], summary["configuration"]["tables"],
            summary["configuration"]["named"]) == \
        (["NOTE-2"], ["docs/ms.md", "private/"], ["registries.ms"], ["registries.note.shape.fields.cites"]), summary
    assert summary["configuration"]["agents"] == AGENT_FILES, summary
    for path in AGENT_FILES:
        assert "`MS`" not in (out / path).read_text("utf-8") and "`NOTE`" in (out / path).read_text("utf-8"), path


@pytest.mark.parametrize(("readme", "finding"), [
    ("# Readme\n\nSee NOTE-2.\n", "docs/readme.md:3: NOTE-2 cites an entry the cut leaves out"),
    ("# Readme\n\nMeasured in `MS-1`.\n", "docs/readme.md:3: MS-1… holds a token of a registry the cut drops"),
    (f"# Readme\n\nSee {SCOPED}.\n", f"docs/readme.md:3: {SCOPED}… holds a token of a registry the cut drops"),
    ("# Readme\n\n> **Words:** as he said.\n", "docs/readme.md:3: > **Words:** opens a field the cut leaves out"),
], ids=["a citation of a cut entry", "a dropped prefix in a code span", "a dropped prefix with a scope",
        "a left-out field's label"])
def test_ac422_the_cut_refuses_a_public_file_that_names_the_private_half(world, tmp_path, readme, finding):
    repo = small(world, "cut-refused", readme)
    run = cut(repo, tmp_path / "public", world.env)
    assert run.returncode == 1 and f"cut: {finding}" in run.stderr.splitlines(), (run.returncode, run.stderr)
