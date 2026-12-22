#!/usr/bin/env python3
"""The oracle of `tessr find`, `tessr brief` and the prompt hint: a build answers every case byte for byte as its
reference does.

    python3 tools/measure/judge/oracle.py [--candidate TREE|REV] [--jobs 4] [--only NAME] [--lab DIR]
        [--sets NAME,...] [--seal ARCHIVE --sha256 DIGEST] [--source DIR] [--quiet] [--untimed]
        [--variants all|installed|python|...]
    python3 tools/measure/judge/oracle.py --record all|hint [--source DIR]
        [--reference REV --step NAME --judged-bytes N|all]

With no `--candidate` the reference builds are judged against their own recorded answers, which must be green. The cases
stand in `cases/*.json`, each a list of sequences; a sequence names its repository of `fixtures/fixtures.json` and
its steps, run in order against one engine, no pause between them:

- `{"q": [argv...], "cwd"?}`: the command in text and with `--json`, the two in turn first, so that after an edit
  each form is the first to be asked half the time;
- `{"together": [[argv...], ...]}`: the commands at once, one process each;
- `{"hint": prompt}`: the prompt hint as JSON, as text and as the agent host's hook prints it, each in turn first. A
  prompt is a text, or the recipe of a long one (`prompts.py`);
- `{"raw": [argv...], "given"?: bytes, "tty"?: true}`: a command with any bytes in its words and on its standard input,
  `{"hex": ...}`, on a pipe or on a terminal;
- `{"mcp": [[tool, arguments], ...]}`: one session of the MCP door, its answers in the order of the calls;
- `{"edit": ..., "path": ...}`: one change of the repository (`Edits`); `{"git": [argv...]}`; `{"engine": "stop"}`.

An answer is its exit code, its standard output and its standard error, the sandbox's own path taken out; its SHA-256
is compared with `answers/<cases>.tsv`, recorded from the baseline by `--record`. After the last step the working tree's
files and the repository's refs are compared too, so that a build that writes there shows. `§` in a case stands for
the hyphen of an id.

**The hint's answer is the complete one.** `--json` and the text form have no deadline. One that says it is partial, the
engine still reading, is asked again until it is whole; what the partial ones named must stand in the whole one. The
hook has a deadline of its own: one that came past it is asked again for `HOOK_SECONDS`, and a build that still gives
none has failed that answer. The reference is known to give none to a long message, so its record holds what its own
printer makes of its complete answer, and its late hooks are counted, not failed. `--untimed` treats a candidate so,
to judge the answers alone on a loaded machine.

**The reference of the hint is replaced by a recorded step.** `references.json` names the build whose answers the sets
`hint-*` hold, and that of every other set. `--record hint --reference REV --step NAME` records the hint's answers from
another build, says which of them changed and how, and writes the step down. The last column of a record says how
an answer counts, `judged` where there is none: `judged`; `over`, its message is longer than `judged_bytes`, so it is asked and counted and not judged;
`crashed`, the reference itself failed inside, which is no answer to equal.

For a sequence that differs, the reference build runs it again: its answers must be the recorded ones, or the fault is
the instrument's; both builds' answers are kept in `<lab>/differ/` and the first differing lines are printed. With
`--seal`, the cases, fixtures and answers come from the archive, whose digest is checked first, and only counts are
printed.

A build that ships compiled files is judged in its `native.variants`: as installed and without those files, on every
set; and with each one alone taken out, cut short or unable to load, on the sets that hold `native` in their name. Where the
reference has no answer to equal, the variants must still equal each other. A compiled file that no command uses is a failure (`native.unused`), so a silent fall back to Python shows.

Exit 0: every answer holds. 1: an answer differs. 2: the instrument could not judge."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import pty
import re
import shutil
import subprocess
import sys
import tempfile
import termios
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import native
from prompts import Prose
from side import BASELINE, HERE, ROOT, Box, Instrument, Places, Ran, install, lab

HYPHEN = "§"
HOOK_SECONDS, WHOLE_SECONDS = 30, 300
LATE = (b"tessr: no hint, engine starting", b"tessr: no hint, engine too slow", b"tessr: no hint, slow start")
"""The hook's notices when time alone kept its answer."""
READING = b"partial, still reading"
CRASH = b"E-ENGINE-INTERNAL"
FAILED = re.compile(rb'(?:"code\\?": ?\\?"|error\[|refused it with )E-ENGINE-(?:INTERNAL|UNREACHABLE)\b')
"""An answer that says its build failed inside, in each form, and not a document that quotes the code."""
JUDGED, OVER, CRASHED = "judged", "over", "crashed"
PRINTER = ("import json, sys; from tessr.doors.hint import hook_bytes; "
           "sys.stdout.buffer.write(hook_bytes(json.load(sys.stdin)))")


def plain(value: Any) -> Any:
    """A case as it is run: every `§` a hyphen."""
    if isinstance(value, str):
        return value.replace(HYPHEN, "-")
    if isinstance(value, list):
        return [plain(item) for item in value]
    if isinstance(value, dict):
        return {plain(name): plain(item) for name, item in value.items()}
    return value


class Edits:
    """The changes a sequence makes to its repository's files. With `"stat": "kept"` the file's modification time is
    put back, as an editor or a tool that preserves it does."""

    def __init__(self, repo: Path):
        self.repo = repo

    def __call__(self, step: dict[str, Any]) -> None:
        path = self.repo / step["path"]
        before = path.stat() if path.is_file() else None
        getattr(self, step["edit"])(path, step)
        if step.get("stat") == "kept" and before is not None:
            os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))

    def append(self, path: Path, step: dict[str, Any]) -> None:
        with path.open("ab") as out:
            out.write(step["text"].encode())

    def write(self, path: Path, step: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bytes.fromhex(step["hex"]) if "hex" in step else step["text"].encode() * step.get("times", 1)
                         + step.get("then", "").encode())

    def mkdir(self, path: Path, step: dict[str, Any]) -> None:
        path.mkdir(parents=True)

    def hardlink(self, path: Path, step: dict[str, Any]) -> None:
        os.link(path, self.repo / step["to"])

    def mode(self, path: Path, step: dict[str, Any]) -> None:
        path.chmod(step["mode"])

    def replace(self, path: Path, step: dict[str, Any]) -> None:
        held, old = path.read_bytes(), step["old"].encode()
        if old not in held:
            raise Instrument(f"an edit's text is not in {step['path']}")
        path.write_bytes(held.replace(old, step["new"].encode(), step.get("count", 1)))

    def swap(self, path: Path, step: dict[str, Any]) -> None:
        """Written beside and renamed over, as most editors save."""
        beside = path.with_name(path.name + ".new")
        shutil.copy2(path, beside)
        self.replace(beside, step)
        os.replace(beside, path)

    def delete(self, path: Path, step: dict[str, Any]) -> None:
        shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()

    def move(self, path: Path, step: dict[str, Any]) -> None:
        (self.repo / step["to"]).parent.mkdir(parents=True, exist_ok=True)
        path.rename(self.repo / step["to"])

    def copy(self, path: Path, step: dict[str, Any]) -> None:
        shutil.copy(path, self.repo / step["to"])

    def link(self, path: Path, step: dict[str, Any]) -> None:
        path.unlink(missing_ok=True)
        path.symlink_to(step["to"])

    def crlf(self, path: Path, step: dict[str, Any]) -> None:
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))


def door(box: Box, cwd: Path, calls: list[list[Any]]) -> Ran:
    """The MCP door's answers to `calls`, by their ids: its standard output is a protocol, so its order is not read."""
    messages: list[dict[str, Any]] = [
        {"jsonrpc": "2.0", "id": 0, "method": "initialize",
         "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                    "clientInfo": {"name": "claude-code", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"}]
    messages += [{"jsonrpc": "2.0", "id": number, "method": "tools/call",
                  "params": {"name": tool, "arguments": arguments}} for number, (tool, arguments) in
                 enumerate(calls, 1)]
    ran = box.tessr(cwd, "system", "mcp", "--client", "claude-code",
                    stdin="".join(json.dumps(message) + "\n" for message in messages).encode())
    replies = {}
    for line in ran.out.decode("utf-8", "replace").splitlines():
        try:
            reply = json.loads(line)
        except ValueError:
            reply = {"id": "unread", "result": line}
        if reply.get("id") != 0:
            replies[str(reply.get("id"))] = reply.get("result", reply.get("error"))
    ran.out = json.dumps(replies, sort_keys=True, indent=1).encode()
    ran.err = b""
    return ran


def given_bytes(given: Any, prose: Prose) -> bytes:
    return bytes.fromhex(given["hex"]) if isinstance(given, dict) and "hex" in given else prose.text(given).encode()


def on_terminal(box: Box, cwd: Path, argv: list[str]) -> Ran:
    """The command with a terminal of 100 columns as its three streams; what it wrote there, as one stream."""
    held, end = pty.openpty()
    termios.tcsetwinsize(end, (40, 100))
    box.served.add(cwd)
    process = subprocess.Popen([str(box.binaries / "tessr"), *argv], cwd=cwd, env={**box.env, "TERM": "xterm-256color"},
                               stdin=end, stdout=end, stderr=end, start_new_session=True)
    os.close(end)
    out = b""
    while True:
        try:
            data = os.read(held, 65536)
        except OSError:
            break
        if not data:
            break
        out += data
    os.close(held)
    return Ran(process.wait(), out, b"", 0.0, process.pid)


def waits(ran: Ran) -> bool:
    """Whether time alone made a hint's answer partial or absent."""
    return READING in ran.out or b'"partial_reason":"reading"' in ran.out.replace(b": ", b":") \
        or b"still reading this tree" in ran.out or any(mark in ran.out for mark in LATE)


class Hints:
    """The hint as one build gives it in one sandbox: asked again while time alone keeps the answer back."""

    def __init__(self, box: Box, hook_seconds: float):
        self.box, self.hook_seconds = box, hook_seconds

    def __call__(self, cwd: Path, words: tuple[str, ...], given: bytes | None) -> Ran:
        hook = "--hook" in words
        deadline = time.monotonic() + (self.hook_seconds if hook else WHOLE_SECONDS)
        partial: list[Any] = []
        while True:
            ran = self.box.tessr(cwd, "system", "hint", *words, stdin=given)
            if not waits(ran):
                break
            if "--json" in words:
                partial += json.loads(ran.out)["items"]
            if time.monotonic() > deadline:
                ran.late = True
                return ran
            time.sleep(0.05)
        if partial and ran.exit == 0:
            whole = json.loads(ran.out)
            if not whole["not_shown"] and any(item not in whole["items"] for item in partial):
                ran.err += b"judge: a partial answer named what the whole one does not"
        return ran

    def forms(self, cwd: Path, prompt: str, turn: int) -> dict[str, Ran]:
        text = prompt.encode("utf-8", "surrogatepass")
        event = json.dumps({"session_id": "judge", "transcript_path": "", "cwd": str(cwd), "permission_mode": "default",
                            "hook_event_name": "UserPromptSubmit", "prompt": prompt}).encode()
        forms = [("hook", ("--hook", "claude-code"), event), ("json", ("--json", "-"), text), ("text", ("-",), text)]
        return {form: self(cwd, words, given) for form, words, given in forms[turn % 3:] + forms[:turn % 3]}


def state(box: Box, repo: Path) -> Ran:
    """The working tree's files and the refs, by content: what a read leaves unchanged."""
    lines = []
    for path in sorted(repo.rglob("*")):
        inner = path.relative_to(repo)
        if inner.parts[0] == ".git" or (path.is_dir() and not path.is_symlink()):
            continue
        content = os.readlink(path).encode() if path.is_symlink() else path.read_bytes()
        lines.append(f"{hashlib.sha256(content).hexdigest()} {inner}")
    if (repo / ".git").exists():
        lines += box.git(repo, "for-each-ref").splitlines()
        lines += box.git(repo, "status", "--porcelain").splitlines()
    return Ran(0, "\n".join(lines).encode(), b"", 0.0, 0)


def played(sequence: dict[str, Any], places: Places, box: Box, prose: Prose, hook_seconds: float) -> dict[str, Ran]:
    """Every answer of one sequence, by its place in it."""
    hints, patient = Hints(box, hook_seconds), Hints(box, HOOK_SECONDS)
    repo = places.place(sequence["repo"], box)
    edits = Edits(repo)
    answers: dict[str, Ran] = {}
    asked = 0
    for number, step in enumerate(plain(sequence["steps"])):
        key = f"{sequence['name']}/{number:03}"
        cwd = (repo / step.get("cwd", ".")).resolve()
        if "q" in step:
            forms = [("text", step["q"]), ("json", [step["q"][0], "--json", *step["q"][1:]])]
            for form, argv in forms if asked % 2 == 0 else forms[::-1]:
                answers[f"{key}/{form}"] = box.tessr(cwd, *argv)
            asked += 1
        elif "together" in step:
            with ThreadPoolExecutor(len(step["together"])) as pool:
                for index, ran in enumerate(pool.map(lambda argv: box.tessr(cwd, *argv), step["together"])):
                    answers[f"{key}/{index}"] = ran
        elif "hint" in step:
            prompt = prose.text(step["hint"])
            for form, ran in hints.forms(cwd, prompt, asked).items():
                ran.size = len(prompt.encode("utf-8", "surrogatepass"))
                answers[f"{key}/{form}"] = ran
            asked += 1
        elif "raw" in step:
            argv = [os.fsdecode(given_bytes(word, prose)) for word in step["raw"]]
            given = given_bytes(step["given"], prose) if "given" in step else None
            if "tty" in step:
                answers[f"{key}/tty"] = on_terminal(box, cwd, argv)
            else:
                ran = patient(cwd, tuple(argv[2:]), given) if argv[:2] == ["system", "hint"] else box.tessr(
                    cwd, *argv, stdin=given)
                ran.size = len(given or b"")
                answers[f"{key}/raw"] = ran
        elif "mcp" in step:
            answers[f"{key}/mcp"] = door(box, cwd, step["mcp"])
        elif "git" in step:
            box.git(cwd, *step["git"])
        elif "engine" in step:
            box.stop(cwd)
        elif "edit" in step:
            edits(step)
        else:
            raise Instrument(f"{key}: a step of no known kind")
    answers[f"{sequence['name']}/end/state"] = state(box, repo)
    return answers


def references(source: Path) -> dict[str, Any]:
    return json.loads((source / "references.json").read_text("utf-8"))


def of_hint(name: str) -> bool:
    return name.startswith("hint-")


def benched(source: Path) -> list[dict[str, Any]]:
    """The benchmark's hints as cases of the set `hint-bench`, so that a timed answer has a recorded one to equal."""
    queries = json.loads((source / "bench.json").read_text("utf-8"))
    return [{"name": f"hint-bench-{row}", "repo": queries["repo"], "steps": [{"hint": words[0]} for words in held]}
            for row, held in queries.get("hint", {}).items()]


class Judge:
    def __init__(self, where: Path, source: Path, candidate: str | None, quiet: bool, untimed: bool, only: str | None,
                 sets: list[str] | None, jobs: int):
        self.where, self.source, self.quiet, self.only, self.jobs = where, source, quiet, only, jobs
        self.references = references(source)
        self.baseline = install(where, BASELINE)
        self.candidate = install(where, candidate) if candidate else None
        self.untimed = untimed or candidate is None
        self.places = Places(where, source / "fixtures", self.baseline)
        self.prose = Prose(source / "fixtures")
        held = {file.stem: json.loads(file.read_text("utf-8")) for file in sorted((source / "cases").glob("*.json"))}
        if (source / "bench.json").exists() and benched(source):
            held["hint-bench"] = benched(source)
        names = [sequence["name"] for each in held.values() for sequence in each]
        if len(names) != len(set(names)):
            raise Instrument("two sequences have one name")
        self.sets = {name: each for name, each in held.items() if sets is None or name in sets}
        self.runs = Path(tempfile.mkdtemp(prefix="run-", dir=where))

    def reference(self, name: str) -> Path:
        """The build whose answers the set `name` holds."""
        return install(self.where, self.references["hint" if of_hint(name) else "rest"]["commit"])

    def run(self, sequence: dict[str, Any], binaries: Path, untimed: bool) -> tuple[dict[str, Ran], dict[str, str]]:
        box = Box(Path(tempfile.mkdtemp(prefix="box-", dir=self.runs)), binaries)
        try:
            answers = played(sequence, self.places, box, self.prose, 1 if untimed else HOOK_SECONDS)
            return answers, {key: ran.digest(box.root) for key, ran in answers.items()}
        finally:
            box.close()

    def recorded(self, name: str) -> dict[str, tuple[str, str]]:
        """Each recorded answer's digest, and how it counts."""
        file = self.source / "answers" / f"{name}.tsv"
        if not file.exists():
            raise Instrument(f"no recorded answers for {name}: run --record")
        rows = (line.split("\t") for line in file.read_text("utf-8").splitlines())
        return {row[0]: (row[3], row[4] if len(row) > 4 else JUDGED) for row in rows}

    def printed(self, binaries: Path, answers: dict[str, Ran], digests: dict[str, str]) -> None:
        """Every late hook replaced by what the build's own printer makes of its complete answer; one in time must be
        that too. A late hook of an answer that crashed is one that crashed."""
        for key, ran in list(answers.items()):
            beside = answers.get(key.removesuffix("/hook") + "/json") if key.endswith("/hook") else None
            if beside is None or beside.exit != 0 or beside.late:
                if ran.late and beside is not None and CRASH in beside.out:
                    answers[key] = Ran(0, CRASH, b"", 0.0, 0, size=ran.size)
                elif ran.late:
                    raise Instrument(f"{key}: no complete answer to record")
                continue
            made = subprocess.run([str(binaries / "python"), "-c", PRINTER], input=beside.out, capture_output=True,
                                  check=True).stdout
            if ran.late:
                answers[key] = Ran(0, made, b"", 0.0, 0, size=ran.size)
                digests[key] = answers[key].digest(self.runs)
            elif made != ran.out:
                raise Instrument(f"{key}: the hook does not print the complete answer")

    def play(self, chosen: list[dict[str, Any]], binaries: Path, untimed: bool) -> list[Any]:
        for place in sorted({sequence["repo"] for sequence in chosen}):
            self.places.template(place)
        with ThreadPoolExecutor(self.jobs) as pool:
            return list(pool.map(lambda sequence: self.run(sequence, binaries, untimed), chosen))

    def record(self) -> None:
        """The answers of every set, or of the hint's, from their reference builds."""
        judged_bytes = self.references["hint"]["judged_bytes"]
        (self.source / "answers").mkdir(exist_ok=True)
        try:
            for name, sequences in self.sets.items():
                binaries = self.reference(name)
                done = self.play(sequences, binaries, True)
                lines, count = {}, {JUDGED: 0, OVER: 0, CRASHED: 0}
                for answers, digests in done:
                    if of_hint(name):
                        self.printed(binaries, answers, digests)
                    for key, ran in answers.items():
                        counts = CRASHED if FAILED.search(ran.out + ran.err) else \
                            OVER if judged_bytes is not None and ran.size > judged_bytes else JUDGED
                        count[counts] += 1
                        lines[key] = f"{key}\t{ran.exit}\t{len(ran.out)}\t{digests[key]}" + (
                            f"\t{counts}" if of_hint(name) or counts == CRASHED else "")
                file = self.source / "answers" / f"{name}.tsv"
                before = self.recorded(name) if file.exists() else {}
                file.write_text("\n".join(sorted(lines.values())) + "\n", "utf-8")
                now = self.recorded(name)
                changed = [key for key in now if key in before and now[key][0] != before[key][0]]
                told = ", ".join(f"{sum(before[key][1] == how for key in changed)} that was {how}"
                                 for how in count if any(before[key][1] == how for key in changed))
                print(f"recorded {name}: {len(lines)} answers, {count[OVER]} over, {count[CRASHED]} crashed; "
                      f"{len(now.keys() - before.keys())} new, {len(changed)} changed{': ' + told if told else ''}",
                      flush=True)
        finally:
            shutil.rmtree(self.runs, ignore_errors=True)

    def explain(self, name: str, sequence: dict[str, Any], keys: list[str], given: dict[str, Ran],
                expected: dict[str, tuple[str, str]]) -> None:
        """The reference's own answers beside the candidate's; `Instrument` when the reference's are not the record's."""
        binaries = self.reference(name)
        answers, digests = self.run(sequence, binaries, True)
        if of_hint(name):
            self.printed(binaries, answers, digests)
        drifted = [key for key in keys if digests.get(key) != expected[key][0]]
        if drifted:
            raise Instrument(f"the reference build itself no longer gives {len(drifted)} recorded answers"
                             + ("" if self.quiet else f", {drifted[0]} first"))
        if self.quiet:
            return
        for key in keys:
            sides = []
            for side, ran in (("baseline", answers.get(key)), ("candidate", given.get(key))):
                file = self.where / "differ" / side / key.replace("/", "_")
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b"no answer" if ran is None else b"exit %d\n" % ran.exit + ran.out + ran.err)
                sides.append(file.read_bytes().decode("utf-8", "replace").splitlines())
            print(f"DIFFER {key}")
            for line in list(difflib.unified_diff(*sides, "reference", "candidate", n=0, lineterm=""))[:8]:
                print("    " + line[:300])

    def verdict(self, wanted: str) -> int:
        """Each variant of the build asked for, and whether its compiled files are used."""
        self.installed: dict[str, str] = {}
        try:
            if self.candidate is None:
                return self.judged("the reference builds", None, list(self.sets))
            files = native.compiled_files(self.candidate)
            if not files:
                if wanted not in ("all", "installed", "python"):
                    raise Instrument("the build ships no compiled file")
                return self.judged("the build, all Python", self.candidate, list(self.sets))
            results = []
            for variant in native.variants(self.candidate, files, self.where):
                if wanted not in ("all", variant.name):
                    continue
                sets = [name for name in self.sets if variant.whole or "native" in name]
                if sets:
                    results.append(self.judged(variant.name, variant.make(), sets))
            if wanted in ("all", "installed"):
                results.append(self.used(files))
            if not results:
                raise Instrument("no variant of that name has a case")
            return max(results)
        finally:
            shutil.rmtree(self.runs, ignore_errors=True)

    def used(self, files: list[Path]) -> int:
        """1 when a compiled file answers none of the three reads on a warm engine."""
        self.runs.mkdir(exist_ok=True)
        root = Path(tempfile.mkdtemp(prefix="box-", dir=self.runs))
        box = Box(root, native.copied(self.candidate, root / "build"))
        try:
            place = next(sequence["repo"] for each in self.sets.values() for sequence in each)
            repo = self.places.place(place, box)
            hints = Hints(box, HOOK_SECONDS)
            event = json.dumps({"prompt": "what of the ledger?"}).encode()
            reads = {"find": lambda: box.tessr(repo, "find", "--every-registry", "ledger"),
                     "brief": lambda: box.tessr(repo, "brief", "no such name"),
                     "hint": lambda: hints(repo, ("--hook", "claude-code"), event)}
            faults = native.unused(box, repo, reads)
        finally:
            box.close()
        for fault in faults:
            print(f"FELL BACK {fault}")
        if not faults:
            print(f"every one of {len(files)} compiled files is used")
        return 1 if faults else 0

    def judged(self, title: str, binaries: Path | None, sets: list[str]) -> int:
        total = differing = late = unjudged = apart = 0
        begun = time.monotonic()
        for name in sets:
            chosen = [sequence for sequence in self.sets[name] if self.only is None or self.only in sequence["name"]]
            print(f"{time.strftime('%H:%M:%S')} {title}: {name}, {len(chosen)} sequences", file=sys.stderr, flush=True)
            done = self.play(chosen, binaries or self.reference(name), self.untimed)
            expected = self.recorded(name)
            asked = {key for key in expected if key.split("/")[0] in {item["name"] for item in chosen}}
            given = {key for _, digests in done for key in digests}
            if asked != given:
                raise Instrument(f"{name}: the cases and the recorded answers are not one set")
            for sequence, (answers, digests) in zip(chosen, done):
                keys = []
                for key, digest in digests.items():
                    right, counts = expected[key]
                    if answers[key].late:
                        late += 1
                        if self.untimed or counts != JUDGED:
                            continue
                        if not self.quiet:
                            print(f"NO ANSWER in {HOOK_SECONDS} s: {key}")
                    elif counts != JUDGED:
                        unjudged += 1
                        if self.installed.setdefault(key, digest) != digest:
                            apart += 1
                            if not self.quiet:
                                print(f"APART from the installed build: {key}")
                        continue
                    total += 1
                    if digest != right:
                        keys.append(key)
                differing += len(keys)
                unlike = [key for key in keys if not answers[key].late]
                if unlike:
                    self.explain(name, sequence, unlike, answers, expected)
        if total == 0:
            raise Instrument("no case ran")
        print(f"{'DIFFERS' if differing or apart else 'HOLDS'}: {total - differing} of {total} answers are the reference's, "
              f"in {time.monotonic() - begun:.0f} s ({title}; {late} hooks past their deadline, {unjudged} answers not "
              f"judged{f', {apart} of them unlike the installed build' if apart else ''})", flush=True)
        return 1 if differing or apart else 0


def unsealed(archive: Path, digest: str, into: Path) -> Path:
    if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise Instrument("the seal's digest is not the one given")
    subprocess.run(["tar", "-xzf", str(archive), "-C", str(into)], check=True)
    return into


def step_taken(source: Path, args: argparse.Namespace) -> None:
    """`references.json` once the hint's reference is replaced: the step before it kept under `before`."""
    held = references(source)
    old = held["hint"]
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify", f"{args.reference}^{{commit}}"],
                            capture_output=True, check=True, text=True).stdout.strip()
    held["hint"] = {"step": args.step, "commit": commit,
                    "judged_bytes": None if args.judged_bytes == "all" else int(args.judged_bytes),
                    "before": [*old.get("before", []), {name: old[name] for name in ("step", "commit", "judged_bytes")}]}
    (source / "references.json").write_text(json.dumps(held, indent=1) + "\n", "utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--candidate", help="a tree or a revision (default: the reference builds themselves)")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--only", help="the sequences whose name holds this")
    parser.add_argument("--sets", type=lambda text: text.split(","), help="these sets alone")
    parser.add_argument("--lab", type=Path)
    parser.add_argument("--seal", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--source", type=Path, default=HERE, help="a directory of cases, fixtures and answers")
    parser.add_argument("--quiet", action="store_true", help="counts alone, no case named")
    parser.add_argument("--untimed", action="store_true", help="count a hook past its deadline, never fail it")
    parser.add_argument("--variants", default="all", help="one variant of a build with compiled files, by its name")
    parser.add_argument("--record", choices=("all", "hint"), help="record the reference builds' answers")
    parser.add_argument("--reference", help="with --record hint: the build that becomes the hint's reference")
    parser.add_argument("--step", help="with --reference: the step's name")
    parser.add_argument("--judged-bytes", help="with --reference: the longest message judged, in bytes, or all")
    args = parser.parse_args()
    if args.record and (args.candidate or args.only or args.sets or args.seal):
        parser.error("--record takes the reference builds and every case of theirs")
    if args.reference and not (args.record == "hint" and args.step and args.judged_bytes):
        parser.error("--reference takes --record hint, --step and --judged-bytes")
    where = lab(args.lab)
    private = Path(tempfile.mkdtemp(prefix="opened-", dir=where)) if args.seal else None
    try:
        source = unsealed(args.seal, args.sha256 or "", private) if private else args.source.resolve()
        if private:
            where = private / "lab"
            where.mkdir()
        if args.reference:
            step_taken(source, args)
        judge = Judge(where, source, args.candidate, args.quiet or private is not None, args.untimed, args.only,
                      args.sets, args.jobs)
        if args.record:
            judge.sets = {name: held for name, held in judge.sets.items() if args.record == "all" or of_hint(name)}
            judge.record()
            return 0
        return judge.verdict(args.variants)
    except (Instrument, OSError, subprocess.CalledProcessError) as error:
        print(f"no verdict: {type(error).__name__ if private else error}", file=sys.stderr)
        return 2
    finally:
        if private:
            shutil.rmtree(private, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
