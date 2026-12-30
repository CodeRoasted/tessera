"""AC-draft-ba1fe3-2: the copy of deal in the package is its fork's, and a contract is judged whatever the process that imports it."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import zipfile

import pytest

from support.builds import built_wheel
from support.world import REPO, SRC, windows_environment


@pytest.fixture
def deal_copy():
    spec = importlib.util.spec_from_file_location("deal_copy", REPO / "tools" / "deal_copy.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BREAKS = """
import sys
before = sys.excepthook
from tessr.foundation import deal
assert sys.excepthook is before, sys.excepthook
assert not {"pygments", "vaa"} & sys.modules.keys()

@deal.pre(lambda x: x > 0, message="more than none")
@deal.post(lambda result: result > 1, message="more than one")
def same(x):
    return x

assert same(2) == 2
"""


def run(source: str, *options: str, **variables: str) -> str:
    done = subprocess.run([sys.executable, *options, "-c", BREAKS + source], capture_output=True, encoding="utf-8",
                          env={**windows_environment(), "PYTHONPATH": str(SRC), **variables}, timeout=120)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


@pytest.mark.reads_repository
def test_the_copy_is_the_forks(deal_copy):
    # refs: AC-draft-ba1fe3-2
    assert deal_copy.findings() == []


@pytest.mark.reads_repository
def test_a_byte_changed_a_file_added_and_a_file_taken_out_are_each_named(deal_copy, tmp_path):
    # refs: AC-draft-ba1fe3-2
    copy = tmp_path / "deal"
    shutil.copytree(deal_copy.COPY, copy)
    with (copy / "_state.py").open("ab") as changed:
        changed.write(b"\n")
    (copy / "_more.py").write_bytes(b"")
    (copy / "LICENSE").unlink()
    assert deal_copy.findings(copy) == ["LICENSE: missing", "_more.py: no file of the copy",
                                        f"_state.py: differs from the fork at {deal_copy.COMMIT[:12]}"]


@pytest.mark.parametrize("options, variables", [((), {}), (("-O",), {}), ((), {"NO_COLOR": "1"}),
                                                ((), {"LAMBDA_TASK_ROOT": "/x"})],
                         ids=["plain", "optimised", "no-colour", "production"])
def test_a_broken_contract_raises_whatever_the_settings(options, variables):
    # refs: AC-draft-ba1fe3-2
    said = run("""
for x in (0, 1):
    try:
        same(x)
    except deal.ContractError as broken:
        print(type(broken).__name__, broken)
""", *options, **variables)
    assert said.splitlines() == ["PreContractError more than none (where x=0)", "PostContractError more than one (where result=1)"]


def test_each_of_80000_violations_on_four_threads_raises():
    # refs: AC-draft-ba1fe3-2
    assert run("""
import threading
sys.setswitchinterval(1e-6)
raised = [0] * 4
def broken(at):
    for _ in range(20_000):
        try:
            same(at % 2)
        except deal.ContractError:
            raised[at] += 1
threads = [threading.Thread(target=broken, args=(at,)) for at in range(4)]
for thread in threads: thread.start()
for thread in threads: thread.join()
print(raised)
""") == "[20000, 20000, 20000, 20000]"


def test_what_tells_a_violation_judges_nothing_on_its_own_thread_alone():
    # refs: AC-draft-ba1fe3-2
    assert run("""
import threading
told = []
def other():
    try:
        same(0)
    except deal.ContractError:
        told.append("judged")
with deal.unjudged():
    told.append(same(0))
    thread = threading.Thread(target=other)
    thread.start()
    thread.join()
other()
print(told)
""") == "[0, 'judged', 'judged']"


@pytest.mark.reads_repository
def test_the_wheel_holds_the_copy_and_its_licence_and_needs_nothing(deal_copy, tmp_path):
    # refs: AC-draft-ba1fe3-2
    with zipfile.ZipFile(built_wheel(tmp_path)) as wheel:
        names = set(wheel.namelist())
        metadata = wheel.read(next(name for name in names if name.endswith(".dist-info/METADATA"))).decode("utf-8")
        assert {f"tessr/foundation/deal/{name}" for name in deal_copy.FILES} <= names
        notice = (deal_copy.COPY / "LICENSE").read_bytes()
        assert wheel.read("tessr/foundation/deal/LICENSE") == notice
        [listed] = [name for name in names if name.endswith(".dist-info/licenses/src/tessr/foundation/deal/LICENSE")]
        assert wheel.read(listed) == notice
    assert "License-Expression: BUSL-1.1 AND MIT-0 AND Unicode-3.0 AND MIT\n" in metadata
    assert "License-File: src/tessr/foundation/deal/LICENSE\n" in metadata
    assert "Requires-Dist" not in metadata
