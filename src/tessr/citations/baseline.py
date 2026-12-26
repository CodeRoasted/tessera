"""The identity baseline (ADR-6.2, UGD-7.1): the commit behind which a Citation's judgement reads no
history.

- **Declared** (`DesiredState.baseline`): `[identity] baseline`, a first-parent commit D of the default branch,
  verified by `check` when a change declares it (`E-CHECK-BASELINE`).
- **Effective** (`effective`): D advanced along the default branch's first-parent history, toward the Desired state's
  commit, while every commit it brings, a merge's branches included, descends from D and, against every parent,
  changes no judged path (`judged_paths`) or, of the judged paths, the configuration file alone with every node key
  equal, any file outside the judged paths beside it (`crossed`, `node_keys` compared as plain TOML, RUL-213.2); to the
  newest such commit that is an ancestor of the Judged tree's commit.
- **Read point** (`read_point`): the effective identity baseline C itself, or the staged or working tree of a `HEAD`
  that is C when that tree's own change is crossed: the configuration a covered line is read in.

Every value is a function of D, the Desired state's commit and the Judged tree, over the history those commits fix."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..config.config import REGISTRIES_FILE, DesiredState
from ..foundation import toml
from ..foundation.gitio import Git, Pathspec
from ..registries.trees import Tree

TABLE = "identity"
LOCATION = f"{REGISTRIES_FILE}#identity.baseline"
TESSERA_DIR = ".tessera"
ATTRIBUTES = Pathspec(":(top,glob)**/.gitattributes")
LITERAL = ":(top,literal)"
STAGED = "staged"
WORKTREE = "worktree"
"""The read point of a staged or a working tree whose own change the advance crosses (`read_point`)."""


@dataclass(frozen=True)
class Baseline:
    """The identity baseline a judgement reads: `declared`, the commit the configuration names; `effective`, that
    commit advanced across the commits it crosses (`crossed`); `read_at`, the read point, `effective` or the kind of
    the judged tree (`staged`, `worktree`) when that tree's own change is crossed."""

    declared: str
    effective: str
    read_at: str
    descent: Descent | None = field(default=None, compare=False, repr=False)
    """The listing of `effective..<the judged tree's commit>` the read point was found with, None when none was read:
    the ancestry of `effective` a judgement asks, answered with no process of its own (`Descent`)."""

    def to_json(self) -> dict[str, str]:
        return {"declared": self.declared, "effective": self.effective, "read_at": self.read_at}


def plain(data: bytes | None) -> dict[str, Any]:
    """A configuration file read as plain TOML; an absent or unparsable one reads empty."""
    if data is None:
        return {}
    try:
        return toml.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return {}


def _table(document: dict[str, Any], *keys: str) -> dict[str, Any]:
    node: Any = document
    for key in keys:
        node = node.get(key) if isinstance(node, dict) else None
    return node if isinstance(node, dict) else {}


def storages(registries: dict[str, Any]) -> dict[str, Any]:
    """Each Registry's storage declaration by key, `[registries.<key>.storage]` read as plain TOML."""
    return {key: decl.get("storage") for key, decl in _table(registries, "registries").items()
            if isinstance(decl, dict) and "storage" in decl}


def node_keys(contents: dict[str, bytes | None]) -> dict[str, Any]:
    """What the nodes of every document depend on in a configuration, read as plain TOML as `E-CHECK-BUMP` reads it
    (UGD-7.1): the Registry set by key and prefix, `[global]`, `citations.exclude`, each Registry's Document form and
    each storage declaration. A configuration-only step that leaves these equal changes no citing line and no node
    (ADR-6.2, carried over a bump)."""
    registries = plain(contents.get(REGISTRIES_FILE))
    declared = {key: decl for key, decl in _table(registries, "registries").items() if isinstance(decl, dict)}
    return {"registries": {key: decl.get("prefix") for key, decl in declared.items()},
            "forms": {key: decl.get("document") for key, decl in declared.items()},
            "storage": storages(registries),
            "global": _table(registries, "global"),
            "exclude": _table(registries, "citations").get("exclude")}


def declared_of(document: dict[str, Any]) -> tuple[str | None, str | None]:
    """`[identity] baseline` and `[identity] vouched` of a configuration file read as plain TOML, each None when
    absent."""
    identity = _table(document, TABLE)
    baseline, vouched = identity.get("baseline"), identity.get("vouched")
    return (baseline if isinstance(baseline, str) else None, vouched if isinstance(vouched, str) else None)


def declared_in(contents: dict[str, bytes | None]) -> tuple[str | None, str | None]:
    return declared_of(plain(contents.get(REGISTRIES_FILE)))


def contents_at(git: Git, commit: str) -> dict[str, bytes | None]:
    spec = f"{commit}:{REGISTRIES_FILE}"
    return {REGISTRIES_FILE: git.read_paths([spec])[spec]}


def judged_paths(git: Git, commit: str) -> tuple[str, ...]:
    """The judged paths as the configuration at `commit` declares them (ADR-6.2), as pathspecs: every Registry's
    storage path, a directory Registry's folder and a File registry's file, and the Global
    registry's files; everything under `.tessera/`; and every `.gitattributes` file, wherever it stands."""
    registries = plain(contents_at(git, commit)[REGISTRIES_FILE])
    paths = {where["path"] for where in storages(registries).values()
             if isinstance(where, dict) and isinstance(where.get("path"), str)}
    files = _table(registries, "global").get("files")
    if isinstance(files, list):
        paths |= {path for path in files if isinstance(path, str)}
    return (*(Pathspec(f"{LITERAL}{path}") for path in (*sorted(paths), TESSERA_DIR)), ATTRIBUTES)


def _chain_after(git: Git, start: str, tip: str) -> list[str] | None:
    """The commits of `tip`'s first-parent chain after `start`, oldest first; None when `start` is not on that chain."""
    if start == tip:
        return []
    chain = git.check("rev-list", "--first-parent", "--reverse", tip, f"^{start}").text.split()
    if not chain:
        return None
    parents = git.check("rev-list", "--parents", "-n", "1", chain[0]).text.split()
    return chain if len(parents) > 1 and parents[1] == start else None


def configuration_only(changed: set[str], specs: tuple[str, ...]) -> bool:
    """Whether the judged paths among `changed` are the configuration file alone, the files beside it outside every
    judged path `specs` names (RUL-213.2): a file outside the judged paths holds a Citation's line, never its
    meaning."""
    return {path for path in changed if _judged(path, specs)} == {REGISTRIES_FILE}


def crossed(git: Git, commit: str, parent: str, specs: tuple[str, ...]) -> bool:
    """Whether a step from `parent` to `commit` that changes a judged path is crossed all the same (ADR-6.2, RUL-213.2):
    of the judged paths `specs` names, it changes the configuration file alone, and leaves the node keys equal
    (`node_keys`): the commit that declares an identity baseline, a bump, or a policy change, each with any file
    outside the judged paths beside it."""
    out = git.check("diff-tree", "--no-commit-id", "--name-only", "--no-renames", "-r", "-z", parent, commit).stdout
    changed = {raw.decode("utf-8", "surrogateescape") for raw in out.split(b"\0") if raw}
    return (configuration_only(changed, specs)
            and node_keys(contents_at(git, commit)) == node_keys(contents_at(git, parent)))


@dataclass(frozen=True)
class Descent:
    """The commits of `start..tip`, read in one `git rev-list --parents` (ADR-6.2, the ancestry of C): `parents`, each
    commit `tip` reaches and `start` does not, by its parents; `descendants`, those that have `start` as an ancestor,
    exactly what `git rev-list --ancestry-path start..tip` lists. A parent outside the range is `start` or one of its
    ancestors, which `start` descends from in turn only when it is `start` itself; so a commit of the range descends from
    `start` exactly when one of its parents is `start` or a descendant, which the listing alone decides."""

    start: str
    tip: str
    parents: dict[str, list[str]]
    descendants: frozenset[str]

    @classmethod
    def read(cls, git: Git, start: str, tip: str) -> Descent:
        parents: dict[str, list[str]] = {}
        children: dict[str, list[str]] = {}
        for line in git.check("rev-list", "--parents", f"{start}..{tip}").text.splitlines():
            commit, *above = line.split()
            parents[commit] = above
            for parent in above:
                children.setdefault(parent, []).append(commit)
        descendants: set[str] = set()
        pending = list(children.get(start, ()))
        while pending:
            commit = pending.pop()
            if commit not in descendants:
                descendants.add(commit)
                pending.extend(children.get(commit, ()))
        return cls(start, tip, parents, frozenset(descendants))

    def descends(self, commit: str) -> bool | None:
        """Whether `start` is an ancestor of `commit`: True for a commit of the range that descends from it, False for
        one that does not; None for a commit outside the range, which the listing does not decide."""
        if commit in self.descendants:
            return True
        return False if commit in self.parents else None


class Advance:
    """The commits of `declared..tip` the advance reads (ADR-6.2), each judged only once the walk reaches it, so its
    cost grows with the commits it crosses before the first it stops at, never with all of history since
    `declared`."""

    def __init__(self, git: Git, declared: str, tip: str):
        self.git = git
        self.descent = Descent.read(git, declared, tip)
        self.parents = self.descent.parents
        self.descendants = self.descent.descendants
        self.paths = judged_paths(git, declared)
        self.touching = frozenset(git.check("rev-list", "--full-history", "--no-merges", f"{declared}..{tip}", "--",
                                            *self.paths).text.split())

    def stops(self, commit: str) -> bool:
        """Whether the advance stops at `commit`: it is no descendant of `declared` (outside `git rev-list
        --ancestry-path`), or, read against one of its parents, it changes a judged path and is not `crossed` there."""
        if commit not in self.descendants:
            return True
        above = self.parents[commit]
        if len(above) == 1:
            return commit in self.touching and not crossed(self.git, commit, above[0], self.paths)
        for parent in above:
            changed = self.git.check("diff-tree", "--no-commit-id", "--name-only", "-r", "-z", parent, commit, "--",
                                     *self.paths).stdout
            if changed.strip(b"\0") and not crossed(self.git, commit, parent, self.paths):
                return True
        return False

    def crossed(self, chain: list[str]) -> list[str]:
        """The commits of `chain`, a first-parent chain after `declared` oldest first, up to the first that brings a
        commit the advance stops at, a merge's branches included."""
        reached: set[str] = set()
        out: list[str] = []
        for chain_commit in chain:
            pending = [chain_commit]
            while pending:
                commit = pending.pop()
                if commit not in self.parents or commit in reached:
                    continue
                if self.stops(commit):
                    return out
                reached.add(commit)
                pending.extend(self.parents[commit])
            out.append(chain_commit)
        return out


def effective(git: Git, declared: str, desired: str | None, judged: str | None) -> str:
    """The effective identity baseline C (ADR-6.2): the newest commit of the first-parent history from `declared` to
    `desired`, the Desired state's commit, that is an ancestor of `judged`, the Judged tree's commit, and such that every
    commit reachable from it and not from `declared`, a merge's branches included, is a descendant of `declared` and,
    read against every one of its parents, changes no judged path or is `crossed` (`Advance`); `declared` itself when
    no commit after it qualifies. Every candidate is a commit of `desired`'s first-parent chain, so when `judged` is
    `desired` the newest is C with no ancestry asked."""
    if desired is None or judged is None:
        return declared
    chain = _chain_after(git, declared, desired)
    if not chain:
        return declared
    candidates = Advance(git, declared, desired).crossed(chain)
    if judged == desired:
        return candidates[-1] if candidates else declared
    low, high = 0, len(candidates)
    while low < high:
        middle = (low + high) // 2
        if git.is_ancestor(candidates[middle], judged):
            low = middle + 1
        else:
            high = middle
    return candidates[low - 1] if low else declared


def _judged(path: str, specs: tuple[str, ...]) -> bool:
    """Whether a repository path is matched by one of `judged_paths`'s pathspecs."""
    for spec in specs:
        if spec == ATTRIBUTES:
            if path.rsplit("/", 1)[-1] == ".gitattributes":
                return True
        else:
            where = spec[len(LITERAL):]
            if path == where or path.startswith(where + "/"):
                return True
    return False


def _reached(git: Git, start: str, tip: str) -> tuple[bool, Descent | None]:
    """Whether `tip` is reached from `start` by steps the advance crosses (ADR-6.2): `start` is on `tip`'s first-parent
    chain, and the advance crosses every commit of `start..tip` (`Advance`); and the listing of `start..tip` it read,
    None when it read none."""
    if tip == start:
        return True, None
    chain = _chain_after(git, start, tip)
    if chain is None:
        return False, None
    advance = Advance(git, start, tip)
    return advance.crossed(chain) == chain, advance.descent


def read_point(git: Git, start: str, tree: Tree) -> str:
    """The read point of the effective identity baseline `start` in `tree` (ADR-6.2, carried over a bump): the judged
    tree itself whenever steps the advance crosses reach it from `start` (`reaches`), a commit by its id, a staged or
    working tree by its kind, its own change against `HEAD` touching no judged path or, of the judged paths, the
    configuration file alone with the node keys equal (`configuration_only`); else `start`. A read point whose
    configuration this build does not read covers nothing (RUL-213.8)."""
    return _read_point(git, start, tree)[0]


def _read_point(git: Git, start: str, tree: Tree) -> tuple[str, Descent | None]:
    """`read_point`, and the listing of `start..<tree's commit>` it read, None when it read none."""
    if tree.commit is None or tree.commit == start and tree.kind == "commit":
        return start, None
    reached, descent = _reached(git, start, tree.commit)
    return _point(git, start, tree) if reached else start, descent


def _point(git: Git, start: str, tree: Tree) -> str:
    """The read point of a tree whose commit `start` reaches: the commit itself, or a staged or working tree by its
    kind when its own change is crossed; else `start`."""
    if tree.kind == "commit":
        return tree.commit
    cached = ["--cached"] if tree.kind == "index" else []
    changed = {raw.decode("utf-8", "surrogateescape") for raw in git.check(
        "diff-index", "--name-only", "--no-renames", "-z", *cached, tree.commit).stdout.split(b"\0") if raw}
    if tree.kind == "worktree":
        changed |= set(tree.overlay)
    specs = judged_paths(git, start)
    if any(_judged(path, specs) for path in changed) and not (
            configuration_only(changed, specs)
            and node_keys(tree.read_many([REGISTRIES_FILE])) == node_keys(contents_at(git, tree.commit))):
        return start
    return STAGED if tree.kind == "index" else WORKTREE


def locate(git: Git, state: DesiredState, tree: Tree) -> Baseline | None:
    """The identity baseline `tree` is judged under: the Desired state's declared one, advanced (`effective`) and read
    at its read point (`read_point`); None when the configuration declares none."""
    if state.baseline is None:
        return None
    start = effective(git, state.baseline, state.coordinate, tree.commit)
    point, descent = _read_point(git, start, tree)
    return Baseline(state.baseline, start, point, descent)


def declared_baselines(git: Git, desired: str) -> list[str]:
    """Every value `[identity] baseline` held on the default branch's first-parent history to `desired`, newest
    declaration first, each once: the earlier identity baselines a line credited to another boundary is attributed
    under (ADR-6.2, the merge case)."""
    commits = git.first_parent_changes(desired, REGISTRIES_FILE)
    found = git.read_paths([f"{commit}:{REGISTRIES_FILE}" for commit in commits])
    out: list[str] = []
    for commit in commits:
        value, _ = declared_in({REGISTRIES_FILE: found[f"{commit}:{REGISTRIES_FILE}"]})
        if value is not None and value not in out:
            out.append(value)
    return out
