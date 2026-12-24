"""The judge's reference of who is old under `enforce = "new"` at schema 15, written from the contract alone (ADR-21.2,
RUL-214, RUL-215, RUL-draft-26e73e-4, AC-draft-26e73e-2 and -3): it imports nothing of tessr. It reads git objects and the
Ledger's files (`entries`, UGD-17) by itself. Each choice the contract left open is marked CHOICE."""
from __future__ import annotations

import hashlib
import re
import subprocess
import tomllib
from dataclasses import dataclass, field

CONFIG = ".tessera/registries.toml"
HEADING = re.compile(r"(#{1,6}) +(.*)$")
FREE_HEADING = 300


def git(repo, *args, check=True, data=None) -> bytes:
    p = subprocess.run(["git", "--no-replace-objects", *args], cwd=repo, capture_output=True, input=data)
    if check and p.returncode:
        raise RuntimeError(f"model: git {' '.join(args)}: {p.stderr.decode()}")
    return p.stdout if p.returncode == 0 else b""


# -- text -----------------------------------------------------------------------------------------------------------------

def lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def canon(data: bytes) -> bytes:
    """A document apart from line endings and what is blank at its end. CHOICE: "blank at its end" is every trailing
    whitespace byte, the spaces of its last line included; the generator never draws that last case."""
    return lf(data).rstrip()


def oid(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def forms(data: bytes) -> set[str]:
    """The blob ids of a document "whichever its line endings" (as it is, all LF, all CRLF)."""
    unix = lf(data)
    return {oid(data), oid(unix), oid(unix.replace(b"\n", b"\r\n"))}


def trimmed(lines: list[str]) -> list[str]:
    end = len(lines)
    while end and not lines[end - 1].strip():
        end -= 1
    return lines[:end]


def size(lines: list[str]) -> int:
    lines = trimmed(lines)
    return sum(len(x.encode()) for x in lines) + max(len(lines) - 1, 0)


@dataclass
class Doc:
    """One document or one row at a tree: its place, its bytes, the line it starts at, and the number it states."""
    place: str
    data: bytes
    line: int
    states: int | None
    table: bool = False

    @property
    def lines(self) -> list[str]:
        return lf(self.data).decode("utf-8", "replace").split("\n")


def heads(lines: list[str]) -> list[tuple[int, int, str]]:
    return [(n, len(m[1]), m[2].strip()) for n, line in enumerate(lines) if (m := HEADING.match(line))]


# -- a tree ---------------------------------------------------------------------------------------------------------------

@dataclass
class Placement:
    prefixes: tuple[str, ...]  # the declared one, and each former one, which reads as the declared one (ADR-1.2)
    kind: str
    path: str
    on: str = ""
    level: int = 2

    @property
    def id(self) -> str:
        return "(?:" + "|".join(map(re.escape, self.prefixes)) + ")"


def placement(config: dict, key: str, former: tuple[str, ...] = ()) -> Placement | None:
    r = config.get("registries", {}).get(key)
    if r is None:
        return None
    rows = r.get("rows", {})
    return Placement((r["prefix"], *(p for p in former if p != r["prefix"])), r["storage"]["kind"], r["storage"]["path"], rows.get("on", ""), rows.get("level", 2))


class Tree:
    """The files of a commit, of the index, or of the working tree (with an overlay)."""

    def __init__(self, repo, name: str, overlay: dict[str, str] | None = None):
        self.repo, self.name = str(repo), name
        self.overlay = {p: t.encode() for p, t in (overlay or {}).items()}
        self._cache: dict[str, bytes | None] = {}

    def read(self, path: str) -> bytes | None:
        if path in self.overlay:
            return self.overlay[path]
        if path not in self._cache:
            if self.name == "worktree":
                try:
                    self._cache[path] = open(f"{self.repo}/{path}", "rb").read()
                except OSError:
                    self._cache[path] = None
            else:
                spec = f":{path}" if self.name == "staged" else f"{self.name}:{path}"
                p = subprocess.run(["git", "cat-file", "blob", spec], cwd=self.repo, capture_output=True)
                self._cache[path] = p.stdout if p.returncode == 0 else None
        return self._cache[path]

    def folder(self, path: str) -> list[str]:
        if self.name == "worktree":
            import os
            found = [f"{path}/{n}" for n in os.listdir(f"{self.repo}/{path}")] if os.path.isdir(f"{self.repo}/{path}") else []
        elif self.name == "staged":
            found = git(self.repo, "ls-files", "-z", "--", path + "/").decode().split("\0")
        else:
            found = git(self.repo, "ls-tree", "-r", "-z", "--name-only", self.name, "--", path + "/").decode().split("\0")
        return sorted({f for f in found if f} | {p for p in self.overlay if p.startswith(path + "/")})

    def config(self) -> dict:
        return tomllib.loads((self.read(CONFIG) or b"").decode())

    def docs(self, where: Placement) -> list[Doc]:
        """Every document, or row, the storage holds, an Entry's or not, in path or row order."""
        if where.kind == "directory":
            out = []
            for path in self.folder(where.path):
                if path.endswith(".md"):
                    name = path[len(where.path) + 1:]
                    m = re.fullmatch(where.id + r"-(\d+)\.md", name)
                    out.append(Doc(name, self.read(path) or b"", 1, int(m[1]) if m else None))
            return out
        data = self.read(where.path)
        return rows(data, where) if data is not None else []


def rows(data: bytes, where: Placement) -> list[Doc]:
    lines = data.split(b"\n")
    out: list[Doc] = []
    if where.on == "table":
        for n, line in enumerate(lines):
            m = re.match(rb"\| *(" + where.id.encode() + rb"-(\S+)) *\|", line)
            if m:
                num = int(m[2]) if m[2].isdigit() else None
                out.append(Doc("#" + m[1].decode(), line.rstrip(b"\r"), n + 1, num, True))
        return out
    stops = [(n, len(m[1])) for n, line in enumerate(lines) if (m := re.match(rb"(#+) ", line))]
    for at, (n, level) in enumerate(stops):
        m = re.match(rb"#+ (" + where.id.encode() + rb"-(\S+))", lines[n])
        if level != where.level or not m:
            continue
        end = next((k for k, other in stops[at + 1:] if other <= level), len(lines))
        num = int(m[2]) if m[2].isdigit() else None
        out.append(Doc("#" + m[1].decode(), b"\n".join(lines[n:end]), n + 1, num))
    return out


# -- the baseline ---------------------------------------------------------------------------------------------------------

def batch(repo, specs: list[str]) -> list[bytes | None]:
    out, data, at = [], git(repo, "cat-file", "--batch", data=("\n".join(specs) + "\n").encode()), 0
    for _ in specs:
        end = data.index(b"\n", at)
        top, at = data[at:end].split(b" "), end + 1
        if top[-1] == b"missing":
            out.append(None)
            continue
        out.append(data[at:at + int(top[-1])])
        at += int(top[-1]) + 1
    return out


def baseline(repo, coordinate: str, key: str) -> str | None:
    """B: the first parent of the oldest commit of the unbroken first-parent run that declares `"new"`, or that commit
    itself when it also declares the Registry; None when the Desired state asks no shape under `"new"`."""
    commits = git(repo, "rev-list", "--first-parent", coordinate).decode().split()
    last = None
    for commit, data in zip(commits, batch(repo, [f"{c}:{CONFIG}" for c in commits])):
        found = tomllib.loads(data.decode()).get("registries", {}).get(key) if data else None
        if found is None or found.get("shape", {}).get("enforce") != "new":
            return last if found is None else (commit if last else None)
        last = commit
    return last


# -- the Ledger -----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Record:
    place: str
    blob: str


def records(repo, head: str) -> dict[int, list[Record]]:
    """Each number's records, the oldest first: commits by the length of the longest path from a root, then by id. A
    commit that holds no `entries` and no `registry` file is no Ledger commit and records nothing."""
    parents = {}
    for line in git(repo, "rev-list", "--parents", "--topo-order", "--reverse", head).decode().splitlines():
        commit, *of = line.split()
        parents[commit] = of
    depth: dict[str, int] = {}
    for commit, of in parents.items():
        depth[commit] = 1 + max((depth[p] for p in of), default=0)
    out: dict[int, list[Record]] = {}
    order = sorted(parents, key=lambda c: (depth[c], c))
    read = batch(repo, [f"{c}:{f}" for c in order for f in ("registry", "entries")])
    for at in range(len(order)):
        if read[2 * at] is None:
            continue
        for line in (read[2 * at + 1] or b"").decode().splitlines():
            n, _state, place, blob = line.split("\t")[:4]
            record = Record(place, blob)
            if blob and record not in out.setdefault(int(n), []):
                out[int(n)].append(record)
    return out


# -- who is old -----------------------------------------------------------------------------------------------------------

@dataclass
class Found:
    doc: Doc
    why: str  # "number", "text" or "place"
    record: int = 0


def by_records(docs: list[Doc], known: list[Record], recorded_prefix=None) -> Found | None:
    for at, record in enumerate(known):
        same = [d for d in docs if record.blob in forms(d.data if not d.place.startswith("#") else row_blob(d))]
        if same:
            return Found(next((d for d in same if d.place == record.place), same[0]), "text", at)
        here = next((d for d in docs if d.place == record.place), None)
        if here is not None:
            return Found(here, "place", at)
    return None


def row_blob(d: Doc) -> bytes:
    """A row's recorded bytes leave out its last line break."""
    return d.data[:-1] if d.data.endswith(b"\n") else d.data


def find_old(docs: list[Doc], number: int | None, known: list[Record]) -> Found | None:
    """The one document an Entry has in B's tree. A draft's number is the one its name states, if any, and its one record
    is the one its grant would write: its text and its place now."""
    if number is not None:
        stating = [d for d in docs if d.states == number]
        if len(stating) == 1:
            return Found(stating[0], "number")
    return by_records(docs, known)


# -- the shape ------------------------------------------------------------------------------------------------------------

@dataclass
class Shape:
    max_bytes: int | None = None
    max_lines: int | None = None
    max_sections: int | None = None
    section_max_bytes: int | None = None
    fields: tuple[str, ...] = ()
    required: tuple[str, ...] = ()
    capped: dict[str, int] = field(default_factory=dict)

    @staticmethod
    def read(declared: dict) -> "Shape":
        sections = declared.get("sections", [])
        return Shape(declared.get("max_bytes"), declared.get("max_lines"), declared.get("max_sections"),
                     declared.get("section_max_bytes"),
                     tuple(f["name"] for f in declared.get("fields", []) if f.get("required", True)),
                     tuple(s["title"] for s in sections if s.get("required", True)),
                     {s["title"]: s["max_bytes"] for s in sections if "max_bytes" in s})


def children(lines):
    """The direct child headings of the root: (line, title, bytes of its whole range)."""
    found = heads(lines)
    if not found:
        return []
    out, root, stack = [], found[0][1], []
    for at, (n, level, title) in enumerate(found[1:], 1):
        while stack and stack[-1] >= level:
            stack.pop()
        if not stack and level > root:
            end = next((k for k, other, _ in found[at + 1:] if other <= level), len(lines))
            out.append((n, title, size(lines[n:end])))
        stack.append(level)
    return out


def own_texts(lines):
    """(line, heading or "", the lines under it, bytes) of each heading's own text and of an opening text."""
    found = [n for n, _, _ in heads(lines)]
    titled = bool(found) and lines[found[0]].startswith("# ")
    starts = found if titled or (found and found[0] == 0) else [-1, *found]
    out = []
    for at, n in enumerate(starts):
        end = starts[at + 1] if at + 1 < len(starts) else len(lines)
        held = trimmed(lines[max(n, 0):end])
        if held:
            out.append((max(n, 0), "" if n < 0 else held[0], tuple(held if n < 0 else held[1:]), size(held)))
    return out


def findings(doc: Doc, shape: Shape, was: Doc | None) -> list[tuple[str, int, int | None]]:
    """(code, line, the room named when it is over the cap) of one Entry's document: judged by the caps alone against
    `was`, its document in B's tree, or by the whole shape when None."""
    at = lambda n: doc.line + n
    lines = doc.lines
    old = was.lines if was is not None else None
    if doc.table:
        room = max(shape.max_bytes, size(old) if old else 0)
        return [("E-SHAPE-BYTES", doc.line, room if room > shape.max_bytes else None)] if size(lines) > room else []
    out = []
    found = heads(lines)
    root = found[0][0] if found else 0
    body = lines[root:]
    was_body = old[(heads(old)[0][0] if heads(old) else 0):] if old is not None else None

    def cap(code, limit, now, before, line):
        if limit is None:
            return
        room = max(limit, before if before is not None else 0)
        if now > room:
            out.append((code, at(line), room if room > limit else None))
    cap("E-SHAPE-BYTES", shape.max_bytes, size(body), size(was_body) if old is not None else None, root)
    cap("E-SHAPE-LINES", shape.max_lines, len(trimmed(body)), len(trimmed(was_body)) if old is not None else None, root)
    kids, was_kids = children(lines), children(old) if old is not None else []
    cap("E-SHAPE-SECTIONS", shape.max_sections, len(kids), len(was_kids) if old is not None else None, root)
    for title, limit in shape.capped.items():
        before = [b for _, t, b in was_kids if t == title]
        for k, (n, _, now) in enumerate(x for x in kids if x[1] == title):
            cap("E-SHAPE-BYTES", limit, now, before[k] if k < len(before) else None, n)
    if shape.section_max_bytes is not None:
        over = [t for t in own_texts(lines) if t[3] > shape.section_max_bytes]
        left = own_texts(old) if old is not None else []
        for same in (True, False):
            rest = []
            for text in over:
                twin = next((w for w in left if w[2] == text[2] and (w[1] == text[1] if same
                             else len(text[1].encode()) <= FREE_HEADING)), None)
                left.remove(twin) if twin else rest.append(text)
            over = rest
        out += [("E-SHAPE-BYTES", at(n), None) for n, _, _, _ in over]
    if was is None:
        text = "\n".join(lines)
        out += [("E-SHAPE-FIELD", at(root), None) for name in shape.fields if f"**{name}:**" not in text]
        out += [("E-SHAPE-SECTION", at(root), None) for t in shape.required if t not in [k[1] for k in kids]]
    return out


@dataclass
class Verdict:
    place: str
    line: int
    number: int | None
    who: str
    doc: Doc
    unchanged: bool
    found: Found | None
    expected: list[tuple[str, int, int | None]]


class Judge:
    """The reference for one Registry, at one Desired state and one Ledger head, as one clone holds them."""

    def __init__(self, repo, key: str, coordinate: str, ledger: str | None, base: str | None = None):
        self.repo, self.key = repo, key
        self.base = base or baseline(repo, coordinate, key)
        desired = tomllib.loads(git(repo, "cat-file", "blob", f"{coordinate}:{CONFIG}").decode())
        declared = desired["registries"][key].get("shape")
        self.shape = Shape.read(declared) if declared and declared.get("enforce") == "new" else None
        self.records = records(repo, ledger) if ledger and self.shape else {}
        self.old: list[Doc] = []
        if self.shape:
            former = (batch(repo, [f"{ledger}:prefixes"])[0] or b"").decode().split() if ledger else ()
            tree = Tree(repo, self.base)
            self.old = tree.docs(placement(tree.config(), key, tuple(former)))
        self.texts = {canon(d.data) for d in self.old}
        # CHOICE (judge 3): a document its configuration at B left out is compared with as a text, and is no Entry's document. The
        # build reads it as one under "all"; under "named" with the exclude it does not.
        said = tree.config()["registries"][key]["storage"] if self.shape else {}
        if said.get("candidates") == "named" and said.get("exclude"):
            self.old = [d for d in self.old if not d.place.startswith("archive/")]

    def judge(self, doc: Doc, number: int | None, who: str, draft: bool, place: str) -> Verdict:
        known = [Record(doc.place, oid(row_blob(doc) if doc.place.startswith("#") else doc.data))] if draft \
            else self.records.get(number, [])
        found = find_old(self.old, number, known)
        same = canon(doc.data) in self.texts
        expected = [] if same else findings(doc, self.shape, found.doc if found else None)
        return Verdict(place, doc.line, number, who, doc, same, found, expected)
