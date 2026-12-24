"""A command's environment stays out of a run's output. Every request to a clone's engine brings its whole environment
(UGD-21.4.3), so a failing test that shows a request shows the runner's variables, and this repository's logs are
public. A fake that records a request keeps it as `Received`, whose text hides them; `own_fields` takes them out of a
body before a test compares it; and the report of any failed test passes through `without_environments` last."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Generator
from typing import Any

import pytest

HIDDEN = "{… not shown}"
_SHOWN = re.compile(r"""(\\*["']environment\\*["']\s*:)(\s*)\{[^\n]*(?:\n(?:E|[ \t]+|b?["'])[^\n]*)*""")
"""An `environment` and its object, in JSON or as Python writes a dict: to its line's end, whatever a value holds, and
through every line of the same message that follows it. A comparison's lines cut a value anywhere, so none is told
apart from the text around it."""


def without_environments(text: str) -> str:
    return _SHOWN.sub(lambda found: f"{found[1]}{found[2]}{HIDDEN}", text)


class Received(bytes):
    """The bytes of a request's body as a fake read them, whose text hides the environment they bring."""

    def __repr__(self) -> str:
        return without_environments(super().__repr__())


def own_fields(body: bytes) -> dict[str, Any]:
    """What a request says beside where it comes from: its body without `environment` and `worktree`, each there and of
    its kind."""
    sent = json.loads(body)
    environment, worktree = sent.pop("environment", None), sent.pop("worktree", None)
    named = isinstance(environment, dict) and all(isinstance(value, str) for value in environment.values())
    assert named and "PATH" in {name.upper() for name in environment}, "the request brings no environment"
    assert isinstance(worktree, str) and os.path.isabs(worktree), f"the request's worktree: {worktree!r}"
    return sent


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> Generator[None, pytest.TestReport,
                                                                                         pytest.TestReport]:
    report = yield
    if report.longrepr is not None and not isinstance(report.longrepr, tuple):
        shown = str(report.longrepr)
        hidden = without_environments(shown)
        if hidden != shown:
            report.longrepr = hidden
    report.sections = [(name, without_environments(text)) for name, text in report.sections]
    return report
