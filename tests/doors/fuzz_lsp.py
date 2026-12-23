"""Generated editor sessions against `tessr system lsp`, judged by the command line on the same text (UG-5, UGD-5).

    python3 tests/doors/fuzz_lsp.py --seeds 0-39 [--steps 14] [--jobs 2] [--plant] [--no-shrink]

One session is a list of concrete operations drawn from a seed: open, type, undo, save, close, rename a file, switch
branch, commit, delete, a change outside the editor, by one or two editors on one clone, a file never saved among them.
Each editor has a mirror: a copy of the clone whose disk holds, over the clone's files, that editor's buffers of files
the disk holds. After each step the editor's published diagnostics are compared with `tessr check --json` in its mirror,
and at Citations of its text hover, definition, references and the `tessr.brief` command with `tessr resolve` and
`tessr brief`, and completion with `tessr status` and `tessr brief`. A failure is shrunk (operations removed while the
same kind of failure stays) and replayed twice. `--plant` runs a door one edit behind its editor: a run of
it must report failures, which proves that the harness can fail. No `test_` file: pytest does not collect it."""

from __future__ import annotations

import argparse
import json
import os
import queue
import random
import re
import shutil
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from support import lsp
from support.lsp import Session, uri_path
from support.world import World, configured, write_sitecustomize

LIMIT = 10.0
"""The longest wait the session may show, in seconds."""
SETTLE = 12.0
PLANT = """import sys as _sys
if 'lsp' in getattr(_sys, 'orig_argv', []):
    import tessr.doors.lsp as _lsp
    _real = _lsp.Server._notification
    _held = {}
    def _late(self, method, params):
        if method == 'textDocument/didChange':
            uri = params['textDocument']['uri']
            now = params['contentChanges']
            params = {**params, 'contentChanges': _held.get(uri, [])}
            _held[uri] = now
        _real(self, method, params)
    _lsp.Server._notification = _late
"""
CONFIG = """\
schema = 15

[project]
name = "fuzz"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"

[global]
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Term"
"""
FILES = {
    "README.md": "# Readme\n\nThe Ledger is described by DEC-2.d4, its writer by DEC-1.\n",
    "docs/guide.md": "# Guide\n\nRead SPEC-1 first, then DEC-3.\n\n- DEC-2.context says why.\n",
    "docs/dec/DEC-1.md": "# DEC-1 — One engine\n\nOne process writes, as SPEC-1.scope asks.\n",
    "docs/dec/DEC-2.md": "# DEC-2 — Ledger per registry\n\n## Context\n\nNumbers never collide.\n\n## D4\n\n"
                         "Each registry keeps its Ledger.\n\n## Keep it {#keep}\n\nFor ever, see DEC-1.\n",
    "docs/dec/DEC-3.md": "# DEC-3 — Caches\n\nCaches follow DEC-2.keep.\n\n## Reason\n\nSpeed.\n",
    "docs/spec/SPEC-1.md": "# SPEC-1 — Doors\n\n## Scope\n\nThe Engine answers DEC-3.reason.\n",
    "docs/lexicon.md": "# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Engine | The one process of DEC-1. |\n"
                       "| Ledger | The history; its layout is DEC-2.d4. |\n",
}
TOPIC = {"docs/topic.md": "# Topic\n\nOnly on topic: DEC-2.keep and SPEC-1.\n",
         "guides/deep/new.md": "# New\n\nDEC-1 and DEC-3.reason, by the Engine.\n",
         "README.md": FILES["README.md"] + "\nOn topic, DEC-3 too.\n"}
PATHS = sorted({*FILES, *TOPIC} - {"docs/lexicon.md"}) + ["docs/lexicon.md"]
NEW = ["docs/fresh.md", "docs/dec/DEC-9.md", "notes/later.md"]
LINES = ["See DEC-1 and DEC-2.d4.", "Broken: DEC-99 here.", "😀 then DEC-2.keep, 𝒳 then DEC-2.nope.", "`DEC-98` in code.",
         "The Ledger and the Engine.", "- item of SPEC-1.scope", "> quoted DEC-3.reason", "\tDEC-1 after a tab",
         "é DEC-3 e\u0301 DEC-77", "a\u2028b DEC-2 \x0c DEC-96", "[a link](DEC-2.md) to DEC-2", "DEC-1.", "SPEC-2 and SPEC-1.none",
         "```", "## Scope", "| a | DEC-1 |", "ledgers of DEC-02", "**DEC-2**-DEC-3/DEC-1", "<!-- DEC-95 -->", "## D4", "",
         "DEC-2.context.", "## Keep it {#kept}", "See DEC-1\r", "x\rSee DEC-2.d4 and DEC-94"]
CITED = re.compile(r"(?<![\w.`/:-])(?:DEC|SPEC)-[1-9]\d*(?:\.[a-z][a-z0-9-]*)?(?![\w-])(?!\.\w)")


def generate(seed: int, steps: int) -> list[list]:
    """The session of a seed: operations as plain data, so that a shrunk session is replayed without the generator."""
    rng = random.Random(seed)
    two = rng.random() < 0.4
    ops: list[list] = [["open", 0, rng.choice(PATHS)]]
    kinds = ["open"] * 4 + ["type"] * 8 + ["undo"] * 3 + ["save"] * 3 + ["close"] * 2 + ["rename", "switch", "switch",
             "commit", "delete", "outside", "new", "new", "add", "crlf", "erase", "erase", "relabel", "relabel"]
    while len(ops) < steps:
        who, kind = (rng.randrange(2) if two else 0), rng.choice(kinds)
        if kind == "open":
            ops.append([kind, who, rng.choice(PATHS)])
        elif kind == "new":
            ops.append([kind, who, rng.choice(NEW), "\n".join(rng.choices(LINES, k=3)) + "\n"])
        elif kind == "type":
            ops.append([kind, who, rng.randrange(9), rng.randrange(99), rng.choice(LINES), rng.random() < 0.3])
        elif kind == "erase":
            ops.append([kind, who, rng.randrange(9), rng.randrange(99)])
        elif kind in ("undo", "save", "close", "crlf"):
            ops.append([kind, who, rng.randrange(9)])
        elif kind == "rename":
            ops.append([kind, who, rng.randrange(9), rng.choice(["docs/moved.md", "moved/there.md", "docs/dec/DEC-7.md"])])
        elif kind == "outside":
            ops.append([kind, who, rng.choice(PATHS), rng.choice(LINES)])
        elif kind == "delete":
            ops.append([kind, who, rng.choice(PATHS)])
        elif kind == "relabel":
            ops.append([kind, who, rng.choice(["held", "kept", "x1"])])
        else:
            ops.append([kind, who])
    return ops


class Failure(Exception):
    """A difference or a broken session: `kind` is what a shrink must keep."""

    def __init__(self, kind: str, told: str):
        super().__init__(f"{kind}: {told}")
        self.kind = kind


class Editor:
    """One `tessr system lsp` with its buffers, their undo stacks and its mirror clone."""

    def __init__(self, world: World, repo: Path, mirror: Path):
        self.world, self.repo, self.mirror = world, repo, mirror
        self.session = Session(world, repo, workspace={"didChangeWatchedFiles": {"dynamicRegistration": True,
                               "relativePatternSupport": True}, "semanticTokens": {"refreshSupport": True}})
        self.buffers: dict[str, list[str]] = {}
        self.version = 1
        self.published: dict[str, list[dict]] = {}

    def uri(self, path: str) -> str:
        return (self.repo / path).as_uri()

    def pick(self, index: int) -> str | None:
        return sorted(self.buffers)[index % len(self.buffers)] if self.buffers else None

    def open(self, path: str, text: str) -> None:
        self.buffers[path] = [text]
        self.session.open(path, text)

    def put(self, path: str, text: str) -> None:
        self.buffers[path].append(text)
        self.sync(path)

    def sync(self, path: str) -> None:
        self.version += 1
        self.session.change(self.uri(path), self.buffers[path][-1], self.version)

    def close(self, path: str) -> None:
        del self.buffers[path]
        self.session.notify("textDocument/didClose", {"textDocument": {"uri": self.uri(path)}})

    def settle(self) -> None:
        """The editor's watcher reports a change, and the judgement that follows it ends with a refresh request."""
        self.session.notify("workspace/didChangeWatchedFiles", {"changes": [{"uri": self.uri("README.md"), "type": 2}]})
        began = time.monotonic()
        while True:
            try:
                message = self.session.unread.popleft() if self.session.unread else \
                    self.session.incoming.get(timeout=max(SETTLE - (time.monotonic() - began), 0.01))
            except queue.Empty:
                raise Failure("silent", f"no judgement within {SETTLE:g} s of a change") from None
            if message is None:
                raise Failure("ended", self.session.errors.whole().decode()[-1500:])
            method = message.get("method")
            if method == "textDocument/publishDiagnostics":
                self.published[message["params"]["uri"]] = message["params"]["diagnostics"]
            elif method == "window/showMessage":
                if re.search("INTERNAL|Traceback|UNREACHABLE", message["params"]["message"]):
                    raise Failure("internal", message["params"]["message"][-1500:])
            elif method == "workspace/semanticTokens/refresh":
                break
            if "id" in message and method:
                self.session.send({"id": message["id"], "result": None})
        self.session.send({"id": message["id"], "result": None})
        if time.monotonic() - began > LIMIT:
            raise Failure("slow", f"a judgement took {time.monotonic() - began:.1f} s")

    def ask(self, method: str, params: dict):
        began = time.monotonic()
        try:
            answer = self.session.call(method, params)
        except (AssertionError, BrokenPipeError) as exc:
            raise Failure("ended", f"{method}: {str(exc)[-1500:]}") from None
        if time.monotonic() - began > LIMIT:
            raise Failure("slow", f"{method} took {time.monotonic() - began:.1f} s")
        if "error" in answer and re.search("INTERNAL|UNREACHABLE", str(answer["error"])):
            raise Failure("internal", f"{method}: {answer['error']}")
        return answer.get("result")

    def reflect(self) -> None:
        """The mirror made the clone, then this editor's buffers written over the files the disk holds."""
        same_tree(self.repo, self.mirror)
        for path, texts in self.buffers.items():
            if (self.repo / path).is_file():
                (self.mirror / path).write_bytes(texts[-1].encode("utf-8"))


def same_tree(source: Path, target: Path) -> None:
    """`target` made equal to `source` in place, every directory kept, but `.git/tessera`, which is each clone's own:
    a `.git` replaced whole would be another clone to the engine that serves the mirror."""
    held = {name for name in os.listdir(source) if (target.name, name) != (".git", "tessera")}
    for name in os.listdir(target):
        if name not in held and (target.name, name) != (".git", "tessera"):
            shutil.rmtree(target / name) if (target / name).is_dir() else (target / name).unlink()
    for name in held:
        if (source / name).is_dir():
            (target / name).mkdir(exist_ok=True)
            same_tree(source / name, target / name)
        elif not (target / name).is_file() or (source / name).read_bytes() != (target / name).read_bytes():
            (target / name).unlink(missing_ok=True)
            shutil.copy2(source / name, target / name)


def lines_of(data: str) -> list[str]:
    """The lines an LSP client counts: ended by LF, CR LF or CR."""
    return re.split(r"\r\n|\n|\r", data)


def edited(text: str, edits: list[dict]) -> str:
    """`text` with an LSP client's text edits applied, their positions read in UTF-16 code units."""
    starts = [0, *(found.end() for found in re.finditer(r"\r\n|\n|\r", text))]
    data = text.encode("utf-16-le")

    def offset(position: dict) -> int:
        return len(text[:starts[position["line"]]].encode("utf-16-le")) + 2 * position["character"]

    for edit in sorted(edits, key=lambda one: offset(one["range"]["start"]), reverse=True):
        data = data[:offset(edit["range"]["start"])] + edit["newText"].encode("utf-16-le") + \
            data[offset(edit["range"]["end"]):]
    return data.decode("utf-16-le")


def units(text: str, column: int) -> int:
    return len(text[:column].encode("utf-16-le")) // 2


class Run:
    """One session run in a sandbox of its own."""

    def __init__(self, root: Path, plant: bool):
        """`KEPT_FOLDERS` in the environment keeps every folder a session names on the disk from the start: the sessions
        that hide the folder made after its first request, so that others show."""
        self.world = world = World(root)
        if plant:
            write_sitecustomize(root / "engine-starts-shim", PLANT)
        bare = world.bare()
        seed = world.repo("seed")
        (seed / ".tessera").mkdir()
        self.write(seed, {".tessera/registries.toml": configured(CONFIG, "origin"), **FILES})
        if "KEPT_FOLDERS" in os.environ:
            self.write(seed, {f"{folder}/.keep": "" for folder in ("guides/deep", "notes", "moved")})
        world.commit_all(seed, "documents")
        world.git(seed, "remote", "add", "origin", str(bare))
        world.git(seed, "push", "-q", "origin", "main")
        world.record_default(seed, bare)
        for argv in (("setup", "converge"), ("adopt", "docs/dec", "docs/spec")):
            done = world.tessr(seed, *argv, "--json")
            assert done.code == 0, (argv, done.out)
        self.repo = seed
        if world.git(seed, "status", "--porcelain"):
            world.commit_all(seed, "converged")
            world.git(seed, "push", "-q", "origin", "main")
        world.git(seed, "switch", "-q", "-c", "topic")
        self.write(seed, TOPIC)
        world.commit_all(seed, "topic")
        world.git(seed, "switch", "-q", "main")
        self.editors: dict[int, Editor] = {}
        self.pool = ThreadPoolExecutor(3)
        self.requests = 0

    @staticmethod
    def write(repo: Path, files: dict[str, str]) -> None:
        for path, text in files.items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_bytes(text.encode("utf-8"))

    def editor(self, who: int) -> Editor:
        if who not in self.editors:
            mirror = self.world.root / f"mirror{who}"
            shutil.copytree(self.repo, mirror, symlinks=True,
                            ignore=lambda at, names: [n for n in names if n.startswith("engine.") or n == "index"]
                            if at == str(self.repo / ".git/tessera") else [])
            self.world.clones.append(mirror)
            self.editors[who] = Editor(self.world, self.repo, mirror)
        return self.editors[who]

    def disk(self, path: str) -> str | None:
        file = self.repo / path
        return file.read_bytes().decode("utf-8") if file.is_file() else None

    def apply(self, op: list) -> Editor:
        kind, editor = op[0], self.editor(op[1])
        path = editor.pick(op[2]) if kind in ("type", "erase", "undo", "save", "close", "crlf", "rename") else None
        if kind in ("open", "new"):
            text = self.disk(op[2])
            if op[2] not in editor.buffers and (text is not None or kind == "new"):
                editor.open(op[2], text if text is not None else op[3])
        elif kind in ("outside", "delete"):
            text = self.disk(op[2])
            if text is not None and kind == "delete":
                (self.repo / op[2]).unlink()
            elif text is not None:
                self.write(self.repo, {op[2]: text + op[3] + "\n"})
                self.reload(op[2], text)
        elif kind == "relabel":
            self.relabel(editor, op[2])
        elif kind == "switch":
            before = {name: self.disk(name) for other in self.editors.values() for name in other.buffers}
            now = self.world.git(self.repo, "branch", "--show-current")
            self.world.git(self.repo, "switch", "-q", "main" if now == "topic" else "topic", check=False)
            for name, text in before.items():
                self.reload(name, text)
        elif kind in ("commit", "add"):
            self.world.git(self.repo, "add", "-A")
            if kind == "commit":
                self.world.git(self.repo, "commit", "-q", "--no-verify", "-m", "work", check=False)
        elif path is None:
            pass
        elif kind == "type":
            rows = editor.buffers[path][-1].split("\n")
            at = op[3] % len(rows)
            rows[at:at + 1] = [rows[at] + " " + op[4]] if op[5] else [rows[at], op[4]]
            editor.put(path, "\n".join(rows))
        elif kind == "erase":
            rows = editor.buffers[path][-1].split("\n")
            del rows[op[3] % len(rows)]
            editor.put(path, "\n".join(rows))
        elif kind == "crlf":
            editor.put(path, re.sub(r"\r?\n", "\r\n", editor.buffers[path][-1]))
        elif kind == "undo":
            if len(editor.buffers[path]) > 1:
                editor.buffers[path].pop()
                editor.sync(path)
        elif kind == "save":
            old = self.disk(path)
            self.write(self.repo, {path: editor.buffers[path][-1]})
            editor.session.notify("textDocument/didSave", {"textDocument": {"uri": editor.uri(path)}})
            self.reload(path, old, but=editor)
        elif kind == "close":
            editor.close(path)
        elif kind == "rename" and (self.repo / path).is_file() and not (self.repo / op[3]).exists() \
                and op[3] not in editor.buffers:
            (self.repo / op[3]).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / path).rename(self.repo / op[3])
            text = editor.buffers[path][-1]
            editor.close(path)
            editor.open(op[3], text)
        return editor

    def relabel(self, editor: Editor, name: str) -> None:
        """F2 on the Anchor of DEC-2: every edit applied to the buffer that holds its file, else to the disk. No Citation
        of the old Address may be left where the edit's own reading, the disk under the buffers, holds one."""
        path = "docs/dec/DEC-2.md"
        text = editor.buffers[path][-1] if path in editor.buffers else self.disk(path)
        if text is None or self.disk(path) is None:
            return
        rows = lines_of(text)
        at = next((number for number, row in enumerate(rows) if re.search(r"^## .*\{#keep\}$", row)), None)
        if at is None:
            return
        answer = self.ask(editor, "textDocument/rename", {"textDocument": {"uri": editor.uri(path)}, "newName": name,
                          "position": {"line": at, "character": units(rows[at], rows[at].index("{#keep}") + 3)}})
        for uri, edits in ((answer or {}).get("changes") or {}).items():
            changed = uri_path(uri).relative_to(self.repo).as_posix()
            before = editor.buffers[changed][-1] if changed in editor.buffers else self.disk(changed)
            after = edited(before, edits)
            if "DEC-2.keep" in after.replace(".keep.", "") and "`" not in after:
                raise Failure("rename-left", f"{changed} still holds DEC-2.keep: {edits} on {before!r}")
            if changed in editor.buffers:
                editor.put(changed, after)
            else:
                self.write(self.repo, {changed: after})
                self.reload(changed, before, but=editor)

    def reload(self, path: str, before: str | None, but: Editor | None = None) -> None:
        """An editor whose buffer equalled the file reads the file again when it changes; a changed buffer stays."""
        now = self.disk(path)
        for editor in self.editors.values():
            if editor is not but and path in editor.buffers and now is not None and now != before \
                    and editor.buffers[path][-1] == before:
                editor.put(path, now)

    def cli(self, editor: Editor, *argv: str):
        return self.world.tessr(editor.mirror, *argv)

    def judge(self, editor: Editor, rng: random.Random) -> None:
        editor.settle()
        editor.reflect()
        checked = self.cli(editor, "check", "--json").json()
        full = [error for key in ("errors", "debt") for error in checked.get(key) or []]
        texts = {path: lines_of((editor.mirror / path).read_bytes().decode("utf-8"))
                 for path in {error["location"].split(":")[0] for error in full} if (editor.mirror / path).is_file()}
        expected, everywhere = {}, set()
        for error in full:
            found = re.fullmatch(r"(.+?):(\d+)(?::(\d+))?", error["location"])
            if found is None and not (editor.mirror / error["location"]).is_file():
                continue  # located in no file of the tree: shown as a message, not published
            path, line, column = (error["location"], 0, 0) if found is None else \
                (found[1], int(found[2]) - 1, int(found[3] or 1) - 1)
            row = texts.get(path, [])
            spot = (path, line, units(row[line], column) if line < len(row) else column, error["code"])
            everywhere.add(spot)
            expected.setdefault(path, set()).add(spot)
        shown = {}
        for uri, items in editor.published.items():
            path = uri_path(uri).relative_to(self.repo).as_posix()
            shown[path] = {(path, item["range"]["start"]["line"], item["range"]["start"]["character"], item["code"])
                           for item in items}
        extra = set().union(*shown.values(), set()) - everywhere
        if extra:
            raise Failure("diagnostics-extra", f"published, not in tessr check: {sorted(extra)}; check: {sorted(everywhere)}")
        changed = set(self.world.git(editor.mirror, "-c", "core.quotepath=off", "diff", "--name-only", "HEAD").splitlines())
        for path in changed | {path for path in editor.buffers if (self.repo / path).is_file()}:
            missing = expected.get(path, set()) - shown.get(path, set())
            if missing:
                raise Failure("diagnostics-missing", f"in tessr check, not published: {sorted(missing)}")
        held = [path for path in editor.buffers if (self.repo / path).is_file()]
        if held:
            self.reads(editor, rng.choice(sorted(held)), rng)

    def reads(self, editor: Editor, path: str, rng: random.Random) -> None:
        rows = lines_of(editor.buffers[path][-1])
        red = {(row, start) for uri, items in editor.published.items() if uri == editor.uri(path)
               for item in items for row, start in [(item["range"]["start"]["line"], item["range"]["start"]["character"])]}
        if self.ask(editor, "textDocument/semanticTokens/full", {"textDocument": {"uri": editor.uri(path)}}) is None:
            if self.world.git(self.repo, "ls-files", "--", path):
                raise Failure("silent-file", f"{path} is tracked, saved and open, and the server answers null for it")
            return
        tokens = {(row, start): bits for row, start, _, bits in lsp.semantic_tokens(editor.session, path)}
        for spot, bits in tokens.items():
            if bits & lsp.REFUSED_MODIFIER and spot not in red:
                raise Failure("red-unexplained", f"{path}:{spot} is red and no diagnostic stands there")
        spots = [(number, found) for number, row in enumerate(rows) for found in CITED.finditer(row)
                 if (number, units(row, found.start())) in tokens and not tokens[number, units(row, found.start())] & 1]
        for number, found in rng.sample(spots, min(2, len(spots))):
            self.citation(editor, path, number, rows[number], found)
        named = [(number, found) for number, row in enumerate(rows) for found in re.finditer(r"\b(?:Ledger|Engine)\b", row)
                 if (number, units(row, found.start())) in tokens and not tokens[number, units(row, found.start())] & 1]
        for number, found in rng.sample(named, min(1, len(named))):
            self.name(editor, path, number, rows[number], found)
        number = rng.randrange(len(rows))
        at = {"textDocument": {"uri": editor.uri(path)},
              "position": {"line": number, "character": rng.randrange(units(rows[number], len(rows[number])) + 2)}}
        if (self.ask(editor, "textDocument/hover", at) is None) != (self.ask(editor, "textDocument/definition", at) is None):
            raise Failure("hover-without-definition", f"{path} {at['position']}")
        self.ask(editor, "textDocument/completion", at)
        if spots:
            self.complete(editor, path, rows, *spots[0])

    def citation(self, editor: Editor, path: str, number: int, row: str, found: re.Match) -> None:
        address = found[0]
        start, end = units(row, found.start()), units(row, found.end())
        at = {"textDocument": {"uri": editor.uri(path)}, "position": {"line": number, "character": start + 1}}
        where = f"{address} at {path}:{number + 1}:{start + 1}"
        runs = [self.pool.submit(self.cli, editor, *argv) for argv in
                (("resolve", address, "--json"), ("brief", address, "--json"), ("brief", address))]
        hover, opened = self.ask(editor, "textDocument/hover", at), self.ask(editor, "textDocument/definition", at)
        cited = self.ask(editor, "textDocument/references", {**at, "context": {"includeDeclaration": False}})
        text = self.ask(editor, "workspace/executeCommand", {"command": "tessr.brief",
                                                             "arguments": [at["textDocument"]["uri"], at["position"]]})
        resolved, briefed, printed = (run.result() for run in runs)
        if resolved.code != 0:
            if opened is not None or hover is not None:
                raise Failure("opens-refused", f"{where}: {resolved.err or resolved.out}; hover {hover}; opens {opened}")
            return
        node, target = briefed.json()["node"], resolved.json()
        spot = {"line": number, "character": start}, {"line": number, "character": end}
        if hover is None or hover["range"] != {"start": spot[0], "end": spot[1]}:
            raise Failure("hover", f"{where}: resolves, hover {hover}")
        card = hover["contents"]["value"].split("\n")
        head = f"**{address}**" + (f" · {node['title']}" if node["title"] else "")
        line = f"`{target['registry']}` ({node['registry_title']}) · {target['path']}:{node['lines'][0]} · {target['state']}"
        if (card[0], card[2]) != (head, line):
            raise Failure("hover-card", f"{where}: hover {card[:3]}, brief {[head, line]}")
        if opened is None or uri_path(opened["uri"]) != self.repo / target["path"]:
            raise Failure("definition", f"{where}: opens {opened}, resolve {target['path']}:{target['lines']}")
        if opened["range"]["start"]["line"] != target["lines"][0] - 1:
            raise Failure("definition-line", f"{where}: opens {opened}, resolve {target['path']}:{target['lines']}")
        # `brief` lists a line that cites twice once; references list each Citation.
        citers = sorted({(item["path"], item["line"]) for group in briefed.json()["cited_by"] for item in group["citers"]})
        listed = sorted({(uri_path(ref["uri"]).relative_to(self.repo).as_posix(), ref["range"]["start"]["line"] + 1)
                         for ref in cited or []})
        if citers != listed:
            raise Failure("references", f"{where}: references {listed}, brief {citers}")
        stamp = re.compile(r"\A(?:stamp|tessr: notice).*\n", re.M)
        if text is None or stamp.sub("", text).rstrip("\n") != stamp.sub("", printed.out).rstrip("\n"):
            raise Failure("brief", f"{where}: tessr.brief {text!r}, tessr brief {printed.out!r}")

    def name(self, editor: Editor, path: str, number: int, row: str, found: re.Match) -> None:
        """A declared name opens its row, and its brief at the cursor is the command line's of the name."""
        at = {"textDocument": {"uri": editor.uri(path)},
              "position": {"line": number, "character": units(row, found.start()) + 1}}
        where = f"{found[0]} at {path}:{number + 1}"
        node = self.cli(editor, "brief", found[0], "--json")
        opened, hover = self.ask(editor, "textDocument/definition", at), self.ask(editor, "textDocument/hover", at)
        if node.code != 0:
            raise Failure("name-refused", f"{where}: a token, and tessr brief refuses: {node.out}")
        want = node.json()["node"]
        if opened is None or hover is None or not hover["contents"]["value"].startswith(f"**{want['title']}**") or \
                (uri_path(opened["uri"]), opened["range"]["start"]["line"] + 1) != (self.repo / want["path"], want["lines"][0]):
            raise Failure("name", f"{where}: opens {opened}, hover {hover}, brief {want}")

    def complete(self, editor: Editor, path: str, rows: list[str], number: int, found: re.Match) -> None:
        prefix = found[0].split("-")[0]
        at = {"textDocument": {"uri": editor.uri(path)},
              "position": {"line": number, "character": units(rows[number], found.start()) + len(prefix) + 1}}
        items = self.ask(editor, "textDocument/completion", at)
        key = {"DEC": "dec", "SPEC": "spec"}[prefix]
        entries = [entry["address"] for entry in self.cli(editor, "status", key, "--json").json()["entries"]]
        labels = [item["label"] for item in items["items"]] if items else None
        if labels != entries:
            raise Failure("completion", f"after {prefix}- at {path}:{number + 1}: {labels}, status {entries}")

    def ask(self, editor: Editor, method: str, params: dict):
        self.requests += 1
        return editor.ask(method, params)

    def end(self) -> None:
        for editor in self.editors.values():
            try:
                editor.session.close()
            except (AssertionError, BrokenPipeError) as exc:
                raise Failure("ended", f"shutdown: {str(exc)[-1500:]}") from None
            if b"Traceback" in editor.session.errors.so_far():
                raise Failure("internal", editor.session.errors.so_far().decode()[-1500:])


def run(ops: list[list], plant: bool = False) -> tuple[str | None, str, int, int]:
    """The kind of failure of a session (None when it agrees throughout), what it told, its steps and its requests."""
    lsp.TIMEOUT = 15
    root = Path(tempfile.mkdtemp(prefix="fuzz-lsp-"))
    session, step = Run(root, plant), 0
    try:
        for step, op in enumerate(ops):
            session.judge(session.apply(op), random.Random(json.dumps(op)))
        session.end()
        return None, "", len(ops), session.requests
    except Failure as failure:
        return failure.kind, f"step {step} {ops[step]}: {failure}", step + 1, session.requests
    finally:
        session.pool.shutdown()
        session.world.stop_all()
        shutil.rmtree(root, ignore_errors=True)


def shrink(ops: list[list], kind: str, plant: bool) -> list[list]:
    """`ops` with halves, then single operations, removed while a run still fails with `kind`."""
    size = max(len(ops) // 2, 1)
    while True:
        at = 0
        while at < len(ops):
            fewer = ops[:at] + ops[at + size:]
            if fewer and run(fewer, plant)[0] == kind:
                ops = fewer
            else:
                at += size
        if size == 1:
            return ops
        size //= 2


def one(job: tuple[int, int, bool, bool]) -> tuple[int, str | None, str, int, int]:
    seed, steps, plant, shrinks = job
    ops = generate(seed, steps)
    try:
        kind, told, ran, requests = run(ops, plant)
        if kind is not None and shrinks:
            ops = shrink(ops[:ran], kind, plant)
            again = [run(ops, plant) for _ in range(2)]
            told = f"{again[0][1]}\n  shrunk: {json.dumps(ops, ensure_ascii=False)}\n  replayed twice: {[r[0] for r in again]}"
    except Exception as exc:  # a defect of the harness is told with its seed, never lost with the pool
        import traceback
        return seed, "harness", traceback.format_exc()[-1500:] or str(exc), 0, 0
    return seed, kind, told, ran, requests


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seeds", default="0-9")
    parser.add_argument("--steps", type=int, default=14)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--plant", action="store_true")
    parser.add_argument("--no-shrink", action="store_true")
    parser.add_argument("--replay", help="a session as JSON, run once")
    asked = parser.parse_args()
    if asked.replay:
        print(run(json.loads(asked.replay), asked.plant))
        return 0
    first, _, last = asked.seeds.partition("-")
    seeds = range(int(first), int(last or first) + 1)
    failed = steps = requests = 0
    with ProcessPoolExecutor(asked.jobs) as pool:
        for done in as_completed([pool.submit(one, (seed, asked.steps, asked.plant, not asked.no_shrink))
                                  for seed in seeds]):
            seed, kind, told, ran, sent = done.result()
            failed, steps, requests = failed + (kind is not None), steps + ran, requests + sent
            if kind is not None:
                print(f"seed {seed}: {told if kind != 'harness' else 'HARNESS ' + told}", flush=True)
    print(f"seeds {asked.seeds}: {len(seeds)} sessions, {steps} steps, {requests} requests, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
