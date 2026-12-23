"""The fixture of AC-draft-9c0c28-1 (ADR-8.2): one repository, built once and copied, whose configuration gives every
key that loosens judging something to loosen, its bump and its repair, and the table of the changes a tree makes.

A configuration is a plain dictionary here (`base`), written by `dumped`, so that a change is a key and its value
(`Change`), and a part of a split change is the keys it names (`parts`). The branch is always `main`, in a clone with a
remote."""

from __future__ import annotations

import copy
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from support.upgrade import CARRIED, CONFIG, RELEASED, TOOL, UNRELEASED, Repository

OLDER = (*RELEASED, UNRELEASED)
"""The schemas a bump is judged from: each one a release has carried, and one none has."""
OWED = "docs/owed.md"
OWING = {OWED: "# Owed\n\nSee DEC-1.8.\n"}
"""A file whose finding is debt, landed by the tests that need one: the fixture lists none, since a check of the
identity baseline's own commit is `E-ENGINE-INTERNAL` where one is listed, a defect of its own."""
ABSENT = None
"""The value of a key a change removes: no key of a configuration holds it."""

Document = dict[str, Any]
KeyPath = tuple[str, ...]


# -- The configuration ------------------------------------------------------------------------------------------------

def directory(prefix: str, folder: str, **more: Any) -> Document:
    storage = {"kind": "directory", "path": f"docs/{folder}", "file_name": "{PREFIX}-{n:03}-{title}.md",
               **more.pop("storage", {})}
    return {"prefix": prefix, "title": f"The {folder}", "counter_start": 1, **more, "storage": storage}


NUMBERED = {"kind": "markdown", "labels": [{"on": "heading", "shape": "number", "syntax": "{label}. "}]}


def base(schema: int = TOOL) -> Document:
    """The last valid configuration. `dec` has every key at its default; each other Registry sets one: `firm` its cite
    policy, `brief` its lifetime, `named` its candidates, `lax` its links, `capped` its shape."""
    return {
        "schema": schema,
        "project": {"name": "classed"},
        "allocator": {"remote": "origin"},
        "registries": {
            "dec": directory("DEC", "dec", document=copy.deepcopy(NUMBERED)),
            "firm": directory("FIRM", "firm", cite_policy="strict"),
            "brief": directory("BRF", "brief", lifetime="temporary"),
            "named": directory("NMD", "named", storage={"candidates": "named", "include": ["notes.md"]}),
            "lax": directory("LAX", "lax", check_links=False),
            "capped": directory("CAP", "capped", shape={"enforce": "all", "max_lines": 6}),
            "chores": {"prefix": "CHR", "title": "The chores", "counter_start": 1,
                       "storage": {"kind": "file", "path": "docs/chores.md"},
                       "rows": {"on": "heading", "level": 2}}},
        "global": {"key": "words", "prefix": "WRD", "title": "Words", "cite_policy": "strict",
                   "files": ["docs/words.md"], "rows": {"on": "table", "column": "Name"}},
        "citations": {"exclude": ["docs/raw/**"], "history": ["docs/attic/**"]},
        "links": {"untracked": ["docs/dist/**"]}}


def dumped(document: Document) -> str:
    """`document` as TOML: every table a header, every array and what it holds inline."""
    def inline(value: Any) -> str:
        if isinstance(value, dict):
            return "{ " + ", ".join(f"{key} = {inline(item)}" for key, item in value.items()) + " }"
        if isinstance(value, list):
            return "[" + ", ".join(inline(item) for item in value) + "]"
        return json.dumps(value, ensure_ascii=False)

    def table(node: Document, path: KeyPath) -> str:
        leaves = [(key, value) for key, value in node.items() if not isinstance(value, dict)]
        head = f"\n[{'.'.join(path)}]\n" if path else ""
        return head + "".join(f"{key} = {inline(value)}\n" for key, value in leaves) + \
            "".join(table(value, (*path, key)) for key, value in node.items() if isinstance(value, dict))

    text = table(document, ())
    assert tomllib.loads(text) == document, text
    return text


@dataclass(frozen=True)
class Change:
    """One key of a configuration set to `value`, or removed where `value` is `ABSENT`."""

    key: str
    value: Any = ABSENT

    @property
    def path(self) -> KeyPath:
        return tuple(self.key.split("."))


def changed(document: Document, *changes: Change) -> Document:
    """A copy of `document` with each change made; a table a removal empties goes with it. A change that changes nothing
    is a mistake of the test."""
    out = copy.deepcopy(document)
    for change in changes:
        before = copy.deepcopy(out)
        *parents, leaf = change.path
        nodes = [out]
        for name in parents:
            nodes.append(nodes[-1].setdefault(name, {}))
        if change.value is ABSENT:
            nodes[-1].pop(leaf, None)
            for name, node, held in reversed(list(zip(parents, nodes, nodes[1:]))):
                if not held:
                    del node[name]
        else:
            nodes[-1][leaf] = copy.deepcopy(change.value)
        assert out != before, f"{change} changes nothing"
    return out


def value_at(document: Document, key: str) -> Any:
    node: Any = document
    for name in key.split("."):
        if not isinstance(node, dict) or name not in node:
            return ABSENT
        node = node[name]
    return node


# -- The repository ---------------------------------------------------------------------------------------------------

DECISION = "# One\n\n## 1. First\n\nText one.\n\n## 2. Second\n\nText two.\n"
LONG = "# Long\n\n" + "".join(f"Line {number}.\n" for number in range(1, 8))
DOCUMENTS = {
    "docs/dec/DEC-001-one.md": DECISION,
    "docs/dec/DEC-002-two.md": "# Two\n\nNo section.\n",
    "docs/firm/FIRM-001-one.md": "# One\n\nFirm.\n",
    "docs/firm/FIRM-002-two.md": "# Two\n\nFirm too.\n",
    "docs/brief/BRF-001-one.md": "# One\n\nBrief.\n",
    "docs/named/NMD-001-one.md": "# One\n\nNamed.\n",
    "docs/lax/LAX-001-one.md": "# One\n\n## Кэш и очередь\n\n[gone](nowhere.md)\n",
    "docs/capped/CAP-001-one.md": "# One\n\nShort.\n",
    "docs/chores.md": "# Chores\n\n## Water the plants\n\nDaily.\n",
    "docs/words.md": "# Words\n\n| Name | Meaning |\n|---|---|\n| Blob | A thing |\n",
    "docs/raw/dump.md": "# Dump\n\nSee DEC-1.8.\n",
    "docs/attic/old.md": "# Old\n\nSee DEC-1.8.\n",
    ".gitignore": "docs/build/\ndocs/dist/\n",
}
FILED = ("docs/dec", "docs/firm", "docs/brief", "docs/named", "docs/lax", "docs/capped", "docs/chores.md")


def repository(world, schema: int = TOOL, *, name: str = "classed", landed: dict[str, str] | None = None) -> Repository:
    """The fixture at `schema`, its tip valid: every Entry adopted, the commit hook installed, `landed` landed past the
    hook. At `UNRELEASED` it declares the identity baseline its bump needs, at the tip's parent."""
    landed = landed or {}
    path = world.from_template(name, f"{name}-{schema}-{'-'.join(sorted(landed)).replace('/', '_')}",
                               lambda builder, named: _built(builder, named, schema, landed))
    bare = (path / CARRIED).rename(world.root / f"{name}.git")
    world.git(path, "remote", "set-url", "origin", str(bare))
    return Repository(world, path, "remote", bare)


def _built(world, name: str, schema: int, landed: dict[str, str]) -> Path:
    path, bare = world.root / name, world.bare(f"{name}.git")
    world.git(world.root, "clone", "-q", str(bare), str(path))
    world.clones.append(path)
    world.git(path, "switch", "-q", "-c", "main")
    repo = Repository(world, path, "remote", bare)
    repo.stage({CONFIG: dumped(base()), **DOCUMENTS})
    repo.git("commit", "-q", "-m", "the configuration and its documents")
    repo.git("push", "-q", "-u", "origin", "main")
    world.record_default(path, bare)
    for argv in (("adopt", *FILED), ("setup", "hooks")):
        done = repo.tessr(*argv)
        assert done.code == 0, f"{argv}: {done.out}{done.err}"
    repo.stage({CONFIG: dumped(base(schema)), **landed})
    repo.git("commit", "-q", "--no-verify", "--amend", "-m", f"the configuration at schema {schema}")
    repo.git("push", "-q", "--force", "origin", "main")
    if schema == UNRELEASED:
        land(repo, changed(base(schema), Change("identity.baseline", repo.git("rev-parse", "HEAD"))),
             "the identity baseline")
    bare.rename(path / CARRIED)
    return path


def held(repo: Repository) -> Document:
    """The configuration of the working tree."""
    return tomllib.loads(repo.read(CONFIG))


def land(repo: Repository, document: Document, message: str, files: dict[str, str] | None = None) -> str:
    """`document` and `files` landed on `main` past the hook, as a build or a person that ran no check does."""
    return repo.commit({CONFIG: dumped(document), **(files or {})}, message)


def stage(repo: Repository, document: Document, files: dict[str, str | None] | None = None) -> None:
    """`document` and `files` staged, a file whose text is None deleted."""
    for rel, text in (files or {}).items():
        if text is None:
            (repo.path / rel).unlink()
    repo.stage({CONFIG: dumped(document), **{rel: text for rel, text in (files or {}).items() if text is not None}})


def judged(repo: Repository, *tree: str) -> list[tuple[str, str]]:
    """The code and the location of each finding, in order, of the staged tree unless `tree` says otherwise."""
    return [(error["code"], error["location"]) for error in findings(repo, *tree)]


def findings(repo: Repository, *tree: str) -> list[dict[str, Any]]:
    return repo.check(*(tree or ("--tree", "staged")))["errors"]


def only(repo: Repository, code: str, location: str) -> dict[str, Any]:
    """The one finding of the staged tree, which is `code` at `location`."""
    errors = findings(repo)
    assert [(error["code"], error["location"]) for error in errors] == [(code, location)], errors
    return errors[0]


def unfinished(repo: Repository) -> list[tuple[str, str]]:
    """The code and the location of each Unfinished finding of the working tree (ADR-26.2.13)."""
    return [(error["code"], error["location"]) for error in repo.check().get("unfinished", [])]


TITLE = Change("registries.dec.title", 7)
"""The defect the tip of `main` lands: a title that is no string."""


# -- The defects a tree plants, and the table -------------------------------------------------------------------------

LONG_AT = "docs/capped/CAP-001-one.md"
CITES = "docs/cites.md"
PUB, MINE = "pub::" + "DEC-1", "mine::" + "DEC-1"
"""Two Citations of a scope, spelled apart: this file is in this repository's Citation scope."""
PLANTED: dict[str, str | None] = {
    CITES: "# Cites\n\nSee DEC-1.9.\n",
    "docs/plan.md": ("# Plan\n\n[built](build/out.md)\n\nSee FIRM-001.\n\nSee WRD-001.\n\nSee DEC-099-x.md.\n\n"
                     "See BRF-1.\n\nSee " + PUB + ".\n\nSee " + MINE + ".\n\nSee LAX-1.кэш-и-очередь.\n"),
    "docs/dec/DEC-002-two.md": "# Two\n\n[gone](nowhere.md)\n",
    "docs/dec/notes.md": "# Notes\n\nNo number.\n",
    "docs/named/notes.md": "# Notes\n\nNo number.\n",
    "docs/firm/FIRM-002-two.md": None,
}
"""What a tree plants beside its configuration, one defect for each row of the criterion's table; a None text is a file
it deletes. `docs/capped/CAP-001-one.md`, over its cap, is landed: an old Entry."""
LANDED = {LONG_AT: LONG}
BASELINE_KEY, START_KEY = ("identity", "baseline"), ("horizon", "start")


def at(file: str, needle: str) -> str:
    """The location of `needle` in the text `file` holds in the planted tree."""
    text = PLANTED[file] if PLANTED.get(file) is not None else LANDED[file]
    before = text[:text.index(needle)]
    return f"{file}:{before.count(chr(10)) + 1}:{len(before.rpartition(chr(10))[2]) + 1}"


@dataclass(frozen=True)
class Row:
    """One row of the criterion's table: a change, and the finding of the planted tree it would take away."""

    name: str
    change: Change
    code: str
    location: str
    unfinished: bool = False
    """Whether the finding is an Unfinished one, of the working tree alone, of a file git does not track."""

    @property
    def finding(self) -> tuple[str, str]:
        return self.code, self.location


PLAN = "docs/plan.md"
UNKNOWN_SECTION = ("E-CITE-SECTION", at(CITES, "DEC-1.9"))
STRICT = {"firm": ("E-CITE-PADDED", at(PLAN, "FIRM-001")), "words": ("E-CITE-WIDTH", at(PLAN, "WRD-001"))}
"""An id padded to three digits under `strict`: the width of its Registry's template, and one the Global registry, which
has no template, never pads to (UGD-8.2.3)."""
UNREGISTERED = "docs/dec/notes.md"
ROWS = (
    Row("citations.exclude", Change("citations.exclude", ["docs/raw/**", CITES]), *UNKNOWN_SECTION),
    Row("citations.history", Change("citations.history", ["docs/attic/**", CITES]), *UNKNOWN_SECTION),
    Row("citations.debt", Change("citations.debt", [CITES]), *UNKNOWN_SECTION),
    Row("links.untracked", Change("links.untracked", ["docs/dist/**", "docs/build/**"]),
        "E-LINK-TARGET", at(PLAN, "[built]")),
    Row("check_links", Change("registries.dec.check_links", False),
        "E-LINK-TARGET", at("docs/dec/DEC-002-two.md", "[gone]")),
    Row("shape", Change("registries.capped.shape.enforce", "new"), "E-SHAPE-LINES", at(LONG_AT, "Long")),
    Row("cite_policy, strict removed", Change("registries.firm.cite_policy"), *STRICT["firm"]),
    Row("global.cite_policy, strict removed", Change("global.cite_policy"), *STRICT["words"]),
    Row("cite_policy, strict set", Change("registries.dec.cite_policy", "strict"),
        "E-CITE-UNKNOWN", at(PLAN, "DEC-099-x.md")),
    Row("lifetime, temporary set", Change("registries.firm.lifetime", "temporary"),
        "E-ENTRY-UNBOUND", "docs/firm/FIRM-002-two.md"),
    Row("lifetime, temporary removed", Change("registries.brief.lifetime"), "E-CITE-FROM", at(PLAN, "BRF-1")),
    Row("storage.exclude", Change("registries.dec.storage.exclude", ["notes.md"]), "E-ENTRY-UNREGISTERED",
        UNREGISTERED),
    Row("storage.include", Change("registries.named.storage.include"), "E-ENTRY-UNREGISTERED", "docs/named/notes.md"),
    Row("storage.candidates", Change("registries.dec.storage.candidates", "named"), "E-ENTRY-UNREGISTERED",
        UNREGISTERED),
    Row("scopes", Change("scopes.pub.url", "https://example.org/pub.git"), "E-CITE-SCOPE", at(PLAN, PUB)),
    Row("project.scope", Change("project.scope", "mine"), "E-CITE-SCOPE", at(PLAN, MINE)),
    Row("project.slugs", Change("project.slugs", "unicode"), "E-CITE-SECTION", at(PLAN, "LAX-1.")),
    Row("policy.adopt_on_commit", Change("policy.adopt_on_commit", True), "E-ENTRY-UNREGISTERED", UNREGISTERED,
        unfinished=True),
)
"""The table of the criterion's second clause, `policy.adopt_on_commit` judged in the working tree."""
WITHOUT_A_ROW = ("registries.*.counter_start", "registries.*.reused", "policy.draft")
"""The keys that loosen judging the criterion leaves out of its table."""


@dataclass(frozen=True)
class Beside:
    """A change a schema bump makes beside the schema, and the code that refuses it, None where the bump carries it."""

    name: str
    change: Change
    code: str | None

    @property
    def named(self) -> tuple[str, ...]:
        """The key, or the table that holds it, as a refusal may name either; a prefix is of the registry set."""
        own = self.change.path[2:] if self.change.path[0] == "registries" else self.change.path
        return own if own and own != ("prefix",) else ("the registry set", self.change.key)


REUSED = {"9": "a" * 40}
BUMPS = (
    # What loosens, in the direction of each row of `ROWS`; `candidates` is a relocation's.
    *(Beside(row.name, row.change, "E-CHECK-RELOCATE" if row.name == "storage.candidates" else "E-CHECK-BUMP")
      for row in ROWS),
    Beside("counter_start", Change("registries.dec.counter_start", 5), "E-CHECK-BUMP"),
    Beside("reused", Change("registries.dec.reused", REUSED), "E-CHECK-BUMP"),
    Beside("policy.draft", Change("policy.draft", "all"), "E-CHECK-BUMP"),
    # The other direction of each: a change of one of these counts whichever way it goes.
    Beside("candidates, named removed", Change("registries.named.storage.candidates"), "E-CHECK-RELOCATE"),
    Beside("storage.include, a path added", Change("registries.named.storage.include", ["notes.md", "loose.md"]),
           "E-CHECK-BUMP"),
    Beside("global.cite_policy, relaxed written", Change("global.cite_policy", "relaxed"), "E-CHECK-BUMP"),
    Beside("shape removed", Change("registries.capped.shape"), "E-CHECK-BUMP"),
    # Structure.
    Beside("a registry added", Change("registries.log", directory("LOG", "log")), "E-CHECK-BUMP"),
    Beside("a registry removed", Change("registries.brief"), "E-CHECK-BUMP"),
    Beside("prefix", Change("registries.dec.prefix", "DCN"), "E-CHECK-BUMP"),
    Beside("names", Change("registries.dec.names", ["Decision"]), "E-CHECK-BUMP"),
    Beside("document", Change("registries.dec.document"), "E-CHECK-BUMP"),
    Beside("storage.path", Change("registries.dec.storage.path", "docs/decisions"), "E-CHECK-RELOCATE"),
    Beside("storage.file_name", Change("registries.dec.storage.file_name", "{PREFIX}-{n}.md"), "E-CHECK-RELOCATE"),
    Beside("global.key", Change("global.key", "terms"), "E-CHECK-BUMP"),
    Beside("global.prefix", Change("global.prefix", "WD"), "E-CHECK-BUMP"),
    Beside("global.title", Change("global.title", "Terms"), "E-CHECK-BUMP"),
    Beside("global.files", Change("global.files", ["docs/words.md", "docs/terms.md"]), "E-CHECK-BUMP"),
    Beside("global.rows", Change("global.rows.aliases", "Aliases"), "E-CHECK-BUMP"),
    # What another table compares as written.
    Beside("project.name", Change("project.name", "other"), "E-CHECK-BUMP"),
    Beside("project.slugs, its default written", Change("project.slugs", "ascii"), "E-CHECK-BUMP"),
    # What only tightens.
    Beside("citations.exclude, a pattern removed", Change("citations.exclude", []), None),
    Beside("citations.history, a pattern removed", Change("citations.history", []), None),
    Beside("citations.debt, its default written", Change("citations.debt", []), None),
    Beside("links.untracked, a pattern removed", Change("links.untracked", []), None),
    Beside("check_links, false removed", Change("registries.lax.check_links"), None),
    Beside("shape, tightened", Change("registries.capped.shape.max_sections", 5), None),
    # What gives no verdict, and a Row form.
    Beside("title", Change("registries.dec.title", "Else"), None),
    Beside("description", Change("registries.dec.description", "What was decided."), None),
    Beside("max_age", Change("registries.brief.max_age", 30), None),
    Beside("mcp", Change("mcp.clients", ["reader"]), None),
    Beside("rows", Change("registries.chores.rows.syntax", "{id}: {title}"), None),
    # A default written out.
    Beside("check_links, its default written", Change("registries.dec.check_links", True), None),
    Beside("cite_policy, its default written", Change("registries.dec.cite_policy", "relaxed"), None),
    Beside("lifetime, its default written", Change("registries.dec.lifetime", "durable"), None),
    Beside("storage.exclude, its default written", Change("registries.dec.storage.exclude", []), None),
    Beside("storage.include, its default written", Change("registries.dec.storage.include", []), None),
    Beside("storage.candidates, its default written", Change("registries.dec.storage.candidates", "all"), None),
    Beside("names, its default written", Change("registries.dec.names", []), None),
    Beside("adopt_on_commit, its default written", Change("policy.adopt_on_commit", False), None),
    Beside("draft, its default written", Change("policy.draft", "endings"), None),
)
"""Each change a bump makes beside the schema, in the two directions, with the code that refuses it, None where the bump
carries it."""
