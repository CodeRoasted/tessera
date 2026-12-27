"""What a failing test prints holds no command's environment (`support.unprinted`), in each way a test shows a request."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from support.unprinted import Received, own_fields
from support.world import INTERPRETER, REPO, run_bounded, windows_environment, write_lf

VALUE = "6f1c-made-up-value"
VARIABLES = {"PATH": "/usr/bin", "BASH_FUNC_f%%": "() {  echo '}'\n}", "TOKEN": VALUE}
SHOWS = {
    "bytes": "body = Received(json.dumps(request).encode()); assert body == b'', body",
    "bare bytes": "body = json.dumps(request).encode(); assert body == b'', body",
    "a dict": "assert request == {'plan': False}, request",
    "a list of requests": "assert [('POST', request)] == [('POST', {'plan': False})]",
    "indented": "raise AssertionError(json.dumps(request, indent=1))",
    "a local printed": "print(request); raise AssertionError('as printed')",
    "within a text": "raise AssertionError(repr(json.dumps(request)))",
}


@pytest.mark.parametrize("shows", sorted(SHOWS))
def test_a_failing_test_prints_no_environment(tmp_path: Path, shows: str):
    """The failing test runs in a pytest of its own, at the verbosity and with the untruncated comparisons of a CI."""
    write_lf(
        tmp_path / "test_shown.py", "import json\nfrom support.unprinted import Received\n"
        f"def test_shown():\n    request = {{'plan': True, 'environment': dict({VARIABLES!r}), 'worktree': '/w'}}\n"
        f"    {SHOWS[shows]}\n".replace(VALUE, VALUE[:4] + "' + '" + VALUE[4:]))
    done = run_bounded([INTERPRETER, "-m", "pytest", "-vv", "-p", "no:cacheprovider", "-p", "support.unprinted",
                        "test_shown.py"], cwd=tmp_path, capture_output=True, encoding="utf-8",
                       env={**windows_environment(), "PATH": "/usr/bin:/bin", "CI": "true", "PYTHONUTF8": "1",
                            "PYTHONPATH": str(REPO / "tests")})
    said = done.stdout + done.stderr
    assert "1 failed" in said, said
    assert VALUE not in said, "the environment's value is printed"
    assert re.search(r"environment\W+\{… not shown\}", said), said


def test_own_fields_are_the_request_s_without_where_it_comes_from():
    request = {"plan": False, "environment": VARIABLES, "worktree": "/clone"}
    assert own_fields(Received(json.dumps(request).encode())) == {"plan": False}


@pytest.mark.parametrize("lacking", ["environment", "worktree"])
def test_a_request_that_does_not_say_where_it_comes_from_is_told(lacking: str):
    request = {"plan": False, "environment": VARIABLES, "worktree": "/clone"}
    del request[lacking]
    with pytest.raises(AssertionError) as told:
        own_fields(Received(json.dumps(request).encode()))
    assert lacking in str(told.value) and VALUE not in str(told.value)
