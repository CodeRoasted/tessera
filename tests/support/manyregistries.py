"""Repositories of many registries under `shape.enforce = "new"` whose configuration has several versions, for the tests
of what finding their baselines costs and answers (ADR-21.2).

- `declared`: one configuration's text, each Registry in a state of its own (`NEW`, `ALL`, `PLAIN`, `ABSENT`), written as inline tables so that
  a version stays short however many it declares.
- `COUNTING`: the source of a `sitecustomize` under which an engine logs, whole lines in one file, each git process it
  starts, each object it reads and each TOML text it parses, the last two by blob id, so that a test counts those of the
  configuration's versions whatever function asked.
- `reference`: a Registry's baseline read from `git log` and `git show` alone, one version at a time and one Registry at
  a time, with none of the product's code."""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from pathlib import Path

from support.appending import APPEND
from support.world import run_bounded

CONFIGURATION = ".tessera/registries.toml"
TREE = "tree"
"""The baseline of a Registry that no commit up to the coordinate declares: the judged tree stands for its adoption."""

ABSENT, PLAIN, ALL, NEW = "absent", "plain", "all", "new"
"""What one version says of a Registry: nothing, declared with no shape, or a shape under `"all"` or under `"new"`."""

HEAD = """schema = 15

[project]
name = "many"
default_branch = "main"

[allocator]
remote = ""
"""


def key_of(number: int) -> str:
    return f"r{number:03}"


def prefix_of(number: int) -> str:
    return "R" + "".join(chr(65 + number // 26 ** power % 26) for power in (1, 0))


def declared(states: Mapping[int, str], edition: str = "", horizon: str | None = None) -> str:
    """The configuration declaring each Registry of `states` that is not `ABSENT`; `edition`, held by a comment, makes
    two versions of the same states two blobs."""
    text = HEAD + f"# {edition}\n" + (f'\n[horizon]\nstart = "{horizon}"\n' if horizon else "")
    for number, state in states.items():
        if state == ABSENT:
            continue
        key = key_of(number)
        text += (f'\n[registries.{key}]\nprefix = "{prefix_of(number)}"\ntitle = "Registry {number}"\n'
                 f'counter_start = 1\nstorage = {{kind = "directory", path = "docs/{key}"}}\n')
        if state != PLAIN:
            text += f'shape = {{enforce = "{state}", fields = [{{name = "Owner"}}]}}\n'
    return text


def document_of(number: int, entry: int = 1) -> str:
    return f"docs/{key_of(number)}/{prefix_of(number)}-{entry}.md"


COUNTING = '''import hashlib
import json
import os
import tomllib

from tessr.foundation import gitio

_log = os.environ.get("TESSR_TEST_COUNT_LOG")
_popen, _objects, _loads = gitio.Git.popen, gitio.Git.objects, tomllib.loads


def _counted(kind, value):
    if _log:
        _append(_log, json.dumps([kind, value]) + "\\n")


def _started(self, args, *rest, **named):
    _counted("git", list(args))
    return _popen(self, args, *rest, **named)


def _read(self, questions):
    found = _objects(self, questions)
    for answer in found:
        if answer is not None:
            _counted("read", answer[0])
    return found


def _parsed(text, **named):
    data = text.encode("utf-8")
    _counted("parse", hashlib.sha1(b"blob %d\\0" % len(data) + data).hexdigest())
    return _loads(text, **named)


gitio.Git.popen, gitio.Git.objects, tomllib.loads = _started, _read, _parsed
''' + APPEND


UNREADABLE = "unreadable"
Said = dict[str, dict[str, bool] | str]
"""By commit: whether each Registry its configuration declares stands under `"new"`; `UNREADABLE` when it does not
parse."""


def contents_said(repo: Path, tip: str, env: Mapping[str, str] | None = None) -> Said:
    """What the configuration of each first-parent commit of `tip` says, newest first, each read by a `git show` of its
    own."""

    def ask(*args: str) -> bytes | None:
        ran = run_bounded(["git", "--no-replace-objects", *args], cwd=repo, env=env, capture_output=True)
        return ran.stdout if ran.returncode == 0 else None

    logged = ask("log", "--first-parent", "--format=%H", tip)
    assert logged is not None, f"{repo} holds no {tip}"
    return {commit: _states(ask("show", f"{commit}:{CONFIGURATION}")) for commit in logged.decode("ascii").split()}


def _states(data: bytes | None) -> dict[str, bool] | str:
    if data is None:
        return {}
    try:
        registries = tomllib.loads(data.decode("utf-8")).get("registries", {})
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        return UNREADABLE
    return {key: declaration.get("shape", {}).get("enforce") == NEW for key, declaration in registries.items()}


def reference(repo: Path, coordinate: str, keys: list[str], env: Mapping[str, str] | None = None,
              said: Said | None = None) -> dict[str, str]:
    """The baseline of each of `keys` at `coordinate`, as ADR-21.2 states it, read naively: every first-parent commit in
    turn, whether or not it changes the configuration, one Registry at a time. `said` is what the configurations of a
    first-parent history holding `coordinate` say, when the caller has read it.

    - The run is the unbroken first-parent run ending at `coordinate` whose every configuration declares the Registry
      under `"new"`. A version that does not parse declares nothing under `"new"`, so it ends the run.
    - No run: `coordinate` when its configuration declares the Registry, or does not parse; else `TREE`.
    - The run's oldest commit adopts the Registry when it is a root or its first parent does not declare it: the
      baseline is that commit. Else it is that commit's first parent. A parent whose configuration does not parse is not
      read as declaring nothing (ADR-6.2), so the commit after it adopts nothing."""
    read = said if said is not None else contents_said(repo, coordinate, env)
    commits = list(read)
    commits = commits[commits.index(coordinate):]
    return {key: _reference(commits, [read[commit] for commit in commits], key) for key in keys}


def _reference(commits: list[str], said: list[dict[str, bool] | str], key: str) -> str:
    length = 0
    while length < len(commits) and said[length] != UNREADABLE and said[length].get(key) is True:
        length += 1
    if length == 0:
        return commits[0] if said[0] == UNREADABLE or key in said[0] else TREE
    if length < len(commits) and (said[length] == UNREADABLE or key in said[length]):
        return commits[length]
    return commits[length - 1]
