"""`support/failing.py` refuses the one call it is told to, with the error it is told, changes nothing else, and
records each call and each path named in one."""

from __future__ import annotations

import errno
import json
import sys

import pytest

from support import failing
from support.native import LINUX_X86_64
from support.world import run_bounded, windows_environment, write_lf

pytestmark = LINUX_X86_64
READ = 0


def test_one_call_is_refused_with_the_error_and_the_rest_are_made(tmp_path):
    write_lf(tmp_path / "text", "the text\n")
    record = tmp_path / "calls.json"

    def cat(index: int) -> tuple[int, str, str]:
        ran = run_bounded([sys.executable, "-I", failing.__file__, str(record), str(index), str(errno.EIO), "/bin/cat",
                           str(tmp_path / "text")], env={**windows_environment(), "LC_ALL": "C"}, capture_output=True, encoding="utf-8")
        return ran.returncode, ran.stdout, ran.stderr

    assert cat(-1) == (0, "the text\n", "")
    told = json.loads(record.read_bytes())
    calls = told["calls"]
    assert str(tmp_path / "text") in told["paths"], told["paths"]
    last = len(calls) - 1 - calls[::-1].index(READ)
    code, out, err = cat(last)
    assert (code, out) == (1, "the text\n") and "Input/output error" in err, (code, out, err)


@pytest.mark.parametrize("script, code", [("exit 7", 7), ("kill -TERM $$", -15)])
def test_the_exit_is_the_programs(tmp_path, script, code):
    ran = run_bounded([sys.executable, "-I", failing.__file__, str(tmp_path / "calls.json"), "-1", "0", "/bin/sh", "-c",
                       script], capture_output=True)
    assert ran.returncode == code, ran
