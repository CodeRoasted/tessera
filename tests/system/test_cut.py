"""AC-422: the public half is the cut `tools/cut.py` makes of a commit from its declaration `private/cut.toml`
(ADR-33.2.10). On the commit under test, the cut exits 0 (in the public half, whose tree holds no declaration, the
cut declares nothing private and is the tree itself), declares `scope = "tessera"` and no Measurements, Audits,
Baselines, Design notes or Tasks registry, no `[scopes]` and no `[identity]` but one naming a commit of the
repository's own Default branch, keeps no path the declaration lists, no file of it holds a token of a private
registry's prefix (`ci/private_ids.py`, every one the private repository declares), with or without a scope, a code
span's included, nor the row of an entry the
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
an old section written as the home COVERAGE.md gives it.
The same token, read from the same script, is the `tessera` job's guard over what no file holds: a pull request whose
title, body, head branch or commit message holds one is refused, naming where it stands, the branch read in any case
and the rest in the case of an id, and one naming only public entries and ordinary words passes."""

from __future__ import annotations

import fnmatch
import importlib.util
import json
import os
import re
import sys
import tomllib
from pathlib import Path

import pytest

from support.world import (REPO, SRC, clone_under_test, fetch_origin_ledgers, local_repo_with, run_bounded,
                           write_lf)

CUT = REPO / "tools" / "cut.py"
PRIVATE_IDS = REPO / "ci" / "private_ids.py"
_SPEC = importlib.util.spec_from_file_location("ci_private_ids", PRIVATE_IDS)
private_ids = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(private_ids)
PRIVATE_PREFIXES, TOKEN = private_ids.PRIVATE_PREFIXES, private_ids.TOKEN
"""The private registries' prefixes and their token, one definition: the CI's pull request step reads the same."""

AGENT_FILES = ["AGENTS.md", "llms.txt", ".claude/skills/tessera/SKILL.md"]
"""The files `tessr setup agents` writes that list the registries: the cut writes them again from its configuration."""
TESSR = {**os.environ, "PYTHONPATH": str(REPO / "src")}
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


def own_identity(config: dict, repo: Path) -> list[str]:
    """AC-422 as amended on 2026-12-13: the cut's configuration holds no `[identity]` table of the private repository,
    which names a private commit; an `[identity]` table it keeps names a commit of the repository's own Default branch,
    a first-parent commit of the commit under test. What departs from that, one line each."""
    table = config.get("identity")
    if table is None:
        return []
    baseline = table.get("baseline")
    first_parents = run_bounded(["git", "rev-list", "--first-parent", "HEAD"], cwd=repo, capture_output=True,
                                encoding="utf-8").stdout.split()
    return [] if baseline in first_parents else [f"[identity] baseline = {baseline!r} names no commit of the "
                                                  "repository's own Default branch"]


@pytest.mark.reads_repository
def test_ac422_the_cut_of_the_commit_under_test_holds_nothing_private(clone, public):
    out, summary, declared = public
    config = tomllib.loads((out / ".tessera/registries.toml").read_text("utf-8"))
    assert config["project"]["scope"] == "tessera", config["project"]
    prefixes = {registry["prefix"] for registry in config["registries"].values()}
    assert prefixes.isdisjoint(PRIVATE_PREFIXES), f"the cut declares a private registry: {sorted(prefixes)}"
    assert "scopes" not in config, sorted(config)
    assert own_identity(config, clone) == [], own_identity(config, clone)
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


@pytest.mark.reads_repository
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


@pytest.mark.reads_repository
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
schema = 15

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


@pytest.mark.runs_scripts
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


@pytest.mark.runs_scripts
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


# -- The same guard over a pull request's own words, ci/private_ids.py: its title, body, head branch and commits ------

def pull_request(world, tmp_path, *, title="A change", body="", branch="topic", messages=("A commit",)):
    """A repository whose `topic` brings one commit per message onto `main`, and the event of a pull request of it;
    the guard run on it, in it, as the `tessera` job runs it."""
    repo = world.repo("pull-request")
    world.git(repo, "checkout", "-q", "-b", "main")
    write_lf(repo / "file.txt", "base\n")
    base = world.commit_all(repo, "Base")
    world.git(repo, "checkout", "-q", "-b", branch)
    head = base
    for number, message in enumerate(messages):
        write_lf(repo / "file.txt", f"change {number}\n")
        head = world.commit_all(repo, message)
    event = tmp_path / "event.json"
    write_lf(event, json.dumps({"pull_request": {"title": title, "body": body, "base": {"sha": base},
                                                  "head": {"sha": head, "ref": branch}}}))
    return run_bounded([sys.executable, "-I", str(PRIVATE_IDS)], cwd=repo, capture_output=True, encoding="utf-8",
                       env={**world.env, "GITHUB_EVENT_PATH": str(event)}), head


def held(prefix: str, number: str = "3") -> str:
    """A private registry's id built at run time, so no line of this file holds one."""
    return f"{prefix}-{number}"


@pytest.mark.runs_scripts
@pytest.mark.parametrize("prefix", PRIVATE_PREFIXES)
def test_a_pull_request_whose_body_holds_a_private_id_is_refused_naming_its_line(world, tmp_path, prefix):
    run, _ = pull_request(world, tmp_path, body=f"Why.\n\nAs measured in {held(prefix)}.\n")
    assert run.returncode == 1, (run.returncode, run.stdout)
    assert f"::error title=private id::pull request body, line 3: {held(prefix)}… is a private registry's id" \
        in run.stdout, run.stdout


@pytest.mark.runs_scripts
def test_a_pull_request_whose_commit_message_holds_a_private_id_is_refused_naming_the_commit(world, tmp_path):
    run, head = pull_request(world, tmp_path, messages=("Clean first", f"Second\n\nFrom {held('TASK', '318')}."))
    assert run.returncode == 1, (run.returncode, run.stdout)
    assert f"commit {head[:12]} message, line 3: {held('TASK', '3')}…" in run.stdout, run.stdout
    assert run.stdout.count("::error ") == 1, run.stdout


@pytest.mark.runs_scripts
@pytest.mark.parametrize(("field", "words"), [
    ("title", {"title": f"Fix {held('PADR', '2')}"}),
    ("head branch", {"branch": f"fix/{held('AUD', '1')}"}),
    ("body", {"body": f"An example, `{held('AUD', '003')}`, in a code span."}),
    ("body", {"body": f"A scoped one, private::{held('PRUL', '9')}."}),
], ids=["the title", "the head branch", "a padded id in a code span", "a scoped id"])
def test_a_private_id_anywhere_in_the_pull_requests_words_is_refused(world, tmp_path, field, words):
    run, _ = pull_request(world, tmp_path, **words)
    assert run.returncode == 1 and f"pull request {field}, line 1: " in run.stdout, (run.returncode, run.stdout)


@pytest.mark.runs_scripts
@pytest.mark.parametrize("branch", [f"fix/{held(prefix.lower(), '110')}" for prefix in PRIVATE_PREFIXES] +
                         [f"wording/{held('Task', '267')}b", held("base", "64")])
def test_a_head_branch_naming_a_private_entry_in_any_case_is_refused(world, tmp_path, branch):
    run, _ = pull_request(world, tmp_path, branch=branch)
    assert run.returncode == 1 and "pull request head branch, line 1: " in run.stdout, (run.returncode, run.stdout)


@pytest.mark.runs_scripts
@pytest.mark.parametrize("branch", ["fix/task-list", "tasks/ac568-marks", "base-branch", "fix/mytask-3", "audit-3x",
                                    "fix/pac_1", "measure-2"])
def test_a_head_branch_with_a_private_prefix_as_a_word_and_no_digit_passes(world, tmp_path, branch):
    run, _ = pull_request(world, tmp_path, branch=branch)
    assert run.returncode == 0, (run.returncode, run.stdout)


@pytest.mark.runs_scripts
def test_the_title_body_and_commits_stay_case_sensitive(world, tmp_path):
    run, _ = pull_request(world, tmp_path, title=f"A {held('task', '1')} list", body=f"A {held('base', '64')} key.",
                          messages=(f"Read {held('meas', '2')} as a word",))
    assert run.returncode == 0, (run.returncode, run.stdout)


@pytest.mark.runs_scripts
def test_a_pull_request_naming_public_entries_and_ordinary_words_passes(world, tmp_path):
    body = ("Amends ADR-30.2 and AC-422; RUL-12, UG-3, UGD-7.1, EX-4, UC-2 and tessera::ADR-1 stand.\n"
            "A base-64 key, a TASKS-1 list, BASELINE-2, MEASURE-3, PACK-4, AUDIT-5, PADRE-6, the DNOTES-7, "
            "X-BASE-8, my_TASK-9 and a TASK- with no digit are ordinary words.\n")
    run, _ = pull_request(world, tmp_path, title="ADR-30: one example", body=body,
                          messages=("ADR-30: the example names ADR-003", "Merge AC-588's check"))
    assert run.returncode == 0, (run.returncode, run.stdout)
    assert run.stdout.strip() == ("private id: none in the title, the body, the head branch or the 2 commit messages; "
                                  "passes"), run.stdout


@pytest.mark.runs_scripts
def test_a_pull_request_whose_commits_the_checkout_lacks_cannot_be_judged(world, tmp_path):
    repo = world.repo("unjudged")
    event = tmp_path / "event.json"
    write_lf(event, json.dumps({"pull_request": {"title": "t", "body": None, "base": {"sha": "0" * 40},
                                                  "head": {"sha": "1" * 40, "ref": "b"}}}))
    run = run_bounded([sys.executable, "-I", str(PRIVATE_IDS)], cwd=repo, capture_output=True, encoding="utf-8",
                      env={**world.env, "GITHUB_EVENT_PATH": str(event)})
    assert run.returncode == 2 and "check out with fetch-depth: 0" in run.stdout, (run.returncode, run.stdout)


@pytest.mark.reads_repository
def test_the_required_tessera_job_runs_the_guard_on_every_pull_request_event_an_edit_included():
    workflow = (REPO / ".github/workflows/tessera.yml").read_text("utf-8")
    trigger = re.search(r"^  pull_request:\n    types: \[([^\]]*)\]$", workflow, re.MULTILINE)
    assert trigger and {"opened", "synchronize", "reopened", "edited"} <= {
        kind.strip() for kind in trigger[1].split(",")}, "tessera.yml: a body edited after the commits is not judged"
    step = re.search(r"^      - name: private ids\n(?:        .*\n)*?        run: (.*)$", workflow, re.MULTILINE)
    assert step and step[1] == "python3 ci/private_ids.py", "the tessera job runs no ci/private_ids.py step"


@pytest.mark.reads_repository
def test_ac422_the_public_repository_s_own_identity_baseline_is_kept(tmp_path, launcher_environment):
    """RUL-213.6's step 1 on the public repository: its configuration declares `[identity] baseline`, a commit of its
    own Default branch. The `[identity]` table judged is the one the commit under test declares; while it declares none,
    one is declared at its tip, in a configuration-only commit. The cut, which declares nothing private, keeps the
    table as declared, and the amended clause admits it."""
    clone = tmp_path / "tessr"
    clone_under_test(clone)
    fetch_origin_ledgers(clone, launcher_environment)
    try:
        registries = clone / ".tessera/registries.toml"
        text = registries.read_text("utf-8")
        declared = tomllib.loads(text).get("identity")
        if declared is None:
            tip = run_bounded(["git", "rev-parse", "HEAD"], cwd=clone, capture_output=True, encoding="utf-8")
            declared = {"baseline": tip.stdout.strip()}
            write_lf(registries, text + f'\n[identity]\nbaseline = "{declared["baseline"]}"\n')
            for argv in (["git", "add", ".tessera/registries.toml"],
                         ["git", "-c", "user.name=Ada", "-c", "user.email=ada@example.com", "commit", "-q",
                          "--no-verify", "-m", "the identity baseline at the tip"]):
                done = run_bounded(argv, cwd=clone, capture_output=True, encoding="utf-8")
                assert done.returncode == 0, done.stderr
        out = tmp_path / "public"
        run = cut(clone, out)
        assert run.returncode == 0, f"cut: exit {run.returncode}: {run.stderr}"
        config = tomllib.loads((out / ".tessera/registries.toml").read_text("utf-8"))
        assert config.get("identity") == declared, config.get("identity")
        assert own_identity(config, clone) == [], own_identity(config, clone)
        assert own_identity({"identity": {"baseline": "0" * 40}}, clone) != [], \
            "a baseline naming a commit of no history of this repository is refused"
    finally:
        run_bounded([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=clone, capture_output=True,
                    env=TESSR)
