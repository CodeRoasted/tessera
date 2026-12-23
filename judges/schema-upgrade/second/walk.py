"""The walker: it runs a command, then every `next:` line it prints, exactly as printed, until the command is green.

A line that starts with a command is given to the shell as printed. A line that asks a person for an edit is matched in
`ASKED` and the edit is done literally, nothing beside it. A line in neither form is a violation, `unknown-next`, so
that a new sentence of the build is read by the judge and never skipped."""
from __future__ import annotations

import re
from typing import Callable

from lab import CONFIG, Clone, Done

LAND = re.compile(r"the default branch is at schema (\d+) and this tool reads schema (\d+): land the schema bump alone, "
                  r"judged by its own configuration: tessr check --tree staged")
"""The one sentence of ADR-8.2 for a verb that waits for the bump."""
UPGRADE = re.compile(r"upgrade tessr to a build that reads schema (\d+), and leave schema = \1 as it is")
SCOPE_UPGRADE = re.compile(r"upgrade tessr to a build that reads schema (\d+); then see whether this project needs a "
                           r"schema bump too: tessr check")
SCOPE_MOVE = re.compile(r"move (\S+)'s configuration to schema (\d+) in its own repository, then fetch it: (tessr system fetch)")
ROUTES = re.compile(r", or (?:run|use|declare|set|land|make|with)\b|; or\b|\bwith a tool of schema\b|\bone of\b")
COMMAND = re.compile(r"(?:tessr|git|cd) ")
ADVICE = re.compile(r"in CI, check out with fetch-depth 0|list them: tessr status --json; fix each, then set enforce = |when the work is "
                    r"done, review the draft's plan |until this commit|nothing is granted until")
"""A line that asks for nothing now: a CI's own configuration, a tightening offered by a notice, the end of a draft."""
LANDING = re.compile(r"land (?:that commit|it|this commit|the commit)?.*on (\S+) \((?:merge or (?:pull request|cherry-pick))\)")


def split_command(line: str) -> tuple[str, str]:
    """`line`'s command and what it says after the first `; ` outside quotes."""
    quote = None
    for at, char in enumerate(line):
        if quote:
            quote = None if char == quote else quote
        elif char in "'\"":
            quote = char
        elif line.startswith("; ", at):
            return line[:at], line[at + 2:]
    return line, ""


class Walker:
    def __init__(self, clone: Clone, land: Callable[[], None], violations: list, allowed: set[str] = frozenset(),
                 answers: dict[str, Callable] | None = None, limit: int = 14):
        """`land` lands the checkout's branch as the scenario's team does. `allowed` holds the codes of findings a
        scenario plants on purpose. `answers`, a regular expression of a `next:` to what a person does for it."""
        self.clone, self.land, self.violations, self.allowed = clone, land, violations, allowed
        self.answers, self.limit = answers or {}, limit
        self.old = None

    def bad(self, kind: str, text: str) -> None:
        self.violations.append((kind, text))
        self.clone.log(f"!!! {kind}: {text}")

    def waiting(self) -> bool:
        """Whether a bump waits: the Default branch's file states an older schema than this tool's."""
        for ref in ("origin/main", "main"):
            done = self.clone.sh(f"git show {ref}:{CONFIG}", show=False)
            if done.code == 0:
                stated = re.search(r"^schema = (\d+)$", done.out, re.M)
                return bool(stated) and int(stated[1]) < self.clone.role.schema
        return False

    def routes(self, done: Done, waited: bool) -> None:
        """RUL-208.5: while a bump waits to land, its refusal prints one route."""
        if not waited:
            return
        about = {line for code, line in done.located() if code in ("E-CONFIG-SCHEMA", "E-CHECK-BUMP")}
        for line in sorted(about):
            if ROUTES.search(line):
                self.bad("two-routes", f"RUL-208.5, one line offers more than one route: {line}")
        if len(about) > 1:
            self.bad("two-routes", f"RUL-208.5, {len(about)} different routes in one answer: {sorted(about)}")

    def green(self, command: str) -> Done:
        """`command` run, its `next:` lines followed, and run again, until it exits 0."""
        seen: set = set()
        for _ in range(self.limit):
            waited, state = self.waiting(), self.clone.state()
            done = self.clone.sh(command)
            self.routes(done, waited)
            for code in done.codes:
                if code not in self.allowed | {"E-CONFIG-SCHEMA"}:
                    self.bad("unexpected-finding", f"{command}: {code}")
            if done.code == 0:
                self.follow_all(done)
                return done
            if not done.nexts:
                self.bad("no-next", f"{command}: exit {done.code} and no next: line")
                return done
            line = done.nexts[0]
            if (state, line) in seen:
                self.bad("loop", f"{command} prints again, with nothing changed since: {line}")
                return done
            seen.add((state, line))
            if not self.follow(line):
                return done
        self.bad("loop", f"{command} is not green after {self.limit} rounds")
        return done

    def follow_all(self, done: Done, depth: int = 0) -> None:
        """The lines an accepted command prints: what to do now, or a notice's."""
        for line in dict.fromkeys(done.nexts):
            self.follow(line, depth + 1)

    def follow(self, line: str, depth: int = 0) -> bool:
        """`line` done as printed; False when nothing could be done for it."""
        if depth > 6:
            self.bad("loop", f"more than six next: lines, one after the other: {line}")
            return False
        for pattern, answer in self.answers.items():
            if found := re.search(pattern, line):
                self.clone.log(f"    (a person answers) {line}")
                answer(self.clone, found)
                return True
        if COMMAND.match(line):
            command, rest = split_command(line)
            if "<" in re.sub(r"'[^']*'|\"[^\"]*\"", "", command):
                self.bad("unknown-next", f"a command with a place to fill, and no answer planned: {line}")
                return False
            waited = self.waiting()
            done = self.clone.sh(command)
            self.routes(done, waited)
            judging = command.startswith("tessr check")
            if done.code and not judging:
                why = "while a bump waits " if waited else ""
                self.bad("refused-next", f"{why}`{command}` is refused, exit {done.code}: "
                                         f"{(done.text.strip().splitlines() or ['(nothing)'])[0]}")
                if waited and done.nexts and done.nexts[0] != line:
                    return self.follow(done.nexts[0], depth + 1)
                return False
            if done.code == 0:
                self.follow_all(done, depth)
            for part in filter(None, rest.split("; ")):
                self.prose(part, depth)
            return True
        return self.prose(line, depth)

    def prose(self, line: str, depth: int) -> bool:
        clone = self.clone
        if setting := re.fullmatch(r"set schema = (\d+)", line):
            clone.write(CONFIG, re.sub(r"^schema = \d+$", line[4:], clone.read(CONFIG), count=1, flags=re.M))
            clone.log(f"    (the file is edited) {line[4:]}")
            if int(setting[1]) != clone.role.schema:
                self.bad("lowered", f"a next: sets a schema this tool does not read: {line}")
            return True
        if LAND.match(line):
            if not clone.bumping:
                self.bump()
            return True
        if LANDING.match(line):
            self.land()
            return True
        if ADVICE.match(line):
            return True
        if following := re.search(r"(?:^|then |: )(tessr [a-z][^;]*)$", line):
            return self.follow(following[1], depth + 1)
        self.bad("unknown-next", line)
        return False

    def bump(self) -> None:
        """The schema bump alone, as the sentence says: the number, `tessr check --tree staged`, the commit, the
        landing. The edits a repair needs beside it follow from the check's own lines."""
        clone = self.clone
        clone.bumping = True
        self.green("tessr check")
        if clone.git("status", "--porcelain"):
            clone.must("git add -A")
            self.green("git add -A && tessr check --tree staged")
            self.commit("The schema bump")
        self.land()
        clone.bumping = False

    def commit(self, message: str) -> None:
        """The commit, through the hook the release installed."""
        done = self.clone.sh(f"git commit -q -m '{message}'")
        if done.code:
            self.bad("hook", f"the commit hook refused {message!r}: {done.text.strip()[:400]}")
        else:
            self.follow_all(done)
