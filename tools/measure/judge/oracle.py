#!/usr/bin/env python3
"""The oracle of `tessr find` and `tessr brief`: a build answers every case byte for byte as the baseline does.

    python3 tools/measure/judge/oracle.py [--candidate TREE|REV] [--jobs 4] [--only NAME] [--lab DIR]
        [--seal ARCHIVE --sha256 DIGEST] [--source DIR] [--quiet] [--record]

With no `--candidate` the baseline build is judged against its own recorded answers, which must be green. The cases
stand in `cases/*.json`, each a list of sequences; a sequence names its repository of `fixtures/fixtures.json` and
its steps, run in order against one engine, no pause between them:

- `{"q": [argv...], "cwd"?}`: the command in text and with `--json`, the two in turn first, so that after an edit
  each form is the first to be asked half the time;
- `{"together": [[argv...], ...]}`: the commands at once, one process each;
- `{"mcp": [[tool, arguments], ...]}`: one session of the MCP door, its answers in the order of the calls;
- `{"edit": ..., "path": ...}`: one change of the repository (`Edits`); `{"git": [argv...]}`; `{"engine": "stop"}`.

An answer is its exit code, its standard output and its standard error, the sandbox's own path taken out; its SHA-256
is compared with `answers/<cases>.tsv`, recorded from the baseline by `--record`. After the last step the working tree's
files and the repository's refs are compared too, so that a build that writes there shows. `§` in a case stands for
the hyphen of an id.

For a sequence that differs, the baseline build runs it again: its answers must be the recorded ones, or the fault is
the instrument's; both builds' answers are kept in `<lab>/differ/` and the first differing lines are printed. With
`--seal`, the cases, fixtures and answers come from the archive, whose digest is checked first, and only counts are
printed.

Exit 0: every answer holds. 1: an answer differs. 2: the instrument could not judge."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from side import BASELINE, HERE, Box, Instrument, Places, Ran, install, lab

HYPHEN = "§"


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
        path.write_bytes(bytes.fromhex(step["hex"]) if "hex" in step else step["text"].encode())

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


def played(sequence: dict[str, Any], places: Places, box: Box) -> dict[str, Ran]:
    """Every answer of one sequence, by its place in it."""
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


class Judge:
    def __init__(self, where: Path, cases: Path, fixtures: Path, answers: Path, candidate: str, quiet: bool):
        self.baseline = install(where, BASELINE)
        self.binaries = self.baseline if candidate == BASELINE else install(where, candidate)
        self.places = Places(where, fixtures, self.baseline)
        self.where, self.quiet = where, quiet
        self.sets = {file.stem: json.loads(file.read_text("utf-8")) for file in sorted(cases.glob("*.json"))}
        self.answers = answers
        names = [sequence["name"] for held in self.sets.values() for sequence in held]
        if len(names) != len(set(names)):
            raise Instrument("two sequences have one name")
        self.runs = Path(tempfile.mkdtemp(prefix="run-", dir=where))

    def run(self, sequence: dict[str, Any], binaries: Path) -> tuple[dict[str, Ran], dict[str, str]]:
        box = Box(Path(tempfile.mkdtemp(prefix="box-", dir=self.runs)), binaries)
        try:
            answers = played(sequence, self.places, box)
            return answers, {key: ran.digest(box.root) for key, ran in answers.items()}
        finally:
            box.close()

    def recorded(self, name: str) -> dict[str, str]:
        file = self.answers / f"{name}.tsv"
        if not file.exists():
            raise Instrument(f"no recorded answers for {name}: run --record")
        rows = (line.split("\t") for line in file.read_text("utf-8").splitlines())
        return {key: digest for key, _exit, _size, digest in rows}

    def record(self, name: str, played: list[tuple[dict[str, Ran], dict[str, str]]]) -> None:
        self.answers.mkdir(exist_ok=True)
        lines = [f"{key}\t{ran.exit}\t{len(ran.out)}\t{digests[key]}" for answers, digests in played
                 for key, ran in answers.items()]
        (self.answers / f"{name}.tsv").write_text("\n".join(sorted(lines)) + "\n", "utf-8")

    def explain(self, sequence: dict[str, Any], keys: list[str], given: dict[str, Ran],
                expected: dict[str, str]) -> None:
        """The baseline's own answers beside the candidate's; `Instrument` when the baseline's are not the record's."""
        answers, digests = self.run(sequence, self.baseline)
        drifted = [key for key in keys if digests.get(key) != expected.get(key)]
        if drifted:
            raise Instrument(f"the baseline build itself no longer gives {len(drifted)} recorded answers"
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
            for line in list(difflib.unified_diff(*sides, "baseline", "candidate", n=0, lineterm=""))[:8]:
                print("    " + line[:300])

    def verdict(self, only: str | None, jobs: int, recording: bool) -> int:
        total = differing = 0
        begun = time.monotonic()
        try:
            for name, sequences in self.sets.items():
                chosen = [sequence for sequence in sequences if only is None or only in sequence["name"]]
                for place in sorted({sequence["repo"] for sequence in chosen}):
                    self.places.template(place)
                with ThreadPoolExecutor(jobs) as pool:
                    done = list(pool.map(lambda sequence: self.run(sequence, self.binaries), chosen))
                if recording:
                    self.record(name, done)
                    print(f"recorded {name}: {sum(len(digests) for _, digests in done)} answers")
                    continue
                expected = self.recorded(name)
                asked = {key for key in expected if key.split("/")[0] in {item["name"] for item in chosen}}
                given = {key for _, digests in done for key in digests}
                if asked != given:
                    raise Instrument(f"{name}: the cases and the recorded answers are not one set")
                for sequence, (answers, digests) in zip(chosen, done):
                    keys = [key for key in digests if digests[key] != expected[key]]
                    total += len(digests)
                    differing += len(keys)
                    if keys:
                        self.explain(sequence, keys, answers, expected)
        finally:
            shutil.rmtree(self.runs, ignore_errors=True)
        if recording:
            return 0
        if total == 0:
            raise Instrument("no case ran")
        print(f"{'DIFFERS' if differing else 'HOLDS'}: {total - differing} of {total} answers are the baseline's, "
              f"in {time.monotonic() - begun:.0f} s")
        return 1 if differing else 0


def unsealed(archive: Path, digest: str, into: Path) -> Path:
    if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise Instrument("the seal's digest is not the one given")
    subprocess.run(["tar", "-xzf", str(archive), "-C", str(into)], check=True)
    return into


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--candidate", default=BASELINE, help="a tree or a revision (default: the baseline)")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--only", help="the sequences whose name holds this")
    parser.add_argument("--lab", type=Path)
    parser.add_argument("--seal", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--source", type=Path, default=HERE, help="a directory of cases, fixtures and answers")
    parser.add_argument("--quiet", action="store_true", help="counts alone, no case named")
    parser.add_argument("--record", action="store_true", help="record the baseline's answers")
    args = parser.parse_args()
    if args.record and (args.candidate != BASELINE or args.only or args.seal):
        parser.error("--record takes the baseline and every case")
    where = lab(args.lab)
    private = Path(tempfile.mkdtemp(prefix="opened-", dir=where)) if args.seal else None
    try:
        source = unsealed(args.seal, args.sha256 or "", private) if private else args.source.resolve()
        if private:
            where = private / "lab"
            where.mkdir()
        judge = Judge(where, source / "cases", source / "fixtures", source / "answers", args.candidate,
                      quiet=args.quiet or private is not None)
        return judge.verdict(args.only, args.jobs, args.record)
    except (Instrument, OSError, subprocess.CalledProcessError) as error:
        print(f"no verdict: {type(error).__name__ if private else error}", file=sys.stderr)
        return 2
    finally:
        if private:
            shutil.rmtree(private, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
