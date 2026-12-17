"""The public repository's guard against a private registry's id, in a pull request's own words.

    python3 ci/private_ids.py

The private repository keeps registries this one never declares (AC-422). Their prefixes are `PRIVATE_PREFIXES`, and
`TOKEN` reads one of them written as an id, followed by `-` and a digit, with or without a scope, wherever it stands
in a line, a markdown code span included. The files of a commit are judged by AC-422's test of the cut,
tests/system/test_cut.py, which reads both from here. This script judges what that test never reads: the pull
request's title, its body, its head branch's name and the message of every commit it brings, `base..head`. The
branch's name is read in any case (`BRANCH_TOKEN`): it lands in the public merge commit's message.

It runs as a step of the `tessera` job, the check branch protection requires, on every pull request event, an edit of
the title or the body included, so a body changed after its commits is judged again. It reads the event from
`GITHUB_EVENT_PATH` and the commits from the repository it runs in, which must hold both ends (a full-history
checkout). Each id found is printed as a workflow error naming where it stands: the field and its line, or the commit
and the line of its message. Exit 0: none found. Exit 1: refused. Exit 2: the event or the commits cannot be read."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

PRIVATE_PREFIXES = ("AUD", "BASE", "DNOTE", "MEAS", "PAC", "PADR", "PRUL", "TASK")
"""The prefixes of the private repository's registries: none of them is ever declared here."""
TOKEN = re.compile(rf"(?<![A-Za-z0-9_-])(?:[a-z0-9][a-z0-9-]*::)?(?:{'|'.join(PRIVATE_PREFIXES)})-[0-9]")
"""A private registry's id, scoped or not: its prefix as a word of its own, `-` and a digit."""
BRANCH_TOKEN = re.compile(TOKEN.pattern, re.IGNORECASE)
"""The same in any case, for a head branch's name alone: a branch named for a private entry in lower case lands in the
public merge commit's message, and a branch name is no prose, where a word such as `base-64` would be ordinary."""
TITLE = "private id"


class Unjudged(Exception):
    """The pull request cannot be judged: exit 2, with this message."""


def found(where: str, text: str, token: re.Pattern[str] = TOKEN) -> list[str]:
    """Each private id `token` reads in `text`, as `<where>, line <n>: <id>…`."""
    return [f"{where}, line {number}: {match[0]}…" for number, line in enumerate(text.splitlines(), 1)
            for match in token.finditer(line)]


def commits(base: str, head: str) -> list[tuple[str, str]]:
    """Each commit `base..head` brings, oldest first, with its full message."""
    run = subprocess.run(["git", "log", "--reverse", "--format=%H%x00%B%x1e", f"{base}..{head}"],
                         capture_output=True, text=True, encoding="utf-8")
    if run.returncode != 0:
        raise Unjudged(f"{TITLE}: git cannot list {base[:12]}..{head[:12]}: {run.stderr.strip()}; check out with "
                       "fetch-depth: 0")
    return [tuple(record.lstrip("\n").split("\x00", 1)) for record in run.stdout.split("\x1e")
            if record.strip()]


def judged(event: dict) -> tuple[list[str], int]:
    """Every private id the pull request of `event` holds in its own words, and the number of its commits read."""
    try:
        request = event["pull_request"]
        base, head = request["base"]["sha"], request["head"]["sha"]
        fields = [("title", request["title"], TOKEN), ("body", request.get("body") or "", TOKEN),
                  ("head branch", request["head"]["ref"], BRANCH_TOKEN)]
    except (KeyError, TypeError) as error:
        raise Unjudged(f"{TITLE}: the event is no pull request's: {error!r}") from None
    findings = [hit for name, text, token in fields for hit in found(f"pull request {name}", text, token)]
    brought = commits(base, head)
    for commit, message in brought:
        findings += found(f"commit {commit[:12]} message", message)
    return findings, len(brought)


def escaped(text: str) -> str:
    """A workflow command's message escaping."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def main() -> int:
    path = os.environ.get("GITHUB_EVENT_PATH", "")
    try:
        try:
            with open(path, encoding="utf-8") as handle:
                event = json.load(handle)
        except (OSError, ValueError) as error:
            raise Unjudged(f"{TITLE}: GITHUB_EVENT_PATH names no readable event: {error}") from None
        findings, read = judged(event)
    except Unjudged as error:
        print(f"::error title={TITLE}::{escaped(str(error))}")
        return 2
    for finding in findings:
        print(f"::error title={TITLE}::{escaped(finding)} is a private registry's id; write the public "
              "entry it stands for, or describe it without its id")
    if findings:
        print(f"{TITLE}: refused: {len(findings)} found")
        return 1
    print(f"{TITLE}: none in the title, the body, the head branch or the {read} commit messages; passes")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # the runner reads workflow commands as UTF-8, whatever the code page
    sys.exit(main())
