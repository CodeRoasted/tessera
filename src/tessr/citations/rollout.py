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
- **Unchanged texts and grandfathered entries**: what B's tree held passes while it is unchanged, and an Entry is
  grandfathered when a document there was that Entry (`held.Held`), read where B's configuration places the registry
  (`placed_at`), whatever schema that configuration states, or where the judging state places it when that declaration
  holds a defect. C6 judges a grandfathered Entry by its caps alone, and not at all when the shape declares none.
  `E-SHAPE-COUNT` is never grandfathered.
- **The ratchet** (ADR-21.2): each cap holds a grandfathered entry to the larger of the cap and the size of that
  document (`held.Held.sizes`). Where B is the judged tree, every entry is its own bound, and nothing is measured.
- **Grandfathered citations**: for a registry declaring both `enforce = "new"` and `shape.cited_from`, a citation C4
  would refuse `E-CITE-FROM` whose line plain blame attributes to B or an ancestor of B (the identity judge's
  attribution), every one where B is the judged tree. Of those that blame leaves refused, each whose file or row B's
  tree held as it is (`_unedited`), wherever its line was written; no other line not yet committed is grandfathered."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, replace
from typing import Any, Callable

from ..config.config import CANDIDATES_ALL, REGISTRIES_FILE, ROOT, DesiredState, Registry, placement_of, row_form
from ..config.template import DEFAULT_TEMPLATE, parse_template
from ..documents.shapes import ENFORCE_NEW
from ..foundation import toml
from ..foundation.environment import Remembered
from ..foundation.gitio import Git, failed
from ..registries.entries import Judgement
from ..registries.index import DerivedIndex
from ..registries.ledger import LedgerHead
from ..registries.trees import CommitTree, Tree, merge_heads
from . import identity
from .baseline import contents_at, plain
from .citations import Citation, CitationTable
from .held import Held, every_text, unchanged

BASELINES_KEPT = 64
_baselines: Remembered[str] = Remembered("rollout baselines", dict)

JUDGED = "tree"
"""B when the judged tree stands for the registry's adoption commit (ADR-21.2): it declares the registry under
`"new"` and the default branch, as last fetched, holds no commit declaring it."""


def staged(registry: Registry) -> bool:
    return registry.shape is not None and registry.shape.enforce == ENFORCE_NEW


def _declares_new(data: bytes | None, key: str) -> bool:
    if data is None:
        return False
    try:
        document = toml.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, toml.TOMLDecodeError):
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
        registries = toml.loads(data.decode("utf-8")).get("registries")
    except (UnicodeDecodeError, toml.TOMLDecodeError):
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
    """`baseline` read from the configuration's first-parent history alone, kept per clone, object view, commit and key."""
    slot = (str(git.worktree), git.view().digest, coordinate, key)
    if slot in _baselines:
        return _baselines[slot]
    out = git.check("log", "--first-parent", "--diff-merges=first-parent", "--root", "--raw",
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


def placed_at(git: Git, registry: Registry, document: dict[str, Any]) -> Registry:
    """`registry` where the configuration `document` places its entries: its storage, its Row form and its prefix there,
    read as plain TOML (`placement_of`), so that no schema number is read and none is needed. `registry` itself when
    `document` places no registry of its key, or places it with a defect."""
    placement = placement_of(git, document, registry.key)
    if placement is None:
        return registry
    where, prefix = placement["storage"], placement["prefix"]
    return replace(registry.reading(()), prefix=prefix, path=where["path"], kind=where["kind"],
                   template=parse_template(where.get("file_name", DEFAULT_TEMPLATE)).bind(prefix),
                   rows=row_form(placement.get("rows")), exclude=tuple(where.get("exclude", ())),
                   candidates=where.get("candidates", CANDIDATES_ALL), include=tuple(where.get("include", ())))


def held_at(git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead | None, base: str) -> Held:
    """What `registry` held in the tree of its baseline `base`, a commit, where B places it (`placed_at`)."""
    at_base = placed_at(git, registry, plain(contents_at(git, base)[REGISTRIES_FILE]))
    return Held(git, index, registry, at_base, head, CommitTree(git, "baseline", base))


@dataclass(frozen=True)
class Grandfathered:
    """The entries of `judgement`, a judged tree's, against what the registry held at its baseline: `held`, None where
    B is the judged tree (`JUDGED`), whose every Entry is old and its own bound."""

    judgement: Judgement
    held: Held | None

    def stated(self, numbers: set[int]) -> set[int]:
        """Those of `numbers` that one document of B alone states."""
        return numbers & self.held.stated.keys()

    def same_files(self, numbers: set[int]) -> set[int]:
        """Those of `numbers` whose file is, blob for blob, one B's tree held: unchanged, with no text read."""
        if self.judgement.registry.is_file:
            return set()
        paths = {number: self.judgement.entries[number].path for number in numbers}
        blobs = self.judgement.tree.blobs(sorted(set(paths.values())))
        return {number for number, path in paths.items() if blobs.get(path) in self.held.blobs}

    def unchanged(self, numbers: set[int]) -> set[int]:
        """Those of `numbers` whose document or row B's tree held as it is."""
        entries = {number: self.judgement.entries[number] for number in numbers}
        if self.judgement.registry.is_file:
            rows = {number: self.judgement.rows.find(entry.key) for number, entry in entries.items()}
            texts = {number: self.judgement.data[row.start:row.end] for number, row in rows.items() if row is not None}
        else:
            read = self.judgement.tree.read_many(sorted({entry.path for entry in entries.values()}))
            texts = {number: read[entry.path] for number, entry in entries.items()}
        return {number for number, text in texts.items() if text is not None and self.held.unchanged(text)}

    def documents(self, numbers: set[int]) -> dict[int, str]:
        """The document of B's tree that each of `numbers` was, by its locator there, those that were none left out. The
        Ledger's history is read only when a number is stated by none."""
        records = self.held.records() if numbers - self.held.stated.keys() else {}
        found = {number: self.held.document(number, records.get(number, ())) for number in sorted(numbers)}
        return {number: locator for number, locator in found.items() if locator is not None}


def grandfathered_entries(git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead | None,
                          base: str, judgement: Judgement) -> Grandfathered:
    return Grandfathered(judgement, held_at(git, index, registry, head, base) if base != JUDGED else None)


def grandfathered_citations(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, LedgerHead | None],
                            tree: Tree, table: CitationTable, refused: list[tuple[Citation, Registry]],
                            judge_tree: Callable[[Registry, Tree], Judgement]) -> set[Citation]:
    """Which of the `E-CITE-FROM` refusals `refused` are grandfathered: their registry declares `enforce = "new"` and
    `shape.cited_from`, and blame attributes their line to its baseline or an ancestor of it, or, asked only of those
    blame leaves, the baseline's tree held their file or row as it is (`_unedited`)."""
    bases = {}
    for _, registry in refused:
        if registry.key not in bases and staged(registry) and registry.shape.cited_from is not None:
            bases[registry.key] = baseline(git, state.coordinate, registry.key, state.horizon)
    out = {citation for citation, registry in refused if bases.get(registry.key) == JUDGED}
    blamed = [citation for citation, registry in refused if bases.get(registry.key) not in (None, JUDGED)]
    if not blamed:
        return out
    keep = set(blamed)
    judge_ = identity.CitationJudge(git, index, state, heads, judge_tree)
    head_table = None
    if tree.kind in ("index", "worktree") and tree.commit is not None:
        head_table = judge_.table(CommitTree(git, "HEAD", tree.commit))
    attributor = identity.Attributor(git, index, state.prefixes(), judge_.shallow)
    attributions = attributor.at_tree(tree, table.restricted(lambda citation: citation in keep), head_table,
                                      (tree.commit, *(merge_heads(git) if head_table is not None else ())),
                                      keep=lambda citation: True)
    credited = {citation: attributions.get(citation.path, {}).get(table.git_line[(citation.path, citation.line)])
                for citation in blamed}
    credited.update(judge_.kept(tree, table, attributor, [citation for citation, introduced in credited.items()
                                                          if introduced == identity.TREE]))
    ancestry: dict[tuple[str, str], bool] = {}
    for citation, registry in refused:
        base = bases.get(registry.key)
        if base in (None, JUDGED):
            continue
        introduced = credited[citation]
        if introduced is None or introduced == identity.TREE or introduced.startswith(identity.SHALLOW_MARK):
            continue
        if (introduced, base) not in ancestry:
            ancestry[(introduced, base)] = git.is_ancestor(introduced, base)
        if ancestry[(introduced, base)]:
            out.add(citation)
    left: dict[str, list[Citation]] = {}
    for citation, registry in refused:
        if bases.get(registry.key) is not None and citation not in out:
            left.setdefault(bases[registry.key], []).append(citation)
    for base, citations in left.items():
        out |= _unedited(git, index, state, heads, tree, table, base, citations, judge_tree)
    return out


def _unedited(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, LedgerHead | None], tree: Tree,
              table: CitationTable, base: str, citations: list[Citation],
              judge_tree: Callable[[Registry, Tree], Judgement]) -> set[Citation]:
    """Those of `citations`, of `tree`, that stand in a text the tree of `base` held (ADR-21.2): a file it held at any
    path, or a row its own file registry held there (`Held.unchanged`). Equal blobs answer first, then the rows, and
    every file of `base` is read only for what is still left."""
    at_base = CommitTree(git, "baseline", base)
    blobs = set(at_base.files(ROOT).values())
    out = {citation for citation in citations if table.blobs[citation.path] in blobs}
    files = {registry.path: registry for registry in state.registries.values() if registry.is_file}
    helds: dict[str, Held] = {}
    kept: dict[tuple[str, int], bool] = {}
    for citation in citations:
        registry = files.get(citation.path)
        if registry is None or citation in out:
            continue
        judgement = judge_tree(registry, tree)
        rows = judgement.rows.rows
        at = bisect_right(rows, citation.line, key=lambda row: row.line) - 1
        if at < 0 or citation.line > rows[at].last_line:
            continue
        row = rows[at]
        if registry.key not in helds:
            helds[registry.key] = held_at(git, index, registry, heads.get(registry.key), base)
        if (registry.key, row.line) not in kept:
            kept[registry.key, row.line] = helds[registry.key].unchanged(judgement.data[row.start:row.end])
        if kept[registry.key, row.line]:
            out.add(citation)
    left = {citation.path for citation in citations if citation not in out}
    if left:
        texts = every_text(git, index, at_base)
        same = {path for path, data in tree.read_many(sorted(left)).items() if unchanged(data) in texts}
        out |= {citation for citation in citations if citation.path in same}
    return out
