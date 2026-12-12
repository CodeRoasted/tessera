"""The public half's cut of a repository (ADR-33.2.10, AC-422): the tree of one of its commits, less what the cut
declaration `private/cut.toml` at that commit declares private, written to a new directory.

    python3 tools/cut.py <commit> <out>

The declaration, read from the commit itself, names:

- `scope`: the public half's `project.scope`, which the cut's configuration declares;
- `paths`: the paths the cut leaves out, each a file or a directory ending in `/`;
- `registries`: the keys of the registries the public half does not declare, whose tables the cut's configuration
  drops, with each `citations.exclude` pattern and `[global] files` entry under a path it leaves out, and each of
  their keys from the `cites` and `cited_from` lists of the other registries' shapes;
- `tables`: the other top-level configuration tables the cut drops, `identity` and `scopes` among them;
- `entries`: the addresses of the entries the cut leaves out, each resolved at the commit by `tessr resolve`, a whole
  entry file removed with its file, a row removed with its bytes and the blank line that followed it;
- `rows`: a table of registry keys, each with the numbers of its entries the cut leaves out, removed as an entry is:
  the form for a registry whose entries a file outside it may not cite (a cite-from policy);
- `names`: the declared names whose rows the cut leaves out, each found by `tessr brief` and removed as an entry is;
- `fields`: a table of registry keys, each a File registry of heading rows, with the names of the fields of its shape
  the cut leaves out of every row it keeps: the field's line and its value, as tessr's shape judge reads them, with
  the blank line that followed, and the field's table in the cut's configuration;
- `guide`: the public half's User guide, kept at `source` in the commit: its chapters (`NNN-title.md`), its depth's
  in `depth/`, and `COVERAGE.md`, where each section of the guide the commit holds went in the new one. The cut puts
  them in place of that guide: the chapters at `path`, the storage of the registry `registry` there, and the depth's
  at `depth.path`, a registry of its own declared after it, its shape the guide's under `depth.key`, with `depth`'s
  prefix and title, the title its name. Then every link of the old guide's chapters (`<old storage>/NNN-title.md`,
  its anchor or a `, section N` after it), in every file of the cut, and every address `UG-n[.s]` outside the new
  guide and the paths the citation exclusions match, is written as the new guide's home of that section: the first
  section of the new guide or its depth its row of `COVERAGE.md` names, cut back to a section that chapter holds; a
  row naming none takes its chapter opening's home, one that sends its content to `tessr explain <CODE>` the depth's
  chapter of errors (UGD-20). A path under the old storage that names no chapter of it, a fixture's, is kept as
  written and listed;
- `repository`: `from` and `to`, two `<owner>/<name>`: the private repository the commit names and the public one,
  written in its place wherever a file of the cut names the repository by its path (a URL, an Action's `uses:`);
- `replace`: an array of tables, each a `path`, an `old` text found exactly once in that file and the `new` text the
  cut writes in its place.

The files `tessr setup agents` manages that the commit holds (the instruction block, `llms.txt`, the skills, the
plugin) are written again from the cut's configuration, as that command writes them, so no registry the cut drops is
listed there.

With no declaration at the commit, nothing is private: the cut is the commit's tree, its configuration unchanged.

The cut refuses (exit 1, each finding on its own line of standard error, `<out>` left as written for inspection)
when any file of the cut holds a token of a dropped registry's prefix, with or without a scope, code spans included;
when any file of the cut cites an entry the cut left out, by tessr's own citation rules; when any line of a file of
the cut opens with the label of a field the cut leaves out; when a link or an address of the old guide finds no home
in `COVERAGE.md`; and when the rewritten configuration does not read as the
original one less what the declaration drops, plus its scope, or does not pass tessr's own validation of a
configuration (the remotes of the repository it runs in standing for the cut's). Exit 0 prints one JSON object: the
commit, the paths and entries left out, the rows each field left, the guide's links and addresses rewritten, by file,
and the configuration's changes, the replacements among them. Exit 2: the commit, the declaration or `<out>` cannot be
used (`<out>` must not exist), or a declared replacement's text is not found once. It reads the commit through git and
the entries through the tessr of the `src/` beside this script, run in the repository it is started in, whose engine it
may start."""

from __future__ import annotations

import fnmatch
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from tessr.citations.citations import scan_bytes, token_pattern
from tessr.config.config import FormatContext, state_from, validate_documents
from tessr.documents.anchors import heading_anchors
from tessr.documents.forms import outline
from tessr.documents.rows import read_rows
from tessr.documents.shapes import fields_of
from tessr.foundation.gitio import Git
from tessr.registries import agents

DECLARATION = "private/cut.toml"
CONFIGURATION = ".tessera/registries.toml"
HEADER = re.compile(r"^\s*\[\[?\s*([^\]]+?)\s*\]\]?\s*(?:#.*)?$")
LISTS = ("paths", "registries", "tables", "entries", "names")
TABLES = ("rows", "fields")
KEYS = ("scope", *LISTS, *TABLES, "guide", "repository", "replace")
REPOSITORY_KEYS = ("from", "to")
GUIDE_KEYS = ("registry", "source", "path", "depth")
DEPTH_KEYS = ("key", "prefix", "title", "path")
REPLACE_KEYS = ("path", "old", "new")
FIELDS = "shape.fields"
"""The array of tables, under a registry's table, that declares the fields of its shape."""
NAMING = ("cites", "cited_from")
"""The keys of a registry's shape that name other registries by key: a dropped registry leaves each list."""


class Refused(Exception):
    """The cut cannot be made: exit 2."""


def git(*args: str, data: bool = False) -> bytes | str:
    proc = subprocess.run(["git", *args], capture_output=True)
    if proc.returncode != 0:
        raise Refused(f"git {' '.join(args)}: {proc.stderr.decode('utf-8', 'replace').strip()}")
    return proc.stdout if data else proc.stdout.decode("utf-8")


def tessr_json(*argv: str) -> dict:
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    proc = subprocess.run([sys.executable, "-m", "tessr", *argv, "--json"], capture_output=True, env=env,
                          encoding="utf-8")
    try:
        answer = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise Refused(f"tessr {' '.join(argv)}: exit {proc.returncode}: {proc.stderr.strip()}") from None
    if proc.returncode != 0 or "error" in answer:
        raise Refused(f"tessr {' '.join(argv)}: {answer.get('error', {}).get('message', proc.stderr.strip())}")
    return answer


def declaration(commit: str) -> dict:
    """The cut declaration at `commit`, every key present; an absent file declares nothing private."""
    listed = git("ls-tree", "--name-only", commit, "--", DECLARATION).strip()
    declared = tomllib.loads(git("show", f"{commit}:{DECLARATION}")) if listed else {}
    unknown = sorted(set(declared) - set(KEYS))
    if unknown:
        raise Refused(f"{DECLARATION}: unknown keys {unknown}; expected {list(KEYS)}")
    guide = dict(declared.get("guide", {}))
    if guide and (sorted(guide) != sorted(GUIDE_KEYS) or sorted(guide["depth"]) != sorted(DEPTH_KEYS)):
        raise Refused(f"{DECLARATION}: guide: {sorted(guide)}; expected the keys {list(GUIDE_KEYS)}, its depth "
                      f"the keys {list(DEPTH_KEYS)}")
    repository = dict(declared.get("repository", {}))
    if repository and sorted(repository) != sorted(REPOSITORY_KEYS):
        raise Refused(f"{DECLARATION}: repository: {sorted(repository)}; expected the keys {list(REPOSITORY_KEYS)}")
    replace = [dict(item) for item in declared.get("replace", [])]
    if any(sorted(item) != sorted(REPLACE_KEYS) for item in replace):
        raise Refused(f"{DECLARATION}: replace: expected each item to hold the keys {list(REPLACE_KEYS)} alone")
    return {"scope": declared.get("scope"), **{key: list(declared.get(key, [])) for key in LISTS},
            **{key: {name: list(values) for name, values in declared.get(key, {}).items()} for key in TABLES},
            "guide": guide, "repository": repository, "replace": replace}


def under(path: str, paths: list[str]) -> bool:
    """Whether a repository path or a glob pattern lies under one of `paths` (a directory ends with `/`)."""
    return any(path == left or (left.endswith("/") and path.startswith(left)) for left in paths)


def extract(commit: str, out: Path) -> None:
    archive = git("archive", "--format=tar", commit, data=True)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(out, filter="data")


def located(commit: str, declared: dict, registries: dict) -> dict[str, tuple[str, int, int]]:
    """Each declared entry, row and name, as its address, file and byte range at `commit`."""
    found = {}
    for key, numbers in sorted(declared["rows"].items()):
        if key not in registries:
            raise Refused(f"{DECLARATION}: rows of {key}, which the configuration does not declare")
        declared["entries"] += [f"{registries[key]['prefix']}-{number}" for number in numbers]
    for name in declared["names"]:
        node = tessr_json("brief", name, "--tree", commit)["node"]
        declared["entries"].append(node["address"])
    for address in declared["entries"]:
        answer = tessr_json("resolve", address, "--tree", commit)
        found[address] = (answer["path"], *answer["bytes"])
    return found


def cut_rows(out: Path, rows: dict[str, tuple[str, int, int]]) -> list[str]:
    """Remove each row from its file, last first so earlier ranges hold; a range spanning its whole file removes the
    file. Returns the files removed."""
    removed = []
    by_file: dict[str, list[tuple[int, int]]] = {}
    for path, start, end in rows.values():
        by_file.setdefault(path, []).append((start, end))
    for path, ranges in sorted(by_file.items()):
        target = out / path
        data = target.read_bytes()
        if ranges == [(0, len(data))]:
            target.unlink()
            removed.append(path)
            continue
        for start, end in sorted(ranges, reverse=True):
            if start > 0 and data[max(0, start - 2):start] == b"\n\n" and data[end:end + 1] == b"\n":
                end += 1
            data = data[:start] + data[end:]
        target.write_bytes(data)
    return removed


def strip_fields(out: Path, original_text: str, declared: dict) -> dict[str, dict[str, int]]:
    """Remove each declared field from every row the cut kept of its registry: the field's line and its value, read
    by tessr's own reader of a shape's fields, and the blank line that followed. Returns the rows each field left, by
    registry and field."""
    if not declared["fields"]:
        return {}
    documents, problems = validated(original_text)
    if problems:
        raise Refused(f"{CONFIGURATION}: " + "; ".join(problems))
    registries = state_from(documents, None, original_text.encode("utf-8")).registries
    counts: dict[str, dict[str, int]] = {}
    for key, names in sorted(declared["fields"].items()):
        registry = registries.get(key)
        declared_fields = [rule.name for rule in registry.shape.fields] if registry and registry.shape else []
        if (registry is None or registry.kind != "file" or registry.rows is None or registry.rows.on != "heading"
                or not names or set(names) - set(declared_fields)):
            raise Refused(f"{DECLARATION}: fields of {key}: {names}; expected fields the shape of a file registry of "
                          f"heading rows declares, found {declared_fields}")
        target = out / registry.path
        data = target.read_bytes()
        table = read_rows(data, registry.rows, registry.prefix, list(registry.peers), registry.slugs, registry.former)
        counts[key] = dict.fromkeys(names, 0)
        spans = []
        for row in table.rows:
            body = data[row.start:row.end]
            starts = [0] + [at + 1 for at, byte in enumerate(body) if byte == 0x0A]
            for field in fields_of(outline(body, None, row=True), declared_fields):
                if field.name in names:
                    end = starts[field.last] if field.last < len(starts) else len(body)
                    spans.append((row.start + starts[field.line - 1], row.start + end))
                    counts[key][field.name] += 1
        for start, end in sorted(spans, reverse=True):
            if data[max(0, start - 2):start] == b"\n\n" and data[end:end + 1] == b"\n":
                end += 1
            data = data[:start] + data[end:]
        target.write_bytes(data)
    return counts


# -- the public guide ------------------------------------------------------------------------------------------------

CHAPTER = re.compile(r"^[0-9]{3}-[^/]+\.md$")
NUMBERED = re.compile(r"^#{2,6}[ \t]+([0-9]+(?:\.[0-9]+)*)\.[ \t]")
COVERAGE = "COVERAGE.md"
"""The table, in the guide's source, of where each section of the guide the commit holds went in the new one."""
COVERAGE_CHAPTER = re.compile(r"^## UG-([0-9]+) ")
COVERAGE_ROW = re.compile(r"^\| ([0-9]+(?:\.[0-9]+)*)\. [^|]*\| (.*) \|$")
COVERAGE_TOKEN = re.compile(r"\b(UGD?)-([0-9]+)(?:\.([0-9]+(?:\.[0-9]+)*))?")
TO_ERRORS = ("explain <CODE>", "Errors")
"""A coverage cell that sends a section's content to `tessr explain <CODE>`, naming no section: its home is the depth
guide's
chapter of errors by code, number `ERRORS_CHAPTER`."""
ERRORS_CHAPTER = 20
SECTION_SUFFIX = r"(?:,? section ([0-9]+(?:\.[0-9]+)*))?"


def chapters(directory: Path) -> dict[int, Path]:
    """The chapters of a guide directory by number: its files named `NNN-title.md`."""
    return {int(path.name[:3]): path for path in sorted(directory.iterdir()) if CHAPTER.match(path.name)}


def sections(path: Path) -> dict[str, str]:
    """A chapter's numbered sections, each number with its heading's anchor by tessr's own reading of the file; ''
    stands for the chapter itself."""
    data = path.read_bytes()
    lines = data.decode("utf-8").split("\n")
    found = {"": ""}
    for line, anchor in heading_anchors(data):
        number = NUMBERED.match(lines[line - 1])
        if number:
            found.setdefault(number[1], anchor)
    return found


def coverage(path: Path) -> dict[tuple[int, str], str]:
    """COVERAGE.md's cells by old chapter and section number, '' for a chapter's opening (its row 0)."""
    rows, chapter = {}, None
    for line in path.read_text("utf-8").split("\n"):
        head = COVERAGE_CHAPTER.match(line)
        if head:
            chapter = int(head[1])
            continue
        row = COVERAGE_ROW.match(line) if chapter else None
        if row:
            rows[(chapter, "" if row[1] == "0" else row[1])] = row[2]
    return rows


class Guide:
    """Where each section of the guide the commit holds went in the new guide and its depth, read from COVERAGE.md:
    the first section of the new guide its cell names, cut back to a section that chapter holds; a cell naming none
    takes its chapter opening's home, and a cell that sends its content to `tessr explain <CODE>` the depth's chapter of
    errors."""

    def __init__(self, old: Path, new: Path, depth: Path, prefixes: tuple[str, str], paths: tuple[str, str]):
        self.new, self.depth = chapters(new), chapters(depth)
        self.prefixes, self.paths = prefixes, paths
        self.anchors = {(kind, number): sections(path) for kind, files in (("guide", self.new), ("depth", self.depth))
                        for number, path in files.items()}
        rows = coverage(new / COVERAGE)
        self.homes: dict[str, tuple[str, int, str]] = {}
        self.files: dict[str, tuple[int, dict[str, str]]] = {}
        for number, path in chapters(old).items():
            opening = self.home(rows.get((number, "")))
            if opening is None:
                raise Refused(f"{COVERAGE}: UG-{number}: its opening names no chapter of the new guide")
            old_sections = sections(path)
            self.files[path.name] = (number, old_sections)
            for section in old_sections:
                cell, probe = rows.get((number, section)), section
                while cell is None and probe:
                    probe = probe.rpartition(".")[0]
                    cell = rows.get((number, probe))
                if section and cell and any(mark in cell for mark in TO_ERRORS) and not COVERAGE_TOKEN.search(cell):
                    self.homes[f"{number}.{section}"] = ("depth", ERRORS_CHAPTER, "")
                else:
                    self.homes[f"{number}.{section}" if section else str(number)] = (
                        (self.home(cell) or opening) if section else opening)

    def home(self, cell: str | None) -> tuple[str, int, str] | None:
        for match in COVERAGE_TOKEN.finditer(cell or ""):
            kind = "depth" if match[1] == "UGD" else "guide"
            number = int(match[2])
            if (kind, number) not in self.anchors:
                continue
            section, anchors = match[3] or "", self.anchors[(kind, number)]
            while section and section not in anchors:
                section = section.rpartition(".")[0]
            return kind, number, section
        return None

    def address(self, home: tuple[str, int, str]) -> str:
        kind, number, section = home
        return f"{self.prefixes[kind == 'depth']}-{number}" + (f".{section}" if section else "")

    def link(self, home: tuple[str, int, str], whole: bool = False) -> str:
        """The path of `home`'s chapter, with its section's anchor unless the link names a `whole` chapter."""
        kind, number, section = home
        files = self.depth if kind == "depth" else self.new
        anchor = "" if whole else self.anchors[(kind, number)][section]
        return f"{self.paths[kind == 'depth']}/{files[number].name}" + (f"#{anchor}" if anchor else "")

    def section_of(self, name: str, anchor: str | None, number: str | None) -> tuple[str, int, str] | None:
        """The home of the old chapter file `name` at `anchor`, or at section `number`; None when it holds neither."""
        if name not in self.files:
            return None
        chapter, old_sections = self.files[name]
        if number is not None:
            return self.homes.get(f"{chapter}.{number}")
        if not anchor or anchor.startswith(f"ug-{chapter}--"):
            return self.homes[str(chapter)]
        section = next((key for key, value in old_sections.items() if value == anchor), None)
        return None if section is None else self.homes[f"{chapter}.{section}" if section else str(chapter)]

    def token(self, address: str) -> str | None:
        """The new guide's address of the old address `UG-n` or `UG-n.s`, cut back to the deepest section mapped."""
        key = address.split("-", 1)[1]
        while key not in self.homes and "." in key:
            key = key.rpartition(".")[0]
        return self.address(self.homes[key]) if key in self.homes else None


def place_guide(out: Path, declared: dict, original: dict) -> Guide | None:
    """Put the declared guide in place of the one the commit holds: the old storage directory removed, the chapters of
    the source written to the guide's new path and those of its `depth/` to the depth's; returns the map from the old
    guide to the new, read before the old one is removed."""
    guide = declared["guide"]
    if not guide:
        return None
    registries = original.get("registries", {})
    if guide["registry"] not in registries:
        raise Refused(f"{DECLARATION}: guide: {guide['registry']}, which the configuration does not declare")
    table = registries[guide["registry"]]
    old, source = out / table["storage"]["path"], out / guide["source"]
    if not chapters(old) or not chapters(source) or not chapters(source / "depth") or not (source / COVERAGE).is_file():
        raise Refused(f"{DECLARATION}: guide: expected chapters at {table['storage']['path']}, and chapters, depth/ "
                      f"and {COVERAGE} at {guide['source']}")
    mapping = Guide(old, source, source / "depth", (table["prefix"], guide["depth"]["prefix"]),
                    (guide["path"], guide["depth"]["path"]))
    for child in sorted(old.rglob("*"), reverse=True):
        child.rmdir() if child.is_dir() else child.unlink()
    old.rmdir()
    for directory, target in ((source, guide["path"]), (source / "depth", guide["depth"]["path"])):
        (out / target).mkdir(parents=True, exist_ok=True)
        for path in chapters(directory).values():
            (out / target / path.name).write_bytes(path.read_bytes())
    return mapping


def retarget(out: Path, mapping: Guide, old_path: str, skipped: list[str]) -> tuple[dict, list[str]]:
    """Every link of the old guide's chapters, `<old path>/NNN-title.md`, its anchor or a `, section N` after it, in
    every file of the cut, and every address `UG-n[.s]` in each but the new guide's and those `skipped` matches (glob
    patterns), the new guide's addresses being its own,
    written as the new guide's home of that section; returns the counts, by kind and by file, with the links under the
    old path to a file that is no chapter of it (a fixture's path, kept as written), and what found no home."""
    link = re.compile(r"(?<![A-Za-z0-9_.-])((?:\.\./)*)" + re.escape(old_path) + r"/([0-9]{3}-[^)#\s`\"'\]]+\.md)"
                      r"(?:#([^)\s`\"'\]]*))?" + SECTION_SUFFIX)
    token = re.compile(rf"(?<![A-Za-z0-9_-])(?<!::){re.escape(mapping.prefixes[0])}-[0-9]+(?:\.[0-9]+)*(?![0-9])")
    counts = {"links": 0, "addresses": 0, "files": {}, "foreign": []}
    unmapped: list[str] = []
    for path in sorted(p for p in out.rglob("*") if p.is_file()):
        rel = path.relative_to(out).as_posix()
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        found = {"links": 0, "addresses": 0}

        def relink(match: re.Match) -> str:
            if match[2] not in mapping.files:
                counts["foreign"].append(f"{rel}: {match[0]}")
                return match[0]
            home = mapping.section_of(match[2], match[3], match[4])
            if home is None:
                unmapped.append(f"{rel}: {match[0]} names no section of the old guide COVERAGE.md maps")
                return match[0]
            found["links"] += 1
            return match[1] + mapping.link(home, whole=not match[3] and match[4] is None)

        def readdress(match: re.Match) -> str:
            new = mapping.token(match[0])
            if new is None:
                unmapped.append(f"{rel}: {match[0]} names no section of the old guide COVERAGE.md maps")
                return match[0]
            found["addresses"] += 1
            return new

        new = link.sub(relink, text)
        if not any(fnmatch.fnmatchcase(rel, pattern) for pattern in skipped) and not under(
                rel, [f"{directory}/" for directory in mapping.paths]):
            new = token.sub(readdress, new)
        if new != text:
            path.write_bytes(new.encode("utf-8"))
            counts["files"][rel] = found["links"] + found["addresses"]
        counts["links"] += found["links"]
        counts["addresses"] += found["addresses"]
    return counts, unmapped


def renamed(out: Path, repository: dict) -> dict[str, int]:
    """Every `<owner>/<name>` of the declared `from` repository, written as the `to` one, in every file of the cut: a
    URL's path, a `uses:` line's, a clone's; never after a `:`, where an SSH remote names it (a scope's example derives
    its name from it), nor inside a longer name. Returns the count by file."""
    if not repository:
        return {}
    name = re.compile(rf"(?<![A-Za-z0-9_.:/-]){re.escape(repository['from'])}(?![A-Za-z0-9_-])|"
                      rf"(?<=github\.com/){re.escape(repository['from'])}(?![A-Za-z0-9_-])")
    counts = {}
    for path in sorted(p for p in out.rglob("*") if p.is_file()):
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        new, count = name.subn(repository["to"], text)
        if count:
            path.write_bytes(new.encode("utf-8"))
            counts[path.relative_to(out).as_posix()] = count
    return counts


def replaced(out: Path, items: list[dict]) -> list[str]:
    """Each declared replacement made: its `old` text, found exactly once in its file, written as its `new`; returns
    the files it changed, and refuses when a text is not found once."""
    changed = []
    for item in items:
        target = out / item["path"]
        text = target.read_text("utf-8") if target.is_file() else ""
        if text.count(item["old"]) != 1:
            raise Refused(f"{DECLARATION}: replace in {item['path']}: its old text is found {text.count(item['old'])} "
                          "times; expected once")
        target.write_text(text.replace(item["old"], item["new"]), "utf-8")
        changed.append(item["path"])
    return changed


def remove_paths(out: Path, paths: list[str]) -> list[str]:
    removed = []
    for path in paths:
        target = out / path.rstrip("/")
        if target.is_dir():
            for child in sorted(target.rglob("*"), reverse=True):
                child.rmdir() if child.is_dir() else child.unlink()
            target.rmdir()
            removed.append(path)
        elif target.exists():
            target.unlink()
            removed.append(path)
    return removed


def strings(values: list[str]) -> str:
    return "[" + ", ".join(json.dumps(value) for value in values) + "]"


def rewrite(text: str, declared: dict) -> tuple[str, dict]:
    """The configuration less the dropped tables, the dropped paths' patterns and files, with the declared scope."""
    dropped = [f"registries.{key}" for key in declared["registries"]] + declared["tables"]
    lines, out, table = text.split("\n"), [], ""
    changes = {"tables": [], "exclude": [], "files": [], "named": [], "fields": [], "scope": None}
    fields = {f"registries.{key}.{FIELDS}": names for key, names in declared["fields"].items()}
    skipping = False
    for at, line in enumerate(lines):
        header = HEADER.match(line)
        if header:
            table = header[1]
            skipping = any(table == name or table.startswith(name + ".") for name in dropped)
            if skipping and table in dropped:
                changes["tables"].append(table)
            if not skipping and table in fields:
                block = lines[at + 1:next((end for end in range(at + 1, len(lines)) if HEADER.match(lines[end])),
                                          len(lines))]
                name = tomllib.loads("\n".join(block)).get("name")
                skipping = name in fields[table]
                if skipping:
                    changes["fields"].append(f"{table}: {name}")
        if skipping:
            continue
        key = line.split("=", 1)[0].strip() if "=" in line and not header else ""
        if table == "citations" and key == "exclude":
            patterns = tomllib.loads(line)["exclude"]
            changes["exclude"] = [pattern for pattern in patterns if under(pattern, declared["paths"])]
            line = f"exclude = {strings([p for p in patterns if p not in changes['exclude']])}"
        elif table == "global" and key == "files":
            files = tomllib.loads(line)["files"]
            changes["files"] = [path for path in files if under(path, declared["paths"])]
            line = f"files = {strings([path for path in files if path not in changes['files']])}"
        elif table.startswith("registries.") and key in NAMING:
            names = tomllib.loads(line)[key]
            if any(name in declared["registries"] for name in names):
                changes["named"].append(f"{table}.{key}")
                line = f"{key} = {strings([name for name in names if name not in declared['registries']])}"
        elif table == "project" and key == "scope" and declared["scope"]:
            continue
        out.append(line)
        if header and table == "project" and declared["scope"]:
            out.append(f"scope = {json.dumps(declared['scope'])}")
            changes["scope"] = declared["scope"]
    return "\n".join(out), changes


def rewrite_guide(text: str, declared: dict) -> tuple[str, list[str]]:
    """The configuration with the declared guide's storage at its new path and, after its tables, those of its depth:
    the guide's own, under the depth's key, with the depth's prefix, title, name and path."""
    guide = declared["guide"]
    if not guide:
        return text, []
    name, depth = f"registries.{guide['registry']}", guide["depth"]
    lines, table, block = text.split("\n"), "", []
    for at, line in enumerate(lines):
        header = HEADER.match(line)
        if header:
            table = header[1]
        if table == name or table.startswith(name + "."):
            block.append(at)
    if not block or block != list(range(block[0], block[-1] + 1)):
        raise Refused(f"{CONFIGURATION}: the tables of {name} are not one run of lines")
    own, copy, table = [], [], ""
    for line in lines[block[0]:block[-1] + 1]:
        header = HEADER.match(line)
        if header:
            table = header[1]
        key = line.split("=", 1)[0].strip() if "=" in line and not header else ""
        kept = line
        if table == f"{name}.storage" and key == "path":
            line, kept = f"path = {json.dumps(guide['path'])}", f"path = {json.dumps(depth['path'])}"
        elif table == name and key in ("prefix", "title"):
            kept = f"{key} = {json.dumps(depth[key])}"
        elif table == name and key == "names":
            kept = f"names = {strings([depth['title']])}"
        own.append(line)
        copy.append(kept.replace(f"[{name}", f"[registries.{depth['key']}", 1) if header else kept)
    while copy and copy[-1] == "":
        copy.pop()
    rewritten = lines[:block[0]] + own + ([""] if own[-1] != "" else []) + copy + [""] + lines[block[-1] + 1:]
    return "\n".join(rewritten), [f"{name}.storage.path: {guide['path']}", f"registries.{depth['key']}"]


def expected(original: dict, declared: dict, changes: dict) -> dict:
    """The original configuration as data, less what the declaration drops: what the rewrite must read as."""
    config = json.loads(json.dumps(original))
    for key in declared["registries"]:
        config.get("registries", {}).pop(key, None)
    for table in declared["tables"]:
        config.pop(table, None)
    if "exclude" in config.get("citations", {}):
        config["citations"]["exclude"] = [p for p in config["citations"]["exclude"] if p not in changes["exclude"]]
    if "files" in config.get("global", {}):
        config["global"]["files"] = [p for p in config["global"]["files"] if p not in changes["files"]]
    if declared["scope"]:
        config.setdefault("project", {})["scope"] = declared["scope"]
    for key, names in declared["fields"].items():
        shape = config.get("registries", {}).get(key, {}).get("shape", {})
        if "fields" in shape:
            shape["fields"] = [field for field in shape["fields"] if field.get("name") not in names]
    if declared["guide"]:
        guide, depth = declared["guide"], declared["guide"]["depth"]
        registries = config["registries"]
        registries[guide["registry"]]["storage"]["path"] = guide["path"]
        copy = json.loads(json.dumps(registries[guide["registry"]]))
        copy.update(prefix=depth["prefix"], title=depth["title"], names=[depth["title"]])
        copy["storage"]["path"] = depth["path"]
        registries[depth["key"]] = copy
    _unname(config.get("registries", {}), declared["registries"])
    return config


def _unname(node, dropped: list[str]) -> None:
    """Every `NAMING` list under `node` less the dropped registries' keys."""
    if isinstance(node, list):
        for item in node:
            _unname(item, dropped)
    elif isinstance(node, dict):
        for key, value in node.items():
            if key in NAMING and isinstance(value, list):
                node[key] = [name for name in value if name not in dropped]
            else:
                _unname(value, dropped)


def validated(text: str) -> tuple[dict, list[str]]:
    """The rewritten configuration as tessr's own validation reads it, and every finding it gives, its remotes those of
    the repository the cut runs in, where the configured remote is: a rule the rewrite breaks, whichever key carries
    it."""
    git = Git(Path.cwd())
    documents, diagnostics = validate_documents({CONFIGURATION: text.encode("utf-8")},
                                                FormatContext(git, tuple(git.remotes())))
    return documents, [f"{CONFIGURATION}: {diag.code} at {diag.location}: {diag.message}" for diag in diagnostics]


def agent_files(out: Path, documents: dict, text: str) -> list[str]:
    """The files `tessr setup agents` manages that the commit holds, each rewritten as that command writes it from the
    cut's configuration, so none names a registry the cut drops; returns those whose bytes changed. A tree that holds
    none of them gets none."""
    state = state_from(documents, None, text.encode("utf-8"))
    if not agents.stale(out, state):
        return []
    return [str(item["path"]) for item in agents.write(out, state) if item["changed"]]


def findings(out: Path, prefixes: list[str], entries: list[str], strict: frozenset[str] = frozenset(),
             labels: tuple[str, ...] = ()) -> list[str]:
    """Every token of a dropped prefix in the cut, code spans included, every Citation of an entry it left out, a
    padded token of a prefix the original configuration reads `relaxed` included (ADR-7.2): `strict` holds the
    prefixes it reads under `cite_policy = "strict"`; and every line that opens with the label of one of `labels`,
    the fields the cut leaves out, block-quote and list markers before it passed over."""
    label = re.compile(r"^[ \t>*+-]*\*\*(?:" + "|".join(map(re.escape, labels)) + r")\s*:\*\*") if labels else None
    token = re.compile(rf"(?<![A-Za-z0-9_-])(?:[a-z0-9][a-z0-9-]*::)?(?:{'|'.join(map(re.escape, prefixes))})-[0-9]")
    left = re.compile(r"^(?:" + "|".join(map(re.escape, (entry.split(".")[0] for entry in entries))) + r")(?:\.|$)")
    entry_prefixes = sorted({entry.split("-")[0] for entry in entries})
    found = []
    for path in sorted(p for p in out.rglob("*") if p.is_file()):
        rel = path.relative_to(out).as_posix()
        data = path.read_bytes()
        text = data.decode("utf-8", "replace")
        if prefixes:
            for number, line in enumerate(text.split("\n"), 1):
                found += [f"{rel}:{number}: {match[0]}… holds a token of a registry the cut drops"
                          for match in token.finditer(line)]
        if label:
            found += [f"{rel}:{number}: {match[0].strip()} opens a field the cut leaves out"
                      for number, line in enumerate(text.split("\n"), 1) if (match := label.match(line))]
        if entry_prefixes:
            found += [f"{rel}:{citation.line}: {citation.address} cites an entry the cut leaves out"
                      for citation in scan_bytes(rel, data, token_pattern(
                          entry_prefixes, [prefix for prefix in entry_prefixes if prefix not in strict]))
                      if left.match(citation.address)]
    return found


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    commit, out = argv[0], Path(argv[1])
    try:
        commit = git("rev-parse", "--verify", f"{commit}^{{commit}}").strip()
        if out.exists():
            raise Refused(f"{out}: exists; expected a path the cut creates")
        declared = declaration(commit)
        original_text = git("show", f"{commit}:{CONFIGURATION}")
        original = tomllib.loads(original_text)
        prefixes = sorted(original.get("registries", {})[key]["prefix"] for key in declared["registries"])
        rows = located(commit, declared, original.get("registries", {}))
        out.mkdir(parents=True)
        extract(commit, out)
    except Refused as refused:
        print(f"cut: {refused}", file=sys.stderr)
        return 2
    removed_files = cut_rows(out, rows)
    try:
        stripped = strip_fields(out, original_text, declared)
    except Refused as refused:
        print(f"cut: {refused}", file=sys.stderr)
        return 2
    try:
        guide = place_guide(out, declared, original)
    except Refused as refused:
        print(f"cut: {refused}", file=sys.stderr)
        return 2
    removed_paths = remove_paths(out, declared["paths"])
    text, changes = rewrite(original_text, declared)
    try:
        text, changes["guide"] = rewrite_guide(text, declared)
        retargeted, unmapped = (retarget(out, guide, original["registries"][declared["guide"]["registry"]]["storage"]
                                         ["path"], [*original.get("citations", {}).get("exclude", [])])
                                if guide else ({}, []))
        changes["repository"] = renamed(out, declared["repository"])
        changes["replaced"] = replaced(out, declared["replace"])
    except Refused as refused:
        print(f"cut: {refused}", file=sys.stderr)
        return 2
    (out / CONFIGURATION).write_text(text, encoding="utf-8")
    documents, problems = validated(text)
    if not problems:
        changes["agents"] = agent_files(out, documents, text)
    strict = frozenset(table["prefix"] for table in original.get("registries", {}).values()
                       if table.get("cite_policy") == "strict")
    labels = tuple(sorted({name for names in declared["fields"].values() for name in names}))
    problems += unmapped + findings(out, prefixes, list(rows), strict, labels)
    if tomllib.loads(text) != expected(original, declared, changes):
        problems.append(f"{CONFIGURATION}: the rewritten configuration does not read as the original less the cut")
    if problems:
        print("\n".join(f"cut: {problem}" for problem in problems), file=sys.stderr)
        return 1
    print(json.dumps({"commit": commit, "paths": removed_paths, "entries": sorted(rows), "files": removed_files,
                      "fields": stripped, "guide": retargeted, "configuration": changes}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
