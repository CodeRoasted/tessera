"""The cite-from policy (UG-14.4, ADR-21): AC-161. A registry's `shape.cited_from` names the places its entries may
be cited from, its own entries always admitted; absent, a durable registry may be cited from anywhere and a temporary
one from the entries of every temporary registry (rooting, AC-128). A citation from a place the policy does not admit
is `E-CITE-FROM` in a staged tree and in a commit, allowed in the working tree."""

from __future__ import annotations

from pathlib import Path

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "citedfrom"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.adr.shape]
cited_from = ["notes"]

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
"""

DEC_1 = "# DEC-1 — One\n\nThe first decision.\n"
TASKS = "# Tasks\n\n## JOB-1 — First\n\nDo it.\n\n## JOB-2 — Second\n\nAfter JOB-1.\n"
BASE = {"docs/adr/DEC-1.md": DEC_1, "docs/adr/DEC-2.md": "# DEC-2 — Two\n\nBuilds on DEC-1.\n",
        "docs/notes/NOTE-1.md": "# NOTE-1 — Note\n\nSee DEC-1.\n", "docs/tasks.md": TASKS}
CITING = {"docs/tasks.md": TASKS.replace("Do it.\n", "Do it, as DEC-1 says.\n"),
          "src/main.py": "# implements DEC-1\n",
          "README.md": "# Readme\n\nSee JOB-1.\n",
          "docs/adr/DEC-1.md": DEC_1 + "\nIt waits for JOB-1.\n"}
PREAMBLE = "# Tasks\n\nThe plan; JOB-1 first.\n" + TASKS[len("# Tasks\n"):]


def repo_with(world, registries: str = REGISTRIES, name: str = "citedfrom") -> Path:
    return local_repo_with(world, BASE, registries=registries, name=name)


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return payload["errors"]


def located(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in errors_of(result)]


def position(text: str, token: str) -> str:
    """`<line>:<column>` of the first occurrence of `token`, a whole address, in `text`."""
    for number, line in enumerate(text.split("\n"), start=1):
        if token in line:
            return f"{number}:{line.index(token) + 1}"
    raise AssertionError(f"{token} is not in {text!r}")


EXPECTED = [("E-CITE-FROM", "README.md:" + position(CITING["README.md"], "JOB-1")),
            ("E-CITE-FROM", "docs/adr/DEC-1.md:" + position(CITING["docs/adr/DEC-1.md"], "JOB-1")),
            ("E-CITE-FROM", "docs/tasks.md:" + position(CITING["docs/tasks.md"], "DEC-1")),
            ("E-CITE-FROM", "src/main.py:" + position(CITING["src/main.py"], "DEC-1"))]


def test_ac161_a_citation_from_a_place_the_policy_does_not_admit_is_refused_at_commit(world):
    repo = repo_with(world)
    clean = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (clean.code, errors_of(clean)) == (0, []), \
        f"DEC-1 cited in NOTE-1 (admitted) and in DEC-2 (its own registry), JOB-1 in JOB-2 (temporary): {clean.out}"
    write(repo, CITING)
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, EXPECTED), staged.out
    by_path = {error["location"].split(":")[0]: error for error in errors_of(staged)}
    said = {path: (error["message"], error["expected"], error["found"], error["next"]) for path, error in by_path.items()}
    assert said == {
        "docs/tasks.md": ("JOB-1 cites DEC-1, an entry of registry adr, which may be cited only from the entries of adr "
                          "or notes", "DEC-1 cited from the entries of adr or notes", "it cited from JOB-1",
                          'move the citation, or add "tasks" to cited_from in [registries.adr.shape]'),
        "src/main.py": ("src/main.py cites DEC-1, an entry of registry adr, which may be cited only from the entries "
                        "of adr or notes", "DEC-1 cited from the entries of adr or notes",
                        "it cited from src/main.py",
                        'move the citation, or add "unregistered" to cited_from in [registries.adr.shape]'),
        "README.md": ("README.md cites JOB-1, an entry of the temporary registry tasks, which only a temporary entry "
                      "may cite: README.md would lose its meaning when JOB-1 is closed",
                      "JOB-1 cited from a temporary entry", "it cited from README.md",
                      "cite the durable record of what JOB-1 produced, or move the citation into a temporary entry"),
        "docs/adr/DEC-1.md": ("DEC-1 cites JOB-1, an entry of the temporary registry tasks, which only a temporary "
                              "entry may cite: DEC-1 would lose its meaning when JOB-1 is closed",
                              "JOB-1 cited from a temporary entry", "it cited from DEC-1",
                              "cite the durable record of what JOB-1 produced, or move the citation into a temporary "
                              "entry")}, \
        f"each E-CITE-FROM's subject is the citer, an entry's id or a path, and it names the places the policy admits " \
        f"(UG-14.4, AC-161):\n{said}"
    assert not any("class" in " ".join(texts) for texts in said.values()), f"no message names a class: {said}"
    worktree = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert (worktree.code, errors_of(worktree)) == (1, []), f"an unfinished finding is allowed in the working tree: {worktree.out}"
    sha = world.commit_all(repo, "cite from everywhere")
    committed = world.tessr(repo, "check", "--tree", sha, "--json")
    assert (committed.code, located(committed)) == (1, EXPECTED), committed.out


def test_ac161_unregistered_in_the_policy_admits_a_file_outside_every_entry(world):
    repo = repo_with(world, REGISTRIES.replace('cited_from = ["notes"]', 'cited_from = ["notes", "unregistered"]'),
                     name="unregistered")
    write(repo, {"src/main.py": CITING["src/main.py"], "README.md": CITING["README.md"],
                 "docs/tasks.md": CITING["docs/tasks.md"]})
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, [EXPECTED[0], EXPECTED[2]]), \
        f"src/main.py is admitted; README.md still roots JOB-1, and JOB-1's row is no admitted place: {staged.out}"
    refused = errors_of(staged)[1]
    assert (refused["message"], refused["expected"]) == (
        "JOB-1 cites DEC-1, an entry of registry adr, which may be cited only from the entries of adr or notes, or "
        "files outside every entry", "DEC-1 cited from the entries of adr or notes, or files outside every entry"), \
        f"a policy admitting unregistered names files outside every entry after the registries: {refused}"


def test_ac161_a_temporary_registry_declaring_no_policy_keeps_the_rooting_rule(world):
    repo = repo_with(world, name="rooting")
    write(repo, {"docs/tasks.md": PREAMBLE})
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, [("E-CITE-FROM", "docs/tasks.md:" + position(PREAMBLE, "JOB-1"))]), \
        f"a temporary file's preamble is lasting text, and JOB-2's row citing JOB-1 passes: {staged.out}"
    message = errors_of(staged)[0]["message"]
    assert message.startswith("the preamble of docs/tasks.md cites JOB-1, an entry of the temporary registry tasks, "), \
        f"a citation in a file registry's text outside every row names that preamble as its citer: {message}"


def test_ac161_brief_marks_each_refused_citer_outside_policy(world):
    repo = repo_with(world, name="brief")
    write(repo, CITING)
    world.git(repo, "add", "-A")
    payload = world.tessr(repo, "brief", "DEC-1", "--tree", "worktree", "--json").json()
    marked = {(item["path"], item["line"]): item["outside_policy"] for group in payload["cited_by"]
              for item in group["citers"]}
    assert marked == {("docs/adr/DEC-2.md", 3): False, ("docs/notes/NOTE-1.md", 3): False,
                      ("docs/tasks.md", 5): True, ("src/main.py", 1): True}, marked


def test_ac161_the_refusal_names_each_admitted_place_once_the_registry_first(world):
    repo = repo_with(world, REGISTRIES.replace('cited_from = ["notes"]', 'cited_from = ["adr", "notes"]'),
                     name="once")
    write(repo, {"src/main.py": CITING["src/main.py"]})
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, [EXPECTED[3]]), staged.out
    refusal = errors_of(staged)[0]
    assert refusal["expected"] == "DEC-1 cited from the entries of adr or notes", \
        f"adr, listed in its own cited_from, is named once and first: {refusal}"


MEMOS = """
[registries.memos]
prefix = "MEMO"
title = "Memos"
counter_start = 1

[registries.memos.storage]
kind = "directory"
path = "docs/memos"
"""


def drafting(world, repo: Path) -> None:
    """`repo` on the branch `work`, drafting every act, its line `drafting` committed (UG-3)."""
    world.git(repo, "checkout", "-q", "-b", "work")
    started = world.tessr(repo, "draft", "start")
    assert started.code == 0, started.out
    world.commit_all(repo, "Draft every act")


def minted(world, repo: Path, registry: str, title: str) -> str:
    """The Provisional id `tessr mint` prints for a draft of `registry` in a drafting tree."""
    result = world.tessr(repo, "mint", registry, title, "--json")
    assert result.code == 0, result.out
    provisional = result.json()["id"]
    assert "-draft-" in provisional, f"a drafting tree mints a Provisional id: {result.out}"
    return provisional


def test_ac161_a_draft_is_judged_from_its_registry(world):
    """A draft is the entry of its registry its final id will be (ADR-34.2.11.1): a draft of notes, a file named after
    its Provisional id, cites DEC-1 as NOTE-1 does, which adr's policy admits; a draft of memos and a drafted row of
    tasks cite it from places that policy does not admit, each refused under its Provisional id (UG-14.4)."""
    repo = repo_with(world, REGISTRIES + MEMOS, name="drafted")
    drafting(world, repo)
    note, memo = minted(world, repo, "notes", "Drafted note"), minted(world, repo, "memos", "Drafted memo")
    task = minted(world, repo, "tasks", "Drafted task")
    note_text = f"# {note} — Drafted note\n\nBuilds on DEC-1.\n"
    memo_text = f"# {memo} — Drafted memo\n\nBuilds on DEC-1.\n"
    tasks_text = (repo / "docs/tasks.md").read_text(encoding="utf-8") + "\nAs DEC-1 says.\n"
    assert f"## {task} — Drafted task\n" in tasks_text, tasks_text
    write(repo, {f"docs/notes/{note}.md": note_text, f"docs/memos/{memo}.md": memo_text, "docs/tasks.md": tasks_text})
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    memo_at = f"docs/memos/{memo}.md:" + position(memo_text, "DEC-1")
    task_at = f"docs/tasks.md:{tasks_text.count(chr(10))}:{len('As ') + 1}"
    assert (staged.code, located(staged)) == (1, [("E-CITE-FROM", memo_at), ("E-CITE-FROM", task_at)]), \
        f"the draft of notes is admitted, the draft of memos and the drafted row of tasks are not: {staged.out}"
    said = [(error["message"], error["found"], error["next"]) for error in errors_of(staged)]
    assert said == [
        (f"{memo} cites DEC-1, an entry of registry adr, which may be cited only from the entries of adr or notes",
         f"it cited from {memo}", 'move the citation, or add "memos" to cited_from in [registries.adr.shape]'),
        (f"{task} cites DEC-1, an entry of registry adr, which may be cited only from the entries of adr or notes",
         f"it cited from {task}", 'move the citation, or add "tasks" to cited_from in [registries.adr.shape]')], \
        f"each draft is named by its Provisional id, and the place to add is its registry: {said}"
    brief = world.tessr(repo, "brief", "DEC-1", "--tree", "staged", "--json").json()
    marked = {item["path"]: item["outside_policy"] for group in brief["cited_by"] for item in group["citers"]}
    assert marked == {"docs/adr/DEC-2.md": False, "docs/notes/NOTE-1.md": False, f"docs/notes/{note}.md": False,
                      f"docs/memos/{memo}.md": True, "docs/tasks.md": True}, \
        f"brief reads each draft's citation from its registry: {marked}"


def test_ac161_a_draft_written_in_a_former_prefix_is_refused_under_its_declared_id(world):
    """A drafted row of tasks whose heading writes the prefix tasks had before its change, JOB, is read in the declared
    one, WORK (ADR-1.2, ADR-2.2): its citation of DEC-1, from a place adr's policy does not admit, names the citer by
    the Provisional id in WORK, the id its validation grants from (UG-14.4)."""
    repo = repo_with(world, name="former")
    drafting(world, repo)
    task = minted(world, repo, "tasks", "Drafted task")
    tasks_text = (repo / "docs/tasks.md").read_text(encoding="utf-8") + "\nAs DEC-1 says.\n"
    write(repo, {"docs/tasks.md": tasks_text})
    world.commit_all(repo, "a drafted task citing DEC-1")
    world.git(repo, "checkout", "-q", "main")
    world.write_config(repo, REGISTRIES.replace('prefix = "JOB"', 'prefix = "WORK"'), remote="")
    world.commit_all(repo, "tasks takes WORK")
    assert world.tessr(repo, "setup", "converge").code == 0
    world.git(repo, "checkout", "-q", "work")
    world.git(repo, "merge", "-q", "--no-edit", "main")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    declared = "WORK" + task[len("JOB"):]
    refused = [(error["location"], error["found"]) for error in errors_of(staged) if error["code"] == "E-CITE-FROM"]
    assert refused == [(f"docs/tasks.md:{tasks_text.count(chr(10))}:{len('As ') + 1}", f"it cited from {declared}")], \
        f"{task}, written in the former prefix JOB, is the draft {declared}: {staged.out}"
