"""AC-17 dogfooding, on this repository itself: the public half's registries are declared, the lexicon as the global
registry (ADR-23.2.5) and the others under `[registries]`, beside the private half's while it is declared here
(ADR-33.2.10), which this test does not judge; for the minted directory
registries (`adr`, `user-guide`), the storage names their numbering `file_name` and every file of the
storage directory is an entry file, or an entry's folder holding its entry file when the template names one, that `resolve --tree default` answers bound or followed at its own path, so an exact
move sync has not recorded yet still counts; for the file registries of
heading rows (`acceptance`, `rulings`), every row is an entry with an active row in the ledger, in id
order; each counter is at least the highest id; and no row or entry file is kept beside the line of the same tree's
`.tessera/moves` that retires its entry. AC-88, dogfooding
complete: every document of the public half's document registries is an entry at its path; every criterion is a row of
`docs/acceptance-criteria.md` shaped heading, blank line, text, whose text stands alone (no `Specified in` line,
no citation, by tessr's own citation rules, of a registry other than acceptance and the lexicon), and every row and
labelled sub-criterion is cited exactly once by a criteria list item of the ADRs or the user guide, which
carries no text below it, and no item names a criterion with no row; and the default branch passes
`tessr check --tree default` and briefs the name `registry` through the lexicon. Every test reads one coordinate:
a clone of the commit under test, its default branch too, with the origin's ledgers fetched once per module, which
needs the network, as the allocator does. The default branch is the one the commit under test lands as
(`landed_default_branch`): a drafting branch lands only once its draft is validated, so the clone validates it first,
and a commit the origin's default branch already holds landed as it is. AC-551 on this repository's own tree: the
Founder's long prompt that misspells "address" as "adress", which the documents only quote or show as code, is
offered Address as a near item, once the title table is complete. The validation of three drafts, beside those the
commit under test holds, in a fresh clone of this repository answers within the engine's answer bound, timed."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import pytest

from support.move import GUIDE_NEW, guide_repo
from support.world import (REPO, WAIT_SECONDS, clone_under_test, fetch_origin_ledgers, local_repo_with, run_bounded,
                           write_lf)
from tessr.citations.citations import scan_bytes, token_pattern
from tessr.documents.markdown import split_lines

DECLARED = {"acceptance": "AC", "adr": "ADR", "cases": "UC", "examples": "EX", "kb-guide": "KBG", "lexicon": "TERM",
            "rulings": "RUL", "user-guide": "UG", "user-guide-depth": "UGD"}
"""The public half's registries and the global one. `kb-guide` (ADR-30.2.9) is declared and holds no entry yet, so it
is in no table below, which judge the entries and ledgers of minted registries."""
PRIVATE_HALF = ("audit", "baseline", "design-notes", "measurements", "tasks")
"""The private half's registries, declared in this repository until the public half's snapshot leaves them out
(ADR-33.2.10, AC-422); the private half judges its own documents."""
CRITERIA = "docs/acceptance-criteria.md"
MOVES = ".tessera/moves"
ORIGIN_TIP = "refs/dogfood/origin-tip"
"""Where the clone holds the origin's default branch, fetched with its ledgers in one fetch (`fetch_origin_ledgers`)."""
NUMBERED = {"adr": "{PREFIX}-{n:03}-{title}.md", "user-guide": "{n:03}-{title}.md", "user-guide-depth": "{n:03}-{title}.md"}
ROWED = {"acceptance": CRITERIA, "rulings": "docs/rulings.md"}
FOLDER_ROWS = (r"docs/audit/[^/]+/README[.]md",)
"""A folder registry's documents in the synthetic repositories below: each entry's folder's README."""
DOCUMENT_ROWS = (r"docs/adr/[^/]+[.]md", r"docs/user-guide/[^/]+[.]md", r"docs/user-guide-depth/[^/]+[.]md")
CRITERION_ROW = re.compile(r"## (AC-[1-9][0-9]*) — ")
LIST_ITEM = re.compile(r"- (AC-[1-9][0-9]*(?:[.][0-9a-z]+)?) — ")
DRAFTED_ROW = re.compile(r"^## (AC-draft-[0-9a-f]+-[1-9][0-9]*) — ", re.MULTILINE)
SUB_CRITERION = re.compile(r"### [^ ]+ — .*[{]#([0-9a-z]+)[}]$")
SPECIFIED_IN = re.compile(r"[\s*_>]*Specified in\b")
LIST_MARKER = re.compile(r"(?:[-*+]|[0-9]+[.)])(?: |$)")
CITABLE_BY_CRITERIA = ("acceptance", "lexicon")
BOUND = ("bound", "followed")
FOUNDER_PROMPT = ("how does tessera work? Does the docs each have an idea? How do they cite each other, do i have to "
                  "put proper markers lile in rst, or the adress is resolved automatically?")
"""The Founder's example of a long prompt in which a declared idea is lost in the middle, "adress" misspelt."""
HINT_HEADER = ("tessr system hint: declared addresses this prompt names. Pointers, not answers: tessr brief <address "
               "or name> shows where each is written; read those lines before you answer.")


def git(*args: str, cwd: Path = REPO) -> str:
    proc = run_bounded(["git", *args], cwd=cwd, capture_output=True, encoding="utf-8")
    assert proc.returncode == 0, f"git {' '.join(args)} in {cwd}: exit {proc.returncode}: {proc.stderr}"
    return proc.stdout


@pytest.fixture(scope="module")
def clone(tmp_path_factory, launcher_environment):
    """A clone of the commit under test (`clone_under_test`) with the origin's ledgers fetched once, over the network as
    the allocator itself reads them, its default branch the one that commit lands as (`landed_default_branch`); its
    engine is stopped afterwards, and so it is when the setup fails once the clone exists: an engine left running
    fails, as the session's leak, a test of the same worker that has nothing to do with it."""
    path = tmp_path_factory.mktemp("dogfood") / "tessr"
    try:
        clone_under_test(path)
        fetch_origin_ledgers(path, launcher_environment, ORIGIN_TIP)
        landed_default_branch(path, ORIGIN_TIP)
        yield path
    finally:
        if path.exists():
            tessr(path, "system", "engine", "stop")


def tessr(cwd: Path, *argv: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
    return run_bounded([sys.executable, "-m", "tessr", *argv], cwd=cwd, env=env, capture_output=True,
                       encoding="utf-8")


def as_default_branch(clone: Path) -> None:
    """The clone's `HEAD`, on its default branch, made the remote's default branch too: the remote-tracking branch the
    default tree reads, and the branch of the remote `fetch_origin_ledgers` serves, so a fetch the clone makes moves
    neither back."""
    remote = tomllib.loads(git("show", "HEAD:.tessera/registries.toml", cwd=clone))["allocator"]["remote"]
    branch = git("branch", "--show-current", cwd=clone).strip()
    git("update-ref", f"refs/remotes/{remote}/{branch}", "HEAD", cwd=clone)
    git("push", "-q", remote, f"+HEAD:refs/heads/{branch}", cwd=clone)


def landed_default_branch(clone: Path, tip: str) -> None:
    """The clone's default branch made the tree the commit under test lands as. A tree drafts as `tessr status` says it
    (ADR-34.2.11.7): by the line `drafting` of its `.tessera/moves`, or by `policy.draft = "all"` on the Default branch,
    which writes no line (ADR-34.2.11.4). A drafting commit lands only once its draft is validated (UGD-3): `tessr draft
    stop` is run in the clone, against the remote `fetch_origin_ledgers` serves beside it, never the network origin,
    and what it writes is committed, as its `next:` line says, on the default branch. A commit `tip`, the origin's
    default branch, already holds has landed as it is, validated or not: its draft is never validated here, so a
    Provisional id that reached the default branch stays the `E-CITE-PROVISIONAL` it is. A tree that does not draft
    lands as it is."""
    status = tessr(clone, "status", "--json")
    assert status.returncode == 0, f"tessr status: exit {status.returncode}:\n{status.stdout}{status.stderr}"
    if not json.loads(status.stdout)["drafting"]["on"]:
        return
    held = run_bounded(["git", "merge-base", "--is-ancestor", "HEAD", tip], cwd=clone, capture_output=True)
    assert held.returncode in (0, 1), f"git merge-base --is-ancestor HEAD {tip}: exit {held.returncode}: {held.stderr}"
    if held.returncode == 0:
        return
    stopped = tessr(clone, "draft", "stop")
    assert stopped.returncode == 0, \
        f"the validation of the draft: exit {stopped.returncode}:\n{stopped.stdout}{stopped.stderr}"
    git("add", "-A", cwd=clone)
    if git("status", "--porcelain", cwd=clone):
        git("-c", "user.name=Validated", "-c", "user.email=validated@example.invalid", "commit", "-q", "-m",
            "Validate the draft", cwd=clone)
    as_default_branch(clone)


def resolve(cwd: Path, address: str) -> dict:
    """`resolve --tree default --json` of `address`: the engine's answer, an entry or a refusal, whatever the exit."""
    result = tessr(cwd, "resolve", address, "--tree", "default", "--json")
    assert result.returncode in (0, 1), f"resolve {address}: exit {result.returncode}: {result.stdout}{result.stderr}"
    return json.loads(result.stdout)


def answered(code: int, out: str) -> tuple[int, dict]:
    return code, json.loads(out) if code == 0 else {}


def judge_entry_files(cwd: Path, prefix: str, template: str, path: str, resolver) -> tuple[dict, list, list]:
    """A directory registry's entry files at HEAD, judged by `resolve --tree default` (AC-17): each file
    whose name the template numbers must resolve, bound or followed, at its own path; under a template with a
    directory part (`{PREFIX}-{n:03}-{title}/README.md`) each name of the storage directory is an entry's folder,
    and the entry file is the template's file inside it, the folder's other files being the entry's own. Returns
    the numbered files, those that do not, as (file, exit, state, path), and the names the template does not
    name."""
    listed = git("ls-tree", "--name-only", f"HEAD:{path}", cwd=cwd).split() if git(
        "ls-tree", "HEAD", path, cwd=cwd).strip() else []
    folder, _, leaf = template.rpartition("/")
    named = re.compile(re.escape(folder or leaf).replace(re.escape("{PREFIX}"), re.escape(prefix))
                       .replace(re.escape("{n:03}"), "([0-9]{3,})").replace(re.escape("{title}"), "[^/]+"))
    numbers = {(f"{name}/{leaf}" if folder else name): int(match[1]) for name in listed
               if (match := named.fullmatch(name)) and int(match[1]) > 0}
    unjudged = []
    for name, number in sorted(numbers.items()):
        code, answer = resolver(("resolve", f"{prefix}-{number}", "--tree", "default", "--json"))
        if code != 0 or answer.get("state") not in BOUND or answer.get("path") != f"{path}/{name}":
            unjudged.append((name, code, answer.get("state"), answer.get("path")))
    entries = {name.partition("/")[0] for name in numbers}
    return numbers, unjudged, sorted(set(listed) - entries)


def test_ac17_judges_an_entry_followed_across_an_unrecorded_move(world):
    repo = guide_repo(world, "dogfood-move")
    template = "{n:03}-{title}.md"
    moved = world.tessr(repo, "registry", "move", "guide", "--path", GUIDE_NEW, "--template", template)
    assert moved.code == 0, moved.err
    world.git(repo, "commit", "-q", "-m", "move the guide")

    def judge():
        return judge_entry_files(repo, "GD", template, GUIDE_NEW,
                                 lambda argv: answered((run := world.tessr(repo, *argv)).code, run.out))

    numbers, unjudged, _ = judge()
    assert (sorted(numbers.values()), unjudged) == ([1, 2, 3], []), ("landed, not synced", numbers, unjudged)
    states = {number: world.tessr(repo, "resolve", f"GD-{number}", "--tree", "default", "--json").json()["state"]
              for number in (1, 2, 3)}
    assert states == {1: "followed", 2: "followed", 3: "followed"}, states
    assert world.tessr(repo, "sync").code == 0
    assert judge()[1] == [], ("synced", judge())
    write_lf(repo / GUIDE_NEW / "004-stray.md", "# GD-4 — Stray\n\nNo entry.\n")
    world.commit_all(repo, "a file no entry answers")
    numbers, unjudged, _ = judge()
    assert [name for name, *_ in unjudged] == ["004-stray.md"], ("a file resolving to no entry", unjudged)


def heading_rows(cwd: Path, commit: str, rowed: str, prefix: str) -> list[str]:
    """The ids of the heading rows `rowed` holds at `commit`, in file order; none where it holds no such file."""
    shown = run_bounded(["git", "show", f"{commit}:{rowed}"], cwd=cwd, capture_output=True, encoding="utf-8")
    heading = re.compile(rf"## ({prefix}-[1-9][0-9]*) — ")
    return [match[1] for line in shown.stdout.splitlines() if (match := heading.match(line))] \
        if shown.returncode == 0 else []


def rows_without_an_active_entry(rows: list[str], recorded: dict[int, str], at_tip: list[str]) -> list[str]:
    """The rows of the judged commit (AC-17) that no ledger row answers as active, `recorded` the state of each number
    in the ledger as fetched and `at_tip` the rows of the origin's default branch fetched with it. A row whose entry
    the ledger ended (retired, removed) after the judged commit is no finding when that tip no longer holds it: the
    ending and the commit removing its row both landed after the judged commit, which held the row while its entry
    was active. A row the ledger never granted, or ended while the tip still holds it, stays a finding."""
    ended_since = {entry_id for entry_id in rows if entry_id not in at_tip}
    return [entry_id for entry_id in rows
            if (state := recorded.get(int(entry_id.split("-")[1]))) != "active"
            and not (state is not None and entry_id in ended_since)]


def retire_lines(cwd: Path, commit: str) -> dict[str, list[int]]:
    """The entries the Moves file of `commit` retires, each id with the numbers of its `retire` lines (a drafted
    retirement, ADR-34.2.9, which the validation keeps once it records it); none where `commit` holds no Moves file."""
    shown = run_bounded(["git", "show", f"{commit}:{MOVES}"], cwd=cwd, capture_output=True, encoding="utf-8")
    retired: dict[str, list[int]] = {}
    for number, line in enumerate(shown.stdout.split("\n") if shown.returncode == 0 else [], start=1):
        kind, _, rest = line.partition("\t")
        if kind == "retire" and rest:
            retired.setdefault(rest.partition("\t")[0], []).append(number)
    return retired


def kept_beside_their_retire(held: dict[str, str], retired: dict[str, list[int]]) -> list[str]:
    """The rows and entry files of a tree (`held`, each entry's id to its row or file) whose entry a line of the same
    tree's Moves file retires (`retired`, `retire_lines`), each a finding naming the entry, its row or file, and the
    line (AC-17): an ending lands in the pull request that removes its row or file (RUL-209)."""
    return [f"{entry_id} at {locator}, retired by {MOVES}:{number}"
            for entry_id, locator in sorted(held.items()) for number in retired.get(entry_id, [])]


@pytest.mark.reads_repository
def test_ac17_dogfooding(clone):
    registries = tomllib.loads(git("show", "HEAD:.tessera/registries.toml", cwd=clone))
    storage = {key: declared["storage"] for key, declared in registries["registries"].items()}
    lexicon = registries["global"]
    assert {**{key: reg["prefix"] for key, reg in registries["registries"].items() if key not in PRIVATE_HALF},
            lexicon["key"]: lexicon["prefix"]} == DECLARED
    fetched = f"refs/tessera/fetched/{registries['allocator']['remote']}"
    templates = {key: storage[key].get("file_name") for key in NUMBERED}
    retired = retire_lines(clone, "HEAD")
    assert templates == NUMBERED, f"minted directory registries naming another file_name: {templates}"
    for key, template in NUMBERED.items():
        assert storage[key]["kind"] == "directory", f"{key}: {storage[key]}"
        path = storage[key]["path"]
        numbers, unjudged, strays = judge_entry_files(clone, DECLARED[key], template, path, lambda argv: answered(
            (run := tessr(clone, *argv)).returncode, run.stdout))
        kept = kept_beside_their_retire({f"{DECLARED[key]}-{number}": f"{path}/{name}"
                                         for name, number in numbers.items()}, retired)
        assert kept == [], f"{key}: entry files kept beside the line of {MOVES} that retires their entry: {kept}"
        assert unjudged == [], f"{key}: entry files resolve answers neither bound nor followed: {unjudged}"
        counter = int(git("cat-file", "-p", f"{fetched}/{key}:counter", cwd=clone))
        assert counter >= max(numbers.values(), default=0), \
            f"{key}: ledger counter {counter} < highest id {max(numbers.values())}"
        assert strays == [], f"{key}: files in {path} that are not entry files named {template}: {strays}"
    for key, rowed in ROWED.items():
        assert storage[key] == {"kind": "file", "path": rowed}, storage[key]
        ref = f"{fetched}/{key}"
        entries = run_bounded(["git", "cat-file", "-p", f"{ref}:entries"], cwd=clone, capture_output=True,
                              encoding="utf-8")
        recorded = {int(line.split("\t")[0]): line.split("\t")[1] for line in entries.stdout.splitlines()} \
            if entries.returncode == 0 else {}
        rows = heading_rows(clone, "HEAD", rowed, DECLARED[key])
        numbers = [int(entry_id.split("-")[1]) for entry_id in rows]
        kept = kept_beside_their_retire({entry_id: f"{rowed}, row {entry_id}" for entry_id in rows}, retired)
        assert kept == [], f"{key}: rows kept beside the line of {MOVES} that retires their entry: {kept}"
        missing = rows_without_an_active_entry(rows, recorded, heading_rows(clone, ORIGIN_TIP, rowed, DECLARED[key]))
        assert missing == [], f"{key}: rows of {rowed} without an active ledger row: {missing}"
        assert numbers == sorted(numbers), f"{key}: rows of {rowed} not in id order: {numbers}"
        counter = int(git("cat-file", "-p", f"{ref}:counter", cwd=clone))
        assert counter >= max(numbers, default=0), f"{key}: ledger counter {counter} < highest id {max(numbers)}"


@pytest.mark.reads_repository
def test_ac88_check_default_passes(clone):
    result = tessr(clone, "check", "--tree", "default", "--json")
    payload = json.loads(result.stdout) if result.stdout.strip() else {}
    errors = [f"{e.get('code')} {e.get('location')}: {e.get('message')}" for e in payload.get("errors", [])]
    assert result.returncode == 0 and errors == [], \
        f"check --tree default exit {result.returncode}, {len(errors)} errors:\n" + "\n".join(errors[:50]) + result.stderr


UNGRANTED = f"AC-{10**6 - 1}"
"""A criterion number the ledger never granted: `README.md` citing it on the default branch is one `E-CITE-UNKNOWN`."""


@pytest.mark.reads_repository
def test_ac88_check_default_reports_a_finding_as_itself(tmp_path, launcher_environment):
    """The clone `test_ac88_check_default_passes` judges, with one finding planted on its default branch: `check`
    reports that finding and no other. A finding the ledger answers (`E-CITE-UNKNOWN`) starts a lazy fetch
    (ADR-26.2.8) from the clone's remote, so a remote that does not serve the ledgers fetched turns the finding into a
    missing ledger per registry (`E-CHECK-LEDGER`), a hole the repository's own clean tree, which never fetches,
    hides."""
    path = tmp_path / "tessr"
    clone_under_test(path)
    fetch_origin_ledgers(path, launcher_environment, ORIGIN_TIP)
    landed_default_branch(path, ORIGIN_TIP)
    readme = path / "README.md"
    readme.write_bytes(readme.read_bytes() + f"\nThe planted finding cites {UNGRANTED}.\n".encode())
    git("-c", "user.name=Planted", "-c", "user.email=planted@example.invalid", "commit", "-q", "-m", "plant",
        "README.md", cwd=path)
    as_default_branch(path)
    try:
        result = tessr(path, "check", "--tree", "default", "--json")
    finally:
        tessr(path, "system", "engine", "stop")
    payload = json.loads(result.stdout) if result.stdout.strip() else {}
    found = [(e.get("code"), e.get("location", "").split(":")[0]) for e in payload.get("errors", [])]
    assert found == [("E-CITE-UNKNOWN", "README.md")], (result.returncode, found, result.stderr)


def ledger_ids(cwd: Path, ledgers: str) -> list[str]:
    """Every active ledger row of a directory registry declared at HEAD, under `ledgers` (the ref prefix the
    ledgers were fetched or written to), in registry and number order."""
    registries = tomllib.loads(git("show", "HEAD:.tessera/registries.toml", cwd=cwd))["registries"]
    out = []
    for key, declared in sorted(registries.items()):
        entries = run_bounded(["git", "cat-file", "-p", f"{ledgers}/{key}:entries"], cwd=cwd, capture_output=True,
                              encoding="utf-8")
        for line in entries.stdout.splitlines() if entries.returncode == 0 else []:
            number, state, locator = line.split("\t")[:3]
            if state == "active" and not locator.startswith("#"):
                out.append(f"{declared['prefix']}-{number}")
    return out


def judge_documents(cwd: Path, rows: tuple[str, ...], stated: str, ledgers: str, resolver) -> dict[str, object]:
    """The documents of HEAD whose path matches one of `rows`, each judged an entry bound at its path (AC-88). The
    path of an entry is the one `resolve --tree default` answers for its id (`resolver`), never the path its
    ledger row recorded, so an exact move the ledger has not recorded yet still counts (followed).
    `resolver` answers the engine's JSON whatever its exit. A ledger row pending on the default branch (minted or
    adopted on a branch that has not landed, `E-RESOLVE-PENDING`) is no document of the branch and is not judged;
    every other row that does not resolve bound is red (unbound).
    Returns the pending ids and the findings by kind, each finding empty when the documents pass."""
    tracked = git("ls-tree", "-r", "--name-only", "HEAD", cwd=cwd).splitlines()
    documents = sorted(path for path in tracked if any(re.fullmatch(row, path) for row in rows))
    found = {"unrowed": [], "misnumbered": {}, "wrong": {}}
    answers = {entry_id: resolver(entry_id) for entry_id in ledger_ids(cwd, ledgers)}
    pending = [entry_id for entry_id, answer in answers.items()
               if answer.get("error", {}).get("code") == "E-RESOLVE-PENDING"]
    answers = {entry_id: answer for entry_id, answer in answers.items() if entry_id not in pending}
    found["unbound"] = {entry_id: answer.get("error", {}).get("code") or answer.get("state")
                        for entry_id, answer in answers.items()
                        if (answer.get("id"), answer.get("kind")) != (entry_id, "root")
                        or answer.get("state") not in BOUND}
    at_path = {answer.get("path"): entry_id for entry_id, answer in answers.items()
               if (answer.get("id"), answer.get("kind")) == (entry_id, "root") and answer.get("state") in BOUND}
    for path in documents:
        entry_id = at_path.get(path)
        if entry_id is None:
            found["unrowed"].append(path)
            continue
        number = re.search(stated, path)
        if number and entry_id.split("-")[1] != str(int(number[1])):
            found["misnumbered"][path] = entry_id
        answer = answers[entry_id]
        got = (answer.get("id"), answer.get("kind"), answer.get("state"), answer.get("path"))
        if got[:2] != (entry_id, "root") or got[2] not in BOUND or got[3] != path:
            found["wrong"][path] = got
    return {"documents": documents, "pending": pending, **found}


def test_ac88_judges_a_document_followed_across_an_unrecorded_move(world):
    """An exact move's commit, before `tessr sync` records it, leaves the ledger holding the old paths: every moved
    document is still an entry, resolving followed at its new path, so the AC-88 judgement passes."""
    repo = guide_repo(world, "dogfood-documents-move")
    moved = world.tessr(repo, "registry", "move", "guide", "--path", GUIDE_NEW, "--template", "{n:03}-{title}.md")
    assert moved.code == 0, moved.err
    world.git(repo, "commit", "-q", "-m", "move the guide")

    def judge():
        return judge_documents(repo, (rf"{GUIDE_NEW}/[^/]+[.]md",), r"/([0-9]{3,})-", "refs/tessera/alloc",
                               lambda entry_id: world.tessr(repo, "resolve", entry_id, "--tree", "default",
                                                            "--json").json())

    states = {number: world.tessr(repo, "resolve", f"GD-{number}", "--tree", "default", "--json").json()["state"]
              for number in (1, 2, 3)}
    assert states == {1: "followed", 2: "followed", 3: "followed"}, ("landed, not synced", states)
    clean = {"pending": [], "unrowed": [], "misnumbered": {}, "wrong": {}, "unbound": {}}
    found = judge()
    assert len(found.pop("documents")) == 3 and found == clean, ("landed, not synced", found)
    assert world.tessr(repo, "sync").code == 0
    found = judge()
    assert len(found.pop("documents")) == 3 and found == clean, ("synced", found)


FOLDER_REGISTRIES = """\
schema = 15

[project]
name = "folders"

[registries.review]
prefix = "REV"
title = "Reviews"
counter_start = 1

[registries.review.storage]
kind = "directory"
path = "docs/audit"
file_name = "{PREFIX}-{n:03}-{title}/README.md"
"""


def test_ac88_judges_an_unbound_audit_document_red(world):
    """An audit-shaped registry (an entry's folder holding its README and attached files): FOLDER_ROWS lists every
    folder's README as a document and none of the attached files, and a README no ledger row answers is red."""
    files = {"docs/audit/REV-001-first/README.md": "# REV-1 — First\n\nFound.\n",
             "docs/audit/REV-001-first/session.log": "a log naming REV-1\n",
             "docs/audit/REV-001-first/probe.py": "print('REV-1')\n",
             "docs/audit/REV-002-second/README.md": "# REV-2 — Second\n\nFound.\n"}
    repo = local_repo_with(world, files, FOLDER_REGISTRIES, "dogfood-audit", adopt=("docs/audit",))
    (repo / "docs/audit/REV-003-third").mkdir()
    write_lf(repo / "docs/audit/REV-003-third/README.md", "# REV-3 — Third\n\nNever minted.\n")
    world.commit_all(repo, "an audit document no ledger row answers")
    found = judge_documents(repo, FOLDER_ROWS, r"(?:^|/)REV-([0-9]{3,})-", "refs/tessera/alloc",
                            lambda entry_id: world.tessr(repo, "resolve", entry_id, "--tree", "default",
                                                         "--json").json())
    assert found == {"documents": ["docs/audit/REV-001-first/README.md", "docs/audit/REV-002-second/README.md",
                                   "docs/audit/REV-003-third/README.md"], "pending": [],
                     "unrowed": ["docs/audit/REV-003-third/README.md"], "misnumbered": {}, "wrong": {},
                     "unbound": {}}, found


def test_ac88_skips_a_row_pending_on_the_default_branch_and_judges_a_removed_one_red(world):
    """AC-88 as amended 2026-11-04: an entry minted on a branch that has not landed is pending on the default
    branch, no document of it, and not judged; a landed entry whose document is then removed stays red."""
    files = {"docs/audit/REV-001-first/README.md": "# REV-1 — First\n\nFound.\n",
             "docs/audit/REV-002-second/README.md": "# REV-2 — Second\n\nFound.\n"}
    repo = local_repo_with(world, files, FOLDER_REGISTRIES, "dogfood-pending", adopt=("docs/audit",))

    def judge():
        return judge_documents(repo, FOLDER_ROWS, r"(?:^|/)REV-([0-9]{3,})-", "refs/tessera/alloc",
                               lambda entry_id: world.tessr(repo, "resolve", entry_id, "--tree", "default",
                                                            "--json").json())

    world.git(repo, "switch", "-q", "-c", "lane")
    minted = world.tessr(repo, "mint", "review", "Third")
    assert minted.code == 0, minted.err
    world.commit_all(repo, "the lane's entry, not landed")
    world.git(repo, "switch", "-q", "main")
    assert "REV-3" in ledger_ids(repo, "refs/tessera/alloc"), "the lane's mint wrote no active ledger row"
    found = judge()
    assert found == {"documents": sorted(files), "pending": ["REV-3"], "unrowed": [],
                     "misnumbered": {}, "wrong": {}, "unbound": {}}, ("pending on main", found)
    world.git(repo, "rm", "-q", "-r", "docs/audit/REV-002-second")
    world.git(repo, "commit", "-q", "-m", "a landed entry's document removed")
    found = judge()
    assert found["pending"] == ["REV-3"] and list(found["unbound"]) == ["REV-2"], ("removed on main", found)


@pytest.mark.reads_repository
def test_ac88_every_migrated_document_resolves_by_path(clone):
    """Every document of the document registries (DOCUMENT_ROWS) on the default branch is an entry bound at its
    path, the one its ledger row's entry resolves to, whose
    number is the one its file name states when its registry's template carries one (`{PREFIX}-{n:03}-…`). A
    document with no row, or whose row does not resolve bound at its path (bound, or followed across an exact move
    the ledger has not recorded yet), is red, as is any ledger row that does not resolve bound, except a
    row pending on the default branch (minted on a branch that has not landed), which is not judged; adding a
    document needs no edit here."""
    remote = tomllib.loads(git("show", "HEAD:.tessera/registries.toml", cwd=clone))["allocator"]["remote"]
    found = judge_documents(clone, DOCUMENT_ROWS, r"(?:^|/)(?:ADR-)?([0-9]{3,})-",
                            f"refs/tessera/fetched/{remote}", lambda entry_id: resolve(clone, entry_id))
    assert found["documents"], f"no document matches {DOCUMENT_ROWS} on the default branch"
    assert found["unrowed"] == [], \
        f"documents on the default branch at which no active ledger row's entry resolves: {found['unrowed']}"
    assert found["misnumbered"] == {}, \
        f"documents whose id differs from the number their file name states: {found['misnumbered']}"
    assert found["wrong"] == {}, \
        f"documents not bound to their id at their path, (id, kind, state, path): {found['wrong']}"
    assert found["unbound"] == {}, \
        f"ledger rows, pending on the default branch aside, that do not resolve bound (id: code or state): " \
        f"{found['unbound']}"


@pytest.mark.reads_repository
def test_ac88_criteria_live_in_their_entries_and_are_cited(clone):
    data = git("show", f"HEAD:{CRITERIA}", cwd=clone).encode()
    rows: dict[str, list[str]] = {}
    owner: dict[int, str] = {}
    headings: list[str] = []
    current = None
    for source in split_lines(data):
        if match := CRITERION_ROW.match(source.text):
            current = match[1]
            headings.append(current)
            rows.setdefault(current, [])
        if current is not None:
            rows[current].append(source.text)
            owner[source.number] = current
    criteria = sorted(rows, key=lambda entry_id: int(entry_id.split("-")[1]))
    assert criteria, f"no criterion row in {CRITERIA} on the default branch"
    twice = sorted((entry_id for entry_id in rows if headings.count(entry_id) > 1), key=criteria.index)
    assert twice == [], f"criteria with more than one row heading in {CRITERIA}: {twice}"
    malformed = {entry_id: rows[entry_id][:4] for entry_id in criteria
                 if not (len(rows[entry_id]) > 2 and rows[entry_id][1] == "" and rows[entry_id][2].strip())}
    assert malformed == {}, f"rows not shaped row heading, blank line, text (first four lines shown): {malformed}"
    specified = {entry_id: found for entry_id in criteria
                 if (found := [line for line in rows[entry_id] if SPECIFIED_IN.match(line)])}
    assert specified == {}, f"rows still carrying a `Specified in` line: {specified}"
    text_at = {source.number: source.text for source in split_lines(data)}
    declared = tomllib.loads(git("show", "HEAD:.tessera/registries.toml", cwd=clone))["registries"]
    forbidden = sorted(declared[key]["prefix"] for key in declared if key not in CITABLE_BY_CRITERIA)
    foreign = [f"{citation.location} {citation.address} in {owner[citation.line]}: {text_at[citation.line]!r}"
               for citation in scan_bytes(CRITERIA, data, token_pattern(forbidden, [
                   declared[key]["prefix"] for key in declared if declared[key].get("cite_policy", "relaxed") == "relaxed"]))
               if citation.line in owner]
    assert foreign == [], f"criteria citing an address of the {'/'.join(forbidden)} registries: {foreign}"
    labels = [f"{entry_id}.{match[1]}" for entry_id in criteria for line in rows[entry_id]
              if (match := SUB_CRITERION.match(line))]
    addresses = criteria + labels
    tracked = git("ls-tree", "-r", "--name-only", "HEAD", cwd=clone).splitlines()
    items: dict[str, list[str]] = {}
    continued = []
    for path in sorted(name for name in tracked if re.fullmatch(r"docs/(adr|user-guide|user-guide-depth)/.+[.]md", name)):
        listed = [source.text for source in split_lines(git("show", f"HEAD:{path}", cwd=clone).encode())]
        for number, line in enumerate(listed, start=1):
            if match := LIST_ITEM.match(line):
                items.setdefault(match[1], []).append(f"{path}:{number}")
                below = listed[number] if number < len(listed) else ""
                if below.strip() and (below[0] in " \t" or not LIST_MARKER.match(below)):
                    continued.append(f"{path}:{number + 1} under {match[1]}: {below!r}")
    assert continued == [], f"criteria list items carrying text below the citation (indented or lazy): {continued}"
    uncited = {address: items.get(address, []) for address in addresses if len(items.get(address, [])) != 1}
    assert uncited == {}, \
        f"criteria not cited exactly once by a criteria list of the ADRs or the user guide, cited at: {uncited}"
    dangling = {address: items[address] for address in sorted(set(items) - set(addresses))}
    assert dangling == {}, f"criteria list items citing no row or labelled sub-criterion of {CRITERIA}: {dangling}"


@pytest.mark.reads_repository
def test_ac88_brief_registry_resolves_through_the_lexicon(clone):
    """`brief registry` matches the declared name `Registry`, a row of this repository's global registry (ADR-23.2.5):
    the node it briefs is that row, in the shipped declaring file `src/tessr/manual/words.md` (ADR-32.2.9), named by
    its name, never its number (ADR-23.2.10), while `--json` keeps its Address."""
    result = tessr(clone, "brief", "registry", "--tree", "default")
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert 'resolved: name "Registry"' in lines, result.stdout
    node = next((line for line in lines if line.startswith("node: ")), "")
    assert re.fullmatch(r"node: Registry · lexicon \(Names\) · src/tessr/manual/words[.]md:[0-9]+-[0-9]+ · bound",
                        node), result.stdout
    answer = json.loads(tessr(clone, "brief", "registry", "--tree", "default", "--json").stdout)
    assert re.fullmatch(r"TERM-[1-9][0-9]*", answer["node"]["address"]), answer["node"]


@pytest.mark.reads_repository
def test_ac551_the_founders_long_prompt_is_offered_address_on_this_repository(clone):
    """AC-551 on this repository's tree: its documents write "adress" only in backticks, double quotes and code, so
    the guard, which reads prose only, leaves it unguarded, and the Founder's long prompt is offered Address (its
    Address as `brief Address` resolves it), class `near`, span `adress`, and nothing else ("Tessera" is the project's
    own Entry; "cite" is no declared name). Asked again until the title table is complete, `WAIT_SECONDS` at most;
    then the text the door prints is the golden."""
    named = tessr(clone, "brief", "Address", "--json")
    assert named.returncode == 0, f"tessr brief Address --json: exit {named.returncode}:\n{named.stdout}{named.stderr}"
    address = json.loads(named.stdout)["resolved"]["address"]
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        result = tessr(clone, "system", "hint", "--json", FOUNDER_PROMPT)
        assert result.returncode == 0, \
            f"tessr system hint --json: exit {result.returncode}:\n{result.stdout}{result.stderr}"
        answer = json.loads(result.stdout)
        if not answer["partial"] or time.monotonic() >= deadline:
            break
        time.sleep(0.05)
    assert answer["partial"] is False, f"still partial {WAIT_SECONDS:.0f} s after the first prompt: {answer}"
    assert [(item["address"], item["class"], item["span"], item["why"]) for item in answer["items"]] == [
        (address, "near", "adress", 'did you mean, for "adress"')], answer
    printed = tessr(clone, "system", "hint", FOUNDER_PROMPT)
    assert (printed.returncode, printed.stdout, printed.stderr) == (
        0, f'{HINT_HEADER}\n- "Address" (did you mean, for "adress")\n', ""), printed


@pytest.mark.reads_repository
def test_the_committed_agent_files_are_what_setup_agents_generates(clone):
    """This repository runs its own agent output: `tessr setup agents` on the default branch rewrites no file and
    adds none (the instruction block, the skills, the Claude Code plugin), finds the `[mcp]` table the default branch
    declares listing Claude Code, and so names no commit. A generator change that is not regenerated here, or a hand
    edit inside a generated file, is red."""
    try:
        result = tessr(clone, "setup", "agents", "--json")
        assert result.returncode == 0, f"setup agents: exit {result.returncode}: {result.stdout}{result.stderr}"
        drift = git("status", "--porcelain", "--untracked-files=all", cwd=clone)
        diff = git("diff", "--stat", cwd=clone)
        assert drift == "", f"setup agents changed the default branch's agent files:\n{drift}{diff}\n{result.stdout}"
        answer = json.loads(result.stdout)
        wrote = [item["path"] for item in answer["files"] if item["changed"]]
        assert wrote == [], f"setup agents reports writes on a tree it left unchanged: {wrote}"
        assert (answer["mcp"], answer["next"]) == ("declared", None), \
            f"the default branch's [mcp] table does not list claude-code: {answer['mcp']}, next {answer['next']}"
    finally:
        git("checkout", "-q", "--", ".", cwd=clone)
        git("clean", "-q", "-fd", cwd=clone)


WORK_REGISTRIES = """\
schema = 15

[project]
name = "dogfood-rows"

[registries.work]
prefix = "WRK"
title = "Work"
counter_start = 1

[registries.work.storage]
kind = "file"
path = "docs/work.md"

[registries.work.rows]
on = "heading"
level = 2
"""


def test_ac17_a_row_ended_after_the_judged_commit_is_no_finding_and_one_never_granted_is(world):
    """The history of a retire pushed while a run judges an earlier commit: C holds WRK-1 and WRK-2, both active;
    the ledger then retires WRK-2, and D removes its row. Judged at C against that ledger, the origin's tip being D,
    WRK-2 is no finding, where the reading against C alone (the old one) found it; while D has not landed, the tip
    still holding the row, it is one. A row the ledger never granted, written by hand, is a finding either way."""
    repo = local_repo_with(world, {"docs/work.md": "# Work\n"}, WORK_REGISTRIES, "dogfood-rows")
    for title in ("One", "Two"):
        assert world.tessr(repo, "mint", "work", title).code == 0
    judged = world.commit_all(repo, "two work items")
    retired = world.tessr(repo, "retire", "--now", "WRK-2", "--force", "--reason", "done")
    assert retired.code == 0, retired.out + retired.err
    text = (repo / "docs/work.md").read_text("utf-8")
    write_lf(repo / "docs/work.md", text[:text.index("\n## WRK-2 — ")] + "\n")
    tip = world.commit_all(repo, "WRK-2's row removed")
    entries = git("cat-file", "-p", "refs/tessera/alloc/work:entries", cwd=repo)
    recorded = {int(line.split("\t")[0]): line.split("\t")[1] for line in entries.splitlines()}
    rows = heading_rows(repo, judged, "docs/work.md", "WRK")
    assert (rows, recorded) == (["WRK-1", "WRK-2"], {1: "active", 2: "retired"}), (rows, recorded)
    assert rows_without_an_active_entry(rows, recorded, heading_rows(repo, tip, "docs/work.md", "WRK")) == []
    assert rows_without_an_active_entry(rows, recorded, rows) == ["WRK-2"], "the tip still holding the row"
    by_hand = [*rows, "WRK-9"]
    assert rows_without_an_active_entry(by_hand, recorded, heading_rows(repo, tip, "docs/work.md", "WRK")) == \
        ["WRK-9"]


def test_ac17_a_row_kept_beside_its_drafted_retire_is_a_finding_and_its_removal_is_none(world):
    """A drafting branch retires WRK-2 (`tessr retire`, a line of its Moves file) and keeps its row: the judgement of
    its tree finds the row, naming the entry, the row and the line, and so does the judgement of the tree it lands as
    once its draft is validated, which keeps the line (`landed_default_branch`, the dogfood test's coordinate); the
    same tree with the row removed holds none. WRK-1, which no line retires, is never a finding."""
    repo = local_repo_with(world, {"docs/work.md": "# Work\n"}, WORK_REGISTRIES, "dogfood-ending")
    for title in ("One", "Two"):
        assert world.tessr(repo, "mint", "work", title).code == 0
    world.commit_all(repo, "two work items")
    world.git(repo, "switch", "-q", "-c", "ending")
    started = world.tessr(repo, "draft", "start")
    assert started.code == 0, started.out + started.err
    retired = world.tessr(repo, "retire", "WRK-2", "--force", "--reason", "done")
    assert retired.code == 0, retired.out + retired.err
    kept = world.commit_all(repo, "WRK-2 retired, its row kept")
    lines = retire_lines(repo, kept)
    assert list(lines) == ["WRK-2"], ("the drafted retirement", git("show", f"{kept}:{MOVES}", cwd=repo))

    def judged(commit: str) -> list[str]:
        rows = heading_rows(repo, commit, "docs/work.md", "WRK")
        return kept_beside_their_retire({entry_id: f"docs/work.md, row {entry_id}" for entry_id in rows},
                                        retire_lines(repo, commit))

    assert judged(kept) == [f"WRK-2 at docs/work.md, row WRK-2, retired by {MOVES}:{lines['WRK-2'][0]}"]
    validated = world.tessr(repo, "draft", "stop")
    assert validated.code == 0, validated.out + validated.err
    landed = world.commit_all(repo, "validate the draft")
    assert judged(landed) == \
        [f"WRK-2 at docs/work.md, row WRK-2, retired by {MOVES}:{retire_lines(repo, landed)['WRK-2'][0]}"]
    text = (repo / "docs/work.md").read_text("utf-8")
    write_lf(repo / "docs/work.md", text[:text.index("\n## WRK-2 — ")] + "\n")
    removed = world.commit_all(repo, "WRK-2's row removed with its ending")
    assert heading_rows(repo, removed, "docs/work.md", "WRK") == ["WRK-1"]
    assert judged(removed) == [], "the ending landed with its row removed"


THREE_DRAFTS = ("A first drafted criterion", "A second drafted criterion", "A third drafted criterion")
"""The drafts validated by `test_the_validation_of_three_drafts_answers_within_the_engines_answer_bound`."""


@pytest.mark.slow
@pytest.mark.reads_repository
def test_the_validation_of_three_drafts_answers_within_the_engines_answer_bound(tmp_path, launcher_environment):
    """A fresh clone of the commit under test, the origin's ledgers fetched into it, three criteria drafted and
    committed on its default branch as the dogfood fixture lands a drafting branch (`landed_default_branch`): `tessr
    draft stop`, the validation the validator bot runs on every approved pull request, answers before the answer bound
    the engine names in `engine.json` passes, timed from the command's start, the engine's own start included. Past
    the bound the client stops waiting and reports `E-ENGINE-LOST`, as it did for three drafts on 2026-12-13. A commit
    under test that drafts criteria of its own has them validated with the three: the validation grants each drafted
    row of the criteria file once, and no other."""
    clone = tmp_path / "tessr"
    try:
        clone_under_test(clone)
        fetch_origin_ledgers(clone, launcher_environment, ORIGIN_TIP)
        started = tessr(clone, "draft", "start")
        assert started.returncode == 0, f"tessr draft start: exit {started.returncode}:\n{started.stdout}{started.stderr}"
        three = []
        for title in THREE_DRAFTS:
            minted = tessr(clone, "mint", "acceptance", title)
            assert minted.returncode == 0 and "(provisional)" in minted.stdout, \
                f"tessr mint acceptance {title!r}: exit {minted.returncode}, a provisional id expected:\n" \
                f"{minted.stdout}{minted.stderr}"
            three.append(minted.stdout.split("\t")[0])
        git("add", "-A", cwd=clone)
        git("-c", "user.name=Drafted", "-c", "user.email=drafted@example.invalid", "commit", "-q", "-m",
            "Three drafted criteria", cwd=clone)
        as_default_branch(clone)
        drafted = DRAFTED_ROW.findall(git("show", f"HEAD:{CRITERIA}", cwd=clone))
        assert len(set(three)) == len(THREE_DRAFTS) and set(three) <= set(drafted), \
            f"the drafted rows {drafted} do not hold the three minted, {three}"
        tessr(clone, "system", "engine", "stop")
        began = time.monotonic()
        stopped = tessr(clone, "draft", "stop")
        elapsed = time.monotonic() - began
        bound = json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["answer_seconds"]
        assert stopped.returncode == 0, \
            f"the validation of three drafts: exit {stopped.returncode} after {elapsed:.1f} s, the engine's answer " \
            f"bound {bound} s:\n{stopped.stdout}{stopped.stderr}"
        granted = re.findall(r"^granted (AC-draft-[0-9a-f]+-[0-9]+) -> AC-[1-9][0-9]*", stopped.stdout, re.MULTILINE)
        assert sorted(granted) == sorted(drafted), \
            f"the validation granted {granted}, one grant per drafted row of {drafted} expected:\n{stopped.stdout}"
        assert elapsed < bound, \
            f"the validation of three drafts answered in {elapsed:.1f} s, past the engine's answer bound of {bound} s, " \
            f"after which the client reports E-ENGINE-LOST"
    finally:
        if clone.exists():
            tessr(clone, "system", "engine", "stop")
