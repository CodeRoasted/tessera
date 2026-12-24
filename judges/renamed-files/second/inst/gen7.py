"""Histories of a repository whose registries are under `enforce = "new"`, drawn from a seed, run on one build of tessr,
and judged after each landing, in each reader, against `model.py`.   See README.md for the commands."""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import traceback
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRIALS = Path(os.environ.get("JUDGE_TRIALS", "/home/user/lab/trials/verdict7"))
sys.path.insert(0, str(HERE))
import model  # noqa: E402
MODES = ("", 'exclude = ["archive/**"]\n', 'candidates = "named"\nexclude = ["archive/**"]\n', 'candidates = "named"\n')
CITES = [False]
PAGES = ("docs/free/p.md", "docs/free/q.md", "docs/r.md", "guide/s.md", "t.md", "src/u.py")


def cite(draw, tag):
    return f"As NOTE-1 tells {tag}." if CITES[0] and draw.random() < 0.6 else ""


def page(draw, tag, cites=True):
    return f"# Page {tag}\n\n" + (f"It leans on NOTE-1 as {tag} says.\n\n" if cites else "") + words(draw, 40) + "\n\n" + words(draw, 20) + tag + "\n"

KEYS = ("notes", "jobs", "items")
POOL = ["a", "b", "c", "d", "e", "{P}-1", "{P}-2", "{P}-5"]
FOLDERS = ["docs/notes", "docs/records", "docs/deep/notes"]
FILES = {"jobs": ["docs/jobs.md", "docs/work.md"], "items": ["docs/items.md", "docs/list.md"]}
PREFIXES = {"notes": ["NOTE", "NOTA"], "jobs": ["JOB", "JAB"], "items": ["ITEM", "ITEN"]}
LANDINGS = ("ff", "merge", "squash", "rebase", "cherry-pick", "protected")
WORDS = "amber birch cedar delta ember fjord grove heron inlet jetty kiosk larch maple nerve olive pearl quill ridge " \
        "slate thorn umber vigil wharf yield zebra".split()
CONFIG = """\
schema = 15

[project]
name = "drawn"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
#shape.notes
[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
on = "heading"
level = 2
#shape.jobs
[registries.items]
prefix = "ITEM"
title = "Items"
counter_start = 1

[registries.items.storage]
kind = "file"
path = "docs/items.md"

[registries.items.rows]
on = "table"
column = "ID"
key = "id"
title_column = "Title"
#shape.items
[allocator]
remote = "origin"
"""
SHAPES = {
    "notes": """
[registries.notes.shape]
enforce = "new"
max_bytes = 400
max_lines = 24
max_sections = 4
section_max_bytes = 100

[[registries.notes.shape.sections]]
title = "Extra"
required = false
max_bytes = 60

[[registries.notes.shape.sections]]
title = "Tail"

[[registries.notes.shape.fields]]
name = "Owner"
""",
    "jobs": """
[registries.jobs.shape]
enforce = "new"
max_bytes = 300
section_max_bytes = 100

[[registries.jobs.shape.fields]]
name = "Owner"
""",
    "items": """
[registries.items.shape]
enforce = "new"
max_bytes = 70
"""}


class Violation(Exception):
    def __init__(self, kind: str, told: str):
        super().__init__(told)
        self.kind = kind


# -- texts ----------------------------------------------------------------------------------------------------------------

def words(draw: random.Random, size: int) -> str:
    out = ""
    while len(out) < size:
        out += (" " if out else "") + draw.choice(WORDS)
    return out[:size].rstrip() or "ox"


def body(draw: random.Random, tag: str, level: int, title: str, big: bool, owner: bool) -> str:
    h = "#" * level
    parts = [title + (f"\n\n**Owner:** {tag}" if owner else "")]
    if big or draw.random() < 0.3:
        parts.append(f"{h} Kept\n\n" + words(draw, 130 if big else 60))
    if draw.random() < 0.4:
        parts.append(f"{h} Extra\n\n" + words(draw, 75 if big else 30))
    for n in range(draw.randint(3, 5) if big else 0):
        parts.append(f"{h}{'#' if n % 2 else ''} Part {n}\n\n" + words(draw, draw.randint(40, 75)))
    parts.append(f"{h} Tail\n\n" + words(draw, 25) + tag)
    return "\n\n".join(parts) + "\n"


def note(draw, tag, big, owner=False):
    return body(draw, tag, 2, f"# Subject {tag}", big, owner)


def job(draw, tag, ident, big, owner=False):
    text = body(draw, tag, 3, f"## {ident} — Subject {tag}", big, owner)
    said = cite(draw, tag)
    return text + (f"\n{said}\n" if said else "")


def item(draw, tag, ident, big):
    said = cite(draw, tag)
    return f"| {ident} | {tag} {said}{words(draw, 90 if big else 30)} |"


def flipped(line: str) -> str:
    """One letter of `line` made a capital, or back."""
    at = max(i for i, c in enumerate(line) if c.isalpha())
    return line[:at] + line[at].swapcase() + line[at + 1:]


EDITS = ("sub", "sub", "grow1", "grow1", "grow", "shrink", "kept", "retitle", "blank", "crlf", "owner", "addsec", "dropsec")


def edited(text: str, op: str, k: int) -> str:
    """`text`, a document or a row, under one edit."""
    if op == "crlf":
        return text.replace("\r\n", "\n") if "\r\n" in text else text.replace("\n", "\r\n")
    end = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(end)
    if text.startswith("|"):
        at, tail, inner = 0, " |", lines[0][:-2]
        lines[0] = (flipped(inner) if op in ("sub", "kept", "retitle") else
                    inner[:-6] if op == "shrink" and len(inner) > 24 else inner + "x" * (k % 9 + 1 if op == "grow" else 1)) + tail
        return end.join(lines)
    at = max(i for i, x in enumerate(lines) if x.strip())
    if op == "blank":
        return text + end * 2
    if op == "sub":
        lines[at] = flipped(lines[at])
    elif op in ("grow1", "grow"):
        lines[at] += "x" * (1 if op == "grow1" else 2 + k % 40)
    elif op == "shrink":
        lines[at] = lines[at][:-7] if len(lines[at]) > 16 else lines[at] + "y"
    elif op == "kept":
        spots = [i for i, x in enumerate(lines) if x.endswith("# Kept")]
        lines[spots[0] + 2 if spots else at] = flipped(lines[spots[0] + 2 if spots else at])
    elif op == "retitle":
        lines[0] = lines[0].replace("Subject", "Matter") if "Subject" in lines[0] else lines[0].replace("Matter", "Subject")
    elif op == "owner":
        if any("**Owner:**" in x for x in lines):
            return edited(text, "sub", k)
        lines[1:1] = ["", "**Owner:** ana"]
    elif op in ("addsec", "dropsec"):
        cut = section(text)
        if op == "dropsec" and cut:
            return text.replace(cut, "", 1)
        if "# Extra" in text:
            return edited(text, "sub", k)
        h = "###" if text.startswith("## ") else "##"
        tail = max(i for i, x in enumerate(lines) if x.endswith("# Tail"))
        lines[tail:tail] = [f"{h} Extra", "", "more " * (1 + k % 14) + "said", ""]
    return end.join(lines)


def section(text: str) -> str | None:
    """The whole range of the first `Kept` section of `text`, its heading included."""
    m = re.search(r"(?m)^(#+) Kept\r?$(?:(?!^#).*(?:\n|\Z))*?.*?(?=^#)", text, re.S)
    return m[0] if m else None


def tag_of(text: str) -> str | None:
    m = re.search(r"\b(t\d+q)\b", text)
    return m[1] if m else None


# -- the world ------------------------------------------------------------------------------------------------------------

class Clone:
    def __init__(self, hist: "History", name: str):
        self.hist, self.name, self.path = hist, name, hist.root / name
        self.branch = "main"
        self.cut = ""     # origin/main where the branch was cut
        self.drafting = False

    def git(self, *args, check=True) -> str:
        return self.hist.git(self.path, *args, check=check)

    @property
    def service(self):
        service = self.hist.Service(self.path)
        service.begin_operation()
        return service

    def read(self, path: str) -> str | None:
        p = self.path / path
        return p.read_bytes().decode() if p.exists() else None

    def write(self, path: str, text: str) -> None:
        p = self.path / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode())

    def commit(self, message: str) -> bool:
        self.git("add", "-A")
        if not self.git("status", "--porcelain"):
            return False
        self.git("commit", "-q", "-m", message)
        return True

    # -- what the tree holds

    def config(self) -> dict:
        import tomllib
        return tomllib.loads(self.read(model.CONFIG))

    def place(self, key) -> model.Placement:
        return model.placement(self.config(), key, tuple(PREFIXES[key]))

    def docs(self, key) -> dict[str, str]:
        """name -> text of each document of the Registry in the working tree."""
        where = self.place(key)
        if where.kind == "directory":
            folder = self.path / where.path
            return {p.name[:-3]: p.read_bytes().decode() for p in sorted(folder.glob("*.md"))} if folder.is_dir() else {}
        data = self.read(where.path)
        return {d.place[1:]: d.data.decode() for d in model.rows(data.encode(), where)} if data else {}

    def put(self, key, name, text: str | None, after: str | None = None) -> None:
        """One document written, or deleted; a row in its place, or at the end."""
        where = self.place(key)
        if where.kind == "directory":
            path = f"{where.path}/{name}.md"
            (self.path / path).unlink() if text is None else self.write(path, text)
            return
        rows = list(self.docs(key).items())
        if name in dict(rows):
            rows = [(n, text if n == name else t) for n, t in rows]
        else:
            rows.append((name, text))
        self.write_rows(key, [t for _, t in rows if t is not None])

    def write_rows(self, key, texts: list[str]) -> None:
        self.write(self.place(key).path, table(texts) if key == "items" else listed(texts))

    def drafts(self, key, tree: model.Tree) -> dict[str, str]:
        """locator -> id of each draft the tree's moves file lists for the Registry."""
        where = model.placement(tree.config(), key, tuple(PREFIXES[key]))
        out = {}
        for line in (tree.read(".tessera/moves") or b"").decode().splitlines():
            f = line.split("\t")
            path = f[2] if f[0] == "draft" and len(f) == 3 else f[1] if f[0] == "adopt" else None
            if path and (path.startswith(where.path + "/") or path.split("#")[0] == where.path):
                out[path] = f[1]
            elif f[0] == "drafting":
                pass
            elif f[0] == "draft" and len(f) == 2 and f[1].split("-draft-")[0] in where.prefixes:
                out[f"{where.path}/{f[1]}.md" if where.kind == "directory" else f"{where.path}#{f[1]}"] = f[1]
        for d in tree.docs(where):  # a minted draft: no line names it, its file or its row states its Provisional id
            m = re.match(r"#?(" + where.id + r"-draft-[0-9a-z]+-\d+)(?:[-. ].*)?$", d.place)
            if m and tree.read(".tessera/moves"):
                out.setdefault(f"{where.path}/{d.place}" if where.kind == "directory" else where.path + d.place, m[1])
        return out

    def entries(self, key, tree: str, service=None) -> dict[int, dict]:
        """number -> what the build binds it to, in a tree: binding is the build's, never this piece's."""
        found = (service or self.service).list_entries(key, tree, 0)["entries"]
        return {int(e["address"].rsplit("-", 1)[1]): e for e in found
                if e.get("path") and e["state"] in ("bound", "followed", "relinked")}


def table(rows: list[str]) -> str:
    return "# Items\n\n| ID | Title |\n|---|---|\n" + "".join(r.rstrip("\n") + "\n" for r in rows)


def listed(rows: list[str]) -> str:
    return "# Jobs\n\n" + "\n".join(r.rstrip("\n") + "\n" for r in rows)


class History:
    def __init__(self, plan: dict, root: Path, Service, TesseraError, readers=True, verbose=False, mint=None):
        self.plan, self.root, self.Service, self.Error = plan, root, Service, TesseraError
        self.readers, self.verbose, self.MintRequest = readers, verbose, mint
        self.told: list[str] = []
        self.bound: dict[str, dict] = {}
        self.stats: Counter = Counter()
        self.clock = 1_760_000_000
        self.tags = 0
        self.past: dict[str, list] = {k: [] for k in KEYS}
        self.draw = random.Random(plan["texts"])
        self.step = -1
        root.mkdir(parents=True)
        self.git(root, "init", "-q", "--bare", "remote.git")
        self.git(root, "clone", "-q", "remote.git", "me")
        self.me = self.you = None

    def git(self, cwd, *args, check=True) -> str:
        self.clock += 1
        os.environ["GIT_AUTHOR_DATE"] = os.environ["GIT_COMMITTER_DATE"] = f"{self.clock} +0000"
        p = subprocess.run(["git", *args], cwd=cwd, capture_output=True)
        if check and p.returncode:
            raise RuntimeError(f"git {' '.join(args)} in {cwd}: {p.stdout.decode()}{p.stderr.decode()}")
        return p.stdout.decode().strip("\n") if p.returncode == 0 else ""

    only: tuple[str, ...] = ()

    def broke(self, kind: str, told: str) -> None:
        """A property broken: the history ends there, unless this run looks for other kinds alone."""
        if self.only and kind not in self.only:
            self.stats[f"passed over: {kind}"] += 1
            return
        raise Violation(kind, told)

    def say(self, text: str) -> None:
        self.told.append(f"[{self.step}] {text}")
        if self.verbose:
            print("   ", self.told[-1], flush=True)

    def tag(self) -> str:
        self.tags += 1
        return f"t{self.tags}q"

    # -- the start

    def start(self) -> None:
        me = self.me = Clone(self, "me")
        plan, draw = self.plan, self.draw
        config = CONFIG
        for key in KEYS:
            config = config.replace(f"#shape.{key}\n", self.shape(key) + "\n" if plan["born"] else f"#shape.{key}\n\n")
        config = config.replace('path = "docs/notes"\n', 'path = "docs/notes"\n' + MODES[plan["mode"]])
        CITES[0] = plan["cite"]
        me.write(model.CONFIG, config)
        me.git("checkout", "-q", "-B", "main")
        for name, big in (("NOTE-1", True), ("NOTE-2", False), ("a", True), ("b", True), ("d", False)):
            me.put("notes", name, note(draw, self.tag(), big))
        me.write_rows("jobs", [job(draw, self.tag(), f"JOB-{n}", n != 2) for n in (1, 2, 3)])
        me.write_rows("items", [item(draw, self.tag(), f"ITEM-{n}", n != 2) for n in (1, 2, 3)])
        for name, big in (("archive/x", True), ("archive/NOTE-7", True), ("archive/y", False)):
            me.put("notes", name, note(draw, self.tag(), big))
        if plan["cite"]:
            for n, p in enumerate(PAGES[:5]):
                me.write(p, page(draw, self.tag(), n not in (1, 4)))
        me.commit("the root")
        me.git("push", "-q", "-u", "origin", "main")
        me.git("remote", "set-head", "origin", "main")
        me.service.converge(False, [])
        self.git(self.root, "clone", "-q", "remote.git", "you")
        self.git(self.root, "clone", "-q", "remote.git", "forge")
        self.you, self.forge = Clone(self, "you"), Clone(self, "forge")
        for name in ("a", "b", "d")[:0 if plan["mode"] > 1 else plan["adopted"]]:
            me.service.adopt([f"docs/notes/{name}.md"], False)
        me.commit("adoption") and me.git("push", "-q", "origin", "main")
        self.you.service.fetch(False)
        self.shaped = plan["born"]

    def shape(self, key):
        return SHAPES[key].replace('enforce = "new"\n', 'enforce = "new"\ncited_from = ["notes"]\n') if key == "notes" and self.plan["cite"] else SHAPES[key]

    def declare(self, on: bool, horizon=False) -> None:
        """The commit that sets, or removes, the shape of each Registry, on the default branch."""
        me = self.me
        self.home(me)
        text = me.read(model.CONFIG)
        for key in KEYS:
            text = text.replace(f"#shape.{key}\n", self.shape(key).strip("\n") + f"\n#end.{key}\n") if on else \
                re.sub(rf"\[registries\.{key}\.shape\].*?(#end\.{key}|(?=\[registries\.(?!{key})|\[allocator))",
                       lambda m: f"#shape.{key}" + ("" if m[1] else "\n\n"), text, flags=re.S)
        if horizon:
            start = me.git("rev-parse", "HEAD")
            me.git("push", "-q", "origin", f"{start}^:refs/tags/behind", check=False)
            text += f'\n[horizon]\nstart = "{start}"\n'
            self.horizon = True
        me.write(model.CONFIG, text)
        me.commit("the shape " + ("declared" if on else "removed"))
        me.git("push", "-q", "origin", "main")
        self.shaped = on

    horizon = False

    # -- moving between branches

    def home(self, c: Clone) -> None:
        """`c` on an up-to-date default branch, its ledgers fetched."""
        if c.branch != "main":
            c.git("reset", "-q", "--hard")
            c.git("checkout", "-q", "main")
            c.branch, c.drafting = "main", False
        c.git("fetch", "-q", "origin")
        c.git("reset", "-q", "--hard", "origin/main")
        c.git("clean", "-qfd")
        c.service.fetch(False)

    def done(self, c: Clone, message: str) -> None:
        """An act ended: committed, and on the default branch pushed."""
        self.say(message)
        if c.commit(message) and c.branch == "main":
            c.git("push", "-q", "origin", "main")
            c.git("fetch", "-q", "origin")

    # -- the steps

    def run(self) -> None:
        self.start()
        for self.step, (who, kind, *n) in enumerate(self.plan["steps"]):
            c = self.you if who == "you" else self.me
            n = (n + [0, 0, 0, 0])[:4]
            try:
                self.take(c, kind, n)
            except self.Error as refused:
                told = str(refused)
                if "INTERNAL" in told:
                    raise Violation("crash", f"{kind}: {told[:600]}")
                self.stats["refused " + told.split("[")[1].split("]")[0] if "[" in told else "refused"] += 1
                self.say(f"{c.name}: {kind} refused: {told.splitlines()[0][:160]}")
                for op in ("merge", "rebase", "cherry-pick"):
                    c.git(op, "--abort", check=False)
                c.git("reset", "-q", "--hard")
                c.git("clean", "-qfd")
                continue
            if self.shaped and kind not in ("branch", "land"):
                self.judged(c, "default" if c.branch == "main" else "staged")
        if self.shaped:
            self.home(self.me)
            self.landed_readers(probe=True)

    def take(self, c: Clone, kind: str, n) -> None:
        if kind in ("declare", "reshape"):
            if kind == "reshape":
                if not self.shaped:
                    return
                self.declare(False)
                self.say("the shape removed")
            elif self.shaped:
                return
            self.declare(True, horizon=kind == "declare" and self.plan["horizon"])
            self.say("the shape declared" + (", the horizon at its parent" if self.horizon and kind == "declare" else ""))
        elif kind == "branch":
            self.home(c)
            c.branch = f"w{self.step}"
            c.git("checkout", "-q", "-b", c.branch)
            c.cut = c.git("rev-parse", "origin/main")
            self.say(f"{c.name}: branch {c.branch}")
        elif kind == "land":
            if c.branch != "main":
                self.land(c, LANDINGS[n[0] % len(LANDINGS)], sync=n[1] % 10 < 7)
        elif kind == "sync":
            if c.branch == "main":
                self.home(c)
                c.service.sync()
            elif not c.drafting:
                c.service.sync()
            self.done(c, f"{c.name}: tessr sync on {c.branch}")
            self.stats["sync"] += 1
        elif kind == "draft":
            if c.branch != "main" and not c.drafting:
                c.service.draft_start()
                c.drafting = True
                self.done(c, f"{c.name}: tessr draft start")
        elif kind == "validate":
            if c.drafting:
                self.validate(c)
        else:
            if c.branch == "main":
                self.home(c)
            getattr(self, "act_" + kind)(c, *n)

    def validate(self, c: Clone) -> None:
        """The draft validated, each file or row without a number drafted first: a tree that holds one is refused."""
        for key in KEYS:
            where, loose = c.place(key), self.loose(c, key)
            if loose:
                paths = [f"{where.path}/{x}.md" for x in loose] if where.kind == "directory" else [where.path]
                c.service.adopt(paths, False)
                self.stats["adopted in a draft"] += len(loose)
                self.done(c, f"{c.name}: tessr adopt {' '.join(paths)} (drafting)")
                self.judged(c, "staged") if self.shaped else None
        plan = c.service.draft_stop(True)
        c.service.draft_stop(False, plan["sync"]["digest"])
        c.drafting = False
        self.done(c, f"{c.name}: the draft validated")
        self.stats["validated"] += 1

    # -- the acts

    def loose(self, c: Clone, key: str) -> list[str]:
        where = c.place(key)
        tree = "worktree"
        numbered = {(e["path"], e["line"] if where.kind == "file" else 1) for e in c.entries(key, tree).values()}
        drafts = c.drafts(key, model.Tree(c.path, tree))
        return [d.place.removesuffix(".md").removeprefix("#") for d in model.Tree(c.path, tree).docs(where)
                if ((f"{where.path}/{d.place}", 1) if where.kind == "directory" else (where.path, d.line)) not in numbered
                and (f"{where.path}/{d.place}" if where.kind == "directory" else where.path + d.place) not in drafts
                and (where.kind == "file" or self.candidate(c, d.place))]

    def candidate(self, c, place):
        said = c.config()["registries"]["notes"]["storage"]
        if said.get("exclude") and place.startswith("archive/"):
            return False
        return said.get("candidates") != "named" or re.search(r"(^|/)NOT[EA]-\d+", place) is not None

    def act_archive(self, c, i, j, k, m) -> None:
        """A note put in the archive folder, or one brought out of it or copied from it, alone or with an edit; or the storage's lines changed."""
        where, docs = c.place("notes").path, c.docs("notes")
        folder = c.path / where / "archive"
        kept = sorted(p.name for p in folder.glob("*.md")) if folder.is_dir() else []
        if k % 7 == 6:
            text = c.read(model.CONFIG)
            for line in MODES[1:]:
                text = text.replace(line, "")
            text = text.replace(f'path = "{where}"\n', f'path = "{where}"\n' + MODES[m % 4])
            c.write(model.CONFIG, text)
            return self.done(c, f"{c.name}: the storage's lines are now {MODES[m % 4].split()}")
        if k % 7 < 2 and docs:
            a = sorted(docs)[i % len(docs)]
            if f"{a}.md" in kept:
                return
            folder.mkdir(parents=True, exist_ok=True)
            c.git("mv", f"{where}/{a}.md", f"{where}/archive/{a}.md")
            return self.done(c, f"{c.name}: git mv {a} archive/{a}")
        free = self.free(c)
        if not kept or not free:
            return
        a, b = kept[i % len(kept)], free[j % len(free)]
        text = c.read(f"{where}/archive/{a}")
        if k % 7 != 5:
            c.git("rm", "-q", f"{where}/archive/{a}")
        op = ("", "", "crlf", "blank", "sub", "grow1")[m % 6]
        c.put("notes", b, edited(text, op, m) if op else text)
        self.done(c, f"{c.name}: archive/{a} {'copied' if k % 7 == 5 else 'moved'} to {b} {op}")

    def act_page(self, c, i, j, k, m) -> None:
        """A free page moved, onto a held name or a free one, copied, deleted, put back, edited, written."""
        if not self.plan["cite"]:
            return
        there = [p for p in PAGES if (c.path / p).exists()]
        away = [p for p in PAGES if p not in there]
        how, past = k % 10, self.past.setdefault("pages", [])
        op = ("", "", "crlf", "blank", "sub", "word")[m % 6]
        def out(text):
            if op == "word":
                return text.replace("leans", "stands") if "leans" in text else text.replace("stands", "leans")
            return edited(text, op, m) if op else text
        if how == 9 or not there:
            if away:
                c.write(away[0], page(random.Random(i), self.tag()))
                self.done(c, f"{c.name}: new page {away[0]}")
            return
        a = there[i % len(there)]
        if how in (0, 1, 2) and len(there) > 1:
            b = [p for p in there if p != a][j % (len(there) - 1)]
            text = c.read(a)
            past.append((b, c.read(b)))
            if how:
                c.git("rm", "-q", b)
                self.done(c, f"{c.name}: delete page {b}")
            c.git("rm", "-q", a)
            c.write(b, out(text))
            return self.done(c, f"{c.name}: page {a} onto {b} {op}")
        if how in (3, 4) and away:
            b, text = away[j % len(away)], c.read(a)
            if how == 3:
                c.git("rm", "-q", a)
            c.write(b, out(text))
            return self.done(c, f"{c.name}: page {a} {'moved' if how == 3 else 'copied'} to {b} {op}")
        if how == 5:
            past.append((a, c.read(a)))
            c.git("rm", "-q", a)
            return self.done(c, f"{c.name}: delete page {a}")
        if how in (6, 7) and past:
            b, text = past[i % len(past)]
            if not (c.path / b).exists():
                c.write(b, out(text))
                self.done(c, f"{c.name}: page {b} put back {op}")
            return
        c.write(a, out(c.read(a)))
        self.done(c, f"{c.name}: page {a} edited {op}")

    def names(self, c: Clone) -> list[str]:
        """The names a note may take; its Registry's first prefix, or its declared one, in the numbered ones."""
        return [x.replace("{P}", PREFIXES["notes"][0]) for x in POOL]

    def free(self, c: Clone) -> list[str]:
        held = c.docs("notes")
        return [x for x in self.names(c) if x not in held]

    def act_edit(self, c, k, i, j, m, note_="") -> None:
        key = KEYS[k % 3]
        docs = c.docs(key)
        if not docs:
            return
        name, op = sorted(docs)[i % len(docs)], EDITS[j % len(EDITS)]
        if key == "jobs" and op == "retitle":
            op = "sub"
        if key != "notes" and op in ("crlf", "blank"):
            op = "sub"
        c.put(key, name, edited(docs[name], op, m))
        self.done(c, f"{c.name}: edit {key} {name}: {op}")

    def act_move(self, c, i, j, k, m) -> None:
        """A note renamed: alone, with an edit (then relinked, or not), or through two commits."""
        docs, free = c.docs("notes"), self.free(c)
        if not docs or not free:
            return
        a, b, where = sorted(docs)[i % len(docs)], free[j % len(free)], c.place("notes").path
        owner = next((n for n, e in c.entries("notes", "worktree").items() if e["path"] == f"{where}/{a}.md"), None)
        c.git("mv", f"{where}/{a}.md", f"{where}/{b}.md")
        how = ("alone", "alone", "alone", "then edited", "edited", "edited, relinked")[k % 6]
        op = EDITS[m % len(EDITS)]
        if how == "alone":
            return self.done(c, f"{c.name}: git mv {a} {b}")
        if how == "then edited":
            self.done(c, f"{c.name}: git mv {a} {b}")
        c.put("notes", b, edited(docs[a], op, m))
        if how != "edited, relinked" or owner is None:
            return self.done(c, f"{c.name}: {f'git mv {a} {b} and' if how == 'edited' else ''} edit {b}: {op}")
        self.done(c, f"{c.name}: git mv {a} {b} with an edit in one commit: {op}")
        c.service.relink(f"{c.place('notes').prefixes[0]}-{owner}", f"{where}/{b}.md")
        self.done(c, f"{c.name}: tessr relink {owner} {b}")

    def act_swap(self, c, i, j, k, m) -> None:
        """Two notes trade names, in one commit or in three; or a note renamed onto a held name."""
        docs, where = c.docs("notes"), c.place("notes").path
        if len(docs) < 2:
            return
        a = sorted(docs)[i % len(docs)]
        b = [x for x in sorted(docs) if x != a][j % (len(docs) - 1)]
        path = lambda x: f"{where}/{x}.md"
        how = k % 4
        if how == 0:
            c.put("notes", a, docs[b]), c.put("notes", b, docs[a])
            self.done(c, f"{c.name}: swap {a} and {b} in one commit")
        elif how == 1:
            for x, y in ((a, "tmp"), (b, a), ("tmp", b)):
                c.git("mv", path(x), path(y))
                self.done(c, f"{c.name}: git mv {x} {y}")
        else:
            self.past["notes"].append((b, docs[b]))
            if how == 2:
                c.git("rm", "-q", path(b))
                self.done(c, f"{c.name}: delete {b}")
            c.git("mv", "-f", path(a), path(b))
            self.done(c, f"{c.name}: git mv {'' if how == 2 else '-f '}{a} {b}")

    def act_copy(self, c, i, j, k, m) -> None:
        docs, free = c.docs("notes"), self.free(c)
        if docs and free:
            a, b = sorted(docs)[i % len(docs)], free[j % len(free)]
            c.put("notes", b, edited(docs[a], ("crlf", "blank", "sub")[k % 3], m) if k % 5 == 4 else docs[a])
            self.done(c, f"{c.name}: copy {a} to {b}{' with a change' if k % 5 == 4 else ''}")

    def act_delete(self, c, k, i, j, m) -> None:
        key = KEYS[k % 3]
        docs = c.docs(key)
        if len(docs) > 1:
            name = sorted(docs)[i % len(docs)]
            if name in c.drafts(key, model.Tree(c.path, "worktree")).values():
                return
            self.past[key].append((name, docs[name]))
            c.put(key, name, None)
            self.done(c, f"{c.name}: delete {key} {name}")

    def act_restore(self, c, k, i, j, m) -> None:
        """A deleted document put back, as it was or edited, under its name or, for a note, another."""
        key = KEYS[k % 3] if self.past[KEYS[k % 3]] else "notes"
        if not self.past[key]:
            return
        name, text = self.past[key][i % len(self.past[key])]
        if key == "notes" and j % 3 == 2 and self.free(c):
            name = self.free(c)[m % len(self.free(c))]
        if name in c.docs(key):
            return
        c.put(key, name, edited(text, "sub", 0) if j % 2 else text)
        self.done(c, f"{c.name}: put back {key} {name}{', edited' if j % 2 else ''}")

    def act_new(self, c, k, i, j, m) -> None:
        """A new document, fitting its shape or not, at a free name."""
        draw, key, big = random.Random(i * 1000 + j), KEYS[k % 3], m % 2 == 1
        if key == "notes":
            free = self.free(c)
            if not free:
                return
            name = free[j % len(free)]
            c.put(key, name, note(draw, self.tag(), big, owner=not big))
        else:
            prefix = c.place(key).prefixes[0]
            name = f"{prefix}-{4 + i % 3}"
            if name in c.docs(key):
                return
            c.put(key, name, (job(draw, self.tag(), name, big, not big) if key == "jobs" else item(draw, self.tag(), name, big)))
        self.done(c, f"{c.name}: new {'large' if big else 'fitting'} {key} {name}")

    def act_adopt(self, c, k, i, j, m) -> None:
        key = KEYS[k % 3] if k % 2 else "notes"
        loose = self.loose(c, key)
        if loose:
            name = loose[i % len(loose)]
            path = f"{c.place(key).path}/{name}.md" if key == "notes" else c.place(key).path
            c.service.adopt([path], False)
            self.stats["adopted in a draft" if c.drafting else "adopted"] += 1
            self.done(c, f"{c.name}: tessr adopt {path}{' (drafting)' if c.drafting else ''}")

    def act_mint(self, c, k, i, j, m) -> None:
        answer = c.service.mint([self.MintRequest("notes", f"Subject {self.tag()}", False)])[0]
        if isinstance(answer, Exception):
            raise answer
        path, title = answer["path"], c.read(answer["path"]).split("\n")[0]
        draw = random.Random(i)
        c.write(path, title + "\n" + note(draw, self.tag(), m % 2 == 1, owner=m % 2 == 0).split("\n", 1)[1])
        self.done(c, f"{c.name}: tessr mint {Path(path).name}, {'large' if m % 2 else 'fitting'}")

    def act_retire(self, c, i, j, k, m) -> None:
        held = sorted(c.entries("notes", "worktree"))
        if held and not c.drafting:
            c.service.retire(f"{c.place('notes').prefixes[0]}-{held[i % len(held)]}", "gone", force=True, now=True)
            self.done(c, f"{c.name}: tessr retire {held[i % len(held)]}")

    def act_section(self, c, k, i, j, m) -> None:
        """A section over its cap moved, or copied, from one Entry to another."""
        key = KEYS[k % 2]
        docs = c.docs(key)
        giving = [x for x in sorted(docs) if section(docs[x])]
        if not giving or len(docs) < 2:
            return
        a = giving[i % len(giving)]
        b = [x for x in sorted(docs) if x != a][j % (len(docs) - 1)]
        cut = section(docs[a])
        at = max((x.start() for x in re.finditer(r"(?m)^#+ Tail", docs[b])), default=len(docs[b]))
        c.put(key, b, docs[b][:at] + cut + docs[b][at:])
        if m % 3:
            c.put(key, a, docs[a].replace(cut, "", 1))
        self.done(c, f"{c.name}: section Kept {'moved' if m % 3 else 'copied'} from {key} {a} to {b}")

    def act_row(self, c, k, i, j, m) -> None:
        """A row moved in its file, given another id, or two rows' texts traded."""
        key = KEYS[1 + k % 2]
        docs = c.docs(key)
        if len(docs) < 2:
            return
        names = list(docs)
        a = names[i % len(names)]
        if j % 3 == 0:
            rest = [x for x in names if x != a]
            rest.insert(m % len(names), a)
            c.write_rows(key, [docs[x] for x in rest])
            return self.done(c, f"{c.name}: {key} row {a} moved in its file")
        if j % 3 == 1:
            to = f"{c.place(key).prefixes[0]}-{7 + m % 2}"
            if to in docs:
                return
            c.write_rows(key, [docs[x].replace(a, to, 1) if x == a else docs[x] for x in names])
            return self.done(c, f"{c.name}: {key} row {a} given the id {to}")
        b = [x for x in names if x != a][m % (len(names) - 1)]
        swap = {a: docs[b].replace(b, a, 1), b: docs[a].replace(a, b, 1)}
        c.write_rows(key, [swap.get(x, docs[x]) for x in names])
        self.done(c, f"{c.name}: {key} rows {a} and {b} trade their texts")

    def act_storage(self, c, k, i, j, m) -> None:
        key = KEYS[k % 3]
        old = c.place(key).path
        to = [p for p in (FOLDERS if key == "notes" else FILES[key]) if p != old]
        new = to[i % len(to)]
        if j % 2:
            c.service.move(key, new, None, False)
        else:
            (c.path / new).parent.mkdir(parents=True, exist_ok=True)
            c.git("mv", old, new)
            c.write(model.CONFIG, c.read(model.CONFIG).replace(f'path = "{old}"', f'path = "{new}"'))
        self.done(c, f"{c.name}: storage of {key} moved to {new} ({'tessr registry move' if j % 2 else 'git mv'})")
        self.stats["storage moved"] += 1

    def act_prefix(self, c, k, i, j, m) -> None:
        """A prefix changed to one of the same length, each row's id with it; a note's file keeps its name."""
        key = KEYS[k % 3]
        if self.plan["cite"] and key == "notes":
            return
        old = c.config()["registries"][key]["prefix"]
        new = next(p for p in PREFIXES[key] if p != old)
        rows = c.docs(key)
        c.write(model.CONFIG, c.read(model.CONFIG).replace(f'prefix = "{old}"', f'prefix = "{new}"'))
        if key != "notes":
            c.write_rows(key, [t.replace(old + "-", new + "-", 1) for t in rows.values()])
        self.done(c, f"{c.name}: prefix of {key} changed from {old} to {new}")
        self.stats["prefix changed"] += 1

    # -- landing

    def land(self, c: Clone, how: str, sync: bool) -> None:
        if c.drafting:
            self.validate(c)
        if sync:
            c.git("fetch", "-q", "origin")
            c.service.sync()
            self.done(c, f"{c.name}: tessr sync on {c.branch}")
        f, branch = self.forge, c.branch
        c.git("push", "-q", "origin", branch)
        f.git("fetch", "-q", "origin")
        moved = f.git("rev-parse", "origin/main") != c.cut
        if how == "protected" and not moved:
            f.git("checkout", "-q", "-B", "main", "origin/main")
            f.write(f"docs/beside-{self.step}.txt", "beside\n")
            f.commit("main moved")
            f.git("push", "-q", "origin", "main")
        promise = self.promised(c) if not moved and self.shaped else None
        f.git("checkout", "-q", "-B", "main", "origin/main")
        base = f.git("merge-base", "main", f"origin/{branch}")
        try:
            if how == "ff" and not moved:
                f.git("merge", "-q", "--ff-only", f"origin/{branch}")
            elif how == "merge" or how == "ff":
                f.git("merge", "-q", "--no-ff", "-m", f"merge {branch}", f"origin/{branch}")
            elif how == "squash":
                f.git("merge", "-q", "--squash", f"origin/{branch}")
                f.git("commit", "-q", "--allow-empty", "-m", f"squash {branch}")
            elif how == "rebase":
                f.git("checkout", "-q", "-B", "side", f"origin/{branch}")
                f.git("rebase", "-q", "main")
                f.git("checkout", "-q", "main")
                f.git("merge", "-q", "--ff-only", "side")
            elif how == "cherry-pick":
                commits = f.git("rev-list", "--reverse", "--no-merges", f"{base}..origin/{branch}").split()
                if commits:
                    f.git("cherry-pick", "--allow-empty", "--keep-redundant-commits", *commits)
            else:
                f.git("checkout", "-q", "-B", "side", f"origin/{branch}")
                f.git("merge", "-q", "-m", "update from main", "main")
                f.git("checkout", "-q", "main")
                f.git("merge", "-q", "--no-ff", "-m", f"merge {branch}", "side")
        except RuntimeError as conflict:
            for op in ("merge", "rebase", "cherry-pick"):
                f.git(op, "--abort", check=False)
            f.git("reset", "-q", "--hard")
            self.stats["landing in conflict, dropped"] += 1
            self.say(f"{branch} not landed by {how}, a conflict: {str(conflict).splitlines()[-1][:120]}")
            return self.home(c)
        f.git("push", "-q", "origin", "main")
        self.say(f"{branch} landed by {how}{', main had moved' if moved else ''}")
        self.stats[f"landed: {how}"] += 1
        self.home(self.me)
        if self.you.branch == "main":
            self.home(self.you)
        self.me.service.converge(False, [])
        if self.shaped:
            if promise is not None:
                self.kept(promise, how)
            self.landed_readers()

    def promised(self, c: Clone) -> dict | None:
        """What the branch binds, when nothing in its own check says that landing will unbind an Entry (AC-28)."""
        answer = c.service.check("staged", False, None)
        if answer.get("unfollowed") or "errors" not in answer or any(
                e["code"].startswith(("E-ENTRY", "E-MOVES")) for e in answer["errors"]):
            return None
        return {(key, n): e["path"] for key in KEYS for n, e in c.entries(key, "staged").items()}

    def kept(self, promise: dict, how: str) -> None:
        now = {(key, n): e["path"] for key in KEYS for n, e in self.me.entries(key, "default").items()}
        self.stats["bindings kept by a landing"] += len(promise)
        lost = {f"{k}-{n}": (path, now.get((k, n))) for (k, n), path in promise.items() if now.get((k, n)) != path}
        if lost:
            self.broke("d", f"landed by {how}, entries the branch bound with no notice are bound elsewhere, or not at "
                                 f"all: {lost}")

    # -- the verdicts

    def answer(self, c: Clone, tree: str, overlay=None, service=None) -> dict:
        try:
            return (service or c.service).check(tree, False, None, overlay)
        except self.Error as refused:
            if "INTERNAL" in str(refused):
                self.broke("crash", str(refused)[:800])
            return {"refused": str(refused)[:300]}

    def judged(self, c: Clone, tree: str, overlay=None, label="") -> dict:
        """The build's verdict of `tree` in `c`, held against the model's."""
        if tree == "staged":
            c.git("add", "-A")
        service = c.service
        answer = self.answer(c, tree, overlay, service)
        if "baselines" not in answer or not answer.get("ledgers"):
            why = answer.get("refused") or ",".join(e["code"] for e in answer.get("errors", []))[:80]
            self.stats[f"no verdict: {why[:60]}"] += 1
            return answer
        self.stats["verdicts"] += 1
        coordinate = c.git("rev-parse", "origin/main")
        self.cited(c, tree, answer, coordinate, overlay, label)
        rev = {"default": coordinate}.get(tree, tree)
        files = model.Tree(c.path, rev, overlay)
        errors = answer["errors"] + answer.get("unfinished", [])
        found = Counter()
        rooms, said = {}, {}
        for e in errors:
            if e["code"].startswith("E-SHAPE-"):
                path, line, _ = e["location"].rsplit(":", 2)
                found[(e["code"], path, int(line))] += 1
                m = re.search(r"at most ([\d\u202f ,]+)", e["expected"])
                text = (e["message"] + " " + e["expected"]).replace("\u202f", "")
                rooms.setdefault((e["code"], path, int(line)), []).append(
                    {int(x) for x in re.findall(r"\d+", text)} if m else set())
                said[(e["code"], path, int(line))] = f"{e['message']}; expected {e['expected']}"
        expected, verdicts = Counter(), {}
        named = {}
        for key in KEYS:
            judge = model.Judge(c.path, key, coordinate, answer["ledgers"].get(key), self.bases(c, key, coordinate))
            if judge.shape is None:
                continue
            told = answer["baselines"].get(key)
            if told != judge.base:
                self.broke("baseline", f"{key}: the build says {told}, the model {judge.base}")
            where = model.placement(files.config(), key, tuple(PREFIXES[key]))
            docs = files.docs(where)
            path = lambda d: f"{where.path}/{d.place}" if where.kind == "directory" else where.path
            for d in docs:  # (a): asked of every document of the storage, by the two trees alone
                for code, p, line in list(found):
                    if p == path(d) and (where.kind == "directory" or line == d.line) and model.canon(d.data) in judge.texts:
                        self.broke("a", f"{label}{c.name}, {tree}: {p}:{line}, a text the baseline "
                                             f"{judge.base[:12]} held, is refused {code}: {said[(code, p, line)]}")
            by_place = {}  # of two rows that state one id, a merge's, the build binds the first
            for d in docs:
                by_place.setdefault(d.place if where.kind == "directory" else d.states, d)
            if not label:  # a probe edits files the default branch binds, and moves none
                self.bound[key] = c.entries(key, tree, service)
            entries = {n: by_place.get(e["path"][len(where.path) + 1:] if where.kind == "directory" else n)
                       for n, e in self.bound[key].items()}
            drafts = c.drafts(key, files)
            some = [(d, n, f"{key}-{n}", False) for n, d in entries.items() if d is not None]
            taken = {id(d) for d, *_ in some}
            for d in docs:
                at = f"{where.path}/{d.place}" if where.kind == "directory" else where.path + d.place
                if at in drafts and id(d) not in taken:
                    some.append((d, d.states, drafts[at], True))
            for d, number, who, draft in some:
                v = judge.judge(d, number, who, draft, path(d))
                verdicts[(v.place, v.line)] = v
                self.stats["judged: " + ("draft, " if draft else "") + ("unchanged" if v.unchanged else
                           f"old by {v.found.why}" if v.found else "new")] += 1
                for code, line, room in v.expected:
                    expected[(code, v.place, line)] += 1
                    if room:
                        named.setdefault((code, v.place, line), []).append(room)
                self.gain(judge, v, found)
        if found != expected:
            more, less = found - expected, expected - found
            lax = "; ".join(f"{k} missing" for k in sorted(less))
            strict = "; ".join(f"{k} {said[k]}" for k in sorted(more))
            about = "; ".join(f"{v.who} at {p}:{v.line}: " + ("unchanged" if v.unchanged else f"old by {v.found.why}, as "
                              f"{v.found.doc.place} of {model.size(v.found.doc.lines)} bytes" if v.found else "new") +
                              f", {model.size(v.doc.lines)} bytes now" for (p, _), v in verdicts.items()
                              if any(k[1] == p and (key != "x") for k in [*more, *less]))
            self.broke("b" if less else "old-as-new", f"{label}{c.name}, {tree}: the build " +
                            (f"lets pass what the model refuses: {lax} " if less else "") +
                            (f"refuses what the model lets pass: {strict} " if more else "") + f"-- model: {about}")
        for at, sizes in named.items():
            for size in sizes:
                if not any(size in numbers for numbers in rooms.get(at, [])):
                    self.broke("room", f"{label}{c.name}, {tree}: {at} should name the size {size} of the baseline: "
                                            f"{said.get(at)}")
        self.last = verdicts
        return answer

    _bases: dict = {}
    _oldies: dict = {}

    def cited(self, c, tree, answer, coordinate, overlay, label) -> None:
        """E-CITE-FROM: never where the baseline held the file, or the row; always on a citing line no commit up to it ever held."""
        if not self.plan["cite"] or "notes" not in answer["baselines"]:
            return
        base = self.bases(c, "notes", coordinate)
        if base is None:
            return
        slot = (str(self.root), base)
        norm = lambda t: t.replace("JAB-", "JOB-").replace("ITEN-", "ITEM-").rstrip("\r")
        if slot not in self._oldies:
            at = model.Tree(c.path, base)
            paths = c.git("ls-tree", "-r", "--name-only", base).split("\n")
            files = {model.canon(d or b"") for d in model.batch(c.path, [f"{base}:{p}" for p in paths])}
            rows_ = {}
            for key in KEYS[1:]:
                rows_[key] = {model.canon(d.data) for d in at.docs(model.placement(at.config(), key, tuple(PREFIXES[key])))}
            log = c.git("log", "-p", "-m", "--format=", "--no-renames", base)
            self._oldies[slot] = files, rows_, {norm(x[1:]) for x in log.split("\n") if x[:1] in "+-" and "NOTE-1" in x}
        files, rows_, lines = self._oldies[slot]
        now = model.Tree(c.path, {"default": coordinate}.get(tree, tree), overlay)
        refused = {tuple(e["location"].rsplit(":", 2)[:2]) for e in answer["errors"] + answer.get("unfinished", []) if e["code"] == "E-CITE-FROM"}
        spans = {}
        for key in KEYS[1:]:
            where = model.placement(now.config(), key, tuple(PREFIXES[key]))
            for d in now.docs(where):
                spans.setdefault(where.path, []).append((d.line, d.line + len(d.data.rstrip().split(b"\n")) - 1, model.canon(d.data) in rows_[key], d.place))
        for path, line in refused:
            if model.canon(now.read(path)) in files:
                self.broke("cite-a", f"{label}{c.name}, {tree}: {path}:{line} refused E-CITE-FROM, its file is one the baseline {base[:12]} held")
            for a, b, same, place in spans.get(path, ()):
                if a <= int(line) <= b and same:
                    self.broke("cite-a", f"{label}{c.name}, {tree}: {path}:{line} refused E-CITE-FROM, its row {place} is one the baseline held")
        if tree == "worktree":
            return
        self.stats["cite: refused"] += len(refused)
        one = (self.bound.get("notes") if False else c.entries("notes", tree)).get(1)
        if one is None:
            self.stats["cite: NOTE-1 not bound"] += 1
            return
        places = [*PAGES, *spans]
        for path in places:
            data = now.read(path)
            for n, text in enumerate((data or b"").decode().split("\n"), 1):
                if "NOTE-1" not in text or (path, str(n)) in refused:
                    continue
                whole = model.canon(data) in files
                row = any(a <= n <= b and same for a, b, same, _ in spans.get(path, ()))
                self.stats["cite: passes, " + ("its file is old" if whole else "its row is old" if row else "its line is old")] += 1
                if norm(text) not in lines:
                    self.broke("cite-b", f"{label}{c.name}, {tree}: {path}:{n} passes, a citing line no commit up to the baseline {base[:12]} held: {text!r}")

    def bases(self, c, key, coordinate):
        slot = (str(self.root), key, coordinate)
        if slot not in self._bases:
            self._bases[slot] = model.baseline(c.path, coordinate, key)
        return self._bases[slot]

    def gain(self, judge, v, found) -> None:
        """(b) as its own reading: by the tag each text carries, an Entry that passes over both its cap and the size its
        own document had in the baseline took another document's room. The contract licenses some; the model says by which
        reading, and one it does not license is a violation."""
        if v.unchanged or v.doc.table:
            return
        now, cap = model.size(v.doc.lines), judge.shape.max_bytes
        tag = tag_of(v.doc.data.decode())
        own = max((model.size(d.lines) for d in judge.old if tag_of(d.data.decode()) == tag), default=0)
        if now > max(cap, own) and ("E-SHAPE-BYTES", v.place, v.line) not in found:
            if v.found is None:
                self.broke("b", f"{v.who} at {v.place}: {now} bytes pass, over the cap {cap} and its own {own}")
            self.stats[f"licensed gain by {v.found.why}"] += 1

    noted = ""

    def states(self, c: Clone, key: str, service) -> dict:
        """number -> (state, path, line) as `c` binds it on the default branch."""
        rows = key != "notes"
        return {e["address"]: (e["state"], e["path"], e["line"] if rows else None)
                for e in service.list_entries(key, "default", 0)["entries"]}

    # -- the probes and the readers

    def probes(self) -> list[dict[str, str]]:
        """Every Entry of the default branch edited at once: to the whole of its room, and to one byte more."""
        out = [{}, {}]
        for key in KEYS:
            where = self.me.place(key)
            texts = [{}, {}]
            for (path, line), v in self.last.items():
                if path == where.path or path.startswith(where.path + "/"):
                    for n in (0, 1):
                        texts[n][v.doc.place] = filled(v, self.shape_cap[key], n)
            for n in (0, 1):
                if where.kind == "directory":
                    out[n] |= {f"{where.path}/{p}": t for p, t in texts[n].items()}
                elif texts[n]:
                    rows = [texts[n].get("#" + name, t) for name, t in self.me.docs(key).items()]
                    out[n][where.path] = table(rows) if key == "items" else listed(rows)
        return out

    shape_cap = {"notes": 400, "jobs": 300, "items": 70}

    def landed_readers(self, probe=False) -> None:
        """After a landing: the full clone against the model, its Entries probed, then each other reader against it."""
        me = self.me
        answer = self.judged(me, "default")
        if "baselines" not in answer:
            return
        overlays = self.probes()
        probed = [self.judged(me, "worktree", overlay, f"probe {'at its room' if n == 0 else 'one byte over'}: ")
                  for n, overlay in enumerate(overlays)]
        if not self.readers or not probe and self.step % 2:  # half the landings, and the end of each history
            return
        same = lambda a: json.dumps({k: a.get(k) for k in ("errors", "unfinished", "exit", "baselines", "ledgers", "refused")},
                                    sort_keys=True)
        bare = lambda a: [e for e in a.get("errors", []) if not e["code"].startswith("E-SHAPE-")]
        full, mine = None, me.service
        fresh = self.root / f"fresh{self.step}"
        self.git(self.root, "clone", "-q", "remote.git", fresh.name)
        others = {"a fresh clone": Clone(self, fresh.name)}
        if self.you.branch == "main":
            others["a colleague's clone"] = self.you
        if self.horizon:
            shallow = self.root / f"shallow{self.step}"
            self.git(self.root, "clone", "-q", "--shallow-exclude=behind", "--no-tags",
                     (self.root / "remote.git").as_uri(), shallow.name)
            others["a shallow clone"] = Clone(self, shallow.name)
        for who, c in others.items():
            c.service.fetch(False)
            service = c.service
            ids = {k: self.states(c, k, service) for k in KEYS}
            full = full or {k: self.states(me, k, mine) for k in KEYS}
            for tree, overlay, ours in (("default", None, answer), ("worktree", overlays[1], probed[1])):
                theirs = self.answer(c, tree, overlay, service)
                if who == "a shallow clone" and "SHALLOW" in same(theirs) and "SHALLOW" not in same(ours):
                    self.broke("c", f"{who} gives no verdict, cut at the horizon: {same(theirs)[:300]}")
                from_ = lambda a: sorted(e["location"] for e in a.get("errors", []) + a.get("unfinished", []) if e["code"] == "E-CITE-FROM")
                if ids == full and "errors" in theirs and "errors" in ours and from_(theirs) != from_(ours):
                    self.broke("cite-c", f"{who} on {tree} refuses E-CITE-FROM {from_(theirs)}, the full one {from_(ours)}")
                if ids != full or bare(theirs) != bare(ours):
                    # What an Entry is bound to is not this piece's: noted, and its documents left out of the comparison.
                    apart = {p for k in KEYS for n in {*ids[k], *full[k]} if ids[k].get(n) != full[k].get(n)
                             for p in (ids[k].get(n), full[k].get(n)) if p}
                    self.stats[f"noted: {who} binds otherwise"] += 1
                    if not self.noted:
                        self.noted = f"{who}: {[(k, n, full[k].get(n), ids[k].get(n)) for k in KEYS for n in {*ids[k], *full[k]} if ids[k].get(n) != full[k].get(n)]}"
                    keep = lambda e: e["code"].startswith("E-SHAPE-") and not any(
                        e["location"].startswith(p[1] + ":" + (f"{p[2]}:" if p[2] else "")) for p in apart if p[1])
                    theirs, ours = ({**x, "errors": [e for e in x.get("errors", []) + x.get("unfinished", []) if keep(e)],
                                     "unfinished": [], "exit": 0} for x in (theirs, ours))
                if same(theirs) != same(ours):
                    a = {json.dumps(e, sort_keys=True) for e in ours.get("errors", []) + ours.get("unfinished", [])}
                    b = {json.dumps(e, sort_keys=True) for e in theirs.get("errors", []) + theirs.get("unfinished", [])}
                    self.broke("c", f"{who} differs from the full one on {tree}: only the full one: {sorted(a - b)[:3]}; "
                                         f"only it: {sorted(b - a)[:3]}; {theirs.get('refused', '')}")
                self.stats[f"same answer: {who}"] += 1
        shutil.rmtree(fresh)
        if self.horizon:
            shutil.rmtree(shallow)


def filled(v: model.Verdict, cap: int, over: int) -> str:
    """The Entry's document, edited, in its whole room of `max_bytes` and `over` bytes more: made from the document the
    model gives it in the baseline, else from a small new one."""
    if v.doc.table:
        room = max(cap, model.size(v.found.doc.lines) if v.found else 0)
        head = v.doc.lines[0].split("|")[1]
        return f"|{head}| " + "z" * (room + over - len(head.encode()) - 5) + " |"
    level = 2 if v.doc.lines[0].startswith("# ") else 3
    title = v.doc.lines[0]
    if v.found:
        text = model.lf(v.found.doc.data).decode().rstrip("\n").split("\n", 1)
        text = title + "\n" + (text[1] if len(text) > 1 else "")
        room = max(cap, model.size(v.found.doc.lines))
    else:
        text, room = f"{title}\n\n**Owner:** ana\n\n{'#' * level} Tail\n\nprobe", cap
    text = edited(text, "sub", 0)
    now = lambda: model.size(text.split("\n"))
    need = room + over - now()
    if need < 0:
        return text + "\n"  # a longer title than the baseline's: over its room whatever `over`, the model says so
    while need > 0:
        if need < 60:
            text += "x" * need
        else:
            chunk = f"\n\n{'#' * (level + 1)} F\n\n"
            text += chunk + "f" * (min(need, 85) - len(chunk) if need - min(need, 85) != 0 else need - len(chunk))
        need = room + over - now()
    return text + "\n"


# -- drawing --------------------------------------------------------------------------------------------------------------

ACTS = {"edit": 7, "move": 8, "swap": 3, "copy": 2, "delete": 3, "restore": 4, "new": 3, "adopt": 5, "mint": 1, "retire": 1,
        "section": 2, "row": 3, "storage": 1, "prefix": 1, "sync": 3, "archive": 9, "page": 12}


def drawn(seed: int) -> dict:
    draw = random.Random(seed)
    num = lambda: [draw.randrange(1000) for _ in range(4)]
    many = {**ACTS, "page": 40, "row": 14, "edit": 4, "move": 5} if seed % 2 else ACTS
    act = lambda who: [who, draw.choices(list(many), list(many.values()))[0], *num()]
    born = draw.random() < 0.12
    plan = {"seed": seed, "texts": draw.randrange(10 ** 6), "born": born, "adopted": draw.choice((1, 2, 3, 3)),
            "horizon": not born and draw.random() < 0.5, "mode": draw.randrange(4), "cite": draw.random() < 0.6 or seed % 2 == 1}
    steps = [] if born else [act("me") for _ in range(draw.randint(0, 4))] + ([["me", "sync"]] if draw.random() < 0.6 else []) + [["me", "declare"]]
    for _ in range(draw.randint(2, 4)):
        who, other = draw.sample(("me", "you"), 2)
        steps.append([who, "branch"])
        if draw.random() < 0.35:
            steps.append([who, "draft"])
        steps += [act(who) for _ in range(draw.randint(2, 6) if seed % 2 else draw.randint(1, 4))]
        if draw.random() < 0.35:
            steps += [[other, "branch"], *(act(other) for _ in range(draw.randint(1, 2))), [other, "land", *num()]]
        steps.append([who, "land", *num()])
        if draw.random() < 0.6:
            steps.append(["me", "sync"])
        if draw.random() < 0.08:
            steps.append(["me", "reshape"])
    return {**plan, "steps": steps}


ONLY: tuple[str, ...] = ()


def one(plan, build, keep=False, readers=True, verbose=False, only=None) -> tuple[Violation | None, History]:
    from tessr.engine.service import MintRequest, Service
    from tessr.foundation.errors import TesseraError
    root = TRIALS / f"run-{os.getpid()}" / f"s{plan['seed']}"
    shutil.rmtree(root, ignore_errors=True)
    hist = History(plan, root, Service, TesseraError, readers, verbose, MintRequest)
    hist.only = ONLY if only is None else only
    bad = None
    try:
        hist.run()
    except Violation as found:
        bad = found
    except (RuntimeError, AssertionError, KeyError, ValueError, IndexError, AttributeError, TypeError) as broken:
        bad = Violation("harness", f"{type(broken).__name__}: {broken}\n{traceback.format_exc()[-1500:]}")
    except TesseraError as refused:
        bad = Violation("harness", f"a refusal outside an act: {refused}\n{traceback.format_exc()[-1500:]}")
    if not keep:
        shutil.rmtree(root, ignore_errors=True)
    return bad, hist


def shrink(plan, build, kind: str, seconds: float) -> dict:
    """Steps dropped, halves first, while the same property still breaks."""
    until, best, last = time.time() + seconds, plan, len(plan["steps"])

    def breaks(p) -> bool:
        nonlocal last
        bad, hist = one(p, build, readers=kind == "c", only=(kind,))
        if bad is not None and bad.kind == kind:
            last = hist.step
        return bad is not None and bad.kind == kind
    for flag in ("horizon", "born"):
        if best[flag] and flag == "horizon" and breaks({**best, flag: False}):
            best = {**best, flag: False}
    if not breaks(best):
        return plan
    best = {**best, "steps": best["steps"][:last + 1]}
    width = max(1, len(best["steps"]) // 3)
    while time.time() < until:
        at, cut = 0, False
        while at < len(best["steps"]) and time.time() < until:
            fewer = {**best, "steps": best["steps"][:at] + best["steps"][at + width:]}
            if any(s[1] == "declare" for s in best["steps"]) and not any(s[1] == "declare" for s in fewer["steps"]):
                at += width
                continue
            if breaks(fewer):
                best, cut = {**fewer, "steps": fewer["steps"][:last + 1]}, True
            else:
                at += width
        if width == 1 and not cut:
            break
        width = max(1, width // 2)
    return best


def sandbox() -> None:
    home = TRIALS / f"run-{os.getpid()}" / "home"
    home.mkdir(parents=True, exist_ok=True)
    (home / ".gitconfig").write_text("[user]\n name = Judge\n email = judge@example.invalid\n[init]\n defaultBranch = main\n"
                                     "[protocol \"file\"]\n allow = always\n[advice]\n detachedHead = false\n"
                                     "[gc]\n auto = 0\n[maintenance]\n auto = false\n")
    for name in list(os.environ):
        if name.startswith("GIT_"):
            del os.environ[name]
    os.environ.update(HOME=str(home), GIT_CONFIG_GLOBAL=str(home / ".gitconfig"), GIT_CONFIG_NOSYSTEM="1",
                      XDG_CACHE_HOME=str(home / ".cache"), LANG="C.UTF-8", PYTHONUTF8="1")
    os.environ.pop("XDG_CONFIG_HOME", None)


def main() -> int:
    ask = argparse.ArgumentParser()
    ask.add_argument("--build", required=True, help="a directory holding src/tessr (build.sh prints it)")
    ask.add_argument("--seeds", default="0:1000000", help="from:to")
    ask.add_argument("--part", default="0/1", help="this part of n: takes each n-th seed")
    ask.add_argument("--seconds", type=float, default=50)
    ask.add_argument("--only", default="", help="the kinds of failure to stop at, comma-separated: "
                     "a,b,c,d,old-as-new,room,baseline,crash,harness (default: every kind)")
    ask.add_argument("--stop", type=int, default=3, help="how many failing seeds end the part")
    ask.add_argument("--shrink", type=float, default=0, help="seconds to shrink the first failure of each kind")
    ask.add_argument("--replay", help="a plan (json) printed by an earlier failure, or a file holding it")
    ask.add_argument("--quick", action="store_true", help="no other reader: the full clone against the model alone")
    ask.add_argument("--keep", action="store_true", help="leave the repositories in place")
    ask.add_argument("--json", help="write the merged-count record here")
    ask.add_argument("-v", action="store_true")
    a = ask.parse_args()
    global ONLY
    ONLY = tuple(filter(None, a.only.split(",")))
    sandbox()
    sys.path.insert(0, a.build + "/src")
    import tessr
    assert Path(tessr.__file__).is_relative_to(Path(a.build).resolve()), tessr.__file__
    from tessr.citations import rollout
    asked, tally = rollout._unedited, Counter()

    def counted(*args):
        out = asked(*args)
        tally["cite: blame left refused, asked of the text"] += len(args[7])
        tally["cite: of these spared as unedited"] += len(out)
        return out
    rollout._unedited = counted
    began, failures, stats, ran = time.time(), [], Counter(), 0
    if a.replay:
        text = a.replay if a.replay.lstrip().startswith("{") else Path(a.replay).read_text()
        plans = iter([json.loads(text)])
    else:
        low, high = map(int, a.seeds.split(":"))
        part, parts = map(int, a.part.split("/"))
        plans = (drawn(seed) for seed in range(low + part, high, parts))
    kinds = Counter()
    for plan in plans:
        if ran and time.time() - began > a.seconds or len(failures) >= a.stop:
            break
        ran += 1
        bad, hist = one(plan, a.build, a.keep, readers=not a.quick, verbose=a.v)
        stats += hist.stats
        if hist.noted and stats["noted"] < 1:
            stats["noted"] += 1
            print(f"noted, seed {plan['seed']}: {hist.noted}")
        if bad is None:
            continue
        kinds[bad.kind] += 1
        failures.append({"seed": plan["seed"], "kind": bad.kind, "told": str(bad)})
        print(f"\nFAILED seed {plan['seed']} ({bad.kind}) at step {hist.step}: {bad}")
        if a.shrink and kinds[bad.kind] == 1:
            least = shrink(plan, a.build, bad.kind, a.shrink)
            again, short = one(least, a.build, a.keep, only=(bad.kind,))
            print(f"  shrunk from {len(plan['steps'])} to {len(least['steps'])} steps:")
            print("\n".join("    " + t for t in short.told))
            print(f"  gives: ({again.kind if again else 'nothing'}) {again}")
            print(f"  replay: gen.sh <commit> --replay '{json.dumps(least)}'")
            failures[-1]["plan"] = least
        elif not a.replay:
            print("\n".join("    " + t for t in hist.told[-12:]))
    stats += tally
    print(f"\npart {a.part}: {ran} histories in {time.time() - began:.0f} s, {len(failures)} failed {dict(kinds)}")
    if a.json:
        Path(a.json).write_text(json.dumps({"ran": ran, "failures": failures, "stats": stats}))
    else:
        print("\n".join(f"  {n:6} {k}" for k, n in sorted(stats.items())))
    if not a.keep:
        shutil.rmtree(TRIALS / f"run-{os.getpid()}", ignore_errors=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
