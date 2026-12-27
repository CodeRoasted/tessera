"""What our own exporter writes is merged and served, whatever the view keeps of a Citation that leaves it
(ADR-30.2.5, ADR-38): each view of one repository under each way of `dangling`, with its history and without. The
repository is the view fixture, whose names file links to a section of a decision, and whose tasks, in one file, cite one
decision each, one of them beside a link that a view can take out."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from support import kbimport
from support.kb import Exporter, canonical, manifest_with, raw_zip, unzipped
from support.kbrepos import ADR_1_MOVED, ADR_2, Sandbox, view_fixture
from tessr.engine.kbservice import KnowledgeService
from tessr.foundation.errors import TesseraError

FILE = "x.kb.zip"
DECISION, WITHHELD = "ADR-1", "ADR-2"
VIEWS = {"names": 'include = ["lexicon"]', "decisions": 'include = ["adr"]', "tasks": 'include = ["tasks"]',
         "names-and-tasks": 'include = ["lexicon", "tasks"]', "whole": 'include = ["*"]',
         "one-decision": f'include = ["{DECISION}"]', "no-section": f'include = ["*"]\nexclude = ["{DECISION}.2"]',
         "no-second": f'include = ["*"]\nexclude = ["{WITHHELD}"]', "no-first": f'include = ["*"]\nexclude = ["{DECISION}"]'}


@pytest.fixture(scope="module")
def graph(tmp_path_factory) -> dict[str, Any]:
    """The repository's graph at its commit."""
    box = Sandbox(tmp_path_factory.mktemp("exports") / "box")
    try:
        clone = view_fixture(box)
        names = (clone / "docs/lexicon.md").read_text("utf-8")
        inner = f"[the inner part]({Path(ADR_1_MOVED).relative_to('docs').as_posix()}#2-inner)"
        box.write(clone / "docs/lexicon.md", names.replace("| Aliases |\n|---|---|\n", "| Aliases | Meaning |\n|---|---|---|\n")
                  .replace("| Ledgers book |", f"| Ledgers book | {inner} |").replace("| Vault |  |", "| Vault |  | closed |"))
        tasks = (clone / "docs/tasks.md").read_text("utf-8")
        plan = f"[the plan]({Path(ADR_2).relative_to('docs').as_posix()})"
        box.write(clone / "docs/tasks.md", tasks.replace(f"It carries out {DECISION}.\n", f"It carries out {DECISION}, after {plan}.\n")
                  .replace("## JOB-2 — Second task\n", f"## JOB-2 — Second task\n\nIt carries out {DECISION} too.\n"))
        commit = box.commit_all(clone, "a name and a task that link")
        box.push(clone)
        box.tessr(clone, "check")
        yield json.loads(box.graph(clone, commit))
    finally:
        box.stop()


@pytest.fixture
def exported(graph, tmp_path, monkeypatch, capsys):
    def of(view: str, dangling: str, history: bool = False):
        folder = tmp_path / f"{view}-{dangling}-{history}"
        folder.mkdir()
        with monkeypatch.context() as patched:
            run = Exporter(folder, patched, capsys).run(
                f'schema = 1\n[views.v]\n{VIEWS[view]}\ndangling = "{dangling}"\nhistory = {str(history).lower()}\n', "v", answer=graph)
        assert run.code == 0, run.err
        return run
    return of


def served(where: Path, file: Path) -> KnowledgeService:
    folder = kbimport.folder(where / "kb", [], kbimport.trust(trusted=(FILE,)))
    (folder / FILE).write_bytes(file.read_bytes())
    service = KnowledgeService(folder, {"XDG_CACHE_HOME": str(where / "cache"), "HOME": str(where / "home")})
    service.load()
    return service


def questions(service: KnowledgeService, run) -> dict[str, Any]:
    """Each question that a reader asks of each node of the file, and of each target that a citation of it keeps."""
    nodes = {node["address"]: node for node in run.nodes()}
    asked: dict[str, Any] = {"kinds": service.kinds, "find": lambda: service.find({"words": ["decision"]}),
                             "find --plan": lambda: service.find({"plan": True}), "status": service.status}
    for address in dict.fromkeys([*nodes, *(line["to"] for line in run.citations() if line["to"])]):
        title = nodes.get(address, {}).get("title") or address
        for name, ask in (("brief", lambda at: service.brief(at, None)), ("resolve", lambda at: service.resolve(at, None)),
                          ("cites", service.cites), ("citers", lambda at: service.citers({"address": at}, False)),
                          ("hint", lambda at, title=title: service.hint(f"{at} and {title}", None))):
            asked[f"{name} {address}"] = lambda ask=ask, address=address: ask(address)
    for key in {node["registry"] for node in nodes.values()}:
        asked[f"list {key}"] = lambda key=key: service.list_entries(key, None, 0)
    return asked


@pytest.mark.parametrize("dangling", ["remove", "allow", "redact"])
@pytest.mark.parametrize("view", VIEWS)
def test_what_an_export_writes_is_merged_and_answers_each_question(exported, world, tmp_path, view, dangling):
    # refs: AC-draft-32c1f8-15
    wrong = []
    for history in (False, True):
        run = exported(view, dangling, history)
        where = tmp_path / f"served-{history}"
        service = served(where, run.file)
        merged = kbimport.cli(world, where, "kb", "merge", "kb", "--out", "m.kb.zip")
        if merged.returncode:
            wrong.append(f"history {history}, kb merge: {merged.stderr}")
        if service.served().refused:
            wrong.append(f"history {history}, left out: {service.served().refused}")
            continue
        for name, ask in questions(service, run).items():
            try:
                ask()
            except TesseraError:
                pass  # an answer: the view holds no such thing
            except Exception as error:
                wrong.append(f"history {history}, {name}: {type(error).__name__}: {error}")
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("without", ["JOB-1", "JOB-2"])
def test_a_brief_lists_each_citer_of_one_file_where_one_alone_has_no_range(exported, tmp_path, without):
    # refs: AC-draft-32c1f8-15, AC-326
    """A view of ours gives the range of every Citation or of none (AC-326). A file of another hand, or of an exporter before
    that rule, gives that of some."""
    run = exported("whole", "allow")
    members = unzipped(run.file.read_bytes())
    held = [json.loads(line) for line in members["citations.jsonl"].decode("utf-8").splitlines()]
    members["citations.jsonl"] = b"".join(canonical({**line, "range": None if line["root"] == without else {"line": 3, "start": 0, "end": 5}})
                                            for line in held)
    run.file.write_bytes(raw_zip(list(manifest_with(members).items())))
    lines = {line["root"]: line["range"] for line in run.citations() if line["to"] == DECISION and line["root"].startswith("JOB")}
    assert set(lines) == {"JOB-1", "JOB-2"} and [job for job in lines if lines[job] is None] == [without], f"the premise: {lines}"
    groups = served(tmp_path / "served", run.file).brief(DECISION, None)["cited_by"]
    citers = [citer["address"] for group in groups if group["address"] == DECISION for citer in group["citers"]]
    assert sorted(citer for citer in citers if citer.startswith("JOB")) == ["JOB-1", "JOB-2"], groups
