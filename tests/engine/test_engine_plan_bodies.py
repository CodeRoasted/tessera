"""A body that carries `"plan": true` never writes (UG-21.1): whatever else it carries, `staged_if_policy` included,
the engine runs the plan of the endpoint it names, never its act.

The defect this pins lived in the engine's dispatch: a plan body with `staged_if_policy` fell through to the apply of
`mint`, `adopt`, `migrate`, `move`, `renumber`, `confirm`, `reset` and `purge`. So the property is read where it is
decided, from `Engine.dispatch` over every endpoint that has a plan, each body that asks for one, against a service
that records the member the dispatched job calls and its arguments and runs nothing (`_Recorder`). Whether that job
runs on the request's thread or the serial queue is the client's concern (`test_client_lost_answer.py`); here both
are run at once. The end-to-end proof, a real engine over a real clone whose ledger refs, index and files are read
before and after, is driven for the two bodies a client sends: the global registry's mint and the hook's staged
adopt, under the policy that makes the staged adopt write."""

from __future__ import annotations

import http.client
import json
from pathlib import Path
from typing import Any

import pytest

from support.names import GLOBAL_REGISTRIES, NAMES_REGISTRIES, names_fixture
from support.serving import STUB_CLONE, credential, serving_endpoint
from support.world import clone_of, write_lf
from tessr import API_VERSION, product_version
from tessr.doors.client import Client
from tessr.engine.engine import Engine, MintRequest, Progress
from tessr.foundation.wire import ENDPOINTS, PLAN, build_digest

PLAN_BODIES = ({"plan": True}, {"plan": True, "staged_if_policy": True})
"""Each body that asks for a plan: alone, and with the staged adoption's flag that once overrode it."""

STAGED_NEXT = 'send "staged_if_policy": true for the staged adoption, or leave it out'
"""The `next` of a plan row's refusal of a `staged_if_policy` neither `true` nor `false`: the hook's staged adoption
(UG-7.5), named as ADR-26 names an act: no apply step remains."""

ARGUMENTS = {"registry": "dec", "paths": ["docs/dec/a.md"], "path": "docs/elsewhere", "template": None,
             "from": "DEC-1", "to": "DEC-2", "pairs": [{"from": "DEC-1", "to": "DEC-2"}], "address": "DEC-1", "addresses": ["DEC-1"], "title": "A title", "include": [],
             "registries": ["dec"], "index_file": None, "commit": "HEAD"}
"""What each endpoint reads from its body, so a recorded call can be compared argument by argument."""


def _planned(body: dict[str, Any]) -> dict[str, tuple[str, tuple[Any, ...]]]:
    """The one call each endpoint's plan makes: the service member and its arguments."""
    return {
        "/v1/adopt": ("adopt", (["docs/dec/a.md"], True)),
        "/v1/migrate": ("migrate", ("dec", True)),
        "/v1/move": ("move", ("dec", "docs/elsewhere", None, True)),
        "/v1/renumber": ("renumber", (True, [("DEC-1", "DEC-2")])),
        "/v1/readdress": ("readdress", (True, "DEC-1", "DEC-2")),
        "/v1/confirm": ("confirm", (["DEC-1"], True)),
        "/v1/fix": ("fix", (True, ["docs/dec/a.md"])),
        "/v1/reset": ("reset", (body, True)),
        "/v1/purge": ("purge", (body, True)),
        "/v1/restore": ("restore", (body, True)),
        "/v1/clear": ("clear", (body, True)),
        "/v1/detect": ("detect", (["dec"], True, False)),
        "/v1/declare": ("declare_registry", ("docs/elsewhere", None, None, "A title", True,
                                              {"debt": [], "history": [], "exclude": [], "fix": []}, None, None, [], [], None)),
        "/v1/horizon": ("setup_horizon", ("HEAD", True)),
        "/v1/mint": ("mint_plan", (MintRequest("dec", "A title", False, (), None, True),)),
        "/v1/fetch": ("fetch", (True,)),
    }


class _Recorder:
    """Every member the dispatch names, each recording its call and running nothing."""

    def __init__(self):
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def __getattr__(self, name: str):
        def record(*args: Any) -> dict[str, Any]:
            self.calls.append((name, args))
            return {}
        return record


class _Running(Engine):
    """The engine's own dispatch, a read and a side effect each run at once on the test's thread; a mint act, which
    the queue runs as a request rather than a job, recorded as the act it is."""

    def read(self, job, progress):
        return job()

    def submit(self, job, progress):
        if callable(job):
            return job()
        self.service.calls.append(("mint", (job,)))
        return {}


def test_the_plan_rows_are_the_endpoints_whose_plan_this_file_records_and_retire():
    """Every plan row of the endpoint table but `retire`, whose plan is a name's or a release's (the tests below), is
    one of `_planned`'s, so a row added to the table's plan class is a row this file must say the plan of."""
    rows = sorted(row.path for row in ENDPOINTS if row.cls == PLAN and row.method == "POST")
    assert sorted([*_planned({}), "/v1/retire"]) == rows, rows


@pytest.mark.parametrize("body", PLAN_BODIES, ids=["plan", "plan-staged-if-policy"])
@pytest.mark.parametrize("path", sorted(_planned({})))
def test_a_plan_body_runs_the_plan_of_its_endpoint_and_nothing_else(path, body):
    sent = {**ARGUMENTS, **body}
    service = _Recorder()
    engine = _Running(service, "t" * 64, "6b" * 32, STUB_CLONE, 600.0)
    engine.dispatch("POST", path, dict(sent), Progress("probe"), None, None)
    assert service.calls == [_planned(sent)[path]], \
        f"POST {path} with {body} ran {service.calls}, not its plan alone (UG-21.1)"


@pytest.mark.parametrize("body", PLAN_BODIES, ids=["plan", "plan-staged-if-policy"])
def test_a_plan_body_of_a_names_retirement_runs_its_plan(body):
    service = _Recorder()
    engine = _Running(service, "t" * 64, "6b" * 32, STUB_CLONE, 600.0)
    engine.dispatch("POST", "/v1/retire", {"name": "Ledger", "by": "Allocation ledger", **body}, Progress("probe"),
                    None, None)
    assert service.calls == [("retire_name", ("Ledger", "Allocation ledger", True, False, False))], service.calls


@pytest.mark.parametrize("body", PLAN_BODIES, ids=["plan", "plan-staged-if-policy"])
def test_a_plan_body_of_an_entrys_release_runs_its_plan(body):
    service = _Recorder()
    engine = _Running(service, "t" * 64, "6b" * 32, STUB_CLONE, 600.0)
    engine.dispatch("POST", "/v1/retire", {"id": "GLOBAL-10", "reason": "", "by": None, "release": True, **body},
                    Progress("probe"), None, None)
    assert service.calls == [("retire", ("GLOBAL-10", "", None, True, True, False, False))], service.calls


def test_a_plan_body_naming_an_entry_alone_is_its_retirements_plan():
    """UG-9.3: `retire <id> --plan` is a plan of its own, served as the retirement's plan and never as the act."""
    service = _Recorder()
    engine = _Running(service, "t" * 64, "6b" * 32, STUB_CLONE, 600.0)
    engine.dispatch("POST", "/v1/retire", {"id": "GLOBAL-10", "plan": True}, Progress("probe"), None, None)
    assert service.calls == [("retire", ("GLOBAL-10", "", None, False, True, False, False))], service.calls


# -- end to end: a real engine, a real clone ---------------------------------------------------------------------

def _state(world, repo: Path) -> dict[str, object]:
    """Every ref (the ledgers' included), the index's bytes, and every file of the working tree."""
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)"),
            "index": (repo / ".git/index").read_bytes(), "files": files}


@pytest.mark.parametrize("body", PLAN_BODIES, ids=["plan", "plan-staged-if-policy"])
def test_a_plan_body_of_a_global_mint_leaves_the_ledgers_and_the_tree_unchanged(world, body):
    repo = names_fixture(world)
    before = _state(world, repo)
    status, answer = Client(repo).request("POST", "/v1/mint", {"registry": "global", "title": "Gate", **body})
    assert (status, answer.get("plan")) == (200, True), answer
    assert _state(world, repo) == before, f"a plan body of a mint wrote: {answer}"
    act = Client(repo).request("POST", "/v1/mint", {"registry": "global", "title": "Gate", "plan": False})
    assert act[0] == 200 and _state(world, repo) != before, f"the same mint as an act must write: {act}"


@pytest.mark.parametrize("body", PLAN_BODIES, ids=["plan", "plan-staged-if-policy"])
def test_a_plan_body_of_a_staged_adopt_leaves_the_ledgers_and_the_tree_unchanged(world, body):
    repo = names_fixture(world)
    world.write_config(repo, NAMES_REGISTRIES + "\n[policy]\nadopt_on_commit = true\n" + GLOBAL_REGISTRIES, remote="")
    world.commit_all(repo, "adopt on commit")
    write_lf(repo / "docs/dec/DEC-2.md", "# DEC-2 — Second decision\n\nBody.\n")
    world.git(repo, "add", "docs/dec/DEC-2.md")
    before = _state(world, repo)
    status, answer = Client(repo).request("POST", "/v1/adopt", {"paths": ["docs/dec/DEC-2.md"], "index_file": None,
                                                                **body})
    assert (status, answer.get("plan")) == (200, True), answer
    assert _state(world, repo) == before, f"a plan body of an adopt wrote: {answer}"
    act = Client(repo).request("POST", "/v1/adopt", {"staged_if_policy": True, "plan": False, "index_file": None})
    assert act[0] == 200 and _state(world, repo) != before, f"the staged adopt as an act must write: {act}"


# -- AC-237: a body the engine can read, and every field that classes a request a boolean -------------------------

PLAN_READERS = ("/v1/adopt", "/v1/migrate", "/v1/move", "/v1/renumber", "/v1/readdress", "/v1/confirm", "/v1/fix",
                "/v1/reset", "/v1/purge", "/v1/restore", "/v1/clear", "/v1/detect", "/v1/declare", "/v1/horizon", "/v1/mint", "/v1/retire",
                "/v1/fetch",
                "/v1/converge")
"""The endpoints that require `plan` as a boolean, as AC-237 lists them, `fetch`, a plan row (UG-17.1), and `fix`, a
plan row (ADR-26.2.5): every plan row, and `converge`."""
NO_PLAN = ({}, {"plan": 1}, {"plan": "false"}, {"plan": None})
"""A body without `plan`, and `plan` as neither `true` nor `false`."""
NOT_AN_OBJECT = {b"[]": "array", b'"x"': "string", b"1": "number", b"null": "null",
                 b"\xff{}": "bytes that are not UTF-8", b"{not json": "text that is not JSON",
                 b"[" * 100_000 + b"]" * 100_000: "JSON nested deeper than the engine reads",
                 b"1" * 5_000: "a JSON integer longer than the engine reads"}
"""Bodies that are not a JSON object, as AC-237 lists them, each with the `found` its refusal names."""
NOT_AN_OBJECT_ON = ("/v1/resolve", "/v1/mint")
"""A read row and a plan row."""


def test_the_endpoints_that_read_plan_are_the_plan_rows_and_converge():
    assert sorted(PLAN_READERS) == sorted([row.path for row in ENDPOINTS if row.cls == PLAN] + ["/v1/converge"])


def _raw(world, repo: Path, path: str, data: bytes) -> tuple[int, dict[str, Any]]:
    """`POST path` with `data` as its body, sent as this build's client sends it but without a door header."""
    info = serving_endpoint(world, repo)
    headers = {**credential(info["key"], clone_of(repo), "POST", path), "X-Tessera-API": str(API_VERSION),
               "X-Tessera-Engine": product_version(), "X-Tessera-Build": build_digest(),
               "Content-Type": "application/json"}
    connection = http.client.HTTPConnection("127.0.0.1", info["port"], timeout=120)
    try:
        connection.request("POST", path, body=data, headers=headers)
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def test_ac237_a_body_the_engine_cannot_class_is_refused_at_its_path_and_changes_nothing(world):
    """Each of the eighteen endpoints that read `plan`, without it and with `plan` neither `true` nor `false`; each plan
    row with `staged_if_policy` neither `true` nor `false`; and a read row and a plan row sent each body AC-237 lists
    that is not a JSON object: each is refused `E-CLI-USAGE` at the endpoint's path, never `E-ENGINE-INTERNAL`, a body
    that is not an object naming its JSON type or why it cannot be read, and the working tree, the index and every ref
    are byte-unchanged after it."""
    repo = names_fixture(world)
    before = _state(world, repo)
    client = Client(repo)
    cases: list[tuple[str, dict[str, Any] | bytes, str | None]] = [
        (path, body, None) for path in PLAN_READERS for body in NO_PLAN]
    cases += [(row.path, {"plan": True, "staged_if_policy": 1}, "1") for row in ENDPOINTS if row.cls == PLAN]
    cases += [(path, data, found) for path in NOT_AN_OBJECT_ON for data, found in NOT_AN_OBJECT.items()]
    assert len(cases) == 18 * 4 + 17 + 2 * 8, len(cases)
    for path, sent, found in cases:
        status, answer = (client.request("POST", path, sent) if isinstance(sent, dict)
                          else _raw(world, repo, path, sent))
        error = answer.get("error", {})
        shown = sent if isinstance(sent, dict) else sent[:40]
        assert (status, error.get("code"), error.get("location")) == (422, "E-CLI-USAGE", path), (path, shown, answer)
        assert found is None or error.get("found") == found, (path, shown, error)
        assert not (isinstance(sent, dict) and "staged_if_policy" in sent) or error.get("next") == STAGED_NEXT, \
            (path, shown, error)
        assert _state(world, repo) == before, f"POST {path} {shown!r} changed the clone: {answer}"
