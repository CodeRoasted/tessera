"""Each `E-ENGINE-INTERNAL` adds one record to `engine.log`: the request's method and endpoint, the phase, every
frame of the traceback and the type of each exception, and no exception's text, which can quote what no file may keep
(ADR-3.2).

The engine is a real process that a `sitecustomize` arms: a fault written to a file is raised by the next call of the
`Service` method it names, 20 calls below it, and the file is removed. Each log is read once its engine has stopped, so
no test waits for a line. A record is one line: its head is compared whole, and its trace, whose layout is not decided,
by the names it must hold."""

from __future__ import annotations

import json
import re
import secrets
from pathlib import Path

import pytest

from support.odd import Watched, odd_repo_of_its_own
from support.world import write_lf
from tessr.doors.client import Client

FAULT_ENV = "TESSR_TEST_FAULT"
CALLS = 20
FRAMES = [f"planted_call_{at}" for at in range(1, CALLS + 1)] + ["planted_bottom"]
TYPES = ["PlantedFault", "PlantedCause"]
FAULT_SHIM = """
import json as _json
import os as _os
import sys as _sys
if "tessr.engine.engine" in _sys.orig_argv:
    from tessr.engine.service import Service as _Service
    _types = [type(name, (Exception,), {}) for name in ("PlantedFault", "PlantedCause")]
    _calls = []
""" + "".join(f"""
    def {name}(plan, given):
        return _calls[{at}](plan, given)
    _calls.append({name})
""" for at, name in enumerate(FRAMES[:-1], start=1)) + """
    def planted_bottom(plan, given):
        fault, cause = (kind(text + given) for kind, text in zip(_types, plan["texts"]))
        for noted, note in zip((fault, cause), plan["notes"]):
            noted.add_note(note + given)
        try:
            raise cause
        except Exception as caught:
            raise fault from caught
    _calls.append(planted_bottom)

    def _armed(name):
        real = getattr(_Service, name)

        def method(self, *args, **kwargs):
            armed = _os.environ["TESSR_TEST_FAULT"]
            if _os.path.exists(armed):
                with open(armed, encoding="utf-8") as file:
                    plan = _json.load(file)
                if plan["at"] == name:
                    _os.remove(armed)
                    return plan["answer"] if "answer" in plan else _calls[0](plan, repr((args, kwargs)))
            return real(self, *args, **kwargs)

        setattr(_Service, name, method)

    for _name in ("brief", "hint", "mint", "coordinate_read"):
        _armed(_name)
"""
"""No source line a frame of the fault prints holds the name of a call below it or of a type, so each is in the log only
when the record states it."""


def marker(what: str) -> str:
    return f"{what}{secrets.token_hex(8)}"


class Faulty:
    """The fixture, served by an engine that answers one request before any fault is armed."""

    def __init__(self, world):
        self.fault = world.root / "fault.json"
        self.repo = odd_repo_of_its_own(world)
        assert world.tessr(self.repo, "system", "engine", "stop").code == 0
        self.watched = Watched(world, FAULT_SHIM, {FAULT_ENV: str(self.fault)})
        assert self.watched.tessr(self.repo, "status").code == 0

    def arm(self, **plan) -> None:
        write_lf(self.fault, json.dumps(plan))

    def log(self) -> str:
        """The engine log, its engine stopped: whole."""
        assert not self.fault.exists(), "the fault was never reached"
        assert self.watched.tessr(self.repo, "system", "engine", "stop").code == 0
        return (self.repo / ".git/tessera/engine.log").read_text("utf-8", "replace")


READ = "a failure in a read, which changed nothing"
WHILE = "a failure while mint ran (its effect may be partial)"
AFTER = "a failure after mint completed (its effect happened; the response could not be built)"


def recorded_once(log: str, method: str, path: str, phase: str, types: list[str], functions: list[str],
                  found: str) -> None:
    """`log` holds one record, one line that states the request and its phase after the time and the engine's pid. That
    line alone names each of `types` and `functions`, and each frame that the trace of `found` shows, by its file, its
    line and its function."""
    records = [line for line in log.split("\n") if "E-ENGINE-INTERNAL" in line]
    head = f"E-ENGINE-INTERNAL on {method} {path}: {phase}: "
    assert sum(head in line for line in records) == 1, f"not one line holds {head!r}:\n{log[-3000:]}"
    assert len(records) == 1, f"{len(records)} records of one failure:\n{log[-3000:]}"
    stated = re.fullmatch(rf"\S+Z tessr engine \d+: {re.escape(head)}(.*)", records[0])
    assert stated, records[0][:300]
    trace = stated[1]
    shown = re.findall(r'File "([^"]+)", line (\d+), in (\S+)', found)
    assert shown, found
    wanted = {*types, *functions, *(word for file, line, name in shown for word in (Path(file).name, line, name))}
    missing = sorted(word for word in wanted if not re.search(rf"(?<!\w){re.escape(word)}(?!\w)", trace))
    assert not missing, f"the record lacks {missing}:\n{records[0][-3000:]}"


@pytest.mark.parametrize("at, path, body, phase", [
    ("brief", "/v1/brief", {"term": marker("term")}, READ),
    ("mint", "/v1/mint", {"registry": "dec", "title": marker("title"), "plan": False}, WHILE),
    ("coordinate_read", "/v1/mint", {"registry": "dec", "title": marker("title"), "plan": False}, AFTER),
    ("hint", "/v1/hint", {"text": marker("text"), "tree": marker("tree")}, READ)],
    ids=["in a read", "while a side effect runs", "after it completed", "in a Prompt hint"])
def test_an_internal_failure_leaves_its_frames_and_its_types_in_the_log_and_no_text(
        world, at, path, body, phase):
    # refs: AC-draft-bd6c7f-1
    """The text of each exception, and the note added to each, quote what the failing call was given: the whole body,
    for the Prompt hint."""
    faulty, texts, notes = Faulty(world), [marker("fault"), marker("cause")], [marker("note"), marker("causenote")]
    faulty.arm(at=at, texts=texts, notes=notes)
    status, answer = Client(faulty.repo).request("POST", path, body, start=False)
    assert (status, answer["error"]["code"]) == (500, "E-ENGINE-INTERNAL"), answer
    found = answer["error"]["found"]
    assert found.startswith(f"{phase}: ") and texts[0] in found, answer
    assert faulty.watched.requests(path) == [f"POST {path}"]
    log = faulty.log()
    recorded_once(log, "POST", path, phase, TYPES, FRAMES, found)
    planted = [*texts, *notes, *(value for value in body.values() if value not in ("dec", False))]
    kept = [text for text in planted if text in log]
    assert not kept, f"the engine log holds {kept}:\n{log[-3000:]}"


def test_an_answer_that_cannot_be_encoded_is_an_internal_failure_answered_once_and_recorded(world):
    # refs: AC-draft-bd6c7f-1
    faulty, held = Faulty(world), marker("answer")
    faulty.arm(at="brief", answer={"text": f"{held}\udce9"})
    refused = faulty.watched.tessr(faulty.repo, "brief", "DEC-1", "--json")
    sent = faulty.watched.requests("/v1/brief")
    assert len(sent) == 1, f"the client sent the read {len(sent)} times: {refused.out[-400:]}"
    assert (refused.code, refused.error()["code"]) == (2, "E-ENGINE-INTERNAL"), refused.out
    log = faulty.log()
    recorded_once(log, "POST", "/v1/brief", READ, ["UnicodeEncodeError"], [], refused.error()["found"])
    assert held not in log, f"the engine log holds the answer's text:\n{log[-3000:]}"
