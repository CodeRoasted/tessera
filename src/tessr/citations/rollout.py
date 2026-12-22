"""The staged rollout of an entry shape (ADR-21): `shape.enforce = "new"`.

- **The baseline B** of a registry is the commit before the one that set `enforce = "new"`: the first parent of the
  oldest commit of the unbroken first-parent run that ends at the desired state's commit and whose every configuration
  declares `enforce = "new"` for it, read from the steps that change `.tessera/registries.toml`, each read as plain
  TOML. A judged tree that adds the shape under `"new"` as a tightening (ADR-8.2) has an empty run, and B is the
  desired state's commit, the B the default branch has once it lands. B is a function of the default branch's
  history, so every clone at one coordinate has the same one.
- **An adoption sets what is old** (ADR-21.2, RUL-178.2): when the run starts at the registry's adoption commit A_K
  (ADR-6.2), the commit that declares the registry and sets `"new"` together, a root included, B is A_K itself. A
  judged tree that does not contain it, the tree declaring the registry before it lands, or the first commit of a
  default branch that has none, stands for it: B is the judged tree (`JUDGED`), every entry it holds old. Nothing is
  stored: A_K is derived from the same steps.
- **Grandfathered entries**: the entries bound or followed in B's tree, by number, judged where B's configuration
  places the registry (`placed_at`), whatever schema that configuration states; C6 judges them by their
  caps alone, and not at all when the shape declares none. `E-SHAPE-COUNT` is never grandfathered.
- **The ratchet** (ADR-21.2): each cap holds a grandfathered entry to the larger of the cap and the entry's size in B's
  tree (`baseline_sizes`), measured once from the blob that holds it and kept in the derived index (`sizes` records).
  Where B is the judged tree, every entry is its own bound, and nothing is measured.
- **Grandfathered citations**: for a registry declaring both `enforce = "new"` and `shape.cited_from`, a citation C4
  would refuse `E-CITE-FROM` whose line plain blame attributes to B or an ancestor of B (the identity judge's
  attribution), every one where B is the judged tree; else a line not yet committed is never
  grandfathered."""

from __future__ import annotations

import hashlib
import tomllib
from dataclasses import dataclass, replace
from typing import Any, Callable

from ..config.config import CANDIDATES_ALL, DIRECTORY, FILE, REGISTRIES_FILE, DesiredState, Registry, row_form
from ..config.template import DEFAULT_TEMPLATE, TemplateError, parse_template
from ..documents.forms import form_key, outline
from ..documents.rows import TABLE
from ..documents.shapes import ENFORCE_NEW, Sizes, measure, row_sizes
from ..foundation.gitio import Git, failed
from ..registries.entries import Judgement, judge
from ..registries.index import DerivedIndex
from ..registries.ledger import LedgerHead
from ..registries.trees import CommitTree, Tree
from . import identity
from .baseline import contents_at, plain, storages
from .citations import Citation, CitationTable

BASELINES_KEPT = 64
_baselines: dict[tuple[str, str, str], str] = {}

JUDGED = "tree"
"""B when the judged tree stands for the registry's adoption commit (ADR-21.2): it declares the registry under
`"new"` and the default branch, as last fetched, holds no commit declaring it."""


def staged(registry: Registry) -> bool:
    return registry.shape is not None and registry.shape.enforce == ENFORCE_NEW


def _declares_new(data: bytes | None, key: str) -> bool:
    if data is None:
        return False
    try:
        document = tomllib.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        return False
    registries = document.get("registries")
    declaration = registries.get(key) if isinstance(registries, dict) else None
    shape = declaration.get("shape") if isinstance(declaration, dict) else None
    return isinstance(shape, dict) and shape.get("enforce") == ENFORCE_NEW


def _declares(data: bytes | None, key: str) -> bool:
    """Whether one version of the configuration declares registry `key`, as A_K reads it (ADR-6.2): a version that
    does not parse as TOML is not read as declaring nothing, so it never starts a run of declarations."""
    if data is None:
        return False
    try:
        registries = tomllib.loads(data.decode("utf-8")).get("registries")
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        return True
    return isinstance(registries, dict) and key in registries


def baseline(git: Git, coordinate: str | None, key: str, start: str | None = None) -> str:
    """B for registry `key`, which the state judging declares `enforce = "new"` for, at the desired state's commit
    `coordinate` (ADR-21.2): the first parent of the commit that set it, or that commit itself when it is the
    registry's adoption commit A_K, a root included; `coordinate` itself when its configuration declares the registry
    without `"new"`, the judged tree adding it; `JUDGED` when no commit up to `coordinate` declares the registry, or
    there is none, the judged tree standing for A_K. Never behind the horizon `start` (ADR-6.2), which stands for a B
    behind it."""
    if coordinate is None:
        return JUDGED
    found = _baseline(git, coordinate, key)
    if found != JUDGED and start is not None and found != start and git.is_ancestor(found, start):
        return start
    return found


def _baseline(git: Git, coordinate: str, key: str) -> str:
    """`baseline` read from the configuration's first-parent history alone, kept per clone, commit and key."""
    slot = (str(git.worktree), coordinate, key)
    if slot in _baselines:
        return _baselines[slot]
    out = git.check("--no-replace-objects", "log", "--first-parent", "--diff-merges=first-parent", "--root", "--raw",
                    "--no-renames", "--no-abbrev", "-z", "--format=%x01%H %P", coordinate, "--", REGISTRIES_FILE).stdout
    steps: list[tuple[str, str | None]] = []
    parents: dict[str, str] = {}
    tokens = out.split(b"\0")
    position = 0
    while position < len(tokens):
        token = tokens[position].lstrip(b"\n")
        position += 1
        if token.startswith(b"\x01"):
            commit, *parent = token[1:].decode("ascii").split()
            if parent:
                parents[commit] = parent[0]
            steps.append((commit, None))
        elif token.startswith(b":") and steps and position < len(tokens):
            name = tokens[position].decode("utf-8", "surrogateescape")
            position += 1
            new_mode, new_blob = token[1:].decode("ascii").split()[1:4:2]
            if name == REGISTRIES_FILE and new_mode.startswith("100"):
                steps[-1] = (steps[-1][0], new_blob)
    blobs = git.read_objects(sorted({blob for _, blob in steps if blob is not None})) if steps else {}

    def version(position: int) -> bytes | None:
        blob = steps[position][1] if position < len(steps) else None
        data = blobs.get(blob) if blob is not None else None
        return data[1] if data else None

    run = 0
    while run < len(steps) and _declares_new(version(run), key):
        run += 1
    if run == 0:
        found = coordinate if steps and _declares(version(0), key) else JUDGED
    elif _declares(version(run), key):
        found = parents[steps[run - 1][0]]
    else:
        found = steps[run - 1][0]
    if not failed():
        if len(_baselines) >= BASELINES_KEPT:
            _baselines.pop(next(iter(_baselines)))
        _baselines[slot] = found
    return found


@dataclass(frozen=True)
class Grandfathered:
    """A registry's grandfathered entries: their numbers, and the judgement of B's tree that binds them, None where B
    is the judged tree (`JUDGED`)."""

    numbers: frozenset[int]
    judged: Judgement | None


_configured: dict[tuple[str, str], dict[str, Any]] = {}


def _configuration(git: Git, commit: str) -> dict[str, Any]:
    """The configuration file committed at `commit`, read as plain TOML, kept per clone and commit."""
    slot = (str(git.worktree), commit)
    if slot in _configured:
        return _configured[slot]
    document = plain(contents_at(git, commit)[REGISTRIES_FILE])
    if not failed():
        if len(_configured) >= BASELINES_KEPT:
            _configured.pop(next(iter(_configured)))
        _configured[slot] = document
    return document


def placed_at(registry: Registry, document: dict[str, Any]) -> Registry:
    """`registry` where the configuration `document` places its entries: its storage, its Row form and its prefix there,
    read as plain TOML as the identity baseline reads the judged paths of an older commit (ADR-6.2,
    `baseline.storages`), so that no schema number is read and none is needed. `registry` itself when `document` places
    no registry of its key, or not in a storage this build names."""
    where = storages(document).get(registry.key)
    if not isinstance(where, dict) or where.get("kind") not in (DIRECTORY, FILE) \
            or not isinstance(where.get("path"), str):
        return registry
    declaration = document["registries"][registry.key]
    prefix = declaration.get("prefix", registry.prefix)
    try:
        template = parse_template(where.get("file_name", DEFAULT_TEMPLATE)).bind(prefix)
        rows = row_form(declaration.get("rows"))
    except (KeyError, TypeError, TemplateError):
        return registry
    if (where["kind"] == FILE) != (rows is not None):
        return registry
    return replace(registry.reading(()), prefix=prefix, path=where["path"], kind=where["kind"], template=template,
                   rows=rows, exclude=tuple(where.get("exclude", ())),
                   candidates=where.get("candidates", CANDIDATES_ALL), include=tuple(where.get("include", ())))


def grandfathered_entries(git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead | None,
                          base: str, judgement: Judgement) -> Grandfathered:
    """The registry's entries bound or followed in B's tree, judged where B places it (`placed_at`); where B is the
    judged tree (`JUDGED`), every entry `judgement`, that tree's, resolves."""
    if base == JUDGED:
        return Grandfathered(frozenset(number for number, entry in judgement.entries.items() if entry.resolves), None)
    judged = judge(git, placed_at(registry, _configuration(git, base)), head, CommitTree(git, "baseline", base), index)
    return Grandfathered(frozenset(number for number, entry in judged.entries.items() if entry.resolves), judged)


SIZES = "sizes"
"""The derived index's record of an entry's sizes (`shapes.Sizes`), by the blob of its document, or by the bytes of a
heading row, and the form that reads it."""


def baseline_sizes(git: Git, index: DerivedIndex, registry: Registry, held: Grandfathered,
                   numbers: set[int]) -> dict[int, Sizes]:
    """The sizes in B's tree of the grandfathered entries `numbers` (a subset of `held.numbers`), read through the
    judging registry's form, so a section is followed as the judged tree reads it, and from the storage B declares, so
    an entry is measured across a change of storage kind; empty where B is the judged tree. A document's sizes are kept
    by its blob, so a blob measured once is never read again."""
    judged = held.judged
    if judged is None or not numbers:
        return {}
    out: dict[int, Sizes] = {}
    entries = {number: judged.entries[number] for number in sorted(numbers) if number in judged.entries}
    if judged.registry.is_file:
        table = judged.registry.rows.on == TABLE
        for number, entry in entries.items():
            row = judged.rows.find(entry.key) if judged.rows is not None else None
            if row is None:
                continue
            piece = judged.data[row.start:row.end]
            if table:
                out[number] = row_sizes(piece)
                continue
            key = {"bytes": hashlib.sha256(piece).hexdigest(), "form": form_key(registry.form, registry.slugs, True)}
            found = index.get(SIZES, key, Sizes.from_json)
            out[number] = found if found is not None else _kept(index, key, measure(outline(piece, registry.form,
                                                                                            row=True)))
        return out
    blobs = judged.tree.blobs(sorted({entry.path for entry in entries.values()}))
    keys = {number: {"blob": blobs[entry.path], "form": form_key(registry.form, registry.slugs)}
            for number, entry in entries.items() if entry.path in blobs}
    for number, key in keys.items():
        found = index.get(SIZES, key, Sizes.from_json)
        if found is not None:
            out[number] = found
    contents = judged.tree.read_many(sorted({entries[number].path for number in keys if number not in out}))
    for number, key in keys.items():
        data = contents.get(entries[number].path)
        if number not in out and data is not None:
            out[number] = _kept(index, key, measure(outline(data, registry.form)))
    return out


def _kept(index: DerivedIndex, key: dict[str, str], sizes: Sizes) -> Sizes:
    """`sizes`, written to the index as the `sizes` record of `key`."""
    index.put(SIZES, key, sizes.to_json(), sizes)
    return sizes


def grandfathered_citations(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, LedgerHead | None],
                            tree: Tree, table: CitationTable, refused: list[tuple[Citation, Registry]],
                            judge_tree: Callable[[Registry, Tree], Judgement]) -> set[Citation]:
    """Which of the `E-CITE-FROM` refusals `refused` are grandfathered: their registry declares `enforce = "new"` and
    `shape.cited_from`, and blame attributes their line to its baseline or an ancestor of it."""
    bases = {}
    for _, registry in refused:
        if registry.key not in bases and staged(registry) and registry.shape.cited_from is not None:
            bases[registry.key] = baseline(git, state.coordinate, registry.key)
    out = {citation for citation, registry in refused if bases.get(registry.key) == JUDGED}
    blamed = [citation for citation, registry in refused if bases.get(registry.key) not in (None, JUDGED)]
    if not blamed:
        return out
    keep = set(blamed)
    paths = {citation.path for citation in blamed}
    judge_ = identity.CitationJudge(git, index, state, heads, judge_tree)
    head_table = None
    contents: dict[str, bytes] = {}
    if tree.kind in ("index", "worktree") and tree.commit is not None:
        head_table = judge_.table(CommitTree(git, "HEAD", tree.commit))
    if tree.kind == "index":
        found = git.read_objects(sorted({table.blobs[path] for path in paths}))
        contents = {path: found[table.blobs[path]][1] for path in paths if found.get(table.blobs[path])}
    attributor = identity.Attributor(git, index, state.prefixes(), judge_.shallow)
    attributions = attributor.at_tree(tree, table.restricted(lambda citation: citation in keep), head_table, contents,
                                      keep=lambda citation: True)
    carried = attributor.carried(tree, table, head_table, attributions, judge_.moved(tree))
    ancestry: dict[tuple[str, str], bool] = {}
    for citation, registry in refused:
        base = bases.get(registry.key)
        if base in (None, JUDGED):
            continue
        introduced = carried.get(citation) or attributions.get(citation.path, {}).get(
            table.git_line[(citation.path, citation.line)])
        if introduced is None or introduced == identity.TREE or introduced.startswith(identity.SHALLOW_MARK):
            continue
        if (introduced, base) not in ancestry:
            ancestry[(introduced, base)] = git.is_ancestor(introduced, base)
        if ancestry[(introduced, base)]:
            out.add(citation)
    return out
