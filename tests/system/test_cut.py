"""AC-422: the public half of a private repository is the cut `tools/cut.py` makes of a commit from its declaration
`private/cut.toml` (ADR-33.2.10). On a small repository, the cut removes a declared row with the blank line after it, a
declared path and a declared field with its value and its table of the shape, rewrites the configuration, a dropped
registry's key leaving the `cites` list of a kept registry's field, writes again the agent files `tessr setup agents`
wrote, drops an `[identity]` table the declaration lists and keeps any other, and refuses a public file that cites what
it leaves out, holds a dropped registry's token or opens a line with a left-out field's label, naming the file and
line; with no declaration, it is the commit's tree.
No file of this repository holds a private registry's id (`ci/private_ids.py`, every one the private repository
declares). The same token, read from the same script, is the `tessera` job's guard over what no file holds: a pull
request whose title, body, head branch or commit message holds one is refused, naming where it stands, the branch read
in any case and the rest in the case of an id, and one naming only public entries and ordinary words passes."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import tomllib
from pathlib import Path

import pytest

from support.world import (REPO, local_repo_with, run_bounded,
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


def cut(cwd: Path, out: Path, env: dict[str, str] | None = None):
    return run_bounded([sys.executable, str(CUT), "HEAD", str(out)], cwd=cwd, env=env, capture_output=True,
                       encoding="utf-8")


def private_tokens(root: Path) -> list[str]:
    """Each line of a file git tracks at `root` that holds a private registry's id, code included."""
    listed = run_bounded(["git", "ls-files", "-z"], cwd=root, capture_output=True, encoding="utf-8")
    assert listed.returncode == 0, listed.stderr
    return [f"{rel}:{number}: {match[0]}" for rel in listed.stdout.split("\0") if rel and (root / rel).is_file()
            for number, line in enumerate((root / rel).read_bytes().decode("utf-8", "replace").split("\n"), 1)
            for match in TOKEN.finditer(line)]


@pytest.mark.reads_repository
def test_a_public_repositorys_files_hold_nothing_private(world):
    """Goes when a script of the `tessera` job refuses a private registry's id in a file: until then nothing else does.
    A file that holds one, in a code span, is found first."""
    planted = world.repo("planted")
    write_lf(planted / "notes.md", f"# Notes\n\nMeasured in `{held('AUD')}`.\n")
    world.commit_all(planted, "a private id")
    assert private_tokens(planted) == [f"notes.md:3: {held('AUD')}"]
    declared = tomllib.loads((REPO / ".tessera/registries.toml").read_text("utf-8"))["registries"]
    assert {registry["prefix"] for registry in declared.values()}.isdisjoint(PRIVATE_PREFIXES), sorted(declared)
    assert private_tokens(REPO) == []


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


IDENTITY = """
[identity]
baseline = "%s"
"""


def small(world, name: str, readme: str, declaration: str | None = DECLARATION) -> Path:
    files = {"docs/notes.md": NOTES, "docs/ms.md": "# Measures\n\n## MS-1 — A run\n\nIt cites NOTE-1.\n",
             "docs/readme.md": readme, **({"private/cut.toml": declaration} if declaration else {})}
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
@pytest.mark.parametrize("kept", [False, True], ids=["listed", "not listed"])
def test_the_cut_drops_an_identity_table_its_declaration_lists_and_keeps_any_other_as_written(world, tmp_path, kept):
    # refs: AC-422
    repo = small(world, "cut-identity", "# Readme\n",
                 DECLARATION.replace('"identity", ', "") if kept else DECLARATION)
    baseline = world.git(repo, "rev-parse", "HEAD")
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + IDENTITY % baseline)
    world.commit_all(repo, "the identity baseline")
    out = tmp_path / "public"
    run = cut(repo, out, world.env)
    assert run.returncode == 0, run.stderr
    text = (out / ".tessera/registries.toml").read_text("utf-8")
    assert tomllib.loads(text).get("identity") == ({"baseline": baseline} if kept else None), text
    assert (IDENTITY % baseline).strip() in text if kept else baseline not in text, text


@pytest.mark.runs_scripts
def test_with_no_declaration_the_cut_is_the_commits_tree_byte_for_byte(world, tmp_path):
    # refs: AC-422
    """Its row, its field and its token of every registry included; what the commit does not hold is not in it."""
    repo = small(world, "cut-undeclared", "# Readme\n\nSee NOTE-2 and `MS-1`.\n", None)
    write_lf(repo / "untracked.md", "# Untracked\n")
    out = tmp_path / "public"
    run = cut(repo, out, world.env)
    assert run.returncode == 0, run.stderr
    paths = world.git(repo, "ls-tree", "-r", "--name-only", "HEAD").splitlines()
    assert sorted(path.relative_to(out).as_posix() for path in out.rglob("*") if path.is_file()) == sorted(paths)
    held_there = {path: run_bounded(["git", "cat-file", "blob", f"HEAD:{path}"], cwd=repo, capture_output=True).stdout
                  for path in paths}
    assert {path: (out / path).read_bytes() for path in paths} == held_there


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
