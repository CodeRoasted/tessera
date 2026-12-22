"""The verdict of `tools/measure/judge/bench.py`: which measured numbers it holds, which it misses, and how it reads a
client's wait for its engine from the log of `probe.c`."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/measure/judge"))
import bench as judge

MS = 1_000_000
pytestmark = pytest.mark.reads_repository


KEY = "warm/0/hint.100/0/0"
RECORDED = "hint-bench-100/000/hook"


def measured(command: float = 9.0, engine: float = 0.9, first: float = 9.0, settled: float = 9.0, beside: float = 9.0,
             refresh: float = 0.0, store: float = 100.0, check: float = 50.0, answer: str = "same", hint: str = "note",
             counts: str = "judged", late: int = 0, unused: int = 0) -> SimpleNamespace:
    """A run of a baseline and a candidate, the candidate's numbers the ones given."""
    rows = {"command": {"find.one": [[2.0], [command, command, 99.0]], "find.seven": [[command * 7]]},
            "engine": {"find.one": [[0.2], [engine]], "find.seven": [[engine * 7]]}}
    after = {"command": [first], "command settled": [settled], "command beside": [beside], "refresh": [refresh],
             "engine": [0.5], "engine settled": [0.5], "engine beside": [0.5]}
    return SimpleNamespace(
        queries={"find.seven": [[["a"]] * 7]}, warm={"candidate": rows}, first={"candidate": {"find, edit": after}},
        costs={"baseline": {"store, bytes": [100.0], "check, ms": [50.0]},
               "candidate": {"store, bytes": [store], "check, ms": [check]}},
        sides=[SimpleNamespace(answers={"a": "same", "b": "x"}), SimpleNamespace(
            answers={"a": answer, KEY: hint}, expected={RECORDED: ("note", counts)}, late={"warm": late} if late else {},
            watch=SimpleNamespace(files=["tessr"]), unused=["find one"] * unused)])


def missed(capsys, bench: SimpleNamespace) -> list[str]:
    good = judge.judged(bench)
    lines = [line.split(None, 1)[1].split(":")[0] for line in capsys.readouterr().out.splitlines()
             if line.startswith("MISSED")]
    assert good == (not lines)
    return lines


def test_a_build_within_every_target_is_held(capsys):
    assert missed(capsys, measured()) == []


@pytest.mark.parametrize(("numbers", "line"), [
    ({"command": 10.1}, "command, find.one"), ({"engine": 1.1}, "engine, find.one"),
    ({"settled": 9.95, "beside": 8.0}, "command, settled find, edit"),
    ({"settled": 10.5, "beside": 10.5}, "command, settled find, edit"),
    ({"first": 9.95, "beside": 8.0, "settled": 8.0}, "command, first find, edit"),
    ({"first": 31.0, "refresh": 20.0}, "command, first find, edit"),
    ({"store": 106.0}, "store, bytes"), ({"check": 56.0}, "check, ms"), ({"answer": "other"}, "0 of 1 answers are the baseline's"),
    ({"hint": "other"}, "0 of 1 warm hints are the recorded ones, 0 not judged"), ({"late": 1}, "late hints"),
    ({"unused": 1}, "compiled part")])
def test_one_number_over_its_target_misses_the_contract(capsys, numbers, line):
    assert line in missed(capsys, measured(**numbers))


def test_the_refresh_still_running_is_allowed_to_the_first_answer_alone(capsys):
    assert missed(capsys, measured(first=29.0, refresh=20.0)) == []
    assert missed(capsys, measured(settled=29.0, refresh=20.0)) == ["command, settled find, edit"]


def test_no_judged_hint_is_no_verdict_and_an_answer_over_the_judged_length_is_none(capsys):
    assert missed(capsys, measured(hint="other", counts="over")) == ["0 of 0 warm hints are the recorded ones, 1 not judged"]


def test_a_client_that_leaves_no_log_of_its_engine_is_not_held(capsys):
    unread = measured()
    unread.warm["candidate"]["engine"]["find.one"] = [[None]]
    assert missed(capsys, unread) == ["engine, find.one"]


def test_the_engine_s_time_leaves_out_the_client_s_own_work(tmp_path):
    """Connected in 1 ms; a request of 0 to 1 ms answered at 5; read on without waiting; 20 ms of the client's own; a
    second request at 30 answered at 32, a refused read before it and 2 ms blocked on its last bytes."""
    events = [(0, 1, 0, "C"), (1, 2, 50, "S"), (3, 6, 10, "R"), (6, 6, 10, "R"), (30, 31, 5, "S"), (31, 31, -1, "R"),
              (31, 32, 10, "R"), (33, 35, 10, "R")]
    log = tmp_path / "log"
    log.write_bytes(len(events).to_bytes(8, "little") + b"".join(
        judge.EVENT.pack(begun * MS, ended * MS, result, ord(kind), 3) for begun, ended, result, kind in events))
    assert judge.waited(log) == 1 + 5 + 2 + 2


def test_a_hook_that_gives_no_answer_reads_as_slow_as_its_command_never_as_its_handshake(tmp_path, monkeypatch):
    """The engine proved its key in 1 ms and never answered the message: the client left at its deadline."""
    (tmp_path / "tmp").mkdir()
    log = tmp_path / "tmp/judge-log"

    def ran(argv: list[str], **_: object) -> str:
        (tmp_path / "tmp/judge-out").write_bytes(b'{"systemMessage":"tessr: no hint, engine too slow"}\n')
        (tmp_path / "tmp/judge-err").write_bytes(b"")
        events = [(0, 1, 9, "S"), (1, 2, 9, "R"), (2, 3, 9, "S")]
        Path(f"{log}.7").write_bytes(len(events).to_bytes(8, "little") + b"".join(
            judge.EVENT.pack(begun * MS, ended * MS, result, ord(kind), 3) for begun, ended, result, kind in events))
        return f"{1010 * MS} 0 7 0 0"

    monkeypatch.setattr(judge, "must", ran)
    side = object.__new__(judge.Side)
    vars(side).update(tools=(Path("clock"), Path("probe")), repo=tmp_path, late={}, was_late=set(), failures=[], answers={},
                      box=SimpleNamespace(root=tmp_path, env={"PATH": "/usr/bin:/bin"}, served=set(), binaries=tmp_path),
                      watch=SimpleNamespace(taken=lambda: (0, 0), programs=[]))
    assert side.ask(judge.HOOK, True, "warm/0/hint.100/0/0", given=b"{}") == 1010
    assert side.late == {"warm": 1} and not side.answers
