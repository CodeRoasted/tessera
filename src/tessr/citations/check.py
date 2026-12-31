"""`tessr check`: the gate. Six arms over one judged tree, every defect reported,
one verdict per citation, never a warning.

- **C1 configuration**: the judged tree's `.tessera/` files (for `--tree default`, the desired state), then
  the desired state the other arms judge with (the default branch's configuration governs; a
  configuration change takes effect once it lands). A defect that leaves the configuration unreadable (a
  syntax error, a schema defect, an absent file) stops the run after C1.
- **Full history is required**: in a shallow repository (git's own test) the run exits 2
  (`E-CHECK-SHALLOW`) before any arm, for every tree, so the verdict never depends on which citations need history.
  A repository that is not shallow but holds `info/grafts` is judged, and C2 and C4 refuse what the grafts hide.
- **The ledger is required**: every declared registry's ledger as last fetched; an absent ref exits 2
  (`E-CHECK-LEDGER`) before any arm judges a citation, unless the ledgers were fetched (another declared registry's
  ledger is present, local mode, or the run's own fetch found the ledger absent on the remote) and the ledger's
  projection, the initial commit convergence would write on this tree, decides everything the tree gives it
  (`project`): it is then judged against that projection, and the stamp says so.
- **C2 entries**: every ledger row's state (`E-ENTRY-UNBOUND`, `E-RESOLVE-SHALLOW`), every file name
  (`E-FORM-NAME`, `E-FORM-PORTABLE`, `E-ENTRY-NAME`), every form rule of a resolving entry (`E-FORM-ANCHOR`,
  `E-FORM-LABEL`) and of a file registry's file (`E-FORM-ROWS`).
- **C3 unregistered**: every candidate (file or row) no ledger row resolves to, refused in the staged tree
  and in a commit, allowed in the working tree (unfinished).
- **C4 citations**: every citation of the scope; a citation with
  segments that resolved where its line was introduced is judged by the identity judge
  (`identity.CitationJudge`), never re-implemented here. A citation of an entry whose document holds form
  errors gets no verdict: the form error is that defect's one error, as for an unbound entry. A citation from a
  place the cited registry's cite-from policy does not admit (for a temporary registry declaring none,
  anywhere outside every temporary registry's entries: rooting) is `E-CITE-FROM`, refused in the staged
  tree and in a commit, allowed in the working tree. History's citations (`citations.history`) are judged apart and
  never a finding: each is listed with the code it would have had.
- **C5 links**: every relative markdown link of the scope lands, its target path and its anchor (`links`), in every
  tree, less the links written in history or in the files of a registry declaring `check_links = false`, read with
  the configuration C2-C4 use (`E-LINK-TARGET`, `E-LINK-ANCHOR`).
- **C6 shapes**: every resolving entry of every registry declaring an entry shape, read through its form, and
  each such registry's entry count; refused in the staged tree and in a commit, allowed in the working tree
  (unfinished), with the configuration C2-C4 use: sections, fields, the line, byte and section caps, an old entry's
  raised to its size at the baseline under `enforce = "new"`, and the entry count (`E-SHAPE-SECTION`, `E-SHAPE-FIELD`,
  `E-SHAPE-LINES`, `E-SHAPE-BYTES`, `E-SHAPE-SECTIONS`, `E-SHAPE-COUNT`).

The ignore list (`ignore`): the default branch's list intersected with the judged tree's (the judged tree's
own when the tree differs from the default branch's commit only at the list) removes the findings its entries name
from the errors, each listed with its reason; an entry of the
judged tree's list whose finding the tree holds fewer times than its count is `E-IGNORE-STALE`. The judged tree's
list is validated with C1.

`--changed` gives the full verdict's errors less the old ones (ADR-8.2): those located in no changed file that the
check of the base, `HEAD` (the staged and working trees) or the first parent (a commit), gives too. It judges what the
change can have affected, and the base only when a finding stands outside the changed files (`caused`)."""

from __future__ import annotations

import copy
import hashlib
import os
import posixpath
import re
from collections import Counter
from dataclasses import dataclass, field, replace
from functools import cached_property, partial
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Protocol

from .. import quantity
from ..config.config import (CANDIDATES_ALL, CANDIDATES_NUMBERED, DIRECTORY, DURABLE, GLOBAL_KEY, GLOBAL_PREFIX, GlobalRegistry, PATTERN_LISTS, REWRITTEN_LISTS,
                             REGISTRIES_FILE, SCHEMA_VERSION, UNREGISTERED,
                             DesiredAbsent, DesiredElsewhere, DesiredNewer, DesiredRefused, DesiredState, Registry, head_pointers,
                             cleared_on, first_committed, half_move, head_in_next, head_ref, recorded_head, bump_in_flight, format_context,
                             in_hook, load_desired, locate_coordinate, DefaultUnlocated, fetch_and_record_next,
                             worktree_files,
                             readable_at, reads_schema, registries_at, rewrite_prefix, rules_changed_since, state_from, unreadable, untracked_links,
                             validate_documents, validate_worktree, worktree_pointers)
from ..config import detect, wildmatch
from ..config.template import DEFAULT_TEMPLATE, NUMBERED, REFUSED, Folded
from ..documents import address as grammar
from ..documents.forms import MIGRATED_PAIRS, MISSING_LABEL, outline, supported_pair
from ..documents.markdown import MAX_DEPTH
from ..documents.rows import HEADING as HEADING_ROWS, LOCATOR_MARK, TABLE, TEXT_KEY, FileRow
from ..documents.shapes import (DRAFT_ADOPTED, DRAFT_FILLED, EntryFacts, Finding, Shape, Sizes, judge_caps, judge_entry,
                                judge_row_bytes, shape_of, tightens)
from ..foundation import clonefiles, leftout, ownfiles, toml
from ..foundation.errors import (EXIT_ENVIRONMENT, EXIT_OK, EXIT_REFUSED, NOWHERE, AfterFetch, Blank, Diagnostic,
                                 Rewrite, TesseraError, adoption, branch_in_next, command, file_in_next, files_in_next,
                                 in_next, is_utf8, key_in_next, listed_in_next, literal, name_in_next, operand,
                                 place_in_next, quoted, renaming, title_in_next)
from ..foundation.gitio import Git, failed, kept_property
from ..foundation.landing import after_fetch, changes as index_changes, commit_staged, land, named_file, stage, under_way
from ..foundation.runtime import held_clone_id
from ..foundation.wire import FETCH_NEXT, build_digest, count_next, above_view as above_view_words, moved_file, wrapped_finding
from ..registries import history, ledger
from . import horizon
from ..registries.adoption import (adoptable_unregistered, moved_documents, name_notice, numbered_off_template, off_template, off_template_error, portability_error, removed_number_error,
                                  renaming_next, storage_changes, unread_next)
from ..registries.allocator import LedgerLost
from ..registries.granting import Given, Places, Removal, following
from ..registries.converge import (Evidence, Initial, adoption_base, count_word, form_name_error, initial, listed, prefix_error,
                                   prefix_guards, prefix_refusals, removal_next, cleared_counter, absent_evidence,
                                   absent_refusal, grantless_projection, landed_instead, never_granted)
from ..registries import drafted, moves as moving
from ..registries.drafted import lines_of as drafted_lines
from ..registries.adoption import owning_registry
from ..registries.changed_names import ChangedNames, changed_names
from ..registries.converge import landed as landed_numbers, records, taken_message, taken_next, taken_over
from ..registries.drafts import Draft, choices, given, granted_all as granted_drafts, stated as stated_drafts
from ..registries.entries import (BOUND, FOLLOWED, PENDING, answered_again, declared_place, recorded_at, RELEASED, RELINKED, REMOVED, RETIRED, SHALLOW, UNBOUND, EntryState, Judgement, judge, judge_all,
                                  final_removals, landed_removals, released_error, admitted, removal_admitted, citers, landed_clause, landed_pending, pending_next, places, removed_error, removing_commit, shallow_error,
                                  restorable, sole_candidate, unbound_error)
from ..registries.index import UNREAD_NODES, DerivedIndex
from ..registries.kept_places import LastTitles, Retitled, SecondDocument, in_index, own_number, relink_or_own, unrepeated
from ..registries.mapped import with_drafts
from ..registries.names import (Creation, NamesJudgement, changed_entries, default_declared, judge_names,
                                name_errors, name_key, named_by_number, projected_only)
from ..registries.trees import (DEFAULT, CommitTree, IndexTree, Tree, by_prefix, head_commit, merge_heads, open_tree,
                                parse_raw, shallow_short_of, WorktreeTree)
from . import baseline as baselines, identity, ignore, naming, released, rollout, scopes as foreign_scopes, suggestions
from .citations import (BINARY_PROBE, TESSERA_DIR, Citation, CitationTable, Conflict, ForeignCitation, NameCitation, Refused, Width, citation_table,
                        other_width, scan_bytes, token_pattern)
from .directives import FIXTURE_CLAUSE, NUMBERING_CLAUSE, REASON_NEXT, UNUSED_NEXT, Directive
from .held import Held
from .links import Untracked, judge_links, unjudged
from .rewritten import Rewriting, Told
from .resolution import (above_view, above_view_after, above_view_before, above_view_found,
                         above_view_fresh, claim, fetched_unknown, former_reading, hop_title, listing_debt, refetch,
                         superseded_by, uncommitted, unknown_expected, unknown_message, unknown_next, vacant_found, vacant_next)

ARMS = ("C1", "C2", "C3", "C4", "C5", "C6")
UNFINISHED_CODES = frozenset({"E-ENTRY-UNREGISTERED", "E-NAME-UNREGISTERED", "E-SHAPE-SECTION", "E-SHAPE-FIELD",
                            "E-SHAPE-LINES", "E-SHAPE-BYTES", "E-SHAPE-SECTIONS", "E-SHAPE-COUNT", "E-CITE-FROM", "E-CITE-PROVISIONAL",
                            "E-CITE-NAME-RETIRED", "E-MOVES-DRAFTING"})
"""The findings the working tree allows while it drafts and a staged tree or a commit refuses (ADR-8.2): C3's, C6's,
`E-CITE-FROM`, `E-CITE-PROVISIONAL`, `E-CITE-NAME-RETIRED` and `E-MOVES-DRAFTING` (ADR-34.2.9). The working tree judges
them as the staged tree does, and lists them apart (`Outcome.unfinished`)."""
DEFAULT_SOURCE = "default"
TREE_SOURCE = "tree"
UNREADABLE = ("E-CONFIG-SYNTAX", "E-CONFIG-SCHEMA", "E-CONFIG-SOURCE")
SEGMENTS_LISTED = 20
LINEAGE_CODES = ("E-CITE-STALE", "E-CITE-IDENTITY", "E-CITE-DROPPED", "E-CITE-HISTORY")
"""The lineage verdicts: a commit whose check gives one to a Citation with segments outside history, ignored or
not, verifies as no identity baseline (ADR-6.2, UGD-7.1)."""
BASELINE_NEXT = "name a commit whose check, in JSON, names it as baseline_candidate: tessr check --tree <commit> --json"
RESOLVING_CODES = ("E-CITE-STALE", "E-CITE-IDENTITY")
ROUTED = "routed"
REFUSED_FORM = "E-CITE-SECTION"
"""The verdict of a Citation of a section of an Entry whose form is refused that no node, or two, of the form's still
readable nodes hold (ADR-8.2): `E-CITE-SECTION`, its message naming the refusal (`RefusedForm.error`)."""
REFUSED_STATES = {RELEASED: "E-CITE-RELEASED", REMOVED: "E-CITE-REMOVED", PENDING: "E-CITE-PENDING"}


@dataclass(frozen=True)
class Bump:
    """A schema bump judged by the judged tree's own configuration (UGD-7.1): the judged tree's kind
    (`staged`, `worktree` or `commit`, never the `--tree` argument as typed), the default branch's schema, and
    the schema this tool reads."""

    tree: str
    default_schema: int
    tool_schema: int

    def to_json(self) -> dict[str, Any]:
        return {"source": TREE_SOURCE, "tree": self.tree, "default_schema": self.default_schema,
                "tool_schema": self.tool_schema}


CAP_RAISED = re.compile(r", or raise (?:its )?max_\w+ in \[registries\.[^\]]+\.shape\]\Z")
"""The second way out in the `next:` of an Entry or a section over its cap (`shapes.judge_caps`), which a bump may not
carry (`E-CHECK-BUMP`): left out while one waits to land (ADR-8.2)."""


@dataclass(frozen=True)
class Relocation:
    """A relocation judged by the judged tree's own configuration (UGD-7.1): the judged tree's kind and the keys
    of the registries whose storage path, kind, template or `candidates` it changes."""

    tree: str
    relocates: tuple[str, ...]
    recandidates: tuple[str, ...] = ()
    """The keys of `relocates` whose `candidates` it changes (ADR-8.2): such a change moves no file, so the files it
    puts in or out of the Registry are no changed path, and `--changed` judges as the full check does."""

    def to_json(self) -> dict[str, Any]:
        return {"source": TREE_SOURCE, "tree": self.tree, "relocates": list(self.relocates)}


@dataclass(frozen=True)
class Declaration:
    """A declaration judged by the judged tree's own configuration (UGD-7.1, ADR-23.2.6): the judged tree's kind, the
    keys of the registries it adds (the global registry's among them when it adds that registry), of those whose
    title, names or description it edits, and of those it removes; and each edited registry's primary name, the first
    of its `names`, as the desired state declares it and as the judged tree does, where the two differ (a rename,
    ADR-23.2.6)."""

    tree: str
    declares: tuple[str, ...]
    edits: tuple[str, ...] = ()
    removes: tuple[str, ...] = ()
    renames: tuple[tuple[str, str], ...] = ()
    redeclares: tuple[str, ...] = ()
    """The registries it keeps, under their key and prefix, that hold no Entry and whose storage, forms, shape or
    `check_links` it changes (ADR-8.2, `redeclared_keys`)."""
    first: bool = False
    """Whether it is the first configuration, the default branch holding none (ADR-8.2): every Registry it declares is
    judged as its initialisation, the fetch shown or not, since no Ledger exists before it lands."""

    @property
    def keys(self) -> tuple[str, ...]:
        return (*self.declares, *self.redeclares, *self.edits, *self.removes)

    def to_json(self) -> dict[str, Any]:
        return {"source": TREE_SOURCE, "tree": self.tree, "declares": list(self.declares),
                "redeclares": list(self.redeclares), "edits": list(self.edits), "removes": list(self.removes)}


@dataclass(frozen=True)
class Reform:
    """A form change judged by the judged tree's own configuration (ADR-8.2, UGD-7.1): the judged tree's kind and the
    keys of the registries it keeps whose Document form or Row form it changes."""

    tree: str
    reforms: tuple[str, ...]

    def to_json(self) -> dict[str, Any]:
        return {"source": TREE_SOURCE, "tree": self.tree, "reforms": list(self.reforms)}


@dataclass(frozen=True)
class Unlocated:
    """A read's tree judged by its own configuration where the default branch's commit cannot be located in remote mode
    (`DefaultUnlocated`, ADR-1.2 as amended on 2026-12-17): the judged tree's kind and `next`, the fetch and the record of
    the default branch (`fetch_and_record_next`). It names no default branch and no commit of one."""

    tree: str
    next: str

    def to_json(self) -> dict[str, Any]:
        return {"source": TREE_SOURCE, "tree": self.tree, "default_branch": None, "next": self.next}


Form = Bump | Relocation | Declaration | Reform | Unlocated
"""What makes a tree judged with its own configuration (UGD-7.1): one kind of structural change `check` judges, or a
read where the default branch cannot be located."""


def worktree_differs(git: Git, commit: str, ignore_list: bool = False) -> list[str]:
    """The working tree's `.tessera/` files the verb reads from `commit` whose bytes differ from `commit`'s, in byte
    order (UGD-7.1): the configuration's files for every verb, and with `ignore_list`, `check`'s, which reads the
    default branch's ignore list beside the tree's, `.tessera/ignore.toml` too. The moves file, read from the Judged
    tree only, is never one."""
    labels = (REGISTRIES_FILE, ignore.IGNORE_FILE) if ignore_list else (REGISTRIES_FILE,)
    committed = git.read_paths([f"{commit}:{label}" for label in labels])
    differs = []
    for label in sorted(labels, key=lambda label: label.encode("utf-8")):
        if ownfiles.held(git.worktree, label) != committed[f"{commit}:{label}"]:
            differs.append(label)
    return differs


def default_configuration(git: Git, state: DesiredState, ignore_list: bool = False, **reads: str) -> dict[str, Any]:
    """The configuration line's default form (UGD-7.1): the desired state's commit and its default branch as this
    clone holds it (`branch`, `<remote>/<branch>` in remote mode), which a changed `.tessera/registries.toml` names as
    where it takes effect once it lands (ADR-32.2.11), the working-tree files the
    verb reads from it that differ from it (`worktree_differs`, `ignore_list` for `check`), and `reads`, what else the
    verb read from the working tree (`target`, `registry_from`)."""
    return {"source": DEFAULT_SOURCE, "commit": state.coordinate, "branch": state.default_ref,
            "worktree_differs": worktree_differs(git, state.coordinate, ignore_list), **reads}


def selected_configuration(git: Git, state: DesiredState, form: Form | None,
                           ignore_list: bool = False) -> dict[str, Any]:
    """The configuration `check`'s selection judged with (UGD-7.1): the judged tree's own form, or the default, which
    with `ignore_list`, `check`'s own line, names a changed `.tessera/ignore.toml` too; and the keys it read from the
    judged tree as tightenings (`tightened`, ADR-8.2), when there are any. An outcome-only change keeps the default
    form, its differs clause naming the configuration (AC-141)."""
    selected = form.to_json() if form is not None else default_configuration(git, state, ignore_list)
    if not state.tightened:
        return selected
    return {"tree": state.tightened_by, **selected, "tightened": list(state.tightened)}


@dataclass(frozen=True)
class Snapshot:
    """The judged tree one judgement read, the stamp it computed and the configuration that judged it (ADR-26.2.8): a
    lazy fetch's second judgement reads the tree again, never the disk, so it judges the bytes the first read under
    the first's stamp, the working tree as it was when the run started."""

    tree: Tree
    coordinate: dict[str, Any]
    state: DesiredState
    view: dict[str, str] | None = None
    """Every ref of the ledger view the judgement read (`LedgerView.view`), None when it read none: a lazy fetch that
    leaves it equal moved nothing the judgement read, and is judged no second time."""
    scopes: dict[str, str | None] = field(default_factory=dict)
    """Each foreign scope the judgement cited, by the coordinate of its store it read (`scopes.coordinate`, ADR-33.2.4),
    None for one never fetched: a lazy fetch that leaves each equal moved nothing of them."""
    reach: "Reach | None" = None
    """What the judgement read before its citations: a second one of the same tree in the same request reads it no second
    time."""


STATED = "stated"
"""`Outcome.fetched` of a run told the ledgers were just fetched (`check --fetched`)."""
FETCHED_BY_RUN = "run"
"""`Outcome.fetched` of a second judgement, after the lazy fetch of the run (ADR-26.2.8)."""
FETCHED_EARLIER = "earlier"
"""`Outcome.fetched` of a run whose view lacks a declared Ledger for which the clone's last fetch answers
(`Reach.earlier`, ADR-22.2.5)."""


@dataclass
class Outcome:
    coordinate: dict[str, Any]
    ledgers: dict[str, str | None]
    errors: list[Diagnostic]
    arms_run: list[str]
    configuration: dict[str, Any] | None = None
    projected: dict[str, Initial | Creation] = field(default_factory=dict)
    history: list[dict[str, Any]] | None = None
    ignored: list[ignore.Ignored] | None = None
    ignore_list: str | None = None
    tokens: dict[str, Citation] = field(default_factory=dict)
    """The citation table's tokens by location (`<path>:<line>:<col>`): every citation and zero-padded lookalike of
    the table judged, before any scope restricts it. An error located at a token's first character covers that token
    (AC-224); empty when the run stopped before the table was built."""
    drafts: dict[str, Any] | None = None
    """The draft notice (RUL-153, ADR-34.2.9): `{"branch", "count", "acts"}`, the branch other than the
    default that `HEAD` names while the staged tree is judged, the drafts that tree holds, counted rather than refused,
    and the drafted acts it reads as made that the Default branch's tree does not hold (`branch_acts`); `"ends"`, the
    `next:` of the commit that deletes the line `drafting` `HEAD`'s tree holds with no draft left to grant
    (ADR-34.2.11.3); None when it holds none of them, and for every other tree."""
    moves: dict[str, Any] | None = None
    """The move notice (ADR-5.2): `{"branch", "unfollowed", "default_branch"}`, the branch other than the default that
    `HEAD` names while the staged tree is judged, each entry a merge commit or a squash would leave unbound
    (`unfollowed`), and the default branch, told where it still holds the name one moves to; None when there is none,
    and for every other tree."""
    untracked_links: list[Untracked] | None = None
    """The links C5 left unjudged under `links.untracked`, in location order: a list whenever the
    configuration that judged declares the key, empty when it left none; None otherwise, and when C5 did not run."""
    baselines: dict[str, str | None] = field(default_factory=dict)
    """The baseline B of each registry the judging state declares `enforce = "new"` for (AC-180), by key:
    its commit, or None when the commit that set it is a root; empty when no registry declares it."""
    planned_shapes: list[Diagnostic] = field(default_factory=list)
    """`tessr fix`'s shape findings (ADR-8.2): C6 run on the working tree as a staged tree is judged,
    for the plan alone, never among `errors`; empty on every other run."""
    held_shapes: list[dict[str, Any]] = field(default_factory=list)
    """The shape notices (ADR-8.2, AC-160): `{"registry", "refuses"}` for each registry whose shape the staged tree
    edits without tightening it, and the entries its own shape will refuse once it lands; only on a branch other than
    the default, as the draft and move notices; empty otherwise."""
    name_notices: list[dict[str, Any]] = field(default_factory=list)
    """The name notices (ADR-5.2, `numbered_off_template`): one `name_notice` per file of a `"named"` storage whose
    name starts with a number its template does not name, in registry then path order; under `--changed`, those of
    the files it judges. Never a finding."""
    retitled: list[dict[str, str]] = field(default_factory=list)
    old_lines: list[dict[str, Any]] = field(default_factory=list)
    lines_again: list[dict[str, Any]] = field(default_factory=list)
    """The title notices (ADR-5.2, *A place keeps its Entry's document*): one item per Entry that keeps its document under
    a title the branch changed (`kept_places.Retitled`), in Registry then number order; under `--changed`, those of the
    files it judges. Never a finding; on the wire only when it holds one."""
    baseline_candidate: str | None = None
    """The judged commit, when it is a first-parent commit of the default branch that would verify as the identity
    baseline (UGD-7.1, `candidate`); None otherwise."""
    lineage: bool | None = None
    """Whether C4 gave a lineage verdict (`LINEAGE_CODES`) to a Citation of the judged tree, ignored or not; None when
    C4 did not run, or ran on the changed paths alone."""
    fetched: str | None = None
    """How fresh the ledgers judged against were, as the stamp says (ADR-26.2.8): `STATED` under `check --fetched`,
    `FETCHED_BY_RUN` after the run's own lazy fetch, `FETCHED_EARLIER` where the clone's last fetch answers for a
    Ledger the view lacks, None for the ledgers as last fetched."""
    snapshot: Snapshot | None = None
    """The tree this judgement read, its stamp and its configuration, for a second judgement after a lazy fetch; None
    when the run read no configuration (a shallow clone's refusal, an unreadable configuration), and never on the
    wire."""
    unfinished: list[Diagnostic] = field(default_factory=list)
    """The working tree's unfinished findings (ADR-8.2): the findings of `UNFINISHED_CODES` a staged tree of the same bytes
    refuses and the working tree allows, judged as the staged tree judges them, in the order of `errors`; never among
    `errors`, so they change no exit code. Empty for every other tree. On the wire only when it holds one."""
    horizon: list[dict[str, Any]] = field(default_factory=list)
    """What the move of the horizon the judged tree makes frees (`horizon.freed`, ADR-6.2), one item per notice; empty
    for a tree that moves none. On the wire only when it holds one."""
    debt: list[Diagnostic] | None = None
    """The findings counted as debt (ADR-7.2, ADR-8.2): a finding of C4 or C5 located in a file `citations.debt` lists,
    `DEBT_EXCEPT` aside, after the ignore list, in the order of `errors`; never among `errors`, so they change no exit
    code. Under `--changed`, those of the changed files alone, though every listed file is judged (AC-390). None when
    the configuration lists no debt; on the wire whenever it lists one."""
    debt_grown: dict[str, Any] | None = None
    missing: list[dict[str, str]] = field(default_factory=list)
    """Each projected Registry whose Ledger a landed number shows may be missing (`Projection.landed`), and the Global
    registry where a landed declaration of it has none (`_missing`), in key order. On the wire only when it holds one."""
    counted: Counted | None = None
    """What the numbers of names are in this judgement (`Reach.counted`): on the wire, `uncertain` in `projected`."""
    unobserved: bool = False
    """Whether the run stopped at `E-CHECK-LEDGER` because no declared Ledger of the view showed the ledgers were
    fetched (`STOP_UNFETCHED`), or because it shows that it lacks one (`Projection.lacks`): the run's own fetch is then an input of the verdict, so a lazy fetch that moved no ref
    judges again, never `as_fetched` (ADR-8.2). Never on the wire."""
    """The debt files whose debt the judged tree grows against its base (ADR-8.2, `debt_growth`): `{"base", "files"}`.
    None when there is no base or no debt; on the wire whenever it is not None, and never stored."""
    outcome_lists: str | None = None
    """The tree whose own outcome lists judged it, on an outcome-only change (ADR-8.2, AC-141): `worktree`, `staged` or
    `commit`; None, and absent from the wire, on every other judgement."""
    outcome_held: dict[str, Any] | None = None
    """The outcome notice (UGD-7.1.10.1): `{"lists", "next"}`, the outcome lists the judged tree changes beside other
    files, which the Default branch's lists judge until the configuration lands alone, and the landing that does it;
    None, and absent from the wire, on every other judgement."""
    foreign: foreign_scopes.Judged | None = None
    """The foreign Citations C4 judged (ADR-33.2.4), by scope: their verdicts and each scope's coordinate; None when C4
    did not run. On the wire as `scopes` and `unverified` only when a declared scope is cited, so an answer citing none
    is unchanged."""
    projected_rows: bool = False
    """Whether the verdict reads a declaring row as bound only through the global ledger's projected creation, the
    default branch's commit holding no row of that name while that branch declares the global registry
    (`projected_only`, ADR-23.2.6's window before the creation): the CLI door's lazy fetch then fetches the
    ledgers once and judges again. Never on the wire."""
    untracked_judged: list[str] = field(default_factory=list)
    """The untracked candidates whose citations C4 judged (ADR-26.2.17, `CitationTable.untracked_judged`), in path
    order, history included; empty when the run stopped before C4, and for every tree but the working tree. On the
    wire only when it holds a path, so an answer that judged none is unchanged."""

    directives: list[Directive] | None = None
    """The directives of the files C4 read (ADR-8.2), history's included, in path, line and column order, each with
    its reason and what it takes out; None when C4 did not run. On the wire as `directives` whenever C4 ran."""

    adopts: int = 0
    """The Unregistered candidates of the working tree the commit hook adopts before it judges, under
    `policy.adopt_on_commit` outside a schema bump (ADR-26.2.13): neither counted nor listed, as `check --propose` reads
    them; on the wire as `adopt`, `{"count"}`, only when it counts one."""

    rewritten: dict[str, Any] = field(default_factory=dict)
    """What the judgement of a rewritten work says beside its findings (`rewritten.Rewriting.notices`, ADR-6.2); on the
    wire only when it says something."""

    @property
    def findings_exit(self) -> int:
        """The findings' greatest exit code, the Unfinished ones aside: `tessr fix`'s, which keeps its own exit
        (ADR-26.2.13)."""
        return max((error.exit_code for error in self.errors), default=EXIT_OK)

    @property
    def exit(self) -> int:
        """`check`'s exit: its findings' (`findings_exit`); 1 for a working tree that holds no finding and an
        Unfinished finding, which a commit of the same bytes refuses (ADR-26.2.13): exit 0 only where it passes."""
        found = self.findings_exit
        return EXIT_REFUSED if found == EXIT_OK and self.unfinished else found

    def as_fetched(self) -> "Outcome":
        """This outcome as the judgement after a lazy fetch that moved nothing gives it (ADR-26.2.8): the inputs are
        the same, so the verdicts are, and only the texts that depend on whether the ledgers were just fetched change,
        each finding's to its after-fetch form (`Diagnostic.as_fetched`), the ignored and the unfinished ones included;
        the stamp says the run fetched. Not for an `unobserved` outcome, whose inputs the fetch itself changed."""
        return replace(self, errors=[error.as_fetched() for error in self.errors],
                       ignored=None if self.ignored is None else [replace(item, finding=item.finding.as_fetched())
                                                                  for item in self.ignored],
                       unfinished=[error.as_fetched() for error in self.unfinished],
                       debt=None if self.debt is None else [error.as_fetched() for error in self.debt],
                       fetched=FETCHED_BY_RUN)

    def to_json(self) -> dict[str, Any]:
        out = {"coordinate": self.coordinate, "ledgers": self.ledgers, "fetched": self.fetched,
               "errors": [error.to_json() for error in self.errors], "arms_run": self.arms_run, "exit": self.exit,
               "baseline_candidate": self.baseline_candidate}
        if self.configuration is not None:
            out["configuration"] = self.configuration
        if self.history is not None:
            out["history"] = self.history
        if self.ignored is not None:
            out["ignored"] = [item.to_json() for item in self.ignored]
            out["ignore_list"] = self.ignore_list
        if self.projected:
            projected = {key: {"counter": first.counter, "adopted": first.adopted,
                               **({"removed": first.removed} if isinstance(first, Initial) and first.removed else {}),
                               "commit": first.built.commit}
                         for key, first in sorted(self.projected.items())}
            out["projected"] = projected if self.counted is None else self.counted.marked(projected)
        if self.missing:
            out["missing"] = self.missing
        if self.untracked_links is not None:
            out["untracked_links"] = [item.to_json() for item in self.untracked_links]
        if self.drafts is not None:
            out["drafts"] = self.drafts
        if self.moves is not None:
            out["unfollowed"] = self.moves["unfollowed"]
            out["branch"] = self.moves["branch"]
            if any(item.get("held") for item in self.moves["unfollowed"]):
                out["default_branch"] = self.moves["default_branch"]
        if self.baselines:
            out["baselines"] = self.baselines
        if self.held_shapes:
            out["held_shapes"] = self.held_shapes
        if self.name_notices:
            out["name_notices"] = self.name_notices
        if self.retitled:
            out["retitled"] = self.retitled
        if self.old_lines:
            out["old_lines"] = self.old_lines
        if self.lines_again:
            out["lines_again"] = self.lines_again
        if self.untracked_judged:
            out["untracked_judged"] = self.untracked_judged
        if self.foreign is not None and self.foreign.views:
            out["scopes"] = self.foreign.scopes_json()
            out["unverified"] = [{"location": foreign_scopes.local_location(item.citation), "scope": item.citation.scope,
                                  "token": item.citation.written} for item in self.foreign.unverified]
        repairing = self.snapshot.state.repair if self.snapshot is not None else None
        if repairing is not None:
            out["repair"] = {"code": repairing.code, "key": repairing.key, "next": repairing.next}
        first = self.snapshot.state.first if self.snapshot is not None else None
        if first is not None:
            cleared, branch = self.snapshot.state.cleared, self.snapshot.state.default_branch
            out["first"] = {"next": first, **({"cleared": cleared} if cleared is not None else {}),
                            **({} if in_next(branch, "") else {"branch": branch})}
        if self.unfinished:
            out["unfinished"] = [error.to_json() for error in self.unfinished]
        if self.adopts:
            out["adopt"] = {"count": self.adopts}
        if self.directives is not None:
            out["directives"] = [directive.to_json() for directive in self.directives]
        if self.horizon:
            out["horizon"] = self.horizon
        if self.debt is not None:
            out["debt"] = [error.to_json() for error in self.debt]
        if self.debt_grown is not None:
            out["debt_grown"] = self.debt_grown
        if self.outcome_lists is not None:
            out["outcome_lists"] = self.outcome_lists
        if self.outcome_held is not None:
            out["outcome_held"] = self.outcome_held
        if self.rewritten:
            out["rewritten"] = self.rewritten
        return out


# -- the coordinate stamp -----------------------------------------------------------------------------

def stamp(git: Git, tree: Tree, state: DesiredState | None) -> dict[str, Any]:
    """Which tree an output describes: a commit, or `HEAD` plus the paths that differ from it (the staged tree:
    the index against `HEAD`; the working tree: tracked changes and the untracked files the judgement reads) and the
    digest of their sorted `<path>\\t<blob id>` lines. `state` is the configuration that judges the tree:
    of the untracked files, the judgement reads those of `.tessera/` and the candidates of its Registries' storage,
    drafts included, and no other, so an untracked file outside them is neither counted nor digested and two equal
    stamps mean two equal answers. None, no configuration judges it, and only `.tessera/` is read."""
    if tree.kind == "commit":
        return {"tree": "commit", "commit": tree.commit}
    zero = git.zero_oid()
    differ: dict[str, str] = {}
    if tree.kind == "index":
        if tree.commit is None:
            for record in git.check("ls-files", "-s", "-z").stdout.split(b"\0"):
                if record:
                    meta, _, path = record.partition(b"\t")
                    differ[path.decode("utf-8", "surrogateescape")] = meta.decode("ascii").split()[1]
        else:
            records = parse_raw(git.check("diff-index", "--cached", "--raw", "--no-renames", "--no-abbrev", "-z",
                                          tree.commit).stdout)
            differ = {record.path: record.new_blob for record in records}
    else:
        differ = worktree_differ(git, tree, state)
    lines = "".join(f"{path}\t{differ[path]}\n" for path in sorted(differ, key=lambda p: p.encode("utf-8", "surrogateescape")))
    digest = hashlib.sha256(lines.encode("utf-8", "surrogateescape")).hexdigest()[:12] if differ else None
    return {"tree": "staged" if tree.kind == "index" else "worktree", "head": tree.commit or zero,
            "differ": len(differ), "digest": digest}


def worktree_differ(git: Git, tree: Tree, state: DesiredState | None) -> dict[str, str]:
    """The working tree's paths that differ from `HEAD`, each with its blob id (the zero id for a path the tree holds
    no file of), as `stamp` digests them. The working tree is read once, here (ADR-26.2.8): the tracked
    paths are the index the tree lists and the modified paths it reads (`git diff-files`), the untracked ones its
    listing of `.tessera/` and of `state`'s Registries' storage, the paths `untracked_read` names, and each blob is
    the id of the bytes the tree reads and keeps, so every judgement of the tree judges the bytes this stamp names,
    never the disk again. An editor buffer counts where the judgement reads its path: a tracked one, one of those
    untracked files, the path `check --propose` writes. A path whose bytes equal `HEAD`'s, a file only touched or a
    buffer holding the committed text, differs in none."""
    zero = git.zero_oid()
    read = judged_folders(state)
    tree.list_under(read)
    untracked = {path for prefix in read for path in tree.untracked(prefix)}
    index = tree.index_entries()
    committed: dict[str, str] = {}
    staged: set[str] = set(index)
    if tree.commit is not None:
        records = parse_raw(git.check("diff-index", "--cached", "--raw", "--no-renames", "--no-abbrev", "-z",
                                      tree.commit).stdout)
        staged = {record.path for record in records}
        committed = {path: oid for path, (_, oid) in index.items() if path not in staged}
        committed.update((record.path, record.old_blob) for record in records if record.old_blob != zero)
    held = set(index) | set(committed) | untracked | ({tree.proposed} if tree.proposed is not None else set())
    paths = sorted(staged | tree.modified() | untracked | {path for path in tree.overlay if path in held})
    blobs = tree.committed_blobs(paths)
    differ = {path: blobs[path] or _link_blob(git, path) or zero for path in paths}
    return {path: oid for path, oid in differ.items() if oid != committed.get(path, zero)}


def _link_blob(git: Git, path: str) -> str | None:
    """The blob git would commit for a symbolic link the disk holds at `path`, its target's text, as the index holds
    one staged: a link is then told from a deleted path, which has the zero id; None for no link."""
    full = Path(git.worktree) / path
    return git.object_oid("blob", os.fsencode(clonefiles.target(full))) if clonefiles.is_link(full) else None


def unwritten(git: Git, tree: Tree, state: DesiredState | None, coordinate: dict[str, Any]) -> bool:
    """Whether the working tree is still the one `coordinate`, `tree`'s stamp, names: its stamp taken again on the
    working tree read afresh equals it, and the index holds the entries `tree` read (ADR-26.2.8). A lazy fetch's second
    judgement is answered only then, so a write made while the fetch ran, to a file or to the index, which reads
    beside the tree's own listing see, never reaches an answer stamped before it. A commit's tree never changes."""
    if tree.kind != "worktree":
        return True
    fresh = open_tree(git, tree.label, "")
    return stamp(git, fresh, state) == coordinate and fresh.index_entries() == tree.index_entries()


def untracked_read(state: DesiredState | None, untracked: Iterable[str]) -> set[str]:
    """Those of the working tree's `untracked` paths the judgement reads: the files of `.tessera/` and the
    candidates of the Registries' storage of `state`, the configuration that judges the tree; of `.tessera/` alone
    when none does. The stamp counts these, and the list-only rule compares them."""
    return {path for under in by_prefix(judged_folders(state), ((path, None) for path in untracked)).values()
            for path in under}


def judged_folders(state: DesiredState | None) -> list[str]:
    """`.tessera/` and the storage of each Registry of `state`, whose untracked files the judgement reads."""
    return [TESSERA_DIR, *(registry.path for registry in state.registries.values())] if state is not None else [TESSERA_DIR]


TESSERA_REFS = "refs/tessera/"
"""Where a clone holds every ref Tessera writes or fetches: the Ledgers, their reset refs and floors, its own and its
view of the remote's."""


@dataclass(frozen=True)
class Coordinate:
    """Everything one judgement of the working tree reads (ADR-34.2.11.1: the validation judges its tree once), each by
    its full id or the SHA-256 of its bytes, never a shortened form: two equal coordinates judge alike, so a request
    that judged one reuses that judgement while the coordinate stands (`judged_coordinate`).

    `build`, the build judging; `head`, `HEAD`'s commit and the ref it names, empty when detached; `index`, the index
    listing the tree read; `worktree`, the paths that differ from `HEAD` with the blob of the bytes the tree reads
    (`worktree_differ`), the Moves file's among them, read as the judgement reads it, from the tree's one listing;
    `configuration`, the bytes the judgement reads at the configuration file's path (`WorktreeTree.followed`, which
    opens the file whatever git's listing says, so a rewrite git does not list changes it), where the Desired state is
    located (`locate_coordinate`) and the remotes it reads;
    `ledgers`, every ref under `TESSERA_REFS`, and `refs` every other, as the request reads them (a plan's read of the
    remote overlaid, `gitio.overlaid`); `scopes`, each declared scope's store by every ref it holds, its tip and its
    Ledger heads."""

    build: str
    head: tuple[str | None, str]
    index: str
    worktree: str
    configuration: tuple[str | None, tuple[str, str, str, str], tuple[str, ...]]
    ledgers: tuple[tuple[str, str], ...]
    refs: tuple[tuple[str, str], ...]
    scopes: tuple[tuple[str, tuple[tuple[str, str], ...]], ...]


def judged_coordinate(git: Git, tree: WorktreeTree, state: DesiredState) -> Coordinate:
    """The coordinate (`Coordinate`) of `tree` judged by `state`: its index, its changed paths and its configuration
    file as `tree` read them, once, so the judgement of `tree` reads the bytes this coordinate names, from the same
    listing, never a second one; everything else read afresh."""
    named = git.run("symbolic-ref", "--quiet", "HEAD")
    listing = tree.index_listing()
    indexed = "".join(f"{path}\t{mode}\t{oid}\n" for path, (mode, oid) in sorted(listing.entries.items())) + "".join(
        f"{path}\tunmerged\n" for path in sorted(listing.unmerged))
    differ = worktree_differ(git, tree, state)
    changed = "".join(f"{path}\t{differ[path]}\n" for path in sorted(differ))
    refs = sorted(git.refs("refs/").items())
    stores = []
    for scope in sorted(state.scopes):
        path = foreign_scopes.store(git, scope)
        if clonefiles.is_file(path / "HEAD"):
            stores.append((scope, tuple(sorted(foreign_scopes.store_git(path).refs(*foreign_scopes.HELD).items()))))
    return Coordinate(
        build=build_digest(),
        head=(tree.commit, named.text.strip() if named.returncode == 0 else ""),
        index=_sha256(indexed.encode("utf-8", "surrogateescape")),
        worktree=_sha256(changed.encode("utf-8", "surrogateescape")),
        configuration=(_sha256_of(tree.followed(REGISTRIES_FILE)), locate_coordinate(git), tuple(git.remotes())),
        ledgers=tuple((name, oid) for name, oid in refs if name.startswith(TESSERA_REFS)),
        refs=tuple((name, oid) for name, oid in refs if not name.startswith(TESSERA_REFS)),
        scopes=tuple(stores))


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_of(data: bytes | None) -> str | None:
    """The SHA-256 of `data`, None for no file."""
    return None if data is None else _sha256(data)


def buffer_blobs(git: Git, tree: Tree) -> dict[str, tuple[str, str | None]]:
    """For each editor buffer of a working tree's overlay: its blob id, and the path's blob id at `HEAD` (None
    when `HEAD` lacks it)."""
    overlay = tree.overlay if tree.kind == "worktree" else {}
    if not overlay:
        return {}
    paths = sorted(overlay, key=lambda p: p.encode("utf-8", "surrogateescape"))
    committed: dict[str, str] = {}
    if tree.commit is not None:
        for record in git.check("ls-tree", "-z", "--full-tree", tree.commit, "--", *paths).stdout.split(b"\0"):
            if record:
                meta, _, path = record.partition(b"\t")
                committed[path.decode("utf-8", "surrogateescape")] = meta.decode("ascii").split()[2]
    buffers = tree.blobs(paths)
    return {path: (buffers[path], committed.get(path)) for path in paths}


# -- C1 ----------------------------------------------------------------------------------------------------

def _tree_config(git: Git, tree: Tree) -> tuple[dict[str, bytes], list[Diagnostic]]:
    if tree.kind == "worktree":
        try:
            return worktree_files(git, tree.followed(REGISTRIES_FILE)), []
        except TesseraError as exc:
            return {}, exc.diagnostics
    if tree.kind == "commit":
        spec = f"{tree.commit}:{REGISTRIES_FILE}"
        data = git.read_paths([spec])[spec]
    else:
        data = tree.read(REGISTRIES_FILE)
    if data is None:
        return {}, [Diagnostic("E-CONFIG-SOURCE", REGISTRIES_FILE,
                               f"the configuration file is absent from the {tree.label} tree", "a file", "nothing",
                               f"restore {REGISTRIES_FILE} in the judged tree", path=REGISTRIES_FILE)]
    return {REGISTRIES_FILE: data}, []


COORDINATE_TABLES = ("allocator", "project", "scopes")
"""The tables a fetch reads during a schema bump in flight from the bump's own configuration (RUL-208): the Coordinate
and the foreign scopes. A bump that changes one is refused `E-CHECK-BUMP` (`_bump_changes`)."""


def _bump_changes(desired: dict[str, Any], judged: dict[str, Any]) -> list[str]:
    """What a schema bump changes besides the schema (UGD-7.1), the two registries files read as plain TOML:
    the registry set (keys and prefixes), the `[global]` table, `citations.exclude`, a registry's document form, and
    the policy keys a
    tree judged by its own configuration could loosen its judging with, each after its default: `citations.history`,
    `citations.debt` and `links.untracked` (absent is `[]`), a registry's `check_links` (absent is `true`) and its `shape` (absent is
    none). A list is compared as written. The bump to schema 14 renames `citations.record` to `citations.history`
    (ADR-26.2.25): the desired configuration's history is the list under either name, so the rename alone is the bump's
    shape and no change beside it. `max_age` is not compared: it changes no verdict of `check`; nor is a storage
    table, which a relocation's judging covers (ADR-8.2). The `[allocator]`, `[project]` and `[scopes]` tables are
    compared whole, as written (RUL-208, point 6): a fetch during the bump reads the Coordinate and the scopes from the
    bump's own configuration, so a bump `check` accepts locates the Default branch and declares the scopes the Desired
    state does."""
    def declared(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
        registries = document.get("registries")
        return {key: decl for key, decl in registries.items() if isinstance(decl, dict)} \
            if isinstance(registries, dict) else {}

    def excluded(document: dict[str, Any]) -> Any:
        citations = document.get("citations")
        return citations.get("exclude") if isinstance(citations, dict) else None

    def historical(document: dict[str, Any]) -> Any:
        citations = document.get("citations")
        return citations.get("history", citations.get("record", [])) if isinstance(citations, dict) else []

    def debt(document: dict[str, Any]) -> Any:
        citations = document.get("citations")
        return citations.get("debt", []) if isinstance(citations, dict) else []

    def untracked(document: dict[str, Any]) -> Any:
        return _patterns({REGISTRIES_FILE: document}, "links", "untracked")

    def prefixes(registries: dict[str, dict[str, Any]]) -> dict[str, Any]:
        return {key: decl.get("prefix") for key, decl in registries.items()}

    before, after = declared(desired), declared(judged)
    out = []
    if prefixes(before) != prefixes(after):
        out.append("the registry set")
    if excluded(desired) != excluded(judged):
        out.append("citations.exclude")
    if historical(desired) != historical(judged):
        out.append("citations.history")
    if debt(desired) != debt(judged):
        out.append("citations.debt")
    if untracked(desired) != untracked(judged):
        out.append("links.untracked")
    if desired.get("global") != judged.get("global"):
        out.append("the global registry")
    out.extend(f"the {table} table" for table in COORDINATE_TABLES if desired.get(table) != judged.get(table))
    shared = sorted(set(before) & set(after))
    out.extend(f"the document form of registry {key_in_next(key)}" for key in shared
               if before[key].get("document") != after[key].get("document"))
    out.extend(f"the check_links of registry {key_in_next(key)}" for key in shared
               if before[key].get("check_links", True) != after[key].get("check_links", True))
    out.extend(f"the shape of registry {key_in_next(key)}" for key in shared if before[key].get("shape") != after[key].get("shape"))
    return out


def _bump_error(changes: list[str], desired_schema: int, next_action: str) -> Diagnostic:
    listed = ", ".join(changes)
    return Diagnostic("E-CHECK-BUMP", REGISTRIES_FILE,
                      f"the judged tree changes the configuration's schema from {desired_schema} to {SCHEMA_VERSION} "
                      f"and also {listed}", "a schema bump alone", f"a schema bump that also changes {listed}",
                      next_action, path=REGISTRIES_FILE)


FIRST_LISTS = ("citations.exclude", "citations.history", "citations.debt")
"""The changes a split configuration change lands first (ADR-8.2), with the patterns added to a Registry's
`storage.exclude` (`lands_first`): a declaration's, relocation's or form change's own judgement reads these lists over
the whole Registry, and is refused while a path they will exclude cites a number it does not decide, or stands as an
unregistered candidate."""
SCHEMA_PATH = ("schema",)
BUMP_PART = "the schema bump"
HORIZON_AFTER_BUMP = [(BUMP_PART, frozenset({SCHEMA_PATH})), (horizon.MOVE_PART, frozenset({horizon.KEY}))]
"""The parts of a bump that also moves the horizon, which lands alone (ADR-6.2)."""


@dataclass(frozen=True)
class Landing:
    """Where the user stands, for the `next:` of a refusal that splits a configuration change (ADR-8.2, the rows of
    ADR-26.2.19's table): the allocator `remote` ("" in Local mode), the default `branch`, whether it is checked out,
    and the configuration of the commit beneath the judged tree, flattened (`_flat`), empty for a commit judged
    itself or for none: a part that commit holds is committed, and lands by its push alone; and the git `operation`
    under way whose commit a staged tree would be (ADR-26.2.24.2), empty for none."""

    remote: str
    branch: str
    on_default: bool
    head: dict[tuple[str, ...], Any]
    operation: str = ""


def landing(git: Git, tree: Tree, remote: str, branch: str) -> Landing:
    """The `Landing` of a split configuration change judged in `tree`."""
    current = git.run("symbolic-ref", "--quiet", "--short", "HEAD")
    checked_out = current.name if current.returncode == 0 else None
    beneath = tree.commit if tree.kind in ("index", "worktree") and tree.commit is not None else None
    head = _flat(plain_config(git, beneath)[REGISTRIES_FILE]) if beneath is not None else {}
    return Landing(remote, branch, checked_out == branch, head,
                   index_changes(git).operation if tree.kind == "index" else "")


def _changed_key(change: str) -> str:
    """The dotted key a listed change names (`citations.exclude so that … matches …` names `citations.exclude`)."""
    return change.split(" ", 1)[0]


def split_parts(middle: str, changes: list[str], desired: dict[str, dict[str, Any]],
                judged: dict[str, dict[str, Any]]) -> list[tuple[str, frozenset[tuple[str, ...]]]]:
    """The parts of a configuration change refused as mixed, in the order in which each passes its own gate (ADR-8.2):
    the changes that land first among `changes` (`lands_first`), then `middle` (the declaration, relocation or form
    change), then every other change; each with the dotted keys it changes."""
    was, now = _flat(desired[REGISTRIES_FILE]), _flat(judged[REGISTRIES_FILE])
    differ = frozenset(path for path in set(was) | set(now) if was.get(path) != now.get(path))

    def keys_of(listed: list[str]) -> frozenset[tuple[str, ...]]:
        named = {_changed_key(change) for change in listed}
        return frozenset(path for path in differ
                         if any(".".join(path) == key or ".".join(path).startswith(key + ".") for key in named))

    first = [change for change in changes if lands_first(_changed_key(change), was, now)]
    rest = [change for change in changes if change not in first]
    ahead, after = keys_of(first), keys_of(rest)
    parts = [(f"the change to {listed_in_next(first, 'key')}", ahead)] if first else []
    parts.append((middle, differ - ahead - after))
    return parts + ([(f"the change to {listed_in_next(rest, 'key')}", after)] if rest else [])


def lands_first(key: str, was: dict[tuple[str, ...], Any], now: dict[tuple[str, ...], Any]) -> bool:
    """Whether the change to the dotted `key` lands before the rest of a split configuration change (ADR-8.2): a change
    to `citations.exclude` or `citations.history`, or one that adds patterns to a Registry's `storage.exclude` (`was`
    and `now`, the two configurations flattened), which passes the gate alone as an ordinary configuration change."""
    if key in FIRST_LISTS:
        return True
    path = tuple(key.split("."))
    if len(path) != 4 or path[0] != "registries" or path[2:] != ("storage", "exclude"):
        return False
    before, after = was.get(path) or [], now.get(path)
    return isinstance(before, list) and isinstance(after, list) and set(after) > set(before)


def lands_as(where: Landing, name: str) -> str:
    """What landing `name` is where the user stands (ADR-8.2): committed and pushed to the default branch with a remote,
    committed in Local mode, merged into it from another branch."""
    return _committed(where, name) if where.on_default else land(name, where.remote, where.branch)


def _committed(where: Landing, name: str) -> str:
    """`lands_as` on the default branch."""
    return f"commit {name} and push it to {in_next(where.remote, 'the remote')} {branch_in_next(where.branch)}" if where.remote \
        else f"commit {name}"


def out_of_operation(where: Landing, split: str) -> str:
    """`split`, the `next:` of a refusal that splits a change, after the way out of the git operation under way, if any:
    git commits no part of one (ADR-26.2.24.2)."""
    operation = where.operation
    if not operation:
        return split
    return (f"if you staged a change of your own in this {operation}: take it out of the index, keep what the {operation} "
            f"brought, finish the {operation}, then commit that change alone; if the {operation} brought it all: undo "
            f"the {operation}, then {split}")


def split_next(where: Landing, parts: list[tuple[str, frozenset[tuple[str, ...]]]],
               judged: dict[str, dict[str, Any]]) -> str:
    """The `next:` of a refusal that splits a configuration change (ADR-8.2): `parts` in their order, each but the last
    alone, and what landing is where the user stands (`lands_as`). A first part the commit beneath the judged tree
    already holds is landed by its push alone, since a part lands once the Desired state holds it."""
    names = [name + (" alone" if position < len(parts) - 1 else "") for position, (name, _) in enumerate(parts)]
    if not where.on_default or not where.remote:
        return out_of_operation(where, ", then ".join([lands_as(where, names[0]), *names[1:]]))
    later = ", then ".join(f"commit {name} and push it" for name in names[1:])
    now = _flat(judged[REGISTRIES_FILE])
    first, keys = parts[0]
    if keys and all(where.head.get(path) == now.get(path) for path in keys):
        return out_of_operation(
            where, f"land {first}, already committed: git push {operand(where.remote)} {operand(where.branch)}; {later}")
    return out_of_operation(where, f"{lands_as(where, names[0])}, then {later}")


def _flat(node: Any, path: tuple[str, ...] = ()) -> dict[tuple[str, ...], Any]:
    """A TOML document's leaves by dotted path; an array is a leaf."""
    if not isinstance(node, dict):
        return {path: node}
    out: dict[tuple[str, ...], Any] = {}
    for key, value in node.items():
        out.update(_flat(value, (*path, key)))
    return out


def _storage(documents: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Each registry's storage table, by key, the configuration read as plain TOML."""
    return {key: decl["storage"] for key, decl in _registries(documents).items() if isinstance(decl.get("storage"), dict)}


def _template(storage: dict[str, Any]) -> str:
    return storage.get("file_name", DEFAULT_TEMPLATE)


def _retemplated(before: dict[str, Any], after: dict[str, Any]) -> bool:
    """Whether a directory registry stays a directory registry under another file-name template."""
    return before.get("kind") == after.get("kind") == DIRECTORY and _template(before) != _template(after)


def _recandidated(before: dict[str, Any], after: dict[str, Any]) -> bool:
    """Whether a directory registry stays a directory registry under another `candidates` (ADR-5.2), absent read as
    its default, `"all"`: the set of files that are the Registry's changes, as under another template (ADR-8.2)."""
    return before.get("kind") == after.get("kind") == DIRECTORY \
        and before.get("candidates", CANDIDATES_ALL) != after.get("candidates", CANDIDATES_ALL)


def relocated_keys(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]) -> list[str]:
    """The registries whose storage path, kind, directory file-name template or `candidates` the judged configuration
    changes (UGD-7.1, ADR-8.2, a relocation), the two configurations read as plain TOML."""
    before, after = _storage(desired), _storage(judged)
    return sorted(key for key in set(before) & set(after)
                  if (before[key].get("path"), before[key].get("kind")) != (after[key].get("path"), after[key].get("kind"))
                  or _retemplated(before[key], after[key]) or _recandidated(before[key], after[key]))


def _kept_under(old: list[str], new: list[str], moves: list[tuple[str, str]]) -> set[str]:
    """The patterns of `old` the judged list `new` keeps as written under a relocated storage path (`moves`, each old
    path and new): once the files move such a pattern matches nothing, so it counts as removed, a tightening, and
    leaves the desired list for the relocation's comparison (ADR-8.2)."""
    return {pattern for pattern in set(new) & set(old) if rewrite_prefix_all(pattern, moves) != pattern}


def relocation_changes(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]], keys: list[str]) -> list[str]:
    """What a relocation of `keys` changes besides the relocation (UGD-7.1): every dotted key of the two
    configurations that differs, except each relocated registry's storage path and kind, a directory registry's new file-name
    template and `candidates`, the file name, storage excludes and `rows` table a change of kind brings, and the `citations.exclude`
    and `citations.history` patterns and `citations.debt` paths rewritten by a relocated path's prefix: the desired
    entries, each with the old storage path's prefix replaced by the new, sorted, equal to the judged ones, sorted, a
    multiset in which no entry is paired with another (ADR-8.2)."""
    before, after = _storage(desired), _storage(judged)
    allowed: set[tuple[str, ...]] = set()
    for key in keys:
        storage = ("registries", key, "storage")
        allowed |= {(*storage, "path"), (*storage, "kind")}
        if _retemplated(before[key], after[key]):
            allowed.add((*storage, "file_name"))
        if _recandidated(before[key], after[key]):
            allowed.add((*storage, "candidates"))
        if before[key].get("kind") != after[key].get("kind"):
            allowed |= {(*storage, "file_name"), (*storage, "exclude")}
            allowed |= {path for side in (desired, judged) for path in _flat(side[REGISTRIES_FILE])
                        if path[:3] == ("registries", key, "rows")}
    for name in REWRITTEN_LISTS:
        old = desired[REGISTRIES_FILE].get("citations", {}).get(name)
        new = judged[REGISTRIES_FILE].get("citations", {}).get(name)
        if isinstance(old, list) and isinstance(new, list) and all(isinstance(item, str) for item in (*old, *new)):
            moves = [(before[key]["path"], after[key]["path"]) for key in keys]
            kept = _kept_under(old, new, moves)
            moved = [rewrite_prefix_all(pattern, moves) for pattern in old if pattern not in kept]
            if sorted(moved) == sorted(pattern for pattern in new if pattern not in kept):
                allowed.add(("citations", name))
    was, now = _flat(desired[REGISTRIES_FILE]), _flat(judged[REGISTRIES_FILE])
    return [".".join(path) for path in sorted(set(was) | set(now)) if path not in allowed and was.get(path) != now.get(path)]


def _registries(documents: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    table = documents.get(REGISTRIES_FILE, {}).get("registries")
    return {key: value for key, value in table.items() if isinstance(value, dict)} if isinstance(table, dict) else {}


def global_added(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]) -> bool:
    """Whether the judged configuration adds the global registry the desired state lacks (a declaration): a
    `[global]` table where the desired state has none."""
    return "global" not in desired.get(REGISTRIES_FILE, {}) and "global" in judged.get(REGISTRIES_FILE, {})


def global_rekeyed(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]) -> bool:
    """Whether the judged configuration gives the global registry the desired state declares another key, and so another
    Ledger: a declaration under the new key and a removal under the old one, as convergence reads it (ADR-1.2)."""
    return all("global" in read.get(REGISTRIES_FILE, {}) for read in (desired, judged)) \
        and global_key(desired) != global_key(judged)


def global_key(judged: dict[str, dict[str, Any]]) -> str:
    """The ledger key the judged `[global]` table names, its default when it names none."""
    table = judged.get(REGISTRIES_FILE, {}).get("global")
    key = table.get("key", GLOBAL_KEY) if isinstance(table, dict) else GLOBAL_KEY
    return key if isinstance(key, str) else GLOBAL_KEY


NAMING_KEYS = ("title", "names", "description")
"""The keys of a registry kept that a declaration may change (ADR-23.2.6): its names and its meaning."""


def declared_keys(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]) -> list[str]:
    """The registries the judged configuration adds to the desired state (UGD-7.1, a declaration), the global
    registry's key among them when it adds that registry or gives it another key (`global_rekeyed`), the two configurations read as plain TOML."""
    added = set(_registries(judged)) - set(_registries(desired))
    return sorted(added | ({global_key(judged)} if global_added(desired, judged) or global_rekeyed(desired, judged)
                           else set()))


def edited_keys(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]) -> list[str]:
    """The registries both configurations declare whose `title`, `names` or `description` differ (ADR-23.2.6)."""
    was, now = _registries(desired), _registries(judged)
    return sorted(key for key in set(was) & set(now)
                  if any(was[key].get(name) != now[key].get(name) for name in NAMING_KEYS))


def prefixed_keys(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]) -> list[str]:
    """The ledgers whose prefix the judged configuration changes (ADR-8.2, the declaration's prefix case): each registry
    both configurations declare under another prefix, and the global registry's key when both declare it under one key
    and another prefix."""
    was, now = _registries(desired), _registries(judged)
    keys = [key for key in set(was) & set(now) if was[key].get("prefix") != now[key].get("prefix")]
    before, after = desired.get(REGISTRIES_FILE, {}).get("global"), judged.get(REGISTRIES_FILE, {}).get("global")
    if (isinstance(before, dict) and isinstance(after, dict) and global_key(desired) == global_key(judged)
            and before.get("prefix", GLOBAL_PREFIX) != after.get("prefix", GLOBAL_PREFIX)):
        keys.append(global_key(judged))
    return sorted(keys)


def renamed_key(git: Git, desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]], removes: list[str],
                added: list[str], refs: dict[str, str]) -> Diagnostic | None:
    """`E-CONVERGE-PREFIX` for a tree that removes a registry and declares, under another key, a prefix the removed
    registry's ledger records (ADR-1.2): its declared prefix, and every prefix its ledger in `refs` records, so the
    refusal needs no ledger. A registry's key names its ledger: it is permanent."""
    was, now = _registries(desired), _registries(judged)
    for old in [key for key in removes if key in was]:
        recorded = {was[old].get("prefix")}
        if old in refs:
            recorded |= set(ledger.recorded_prefixes(git, {old: refs[old]})[old])
        for new in added:
            prefix = now.get(new, {}).get("prefix")
            if new in now and prefix in recorded:
                table = f"registries.{new}"
                return Diagnostic("E-CONVERGE-PREFIX", f"{table}.prefix",
                                  f"a registry's key is permanent: {old} names the ledger {ledger.ledger_ref(old)} "
                                  "that granted its numbers", "a prefix no other ledger records",
                                  f'prefix = "{prefix}" under {table}',
                                  f"keep [registries.{old}], and change its prefix, title, storage or forms under that "
                                  "key")
    return None


def renamed_primaries(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]], edits: list[str]
                      ) -> list[tuple[str, str]]:
    """The primary name, the first of `names`, of each registry of `edits` as `desired` declares it and as `judged`
    does, where both declare one and the two differ, in key order: a rename, whose act is
    `tessr retire --name "<old>" --by "<new>"` (ADR-23.2.6). A title is a display string: changing it renames
    nothing."""
    was, now = _registries(desired), _registries(judged)
    pairs = [(_primary(was[key]), _primary(now[key])) for key in edits if key in was and key in now]
    return [(old, new) for old, new in pairs if old is not None and new is not None and old != new]


def _primary(table: dict[str, Any]) -> str | None:
    """A registry table's primary name, the first of its `names`, None when it lists none."""
    names = table.get("names")
    return names[0] if isinstance(names, list) and names and isinstance(names[0], str) else None


REDECLARABLE = ("storage", "document", "rows", "shape", "check_links")
"""The keys of a Registry's table that a redeclaration may change (ADR-8.2): its storage path, kind, template,
`exclude` and `candidates`, its Document form and Row form, its Entry shape and `check_links`."""


def redeclarable(change: str, keys: list[str]) -> bool:
    """Whether the dotted key `change` is one a redeclaration of a registry of `keys` may change (`REDECLARABLE`)."""
    return any(change == part or change.startswith(part + ".")
               for part in (f"registries.{key}.{name}" for key in keys for name in REDECLARABLE))


def redeclared_keys(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]],
                    tight: list[tuple[str, ...]], heads: dict[str, ledger.LedgerHead | None]) -> list[str]:
    """The registries both configurations declare under one prefix whose Ledger, as `heads` holds it, has no row or
    is absent, and whose storage, forms, Entry shape or `check_links` the judged configuration changes other than by a
    tightening of `tight` (ADR-8.2): a Registry that holds no Entry has none for a relocation to keep, so it is
    redeclared, the two configurations read as plain TOML."""
    was, now = _registries(desired), _registries(judged)
    candidates = [key for key in set(was) & set(now) if was[key].get("prefix") == now[key].get("prefix")
                  and (heads.get(key) is None or not heads[key].rows)]
    if not candidates:
        return []
    before, after = _flat(desired[REGISTRIES_FILE]), _flat(judged[REGISTRIES_FILE])
    return sorted(key for key in candidates
                  if any(redeclarable(".".join(path), [key]) and before.get(path) != after.get(path)
                         and _loosening([".".join(path)], tight) for path in set(before) | set(after)))


def _kept_tables_differ(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]) -> bool:
    """Whether a registry both configurations declare has another table in each, the one case where a Ledger is read
    to decide a redeclaration (`redeclared_keys`)."""
    was, now = _registries(desired), _registries(judged)
    return any(was[key] != now[key] for key in set(was) & set(now))


def removed_keys(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]) -> list[str]:
    """The registries the desired state declares and the judged configuration no longer does (ADR-23.2.6), the global
    registry's former key among them (`global_rekeyed`)."""
    return sorted((set(_registries(desired)) | ({global_key(desired)} if global_rekeyed(desired, judged) else set()))
                  - set(_registries(judged)))


def declaration_changes(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]], keys: list[str],
                        edits: list[str] = ()) -> list[str]:
    """What a declaration changes besides its parts (UGD-7.1, ADR-23.2.6, ADR-8.2): every dotted key of the two
    configurations that differs, except the `[registries.<key>]` table, its storage table included, of each registry of
    `keys` it adds or removes, the `title`, `names`, `description` and `prefix` of each registry of `edits` it keeps,
    `global.prefix`, and the `[global]` table when it adds the global registry or gives it another key."""
    added = global_added(desired, judged) or global_rekeyed(desired, judged) and global_key(judged) in keys
    whole = {("registries", key) for key in keys}
    named = {("registries", key, name) for key in edits for name in (*NAMING_KEYS, "prefix")} | {("global", "prefix")}
    was, now = _flat(desired[REGISTRIES_FILE]), _flat(judged[REGISTRIES_FILE])
    return [".".join(path) for path in sorted(set(was) | set(now))
            if path[:2] not in whole and path[:3] not in named and path not in named
            and not (added and path[:1] == ("global",))
            and was.get(path) != now.get(path)]


def declaration_parts(declares: list[str], edits: list[str], removes: list[str], redeclares: list[str] = ()) -> str:
    """A declaration's parts as the stamp line names them: `declares <key>…; redeclares <key>…; edits <key>…;
    removes <key>…`, each part present."""
    return "; ".join(f"{verb} {', '.join(keys)}" for verb, keys in (
        ("declares", declares), ("redeclares", redeclares), ("edits", edits), ("removes", removes)) if keys)


def declaration_part(declares: list[str], edits: list[str], removes: list[str], redeclares: list[str]) -> str:
    """A declaration as a part of a split configuration change names it (ADR-8.2): `the declaration of <key>…`, `the
    redeclaration of <key>…`, `the edit of <key>…`, `the removal of <key>…`, each present, joined by `and`."""
    return " and ".join(f"the {noun} of {', '.join(keys)}" for noun, keys in (
        ("declaration", declares), ("redeclaration", redeclares), ("edit", edits), ("removal", removes)) if keys)


def _declare_error(keys: list[str], changes: list[str], edits: list[str], removes: list[str],
                   next_action: str, redeclares: list[str]) -> Diagnostic:
    """`E-CHECK-DECLARE`: its message names each part as the stamp does (`declaration_parts`), a Registry redeclared
    as `redeclares <key>`, never `declares` (ADR-8.2)."""
    listed = ", ".join(changes)
    return Diagnostic("E-CHECK-DECLARE", REGISTRIES_FILE,
                      f"the judged tree {declaration_parts(keys, list(edits), list(removes), list(redeclares))} "
                      f"and also changes {listed}",
                      "a declaration alone", f"a declaration that also changes {listed}", next_action,
                      path=REGISTRIES_FILE)


def rewrite_prefix_all(pattern: str, moves: list[tuple[str, str]]) -> str:
    for old, new in moves:
        moved = rewrite_prefix(pattern, old, new)
        if moved != pattern:
            return moved
    return pattern


def entry_origins(git: Git, index: DerivedIndex, state: DesiredState, keys: list[str],
                  heads: dict[str, ledger.LedgerHead | None], tree: Tree, tracked: list[str]) -> dict[str, str]:
    """The path before the relocation of `keys` of each file among `tracked` that UGD-7.1's first rule maps: the
    relocated registries judged on `tree` under the judged configuration `state`, an entry file the judgement follows
    maps to the path it was followed from, and, when the entry's file name has a directory part, every file
    inside the entry's directory maps by that directory, the rest of its path unchanged."""
    registries = [state.registries[key] for key in keys]
    tree.prepare(registries)
    files: dict[str, str] = {}
    directories: dict[str, str] = {}
    for registry in registries:
        for entry in judge(git, registry, heads.get(registry.key), tree, index).entries.values():
            if entry.path is None or entry.followed_from is None:
                continue
            if "/" in registry.locator(entry.path):
                directories[posixpath.dirname(entry.path)] = posixpath.dirname(entry.followed_from)
            else:
                files[entry.path] = entry.followed_from
    out = {}
    for path in tracked:
        if path in files:
            out[path] = files[path]
            continue
        parent = posixpath.dirname(path)
        while parent and parent not in directories:
            parent = posixpath.dirname(parent)
        if parent:
            out[path] = directories[parent] + path[len(parent):]
    return out


def widened_patterns(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]], keys: list[str],
                     tracked: list[str], kept: set[str], origins: dict[str, str]) -> list[str]:
    """Each pattern of `citations.exclude` and `citations.history` that matches, among the judged tree's files under the
    relocated paths (`tracked`), one its desired-state value does not match at that file's path before the relocation of
    `keys` (UGD-7.1), read in UGD-7.1's order: a file the relocated registries' judgement maps (`origins`,
    `entry_origins`) is where it maps; a file the desired state's tree already holds at its path (`kept`) is where it
    was; any other is mapped back to the old path. A judged pattern's value before the relocation is every desired
    pattern the relocation rewrites to its text, none paired with it (ADR-8.2): a file it matches that none of them
    matched at the file's old path widens it. No other file can be newly matched: a pattern outside the relocated paths
    matches an unmoved file as before, and a rewritten one names the new path."""
    before, after = _storage(desired), _storage(judged)
    moves = [(after[key]["path"], before[key]["path"]) for key in keys if after[key].get("path") != before[key].get("path")]

    def was_at(path: str) -> str:
        if path in origins:
            return origins[path]
        return path if path in kept else rewrite_prefix_all(path, moves)

    forward = [(before[key]["path"], after[key]["path"]) for key in keys]
    out = []
    for name in PATTERN_LISTS:
        old = desired[REGISTRIES_FILE].get("citations", {}).get(name, [])
        new = judged[REGISTRIES_FILE].get("citations", {}).get(name, [])
        rewritten: dict[str, list[str]] = {}
        for was in old:
            rewritten.setdefault(rewrite_prefix_all(was, forward), []).append(was)
        for now in new:
            values = tuple(rewritten.get(now, ()))
            more = [path for path in tracked if wildmatch.matches(now, path)
                    and wildmatch.first(values, was_at(path)) is None]
            if more:
                out.append(f"citations.{name} so that {now} matches {', '.join(more)}")
    return out


TIGHTENING_LISTS = (("citations", "history"), ("citations", "exclude"), ("citations", "debt"), ("links", "untracked"))
"""The lists a branch may tighten (ADR-8.2): removing a pattern, or a debt file, only shrinks what the list takes out
of judging. Only the `citations` lists name storage paths a relocation rewrites (`REWRITTEN_LISTS`)."""
DEBT_KEY = ("citations", "debt")


def _patterns(document: dict[str, Any], table: str, name: str) -> list[Any] | None:
    """The `<table>.<name>` list as written, `[]` when absent; None when it is no list."""
    found = document.get(REGISTRIES_FILE, {}).get(table)
    value = found.get(name, []) if isinstance(found, dict) else []
    return value if isinstance(value, list) else None


def _only_tightens_shape(declaration: dict[str, Any], before: Any, after: Any) -> bool:
    """Whether the Entry shape `after` only tightens `before` (ADR-8.2): one added where none was, or one that tightens
    it in every key, `declaration` the desired state's declaration of the registry (its lifetime)."""
    if before is None:
        return isinstance(after, dict)
    return tightens(before, after, declaration.get("lifetime", DURABLE) == DURABLE)


def tightened_keys(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]],
                   moves: list[tuple[str, str]] = (), moved_debt: list[tuple[str, str]] = ()) -> list[tuple[str, ...]]:
    """The keys whose judged value only tightens the desired state's (ADR-8.2, UGD-7.1), each decided on its own,
    per registry for a registry's key, on the configuration text alone, read as plain TOML: `citations.history` and
    `citations.exclude` holding the desired list's patterns less some, compared as strings, order ignored (`moves`, a
    relocation's storage paths, reading each desired pattern as that relocation rewrites it, and a pattern kept as
    written under an old path as removed, since it matches nothing once the files move); `citations.debt` holding a
    subset of the desired paths, each read as `moves` and `moved_debt`, the debt files moved whole (`moved_debt_files`),
    rewrite it; `links.untracked` the same way as the patterns, compared as written, since no relocation rewrites it; a
    kept registry's
    `check_links` `false` there and `true` or absent here; its `shape` added where none was, or tightened in every key
    (`shapes.tightens`). `policy.*` never tightens."""
    out: list[tuple[str, ...]] = []
    for table, name in TIGHTENING_LISTS:
        was, now = _patterns(desired, table, name), _patterns(judged, table, name)
        if was is None or now is None or not all(isinstance(item, str) for item in (*was, *now)):
            continue
        rewrites = list(moves) if table == "citations" else []
        if (table, name) == DEBT_KEY:
            moved = dict(moved_debt)
            if set(now) <= {again if (again := rewrite_prefix_all(path, rewrites)) != path else moved.get(path, path)
                            for path in was} and \
                    sorted(now) != sorted(was):
                out.append(DEBT_KEY)
            continue
        kept = _kept_under(was, now, rewrites)
        admitted = {rewrite_prefix_all(pattern, rewrites) for pattern in was if pattern not in kept}
        rest = set(now) - kept
        if sorted(now) != sorted(was) and rest <= admitted and len(rest) < len(set(was)):
            out.append((table, name))
    before, after = _registries(desired), _registries(judged)
    for key in sorted(set(before) & set(after)):
        if before[key].get("check_links", True) is False and after[key].get("check_links", True) is True:
            out.append(("registries", key, "check_links"))
        if before[key].get("shape") != after[key].get("shape") and \
                _only_tightens_shape(before[key], before[key].get("shape"), after[key].get("shape")):
            out.append(("registries", key, "shape"))
    return out


def held_shapes(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]], tight: list[tuple[str, ...]]
                ) -> tuple[tuple[str, Shape], ...]:
    """The registries both configurations declare whose shape the judged one edits without tightening it (ADR-8.2),
    each with the shape it declares: read from the default branch until the edit lands. A shape removed is none."""
    before, after = _registries(desired), _registries(judged)
    return tuple((key, shape_of(after[key]["shape"])) for key in sorted(set(before) & set(after))
                 if before[key].get("shape") is not None and isinstance(after[key].get("shape"), dict)
                 and before[key]["shape"] != after[key]["shape"] and ("registries", key, "shape") not in tight)


def _loosening(changes: list[str], tight: list[tuple[str, ...]]) -> list[str]:
    """`changes`, dotted keys, without those a tightening of `tight` covers: a tightening is no other change, so it
    rides beside any kind of structural change (ADR-8.2)."""
    covered = [".".join(path) for path in tight]
    return [change for change in changes if not any(change == key or change.startswith(key + ".") for key in covered)]


def tightened(state: DesiredState, judged: dict[str, dict[str, Any]], tight: list[tuple[str, ...]], kind: str
              ) -> DesiredState:
    """`state` with each key of `tight` read from the judged configuration `judged` (ADR-8.2): the judged tree's value
    where it only tightens, every other key the desired state's."""
    if not tight:
        return state
    document = judged[REGISTRIES_FILE]
    changed: dict[str, Any] = {}
    registries = dict(state.registries)
    for path in tight:
        if path == ("citations", "history"):
            changed["citation_history"] = tuple(_patterns(judged, "citations", "history"))
        elif path == ("citations", "exclude"):
            changed["citation_exclude"] = tuple(_patterns(judged, "citations", "exclude"))
        elif path == DEBT_KEY:
            changed["citation_debt"] = tuple(_patterns(judged, *DEBT_KEY))
        elif path == ("links", "untracked"):
            changed["links_untracked"] = untracked_links(document)
        elif path[2] == "check_links":
            registries[path[1]] = replace(registries[path[1]], check_links=True)
        else:
            registries[path[1]] = replace(registries[path[1]],
                                          shape=shape_of(document["registries"][path[1]]["shape"]))
    return _naming(replace(state, registries=registries, **changed), tight, kind)


OUTCOME_LISTS = ("citations.exclude", "citations.history", "citations.debt")
"""The outcome lists (ADR-7.2, ADR-8.2): an outcome-only change is judged with its own, and a declaration that adds a
Registry carries the entries it adds to each of them, never split from it (AC-343); one that only edits, removes or
redeclares a Registry brings no finding of its own, so its entries land first, as any other key's (AC-345)."""


def outcome_differs(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]) -> list[str]:
    """The outcome lists the configuration `judged` changes from `desired`, the two read as plain TOML, when it changes
    nothing else (ADR-8.2): those of `OUTCOME_LISTS` that differ, in order; else none."""
    was, now = _flat(desired[REGISTRIES_FILE]), _flat(judged[REGISTRIES_FILE])
    differ = sorted(".".join(path) for path in set(was) | set(now) if was.get(path) != now.get(path))
    return differ if differ and all(key in OUTCOME_LISTS for key in differ) else []


def _outcome_held(listed: list[str], where: Landing) -> tuple[tuple[str, ...], str]:
    """The outcome notice (UGD-7.1.10.1): the outcome lists of `listed`, which a tree changes beside other files and
    so judges with the Default branch's lists until the configuration lands alone, and the `next:` that lands it alone
    where the user stands (`split_next`), the other files after it, whatever git operation is under way, since the
    notice refuses nothing."""
    return tuple(listed), split_next(replace(where, operation=""), [
        (REGISTRIES_FILE, frozenset()), ("the other files", frozenset())], {REGISTRIES_FILE: {}})


TREE_NAMES = {"index": "staged", "worktree": "worktree", "commit": "commit"}
"""The stamp's name of each kind of judged tree (`stamp`)."""


def outcome_change(state: DesiredState, judged: dict[str, dict[str, Any]], keys: list[str]) -> DesiredState:
    """`state` with the three outcome lists read from the judged configuration `judged` (ADR-8.2, the outcome-only
    change), when it changes the lists of `keys` beyond a tightening; `state` itself when `keys` is empty."""
    if not keys:
        return state
    return replace(state, citation_exclude=tuple(_patterns(judged, "citations", "exclude")),
                   citation_history=tuple(_patterns(judged, "citations", "history")),
                   citation_debt=tuple(_patterns(judged, *DEBT_KEY)))


def carrying(own: DesiredState, desired: DesiredState) -> DesiredState:
    """A declaration's judging state (ADR-8.2): the judged tree's own configuration `own`, its three outcome lists
    those of `desired`, the Desired state's with its tightenings, so that every finding the default branch can hold is
    judged with them; `own` itself carried, whose lists judge the findings of the registries declared."""
    return replace(own, citation_exclude=desired.citation_exclude, citation_history=desired.citation_history,
                   citation_debt=desired.citation_debt, carried=own)


def _naming(state: DesiredState, tight: list[tuple[str, ...]], kind: str) -> DesiredState:
    """`state` naming the keys of `tight` it reads from the judged tree of kind `kind` as tightenings (ADR-8.2)."""
    return replace(state, tightened=tuple(".".join(path) for path in tight), tightened_by=kind) if tight else state


def moved_debt_files(git: Git, tree: Tree, desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]
                     ) -> list[tuple[str, str]]:
    """The debt files `tree` moves whole (ADR-8.2): each pair of a path the desired `citations.debt` lists and the
    judged one does not, which `tree` no longer holds, and a path the judged list adds, whose bytes in `tree` equal the
    old path's at the judged tree's base (`base_commit`): the same text at a new place is the same debt. A move that
    also edits pairs nothing."""
    was, now = _patterns(desired, *DEBT_KEY) or [], _patterns(judged, *DEBT_KEY) or []
    held_was, held_now = ({path: None for path in listed if isinstance(path, str)} for listed in (was, now))
    gone = [path for path in held_was if path not in held_now]
    added = [path for path in held_now if path not in held_was]
    base = base_commit(git, tree) if gone and added else None
    if base is None:
        return []
    before = CommitTree(git, "base", base).read_many(gone)
    after = tree.read_many([*gone, *added])
    free: dict[bytes | None, list[str]] = {}  # The paths added that no pair holds, by their bytes, the first one last.
    for path in reversed(added):
        free.setdefault(after[path], []).append(path)
    return [(old, free[before[old]].pop()) for old in gone
            if after[old] is None and before[old] is not None and free.get(before[old])]


FORM_TABLES = ("document", "rows")
"""A registry's tables that declare its forms (ADR-8.2): its Document form and its Row form."""


def _kind(declaration: dict[str, Any]) -> Any:
    storage = declaration.get("storage")
    return storage.get("kind") if isinstance(storage, dict) else None


def reformed_keys(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]]) -> list[str]:
    """The registries both configurations declare whose Document form or Row form the judged configuration changes
    (ADR-8.2, UGD-7.1, the form change), read as plain TOML: their `document` table differs, or their `rows` table
    differs under one storage kind, since a change of kind brings its own rows table, a relocation's part."""
    was, now = _registries(desired), _registries(judged)
    return sorted(key for key in set(was) & set(now)
                  if was[key].get("document") != now[key].get("document")
                  or (was[key].get("rows") != now[key].get("rows") and _kind(was[key]) == _kind(now[key])))


def reform_changes(desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]], keys: list[str]
                   ) -> list[str]:
    """What a form change of `keys` changes besides their forms (UGD-7.1): every dotted key of the two configurations
    that differs, except the `document` and `rows` tables of each registry of `keys`."""
    allowed = {("registries", key, table) for key in keys for table in FORM_TABLES}
    was, now = _flat(desired[REGISTRIES_FILE]), _flat(judged[REGISTRIES_FILE])
    return [".".join(path) for path in sorted(set(was) | set(now))
            if path[:3] not in allowed and was.get(path) != now.get(path)]


def _reform_error(keys: list[str], changes: list[str], next_action: str) -> Diagnostic:
    listed = ", ".join(changes)
    return Diagnostic("E-CHECK-FORM", REGISTRIES_FILE,
                      f"the judged tree changes the form of {', '.join(keys)} and also changes {listed}",
                      "a form change alone", f"a form change that also changes {listed}", next_action,
                      path=REGISTRIES_FILE)


def behind_relocation(git: Git, state: DesiredState, tree: Tree, keys: list[str],
                      documents: dict[str, dict[str, Any]]) -> str | None:
    """The `next:` of `E-CHECK-RELOCATE` for a branch behind the default branch's own relocation of `keys`: the commit
    the judged tree's commit shares with the default branch places each of `keys` where the judged tree does, so the
    relocation the check reads is the default branch's, which the branch has not merged; a tree whose commit holds the
    default branch's shares that very commit, whose storage is the Desired state's, so it is never read as behind. The
    merge comes first; landing that relocation, which the default branch already holds, cannot pass. None otherwise."""
    if tree.commit is None or state.coordinate is None:
        return None
    shared = git.merge_base(tree.commit, state.coordinate)
    if shared is None:
        return None
    before, judged = _storage(plain_config(git, shared)), _storage(documents)
    if any(before.get(key) != judged.get(key) for key in keys):
        return None
    return (f"this branch is behind {in_next(state.default_ref, 'the default branch')}, which relocated the storage of {', '.join(keys)}: merge it "
            f"first: git merge {operand(state.default_ref)}")


def _relocate_error(keys: list[str], changes: list[str], next_action: str) -> Diagnostic:
    listed = ", ".join(changes)
    return Diagnostic("E-CHECK-RELOCATE", REGISTRIES_FILE,
                      f"the judged tree relocates the storage of {', '.join(keys)} and also changes {listed}",
                      "a relocation alone", f"a relocation that also changes {listed}", next_action,
                      path=REGISTRIES_FILE)


def _baseline_error(proposed: str, why: str) -> Diagnostic:
    return Diagnostic("E-CHECK-BASELINE", baselines.LOCATION,
                      f"the identity baseline {proposed} cannot be declared: {why}",
                      "a first-parent commit of the default branch, descending from the current identity baseline, "
                      "whose check gives no lineage verdict", proposed, BASELINE_NEXT, path=REGISTRIES_FILE)


def carried(git: Git, commit: str, desired: str, tree: Tree) -> bool:
    """Whether this build reads the configuration `commit` declares (`readable_at`, UGD-7.1), or `commit`, taken as the
    identity baseline, is carried to a read point it reads (ADR-6.2): advanced (`baseline.effective`) to a commit whose
    configuration it reads, or read at the staged or working tree (`baseline.read_point`)."""
    if readable_at(git, [commit])[commit] is True:
        return True
    reached = baselines.read_point(git, baselines.effective(git, commit, desired, tree.commit), tree)
    return reached in ("staged", "worktree") or reached != commit and readable_at(git, [reached])[reached] is True


def vouching(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
             tree: Tree, vouched: str) -> bool:
    """Whether `[identity] vouched` names an Entry of a declared Registry that resolves in `tree` (ADR-6.2)."""
    parsed = grammar.parse(vouched)
    registry = next((registry for registry in state.registries.values()
                     if parsed is not None and registry.prefix == parsed.prefix), None)
    if registry is None or parsed.segments or str(parsed) != vouched:
        return False
    tree.prepare([registry])
    found = judge(git, registry, heads.get(registry.key), tree, index, state.coordinate).entries.get(parsed.number)
    return found is not None and found.resolves


def baseline_refusal(git: Git, index: DerivedIndex, cache: dict, view: Callable[[DesiredState], LedgerView],
                     state: DesiredState, desired: dict[str, dict[str, Any]], judged: dict[str, dict[str, Any]],
                     tree: Tree) -> Diagnostic | None:
    """`E-CHECK-BASELINE` (ADR-6.2, UGD-7.1): a judged tree declaring an identity baseline D other than the Desired
    state's is refused unless D is a first-parent commit of the default branch, descends from the Desired state's
    identity baseline when it declares one, is readable or carried (`carried`), and `check --tree D` gives no lineage
    verdict (`LINEAGE_CODES`) to a Citation outside history, ignored or not. `[identity] vouched` waives that last
    test for a repository's first identity baseline alone, when it names a ruling that resolves; beside a Desired
    state that declares an identity baseline it is refused. None when the tree declares the Desired state's identity
    baseline, or none."""
    current, _ = baselines.declared_of(desired[REGISTRIES_FILE])
    proposed, vouched = baselines.declared_of(judged[REGISTRIES_FILE])
    if proposed is None or proposed == current:
        return None
    if vouched is not None and current is not None:
        return _baseline_error(proposed, f"[identity] vouched waives the verification of a repository's first identity "
                                         f"baseline alone, and the default branch declares {current}")
    if not history.first_parent_of(git, proposed, state.coordinate):
        return _baseline_error(proposed, f"it is no first-parent commit of the default branch at "
                                         f"{state.coordinate[:12]}")
    if current is not None and not git.is_ancestor(current, proposed):
        return _baseline_error(proposed, f"it does not descend from the current identity baseline {current}")
    if not carried(git, proposed, state.coordinate, tree):
        return _baseline_error(proposed, "this build reads no configuration there, and no configuration-only step "
                                         "carries it to one it reads")
    if vouched is not None:
        if not vouching(git, index, state, view(state).heads, tree, vouched):
            return _baseline_error(proposed, f"[identity] vouched = {vouched} names no ruling that resolves")
        return None
    judged_at = run(git, index, proposed, False, cache, view, gate=False)
    if judged_at.lineage is None:
        return _baseline_error(proposed, f"tessr check --tree {proposed[:12]} judges no citation")
    if judged_at.lineage:
        first = next(error for error in [*judged_at.errors, *(item.finding for item in judged_at.ignored or [])]
                     if error.code in LINEAGE_CODES)
        return _baseline_error(proposed, f"tessr check --tree {proposed[:12]} gives {first.code} at {first.location}")
    return None


def verified(state: DesiredState, judged: dict[str, dict[str, Any]]) -> DesiredState:
    """`state` judging with the identity baseline the judged tree declares, once `baseline_refusal` has verified it (or
    found it vouched for): a verified identity baseline is read from the judged tree at once (ADR-6.2), so the tree
    that declares it is judged as it will be once it lands."""
    proposed, _ = baselines.declared_of(judged[REGISTRIES_FILE])
    return state if proposed is None or proposed == state.baseline else replace(state, baseline=proposed)


def bump_baseline_refusal(git: Git, commit: str, desired: dict[str, Any], judged: dict[str, Any], tree: Tree,
                          desired_schema: int, where: Callable[[], Landing]) -> Diagnostic | None:
    """`E-CHECK-BUMP` at the identity baseline, before C2 (ADR-6.2, UGD-7.1). A bump from a schema this build has no
    reader of (`reads_schema`), whose history it cannot judge, needs an identity baseline that reaches it: it is refused
    where the default branch, `commit`, declares none, or where the effective one, advanced as every judgement advances
    it (`baseline.effective`), is not the bump's `HEAD`, so that the bump's tree is not its read point
    (`baseline.read_point`); its `next:` declares one at the default branch's tip with a build of that schema, the only
    one that can verify it. From every schema, a bump that would pass alone and changes the identity baseline is
    refused, its `next:` landing the bump, then the change (`split_next` at `where`)."""
    current, _ = baselines.declared_of(desired)
    proposed, _ = baselines.declared_of(judged)
    why = None if reads_schema(desired_schema) else _bump_unreached(git, commit, current, tree)
    if why is not None:
        expected = "a schema bump on the identity baseline, alone"
        following = (f'with a tessr that reads schema {desired_schema}, set baseline = "{commit}" under [identity] and '
                     f"land it alone, then stage the bump on it")
    elif proposed != current:
        why, expected = "also changes the identity baseline", "a schema bump alone"
        parts = [(BUMP_PART, frozenset({SCHEMA_PATH})), ("the change to identity.baseline", frozenset())]
        following = split_next(where(), parts, {REGISTRIES_FILE: judged})
    else:
        return None
    return Diagnostic("E-CHECK-BUMP", baselines.LOCATION,
                      f"the judged tree changes the configuration's schema from {desired_schema} to {SCHEMA_VERSION} "
                      f"and {why}", expected, f"a schema bump that {why}", following, path=REGISTRIES_FILE)


def _bump_unreached(git: Git, commit: str, current: str | None, tree: Tree) -> str | None:
    """Why the identity baseline `current` the default branch's `commit` declares does not reach the bump of `tree`;
    None when the bump's tree is its read point."""
    if current is None:
        return "is staged on a default branch that declares no identity baseline"
    reaches = tree.commit if tree.kind == "commit" else _judged_kind(tree)
    if baselines.read_point(git, baselines.effective(git, current, commit, tree.commit), tree) == reaches:
        return None
    return f"is not reached from the identity baseline {current[:12]}: a commit since it changes a judged path"


def candidate(git: Git, state: DesiredState, tree: Tree, lineage: bool | None) -> str | None:
    """`baseline_candidate` (UGD-7.1): the judged commit when it is a first-parent commit of the default branch that
    would verify as the identity baseline, `baseline_refusal`'s tests read from this check itself; else None."""
    if tree.kind != "commit" or lineage is not False or state.coordinate is None:
        return None
    commit = tree.commit
    if not history.first_parent_of(git, commit, state.coordinate):
        return None
    if state.baseline is not None and (commit == state.baseline or not git.is_ancestor(state.baseline, commit)):
        return None
    return commit if carried(git, commit, state.coordinate, tree) else None


def plain_config(git: Git, commit: str) -> dict[str, dict[str, Any]]:
    """The configuration file committed at `commit`, by its path, read as plain TOML (an unreadable file reads
    empty)."""
    spec = f"{commit}:{REGISTRIES_FILE}"
    try:
        return {REGISTRIES_FILE: toml.loads((git.read_paths([spec])[spec] or b"").decode("utf-8"))}
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return {REGISTRIES_FILE: {}}


def configuration(git: Git, index: DerivedIndex, tree_label: str, cache: dict,
                  view: Callable[[DesiredState], LedgerView], overlay: dict[str, bytes] | None = None,
                  proposed: str | None = None, gate: bool = True, opened: Tree | None = None, first: bool = False,
                  read: bool = False, base: bool = False
                  ) -> tuple[Tree | None, DesiredState | None, list[Diagnostic], bool, Form | None]:
    """C1: the judged tree (the working tree with the editor buffers of `overlay`, `proposed` among them), the state the other arms
    judge with, the configuration defects, whether the other arms can run, and the schema bump when that state
    is the judged tree's own configuration (UGD-7.1: the desired state is of an older schema than this
    tool's; a bump that also changes the registry set, `citations.exclude`, a document form or a policy key is refused).
    A relocation's verdict judges the relocated registries first, under the judged configuration with the ledgers
    `view` reads for it (UGD-7.1, *A file's path before the relocation*); the state returned is that configuration.
    A form change (ADR-8.2) is read before a declaration and
    a relocation: a configuration that changes the forms of registries it keeps and anything else is `E-CHECK-FORM`,
    whatever else it changes. An identity baseline the judged
    tree declares in place of the Desired state's is verified first (`baseline_refusal`), unless `gate` is off: the
    verification's own check of the commit it names. `opened` is the tree an earlier judgement of the run read
    (`Snapshot`), judged again in place of the one `tree_label` names now. `first`, `check`'s own reading: while the
    default branch holds no configuration, a tree whose own configuration validates is judged by it, the first
    configuration (ADR-8.2); every other reader, the editor's among them, keeps the refusal until it lands. `read`, a
    read verb's reading (ADR-1.2, as amended on 2026-12-17): where the default branch's commit cannot be located in
    remote mode (`DefaultUnlocated`), a tree that has a commit and whose own configuration validates is judged by it,
    its history read along that commit (`Unlocated`); `check`, the commit hook and every side effect never set it, and
    keep the refusal, as `--tree default` does. `base`, the base of `--changed`, whose configuration a released schema may
    have written (`FormatContext.released`, ADR-8.2)."""
    if tree_label == DEFAULT:
        try:
            state = load_desired(git, cache)
        except DesiredRefused as refused:
            return None, None, refused.refused, False, None
        except TesseraError as exc:
            return None, None, exc.diagnostics, False, None
        seen = view(state) if gate else None
        try:
            back = horizon.default_refusal(git, state, seen.refs, seen.view, _source_text(state.source)) \
                if seen is not None else None
        except TesseraError as exc:
            return open_tree(git, DEFAULT, state.coordinate), None, exc.diagnostics, False, None
        if back is not None:
            return open_tree(git, DEFAULT, state.coordinate), None, [back], False, None
        return open_tree(git, DEFAULT, state.coordinate), state, [], True, None
    tree = opened if opened is not None else open_tree(git, tree_label, "", overlay, proposed)
    kind = _judged_kind(tree)
    tight: list[tuple[str, ...]] = []

    def own(coordinate: str, branch: str) -> DesiredState:
        """The judged tree's own configuration, read from the default branch `branch` located, naming the keys it reads
        as tightenings."""
        return _naming(state_from(documents, coordinate, contents[REGISTRIES_FILE], branch), tight, kind)

    contents, errors = _tree_config(git, tree)
    documents: dict[str, dict[str, Any]] = {}
    if not errors:
        documents, errors = validate_documents(contents, replace(format_context(git), released=base))
    if unreadable(errors):
        stated = documents.get(REGISTRIES_FILE, {}).get("schema")
        return tree, None, _beside_desired(git, cache, half_move(git, errors, contents), stated, read), False, None
    try:
        state = load_desired(git, cache)
    except TesseraError as exc:
        reinstalled = horizon.reinstall_refusal(git, documents[REGISTRIES_FILE],
                                                _source_text(contents[REGISTRIES_FILE]), exc.commit) \
            if isinstance(exc, DesiredAbsent) and documents and not errors and gate else None
        if reinstalled is not None:
            return tree, None, [reinstalled, *exc.diagnostics], False, None
        if isinstance(exc, DefaultUnlocated) and read and not errors and documents and tree.commit is not None:
            return tree, own(tree.commit, ""), [], True, Unlocated(kind, fetch_and_record_next(git, exc.remote))
        if isinstance(exc, DesiredAbsent) and first and not errors and documents:
            keys = tuple(sorted(_registries(documents)))
            remote = worktree_pointers(git)[1]
            declared = replace(own(exc.commit, exc.branch), first=first_committed(git, remote, exc.branch),
                               cleared=cleared_on(git, remote, exc.branch))
            return tree, declared, [], True, Declaration(kind, keys, first=True)
        moving = _mode_change(git, cache, tree, documents) if isinstance(exc, DesiredElsewhere) and not errors \
            else None
        if isinstance(moving, list):
            return tree, None, moving, False, None
        if moving is None:
            bump = bump_in_flight(git)
            if bump is None and isinstance(exc, DesiredRefused) and not isinstance(exc, DesiredNewer) and not errors:
                return tree, _repairing(git, tree, kind, exc, documents, contents[REGISTRIES_FILE]), [], True, None
            if bump is None:
                reinstalled = horizon.reinstall_refusal(git, documents[REGISTRIES_FILE],
                                                        _source_text(contents[REGISTRIES_FILE]), None) \
                    if documents and not errors and gate else None
                return tree, None, errors + ([reinstalled] if reinstalled is not None else []) + \
                    _not_stated(exc, errors), False, None
            if errors:
                return tree, None, errors, False, None
            commit, branch, desired_schema, desired = bump
            planned = plain_config(git, commit)
            keys = relocated_keys(planned, documents)

            def bumping() -> Landing:
                return landing(git, tree, worktree_pointers(git)[1], branch)

            if keys:
                parts = [(BUMP_PART, frozenset({SCHEMA_PATH})), (f"the relocation of {', '.join(keys)}", frozenset())]
                return tree, None, [_relocate_error(keys, [f"the schema from {desired_schema} to {SCHEMA_VERSION}"],
                                                    split_next(bumping(), parts, documents))], False, None
            tight = tightened_keys({REGISTRIES_FILE: desired}, documents)
            named = {f"the {path[2]} of registry {path[1]}" if path[0] == "registries" else ".".join(path)
                     for path in tight}
            changes = [change for change in _bump_changes(desired, documents[REGISTRIES_FILE]) if change not in named]
            if changes:
                parts = [(BUMP_PART, frozenset({SCHEMA_PATH})), (f"the change to {', '.join(changes)}", frozenset())]
                return tree, None, [_bump_error(changes, desired_schema, split_next(bumping(), parts, documents))], \
                    False, None
            bumped = own(commit, branch)
            if gate:
                seen = view(bumped)
                try:
                    refused, start, _ = horizon.refusal(
                        git, index, replace(bumped, horizon=horizon.declared(desired)), seen.heads, seen.refs, seen.view,
                        desired, documents[REGISTRIES_FILE], _source_text(contents[REGISTRIES_FILE]), tree,
                        lambda: None, lambda _: split_next(bumping(), HORIZON_AFTER_BUMP, documents), lambda _: None)
                except TesseraError as exc:
                    return tree, None, exc.diagnostics, False, None
                if refused:
                    return tree, None, refused, False, None
                start = start if start is not None else horizon.declared(desired)
                if start is not None:
                    bumped = with_horizon(bumped, start, None)
            unreached = bump_baseline_refusal(git, commit, desired, documents[REGISTRIES_FILE], tree, desired_schema,
                                              bumping)
            if unreached is not None:
                return tree, None, [unreached], False, None
            return tree, bumped, [], True, Bump(kind, desired_schema, SCHEMA_VERSION)

        state = moving
    desired = plain_config(git, state.coordinate)

    def where() -> Landing:
        return landing(git, tree, state.remote, state.default_branch)

    if documents and not errors and gate:
        seen = view(state)
        try:
            refused, start, move = horizon.refusal(
                git, index, state, seen.heads, seen.refs, seen.view, desired[REGISTRIES_FILE], documents[REGISTRIES_FILE],
                _source_text(contents[REGISTRIES_FILE]), tree, lambda: _changed_beside(git, tree),
                lambda parts: split_next(where(), parts, documents),
                lambda commit: lineage_at(git, index, commit, cache, view))
        except TesseraError as exc:
            return tree, None, exc.diagnostics, False, None
        if refused:
            return tree, None, refused, False, None
        if start is not None:
            state = with_horizon(state, start, (move.start, move.to) if move is not None else None)
        if move is None:
            documents = {**documents, REGISTRIES_FILE: horizon.aligned(documents[REGISTRIES_FILE],
                                                                       desired[REGISTRIES_FILE])}

    tight = tightened_keys(desired, documents, moved_debt=moved_debt_files(git, tree, desired, documents)) \
        if documents else []
    redeclared = redeclared_keys(desired, documents, tight, view(state).heads) \
        if documents and _kept_tables_differ(desired, documents) else []
    reformed = [key for key in reformed_keys(desired, documents) if key not in redeclared] if documents else []
    if reformed:
        if errors:
            return tree, None, errors, False, None
        changes = _loosening(reform_changes(desired, documents, reformed), tight)
        if changes:
            parts = split_parts(f"the form change of {', '.join(reformed)}", changes, desired, documents)
            return tree, None, [_reform_error(reformed, changes, split_next(where(), parts, documents))], False, None
        return tree, own(state.coordinate, state.default_branch), [], True, Reform(kind, tuple(reformed))
    added = declared_keys(desired, documents) if documents else []
    prefixed = prefixed_keys(desired, documents) if documents else []
    edits = sorted({*edited_keys(desired, documents), *prefixed}) if documents else []
    removes = removed_keys(desired, documents) if documents else []
    relocating_keys = relocated_keys(desired, documents) if documents else []
    if added or prefixed or redeclared or (edits or removes) and not relocating_keys:
        if errors:
            return tree, None, errors, False, None
        renamed = renamed_key(git, desired, documents, removes, added, view(state).refs) if removes and added else None
        if renamed is not None:
            return tree, None, [renamed], False, None
        carries = bool(added) and not edits and not redeclared
        changes = _loosening([change for change in declaration_changes(desired, documents, added + removes, edits)
                              if not redeclarable(change, redeclared) and not (carries and change in OUTCOME_LISTS)],
                            tight)
        if changes:
            parts = split_parts(declaration_part(added, edits, removes, redeclared), changes, desired, documents)
            return tree, None, [_declare_error(added, changes, edits, removes, split_next(where(), parts, documents),
                                               redeclared)], False, None
        declaration = Declaration(kind, tuple(added), tuple(edits), tuple(removes),
                                  tuple(renamed_primaries(desired, documents, edits)), tuple(redeclared))
        return tree, carrying(own(state.coordinate, state.default_branch), tightened(state, documents, tight, kind)), \
            [], True, declaration
    keys = relocating_keys
    if not keys:
        refused = baseline_refusal(git, index, cache, view, state, desired, documents, tree) if gate and documents \
            else None
        if refused is not None:
            return tree, None, [refused], False, None
        held = held_shapes(desired, documents, tight) if documents and not errors else ()
        listed = [key for key in outcome_differs(desired, documents)
                  if tuple(key.split(".")) not in tight] if documents and not errors else []
        alone = bool(listed) and only_file_differs(git, tree, state, REGISTRIES_FILE)
        outcomes = listed if alone else []
        judging = replace(outcome_change(tightened(state, documents, tight, kind), documents, outcomes),
                          held_shapes=held, outcome_lists=TREE_NAMES.get(tree.kind, tree.kind) if outcomes else None,
                          outcome_held=_outcome_held(listed, where()) if listed and not alone else None)
        return tree, verified(judging, documents) if gate and documents else judging, errors, True, None
    if errors:
        return tree, None, errors, False, None
    before, after = _storage(desired), _storage(documents)
    tight = tightened_keys(desired, documents, [(before[key]["path"], after[key]["path"]) for key in keys],
                           moved_debt_files(git, tree, desired, documents))
    changes = _loosening(relocation_changes(desired, documents, keys), tight)
    if changes:
        parts = split_parts(f"the relocation of {', '.join(keys)}", changes, desired, documents)
        return tree, None, [_relocate_error(keys, changes, behind_relocation(git, state, tree, keys, documents)
                                            or split_next(where(), parts, documents))], False, None
    relocating = own(state.coordinate, state.default_branch)
    relocated = sorted({_storage(documents)[key]["path"] for key in keys})
    previous = CommitTree(git, DEFAULT, state.coordinate)
    tree.list_under(relocated)
    previous.list_under(relocated)
    tracked = sorted({path for where in relocated for path in tree.files(where)})
    origins = entry_origins(git, index, relocating, keys, view(relocating).heads, tree, tracked)
    changes = widened_patterns(desired, documents, keys, tracked,
                               {path for where in relocated for path in previous.files(where)}, origins)
    if changes:
        parts = split_parts(f"the relocation of {', '.join(keys)}", changes, desired, documents)
        return tree, None, [_relocate_error(keys, changes, behind_relocation(git, state, tree, keys, documents)
                                            or split_next(where(), parts, documents))], False, None
    return tree, relocating, [], True, Relocation(kind, tuple(keys), tuple(
        key for key in keys if _recandidated(before[key], after[key])))


MODE_KEYS = frozenset({("allocator", "remote"), ("project", "default_branch")})
"""The keys a move between Local mode and a remote changes, together (ADR-8.2)."""


def _mode_change(git: Git, cache: dict, tree: Tree, documents: dict[str, dict[str, Any]]
                 ) -> DesiredState | list[Diagnostic] | None:
    """A move between Local mode and a remote in the judged tree (ADR-8.2): None when its configuration names the
    mode `HEAD`'s committed configuration names, or that one locates no Desired state. Otherwise the Desired state the
    mode it leaves reads, which judges the tree, once the move is whole and named right: leaving Local mode, the clone
    records the remote's HEAD and it names the branch Local mode read; entering it, `project.default_branch` names the
    branch the remote's HEAD names. A refusal, as a list, when it is not: `E-CHECK-DECLARE` for another configuration
    change beside it, the mode change named first; `E-CONFIG-SOURCE` for a branch named otherwise."""
    pointers = head_pointers(git)
    if pointers is None:
        return None
    try:
        old = load_desired(git, cache, pointers)
    except TesseraError:
        return None
    now = documents[REGISTRIES_FILE]
    remote = now["allocator"]["remote"]
    if remote == old.remote:
        return None
    was, flat = _flat(plain_config(git, old.coordinate)[REGISTRIES_FILE]), _flat(now)
    others = sorted(".".join(path) for path in set(was) | set(flat)
                    if was.get(path) != flat.get(path) and path not in MODE_KEYS)
    moving = f"the move to remote {remote}" if remote else "the move to Local mode"
    if others:
        parts = [(moving, frozenset(MODE_KEYS)), (f"the change to {listed_in_next(others, 'key')}", frozenset())]
        return [Diagnostic("E-CHECK-DECLARE", REGISTRIES_FILE,
                           f"the judged tree makes {moving} and also changes {', '.join(others)}", f"{moving} alone",
                           f"{moving} beside a change to {', '.join(others)}",
                           split_next(landing(git, tree, old.remote, old.default_branch), parts, documents),
                           path=REGISTRIES_FILE)]
    if remote:
        try:
            named = recorded_head(git, remote)
        except TesseraError as refused:
            return refused.diagnostics
        if named != old.default_branch:
            return [Diagnostic("E-CONFIG-SOURCE", head_ref(remote),
                               f"{moving} reads the default branch from the remote's HEAD, which names another branch "
                               f"than Local mode reads", f"{old.default_branch}, the branch Local mode reads",
                               named, f"git remote set-head {operand(remote)} --auto", path=NOWHERE)]
    elif now["project"].get("default_branch") != old.default_branch:
        return [Diagnostic("E-CONFIG-SOURCE", f"{REGISTRIES_FILE}#project.default_branch",
                           f"{moving} names another default branch than the remote's HEAD", old.default_branch,
                           str(now["project"].get("default_branch")),
                           f"set project.default_branch to {branch_in_next(old.default_branch, quotes=True)}, the branch "
                           f"{head_in_next(old.remote)} names", path=REGISTRIES_FILE)]
    return old


def _beside_desired(git: Git, cache: dict, errors: list[Diagnostic], stated: Any, read: bool) -> list[Diagnostic]:
    """`errors`, which leave a judged tree's own configuration unreadable, with the default branch's refusal beside them
    (ADR-8.2), less what they state already (`_not_stated`); alone when the Desired state reads, or is refused otherwise
    than by validation. `stated` is the tree's `schema`: where it is a number this tool does not judge with, and either
    file is newer than this tool, the higher number alone is answered, since the upgrade it asks for comes first, and no
    `next:` beside it sets a lower one. Of two equal numbers, `check` answers the tree's, the file it judges, and a read
    verb (`read`) the default branch's, as every other command that reads it does."""
    try:
        load_desired(git, cache)
    except DesiredRefused as refused:
        if type(stated) is int and stated != SCHEMA_VERSION:
            if isinstance(refused, DesiredNewer) and (refused.schema > stated or read and refused.schema == stated):
                return refused.diagnostics
            if stated > SCHEMA_VERSION:
                return errors
        return errors + _not_stated(refused, errors)
    except TesseraError:
        return errors
    return errors


def _not_stated(desired: TesseraError, errors: list[Diagnostic]) -> list[Diagnostic]:
    """The defects of the Desired state's refusal `desired` beside a judged tree's own refused configuration, its
    `errors` (ADR-8.2, AC-381, AC-531): a validation refusal's each located at the default branch's ref, so a `next:`
    about the tree's file never names a key the default branch holds wrong, nor the reverse; a defect the tree states
    already, the same code, key, message and value refused on both, is stated once, at the tree, whether the
    configuration is left readable or not."""
    stated = {(error.code, error.location, error.message, error.found) for error in errors}
    read = desired.refused if isinstance(desired, DesiredRefused) else desired.diagnostics
    return [shown for shown, own in zip(desired.diagnostics, read)
            if (own.code, own.location, own.message, own.found) not in stated]


LENIENT_LISTS = (("citations", "exclude"), ("citations", "history"), ("citations", "debt"))
"""The lists of the configuration that loosen judging (ADR-1.2), beside `policy` and each registry's `check_links`
and `shape`, its `enforce` and Cite-from policy among it."""
LENIENT_REGISTRY_KEYS = ("check_links", "shape")


def _lenient(judged: dict[str, Any], lenient: dict[str, Any]) -> dict[str, Any]:
    """The configuration `judged` with every key that loosens judging (ADR-1.2) read from `lenient`, the last
    configuration that validated, or absent, its default, where `lenient` does not set it: `LENIENT_LISTS`, the
    `policy` table, and `LENIENT_REGISTRY_KEYS` of each registry, a registry `lenient` does not declare taking the
    defaults. A repair never grants itself leniency, nor loses what the last valid configuration gave (ADR-8.2)."""
    out = copy.deepcopy(judged)
    for table, name in LENIENT_LISTS:
        out.get(table, {}).pop(name, None)
        if name in lenient.get(table, {}):
            out.setdefault(table, {})[name] = copy.deepcopy(lenient[table][name])
    out.pop("policy", None)
    if "policy" in lenient:
        out["policy"] = copy.deepcopy(lenient["policy"])
    held = lenient.get("registries", {}) if isinstance(lenient.get("registries"), dict) else {}
    for key, decl in out.get("registries", {}).items():
        was = held.get(key, {}) if isinstance(held.get(key), dict) else {}
        for name in LENIENT_REGISTRY_KEYS:
            decl.pop(name, None)
            if name in was:
                decl[name] = copy.deepcopy(was[name])
    return out


def _repairing(git: Git, tree: Tree, kind: str, refused: DesiredRefused, documents: dict[str, dict[str, Any]],
               source: bytes | None) -> DesiredState:
    """The state a tree whose own configuration validates is judged by while the default branch's is refused, no
    schema bump in flight (ADR-8.2, RUL-167.10): its own configuration, as a declaration is judged, with the keys that
    loosen judging read from the newest first-parent commit of the default branch whose configuration validated, their
    defaults where none did (`_lenient`), and the keys it only tightens its own (`tightened`); carrying the `Repair`
    `notice[config]` names, its `next:` the landing of the repair where the user stands: on the default branch, with a
    remote, the push, after the commit of the staged or working tree it judges outside the commit hook, whose commit
    the push then lands."""
    repair = refused.repair(git)
    lenient = plain_config(git, repair.lenient_from)[REGISTRIES_FILE] if repair.lenient_from is not None else {}
    base = {REGISTRIES_FILE: _lenient(documents[REGISTRIES_FILE], lenient)}
    state = state_from(base, refused.commit, source, refused.branch)
    tight = tightened_keys(base, documents)
    where = landing(git, tree, refused.remote, refused.branch)
    branch = operand(refused.branch)
    if where.on_default and refused.remote:
        landed = f"git push {operand(refused.remote)} {branch}"
        if tree.kind in ("index", "worktree") and not in_hook():
            landed = f"commit it, then push it: {landed}"
    elif where.on_default:
        landed = f"commit it on {branch_in_next(refused.branch)}, which lands it"
    else:
        landed = land("it", refused.remote, refused.branch)
    return replace(tightened(state, documents, tight, kind), repair=replace(repair, next=landed))


def _source_text(data: bytes | None) -> str | None:
    return data.decode("utf-8", "replace") if data is not None else None


def _changed_beside(git: Git, tree: Tree) -> set[str] | None:
    """The paths the judged tree changes beside its commit's first parent (a commit judged itself) or its `HEAD`
    (the staged or working tree): what a move of the horizon would land with (ADR-6.2)."""
    if tree.kind == "commit":
        parent = git.resolve(f"{tree.commit}^1") if tree.commit is not None else None
        return changed_paths(git, tree, parent) if parent is not None else None
    return changed_paths(git, tree, tree.commit) if tree.commit is not None else None


def lineage_at(git: Git, index: DerivedIndex, commit: str, cache: dict,
                view: Callable[[DesiredState], LedgerView]) -> tuple[str, str] | None:
    """The first lineage verdict (`LINEAGE_CODES`) `check --tree <commit>` gives a Citation outside the records,
    ignored or not, as its code and location, or the finding that stops it at a configuration this build judges no tree
    with (`unread_at`); None when it gives neither."""
    unread = unread_at(git, commit)
    if unread is not None:
        return unread
    judged = run(git, index, commit, False, cache, view, gate=False)
    first = next((error for error in [*judged.errors, *(item.finding for item in judged.ignored or [])]
                  if error.code in LINEAGE_CODES), None)
    return (first.code, first.location) if first is not None else None


def unread_at(git: Git, commit: str) -> tuple[str, str] | None:
    """The finding that stops `check --tree <commit>` at a configuration this build judges no tree with, a released
    schema's among them (ADR-6.2), as its code and location; None when it reads one, or `commit` holds none: no
    Citation was judged there, so a horizon may stand on it."""
    contents, errors = _tree_config(git, CommitTree(git, commit, commit))
    if errors:
        return None
    errors = validate_documents(contents, format_context(git))[1]
    return (errors[0].code, errors[0].location) if unreadable(errors) else None


def with_horizon(state: DesiredState, start: str, move: tuple[str | None, str] | None) -> DesiredState:
    """`state` judging with the horizon `start`, each Registry carrying it (`Registry.horizon`), and the move the judged
    tree makes, when it makes one, whose notices `check` prints (ADR-6.2)."""
    return replace(state, horizon=start, horizon_move=move,
                   registries={key: replace(registry, horizon=start) for key, registry in state.registries.items()})


def _judged_kind(tree: Tree) -> str:
    """The judged tree's kind as the stamp line names it (UGD-7.1): never the argument as typed."""
    return {"index": "staged", "worktree": "worktree"}.get(tree.kind, "commit")


def fetch_next(state: DesiredState) -> str:
    """What brings a clone the ledgers and the floors in one fetch: `tessr setup converge` in local
    mode."""
    if state.local_mode:
        return "tessr setup converge"
    return FETCH_NEXT


def fetch_dependent(build: Callable[[bool], Diagnostic], fetched: bool) -> Diagnostic:
    """The finding `build(fetched)` writes, `fetched` as `check --fetched` states it; with the ledgers as last fetched,
    carrying the message, `found` and `next:` `build(True)` writes when they differ (`Diagnostic.after_fetch`), which a lazy
    fetch that moves nothing answers (ADR-26.2.8). Every finding whose text depends on `fetched` is built here."""
    found = build(fetched)
    if fetched:
        return found
    after = build(True)
    if (after.message, after.found, after.next) == (found.message, found.found, found.next):
        return found
    return replace(found, after_fetch=AfterFetch(found.message, found.next, after.message, after.next, found.found,
                                                 after.found))


REFRESHED = frozenset({"E-CITE-UNKNOWN", "E-ENTRY-UNREGISTERED", "E-RESOLVE-UNKNOWN", "E-CHECK-LEDGER",
                       "E-SCOPE-UNFETCHED", "E-DRAFT-CONFLICT"})
"""The findings a lazy fetch answers (ADR-26.2.8, ADR-33.2.3): a number above its Registry's Ledger view, cited, stated
by a candidate, named by a drafted act or asked for, a declared Registry with no Ledger in the view, and a read of a
scope never fetched."""


OLDER_LEDGER = f"fetch the ledgers: {FETCH_NEXT}; "
"""What the `next:` of a name that the Ledger at hand does not hold begins with (ADR-23.2.6): the clone may hold an older
Ledger, which the reader fetches, since a read that gives no number needs none."""


def asks_fetch(diagnostics: Iterable[Diagnostic]) -> bool:
    """Whether a judgement holds a finding among `REFRESHED` whose `next:` names the refresh (`FETCH_NEXT`), or that rests
    on what an earlier fetch answered (`Diagnostic.earlier`): the one test that starts a lazy fetch (ADR-26.2.8). Under
    `--fetched`, or once fetched, there is none. A name that the Ledger at hand does not hold starts none (`OLDER_LEDGER`,
    ADR-23.2.6)."""
    return any(item.code in REFRESHED and (item.earlier or FETCH_NEXT in item.next) and not item.next.startswith(OLDER_LEDGER)
               for item in diagnostics)


def only_asks_fetch(diagnostics: list[Diagnostic]) -> bool:
    """Whether a judgement holds findings and every one names the refresh (`asks_fetch`): a commit refused only for
    numbers above the view, or for a Registry with no Ledger in it, the one judgement of the staged tree that starts a
    lazy fetch (ADR-26.2.8, RUL-187); a commit refused for anything else is refused without reaching the network."""
    return bool(diagnostics) and all(asks_fetch([item]) for item in diagnostics)


def asked_ledgers(state: DesiredState, diagnostics: Iterable[Diagnostic]) -> frozenset[str]:
    """The keys of the Registries whose Ledger view stands below a number a finding asks the fetch for (`asks_fetch`):
    each such finding's `found` starts with the id it asks for."""
    asked = [grammar.parse(item.found.split(" ", 1)[0]) for item in diagnostics if asks_fetch([item])]
    prefixes = {parsed.prefix for parsed in asked if parsed is not None}
    declared = [*state.registries.values(), *([state.names] if state.names is not None else [])]
    return frozenset(registry.key for registry in declared if registry.prefix in prefixes)


def removal_errors(git: Git, state: DesiredState, removes: tuple[str, ...], heads: dict[str, ledger.LedgerHead | None],
                   refs: dict[str, str]) -> list[Diagnostic]:
    """C2's refusal of a tree that removes a registry whose ledger, as last fetched, still holds an active row
    (ADR-23.2.6), or that gives the key of a ledger that says its kind to the other kind of registry
    (`converge.taken_over`, ADR-1.2): `E-CONVERGE-REMOVED` at the configuration file, naming the rows, as convergence
    would refuse either once landed. `heads` are the declared ledgers' as judged, read for their kind alone."""
    out = []
    taken = {key: taker for key, head in heads.items() if head is not None and key in refs
             and (taker := taken_over(state, key, head)) is not None}
    for key in dict.fromkeys([*removes, *sorted(taken)]):
        head = ledger.read_head(git, refs[key]) if key in refs else None
        active = [row for row in head.rows if row.state == ledger.ACTIVE] if head is not None else []
        if active:
            names = [f"{head.prefixes[-1]}-{row.number}" if head.prefixes else f"number {row.number}" for row in active]
            out.append(Diagnostic("E-CONVERGE-REMOVED", REGISTRIES_FILE,
                                  f"the judged tree removes registry {key}, whose ledger still holds an active row",
                                  f"every row of registry {key} retired before it is removed",
                                  f"{', '.join(names)} active", removal_next(key, head, names[0], taken.get(key)),
                                  path=REGISTRIES_FILE))
        elif key in taken:
            out.append(Diagnostic("E-CONVERGE-REMOVED", REGISTRIES_FILE, taken_message(key, heads[key]),
                                  "a key whose Ledger holds no row", f"the key {key} given to {taken[key]}",
                                  taken_next(taken[key]), path=REGISTRIES_FILE))
    return out


def prefix_errors(git: Git, state: DesiredState, refs: dict[str, str]) -> list[Diagnostic]:
    """C2's `E-CONVERGE-PREFIX` for each declared ledger the clone holds, as last fetched, that convergence would refuse
    once the judged configuration lands: the same refusals from the same facts (`converge.prefix_refusals`, ADR-1.2,
    ADR-8.2). A Registry's ledger the clone lacks is decided by the projection; the global registry's, whose creation
    reads no prefix record, here."""
    present = frozenset(key for key in state.ledger_keys() if key in refs or key not in state.registries)
    return [diagnostic for _, refusal in prefix_refusals(git, state, refs, present)
            for diagnostic in refusal.diagnostics]


def ledger_errors(git: Git, index: DerivedIndex, state: DesiredState, view: "LedgerView",
                  undo: dict[str, str] | None = None, refreshed: bool = False,
                  declares: tuple[str, ...] = ()) -> list[Diagnostic]:
    """`E-CHECK-LEDGER` for each declared ledger the clone lacks, the Global registry's last, that of every
    reader (`Counted.refusal`, `declares` as `counted` reads it): its fetch, after the way back from a purge of it
    this clone can put back (`undo`, ADR-34.2.6). For a Registry whose history shows a Ledger granted its numbers
    (`converge.absent_evidence`, ADR-2.2), the request's own fetch having brought no ref of it, the `next:` is
    `E-ALLOC-ABSENT`'s, which no fetch can replace: in a run that follows that fetch (`refreshed`), or as the
    after-fetch form a lazy fetch that moved nothing gives (`Diagnostic.after_fetch`). A `--fetched` that states the
    fetch alone keeps the fetch, since this clone may never have fetched the Ledger its remote holds."""
    out = []
    for key in sorted(state.registries):
        if key in view.refs:
            continue
        held = (undo or {}).get(key)
        fetching = ledger.undo_first(key, held, fetch_next(state))
        registry = state.registries[key]
        evidence = absent_evidence(git, index, state, registry, view.floors.get(registry.prefix),
                                   cleared_counter(git, state, registry.prefix))
        absent = (ledger.undo_first(key, held, absent_refusal(git, state, registry, evidence).diagnostics[0].next)
                  if evidence is not None else None)
        message = f"the ledger of registry {key} is not in this clone"
        after = (AfterFetch(message, fetching, message, absent, "no ref", "no ref")
                 if absent is not None and not refreshed else None)
        out.append(Diagnostic("E-CHECK-LEDGER", ledger.ledger_ref(key), message, "a fetched ledger", "no ref",
                              absent if absent is not None and refreshed else fetching, path=NOWHERE,
                              after_fetch=after))
    names = counted(state, view.refs, declares)
    return out if names is None else [*out, names.refusal(drafts_here(git, state))]


@dataclass(frozen=True)
class LedgerView:
    """The ledgers as last fetched (or local): every ledger head by key (undeclared ones included), the declared
    registries' heads read, and every floor's counter by prefix."""

    refs: dict[str, str]
    heads: dict[str, ledger.LedgerHead | None]
    floors: dict[str, int]
    view: dict[str, str] = field(default_factory=dict)
    """Every ref of the view these were read from, the reset refs included, by full name (`Allocator.view_refs`)."""
    undo: dict[str, str] = field(default_factory=dict)
    """For each declared registry whose ledger the view lacks, the way back from the purge of it this clone can put
    back (`ledger.held_purge`, ADR-34.2.6), which its refusals name first."""
    answered: bool = False
    """Whether the clone's last fetch of the ledgers answers for this view (`Runtime.answered`, ADR-22.2.5): a Ledger
    absent from it was absent on the remote."""


@dataclass
class Projection:
    """The ledger heads a judged tree is judged against: each absent ledger's projection where it decides
    the tree, and for every other absent ledger the first item it does not decide. `judgements` and `table` are the
    tree judged against those heads, when an absent ledger made them necessary."""

    heads: dict[str, ledger.LedgerHead | None]
    projected: dict[str, Initial | Creation]
    undecided: dict[str, "Undecided"]
    judgements: dict[str, Judgement] | None = None
    table: CitationTable | None = None
    held: dict[str, frozenset[str]] = field(default_factory=dict)
    """For a registry the judged tree declares and the default branch does not, its candidates the default branch's
    tree already holds that the projection leaves unregistered: the declaration does not bring them in, they
    are adopted once it lands, and no finding names them meanwhile."""
    shallow: Diagnostic | None = None
    """The refusal of an absent ledger's history read in a clone whose history is cut (`E-RESOLVE-SHALLOW`, ADR-5.2):
    that ledger is undecided, so `check`, which refuses such a clone as a whole first, and the language server, which
    greys what `check` does not judge, read on; `resolve` and `brief` refuse with it."""
    landed: dict[str, Evidence] = field(default_factory=dict)
    """For each projected Ledger, the number that landed after its declaration, which shows that a Ledger may be missing
    (`absent_evidence`, ADR-2.2)."""
    drafted: drafted.Overlay | None = None
    """The judged tree's drafted acts applied over the shared heads (ADR-34.2.9): `heads` holds them applied."""
    shielded: dict[str, tuple[int, str, str]] = field(default_factory=dict)
    """Each drafted grant of the judged tree in conflict (ADR-34.2.9), by the file, the row or the declaring row its
    `draft` line names: the line, its Provisional id and the Entry the Ledger records there; `heads` reads none of
    them as that Entry's (`shield_drafts`)."""
    lacks: bool = False
    """Whether a landed number shows that the view lacks a Ledger its remote may hold (ADR-22.2.5): no fetch of the
    run's own (`observed`) says otherwise yet, so nothing says that any Ledger absent from the view does not exist."""

    def missing(self, state: DesiredState) -> list[dict[str, str]]:
        """`landed` as `check` and `status` answer it: each Registry, the Entry that landed and the commit that added
        it."""
        return [{"registry": key, "landed": state.registries[key].entry_id(found.number), "commit": found.added}
                for key, found in sorted(self.landed.items())]


@dataclass(frozen=True)
class Counted:
    """The Global registry where the view holds no Ledger of it: a name's number is then only a count of the rows that
    stand (ADR-23.2.6). The one place that tells such a count from the Ledger's number: None stands for the Ledger. A
    judgement of names says the same of itself (`NamesJudgement.counted`), for what reads it and no view."""

    names: GlobalRegistry
    landed: bool
    """Whether the default branch declares it; so does a tree read with no default branch located."""
    observed: bool
    """Whether a fetch answered without it."""
    local: bool

    @property
    def fetchable(self) -> bool:
        """Whether a fetch could bring the Ledger (ADR-22.2.5): nothing in the clone says that nobody started it."""
        return self.landed and not self.observed and not self.local

    def missing(self) -> dict[str, Any]:
        """Its item of an answer's `missing`: the row of a name states no number, so none is known to have landed."""
        return {"registry": self.names.key, "landed": None, "commit": None}

    def next(self) -> str:
        """The `next:` of the notice beside a count."""
        return count_next(self.landed, self.fetchable)

    def refusal(self, drafting: bool, read: str | None = None) -> Diagnostic:
        """`E-CHECK-LEDGER` where a count is no answer, its `next:` both ways out: the fetch, then `read`, the read as
        typed; and the start of the numbers by their owner, who validates the draft where the clone drafts every act
        (`drafting`, `drafts_here`)."""
        key = self.names.key
        start = "whoever owns these numbers" + (" validates the draft: tessr draft stop --plan" if drafting else
                                                ": tessr setup converge")
        fetching = (self.next() if not self.landed else
                    f"with a network: {FETCH_NEXT}" + (f" && {read}" if read is not None else ""))
        return Diagnostic("E-CHECK-LEDGER", ledger.ledger_ref(key), f"the ledger of registry {key} is not in this clone",
                          "a fetched ledger", "no ref",
                          f"if another clone holds the ledger, work there; if none does, {start}" if self.local else
                          f"{fetching}; if a fetch finds no ledger, {start}", path=NOWHERE)

    def held(self, answer: Any) -> bool:
        """Whether an object of `answer` holds a count."""
        if isinstance(answer, dict):
            return bool(self._numbers(answer)) or any(map(self.held, answer.values()))
        return isinstance(answer, list) and any(map(self.held, answer))

    def told(self, answer: dict[str, Any], asked: bool = False, under: str = "missing") -> dict[str, Any]:
        """`answer` with `uncertain` in each object that itself holds a count, the list of them, and this Registry under
        `under` where one does, or where the read `asked` for this Registry."""
        if not asked and not self.held(answer):
            return answer
        return {**self.marked(answer), under: [self.missing()]}

    def marked(self, value: Any) -> Any:
        """`value` with `uncertain` in each object that itself holds a count."""
        if isinstance(value, list):
            return [self.marked(item) for item in value]
        if not isinstance(value, dict):
            return value
        numbers = self._numbers(value)
        marked = {key: self.marked(item) for key, item in value.items()}
        return {**marked, "uncertain": numbers} if numbers else marked

    def _numbers(self, item: dict[str, Any]) -> list[str]:
        """The ids of this Registry that `item` holds as a value, or in a list of its own."""
        lead = f"{self.names.prefix}-"
        texts = (text for value in item.values() for text in (value if isinstance(value, list) else (value,)))
        return sorted({text for text in texts if isinstance(text, str) and text.startswith(lead)
                       and text[len(lead):].isdecimal()})


def drafts_here(git: Git, state: DesiredState) -> bool:
    """Whether the working tree drafts every act, so that `tessr setup converge` starts no numbers from it."""
    return moving.worktree_drafting(git, state.default_branch if state.draft_all else None).on


def counted(state: DesiredState, refs: Mapping[str, str], declares: tuple[str, ...] = (),
            observed: bool = False) -> Counted | None:
    """`Counted` where `refs`, the ledgers of the view, hold none of the Global registry that `state` declares; None
    where they do. `declares`, the keys the judged tree declares and the default branch does not; `observed`, whether a
    fetch answered."""
    names = state.names
    if names is None or names.key in refs:
        return None
    return Counted(names, names.key not in declares, observed, state.local_mode)


@dataclass(frozen=True)
class Undecided:
    """The first item of the judged tree an absent ledger's initialisation does not decide: what it is
    (`found`), and what decides it (AC-134, AC-135), for a registry the default branch declares (`landed`) and for
    one the judged tree declares (`branch`), whose declaration has not landed yet; None for an item only a landed
    declaration leaves undecided, a citation of a number its initialisation does not adopt: a declaration decides
    those (ADR-8.2). `bump`, what decides it while a schema bump waits, since `tessr setup converge` waits for the
    landing (ADR-8.2); None for any other refusal, whose own `next:` stands."""

    found: str
    landed: str
    branch: str | None = None
    after: str = ""
    """The line the refusal printed after its last finding, the `history:` line of a history read (ADR-5.2)."""
    wrapped: tuple[Diagnostic, ...] = ()
    """The refusal's findings `found` joins, in order, when it is a refusal convergence would make (`_refusal`); none
    for a candidate or a citation left undecided (ADR-26.2.25.2)."""
    bump: str | None = None
    unfetched: str | None = None
    """The fetch, then the check it lets judge, where a landed number shows that the remote may hold the Ledger: what
    `landed` says of it before the run's own fetch (ADR-2.2). None elsewhere."""


def _reused_next(key: str, history: dict[str, Any]) -> str:
    """The keys that declare reused each number of a history read's report (`converge.HistoryReport.to_json`), which it
    gave to two documents, with the commit that deleted the first: the way out while a schema bump waits, as the horizon,
    the one `E-HISTORY-NUMBER` names, waits too (ADR-8.2)."""
    told = [f'registries.{key}.reused.{int(item["id"].rpartition("-")[2])} = "{item["commits"][0]}"'
            for item in history["numbers"]]
    return f"set {' and '.join(told)} in the commit of the schema bump"


def _refusal(exc: TesseraError, drafting: bool = False) -> Undecided:
    """A refusal convergence would make, decided the same way wherever the registry is declared: a file stating a
    number at or below the prefix's floor by a name stating none, adopted once the ledger exists (AC-134); any other
    by its own `next:`. A history read's refusal is found whole, every finding and the `history:` line (ADR-5.2).
    The findings found are also carried as data (`wrapped`), so that the debt record names the stop's cause."""
    first = exc.diagnostics[0]
    if first.code in ("E-HISTORY-NUMBER", "E-HISTORY-REUSED"):
        wrapped = tuple(exc.diagnostics)
        return Undecided("; ".join(wrapped_finding(diag) for diag in wrapped), first.next, first.next,
                         exc.diagnostics[-1].after, wrapped)
    found = wrapped_finding(first)
    if first.code == "E-ADOPT-FLOOR" and LOCATOR_MARK not in first.location:
        adopted = ("adopt the renamed file: tessr adopt <renamed file> --plan" if drafting else
                   "converge and adopt the renamed file: tessr setup converge && tessr adopt <renamed file> --plan")
        remedy = f"rename {file_in_next(first.location)} to a name stating no number and land it, then {adopted}"
        return Undecided(found, remedy, remedy, wrapped=(first,))
    return Undecided(found, first.next, first.next, wrapped=(first,))


def _unadopted(registry: Registry, member: str, drafting: bool) -> Undecided:
    """A candidate the initialisation does not adopt: a file whose name states no number, or an unnumbered row. A file
    whose name holds a number that the declaration does not read (`Registry.unread`, ADR-5.2) says so, and its `next:` names
    the three ways out. In a tree that drafts (`drafting`), the adoption is drafted, and
    no `next:` names the convergence, refused there."""
    adopts = adoption(registry.path if registry.is_file else member)
    adopts = adopts if drafting else f"tessr setup converge && {adopts}"
    then = f"then adopt it: {adopts}" if drafting else f"then converge and adopt it: {adopts}"
    found = f"{member}, a candidate of {registry.key} its initialisation does not adopt"
    held = registry.unread(member)
    if held is not None:
        storage = f"registries.{registry.key}.storage"
        numbered = f'candidates = "{CANDIDATES_NUMBERED}" in [{storage}]'
        choice = (f"to take each number from its name: {numbered}; if it is no record: exclude it in {storage}.exclude; "
                  f"if it is a record of another number: {adopts}")
        return Undecided(found + HOLDS_SAID.format(n=held), choice,
                         f"to take each number from its name: land the declaration with {numbered}; if it is no record: "
                         f"land it with the file in {storage}.exclude; if it is a record of another number: land the "
                         f"declaration, {then}",
                         bump=f"take {file_in_next(member)} out of the tree and land the schema bump; then put it back: "
                         f"{choice}")
    if registry.is_file:
        return Undecided(found, adopts,
                         f"land the declaration without the unnumbered rows of {file_in_next(registry.path)}, or with each row "
                         f"stating its number; {then}",
                         bump=f"take the unnumbered rows of {file_in_next(registry.path)} out of the tree and land the schema bump; then put them back "
                         f"and adopt them: {adopts}")
    return Undecided(found, adopts,
                     f"land the declaration without {file_in_next(member)}, or with a name stating its number; {then}",
                     bump=f"take {file_in_next(registry.path if registry.is_file else member)} out of the tree and land the schema bump; then put it back and adopt it: {adopts}")


def _uncited(entry_id: str, location: str, drafting: bool = False) -> Undecided:
    """A citation of a number the initialisation of a landed declaration does not adopt (RUL-99); in a tree that drafts
    (`drafting`), where the convergence is refused, its `next:` is to cite one it adopts."""
    then = ("cite a number it adopts" if drafting else
            "converge, then check again: tessr setup converge && tessr check")
    return Undecided(f"the citation of {entry_id} at {location}, a number its initialisation does not adopt",
                     f"{entry_id} is no number the initialisation adopts: {then}")


def reading(git: Git, state: DesiredState, refs: dict[str, str]) -> DesiredState:
    """`state` with each declared ledger's former prefixes (ADR-1.2), read from the `prefixes` record of its head in
    `refs`, the ledgers as last fetched (or local), alone: a ledger the view lacks has none. A prefix two ledgers of
    `refs` record is a former prefix only of a declared ledger that owns it (`ledger.prefix_owners`) while no registry
    declares it, which convergence refuses, naming its owners; an undeclared ledger owning it too is kept for its
    citations' advice."""
    declared = {key: registry.prefix for key, registry in state.registries.items()}
    if state.names is not None:
        declared[state.names.key] = state.names.prefix
    recorded = ledger.recorded_prefixes(git, refs)
    owners = ledger.prefix_owners(git, refs, recorded)
    taken = set(declared.values())
    former: dict[str, tuple[str, ...]] = {}
    inert: dict[str, tuple[str, ...]] = {}
    for key in declared:
        if key not in recorded:
            continue
        inert[key] = tuple(prefix for prefix in recorded[key]
                           if prefix in owners and (key not in owners[prefix] or prefix in taken))
        former[key] = ledger.former_of(declared[key], recorded[key], inert[key])
    formers = {prefix for prefixes in former.values() for prefix in prefixes}
    undeclared = {prefix: tuple(key for key in keys if key not in declared) for prefix, keys in owners.items()
                  if prefix in formers}
    return state.reading(former, inert, {prefix: keys for prefix, keys in undeclared.items() if keys})


def _missing(landed: list[dict[str, Any]], names: Counted | None) -> list[dict[str, Any]]:
    """`check`'s `missing` (ADR-2.2, ADR-23.2.6). A declaration that has not landed is not listed, so CI does not warn on
    the change that brings a names file; nor does the commit hook list a names file, whose Ledger it never fetches."""
    if names is None or not names.landed or in_hook():
        return landed
    return sorted([*landed, names.missing()], key=lambda item: item["registry"])


def fetched(state: DesiredState, refs: dict[str, str]) -> bool:
    """Whether the clone shows the ledgers were fetched: local mode, or a declared registry's ledger is
    present."""
    return state.local_mode or any(key in refs for key in state.registries)


def landed_evidences(git: Git, index: DerivedIndex, state: DesiredState, view: LedgerView) -> dict[str, Evidence]:
    """By key, the number that landed after the declaration of each Registry with no Ledger in `view`, which shows that
    one may be missing (`absent_evidence`, ADR-2.2); none of a Registry whose prefix another Ledger guards."""
    if state.coordinate is None:
        return {}
    guarded = prefix_guards(git, state, view.refs)
    found = {key: absent_evidence(git, index, state, registry, view.floors.get(registry.prefix),
                                  cleared_counter(git, state, registry.prefix))
             for key, registry in state.registries.items()
             if key not in view.refs and prefix_error(key, registry.prefix, guarded) is None}
    return {key: evidence for key, evidence in found.items() if evidence is not None}


def never_fetched(git: Git, index: DerivedIndex, state: DesiredState, view: LedgerView,
                  declares: tuple[str, ...] = ()) -> frozenset[str]:
    """The key of each Ledger absent from `view` that a fetch could bring (ADR-22.2.5): every one where the clone holds
    none (`fetched`), or where a landed number shows that the view lacks one (`landed_evidences`); else the Global
    registry's alone, whose rows show nothing (`Counted.fetchable`, `declares` as `counted` reads it); and none once a
    fetch answered (`LedgerView.answered`), as `Reach.never_fetched` tells a read that projects; read here before any
    projection."""
    absent = frozenset(state.ledger_keys()) - view.refs.keys()
    if state.local_mode or view.answered or not absent:
        return frozenset()
    if not fetched(state, view.refs) or landed_evidences(git, index, state, view):
        return absent
    names = counted(state, view.refs, declares)
    return frozenset({names.names.key}) if names is not None and names.fetchable else frozenset()


def held_on_default(git: Git, index: DerivedIndex, state: DesiredState, registry: Registry) -> frozenset[str]:
    """The candidates of `registry` the default branch's tree holds, as `judge` lists them (files, or a file
    registry's rows `<file>#<key>`): none without a coordinate."""
    if state.coordinate is None:
        return frozenset()
    return frozenset(judge(git, registry, None, CommitTree(git, DEFAULT, state.coordinate), index).candidates)


def project(git: Git, index: DerivedIndex, state: DesiredState, tree: Tree, view: LedgerView,
            declares: tuple[str, ...] = (), drafting: bool = False, redeclares: tuple[str, ...] = (),
            observed: bool = False, creation: Callable[[], Creation | None] | None = None) -> Projection:
    """The global registry's head as last fetched, or its creation on `tree` (`naming.creation`, ADR-23.2.6), the
    registries bound, undecided when convergence would refuse it; `creation`, when given, is that creation as the
    caller holds it, refused as it refuses, or None while the caller has not read it, the Global registry's head then
    None and undecided by nothing (the Prompt hint's, ADR-22.2.4); and each absent ledger
    judged as its initialisation, once the clone shows the ledgers were fetched (another declared registry's
    ledger is present, or local mode) or a fetch of the ledgers found it absent, the run's own (`observed`, ADR-8.2) or
    the clone's last (`LedgerView.answered`): the initial commit convergence would write on a working tree equal to `tree`,
    by convergence's own function, used only when convergence would write it without refusal, every candidate of the
    registry's storage is one of its rows, and every citation of its prefix (provisional ones aside, and those of a file
    `citations.debt` lists, judged against the projection as debt, ADR-8.2 as amended on 2026-12-08) names one of its
    numbers, a number its history removed included (ADR-5.2), read from `adoption_base`, the newest commit of the
    default branch's first-parent chain the judged tree contains, with the judged tree's files in place of its own; a
    clone lacking that history leaves it undecided by that read's refusal, `E-RESOLVE-SHALLOW`. A Registry of
    `declares`, which the judged tree declares and the Desired state does not, decides the numbers it never granted
    (ADR-8.2): a citation of its prefix naming no number of its projection is judged against it, `E-CITE-UNKNOWN`,
    never left undecided, since no Ledger of a key the Desired state does not declare can have granted a number since
    this clone's fetch. A Registry of `redeclares`, whose Ledger has granted no number (`never_granted`), is judged
    against its projection as an absent Ledger is, when the projection decides every candidate of its new storage
    (`grantless_projection`, ADR-8.2), else read as it stands, never undecided. `drafting`, `tessr init`'s draft, which no default branch declares, projects every Registry as
    its initialisation, the fetch shown or not (ADR-26.2.25.2). A temporary registry's head reads each removal on the
    default branch as `sync` would record it (`entries.landed_removals`): no verdict waits for `sync`.
    Where a number that landed after the declaration shows that a Ledger may be missing (`absent_evidence`, ADR-2.2), the
    Registry is projected all the same and that number is `landed`; left undecided, its `next:` is the fetch while the
    view may only lack one (`Projection.lacks`), then `E-ALLOC-ABSENT`'s. A
    candidate that a `draft` line of the tree names is decided, since the validation grants it (ADR-34.2.9).
    Nothing is written."""
    observed = observed or view.answered
    heads = {key: landed_removals(git, state.registries[key], head, state.coordinate, index)
             if key in state.registries else head for key, head in view.heads.items()}
    projected: dict[str, Initial | Creation] = {}
    undecided: dict[str, Undecided] = {}
    if state.names is not None:
        key = state.names.key
        if key in view.refs:
            heads[key] = ledger.require_head(git, key, view.refs[key], state.remote)
        else:
            try:
                created = naming.creation(git, index, state, tree, view.floors.get(state.names.prefix),
                                          state.coordinate) if creation is None else creation()
            except TesseraError as exc:
                undecided[key] = _refusal(exc)
                heads[key] = None
            else:
                if created is not None:
                    projected[key] = created
                heads[key] = created.head() if created is not None else None
    moves = moving.read(tree, state.as_declared)
    absent = [key for key in state.registries if key not in view.refs]
    projecting = bool(absent) and (drafting or observed or fetched(state, view.refs))
    base = adoption_base(git, state.coordinate, tree.commit) if projecting else None
    shallow: Diagnostic | None = None
    evidences = landed_evidences(git, index, state, view) if projecting and not drafting else {}
    drafts_acts = projecting and (state.draft_all or moves.drafting or tree.kind in ("worktree", "index")
                                  and moving.head_line(git) is not None)
    guarded = prefix_guards(git, state, view.refs) if projecting else {}
    for key in absent if projecting else ():
        registry = state.registries[key]
        refusal = prefix_error(key, registry.prefix, guarded)
        if refusal is not None:
            undecided[key] = _refusal(refusal)
            continue
        cleared = cleared_counter(git, state, registry.prefix)
        try:
            first = initial(git, index, registry, tree, view.floors.get(registry.prefix), base, state.horizon,
                            cleared=cleared)
        except TesseraError as exc:
            if exc.diagnostics[0].code == "E-RESOLVE-SHALLOW" and shallow is None:
                shallow = exc.diagnostics[0]
            undecided[key] = _refusal(exc, drafts_acts)
            if exc.diagnostics[0].code == "E-HISTORY-NUMBER":
                undecided[key] = replace(undecided[key], bump=_reused_next(key, exc.extra["history"]))
            continue
        projected[key] = first
        heads[key] = first.head()
    if tree.kind == "worktree" and any(head is not None and head.drafts for head in heads.values()):
        tree.list_under(judged_folders(state))  # one git process with what the stamp lists
    heads = with_drafts(git, index, state, heads, tree)
    overlay = drafted_acts(git, index, state, tree, heads)
    heads, shielded = shield_drafts(state, overlay.heads, moves)
    grantless = {key: first for key in redeclares if key in state.registries and heads.get(key) is not None
                 and key not in absent and never_granted(git, state, state.registries[key], heads[key])
                 for first in [grantless_projection(git, index, state, state.registries[key], tree,
                                                    view.floors.get(state.registries[key].prefix),
                                                    adoption_base(git, state.coordinate, tree.commit),
                                                    cleared_counter(git, state, state.registries[key].prefix))]
                 if first is not None}
    for key, first in grantless.items():
        heads[key] = replace(first.head(), decided=True)
    if not projecting:
        return Projection(heads, projected, undecided, drafted=overlay, shielded=shielded)
    drafted_members = {member for _, _, member in moves.named_drafts}
    tree.prepare(state.registries.values())
    judgements = judge_all(git, state.registries, heads, tree, index, state.coordinate)
    table = citation_table(git, tree, state, index, judgements,
                           list(state.former_prefixes()))
    held: dict[str, frozenset[str]] = {}
    for key, first in sorted(projected.items()):
        if key not in judgements:
            continue  # the global registry's creation, decided by `naming.creation`, which binds its rows
        unregistered = [member for member in judgements[key].unregistered if member not in drafted_members]
        if key in declares and unregistered:
            # with no commit yet, the first configuration's commit is judged as if the default branch held every file
            # it adds (ADR-8.2): a candidate its initialisation does not adopt is held, never undecided
            landed = held_on_default(git, index, state, state.registries[key]) if state.coordinate is not None \
                else frozenset(unregistered)
            held[key] = landed & frozenset(unregistered)
            unregistered = [member for member in unregistered if member not in held[key]]
        if unregistered:
            undecided[key] = _unadopted(first.registry, unregistered[0], drafts_acts)
            continue
        if key in declares:
            heads[key] = replace(heads[key], decided=True)
            continue
        numbers = {row.number for row in first.rows}
        for citation in table.citations:
            if grammar.provisional_prefix(citation.address.split(".", 1)[0]) is not None or state.in_debt(citation.path):
                continue
            parsed = grammar.parse(citation.address)
            if parsed is not None and parsed.prefix == first.registry.prefix and parsed.number not in numbers:
                undecided[key] = replace(_uncited(parsed.entry_id, citation.location, drafts_acts), bump=(
                    f"cite a number that the initialisation of {key} adopts, then land the schema bump"))
                break
    for key in undecided:
        if projected.pop(key, None) is not None:
            heads[key] = None
    lacks = bool(evidences) and not observed and not state.local_mode
    for key in undecided.keys() & evidences.keys():
        evidence = evidences.pop(key)
        unfetched = None if state.local_mode else f"{fetch_next(state)} && tessr check"
        undecided[key] = replace(undecided[key], unfetched=unfetched, landed=unfetched if lacks else absent_refusal(
            git, state, state.registries[key], evidence).diagnostics[0].next)
    return Projection(heads, projected, undecided, judgements, table,
                      {key: members for key, members in held.items() if members and key not in undecided}, shallow,
                      evidences, overlay, shielded, lacks)


def drafted_acts(git: Git, index: DerivedIndex, state: DesiredState, tree: Tree,
                 heads: dict[str, ledger.LedgerHead | None]) -> drafted.Overlay:
    """The drafted acts of `tree`'s Moves file applied over `heads` (ADR-34.2.9, `drafted.apply`): an Entry a line
    retires reads retired in that tree, a name a line releases is plain words there, a name a line restores cites
    where its row stands. The Default branch's tree is read for the names it declares only when a name's line needs
    it."""
    return drafted.apply(heads, moving.read(tree, state.as_declared), act_reading(git, index, state, tree))


def act_reading(git: Git, index: DerivedIndex, state: DesiredState, tree: Tree) -> drafted.Reading:
    """What `tree`'s drafted acts are applied against under `state` (`drafted.Reading`): the names the Default
    branch's tree declares, read when a name's line needs them; and a temporary Entry's removal as `tree` reads it
    (`removal_reading`)."""
    names = state.names
    return drafted.reading_of(git, state,
                              lambda: default_declared(git, state, names) if names is not None else frozenset(),
                              removal_reading(git, index, state, tree))


def removal_reading(git: Git, index: DerivedIndex, state: DesiredState, tree: Tree
                    ) -> Callable[[Registry, ledger.LedgerHead, int], bool]:
    """Whether the Entry `number` of a Temporary registry, active in a head, is removed where `tree` is judged
    (ADR-16.2): its removal is on the Default branch's first-parent history, final in every tree
    (`final_removals`, which `landed_removals` reads for `check`'s heads), or `tree` deleted its row or file, as
    `judge` reads it there. Each Entry is read once."""
    known: dict[tuple[str, int], bool] = {}

    def removed(registry: Registry, head: ledger.LedgerHead, number: int) -> bool:
        if (registry.key, number) not in known:
            row = head.row(number)
            landed = state.coordinate is not None and number in final_removals(git, registry, (row,), state.coordinate,
                                                                                index, head.drafts)
            known[registry.key, number] = landed or judge(git, registry, head, tree, index).entries[number].state \
                == REMOVED
        return known[registry.key, number]
    return removed


def shield_drafts(state: DesiredState, heads: dict[str, ledger.LedgerHead | None], moves: moving.Moves
                  ) -> tuple[dict[str, ledger.LedgerHead | None], dict[str, tuple[int, str, str]]]:
    """The heads `heads` with no drafted grant of the tree read as another Entry's (ADR-34.2.9): for each `draft` line
    whose Provisional id no `map` grants, while an Entry holds the place of the file or row it names (`Places`), the line
    is in conflict, and an Entry recorded at that very place is shielded in its head (`LedgerHead.shielded`), which every judgement reads as pending in this tree, a
    global entry's names left unbound, so the drafter's document is no Entry's. The heads, and each conflict, by what
    its line names: its line, its Provisional id and that Entry's id."""
    if not moves.named_drafts:
        return heads, {}
    out = dict(heads)
    conflicts: dict[str, tuple[int, str, str]] = {}
    for line, provisional, member in moves.named_drafts:
        named = state.names is not None and state.names.declares_in(member.partition("#")[0])
        registry = state.names if named else owning_registry(state, member)
        head = out.get(registry.key) if registry is not None else None
        if head is None or given(head, provisional, member, state.as_declared) is not None:
            continue
        locator = member if named else registry.locator(member)
        row = next((row for row in head.rows if row.locator == locator), None) if named \
            else Places(head.rows).holder(locator)
        if row is None:
            continue
        if row.locator == locator and row.state != ledger.REMOVED:
            out[registry.key] = replace(head, shielded=head.shielded | {row.number}, names=tuple(
                bound for bound in head.names if not named or bound.number != row.number))
        conflicts[member] = (line.number, provisional, registry.entry_id(row.number))
    return out, conflicts


def candidate_location(registry: Registry, judgement: Judgement, member: str) -> str:
    """Where a finding on the candidate `member` stands: its file, or its row's key, `<file>:<line>:<column>`."""
    row = judgement.rows.find(registry.locator(member)[len(LOCATOR_MARK):]) if registry.is_file else None
    return member.partition("#")[0] if row is None else f"{registry.path}:{row.key_line}:{row.key_column}"


def adopted_drafts(state: DesiredState, judgements: dict[str, Judgement], moves: moving.Moves,
                   shielded: dict[str, tuple[int, str, str]]) -> tuple[frozenset[str], list[Diagnostic]]:
    """The `draft` lines of drafted adoptions (ADR-34.2.9), each read against its Registry's `map` and rows: a line
    whose Provisional id the `map` grants is inert, its file that Entry's; one whose file or row no Ledger row
    records, an unregistered candidate, is a drafted adoption, read as an `adopt` line is (counted in the draft
    notice on a branch, refused elsewhere with `next: tessr sync`); one whose locator a Ledger row records, another
    act having adopted, minted or relinked it there meanwhile, is `E-DRAFT-CONFLICT` at the file. The drafted
    adoptions, and the conflicts."""
    members: set[str] = set()
    errors: list[Diagnostic] = []
    for line, provisional, member in moves.named_drafts:
        if state.names is not None and state.names.declares_in(member.partition("#")[0]):
            continue
        registry = owning_registry(state, member)
        judgement = judgements.get(registry.key) if registry is not None else None
        if judgement is None:
            continue
        if given(judgement.head, provisional, member, state.as_declared) is not None:
            continue
        if member in shielded:
            errors.append(moving.taken_draft(registry, member, shielded[member][2], provisional, line.number,
                                             candidate_location(registry, judgement, member)))
            continue
        if member in judgement.unregistered:
            members.add(member)
    return frozenset(members), errors


def named_draft_errors(state: DesiredState, named: NamesJudgement, moves: moving.Moves,
                       shielded: dict[str, tuple[int, str, str]]) -> tuple[list[Diagnostic], set[str]]:
    """The `draft` lines of drafted names (ADR-34.2.9), each read against the Ledger's `map` and names record: a line
    whose Provisional id the `map` grants is inert, its row that Entry's; one naming no declaring row of the tree is
    `E-MOVES-LINE`; one whose row declares a name the Ledger binds, in any state, is `E-DRAFT-CONFLICT` at the row,
    another clone having bound the name meanwhile; any other names a drafted name. The findings, and each drafted
    row as `<path>:<line>`, which a staged tree on a branch counts in its draft notice rather than refuses."""
    if state.names is None or not any(state.names.declares_in(member.partition("#")[0])
                                      for _, _, member in moves.named_drafts):
        return [], set()
    head = named.head
    bound = {name.name for name in head.names} if head is not None else set()
    rows = {f"{row.path}#{name_key(row.names[0].name, state.slugs)}": row for row in named.rows if row.registry is None}
    errors: list[Diagnostic] = []
    drafted_rows: set[str] = set()
    for line, provisional, member in moves.named_drafts:
        if given(head, provisional, member, state.as_declared) is not None or not state.names.declares_in(member.partition("#")[0]):
            continue
        row = rows.get(member)
        if row is None:
            errors.append(Diagnostic("E-MOVES-LINE", moving.located(line.number),
                                     "the draft line names no declaring row of this tree",
                                     "a declaring row of the Global registry, <file>#<key>", member, moving.MOVES_NEXT,
                                     path=moving.MOVES_FILE))
            continue
        taken = [declared.name for declared in row.names if declared.name in bound]
        if member in shielded:
            taken = [row.names[0].name]
        if taken:
            errors.append(Diagnostic(
                "E-DRAFT-CONFLICT", f"{row.path}:{row.line}:1",
                f'another clone bound {literal(taken[0])} meanwhile, so this drafted row is not its Entry\'s',
                f"a drafted name no Ledger row binds, as {provisional} drafts it", f'{literal(taken[0])} bound',
                f'declare another name in this row and in its draft line, line {line.number} of '
                f'{moving.MOVES_FILE}; or delete both and cite the Entry {name_in_next(taken[0])} names', path=row.path))
            continue
        drafted_rows.add(f"{row.path}:{row.line}")
    return errors, drafted_rows


def branch_acts(git: Git, state: DesiredState, overlay: drafted.Overlay | None) -> int:
    """The drafted acts a branch's tree reads as made that the Default branch's tree does not hold (ADR-34.2.9): the
    count `notice[draft]` prints, a line the branch carries from the Default branch, not recorded yet, being no act
    of the branch's."""
    if overlay is None or not overlay.applied:
        return 0
    landed = {line.text for line in drafted.lines_of(moving.read(CommitTree(git, DEFAULT, state.coordinate),
                                                                 state.as_declared))} \
        if state.coordinate is not None else set()
    return sum(1 for line, _, _, _ in overlay.applied if line.text not in landed)


def names_head(git: Git, state: DesiredState, refs: dict[str, str]) -> ledger.LedgerHead:
    """The global registry's ledger head as last fetched (or local); absent, its initialisation, which binds no name:
    every name a tree declares is then unregistered."""
    key = state.names.key
    if key in refs:
        return ledger.require_head(git, key, refs[key], state.remote)
    return ledger.LedgerHead("", 0, key, (), None, prefixes=(state.names.prefix,), granted=(), projected=True)


def undecided_error(key: str, item: Undecided, declared: bool, undo: str | None = None,
                    bumping: bool = False, earlier: bool = False) -> Diagnostic:
    """`E-CHECK-LEDGER` for an absent ledger whose initialisation does not decide the judged tree; `earlier`, whether an
    earlier fetch alone says that it is absent (`Reach.earlier`); `declared`, whether
    the judged tree's own declaration of the registry is what judges it (AC-135), not the default branch's (AC-134); `bumping`, whether it
    is a schema bump that waits to land."""
    remedy = item.branch if declared else item.bump if bumping and item.bump is not None else item.landed
    return Diagnostic("E-CHECK-LEDGER", ledger.ledger_ref(key),
                      f"the ledger of registry {key} is not in this clone, and its initialisation does not decide the "
                      "judged tree", "a fetched ledger, or a tree its initialisation decides", item.found,
                      ledger.undo_first(key, undo, remedy), path=NOWHERE,
                      after=item.after, wrapped=item.wrapped, earlier=earlier)


STOP_SHALLOW = "shallow"
STOP_CONFIGURATION = "configuration"
STOP_UNFETCHED = "unfetched"
STOP_UNDECIDED = "undecided"


class Reach:
    """What `check` reads of one judged tree before its arms past C1, in its order and each only once asked: whether
    the repository is shallow, C1's reading of the configuration (`configuration`), the ledgers as last fetched,
    and their projection (`project`). `stop` is the first of these at which `check` stops before C4, so before any
    citation is judged: `run` returns there, and the LSP door's semantic tokens read it, so no citation reads refused
    where `check` locates none (what reads grey or red)."""

    def __init__(self, git: Git, index: DerivedIndex, tree_label: str, cache: dict,
                 view: Callable[[DesiredState], LedgerView], overlay: dict[str, bytes] | None = None,
                 proposed: str | None = None, gate: bool = True, opened: Tree | None = None, drafting: bool = False,
                 first: bool = False, observed: bool = False, read: bool = False, base: bool = False):
        """`opened`: the tree an earlier judgement of the run read (`Snapshot`), read again rather than the disk;
        `drafting`, `tessr init`'s draft, every Registry of which is projected as its initialisation (`project`);
        `first`, `check`'s reading, which judges the first configuration by its own (`configuration`); `observed`, a
        judgement after the run's own fetch of the ledgers, which shows they were fetched where no Ledger of the
        view can (ADR-8.2): a Ledger still absent is absent on the remote, and is projected (`project`); so does the
        clone's last fetch where it answers for the view (`LedgerView.answered`), and
        `--fetched` where Tessera ever fetched in this clone. `read`, a read verb's reading, which judges the tree by its
        own configuration where the default branch cannot be located (`configuration`). `base`, the base of
        `--changed` (`configuration`)."""
        self.git, self.index, self.tree_label, self.cache, self.view = git, index, tree_label, cache, view
        self.overlay, self.proposed, self.gate, self.opened = overlay, proposed, gate, opened
        self.drafting, self.first_allowed, self._observed, self.read, self.base = drafting, first, observed, read, base
        self._viewed: tuple[tuple[Any, ...], LedgerView] | None = None

    def _view(self, state: DesiredState) -> LedgerView:
        """The ledgers `view` reads for `state`, read once per run for every state that reads the same ones: the
        horizon's gate and a relocation's verdict read them before C1 decides (`configuration`), and the arms after it
        read the same. A view depends on the default branch's commit, the remote and the declared ledgers' keys
        alone."""
        key = (state.coordinate, state.remote, tuple(state.ledger_keys()))
        viewed = self._viewed
        if viewed is None or viewed[0] != key:
            viewed = (key, self.view(state))
            if not failed():
                self._viewed = viewed
        return viewed[1]

    @kept_property
    def shallow(self) -> bool:
        """Whether the clone's shallow boundary cuts the history from the judged tree's commit down to the Desired
        state's horizon (`shallow_short_of`, ADR-6.2): a shallow clone fetched down to the horizon is judged as a full
        one; with no horizon, or no configuration read, every shallow clone is refused."""
        if not self.git.is_shallow():
            return False
        tree, state = self.configured[0], self.configured[1]
        tip = tree.commit if tree is not None and tree.commit is not None else (state.coordinate if state else None)
        return shallow_short_of(self.git, tip, state.horizon if state is not None else None)

    @kept_property
    def configured(self) -> tuple[Tree | None, DesiredState | None, list[Diagnostic], bool, Form | None]:
        """C1's reading (`configuration`), the state it returns reading the former prefixes the ledgers it views
        record (`reading`, ADR-1.2)."""
        tree, state, errors, readable, form = configuration(self.git, self.index, self.tree_label, self.cache,
                                                            self._view, self.overlay, self.proposed, self.gate,
                                                            self.opened, self.first_allowed, self.read, self.base)
        if state is not None:
            view = self._view(state)
            state = reading(self.git, state, view.refs)
            if not failed():
                self._viewed = ((state.coordinate, state.remote, tuple(state.ledger_keys())), view)
        return tree, state, errors, readable, form

    def as_fetched(self, view: dict[str, str]) -> "Reach | None":
        """This reading as one after the run's own fetch, which left `view`: None where it read another view, or where the
        clone's last fetch did not answer for it, since its projection then differs."""
        if not self.readable or self.ledgers.view != view or not self.ledgers.answered:
            return None
        same = copy.copy(self)
        same._observed = True
        return same

    @property
    def readable(self) -> bool:
        """Whether C1 lets the other arms run (`configuration`)."""
        return self.configured[3]

    @property
    def first(self) -> bool:
        """Whether the judged tree declares the first configuration, the default branch holding none (ADR-8.2)."""
        form = self.configured[4]
        return isinstance(form, Declaration) and form.first

    @kept_property
    def ledgers(self) -> LedgerView:
        """The ledgers of the judged tree's configuration; read only where C1 reads it."""
        return self._view(self.configured[1])

    @property
    def observed(self) -> bool:
        """Whether a fetch shows that a Ledger absent from the view is absent on the remote: the run's own, or the
        clone's last where it answers for the view (`LedgerView.answered`)."""
        return self._observed or self.ledgers.answered

    @property
    def earlier(self) -> bool:
        """Whether the view lacks a declared Ledger for which the clone's last fetch answers, and no fetch of the run's own:
        the run's fetch may still bring it, so a refusal that rests on it asks for that fetch (ADR-26.2.8)."""
        return (self.ledgers.answered and not self._observed
                and any(key not in self.ledgers.refs for key in self.configured[1].ledger_keys()))

    @property
    def declares(self) -> tuple[str, ...]:
        """The keys of the registries the judged tree declares and the default branch does not."""
        bump = self.configured[4]
        return bump.declares if isinstance(bump, Declaration) else ()

    @property
    def counted(self) -> Counted | None:
        """What the numbers of names are in this reading (`counted`); None where C1 reads no configuration."""
        return None if self.configured[1] is None else counted(self.configured[1], self.ledgers.refs, self.declares, self.observed)

    @kept_property
    def projection(self) -> Projection:
        tree, state, _, _, bump = self.configured
        return project(self.git, self.index, state, tree, self.ledgers, self.declares, self.drafting or self.first,
                       bump.redeclares if isinstance(bump, Declaration) else (), self.observed)

    @kept_property
    def stop(self) -> str | None:
        """Where `check` stops before C4: `STOP_SHALLOW`, the run refused as a whole (`shallow_refusal`);
        `STOP_CONFIGURATION`, C1 alone, the configuration unreadable (UGD-7.1); `STOP_UNFETCHED`, C1 and
        `E-CHECK-LEDGER`, no declared ledger in the clone and no fetch of the run's own (`observed`); `STOP_UNDECIDED`, an absent ledger whose initialisation
        does not decide the tree. None where `check` judges citations."""
        if self.shallow:
            return STOP_SHALLOW
        if not self.readable:
            return STOP_CONFIGURATION
        if self.unfetched:
            return STOP_UNFETCHED
        if self.projection.undecided:
            return STOP_UNDECIDED
        return None

    @property
    def unfetched(self) -> bool:
        """Whether nothing shows the ledgers were fetched: not `tessr init`'s draft nor the first
        configuration, no fetch of the run's own (`observed`), and no declared Ledger in the view, outside Local mode
        (`fetched`); an absent Ledger is then never projected."""
        return not (self.drafting or self.first or self.observed or fetched(self.configured[1], self.ledgers.refs))

    def never_fetched(self, key: str) -> bool:
        """Whether a fetch could bring the Ledger of `key`, absent from the view (ADR-22.2.5): the clone holds none
        (`unfetched`), or its view lacks one a landed number shows (`Projection.lacks`), and no fetch answered; the
        Global registry's wherever its declaration has landed (`Counted.fetchable`), which says nothing of the others."""
        if self.unfetched:
            return True
        names = self.counted
        if names is not None and key == names.names.key:
            return names.fetchable
        return key not in self.ledgers.refs and self.projection.lacks

    def ledger_refusal(self, key: str, read: str) -> Diagnostic | None:
        """The finding `check` gives for the Ledger of `key`, a Registry a read's answer needs, where no Ledger of it
        is in the view and none is projected (ADR-8.2 as amended on 2026-12-08, ADR-22.2.5): the read refuses with it,
        never with `E-RESOLVE-UNKNOWN` nor an empty answer, since nothing has decided its numbers. Where nothing shows the
        ledgers were fetched (`unfetched`: the MCP door, a lazy fetch that failed), `E-CHECK-LEDGER` whose `next:` is
        the fetch and then `read`, the read as typed, which makes its own fetch, so the line never leads back to
        itself; else, the projection leaving the Ledger undecided, `check`'s own `E-CHECK-LEDGER`, its `found` and its
        `next:` (`undecided_error`). A view a landed number shows to lack a Ledger (`Projection.lacks`) is read as one
        that fetched none, for every Ledger absent from it (ADR-22.2.5). None where the Ledger is in the view or projected."""
        tree, state, _, _, bump = self.configured
        if key in self.ledgers.refs:
            return None
        undo = self.ledgers.undo.get(key)
        if self.never_fetched(key):
            names = self.counted
            if names is not None and key == names.names.key:
                return names.refusal(drafts_here(self.git, state), read)
            message = f"the ledger of registry {key} is not in this clone"
            return Diagnostic("E-CHECK-LEDGER", ledger.ledger_ref(key), message, "a fetched ledger", "no ref",
                              ledger.undo_first(key, undo, f"{fetch_next(state)} && {read}"), path=NOWHERE)
        item = self.projection.undecided.get(key)
        if item is None:
            return None
        return undecided_error(key, item, isinstance(bump, Declaration) and key in bump.declares, undo,
                               isinstance(bump, Bump), self.earlier)


def shallow_refusal(git: Git, tree_label: str, overlay: dict[str, bytes] | None) -> Outcome:
    """The run in a shallow repository: no arm, one `E-CHECK-SHALLOW`, stamped with the tree it refused."""
    coordinate = ({"tree": "commit", "commit": None} if tree_label == DEFAULT
                  else stamp(git, open_tree(git, tree_label, "", overlay), None))
    refusal = Diagnostic("E-CHECK-SHALLOW", ".git/shallow",
                         "this clone is shallow, so the identity of cited sections cannot be judged",
                         "full history", "a shallow clone", "git fetch --unshallow; in CI, check out with fetch-depth 0",
                         path=NOWHERE)
    return Outcome(coordinate, {}, [refusal], [])


# -- C2 and C3 -----------------------------------------------------------------------------------------------

def shallow_state_error(registry: Registry, judgement: Judgement, entry: EntryState) -> Diagnostic:
    """`E-RESOLVE-SHALLOW` of an Entry whose state needs history the clone lacks (`SHALLOW`), located at its file."""
    locator_path = registry.repo_path(entry.row.locator)
    return shallow_error(locator_path, f"the state of {entry.entry_id}", judgement.shallow_reason,
                         registry.path if registry.is_file else locator_path)


class Sections:
    """The nodes of an Entry's document by the segments of their Addresses, so that judging a Citation of a section
    costs what its Address holds, however many nodes the document has and Citations a file. The id before the segments
    is not read: a draft's nodes answer for its final id too."""

    def __init__(self, nodes: Iterable[str]):
        self.root: dict[str, Any] = {}
        self.listed: dict[int, str] = {}
        for node in nodes:
            level = self.root
            for segment in node.split(".")[1:]:
                level = level.setdefault(segment, {})
            level[""] = level.get("", 0) + 1  # No segment is empty: how many nodes stand at this very Address.

    def held(self, address: str) -> int:
        """How many nodes hold `address`."""
        level = self.root
        for segment in address.split(".")[1:]:
            level = level.get(segment)
            if level is None:
                return 0
        return level.get("", 0)

    def nearest(self, address: str) -> tuple[str, str]:
        """The nearest existing ancestor of `address`, its Entry's id if no other, and the segments of that one's
        children as `E-CITE-SECTION` lists them, empty for none."""
        head, *segments = address.split(".")
        level = found = self.root
        size = at = len(head)
        for segment in segments[:-1]:
            level = level.get(segment)
            if level is None:
                break
            at += 1 + len(segment)
            if "" in level:
                found, size = level, at
        if id(found) not in self.listed:
            children = [segment for segment, below in found.items() if segment and "" in below]
            self.listed[id(found)] = ", ".join(children[:SEGMENTS_LISTED]) + (
                f" and {len(children) - SEGMENTS_LISTED} more" if len(children) > SEGMENTS_LISTED else "")
        return address[:size], self.listed[id(found)]


@dataclass(frozen=True)
class RefusedForm:
    """An Entry whose form is refused (ADR-8.2, RUL-167.3): where, by which code (the first form finding of its
    document), and the Addresses of the nodes its form still reads, a node twice where two nodes reach one Address. A
    Citation of a section of it is judged against those nodes (`section_verdict`), never hidden."""

    location: str
    code: str
    nodes: tuple[str, ...]

    @cached_property
    def sections(self) -> Sections:
        return Sections(self.nodes)

    def held(self, address: str) -> int:
        """How many readable nodes hold `address`."""
        return self.sections.held(address)

    def error(self, citation: Citation, entry_id: str) -> Diagnostic:
        """`E-CITE-SECTION` of a Citation of a section no readable node holds, or two do, its message naming the
        form's refusal."""
        segment = citation.address[len(entry_id) + 1:]
        refused = f"; the entry's form is refused at {self.location} ({self.code}), and "
        if self.held(citation.address) > 1:
            return Diagnostic("E-CITE-SECTION", citation.location,
                              f"{citation.address}: {entry_id} resolves, its section is not one{refused}two of its "
                              f"headings hold {segment}", f"one node at {citation.address}", citation.address,
                              f"repair the form at {place_in_next(self.location)}, then check again: tessr check",
                              path=citation.path)
        return Diagnostic("E-CITE-SECTION", citation.location,
                          f"{citation.address}: {entry_id} resolves, its section does not{refused}a heading its repair "
                          "labels may hold it", f"an address of {entry_id}", citation.address,
                          f"repair the form at {place_in_next(self.location)}, then check again: tessr check; if no heading is meant to "
                          f"hold {segment}, correct the address", path=citation.path)


class RefusedForms(Protocol):
    """What C4 reads of the Entries whose form is refused, by id (`entry_verdict`, `section_verdict`): whether an id is
    one, and its `RefusedForm`. `check` passes the dict C2 built; the LSP door passes `navigation._FormErrors`, which
    judges each Entry only when a Citation asks."""

    def get(self, entry_id: str, default: Any = None) -> RefusedForm | None: ...

    def __contains__(self, entry_id: object) -> bool: ...


def entry_errors(state: DesiredState, registry: Registry, judgement: Judgement, tree: Tree, index: DerivedIndex,
                 relinking: dict[str, str] | None = None, names: ChangedNames | None = None
                 ) -> tuple[list[Diagnostic], dict[str, RefusedForm]]:
    """C2 for one registry, and the entries whose document holds form errors, by id (`RefusedForm`). An
    unbound entry `relinking` names (`relink_conflict_nexts`) gives its `next:`, the relink conflict's, never another
    relink (ADR-5.2); one the default branch of `state`, as last fetched, binds at its recorded file names that
    branch's restore (`unbound_error`). An entry that `names`, the registry's change of names, places elsewhere than
    the tree binds it is unbound by that alone (`ChangedNames.error`). One whose place a second document has is that
    document's finding, C3's, since its restore would write over it (ADR-5.2)."""
    out: list[Diagnostic] = []
    unaddressable: dict[str, RefusedForm] = {}
    titles = LastTitles(tree.git, index, judgement, state.coordinate)
    for number in sorted(judgement.entries):
        entry = judgement.entries[number]
        conflict = (relinking or {}).get(entry.entry_id)
        if names is not None and number in names.misplaced:
            if number in names.refused:
                error = names.error(number)
                out.append(replace(error, about=(error.code, registry.key, number),
                                   next=error.next if conflict is None else conflict))
        elif entry.state == UNBOUND:
            landed = restorable(tree.git, index, judgement, entry, state.coordinate)
            if judgement.second_at(number) is not None:
                continue
            if conflict is None and names is not None:
                conflict = names.unbound_next(number)
            offers = {} if names is None else {"offers": names.offers_alone}
            unbound = unbound_error(tree.git, registry, entry, tree.label, sole_candidate(
                registry, judgement, entry, titled=titles.admit, **offers),
                                    state.default_ref if landed else None, judgement.staged_moves.get(number))
            out.extend(replace(diagnostic, about=(diagnostic.code, registry.key, number),
                               next=diagnostic.next if conflict is None else conflict)
                       for diagnostic in unbound.diagnostics)
        elif entry.state == SHALLOW:
            out.append(shallow_state_error(registry, judgement, entry))
    if registry.is_file:
        out += judgement.row_errors()
    else:
        files = tree.folded(registry.path)
        for path in filter(registry.unrecordable, tree.files(registry.path)):
            refused = portability_error(registry, path, files)
            if refused is not None:
                out.append(refused)
        for path in judgement.candidates:
            outcome = registry.read(registry.locator(path))
            if outcome.kind == REFUSED:
                out.append(form_name_error(registry, path, outcome))
            portable = portability_error(registry, path, files)
            if portable is not None:
                out.append(replace(portable, hides="E-ENTRY-UNREGISTERED") if path in judgement.unregistered
                           else portable)
    resolving = [(number, judgement.entries[number]) for number in sorted(judgement.entries)
                 if judgement.entries[number].resolves]
    contents = {} if registry.is_file else tree.read_many([entry.path for _, entry in resolving])
    for number, entry in resolving:
        if not registry.is_file:
            outcome = registry.read(registry.locator(entry.path))
            if outcome.kind == NUMBERED and outcome.number not in (number, registry.set_aside(entry.row.locator)):
                out.append(Diagnostic("E-ENTRY-NAME", entry.path,
                                      f"the file name states {registry.entry_id(outcome.number)}, but the file is "
                                      f"{entry.entry_id}", f"a name stating {number}, or no number",
                                      f"the number {outcome.number}",
                                      f"rename the file so that its name states {number}, or name it without a number",
                                      path=entry.path))
            elif registry.by_template and not registry.template_names(entry.path) and not registry.included(entry.path):
                out.append(off_template_entry(registry, entry, tree))
        data = judgement.data if registry.is_file else contents[entry.path]
        table = index.entry_addresses(registry, entry.path, data, entry.entry_id, entry.key)
        if table["errors"]:
            first = table["errors"][0]
            unaddressable[entry.entry_id] = RefusedForm(f"{entry.path}:{first['line']}:{first['column']}",
                                                        first["code"], tuple(node[0] for node in table["nodes"]))
        for error in table["errors"]:
            out.append(Diagnostic(error["code"], f"{entry.path}:{error['line']}:{error['column']}", error["message"],
                                  error["expected"], error["found"], error["next"], path=entry.path))
    return out, unaddressable


def off_template_entry(registry: Registry, entry: EntryState, tree: Tree) -> Diagnostic:
    """`E-ENTRY-NAME` of an Entry of a `"named"` storage whose file a move gave a name the template does not name
    (ADR-5.2): the move is followed, the file is still the Entry's, and its `next:` moves it back to its recorded
    path, the template's rendering, since a reader of the folder tells a record from the files beside it by its
    name alone."""
    recorded = registry.repo_path(entry.row.locator)
    if not is_utf8(entry.path):
        return portability_error(registry, entry.path)
    move = renaming(not isinstance(tree, WorktreeTree) or tree.tracked(entry.path), [entry.path, recorded])
    return Diagnostic("E-ENTRY-NAME", entry.path,
                      f"the file of {entry.entry_id} has a name the template of registry {registry.key}, "
                      f"{registry.template.source}, does not name, so a reader of the folder cannot tell it from the "
                      "files beside it", f"a name {registry.template.source} names",
                      posixpath.basename(entry.path), f"move it back: {move}",
                      path=entry.path)


LABELLED_BY_MIGRATE = "tessr registry migrate {key}"
"""The `next:` of a missing required label in a file whose bytes are those of `HEAD`, under a form change `tessr
registry migrate` rewrites (ADR-26.2.9, AC-49): the migration labels every heading of it, and its guard lets it write."""
COMMITTED_FIRST = "commit {path} in a commit that leaves out .tessera/registries.toml"
"""The `next:` of a missing required label in a file that differs from `HEAD`, or that `HEAD` does not hold, under the
same change (ADR-26.2.9, AC-49): the migration refuses to write it (`E-REWRITE-DIRTY`), so its own changes are committed
first, judged by the form the default branch declares, where its heading needs no label."""


def migrating_labels(git: Git, cache: dict, registry: Registry, tree: Tree, found: list[Diagnostic]) -> list[Diagnostic]:
    """`found`, C2's findings for `registry` under a form change that changes its form, each missing required label
    given the one action that ends it (ADR-26.2.9, AC-49) when the working tree declares the form that refuses it and the
    change from the default branch's form is one `migrate` rewrites: `tessr registry migrate <key>` for a file
    whose bytes in `tree` are those of `HEAD`, which the migration writes; for one that differs or that `HEAD` does not
    hold, which it refuses to write, the commit of that file alone first. A working tree whose configuration does not
    validate declares no form, and its findings are left as they are; so is every finding under any other change."""
    labels = [error for error in found if error.code == "E-FORM-LABEL" and error.message == MISSING_LABEL]
    if not labels:
        return found
    default = load_desired(git, cache).registries.get(registry.key)
    try:
        current = validate_worktree(git).registries.get(registry.key)
    except TesseraError:
        return found
    if default is None or current is None or default.is_file or current.is_file or current.form != registry.form \
            or supported_pair(default.form, current.form) not in MIGRATED_PAIRS:
        return found
    paths = sorted({error.path for error in labels}, key=lambda path: path.encode("utf-8", "surrogateescape"))
    judged = tree.blobs(paths)
    head = git.resolve("HEAD")
    held = git.object_ids([f"{head}:{path}" for path in paths]) if head is not None else {}
    unchanged = {path for path in paths
                 if (held.get(f"{head}:{path}") or (None,))[0] == judged.get(path)}
    nexts = {path: LABELLED_BY_MIGRATE.format(key=operand(registry.key)) if path in unchanged
             else COMMITTED_FIRST.format(path=operand(path)) for path in paths}
    return [replace(error, next=nexts[error.path])
            if error.code == "E-FORM-LABEL" and error.message == MISSING_LABEL else error for error in found]


def stated_holder_next(git: Git, index: DerivedIndex, state: DesiredState, registry: Registry, judgement: Judgement,
                       titles: LastTitles, member: str, stated: int | None) -> tuple[str, str] | None:
    """The `next:` of an unregistered candidate, with what `found` then ends with, a text that this line names and does not
    repeat, that states the number of an Entry this clone's Ledger holds and that is
    no plain adoption, None for any other. A pending Entry (AC-30, ADR-26.2.24.7): its relink alone where the candidate
    has the title its number was given under and this clone gave it, else the choice, which names that title, and none
    where the Ledger recorded none; a number of its own alone where the Entry's document landed under another title. An
    Entry bound to another document (ADR-2.2, *The number then goes to the document that landed*), where the default
    branch states its number in `member` and not at its recorded place: the relink `--now`, alone where that branch
    lacks the document the Entry is bound to, else the choice."""
    pending = judgement.stated_pending.get(member)
    if pending is not None:
        given = ledger.granted_under(git, judgement.head.commit, {pending.row.number}).get(pending.row.number, []) \
            if judgement.head.commit else []
        number = pending.row.number
        title, landed = titles.title(member), titles.landed(number)
        if title and landed and title != landed:
            return own_number(registry, pending.entry_id, title), ""
        if any(title and grant.named is not None and ledger.title_line(grant.named) == title
               and grant.clone == held_clone_id(git.git_dir()) for grant in given):
            return command("tessr relink", [pending.entry_id, member]), ""
        was = next((ledger.title_line(grant.named) for grant in given if grant.named is not None), None)
        return relink_or_own(registry, number, was, member, title), unrepeated(pending.entry_id, was)
    entry = judgement.entries.get(stated) if stated is not None else None
    if entry is None or not entry.resolves or not landed_instead(git, index, state, registry, entry.row, member):
        return None
    relink = command("tessr relink", [entry.entry_id, member], "--now")
    if not landed_pending(git, index, registry, entry.row, state.coordinate):
        return relink, ""
    this, other = "row" if registry.is_file else "file", in_next(entry.member, "")
    return (f"if {entry.entry_id} is this {this}: {relink}; if {entry.entry_id} is {other or f'the {this} that {entry.entry_id} is bound to'}: "
            f"take {entry.entry_id} out of {'this row' if registry.is_file else 'this file' + chr(39) + 's name and first line'}, "
            "then adopt it: tessr adopt <its path> --plan",
            "" if other else f"; {entry.entry_id} is bound to {literal(entry.member)}")


def unregistered_errors(state: DesiredState, registry: Registry, judgement: Judgement,
                        removal: Callable[[EntryState], str | None], drafted: frozenset[str],
                        relinking: dict[str, str] | None, fetched: bool,
                        claimed: Callable[[str, int], str], flown: dict[str, str] | None = None,
                        fresh: Callable[[int], bool] = lambda number: False,
                        holder: Callable[[str, int | None], tuple[str, str] | None] = lambda member, stated: None,
                        names: ChangedNames | None = None, titles: LastTitles | None = None) -> list[Diagnostic]:
    """C3 for one registry (the caller decides by tree kind); a file whose name the template refuses, or whose name is
    not portable, is that defect's one error (`E-FORM-NAME`, `E-FORM-PORTABLE`), since it cannot be adopted as named.
    A file git proves to be an exact move of the file of an entry that does not follow it is named as that file, its `next:` the move back
    alone, `git mv <path> <its recorded path>` (AC-29, ADR-26.2.24.7): the adoption under a new number is no route the
    line offers. A candidate stating the number of an Entry the Ledger holds gets what `holder` gives
    (`stated_holder_next`). A candidate stating a number above the counter of this clone's ledger view, in a clone of a remote, may
    have been granted by another clone since: its `found` says so and its `next:` is the view notice's fetch first
    (AC-219), whatever else its registry holds; its message says what the number is if the fetch leaves it
    above, one never granted, claimed by the plan of `claimed(member, number)` (`resolution.claim`, ADR-26.2.21) or
    renamed. But
    a candidate whose `next:` would be the adoption, a file or a row stating a number no commit of this clone
    states (`fresh`, `resolution.uncommitted`), as a file another numbering tool just wrote, is given the adoption
    before any fetch: no fetch can make it resolve, and `tessr adopt` reads the remote's ledger before it grants. A
    candidate an `adopt` or `draft` line of the tree's moves file names (`drafted`) is a draft that sync adopts in its
    turn, whatever number its name states: its `next:` names `tessr sync` (ADR-2.2, ADR-34.2.9). Otherwise the
    `next:` names who the candidate may be (AC-30): `relink` to the unbound entry whose number its name
    states; for a name stating a released number, which is never granted again, the rename to a name stating none,
    then `adopt`; `adopt` alone for a name stating a number no unbound entry has, or in a registry holding no unbound
    entry, and for a candidate `citations.debt` lists, which its owner kept as older material, the named choice of that
    adoption or its exclusion in `registries.<key>.storage.exclude`; else the named choice (ADR-26.2.24.7) between `relink` to its one unbound entry, or to one of its unbound
    entries, and `adopt`, each after its `if`. Wherever it names the adoption, it names its plan, `tessr adopt <path>
    --plan`, whose own `next:` is the apply (ADR-26.2.24.7). A candidate `relinking` names, the path of a line of a
    standing relink conflict
    (`relink_conflict_nexts`), gives that conflict's `next:` whatever else holds, never another relink (ADR-5.2). A
    row or file stating the number of a removed entry of a temporary registry names it and the commit `removal` gives, and its
    `next:` is to delete it or reopen it under a new number, never `tessr adopt`, which refuses a taken number; in a
    durable registry it is adopted when it is that very document, and any other gets the choice that the adoption prints
    (`removed_number_error`, ADR-2.2).
    While `names`, the registry's change of names, leaves an entry refused, every candidate that no line drafts and
    that states no pending entry's id has the `next:` of its own entry's finding, else of the first one
    (`ChangedNames.next_of`), and no choice between entries. A file the branch did not create gets the merge of the
    default branch (`ChangedNames.inherited`), and one that holds the text of an entry whose own file holds another the
    choice between the two (`ChangedNames.beside`), be it the exact move of a retired entry's file too. One that may be
    the document of an entry whose own file says it no better gets that choice before what else it would get
    (`ChangedNames.asked`), its message saying what the entry was. No `next:`
    relinks an entry to a file that `names` says is another's (`ChangedNames.offers`, ADR-5.2). A second document at the
    place of an entry is that finding, whose place gives its message and its `next:` (`Judgement.seconds`), unless a line
    drafts it or `names` speaks of the entry. A relink stands alone only under the entry's last title (`titles`), else it
    is one of two actions.
    `flown`, given for a registry whose storage is in flight (`storages_in_flight`), gains the location of each
    finding whose `next:` an adoption would otherwise clear, with its candidate: `in_flight_nexts` names its route."""
    unbound = sorted((entry for entry in judgement.entries.values() if entry.state == UNBOUND),
                     key=lambda entry: entry.row.number)
    by_number = {entry.row.number: entry for entry in unbound}
    released = {number for number, entry in judgement.entries.items() if entry.state == RELEASED}
    waiting = names.next_of if names is not None else lambda member: None

    def possible(member: str) -> list[EntryState]:
        """The unbound entries that the file may be: several, where no text tells them apart, else the one that its title does
        not tell apart either."""
        several = unbound if names is None else names.several(member, by_number)
        return several if len(several) > 1 or names is None else \
            [entry for entry in several if names.offers(entry.row.number, member)]

    def relinked(entry: EntryState, member: str) -> tuple[str, str]:
        if titles is None:
            return command("tessr relink", [entry.entry_id, member]), ""
        return titles.relinking(entry.row.number, member)

    def second_at(member: str) -> SecondDocument | None:
        second = judgement.seconds.get(member)
        spoken = names is not None and second is not None and second.number in names.members
        return None if spoken or member in drafted else second

    def held_next(member: str, stated: int | None) -> tuple[str, str] | None:
        """The `next:` of a candidate that an entry of the Ledger may have, and what `found` then ends with: a text that the
        line names and does not repeat (ADR-26.2.24.14)."""
        earlier = judgement.earlier_files.get(member)
        if earlier is not None and (names is None or names.offers(earlier.row.number, member)):
            return relinked(earlier, member)
        held = holder(member, stated)
        if held is not None:
            return held
        if names is not None and member in names.beside:
            return names.beside_next(member), names.bound_said(member)
        lost = names.homeless(member) if names is not None else None
        if lost is not None and judgement.entries[lost].state == PENDING:
            line = command("tessr relink", [registry.entry_id(lost), member])
            return line if judgement.recorded.holds(lost, judgement.tree.blobs([member])[member]) else \
                f"if it is {registry.entry_id(lost)}, moved: {line}; if it is a new document: {adoption(member)}", ""
        entry = by_number.get(stated)
        if entry is not None and (registry.is_file or names is None or names.offers(stated, member)):
            return relinked(entry, member)
        return None

    def unasked(member: str, stated: int | None) -> str:
        line = remedy(member, stated)
        return line if names is None or member in drafted or member not in names.asked else names.asked_next(member, line)

    def remedy(member: str, stated: int | None) -> str:
        if member in drafted:
            return "tessr sync"
        held = held_next(member, stated)
        if held is not None:
            return held[0]
        if stated is not None:
            return renaming_next(member, in_index(judgement.tree, member)) if not registry.is_file and (stated in released or stated in by_number) else adoption(member)
        adopt, entries = adoption(member), possible(member)
        if not entries:
            return adopt
        if len(entries) == 1 and judgement.lines.get(entries[0].row.number, member) != member:
            return f"if it is that entry: {moving.LINE_ELSEWHERE_NEXT}; if it is a new document: {adopt}"
        if len(entries) == 1:
            return f"if it is that entry: {command('tessr relink', [entries[0].entry_id, member])}; if it is a new document: {adopt}"
        listed = ", ".join(entry.entry_id for entry in entries)
        return (f"if it is one of the unbound entries {listed}: {command('tessr relink', [Blank('<its id>'), member])}; if it is a new document: "
                f"{adopt}")

    places = Places(entry.row for entry in judgement.entries.values() if entry.state == REMOVED)

    def removed_there(member: str) -> EntryState | None:
        """The removed Entry that keeps the place of a row keyed by its text (ADR-2.2)."""
        holder = places.holder(registry.locator(member)) if registry.is_file else None
        return judgement.entries[holder.number] if holder is not None else None

    def text_of(member: str) -> str | None:
        """The blob of the candidate's text."""
        if not registry.is_file:
            return judgement.tree.blobs([member])[member]
        row = judgement.rows.find(registry.locator(member)[1:])
        return judgement.tree.git.object_oid("blob", judgement.data[row.start:row.end])

    def offered(member: str, stated: int | None) -> str:
        """`unasked`, save for a candidate whose `next:` would be the adoption's plan alone and whose name holds a number
        that the declaration does not read (`unread_next`, ADR-5.2), or which `citations.debt` lists, the owner having kept it as
        older material: the named choice of the exclusion or the adoption (ADR-26.2.24.7)."""
        plain = unasked(member, stated)
        if plain != adoption(member):
            return plain
        if stated is None and registry.unread(member) is not None:
            return unread_next(registry, member)
        if not state.in_debt(member):
            return plain
        return f"if it is a record: {plain}; if it is not: exclude it in registries.{registry.key}.storage.exclude"

    def finding(location: str, message: str, expected: str, found: str, member: str,
                stated: int | None) -> Diagnostic:
        second = second_at(member)
        if second is not None:
            return replace(second.error("E-ENTRY-UNREGISTERED", location, state.default_ref,
                                        registry.path if registry.is_file else member),
                           about=("E-ENTRY-UNREGISTERED", registry.key, second.number))
        removed = judgement.entries.get(stated) if stated is not None else removed_there(member)
        if removed is not None and removed.state == REMOVED and stated is not None and not registry.is_temporary:
            gone = Removal(removal(removed) or "", removed.row.locator, removed.row.blob)
            if gone.blob != text_of(member):
                other = removed_number_error(registry, stated, member, gone, registry.is_file or in_index(judgement.tree, member))
                return replace(other, code="E-ENTRY-UNREGISTERED", location=location,
                               path=registry.path if registry.is_file else member)
        elif removed is not None and removed.state == REMOVED:
            return _revived(location, registry.path if registry.is_file else member, message, expected, registry,
                            removed, removal(removed))
        counter = above_view(state, judgement.head, stated)
        if flown is not None:
            flown[location] = member
        if counter is None or member in drafted:
            held = held_next(member, stated) if member not in drafted else None
            return adoption_said(Diagnostic("E-ENTRY-UNREGISTERED", location, message, expected, found + (held or ("", ""))[1],
                                            offered(member, stated), path=registry.path if registry.is_file else member))
        entry_id = registry.entry_id(stated)
        if unasked(member, stated) == adoption(member) and fresh(stated):
            return adoption_said(Diagnostic(
                "E-ENTRY-UNREGISTERED", location, f"{message}; {above_view_fresh(entry_id, counter)}", expected,
                found, offered(member, stated), path=registry.path if registry.is_file else member))
        route = claimed(member, stated)
        return fetch_dependent(lambda fetched: Diagnostic(
            "E-ENTRY-UNREGISTERED", location,
            f"{message}; {above_view_after(route) if fetched else above_view_before(entry_id, counter)}", expected,
            above_view_found(entry_id, counter, fetched),
            f"{fetched_unknown(entry_id)}: claim it: {route}" if fetched
            else refetch(judgement.tree.label),
            path=registry.path if registry.is_file else member), fetched)

    out: list[Diagnostic] = []
    files = Folded(()) if registry.is_file else judgement.tree.folded(registry.path)

    def add(member: str, diagnostic: Diagnostic) -> None:
        instead, said = (relinking or {}).get(member), ""
        if instead is None and member not in drafted and member not in judgement.stated_pending:
            instead = waiting(member)
            said = names.refilled_said(member) if instead is not None else ""
        if instead is None and member not in drafted and names is not None and member in names.inherited:
            instead = names.merge_next
        if instead is not None and flown is not None:
            flown.pop(diagnostic.location, None)
        out.append(diagnostic if instead is None else adoption_said(
            replace(diagnostic, next=instead, found=diagnostic.found + said)))

    for member in judgement.unregistered:
        if registry.is_file:
            row = judgement.rows.find(registry.locator(member)[1:])
            add(member, finding(f"{registry.path}:{row.key_line}:{row.key_column}",
                                f"the row {row.key} of registry {registry.key} is not registered: no ledger row "
                                "resolves to it", "every row of the file an entry", f"the unregistered row {row.key}",
                                member, row.number))
            continue
        outcome = registry.read(registry.locator(member))
        if outcome.kind == REFUSED or portability_error(registry, member, files) is not None:
            continue
        message = f"the file is a candidate of registry {registry.key} and no ledger row resolves to it"
        owner = names.documents.get(member) if names is not None and waiting(member) is not None else None
        if owner is not None and names.judgement.entries[owner].state != RETIRED:
            message = f"the file is {registry.entry_id(owner)}'s document, moved from {names.left(owner)}"
        elif names is not None and member in names.asked:
            message = names.asked_message(member)
        moved = judgement.moved_files.get(member)
        if moved is not None and names is not None and moved.registry == registry.key and (
                member in names.beside or not names.offers(moved.entry.row.number, member)):
            moved = None
        if moved is not None and second_at(member) is None:
            add(member, Diagnostic("E-ENTRY-UNREGISTERED", member, message, "every candidate an entry",
                                   moved_file(moved.entry.entry_id, moved.recorded, moved.retired),
                                   renaming(True, [member, moved.recorded]), path=member))
            continue
        held = registry.unread(member)
        add(member, finding(member, message + (HOLDS_SAID.format(n=held) if held is not None else ""),
                            "every candidate an entry", "an unregistered file", member,
                            outcome.number if outcome.kind == NUMBERED else None))
    return out


FOR_GOOD = "; adopting it gives it a number for good"
"""What the message of an `E-ENTRY-UNREGISTERED` ends with when its `next:` names `tessr adopt`, alone or in the
named choice (ADR-26.2.24.7, AC-30): what a reader must know of the command before pasting it, stated in the line
read first, since a `next:` says nothing after its command."""
FOR_GOOD_DRAFTED = "; adopting it here drafts it, its number granted at tessr draft stop"
"""`FOR_GOOD` on a tree that drafts every act (ADR-34.2.9), where `tessr adopt` writes a line of `.tessera/moves` and
grants nothing (`drafted_adoption_said`)."""


HOLDS_SAID = "; its name holds {n}"
"""What the message of an `E-ENTRY-UNREGISTERED` ends with for a file whose name holds a number that its registry does not
read (`Registry.unread`, ADR-5.2), after `FOR_GOOD` when it holds it: the last clause, read before the choice."""
_HOLDS_TAIL = re.compile("; its name holds [0-9]+$")


def _holds_tail(message: str) -> tuple[str, str]:
    """`message` split before its `HOLDS_SAID` clause, which stays last: the rest, and the clause or ``."""
    found = _HOLDS_TAIL.search(message)
    return (message, "") if found is None else (message[:found.start()], found.group(0))


STILL_CARRIED = "; this draft still carries it"
"""What the message of an `E-CITE-STALE` at a draft's own declaration ends with (`draft_error`)."""
DECLARED_STALE_NEXT = "tessr sync"
"""The `next:` of an `E-CITE-STALE` at a draft's own declaration (`draft_error`): the sync that renames the draft."""
GRANTED_DRAFT_NEXT = ("a validation granted this draft and its commit never landed; the next validation renames it under "
                      "its number (an agent shows its plan to its human): tessr draft stop --plan")
"""`DECLARED_STALE_NEXT` on a tree that drafts every act (ADR-34.2.9), where `tessr sync` writes nothing and answers
the validation's plan: the one command that renames a draft a validation already granted is the validation, which
judges the draft as its own (`Drafts.validating`) and finishes it (`drafted_stale_said`)."""


def drafted_stale_said(error: Diagnostic) -> Diagnostic:
    """`error`, its `next:` `GRANTED_DRAFT_NEXT` in place of `DECLARED_STALE_NEXT`, on a tree that drafts every act:
    an `E-CITE-STALE` at a draft's own declaration, the draft a validation granted and no commit of it landed. Any
    other finding as it is."""
    if error.code != "E-CITE-STALE" or error.next != DECLARED_STALE_NEXT or not error.message.endswith(STILL_CARRIED):
        return error
    return replace(error, next=GRANTED_DRAFT_NEXT)


def drafted_adoption_said(error: Diagnostic) -> Diagnostic:
    """`error`, its message ending `FOR_GOOD_DRAFTED` in place of `FOR_GOOD`, on a tree that drafts every act, a
    `FOREIGN_SAID` clause kept last; any other finding as it is."""
    head, tail = _holds_tail(error.message)
    if error.code != "E-ENTRY-UNREGISTERED" or not head.endswith(FOR_GOOD):
        return error
    return replace(error, message=head.removesuffix(FOR_GOOD) + FOR_GOOD_DRAFTED + tail)


def adoption_said(error: Diagnostic) -> Diagnostic:
    """`error`, an `E-ENTRY-UNREGISTERED` whose `next:` is one action of its own, its message ending `FOR_GOOD`
    exactly when that action names `tessr adopt`, alone, in the named choice, or as the last step of a route (AC-30);
    any other finding as it is. A candidate above the Ledger view is not given it: its `next:` is the fetch, and
    under a fetch its line is among the choices ADR-26.2.24.7 leaves to a later ruling. Applied again after a `next:`
    changes (`in_flight_nexts`). A `FOREIGN_SAID` clause stays last."""
    if error.code != "E-ENTRY-UNREGISTERED":
        return error
    head, tail = _holds_tail(error.message)
    bare = head.removesuffix(FOR_GOOD)
    return replace(error, message=(bare + FOR_GOOD if "tessr adopt " in error.next else bare) + tail)


def storages_in_flight(git: Git, state: DesiredState, tree: Tree) -> frozenset[str]:
    """The registries whose `storage` table the configuration of a staged tree or a commit changes against the
    Desired state's (ADR-8.2), read as plain TOML: `tessr adopt` refuses their candidates `E-ADOPT-CONFIG` until that
    change lands. None for the working tree, and with no default-branch commit to compare with."""
    if tree.kind not in ("index", "commit") or state.coordinate is None:
        return frozenset()
    try:
        judged = toml.loads((tree.read(REGISTRIES_FILE) or b"").decode("utf-8"))
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return frozenset()
    desired = plain_config(git, state.coordinate)[REGISTRIES_FILE]
    return frozenset(key for key in state.registries if storage_changes(desired, judged, [key]))


def in_flight_registries(git: Git, tree: Tree) -> dict[str, Registry]:
    """The registries the configuration of `tree` declares, as their storage reads once that configuration lands
    (`in_flight_nexts`); none when it holds no configuration, as a commit older than the configuration, the base a
    debt's growth is judged against (`debt_growth`), and none when it does not validate, whose own refusal C1 gives."""
    configured = tree.read(REGISTRIES_FILE)
    if configured is None:
        return {}
    contents = {REGISTRIES_FILE: configured}
    documents, diagnostics = validate_documents(contents, format_context(git))
    if diagnostics or REGISTRIES_FILE not in documents:
        return {}
    return state_from(documents, None, contents[REGISTRIES_FILE]).registries


@dataclass(frozen=True)
class Placed:
    """Where a staged tree's candidates of the route stand (ADR-8.2 as amended on 2026-12-08): whether a path's index
    bytes differ from `HEAD`'s, or `HEAD` lacks it (`staged`), and, by Registry, the candidates `HEAD`'s tree holds
    (`held`), read once asked; and whether the index holds the configuration's change and nothing else, the paths given
    aside, with no git operation under way (`alone`), so that a commit of the whole index holds that change alone."""

    staged: Callable[[str], bool]
    held: Callable[[Registry], frozenset[str]]
    alone: Callable[[list[str]], bool]


def in_flight_nexts(errors: list[Diagnostic], flown: dict[str, tuple[Registry, str]], where: Landing | None,
                    landed: Callable[[Registry], frozenset[str]],
                    left_out: Callable[[Registry, str], bool], placed: Placed | None = None,
                    ahead: Mapping[str, tuple[str, str]] = {}, remote: str = "") -> list[Diagnostic]:
    """`errors` with the `next:` of each `E-ENTRY-UNREGISTERED` `flown` names, by location, its Registry and candidate,
    the order that passes (ADR-8.2): the storage change lands without the candidates, then they are adopted, in the
    rows of ADR-26.2.19's table, where the user stands (`where`). In a staged tree, `placed` sorts the candidates of
    one Registry among `errors` (ADR-8.2 as amended on 2026-12-08): the **staged** ones, whose path (the file of a
    File registry's rows) `placed.staged` names, go into one `git restore --staged --`, the file once; the **carried**
    ones, which `HEAD` holds (`placed.held`) and the default branch does not (`landed`), no restore can leave out,
    so the landing names them, as a commit's does; a staged one may be carried too; any other, which the default
    branch holds, needs nothing; every one goes into one `tessr adopt`, in path order. A
    commit (`where` None), as CI judges one, has nothing to unstage: its route lands the change without the candidates
    the commit brings first; one the default branch already holds (`landed`) cannot be left out of the change, and
    keeps its own `next:`. A candidate the changed storage itself leaves out (`left_out`: an `exclude` pattern of the
    change, say) is no candidate once it lands, so its route ends at the landing: `tessr adopt` would refuse it
    (ADR-26.2.24.7). `ahead`, by Registry, is the one `next:` of every such finding of it while the change makes a
    candidate of a file `HEAD` holds as none, and what ends its `found` (`landed_ahead`). `remote`, the remote a commit's route lands on. Each message then says whether its `next:` adopts
    (`adoption_said`)."""
    named: dict[str, list[str]] = {}
    registries: dict[str, Registry] = {}
    for error in errors:
        if error.code == "E-ENTRY-UNREGISTERED" and error.location in flown:
            registry, member = flown[error.location]
            if registry.key in ahead or where is None and member in landed(registry):
                continue
            registries[registry.key] = registry
            named.setdefault(registry.key, []).append(member)
    routes = {}
    for key, members in named.items():
        registry = registries[key]
        members = sorted(set(members), key=lambda member: member.encode("utf-8", "surrogateescape"))
        adopted = [member for member in members if not left_out(registry, member)]
        if where is None or placed is None:
            routes[key] = committed_route(key, members, adopted, remote)
            continue
        staged = [member for member in members if placed.staged(registry.path if registry.is_file else member)]
        restored = ([registry.path] if staged else []) if registry.is_file else staged
        carried = [member for member in members if member in placed.held(registry) and member not in landed(registry)]
        routes[key] = in_flight_route(key, restored, carried, adopted, where, placed.alone(restored))
    out = []
    for error in errors:
        if error.code == "E-ENTRY-UNREGISTERED" and error.location in flown:
            registry, member = flown[error.location]
            if registry.key in ahead:
                route, left = ahead[registry.key]
                error = adoption_said(replace(error, found=error.found + left, next=route))
            elif registry.key in routes and member in named[registry.key]:
                error = adoption_said(replace(error, next=routes[registry.key]))
        out.append(error)
    return out


def placed_in(git: Git, index: DerivedIndex, tree: Tree) -> Placed:
    """Where the staged tree `tree`'s candidates stand against `HEAD` (`Placed`): with no `HEAD`, every path is staged
    and `HEAD` holds no candidate."""
    if tree.commit is None:
        return Placed(lambda path: True, lambda registry: frozenset(), lambda restored: False)
    staged = changed_paths(git, tree, tree.commit) or set()
    held: dict[str, frozenset[str]] = {}

    def at_head(registry: Registry) -> frozenset[str]:
        if registry.key not in held:
            held[registry.key] = frozenset(judge(git, registry, None, CommitTree(git, "HEAD", tree.commit),
                                                 index).candidates)
        return held[registry.key]

    return Placed(staged.__contains__, at_head, lambda restored: staged - {*restored} == {REGISTRIES_FILE}
                  and not under_way(git, True))


def landed_ahead(git: Git, index: DerivedIndex, state: DesiredState, tree: Tree, judgements: dict[str, Judgement],
                 candidates: Iterable[tuple[Registry, str]]) -> dict[str, tuple[str, str]]:
    """By Registry, the `next:` of its unregistered `candidates`, and what ends their `found`, the patterns that a `next:`
    does not repeat (ADR-26.2.24.14), while its storage in flight makes a candidate of a file
    that `HEAD` (a commit's first parent) holds and that `HEAD`'s own configuration makes none (ADR-8.2): no restore
    leaves it out, no adoption precedes the landing, and a protected default branch refuses the tree that would land. It
    lands first the patterns that exclude those files, for a Ledger that has granted no number those alone that keep its
    projection from deciding (`_undeciding`); a File registry excludes no row, so its change lands without them. A file
    `HEAD` binds to an Entry whose recorded place the change gives to another file is never excluded, which would leave
    the Entry to that other file: its rename lands before anything else."""
    head = tree.commit if tree.kind == "index" else git.resolve(f"{tree.commit}^1")
    if head is None:
        return {}
    named: dict[str, tuple[Registry, list[str]]] = {}
    for registry, member in candidates:
        named.setdefault(registry.key, (registry, []))[1].append(member)
    beneath, before = CommitTree(git, "HEAD", head), registries_at(git, head) or {}
    where = landing(git, tree, state.remote, state.default_branch)
    out = {}
    for key, (registry, members) in named.items():
        judgement = judgements[key]
        own = judge(git, before[key], judgement.head, beneath, index, state.coordinate) if key in before else None
        members = sorted(members, key=lambda member: member.encode("utf-8", "surrogateescape"))
        bound = {entry.member: number for number, entry in own.entries.items() if entry.resolves} if own else {}
        taken = [(member, entry.path) for member in members if not registry.is_file and member in bound
                 and (entry := judgement.entries[bound[member]]).resolves]
        if taken:
            renames = " and of ".join(f"{file_in_next(member)}, whose place {in_next(place, 'another file')} takes,"
                                       for member, place in taken)
            out[key] = out_of_operation(where, f"{lands_as(where, f'the rename of {renames} alone')}, run tessr sync, "
                                               "then make this change again"), ""
            continue
        held = judge(git, registry, None, beneath, index).candidates
        alone = [member for member in members if member in held and (own is None or member not in own.candidates)]
        if alone and never_granted(git, state, registry, judgement.head):
            alone = _undeciding(registry, judgement, alone) or alone
        if not alone:
            continue
        if registry.is_file:
            rows = [in_next(registry.locator(member)[1:], "") for member in alone]
            noun, them = ("row", "it") if len(alone) == 1 else ("rows", "them")
            change = (f"this change without the {noun} {', '.join(rows) if all(rows) else 'named above'} of "
                      f"{file_in_next(registry.path)}")
            said, adopt = f"then write {them} back and adopt {them}", adoption(*alone)
            out[key] = out_of_operation(where, f"{_committed(where, change)}, {said}: {adopt}" if where.on_default else
                                        land(change, where.remote, where.branch, adopt, said)), ""
            continue
        patterns = ", ".join(detect.toml_string(wildmatch.literal(registry.locator(member))) for member in alone)
        plain = all(in_next(registry.locator(member), "") for member in alone)
        said = f"the patterns {patterns}" if plain else "a pattern for each file named above,"
        out[key] = split_next(where, [(f"{said} added to registries.{key}.storage.exclude", frozenset()),
                                      ("this change", frozenset())], {REGISTRIES_FILE: {}}), "" if plain else f"; the patterns: {patterns}"
    return out


def _undeciding(registry: Registry, judgement: Judgement, members: list[str]) -> list[str]:
    """Those of `members` that keep the projection of a Ledger that has granted no number from deciding (ADR-8.2): each
    states no number, or one that another candidate of the storage states too."""
    def stated(member: str) -> int | None:
        if registry.is_file:
            return judgement.rows.find(registry.locator(member)[1:]).number
        outcome = registry.read(registry.locator(member))
        return outcome.number if outcome.kind == NUMBERED else None

    numbers = Counter(map(stated, judgement.unregistered))
    return [member for member in members if (number := stated(member)) is None or numbers[number] > 1]


def committed_route(key: str, members: list[str], adopted: list[str], remote: str) -> str:
    """The route of `in_flight_nexts` for Registry `key` in a commit, as CI judges one (ADR-8.2): nothing to unstage,
    so the storage change lands without `members` first, then the adoption of `adopted`, those of them the change
    keeps candidates, is planned (ADR-26.2.24.7); none, and the route ends at the landing."""
    route = f"land the change to registries.{key}.storage without {files_in_next(members)}"
    adopt = adoption(*adopted)
    return f"{route} first, then adopt again: {after_fetch(remote, adopt)}" if adopted else route


def in_flight_route(key: str, restored: list[str], carried: list[str], adopted: list[str], where: Landing,
                    alone: bool) -> str:
    """The route of `in_flight_nexts` for Registry `key` in a staged tree (ADR-8.2 as amended on 2026-12-08): unstage
    `restored`, when it names any, and commit the storage change; then land it: without `carried`, the candidates
    `HEAD` holds that no restore can leave out, first, as a commit's route reads; else pushed to the default branch
    with a remote, committed in Local mode, merged into it from another branch; then plan the adoption of `adopted`,
    whose plan names the apply (ADR-26.2.24.7); with none to adopt, the landing ends it. Where the index holds anything
    else, or a git operation is under way (not `alone`), a commit of the whole index would take it, so the landing is
    words (ADR-26.2.24.2)."""
    if not alone:
        route = f"land the change to registries.{key}.storage alone"
        return f"{route} first, then adopt again: {after_fetch(where.remote, adoption(*adopted))}" if adopted else route
    restore = "git restore --staged -- " + " ".join(map(named_file, restored)) + " && " if restored else ""
    commit = f"{restore}{commit_staged(f'Change the storage of {key}')} -- {REGISTRIES_FILE}"
    adopt = adoption(*adopted) if adopted else None
    if carried:
        route = (f"{commit}; land the change to registries.{key}.storage without "
                 f"{files_in_next(carried)} first")
        if adopt and not where.on_default:
            adopt = after_fetch(where.remote, adopt)
        return f"{route}, then adopt again: {adopt}" if adopt else route
    branch = operand(where.branch)
    if not where.on_default:
        landing = land("that commit", where.remote, where.branch, adopt or "", "and adopt again")
        return f"{commit}; then {landing}" if adopt else f"{commit}; {landing}"
    landed = commit if not where.remote else f"{commit} && git push {operand(where.remote)} {branch}"
    return f"{landed} && {adopt}" if adopt else landed


def _revived(location: str, path: str, message: str, expected: str, registry: Registry, entry: EntryState,
             commit: str | None) -> Diagnostic:
    """`E-ENTRY-UNREGISTERED` for a row or file a tree holds, or brings back, whose number a removal took,
    located at `location` in the file `path`: its `found` names the entry and the removing commit, and its `next:` is
    to delete it or reopen it under a new number (ADR-16.2), under another title in a table keyed by its text, whose
    removed row keeps its key (ADR-2.2)."""
    held = "row" if registry.is_file else "file"
    by = f"removed by commit {commit[:12]}" if commit is not None else "removed"
    under = "another title" if table_rows(registry) and registry.rows.key == TEXT_KEY else "a new number"
    return Diagnostic("E-ENTRY-UNREGISTERED", location, message, expected, f"the {held} of {entry.entry_id}, {by}",
                      f"if its work is done: delete this {held}; if it goes on, reopen it under {under}, move its "
                      f'text there and delete this {held}: tessr mint {registry.key} "<title>"', path=path)


# -- C6 ------------------------------------------------------------------------------------------------------

def table_rows(registry: Registry) -> bool:
    return registry.is_file and registry.rows.on == TABLE


def judges_entries(registry: Registry) -> bool:
    """Whether C6 judges the registry's entries one by one: it declares a shape with per-entry rules, or, for a
    registry of table rows, `max_bytes`, the one rule a table row takes."""
    shape = registry.shape
    if shape is None:
        return False
    return shape.max_bytes is not None if table_rows(registry) else shape.judges_entries


def shape_findings(state: DesiredState, registry: Registry, judgement: Judgement, tree: Tree,
                   head: ledger.LedgerHead | None, numbers: Callable[[int], bool],
                   old: Mapping[int, Sizes | None] | None = None) -> dict[int, list[Diagnostic]]:
    """C6's per-entry findings for one registry declaring a shape, by entry number: every
    resolving entry whose number `numbers` selects, read through its registry's form, a document holding form
    errors included (a section written twice under a label rule is also two nodes reaching one address); a table row,
    by its bytes alone. An entry `old` holds, an old Entry, is judged by its caps alone, each raised under the ratchet
    to the size at the baseline that `old` gives, the plain caps where it gives None (ADR-21.2). The caller decides by
    tree kind."""
    if not judges_entries(registry):
        return {}
    old = old or {}
    entries = [judgement.entries[number] for number in sorted(judgement.entries)
               if judgement.entries[number].resolves and numbers(number)]
    contents = {} if registry.is_file else tree.read_many(sorted({entry.path for entry in entries}))
    pattern = token_pattern(state.prefixes(), state.relaxed())
    owners = owner_keys(state)
    granted = dict(head.granted) if head is not None else {}
    out: dict[int, list[Diagnostic]] = {}
    for entry in entries:
        number = entry.row.number
        facts = EntryFacts(entry.entry_id, registry.key, granted.get(number), (), owners)
        shift = 0
        if registry.is_file:
            row = judgement.rows.find(entry.key)
            if row is None:
                continue
            if table_rows(registry):
                found = row_document(registry, row, judgement.data, facts, old.get(number))
                if found:
                    out[number] = found
                continue
            piece, shift = judgement.data[row.start:row.end], row.line - 1
        else:
            piece = contents.get(entry.path)
            if piece is None:
                continue
        found = []
        with leftout.reading(entry.path, piece):
            found = shaped_document(registry, entry.path, piece, shift, facts, pattern, old.get(number),
                                    number in old)
        if found:
            out[number] = found
    return out


def _diagnostic(path: str, finding: Finding) -> Diagnostic:
    return Diagnostic(finding.code, f"{path}:{finding.line}:{finding.column}", finding.message, finding.expected,
                      finding.found, finding.next,
                      rewrites=() if finding.rewrite is None else (Rewrite(path, *finding.rewrite),), path=path,
                      about=(finding.code, path, finding.line, finding.column, finding.rule))


def shaped_document(registry: Registry, path: str, piece: bytes, shift: int, facts: EntryFacts,
                    pattern: re.Pattern[str], baseline: Sizes | None = None, old: bool = False) -> list[Diagnostic]:
    """C6's findings of one document of `registry`: `piece`, the bytes of the file at `path` or
    of a row of it starting `shift` lines below its first, judged by the registry's shape through its form, `facts`
    completed with the citations `pattern` scans in it. An `old` Entry is judged by its caps alone, against
    `baseline`, its sizes at the baseline (`judge_caps`)."""
    read = outline(piece, registry.form, row=registry.is_file)
    if old:
        return [_diagnostic(path, finding) for finding in judge_caps(registry.shape, read, facts, shift, baseline)]
    cited = tuple((citation.line, citation.start, citation.end, citation.address)
                  for citation in scan_bytes(path, piece, pattern))
    return [_diagnostic(path, finding)
            for finding in judge_entry(registry.shape, read, replace(facts, citations=cited), shift)]


def row_document(registry: Registry, row: FileRow, data: bytes, facts: EntryFacts,
                 baseline: Sizes | None = None) -> list[Diagnostic]:
    """C6's findings of one table row of `registry`, the row `row` of the file's bytes `data`: its bytes against
    `max_bytes`, raised to `baseline`'s under the ratchet (`judge_row_bytes`), located at its key."""
    return [_diagnostic(registry.path, finding) for finding in judge_row_bytes(
        registry.shape, data[row.start:row.end], facts, (row.key_line, row.key_column), baseline)]


def judged_shapes(git: Git, index: DerivedIndex, state: DesiredState, registry: Registry, judgement: Judgement,
                  tree: Tree, head: ledger.LedgerHead | None,
                  wanted: Callable[[EntryState], bool] = lambda entry: True) -> dict[int, list[Diagnostic]]:
    """C6's per-entry findings for one registry by entry number, of the resolving entries `wanted` selects (every one
    by default; under `--changed`, those whose path the change set holds, ADR-8.2). Under `enforce = "new"` (ADR-21.2)
    a text the baseline held is refused nothing, and a grandfathered Entry is judged by its caps alone, each raised to
    its size at the baseline. What the baseline held is read only when the registry declares a shape that judges entries
    and `wanted` selects one; its texts, its sizes and the Ledger's records only for an Entry the shape refuses."""
    selected = {number for number, entry in judgement.entries.items() if entry.resolves and wanted(entry)}
    if not judges_entries(registry) or not selected:
        return {}
    if not rollout.staged(registry):
        return shape_findings(state, registry, judgement, tree, head, selected.__contains__)
    base = rollout.baseline(git, state.coordinate, registry.key, state.horizon)
    old = rollout.grandfathered_entries(git, index, registry, head, base, judgement)
    if old.held is None:
        return {}
    stated = old.stated(selected)
    asked = selected if registry.shape.caps else selected - stated
    asked = asked - old.same_files(asked)
    found = shape_findings(state, registry, judgement, tree, head, asked.__contains__, dict.fromkeys(stated))
    refused = found.keys() - old.unchanged(set(found))
    documents = old.documents(refused)
    judged = {number: found[number] for number in refused - documents.keys()}
    if documents and registry.shape.caps:
        sizes = old.held.sizes(documents.values())
        judged |= shape_findings(state, registry, judgement, tree, head, documents.__contains__,
                                 {number: sizes.get(locator) for number, locator in documents.items()})
    return dict(sorted(judged.items()))


def shape_errors(git: Git, index: DerivedIndex, state: DesiredState, registry: Registry, judgement: Judgement,
                 tree: Tree, head: ledger.LedgerHead | None,
                 wanted: Callable[[EntryState], bool] = lambda entry: True) -> list[Diagnostic]:
    """C6's per-entry findings for one registry, of the entries `wanted` selects (`judged_shapes`)."""
    found = judged_shapes(git, index, state, registry, judgement, tree, head, wanted)
    return [error for number in sorted(found) for error in found[number]]


def held_notices(git: Git, index: DerivedIndex, state: DesiredState, judgements: dict[str, Judgement], tree: Tree,
                 heads: dict[str, ledger.LedgerHead | None]) -> list[dict[str, Any]]:
    """`check`'s shape notices (ADR-8.2, AC-160): for each registry whose shape the judged tree edits without
    tightening it, so that it is read from the default branch until it lands, the judged tree's entries its own shape
    refuses and the desired state's does not, by id in number order; a registry with none has no notice. A function
    of the tree and both configurations; it changes no exit code."""
    out = []
    for key, shape in state.held_shapes:
        registry, judgement = state.registries[key], judgements[key]
        now = judged_shapes(git, index, state, registry, judgement, tree, heads[key])
        then = judged_shapes(git, index, state, replace(registry, shape=shape), judgement, tree, heads[key])
        refuses = [judgement.entries[number].entry_id for number in sorted(set(then) - set(now))]
        if refuses:
            out.append({"registry": key, "refuses": refuses})
    return out


def shape_notices(git: Git, index: DerivedIndex, state: DesiredState,
                  heads: dict[str, ledger.LedgerHead | None]) -> list[dict[str, Any]]:
    """The shape notices of `tessr status`: one per registry whose shape the desired state enforces on new
    entries only, by key, with the findings C6 and C4's cite-from policy would give its grandfathered entries, those
    that pass only because the baseline held their text included, and its grandfathered citations in the default
    branch's commit C, as if `enforce = "all"`, in `check`'s order and shape. A function of C, its history and the
    ledger heads: no working tree is read."""
    keys = [key for key in sorted(state.registries) if rollout.staged(state.registries[key])]
    if not keys or state.coordinate is None:
        return []
    tree = CommitTree(git, DEFAULT, state.coordinate)
    memo: dict[tuple[str, int], Judgement] = {}

    def judge_tree(registry: Registry, judged: Tree) -> Judgement:
        slot = (registry.key, id(judged))
        if slot not in memo:
            memo[slot] = judge(git, registry, heads[registry.key], judged, index)
        return memo[slot]

    tree.prepare(state.registries.values())
    judgements = {key: judge_tree(registry, tree) for key, registry in state.registries.items()}
    table = citation_table(git, tree, state, index, judgements)
    table = table.restricted(lambda citation: not state.in_history(citation.path))
    outside = policy_refusals(state, table, judgements)
    refused = [(citation, registry) for citation, (registry, *_) in outside.items() if registry.key in keys]
    kept = rollout.grandfathered_citations(git, index, state, heads, tree, table, refused, judge_tree)
    notices = []
    for key in keys:
        registry = state.registries[key]
        base = rollout.baseline(git, state.coordinate, key, state.horizon)
        old = rollout.grandfathered_entries(git, index, registry, heads[key], base, judgements[key])
        entries = shape_findings(state, registry, judgements[key], tree, heads[key], lambda number: True)
        if old.held is not None:
            unchanged = old.unchanged(set(entries))
            passed = unchanged | old.documents(entries.keys() - unchanged).keys()
            entries = {number: errors for number, errors in entries.items() if number in passed}
        citations = [from_error(citation, registry, *outside[citation][1:])
                     for citation, owner in refused if owner.key == key and citation in kept]
        findings = _sorted([error for number in sorted(entries) for error in entries[number]] + citations)
        notices.append({"kind": "shape", "registry": key, "path": registry.path, "baseline": base,
                        "commit": state.coordinate, "refused": {"entries": len(entries), "citations": len(citations)},
                        "findings": [finding.to_json() for finding in findings]})
    return notices


def count_error(registry: Registry, judgement: Judgement, tree: Tree) -> Diagnostic | None:
    """`E-SHAPE-COUNT`: the judged tree holds more entries of a registry than its shape's `max_entries`, its
    drafts counted as the entries their grant makes them (`counted_members`), once, at the first entry past the cap in
    the tree's order (file order for rows, path order for files)."""
    cap = registry.shape.max_entries if registry.shape is not None else None
    members = counted_members(registry, judgement)
    if cap is None or len(members) <= cap:
        return None
    past = members[cap]
    location = past
    if registry.is_file:
        row = judgement.rows.find(registry.locator(past)[1:])
        location = f"{registry.path}:{row.key_line}:{row.key_column}"
    count = len(members)
    return Diagnostic("E-SHAPE-COUNT", location,
                      f"registry {registry.key} holds {quantity(count, 'entry', 'entries')} in the {tree.label} tree, "
                      "over its shape's max_entries", f"at most {quantity(cap, 'entry', 'entries')}",
                      quantity(count, "entry", "entries"),
                      f"close entries of {registry.key} (remove each finished one, UG-13.2) until at most {cap} stand",
                      path=registry.path if registry.is_file else past, about=("E-SHAPE-COUNT", registry.key),
                      excess=count)


def counted_members(registry: Registry, judgement: Judgement) -> list[str]:
    """The members `E-SHAPE-COUNT` counts, in the tree's order: the candidates and the drafts, each draft the entry its
    grant makes it (ADR-34.2.11.1); a file registry's every row, in file order, a directory registry's candidate and
    draft files, in path order."""
    if registry.is_file:
        return [registry.repo_path(row.locator) for row in (judgement.rows.rows if judgement.rows is not None else ())]
    return sorted([*judgement.candidates, *judgement.drafts], key=lambda path: path.encode("utf-8", "surrogateescape"))


# -- C4 ------------------------------------------------------------------------------------------------------

def conflict_error(state: DesiredState, conflict: Conflict) -> Diagnostic:
    """`E-CHECK-CONFLICT` (ADR-26.2.18): an unresolved git conflict in a markdown file of the Citation scope, located
    at its first marker, column 1. Its `next:` ends on the staging of the file, and never names `git checkout
    --conflict=diff3`: that command rewrites the file in place and loses a resolution already begun, so no clause ends
    on it (ADR-26.2.24.7); the code's meaning names it, for before the first edit. In the file of a File registry of
    heading rows, where each side's rows are many lines, the words say to keep both sides' rows. Where a marker stands
    in a code block of the file as written, they say first how to show markers as text."""
    path = conflict.path
    heading = any(registry.is_file and registry.rows is not None and registry.rows.on == HEADING_ROWS
                  and registry.path == path for registry in state.registries.values())
    resolve = ("keep both sides' rows, each heading with its own lines, delete the marker lines" if heading
               else "keep what each side means between the markers, delete the marker lines")
    if conflict.coded:
        resolve = ("if the markers are text, show all three in one code block, or indent each by one space; "
                   f"else {resolve}")
    return Diagnostic("E-CHECK-CONFLICT", f"{path}:{conflict.line}:1", "the file holds an unresolved merge conflict",
                      "no conflict marker", f"<<<<<<< at line {conflict.line}, ======= at line {conflict.middle}, "
                      f">>>>>>> at line {conflict.closed}", f"{resolve}, then stage the file: {stage([path])}", path=path)


def refused_error(refused: Refused) -> Diagnostic:
    """`E-CHECK-DEPTH` (ADR-40.2.1) or `E-CHECK-BINARY` (ADR-40.2.8): a markdown file of the
    Citation scope that the scan cannot read as a page shows it, once a file, at its first such line, column 1."""
    location = f"{refused.path}:{refused.line}:1"
    if refused.code == "E-CHECK-DEPTH":
        return Diagnostic(refused.code, location, "the file is nested too deep to be read as a page shows it",
                          f"at most {MAX_DEPTH} block quotes and list items, images, or parentheses of a link "
                          "destination, inside one another", f"more than {MAX_DEPTH}",
                          "nest it less, or, if nothing in the file should cite, list it in citations.exclude and land "
                          "that change on main first", path=refused.path)
    return Diagnostic(refused.code, location,
                      "the file holds a NUL byte, so git calls it binary and its citations are not read",
                      f"no NUL byte in its first {BINARY_PROBE:,} bytes", "a NUL byte",
                      "save the file as UTF-8 text with no NUL byte, or, if nothing in it should cite, list it in "
                      "citations.exclude and land that change on main first", path=refused.path)


def directive_error(directive: Directive, takes: bool) -> Diagnostic | None:
    """The one finding of a directive (ADR-8.2), None for one that takes something out (`takes`) and states its reason:
    `E-IGNORE-UNUSED` for one that takes nothing out, read as if no other directive named its line, whatever its
    reason, since a reason would not keep it; else `E-IGNORE-REASON` for one whose reason is empty. Both are located at
    the directive's word."""
    word, about = directive.word, ("directive", directive.location)
    if not takes:
        why = ("it stands on the last line of its file, so it names no line" if directive.target is None
               else f"line {directive.target} holds no citation, name or link it would take out")
        return Diagnostic("E-IGNORE-UNUSED", directive.location, f"the directive {word} takes nothing out: {why}",
                          "a directive on the line before, or on the line of, a citation, a name or a link",
                          "a directive that takes nothing out", UNUSED_NEXT, path=directive.path, about=about)
    if not directive.reason:
        return Diagnostic("E-IGNORE-REASON", directive.location,
                          f"the directive {word} states no reason, so nothing says why its line cites nothing",
                          f"{word} <reason>, the reason holding a letter or a digit", "no reason", REASON_NEXT,
                          path=directive.path, about=about)
    return None


def padded_error(lookalike: Citation, read_whole: bool, granted: bool, tree: str, counter: int | None = None,
                 withheld: "Withheld | None" = None) -> Diagnostic:
    """`E-CITE-PADDED`: a declared prefix's token whose number carries leading zeros cites nothing. When the
    ledger this clone holds grants the entry it resembles and has not released it (`granted`, `padded_reading`), its
    `next:` is `tessr fix`, which writes that address, the one rewrite of a token with no segments; with segments, it
    names the address and the entry alone and, outside text read whole (`read_whole`, where a code span exempts
    nothing), the code span a file name takes, each one of its `rewrites`, so `tessr fix` writes none.
    Otherwise no address of that entry resolves here: no rewrite, so `tessr fix` leaves the token, and the `next:` is
    to correct the number; above `counter`, the counter of this clone's view of a remote's ledger (`above_view`), the
    entry may have been granted since the last fetch, and the fetch comes first. In text read whole, the token may be
    a deliberate fixture (ADR-7.2, AC-369): every form names its exclusion last, and the one rewrite of a token with no
    segments is one of that choice (`Diagnostic.choice`), listed and never planned. When the granted entry is removed or
    retired (`withheld`, ADR-26.2.24.1), the message ends with its state and no rewrite is planned: with no segments,
    the `next:` offers the entry, and a retired one's successor, as a choice, read first, then the example clause."""
    entry, _, segments = lookalike.address.partition(".")
    prefix, _, number = entry.rpartition("-")
    resembled = f"{prefix}-{grammar.cited_number(number)}"
    address = f"{resembled}.{segments}" if segments else resembled
    spanned = f"`{lookalike.address}`"
    message = f"{lookalike.address} reads as {address} but for the zeros of its number, so it cites nothing"
    fixture = f"; {FIXTURE_CLAUSE}" if read_whole else ""
    if not granted:
        span = f", or put a file name in a code span ({spanned})" if segments and not read_whole else ""
        if counter is not None:
            return Diagnostic("E-CITE-PADDED", lookalike.location,
                              f"{message}, and {resembled} is {above_view_words(counter)}",
                              "an address without leading zeros", lookalike.address,
                              f"correct the number{span}; if {resembled} was granted since, fetch the ledgers and judge the "
                              f"tree again, which names the rewrite: {refetch(tree)}{fixture}", path=lookalike.path)
        return Diagnostic("E-CITE-PADDED", lookalike.location,
                          f"{message}, and the ledger this clone holds never granted {resembled}",
                          "an address without leading zeros", lookalike.address,
                          f"correct the number{span}: its entry was never granted, so no fix writes it{fixture}",
                          path=lookalike.path)
    if withheld is not None:
        message += withheld.clause()
        if not segments:
            example = FIXTURE_CLAUSE if read_whole else None if withheld.chooses(resembled) else EXAMPLE_SPAN
            return Diagnostic("E-CITE-PADDED", lookalike.location, message, "an address without leading zeros",
                              lookalike.address, withheld.next(resembled) + (f"; {example}" if example else ""),
                              rewrites=tuple(lookalike.rewritten(new) for new in withheld.offered(resembled)),
                              choice=True, path=lookalike.path)
    if not segments:
        if read_whole:
            return Diagnostic("E-CITE-PADDED", lookalike.location, message, "an address without leading zeros",
                              lookalike.address, f"if it means {resembled}, write {resembled}{fixture}",
                              rewrites=(lookalike.rewritten(resembled),), choice=True, path=lookalike.path)
        return Diagnostic("E-CITE-PADDED", lookalike.location, message, "an address without leading zeros",
                          lookalike.address, "tessr fix", rewrites=(lookalike.rewritten(resembled),),
                          path=lookalike.path)
    repairs = f"write the address {address} (entry {resembled}, section {segments}) or the entry {resembled} alone"
    if read_whole:
        return Diagnostic("E-CITE-PADDED", lookalike.location, message, "an address without leading zeros",
                          lookalike.address, f"{repairs}; the text is read whole, so no markup exempts a token{fixture}",
                          rewrites=(lookalike.rewritten(address), lookalike.rewritten(resembled)), path=lookalike.path)
    return Diagnostic("E-CITE-PADDED", lookalike.location, message,
                      "an address without leading zeros, or a file name in a code span", lookalike.address,
                      f"{repairs}, or put a file name in a code span ({spanned})",
                      rewrites=(lookalike.rewritten(address), lookalike.rewritten(resembled),
                                lookalike.rewritten(spanned)), path=lookalike.path)


def width_error(lookalike: Citation, width: Width, read_whole: bool) -> Diagnostic:
    """`E-CITE-WIDTH` (ADR-7.2, RUL-162.3, RUL-163.1): a zero-padded lookalike whose digits are not as many as its
    Registry's template pads to (`other_width`) may cite another numbering of the same prefix, so it carries no
    rewrite, `tessr fix` leaves it, and no `next:` offers to. Its `next:` offers the code span in a markdown file's
    body alone; in text read whole (`read_whole`), where no markup exempts a token, a directive on its line or the
    exclusion of its file (`NUMBERING_CLAUSE`, ADR-7.2)."""
    entry, _, segments = lookalike.address.partition(".")
    prefix, _, number = entry.rpartition("-")
    resembled = f"{prefix}-{grammar.cited_number(number)}"
    address = f"{resembled}.{segments}" if segments else resembled
    pads = (f"pads the numbers of its file names to {width.width} digits, never those of its ids" if width.width
            else "pads no number")
    return Diagnostic("E-CITE-WIDTH", lookalike.location,
                      f"{lookalike.address} reads as {address} but for a padding of {width.digits} digits, where "
                      f"registry {width.key} {pads}, so it may cite another numbering of {prefix}",
                      "an address without leading zeros", lookalike.address,
                      f"if it means {address}, write {address}; "
                      + (NUMBERING_CLAUSE if read_whole
                         else "if it cites another numbering, list its file in citations.exclude, or write it in a "
                         "code span"), path=lookalike.path)


def lookalike_error(state: DesiredState, judgements: dict[str, Judgement], named: NamesJudgement | None,
                    table: CitationTable, lookalike: Citation, fetched: bool, targets: "Targets", tree: str) -> Diagnostic:
    """The one finding of a zero-padded lookalike: `E-CITE-WIDTH` when it is padded to another width than its
    Registry's (`other_width`), else `E-CITE-PADDED` (`padded_error`), told by `targets` whether the entry it resembles
    is removed or retired; `tree`, the judged tree's label, which a refetch's check names (`resolution.refetch`)."""
    width = other_width(state, lookalike)
    if width is not None:
        return width_error(lookalike, width, table.read_whole(lookalike))
    granted, counter = padded_reading(state, judgements, named, lookalike, fetched)
    entry = lookalike.address.split(".", 1)[0]
    prefix, _, digits = entry.rpartition("-")
    resembled = f"{prefix}-{grammar.cited_number(digits)}"
    return padded_error(lookalike, table.read_whole(lookalike), granted, tree, counter,
                        targets.of(resembled) if granted and not targets.own(lookalike.rewritten(resembled)) else None)


def padded_reading(state: DesiredState, judgements: dict[str, Judgement], named: NamesJudgement | None,
                   lookalike: Citation, fetched: bool) -> tuple[bool, int | None]:
    """How the ledger this clone holds reads the entry a zero-padded token resembles (`padded_error`): whether it
    grants it and has not released it, so an address of it can resolve and the rewrite to it is offered; and, when it
    does not, the counter of this clone's view of a remote's ledger when the number stands above it (`above_view`),
    None once the caller states the ledgers were just fetched (`check --fetched`)."""
    entry = lookalike.address.split(".", 1)[0]
    prefix, _, digits = entry.rpartition("-")
    number = grammar.cited_number(digits)
    registry = next((registry for registry in state.registries.values() if registry.prefix == prefix), None)
    if registry is not None:
        entry = judgements[registry.key].entries.get(number)
        found, head = (entry.state if entry is not None else None), judgements[registry.key].head
    else:
        found = named.entries.get(number) if named is not None and prefix == named.registry.prefix else None
        head = named.head if named is not None else None
    if found is not None:
        return found != RELEASED, None
    return False, None if fetched else above_view(state, head, number)


EXAMPLE_SPAN = "if it is an example, write it in a code span"
"""The example clause of a padded id onto a removed or retired Entry in a markdown file's body (ADR-26.2.24.1); in
text read whole it is the fixture clause (`FIXTURE_CLAUSE`)."""


@dataclass(frozen=True)
class Withheld:
    """An Entry a rewrite's new text names that the Judged tree reads removed or retired (ADR-26.2.24.1, RUL-167.1):
    the rewrite is one of a choice, never applied by itself, and its finding says the Entry's state. `commit` is the
    removing commit, None when no history removes it yet; `successor` the Address the ledger records as a retired
    row's successor, None when it records none."""

    entry_id: str
    state: str
    commit: str | None = None
    successor: str | None = None

    def clause(self) -> str:
        """What ends the message of a finding whose rewrite onto this Entry is withheld."""
        if self.state == REMOVED:
            return f", and {self.entry_id} was removed" + (f" by commit {self.commit[:12]}" if self.commit else "")
        return f", and {self.entry_id} is retired" + (f", superseded by {self.successor}" if self.successor else "")

    def chooses(self, address: str) -> bool:
        """Whether the `next:` for `address` offers the successor beside it: a retired Entry's own id, its successor
        recorded."""
        return self.state == RETIRED and self.successor is not None and address == self.entry_id

    def offered(self, address: str) -> tuple[str, ...]:
        """The addresses a finding offers for `address`, the rewrite onto this Entry or a section of it: the address,
        then the successor where the `next:` offers it (`chooses`)."""
        return (address, self.successor) if self.chooses(address) else (address,)

    def next(self, address: str) -> str:
        """The `next:` that offers `address` as a choice: the Entry read first, then written knowing its state."""
        if self.chooses(address):
            return (f"if it means the retired {address}, write {address}; if it means its successor, write "
                    f"{in_next(self.successor, 'the successor named above')}; read them first: tessr brief {self.entry_id}")
        state = "removed" if self.state == REMOVED else "retired"
        return f"if it means the {state} {address}, read it first, then write {address}: tessr brief {self.entry_id}"


class Targets:
    """The state the Judged tree gives the Entry a rewrite names (ADR-26.2.24.1): `of(address)` is its `Withheld`
    when it is removed or retired, else None; each Entry read once."""

    def __init__(self, git: Git, index: DerivedIndex, state: DesiredState, judgements: dict[str, Judgement],
                 named: NamesJudgement | None, tree: Tree) -> None:
        self.git, self.index, self.state, self.tree = git, index, state, tree
        self.judgements, self.named = judgements, named
        self._prefixes = {registry.prefix: registry for registry in state.registries.values()}
        self._read: dict[str, Withheld | None] = {}

    def of(self, address: str) -> Withheld | None:
        parsed = grammar.parse(address)
        if parsed is None:
            return None
        if parsed.entry_id not in self._read:
            self._read[parsed.entry_id] = self._withheld(parsed.prefix, parsed.number, parsed.entry_id)
        return self._read[parsed.entry_id]

    def own(self, rewrite: Rewrite) -> bool:
        """Whether `rewrite` writes the id of the Entry whose own document holds it (ADR-26.2.24.1): its title
        heading, label or row states its own id, a declaration and no Citation of another Entry, so it is never
        withheld. A directory registry's Entry, in its own file; a file registry's, within its own row."""
        parsed = grammar.parse(rewrite.new)
        registry = self._prefixes.get(parsed.prefix) if parsed is not None else None
        if registry is None or registry.key not in self.judgements:
            return False
        judgement = self.judgements[registry.key]
        entry = judgement.entries.get(parsed.number)
        if entry is None or entry.path != rewrite.path:
            return False
        if not registry.is_file:
            return True
        row = judgement.rows.find(entry.key) if entry.key is not None else None
        return row is not None and row.line <= rewrite.line <= row.last_line

    def _withheld(self, prefix: str, number: int, entry_id: str) -> Withheld | None:
        registry = self._prefixes.get(prefix)
        entry = None
        if registry is not None and registry.key in self.judgements:
            entry = self.judgements[registry.key].entries.get(number)
            found, head = (entry.state if entry is not None else None), self.judgements[registry.key].head
        elif self.named is not None and prefix == self.named.registry.prefix:
            found, head = self.named.entries.get(number), self.named.head
        else:
            return None
        if found == REMOVED:
            return Withheld(entry_id, REMOVED, None if entry is None else removing_commit(
                self.git, registry, entry.row, self.tree.commit, self.state.coordinate, self.index))
        if found == RETIRED:
            return Withheld(entry_id, RETIRED, successor=ledger.successors(head, self.state.as_declared).get(number))
        return None


def withheld_rewrites(errors: list[Diagnostic], targets: Targets) -> list[Diagnostic]:
    """`errors`, each finding whose one rewrite names an Entry the Judged tree reads removed or retired made one of a
    choice (ADR-26.2.24.1): `tessr fix` and `tessr sync` never write it, its message ends with the Entry's state, and
    its `next:` offers the rewrite, and a retired Entry's recorded successor, for a person to choose. A finding already
    one of a choice, or holding none or several rewrites, is kept as it is, and so is a rewrite of an Entry's own id
    in its own document (`Targets.own`)."""
    out = []
    for error in errors:
        target = (targets.of(error.rewrites[0].new) if len(error.rewrites) == 1 and not error.choice
                  and not targets.own(error.rewrites[0]) else None)
        if target is None:
            out.append(error)
            continue
        (rewrite,) = error.rewrites
        out.append(replace(error, message=error.message + target.clause(), next=target.next(rewrite.new),
                           rewrites=tuple(replace(rewrite, new=new) for new in target.offered(rewrite.new)),
                           choice=True))
    return out


WRITTEN = ", and did not where the line was written"
"""What `E-CITE-SECTION` adds when the judge read the line's introducing commit and found no node at the Address."""
UNCOMMITTED = ", and the line is not committed yet"
"""What `E-CITE-SECTION` adds for a line of the judged tree's own, which no commit introduced yet (ADR-6.2)."""


def _section_error(citation: Citation, entry_id: str, sections: Sections, table_row: bool,
                   read_whole: bool, git: Git, clause: str = "") -> Diagnostic:
    """`E-CITE-SECTION`, naming the nearest existing ancestor and its children's segments, its message
    ending with `clause`: `WRITTEN` only when the judge read the line's introducing commit and found no node there,
    `UNCOMMITTED` for a line not committed yet, nothing when no commit was read (ADR-6.2); outside text
    read whole (`read_whole`, where a code span exempts nothing), and only when a tracked path's file name equals the
    Citation's text (`tracked_names`), its `next:` also offers the code span a file name takes."""
    ancestor, children = sections.nearest(citation.address)
    if table_row:
        expected = f"{entry_id} itself (a table row holds no address inside it)"
    elif children:
        expected = f"an address under {ancestor} ({children})"
    else:
        expected = f"{ancestor} itself (it has no addressable child)"
    return Diagnostic("E-CITE-SECTION", citation.location,
                      f"{citation.address}: {entry_id} resolves, its section does not{clause}", expected,
                      citation.address,
                      "correct the address; the text is read whole, so no markup exempts a token" if read_whole
                      else f"correct the address; a file name in prose is written in a code span (`{citation.address}`)"
                      if citation.address in tracked_names(git) else "correct the address", path=citation.path)


def tracked_names(git: Git) -> frozenset[str]:
    """The file name of every path the git index tracks, read once per state of the index: the names whose text, cited
    as an address, `E-CITE-SECTION` offers to put in a code span."""
    index = clonefiles.seen(git.git_dir() / "index")
    stamp = (git.worktree, None if index is None else index.st_mtime_ns)
    if _TRACKED_NAMES.get("stamp") == stamp:
        return _TRACKED_NAMES["names"]
    listed = git.check("ls-files", "-z").stdout.split(b"\0")
    names = frozenset(record.decode("utf-8", "surrogateescape").rsplit("/", 1)[-1] for record in listed if record)
    if not failed():
        _TRACKED_NAMES.update(stamp=stamp, names=names)
    return names


_TRACKED_NAMES: dict[str, Any] = {}


def from_error(citation: Citation, registry: Registry, place: str | None, citer: str) -> Diagnostic:
    """`E-CITE-FROM`: a citation from a place the cited registry's cite-from policy does not admit, its
    subject the citer (`entries.citers`: an entry's id, `the preamble of <file>`, or a path), naming the places the
    policy admits; under a temporary registry's default, only a temporary entry may cite it."""
    entry_id = citation.address.split(".", 1)[0]
    cited = citation.address if citation.address == entry_id else f"{citation.address}, in {entry_id}"
    policy = registry.shape.cited_from if registry.shape is not None else None
    if policy is None:
        return Diagnostic("E-CITE-FROM", citation.location,
                          f"{citer} cites {cited}, an entry of the temporary registry {registry.key}, which only a "
                          f"temporary entry may cite: {citer} would lose its meaning when {entry_id} is closed",
                          f"{entry_id} cited from a temporary entry", f"it cited from {citer}",
                          f"cite the durable record of what {entry_id} produced, or move the citation into a "
                          "temporary entry", path=citation.path)
    where = place if place is not None else UNREGISTERED
    return Diagnostic("E-CITE-FROM", citation.location,
                      f"{citer} cites {cited}, an entry of registry {registry.key}, which may be cited only from "
                      f"{admitted_places(registry, policy)}",
                      f"{entry_id} cited from {admitted_places(registry, policy)}", f"it cited from {citer}",
                      f'move the citation, or add "{where}" to cited_from in [registries.{registry.key}.shape]',
                      path=citation.path)


def admitted_places(registry: Registry, policy: list[str]) -> str:
    """The places a declared cite-from policy admits, as `E-CITE-FROM` names them: the entries of the
    registry and of each registry the policy lists, by key, then `files outside every entry` for `"unregistered"`,
    joined by "or" so the list never reads as one place."""
    keys = list(dict.fromkeys([registry.key, *(place for place in policy if place != UNREGISTERED)]))
    named = f"the entries of {keys[0]}" if len(keys) == 1 else \
        f"the entries of {', '.join(keys[:-1])} or {keys[-1]}"
    if UNREGISTERED not in policy:
        return named
    return f"{named}{',' if len(keys) > 1 else ''} or files outside every entry"


Refusal = tuple[Registry, str | None, str]
"""A citation `E-CITE-FROM` refuses (`policy_refusals`): the cited registry, the place the citation lies in
(`entries.places`) and its citer (`entries.citers`)."""


def policy_refusals(state: DesiredState, table: CitationTable, judgements: dict[str, Judgement],
                    stated: Callable[[Citation], bool] = lambda citation: False) -> dict[Citation, Refusal]:
    """The citations of `table` C4 would refuse `E-CITE-FROM` before grandfathering: of an entry that
    resolves, or of a Provisional id of a declared prefix, which `entry_verdict` reads as a bound Entry where the tree
    states and admits its draft (ADR-34.2.11.1), or of an id no Entry holds that `stated` says a drafted adoption's file
    states, read as that draft (`stated_draft`), from a place its registry's cite-from policy does not admit; each with
    that registry, the place and the citer."""
    prefixes = {registry.prefix: registry for registry in state.registries.values()}
    place_of = places(judgements)
    citer_of: list[Callable[[str, int], str]] = []
    out: dict[Citation, Refusal] = {}
    for citation in table.citations:
        drafted = grammar.provisional_prefix(citation.address.split(".", 1)[0])
        if drafted is not None:
            if drafted not in prefixes:
                continue
            registry = prefixes[drafted]
        else:
            parsed = grammar.parse(citation.address)
            if parsed is None or parsed.prefix not in prefixes:
                continue
            registry = prefixes[parsed.prefix]
            entry = judgements[registry.key].entries.get(parsed.number)
            if (entry is None and not stated(citation)) or (entry is not None and not entry.resolves):
                continue
        place = place_of(citation.path, citation.line)
        if not admitted(registry, place, state.registries):
            if not citer_of:
                citer_of.append(citers(judgements))
            out[citation] = (registry, place, citer_of[0](citation.path, citation.line))
    return out


def owner_keys(state: DesiredState) -> dict[str, str]:
    owners = {registry.prefix: registry.key for registry in state.registries.values()}
    if state.names is not None:
        owners[state.names.prefix] = state.names.key
    return owners


def former_error(state: DesiredState, citation: Citation, granted: Callable[[], dict[str, str]] = dict,
                 named: NamesJudgement | None = None) -> Diagnostic:
    """`E-CITE-STALE` for a token written in a former prefix (ADR-1.2, ADR-7.2), read by `former_reading`: its one
    rewrite, the token in the declared prefix, its number and segments kept, or a Provisional id's final id, which
    `fix renumber`, `sync` and `fix` apply. Where it offers a choice, two ledgers owning the prefix (a state a
    build before the guard could leave), its `next:` names one rewrite per declared owner and, for an undeclared owner,
    writing it as code, for a person to choose: nothing is planned. A former prefix of the Global registry alone,
    judged against `named`, is `E-CITE-NAME-NUMBER`, as its declared prefix is (ADR-23.2.10): a name is cited by its
    name, whatever prefix numbers it."""
    address = citation.address
    reading = former_reading(state, address, granted)
    prefix = reading.prefix
    if reading.one is not None:
        key, new = reading.rewrites[0]
        if named is not None and key == named.registry.key:
            return as_written(citation, name_number_error(citation, named, state))
        declared = dict(reading.owners)[key]
        message = f"{address} is written in {prefix}, a former prefix of registry {key}, whose prefix is {declared}"
        if reading.mapped:
            message += f", and tessr sync granted that draft {new.split('.', 1)[0]}"
        return as_written(citation, Diagnostic("E-CITE-STALE", citation.location, message, new, address,
                                               identity.STALE_NEXT, rewrites=(citation.rewritten(new),),
                                               path=citation.path))
    choices = [f"rewrite it as {new} if it means that of registry {key}" for key, new in reading.rewrites]
    choices += [f"write it as code if it means {address} of registry {in_next(key, 'named above')}, no longer declared"
                for key in reading.undeclared]
    granted_by = [ledger.ledger_ref(key) for key in sorted([*(key for key, _ in reading.owners), *reading.undeclared])]
    return as_written(citation, Diagnostic(
        "E-CITE-STALE", citation.location,
        f"{address} is written in {prefix}, under which {count_word(len(granted_by))} ledgers granted numbers, "
        f"{listed(granted_by)}", " or ".join(new for _, new in reading.rewrites), address, "; or ".join(choices),
        path=citation.path))


def scope_error(state: DesiredState, citation: ForeignCitation) -> Diagnostic:
    """`E-CITE-SCOPE` (ADR-33.2.1, ADR-33.2.7, RUL-171): a foreign Citation of a scope no `[scopes.<scope>]` table of
    the configuration declares, located at the token. A repository cites only the scopes it declares, the table that
    reaches a scope being its permission to cite it; one with no `project.scope` cites none, and its `next:` declares
    that first. Nothing is fetched to say so."""
    table = f"[scopes.{citation.scope}]"
    if state.scope is None:
        return Diagnostic("E-CITE-SCOPE", citation.location,
                          f"{citation.written} cites scope {citation.scope}, and this repository declares no scope of "
                          "its own, so it cites no foreign scope", "a citation of this repository's own addresses",
                          citation.written, f"declare this repository's scope as project.scope in {REGISTRIES_FILE}, "
                          f"then the scope it cites as {table} with its url", path=citation.path)
    return Diagnostic("E-CITE-SCOPE", citation.location,
                      f"{citation.written} cites scope {citation.scope}, which the configuration declares no table "
                      "for, so this repository does not cite it",
                      f"a scope a [scopes] table declares ({', '.join(sorted(state.scopes)) or 'none'}), or "
                      f"{state.scope}, this repository's own", citation.written,
                      f"to cite {citation.scope}, declare it in {REGISTRIES_FILE}: {table} with its url; else correct "
                      "the scope", path=citation.path)


NAME_NUMBER = "E-CITE-NAME-NUMBER"
"""The verdict on every Citation of the Global registry's prefix, or a former one (ADR-23.2.10): a name is cited by
its name, never by its number."""
WORDS_NEXT = "write the words you mean: a name is never cited by a number"
"""Its `next:` where no name stands for the number: a retired entry with no successor, a released one, a number never
granted, or one no row of the tree declares."""


@dataclass(frozen=True)
class Drafts:
    """What judges a Citation of a Provisional id: the final id each ledger's `map` records for a draft
    sync granted, by Provisional id; the Provisional ids the judged tree states (`drafts.stated`), which the working
    tree resolves; and where each draft of the tree declares its own id, (path, line): a draft file's first line, a
    draft row's id line."""

    granted: dict[str, str]
    choices: dict[str, tuple[str, ...]]
    """The final ids of each Provisional id two documents had, the tree stating no draft of it (`drafts.choices`)."""
    meaning: Callable[[str], tuple[str, str]]
    """What names the document that such a final id was given to, its title in quotes or the place it was adopted at: as a
    message says it, then as a `next:` does."""
    stated: frozenset[str]
    declared: frozenset[tuple[str, int]]
    document: Callable[[str], DraftDocument]
    """The document of a draft of `stated`, read once, by which its Citations' segments are judged (ADR-34.2.11.1)."""
    lined: frozenset[str] = frozenset()
    """The Provisional ids of the tree's drafted adoptions (ADR-34.2.9), among `stated`: their `draft` lines, not
    their files, declare them, and the draft notice counts them as adoptions."""
    stating: dict[str, str] = field(default_factory=dict)
    """The final id each drafted adoption's file name or row states, to its Provisional id: the number the validation
    grants it, which a Citation of that id is judged as (ADR-34.2.11.1)."""
    validating: bool = False
    """The validation's own judgement (`run`'s `validating`, ADR-34.2.11.1): a draft the tree states whose Provisional
    id a `map` already grants is one the validation finishes, another clone having recorded its grant (ADR-2.2): it
    renames the draft under its recorded number and rewrites its Citations, so they are judged as a stated draft's are,
    as its final id's will be, never `E-CITE-STALE`; a Citation of a granted id whose draft the tree does not state is
    then `E-CITE-PROVISIONAL`, a refusal still."""

    shaped: Callable[[str], list[Diagnostic]] = lambda entry_id: []
    """C6's findings of a draft of `stated`, judged as the entry its grant makes it
    (ADR-34.2.11.1), its `granted` lines as the grant leaves them (`EntryFacts.drafted`). Under `enforce = "new"` a text
    the baseline held is refused nothing, and a drafted adoption is grandfathered by the document that alone states the
    number it states, else by the one at its place; in the tree standing for the registry's adoption commit, every Entry
    is (ADR-21.2)."""

    def stale(self, head: str) -> bool:
        """Whether a Citation of the Provisional id `head` is `E-CITE-STALE` (`entry_verdict`): a `map` grants it, outside
        the validation's judgement (`validating`), where it is judged as a draft's Citation, refused when the tree states
        no such draft; or two documents had it, which no validation decides."""
        return head in self.granted and not self.validating or head in self.choices


@dataclass(frozen=True)
class DraftDocument:
    """A draft's document as its Citations' segments are judged (ADR-34.2.11.1), the draft read as a bound Entry whose
    document is its file or row in the judged tree: whether it is a table row, which holds no address inside it, the
    form errors its document holds, which C2 reports as a bound Entry's, and the Address of each of its nodes."""

    table_row: bool
    errors: tuple[Diagnostic, ...]
    nodes: tuple[str, ...]
    unread: bool = False
    """Whether no reader could read it, so that no Citation of a section of it has a verdict."""

    @cached_property
    def sections(self) -> Sections:
        return Sections(self.nodes)

    @property
    def refused(self) -> bool:
        return bool(self.errors) or self.unread


def draft_facts(state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: Tree,
                index: DerivedIndex, validating: bool = False) -> Drafts:
    """The `Drafts` of `tree` judged against `heads`; `validating`, the validation's own judgement (`Drafts`)."""
    git, granted = tree.git, granted_drafts(state, heads)
    found = stated_drafts(state, tree, index.rows)
    by_id = {draft.entry_id: draft for draft in found}
    documents: dict[str, DraftDocument] = {}
    helds: dict[str, Held] = {}

    def document(entry_id: str) -> DraftDocument:
        if entry_id not in documents:
            draft = by_id[entry_id]
            registry = draft.registry
            if registry.is_file and registry.rows.on == TABLE:
                documents[entry_id] = DraftDocument(True, (), ())
            else:
                table = index.entry_addresses(registry, draft.path, tree.read(draft.path), entry_id,
                                              draft.row.key if draft.row is not None else None)
                documents[entry_id] = DraftDocument(False, tuple(
                    Diagnostic(error["code"], f"{draft.path}:{error['line']}:{error['column']}", error["message"],
                               error["expected"], error["found"], error["next"], path=draft.path)
                    for error in table["errors"]), tuple(node[0] for node in table["nodes"]), table is UNREAD_NODES)
        return documents[entry_id]

    def baseline_of(registry: Registry) -> str:
        return rollout.baseline(tree.git, state.coordinate, registry.key, state.horizon)

    def held_by(registry: Registry) -> Held:
        if registry.key not in helds:
            helds[registry.key] = rollout.held_at(tree.git, index, registry, heads.get(registry.key),
                                                  baseline_of(registry))
        return helds[registry.key]

    def shaped(entry_id: str) -> list[Diagnostic]:
        draft = by_id[entry_id]
        registry = draft.registry
        staged = rollout.staged(registry)
        if not judges_entries(registry) or staged and baseline_of(registry) == rollout.JUDGED:
            return []
        data = tree.read(draft.path)
        if data is None:
            return []
        facts = EntryFacts(entry_id, registry.key, None, (), owner_keys(state),
                           DRAFT_FILLED if draft.member is None else DRAFT_ADOPTED)
        if table_rows(registry) and draft.row is None:
            return []
        piece, shift = (data, 0) if draft.row is None else (data[draft.row.start:draft.row.end], draft.row.line - 1)

        def judged(sizes: Sizes | None = None) -> list[Diagnostic]:
            if table_rows(registry):
                return row_document(registry, draft.row, data, facts, sizes)
            return shaped_document(registry, draft.path, piece, shift, facts,
                                   token_pattern(state.prefixes(), state.relaxed()), sizes, sizes is not None)

        errors = judged()
        if not errors or not staged:
            return errors
        held = held_by(registry)
        if held.unchanged(piece):
            return []
        was = held.adopted(stated_number(draft), registry.locator(draft.member)) if draft.member is not None else None
        return errors if was is None else judged(held.sizes([was])[was])

    def meaning(final: str) -> tuple[str, str]:
        parsed = grammar.parse(final)
        registry = next((registry for registry in state.registries.values() if registry.prefix == parsed.prefix), None)
        head = heads.get(registry.key) if registry is not None else None
        under = ledger.granted_under(git, head.commit, {parsed.number}).get(parsed.number) if head is not None else None
        if not under:
            return final, final
        otherwise = f"the document of {final}"
        if under[0].title is not None:
            return literal(under[0].title), title_in_next(under[0].title, otherwise)
        path = registry.repo_path(under[0].place)
        return path, in_next(path, otherwise)

    return Drafts(granted, {draft: finals for key, registry in state.registries.items()
                            for draft, finals in choices(registry, heads.get(key)).items()}, meaning, frozenset(by_id),
                  frozenset((draft.path, draft.row.line if draft.row is not None else 1) for draft in found
                            if draft.member is None), document,
                  frozenset(draft.entry_id for draft in found if draft.member is not None),
                  {draft.registry.entry_id(number): draft.entry_id for draft in found if draft.member is not None
                   for number in [stated_number(draft)] if number is not None}, validating, shaped)


def stated_number(draft: Draft) -> int | None:
    """The number a drafted adoption's file name or row states (ADR-34.2.9), which `tessr adopt` keeps when the
    validation grants it; None where it states none."""
    if draft.row is not None:
        return draft.row.number
    outcome = draft.registry.read(draft.registry.locator(draft.path))
    return outcome.number if outcome.kind == NUMBERED else None


def adopted_by_the_hook(git: Git, index: DerivedIndex, state: DesiredState, tree: Tree, judgements: dict[str, Judgement],
                        heads: dict[str, ledger.LedgerHead | None], changes: dict[str, ChangedNames]) -> frozenset[str]:
    """The unregistered candidates of the working tree the commit hook adopts before it judges, under
    `policy.adopt_on_commit` (ADR-26.2.13), as the clone's view of the ledgers decides it: none where it adopts nothing,
    in a tree that drafts (ADR-34.2.9), or while the Desired state is refused or the mode changes (ADR-8.2); nor one of
    a registry whose declaration or `storage` table has not landed, or whose next number the hook is refused for one that
    landed (`_landed_stops`)."""
    if not any(judgement.unregistered for judgement in judgements.values()):
        return frozenset()
    if (state.coordinate is None or state.repair is not None or worktree_pointers(git)[1] != state.remote
            or state.draft_all or moving.drafting_of(git, tree.read(moving.MOVES_FILE)).on):
        return frozenset()
    desired, judged = plain_config(git, state.coordinate)[REGISTRIES_FILE], tree.read(REGISTRIES_FILE)
    written = toml.loads(judged.decode("utf-8")) if judged is not None else {}
    return adoptable_unregistered(state, tree, judgements, [
        key for key in state.registries if key not in desired.get("registries", {})
        or storage_changes(desired, written, [key]) or _landed_stops(git, index, state, key, heads.get(key))],
        moved_documents(changes.values()))


def _landed_stops(git: Git, index: DerivedIndex, state: DesiredState, key: str, head: ledger.LedgerHead | None) -> bool:
    """Whether a number that landed on the default branch, as last fetched, refuses the next number of the Ledger `key`
    (`E-ALLOC-LANDED`, ADR-2.2), and with it the commit hook's adoption (`Allocator.next_refused`); never for one that is
    projected."""
    registry = state.registries[key]
    if head is None or head.projected:
        return False
    counter = max(head.counter, records(git, state, registry)[0])
    given = Given({next(following(counter, registry.reused_numbers)): ""})
    return landed_numbers(git, index, state, registry, state.coordinate).stops(given, counter) is not None


def adoptable(state: DesiredState, judgements: dict[str, Judgement], member: str,
              changes: dict[str, ChangedNames] | None = None) -> Registry | None:
    """The registry of which `member` (`<path>` or `<file>#<key>`, as an `adopt` line names it) is an unregistered
    candidate in the tree `judgements` judge, None when it is none: no candidate, or one a ledger row binds.
    With `changes`, by registry, a file git follows an entry to in error (`ChangedNames.astray`) is one."""
    registry = owning_registry(state, member)
    if registry is None:
        return None
    astray = changes[registry.key].astray if changes is not None else ()
    return registry if member in judgements[registry.key].unregistered or member in astray else None


def moves_errors(state: DesiredState, moves: moving.Moves, facts: Drafts, judgements: dict[str, Judgement],
                 changes: dict[str, ChangedNames] | None = None) -> list[Diagnostic]:
    """The judged tree's moves file's refusals: its lines no kind reads and its conflicts
    (`moves.Moves.errors`), then each `draft` line naming no Provisional id the tree states, and each `adopt` line
    naming no unregistered candidate of the tree, and each `relink` line whose entry is bound at its recorded locator
    or retired, or whose path the tree does not hold (`E-MOVES-LINE`); such a line binds nothing, and one that a
    change of names of `changes`, by registry key, needs waits for the others (ADR-5.2)."""
    errors = moves.errors()
    errors += [moves.unnamed(line, moving.DRAFT, draft) for line, draft in moves.drafts if draft not in facts.stated]
    errors += [moves.unnamed(line, moving.ADOPT, member) for line, member in moves.adopts
               if adoptable(state, judgements, member) is None]
    recorded = recorded_locators(state, {key: judgement.head for key, judgement in judgements.items()})
    old = {line for judgement in judgements.values() for line in judgement.old_lines}
    conflicts = moves.relink_conflicts(recorded, old)
    errors += [moving.relink_conflict(line.number, entry_id, path, others)
               for line, entry_id, path, others in conflicts]
    conflicted = {entry_id for _, entry_id, _, _ in conflicts}
    for line, entry_id, path in moves.relink_lines:
        if entry_id not in conflicted and recorded(entry_id) != path and line.number not in old:
            why = _stale_relink(state, judgements, changes or {}, entry_id, path)
            if why is not None:
                errors.append(Diagnostic("E-MOVES-LINE", moving.located(line.number),
                                         f"the relink line of {entry_id} binds nothing: {why}",
                                         "a relink line of an entry whose recorded locator is absent, to a path this "
                                         "tree holds", path, moving.MOVES_NEXT, path=moving.MOVES_FILE))
    return errors


def relink_conflict_nexts(state: DesiredState, moves: moving.Moves, judgements: dict[str, Judgement]
                          ) -> dict[str, str]:
    """While `relink` lines of the judged tree's moves file conflict (`moves.Moves.relink_conflicts`), the conflict's
    `next:` (`moves.relink_conflict_next`) by each conflicted entry's id and by each path a conflicting line names:
    every finding of that entry or of that file gives it, never `tessr relink`, which would write a third line
    (ADR-5.2, AC-28)."""
    if not moves.present:
        return {}
    recorded = recorded_locators(state, {key: judgement.head for key, judgement in judgements.items()})
    out: dict[str, str] = {}
    for _, entry_id, path, _ in moves.relink_conflicts(
            recorded, {line for judgement in judgements.values() for line in judgement.old_lines}):
        out[entry_id] = out[path] = moving.relink_conflict_next(entry_id)
    return out


def told_old_lines(judgements: dict[str, Judgement]) -> list[dict[str, Any]]:
    """Each old line of the judged tree's moves file (`Judgement.old_lines`), in file order, and where its entry is."""
    found = [(line, judgement, number, path) for judgement in judgements.values()
             for line, (number, path) in judgement.old_lines.items()]
    return [{"line": line, "id": judgement.entries[number].entry_id, "path": path, "at": judgement.entries[number].member}
            for line, judgement, number, path in sorted(found, key=lambda item: item[0])]


def told_lines_again(moves: moving.Moves, judgements: dict[str, Judgement]) -> list[dict[str, Any]]:
    """Each `relink` line of `moves` that answers again (`entries.answered_again`), in file order."""
    again = {(judgement.entries[number].entry_id, path) for judgement in judgements.values()
             for number, path in answered_again(judgement).items()} if moves.relink_lines else set()
    return [{"line": line.number, "id": entry_id, "path": path} for line, entry_id, path in moves.relink_lines
            if (entry_id, path) in again]


def recorded_locators(state: DesiredState, heads: dict[str, ledger.LedgerHead | None]) -> Callable[[str], str | None]:
    """For an id of a declared registry, the path a `relink` line names when it names the entry's recorded locator in
    `heads` (`entries.recorded_at`): such a line is what `sync` recorded, and is inert."""
    of = {registry.prefix: recorded_at(registry, heads.get(registry.key)) for registry in state.registries.values()}

    def recorded(entry_id: str) -> str | None:
        parsed = grammar.parse(entry_id)
        return of[parsed.prefix](entry_id) if parsed is not None and parsed.prefix in of else None
    return recorded


def _stale_relink(state: DesiredState, judgements: dict[str, Judgement], changes: dict[str, ChangedNames],
                  entry_id: str, path: str) -> str | None:
    """Why the `relink` line of `entry_id` to `path` binds nothing in the judged tree: its entry bound at its
    recorded locator, retired, never granted, of no declared registry, or its path one the tree does not hold; None when
    it binds the entry there, or a change of names of `changes` needs it (`ChangedNames.needs`) or asks which file is the
    entry's document, that one or another (`ChangedNames.questioned`), or it names an entry of the global registry, which
    no relink reads."""
    parsed = grammar.parse(entry_id)
    if parsed is not None and state.names is not None and parsed.prefix in (state.names.prefix, *state.names.former):
        return None
    registry = next((reg for reg in state.registries.values() if parsed is not None and reg.prefix == parsed.prefix),
                    None)
    if registry is None:
        return f"{entry_id} is no id of a declared registry"
    entry = judgements[registry.key].entries.get(parsed.number)
    if entry is None:
        return f"{entry_id} was never granted"
    if entry.state == RELINKED and declared_place(registry, entry.member) == path:
        return None
    if registry.key in changes and (changes[registry.key].needs(parsed.number, path)
                                    or path in changes[registry.key].questioned.get(parsed.number, ())):
        return None
    if entry.state == BOUND:
        return f"{entry_id} is bound at its recorded locator {entry.member}"
    if entry.state == RETIRED:
        return f"{entry_id} is retired"
    return None if path in judgements[registry.key].places else f"this tree holds no {path}"


def names_changed(git: Git, index: DerivedIndex, state: DesiredState, judgements: dict[str, Judgement]
                  ) -> dict[str, ChangedNames]:
    """The change of names of each registry of `judgements`, by key, against the default branch of `state` (ADR-5.2)."""
    return {key: changed_names(git, index, judgement, state.coordinate, state.default_ref)
            for key, judgement in judgements.items()}


def told_titles(judgement: Judgement, names: ChangedNames) -> list[Retitled]:
    """The changed titles of `judgement` that `check` tells (ADR-5.2): not of an entry that `names`, the change of names of
    its registry, speaks of, nor of one an `E-ENTRY` finding names."""
    spoken = {*names.members, *names.questioned}
    told = {item.number: item for item in (*judgement.retitled, *names.retaken) if item.number not in spoken
            and judgement.entries[item.number].declares}
    return [told[number] for number in sorted(told)]


def unfollowed(git: Git, state: DesiredState, judgements: dict[str, Judgement],
               changes: dict[str, ChangedNames]) -> list[dict[str, Any]]:
    """Each entry the judged tree follows by a proven move to a file that is not the same entry as its file at
    the recorded locator on the default branch's commit, under the move rule's two forms, canonical and masked
    (`history.follow_targets`): the forms a merge commit or a squash follows, so a move whose only other change flips
    line endings or rewrites link destinations is the same entry; or to a path that commit holds a file at, whatever the
    file, since the move rule follows a move to an added path alone; and that no `relink` line covers (such an entry is
    relinked, never followed): a merge commit or a squash folds the branch into one step, which the move rule cannot
    follow, so it would leave the entry unbound (ADR-5.2). An entry of a change of names of `changes` is none: its own
    lines say where it is; nor is one whose text stands beside its home, which waits for a choice. `{"id", "path"}` each, with `"held": true` where that commit
    holds the path, in id order (prefix, then number)."""
    default = CommitTree(git, DEFAULT, state.coordinate) if state.coordinate is not None else None
    out = []
    for key in sorted(judgements, key=lambda key: key.encode("utf-8")):
        judgement = judgements[key]
        registry = judgement.registry
        if default is None or registry.is_file:
            continue
        followed = [judgement.entries[number] for number in sorted(judgement.entries)
                    if judgement.entries[number].state == FOLLOWED and number not in changes[key].members
                    and number not in changes[key].questioned]
        if not followed:
            continue
        held = default.files(registry.path)
        tree = judgement.tree
        mine = tree.blobs([entry.path for entry in followed])

        def unstored(blobs: list[str], mine=mine, tree=tree) -> dict[str, bytes]:
            wanted = set(blobs)
            return {blob: data for path, blob in mine.items() if blob in wanted
                    and (data := tree.read(path)) is not None}

        forms = history.BlobForms(git, unstored=unstored)
        for entry in followed:
            recorded = registry.repo_path(entry.row.locator)
            if recorded not in held or mine.get(entry.path) is None:
                continue
            same = history.follow_targets({entry.entry_id: (recorded, held[recorded])},
                                          {entry.path: mine[entry.path]}, forms)
            if entry.path in held or same[entry.entry_id] != entry.path:
                out.append({"id": entry.entry_id, "path": entry.path, **({"held": True} if entry.path in held else {})})
    return sorted(out, key=lambda item: (grammar.parse(item["id"]).prefix.encode("utf-8"),
                                         grammar.parse(item["id"]).number))


def landing_base(git: Git, state: DesiredState, tree: Tree, merging: tuple[str, ...] = ()) -> str | None:
    """B, where a branch's landing step starts (ADR-6.2): the newest commit of the default branch's first-parent chain
    that the judged tree holds, the commit beneath it or, during a merge, the merge commit it becomes, whose parents
    are that commit and the `MERGE_HEAD` commits (`merging`, AC-243): a branch merging the default branch in holds
    that branch's tip. None when there is no default branch's commit or no commit beneath the judged tree, and when
    that commit is B itself, a branch with no commit of its own to land."""
    if tree.commit is None or state.coordinate is None:
        return None
    held = (tree.commit, *merging)
    chain = git.check("rev-list", "--first-parent", state.coordinate).text.split()
    # note: `merge-base A B C` answers the bases of A and a merge of B and C, the merge commit `held` becomes.
    bases = set(git.run("merge-base", "--all", state.coordinate, *held).text.split())
    base = next((commit for commit in chain if commit in bases), None)
    if base is None:
        base = next((commit for commit in chain if any(git.is_ancestor(commit, head) for head in held)), None)
    return None if base == tree.commit else base


def _landing_tree(tree: IndexTree | WorktreeTree, base: str) -> Tree:
    """The judged tree's bytes over `base`: the tree a merge commit or a squash of its branch makes on the default
    branch, the branch's commits entering it there as one step."""
    if isinstance(tree, IndexTree):
        return IndexTree(tree.git, identity.LANDING, base, tree.index_listing())
    return WorktreeTree(tree.git, identity.LANDING, base, tree.overlay, tree.proposed)


def _landed(verdict: identity.Verdict) -> bool:
    """Whether the branch's own walk resolves or follows a Citation: it resolves at its Address, or its title leads
    to another Address (`E-CITE-STALE`)."""
    return verdict.kind == identity.RESOLVES or verdict.kind == identity.STALE and verdict.target is not None


def landing_lines(git: Git, state: DesiredState, tree: Tree, judgements: dict[str, Judgement],
                  judge: Callable[[], identity.CitationJudge], table: CitationTable | None = None,
                  resolved: Callable[[identity.Verdict], bool] = _landed) -> list[dict[str, str]]:
    """The `confirm` and `section` lines a branch's landing needs (ADR-6.2, a branch writes the lines its landing
    needs): for each Citation of an Entry whose file differs between B (`landing_base`) and the judged tree, a staged
    or working tree on a branch other than the default, that the branch's own walk resolves or follows (`resolved`) and
    that the landing step breaks, the branch's commits after B entering the default branch's chain at the judged tree
    (`E-CITE-IDENTITY` there), the line that break needs: a `confirm` line when the Address is kept, a `section` line to
    the Address the branch followed it to otherwise, its titles and `<body>` the landing step's. `judge` makes a
    citation judge of the request; `table`, the judged tree's citations, by default the judge's own reading.
    `{"address", "location", "kind", "line"}` each, `location` the citing line, `line` without its line feed, in the
    order of the Address, then of the location."""
    if not isinstance(tree, (IndexTree, WorktreeTree)):
        return []
    merging = merge_heads(git)
    base = landing_base(git, state, tree, merging)
    if base is None:
        return []
    landed = CommitTree(git, "landing", base)
    changed: set[str] = set()
    for judgement in judgements.values():
        paths = {entry.path for entry in judgement.entries.values() if entry.path is not None}
        if paths:
            mine, theirs = tree.files(judgement.registry.path), landed.files(judgement.registry.path)
            changed |= {path for path in paths if mine.get(path) != theirs.get(path)}
    if not changed:
        return []
    own_judge = judge()
    table = table if table is not None else own_judge.table(tree)
    prefixes = {registry.prefix: registry for registry in state.registries.values()}
    keep = set()
    for citation in table.citations:
        parsed = grammar.parse(citation.address) if identity.has_segments(citation) else None
        registry = prefixes.get(parsed.prefix) if parsed is not None else None
        entry = judgements[registry.key].entries.get(parsed.number) if registry is not None else None
        if entry is not None and entry.path in changed:
            keep.add(citation)
    if not keep:
        return []
    restricted = table.restricted(lambda citation: citation in keep)
    own = {verdict.citation: verdict for verdict in own_judge.judge(tree, restricted).verdicts}
    out = []
    for verdict in judge().judge(_landing_tree(tree, base), restricted, (tree.commit, *merging)).verdicts:
        mine = own.get(verdict.citation)
        if verdict.kind != identity.IDENTITY or mine is None or not resolved(mine) or verdict.broken_body is None:
            continue
        address = verdict.citation.address
        line: moving.SectionMove | moving.Confirmation
        if mine.kind == identity.STALE:
            line = moving.SectionMove(verdict.broken_at, verdict.broken_from, mine.target, mine.effective or "",
                                      verdict.broken_body)
        elif verdict.broken_at == address and verdict.broken_to is not None:
            line = moving.Confirmation(address, verdict.broken_from, verdict.broken_to, verdict.broken_body)
        else:
            continue
        out.append({"address": address, "location": f"{verdict.citation.path}:{verdict.citation.line}",
                    "kind": "section" if isinstance(line, moving.SectionMove) else "confirm",
                    "line": line.line().rstrip("\n")})
    return sorted(out, key=lambda item: (item["address"].encode("utf-8"), item["location"].encode("utf-8")))


def branch_of(git: Git, state: DesiredState, tree: Tree, proposed: str | None) -> str | None:
    """The branch whose drafts `check --tree staged` counts in its draft notice instead of refusing them (RUL-153): the
    branch `HEAD` names, when the judged tree is the staged tree and that branch is not the default
    branch; None on the default branch, with `HEAD` detached, and for every other tree."""
    if tree.kind != "index" or proposed is not None:
        return None
    return checked_out_branch(git, state)


def checked_out_branch(git: Git, state: DesiredState) -> str | None:
    """The branch `HEAD` names when it is not the default branch; None on the default branch and with `HEAD`
    detached: the branch a staged tree is judged on (`branch_of`), and the working tree's unfinished findings with it
    (ADR-8.2)."""
    named = git.run("symbolic-ref", "--quiet", "HEAD")
    branch = named.name.removeprefix("refs/heads/")
    return branch if named.returncode == 0 and branch and branch != state.default_branch else None


def entry_verdict(citation: Citation, prefixes: dict[str, Registry], judgements: dict[str, Judgement],
                  unaddressable: RefusedForms, provisional_refused: bool, drafted: Callable[[], Drafts],
                  admits: Callable[[Registry], bool], outside: bool = False) -> str | None:
    """C4's verdict on one citation from its entry's state, the first row that applies, as a code: `check`
    builds each refusal's diagnostic from it, and the LSP door's semantic tokens read it, so the two never
    disagree. A Provisional id the ledger's map records is `E-CITE-STALE` in every tree (`drafted().stale`, read
    only for a Provisional id), but in the validation's judgement; any other is
    `E-CITE-PROVISIONAL`, unless `provisional_refused` is false (the working tree) and the tree states it
    (`drafted().stated`). None when no row refuses it: an allowed Provisional id, a
    citation of a retired, unbound or shallow entry, and a citation of a resolving entry with no segments. A section
    of an entry whose form is refused (`unaddressable`) is judged against the nodes the form still reads
    (`section_verdict`). `ROUTED` for a section address of a resolving entry, which the identity of cited sections judges
    (`routed_verdicts`), refusing it whatever it finds when the address names no node of the judged tree. `outside`:
    the citation stands where its registry's cite-from policy does not admit it (`policy_refusals`). A citation of the
    global registry's prefix is `E-CITE-NAME-NUMBER` (`NAME_NUMBER`, ADR-23.2.10), whatever its entry's state, its
    segments included, in every tree: a declared name is cited by its name. A citation
    of a removed entry resolves where `admits` says the cited registry admits a removed entry's citation in the place
    it stands in (`entries.removal_admitted`: absent a declared policy, a durable registry admits none, ADR-5.2), and
    is `E-CITE-REMOVED` elsewhere, in every tree."""
    head = citation.address.split(".", 1)[0]
    if grammar.provisional_prefix(head) is not None:
        facts = drafted()
        if facts.stale(head):
            return "E-CITE-STALE"
        if provisional_refused or head not in facts.stated:
            return "E-CITE-PROVISIONAL"
        if outside:
            return "E-CITE-FROM"
        return draft_section_verdict(citation.address, head, facts)
    parsed = grammar.parse(citation.address)
    if parsed.prefix not in prefixes:
        return NAME_NUMBER
    registry = prefixes[parsed.prefix]
    entry = judgements[registry.key].entries.get(parsed.number)
    if entry is None:
        draft = None if provisional_refused else stated_draft(parsed, drafted)
        if draft is None:
            return "E-CITE-UNKNOWN"
        if outside:
            return "E-CITE-FROM"
        return draft_section_verdict(draft + citation.address[len(head):], draft, drafted())
    if entry.state in (RETIRED, UNBOUND, SHALLOW):
        return None
    if entry.state == REMOVED and admits(registry):
        return None
    if entry.state in REFUSED_STATES:
        return REFUSED_STATES[entry.state]
    if outside:
        return "E-CITE-FROM"
    return section_verdict(parsed, registry, unaddressable)


def stated_unknown(citation: Citation, prefixes: dict[str, Registry], judgements: dict[str, Judgement],
                   drafted: Callable[[], Drafts]) -> str | None:
    """`stated_draft` of `citation`, read only for the Citation of a final id no Entry of the judged tree holds."""
    head = citation.address.split(".", 1)[0]
    if grammar.provisional_prefix(head) is not None:
        return None
    parsed = grammar.parse(head)
    registry = prefixes.get(parsed.prefix)
    if registry is None or parsed.number in judgements[registry.key].entries:
        return None
    return stated_draft(parsed, drafted)


def stated_draft(parsed: grammar.Address, drafted: Callable[[], Drafts]) -> str | None:
    """The Provisional id of the drafted adoption of the judged tree whose file name or row states `parsed`'s id, which
    no Entry holds (ADR-34.2.9, ADR-34.2.11.1): its Citation is judged as that draft's, whose number the validation
    grants; None where no drafted adoption states it."""
    return drafted().stating.get(parsed.entry_id)


def section_verdict(parsed: grammar.Address, registry: Registry, unaddressable: RefusedForms) -> str | None:
    """`entry_verdict`'s last rows, for a Citation of a resolving entry: None with no segments; into a document whose
    form is refused (`RefusedForm`, ADR-8.2), `REFUSED_FORM` unless exactly one node it still reads holds the Address,
    which is then judged as any section is, its identity included;
    `E-CITE-SECTION` into a table row; else `ROUTED`, for the identity of cited sections."""
    if not parsed.segments:
        return None
    refused = unaddressable.get(parsed.entry_id)
    if refused is not None and refused.held(str(parsed)) != 1:
        return REFUSED_FORM
    if registry.is_file and registry.rows.on == TABLE:
        return "E-CITE-SECTION"
    return ROUTED


def draft_section_verdict(address: str, head: str, facts: Drafts) -> str | None:
    """`entry_verdict`'s last rows for a Citation of a draft the judged tree states and admits (ADR-34.2.11.1), the
    draft read as a bound Entry: None with no segments, `E-CITE-SECTION` into a table row, None into a document
    holding form errors, the form error being the one error, None where one node of its document holds the Address,
    and `E-CITE-SECTION` otherwise. No identity verdict: the validation writes the final id into every citing line,
    and identity is judged from there."""
    if address == head:
        return None
    document = facts.document(head)
    if document.table_row:
        return "E-CITE-SECTION"
    return None if document.refused or document.sections.held(address) else "E-CITE-SECTION"


def draft_error(code: str, citation: Citation, drafted: Drafts) -> Diagnostic:
    """The refusal of a Citation of a Provisional id (`entry_verdict`): `E-CITE-STALE` with the rewrite to the final id
    the ledger's map records, the segment kept, or the choice where two documents had the id (ADR-2.2), which `fix`, `fix renumber` and `sync` apply; at the draft's
    own declaration, `next: tessr sync`, which renames the draft, and no rewrite of one token (ADR-2.2); else
    `E-CITE-PROVISIONAL`."""
    head = citation.address.split(".", 1)[0]
    if code == "E-CITE-STALE" and head in drafted.choices:
        meant = [(final, *drafted.meaning(final)) for final in drafted.choices[head]]
        return Diagnostic("E-CITE-STALE", citation.location,
                          f"{head} is a provisional id {count_word(len(meant))} documents had: "
                          + "; ".join(f"{final}, {document}" for final, document, _ in meant),
                          "an id of one document", head,
                          "; or ".join(f"rewrite it as {final}{citation.address[len(head):]} if it means {document}"
                                       for final, _, document in meant), path=citation.path)
    if code == "E-CITE-STALE":
        final = drafted.granted[head] + citation.address[len(head):]
        message = f"{head} is a provisional id that tessr sync granted {drafted.granted[head]}"
        if (citation.path, citation.line) in drafted.declared:
            return Diagnostic("E-CITE-STALE", citation.location, f"{message}{STILL_CARRIED}", final,
                              citation.address, DECLARED_STALE_NEXT, path=citation.path)
        return Diagnostic("E-CITE-STALE", citation.location, message, final, citation.address, identity.STALE_NEXT,
                          rewrites=(citation.rewritten(final),), path=citation.path)
    return Diagnostic("E-CITE-PROVISIONAL", citation.location,
                      f"{head} is a provisional id, final once synced: cite the final id tessr sync prints",
                      "a final id", head, "tessr sync", path=citation.path)


def routed_verdicts(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                    tree: Tree, table: CitationTable, judgements: dict[str, Judgement],
                    judge_tree: Callable[[Registry, Tree], Judgement], routed: list[Citation],
                    located: dict[tuple[str, str | None], baselines.Baseline | None] | None = None,
                    behind: list[Citation] | None = None, rewriting: Rewriting | None = None,
                    withheld: set[tuple[str, str]] | None = None, lost: dict[Citation, Diagnostic] | None = None
                    ) -> tuple[list[Diagnostic], dict[Citation, list[Diagnostic]]]:
    """The refusals the identity of cited sections gives the `ROUTED` citations of `table` (`entry_verdict`):
    `E-CITE-SECTION` for an address no node of the judged tree holds and that did not resolve where its line was
    introduced, the judge's own verdict otherwise, and the judge's run-level errors; and the same refusals of each
    citation of `behind`, a section citation whose one verdict is `E-CITE-FROM` (ADR-8.2), kept apart, by citation:
    the verdicts after it in order, its `E-CITE-STALE` rewrite `tessr fix`'s, and what an ignore entry accepting the
    `E-CITE-FROM` leaves shown. `located`: the identity baselines the request has located (`identity.CitationJudge`);
    `rewriting`, the old tips of a work git rewrote, whose lines are read where they were written (ADR-6.2). `withheld`
    gains each citation, its path and its Address, that has no verdict since a file its history needs was not read. `lost`:
    the refusal of each Citation whose Address no node of a refused form holds, which stands unless its section is one of two
    that share an Address (AC-378)."""
    behind, lost = behind or [], lost or {}
    if not routed and not behind and not lost:
        return [], {}
    prefixes = {registry.prefix: registry for registry in state.registries.values()}
    keep = {*routed, *behind, *lost}
    judge_ = identity.CitationJudge(git, index, state, heads, judge_tree, located, rewriting)
    report = judge_.judge(tree, table.restricted(lambda citation: citation in keep))
    out = list(report.errors)
    shared = {verdict.citation: verdict.diagnostic for verdict in report.verdicts if verdict.shared}
    out += [shared.get(citation, refused) for citation, refused in lost.items()]
    if withheld is not None and not leftout.complete():
        withheld |= {(citation.path, citation.address)
                     for citation in keep - lost.keys() - {item.citation for item in report.verdicts}}
    after: dict[Citation, list[Diagnostic]] = {}
    outside = set(behind)
    read: dict[str, Sections] = {}
    for verdict in report.verdicts:
        if verdict.citation in lost:
            continue
        found: list[Diagnostic] = []
        if verdict.kind == identity.OUTSIDE:
            parsed = grammar.parse(verdict.citation.address)
            registry = prefixes[parsed.prefix]
            entry = judgements[registry.key].entries[parsed.number]
            if entry.entry_id not in read:
                data = judgements[registry.key].data if registry.is_file else tree.read(entry.path)
                read[entry.entry_id] = Sections(node[0] for node in index.entry_addresses(
                    registry, entry.path, data, entry.entry_id, entry.key)["nodes"])
            if not read[entry.entry_id].held(verdict.citation.address):
                found.append(_section_error(verdict.citation, parsed.entry_id, read[entry.entry_id], False,
                                            table.read_whole(verdict.citation), git,
                                            UNCOMMITTED if verdict.uncommitted else WRITTEN))
        elif verdict.diagnostic is not None:
            found.append(verdict.diagnostic)
        if verdict.citation in outside:
            after.setdefault(verdict.citation, []).extend(found)
        else:
            out += found
    return out, after


def second_document(state: DesiredState, judgements: dict[str, Judgement], errors: list[Diagnostic]) -> str | None:
    """The first id that a document `errors` refuses `E-ENTRY-UNREGISTERED` states while another document holds it."""
    refused = {error.path for error in errors if error.code == "E-ENTRY-UNREGISTERED"}
    for key, registry in state.registries.items():
        judgement = judgements[key]
        for member in judgement.unregistered:
            if (registry.path if registry.is_file else member) not in refused:
                continue
            if registry.is_file:
                row = judgement.rows.find(registry.locator(member)[len(LOCATOR_MARK):])
                number = row.number if row is not None else None
            else:
                number = registry.read(registry.locator(member)).number
            entry = judgement.entries.get(number) if number is not None else None
            if entry is not None and entry.resolves:
                return entry.entry_id
    return None


def name_number_error(citation: Citation, named: NamesJudgement, state: DesiredState) -> Diagnostic:
    """`E-CITE-NAME-NUMBER` (ADR-23.2.10) at the whole token, its `next:` the name to write in its place, the address
    to cite, or the words meant where neither stands for the number (`named_by_number`); no rewrite, since a
    name in place of a number is a sentence's change, which a person makes."""
    parsed = grammar.parse(citation.address)
    name, address = named_by_number(named, state, parsed.number)
    return Diagnostic(NAME_NUMBER, citation.location,
                      f"{citation.address} is a number of the global registry {named.registry.key}; a name is cited by "
                      "writing it, never by its number", name or address or "the words you mean", citation.address,
                      f"write the name {in_next(name, 'above')} in its place" if name is not None
                      else f"cite {in_next(address, 'the address above')}" if address is not None else WORDS_NEXT,
                      path=citation.path)


def citation_verdicts(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                      tree: Tree, table: CitationTable, judgements: dict[str, Judgement],
                      unaddressable: Mapping[str, RefusedForm],
                      judge_tree: Callable[[Registry, Tree], Judgement], drafted: Callable[[], Drafts],
                      historic: bool = False, lasting: bool | None = None, named: NamesJudgement | None = None,
                      branch: Callable[[], bool] = lambda: False, fetched: bool = False,
                      located: dict[tuple[str, str | None], baselines.Baseline | None] | None = None,
                      ignoring: bool = False, skipped: set[tuple[str, str]] | None = None,
                      rewriting: Rewriting | None = None, withheld: set[tuple[str, str]] | None = None
                      ) -> list[Diagnostic]:
    """C4: one verdict per address citation of `table`, `entry_verdict`'s, the routed ones judged by
    `routed_verdicts`; the refusals. With `historic`, the verdicts history's citations would have had: a
    provisional id is one in every tree, and no cite-from policy judges. `lasting` (by default, a staged tree or a
    commit) turns the working tree's allowances off: a provisional id and a citation outside its cite-from policy are
    refused. `named` is the global registry judged in the tree, which judges its prefix's citations and its name
    citations (`name_verdicts`). `branch`: whether the bytes are judged as the staged tree on a branch other than the default,
    whose drafts the draft notice counts, so a Provisional id that tree states is no refusal; asked only
    when a Provisional id is cited. `fetched`: `check --fetched`, the
    caller's statement that the ledgers were just fetched, which changes only an unknown id's `next:`.
    `located`: the identity baselines the request has located (`identity.CitationJudge`). A section citation refused
    `E-CITE-FROM` is judged by the identity of cited sections too, in the working tree and wherever an ignore list
    applies (`ignoring`): its `E-CITE-FROM` carries the verdicts after it (`Diagnostic.then`) and the `E-CITE-STALE`
    rewrite among them (ADR-8.2). With `skipped`, the merge hook's judgement (ADR-26.2.18), the `ROUTED` citations
    get no verdict and are added to it, each its path and its Address: every verdict the identity of cited sections gives
    reads the commit that wrote a line, a Citation naming no node of the tree among them, whose code depends on when its
    line was written. `rewriting` and `withheld`, as `routed_verdicts` reads them."""
    prefixes = {registry.prefix: registry for registry in state.registries.values()}
    out: list[Diagnostic] = []
    routed: list[Citation] = []
    epochs: dict[str, dict[int, int]] = {}
    removals: dict[tuple[str, int], str | None] = {}
    landed: dict[tuple[str, int], bool] = {}
    adopted_again: list[tuple[released.Released, dict[str, str], tuple[moving.SectionMove, ...]]] = []
    vacancies: dict[str, str | None] = {}
    nears: dict[tuple[str, int], tuple[dict[str, Any], ...]] = {}
    behind: dict[Citation, int] = {}
    lost: dict[Citation, Diagnostic] = {}
    lasting = tree.kind in ("index", "commit") if lasting is None else lasting
    provisional = any(grammar.provisional_prefix(citation.address.split(".", 1)[0]) is not None
                      or stated_unknown(citation, prefixes, judgements, drafted) for citation in table.citations)
    refused = historic or (lasting and not (provisional and branch()))
    outside = policy_refusals(state, table, judgements, lambda citation: stated_unknown(
        citation, prefixes, judgements, drafted) is not None) if lasting and not historic else {}
    kept = rollout.grandfathered_citations(git, index, state, heads, tree, table,
                                           [(citation, refusal[0]) for citation, refusal in outside.items()],
                                           judge_tree) if outside else set()
    place_of = places(judgements)
    for citation in table.citations:
        code = entry_verdict(citation, prefixes, judgements, unaddressable, refused,
                             drafted, lambda registry: removal_admitted(registry, place_of(citation.path, citation.line),
                                                                        state.registries),
                             citation in outside)
        if code is None:
            continue
        head = citation.address.split(".", 1)[0]
        if grammar.provisional_prefix(head) is not None:
            if code == "E-CITE-FROM":
                out.append(from_error(citation, *outside[citation]))
            elif code == "E-CITE-SECTION":
                document = drafted().document(head)
                out.append(_section_error(citation, head, document.sections, document.table_row,
                                          table.read_whole(citation), git,
                                          "" if document.table_row else UNCOMMITTED))
            else:
                out.append(draft_error(code, citation, drafted()))
            continue
        if grammar.parse(citation.address).prefix not in prefixes:
            out.append(name_number_error(citation, named, state))
            continue
        draft = None if refused else stated_unknown(citation, prefixes, judgements, drafted)
        if draft is not None:
            if code == "E-CITE-FROM":
                out.append(from_error(citation, *outside[citation]))
            else:
                document = drafted().document(draft)
                final = citation.address.split(".", 1)[0]
                out.append(_section_error(citation, final, document.sections,
                                          document.table_row, table.read_whole(citation), git,
                                          "" if document.table_row else UNCOMMITTED))
            continue
        if code == ROUTED:
            routed.append(citation)
            continue
        parsed = grammar.parse(citation.address)
        registry = prefixes[parsed.prefix]
        entry = judgements[registry.key].entries.get(parsed.number)
        if code == "E-CITE-UNKNOWN":
            current = heads[registry.key]
            counter = current.counter if current is not None else registry.counter_start - 1
            highest = unknown_expected(registry, counter, parsed.number)
            if registry.key not in vacancies:
                vacancies[registry.key] = vacant_next(state, registry, judgements[registry.key])
            vacant = vacancies[registry.key]
            if (registry.key, parsed.number) not in nears:
                nears[registry.key, parsed.number] = near_ids(state, tree, index, heads, judgements[registry.key],
                                                              judge_tree, registry, parsed)
            near = nears[registry.key, parsed.number]
            out.append(fetch_dependent(lambda fetched: Diagnostic(
                "E-CITE-UNKNOWN", citation.location,
                unknown_message(state, registry, current, parsed.number, fetched, vacant), highest, vacant_found(registry, parsed.entry_id, vacant),
                unknown_next(state, registry, current, parsed.number, fetched, vacant, tree.label),
                suggestions=near, path=citation.path), fetched))
        elif code == "E-CITE-RELEASED":
            if registry.key not in epochs:
                epochs[registry.key] = ledger.release_epochs(git, heads[registry.key].commit)
            if not adopted_again:
                held = moving.read(tree, state.as_declared).through(lambda: granted_drafts(state, heads))
                adopted_again.append((released.Released(git, index, state, judgements, tree), held.released,
                                      held.sections))
            reader, mapped, sections = adopted_again[0]
            reading = reader.reading(citation.address, mapped, sections)
            refusal = released_error("E-CITE-RELEASED", citation.location, registry, entry,
                                     epochs[registry.key].get(parsed.number), citation.path)
            out.append(refusal if reading is None else reader.diagnostic(citation, reading, refusal))
        elif code == "E-CITE-REMOVED":
            slot = (registry.key, parsed.number)
            if slot not in removals:
                removals[slot] = removing_commit(git, registry, entry.row, tree.commit, state.coordinate, index)
            out.append(removed_error("E-CITE-REMOVED", citation.location, registry, entry, removals[slot], tree.label,
                                     citation.path))
        elif code == "E-CITE-PENDING" and (second := judgements[registry.key].second_at(parsed.number)) is not None:
            out.append(second.error(code, citation.location, state.default_ref, citation.path))
        elif code == "E-CITE-PENDING":
            where = registry.repo_path(entry.row.locator)
            slot = (registry.key, parsed.number)
            if slot not in landed:
                landed[slot] = landed_pending(git, index, registry, entry.row, state.coordinate)
            cause = (landed_clause(state.default_ref) if landed[slot] else "it was minted or relinked on a branch "
                     f"that has not landed{'' if state.local_mode else f' on {state.default_ref} as last fetched'}")
            out.append(Diagnostic(
                "E-CITE-PENDING", citation.location,
                f"{parsed.entry_id} is recorded at {where}, a {'row' if registry.is_file else 'file'} this tree never "
                f"held: {cause}", where, "no row" if registry.is_file else "no file",
                pending_next(registry, parsed.entry_id, state.default_ref, landed[slot], state.local_mode),
                path=citation.path))
        elif code == "E-CITE-FROM":
            if citation not in kept:
                if (tree.kind == "worktree" or ignoring) and \
                        section_verdict(parsed, registry, unaddressable) == ROUTED:
                    behind[citation] = len(out)
                out.append(from_error(citation, registry, *outside[citation][1:]))
        elif parsed.entry_id in unaddressable:
            form = unaddressable[parsed.entry_id]
            if form.held(citation.address) == 0 and skipped is None:
                lost[citation] = form.error(citation, parsed.entry_id)
            else:
                out.append(form.error(citation, parsed.entry_id))
        else:
            out.append(_section_error(citation, parsed.entry_id, Sections(()), True, table.read_whole(citation), git))
    if named is not None:
        def chain(number: int) -> list[dict[str, Any]]:
            return superseded_by(state, tree, index, lambda registry: judge_tree(registry, tree),
                                 lambda registry: ledger.successors(heads[registry.key], state.as_declared), named.registry, number,
                                 lambda: named)

        out += name_verdicts(table, named, lasting, chain)
    judged, after = routed_verdicts(git, index, state, heads, tree, table, judgements, judge_tree, routed, located,
                                    list(behind), rewriting, withheld, lost) if skipped is None else ([], {})
    if skipped is not None:
        skipped |= {(citation.path, citation.address) for citation in [*routed, *behind]}
    for citation, then in after.items():
        rewrites = tuple(item for verdict in then if verdict.code == "E-CITE-STALE" for item in verdict.rewrites)
        out[behind[citation]] = replace(out[behind[citation]], rewrites=rewrites, then=tuple(then))
    padded = {citation.location: citation for citation in table.citations if citation.zeros}
    return [as_written(padded[diagnostic.location], diagnostic) if diagnostic.location in padded else diagnostic
            for diagnostic in out + judged]


def as_written(citation: Citation, diagnostic: Diagnostic) -> Diagnostic:
    """A finding on a padded Citation (ADR-7.2): its message, in both its forms, names the token as written and the
    Address it reads, once: a message that opens on the Address keeps it, named as read from the token; any other
    finding as it is."""
    if not citation.zeros:
        return diagnostic

    def named(message: str) -> str:
        return f"{citation.written} reads as {citation.address}: {message.removeprefix(f'{citation.address}: ')}"

    form = diagnostic.after_fetch
    return replace(diagnostic, message=named(diagnostic.message),
                   after_fetch=None if form is None else replace(form, built_message=named(form.built_message),
                                                                 message=named(form.message)))


def near_ids(state: DesiredState, tree: Tree, index: DerivedIndex, heads: dict[str, ledger.LedgerHead | None],
             judgement: Judgement, judge_tree: Callable[[Registry, Tree], Judgement], registry: Registry,
             parsed: grammar.Address) -> tuple[dict[str, Any], ...]:
    """The `did you mean:` of an `E-CITE-UNKNOWN` (ADR-26.2.24.7, ADR-26.2.24.8): the ids of its Registry a typo of
    the cited one most likely meant (`suggestions.near_entries`), each with its title in the judged tree and, retired,
    the chain of its successors, as `brief` suggests them. The same whatever a fetch answers, since a fetch adds no
    number the tree's documents hold: a suggestion is never an answer, and the `next:` stays the one action."""
    found = []
    for number, entry in suggestions.near_entries(judgement.entries, parsed.number):
        item: dict[str, Any] = {"argument": parsed.entry_id, "address": entry.entry_id,
                                "title": hop_title(tree, index, registry, entry, entry.entry_id),
                                "why": suggestions.near_why(entry)}
        chain = superseded_by(state, tree, index, lambda each: judge_tree(each, tree),
                              lambda each: ledger.successors(heads[each.key], state.as_declared), registry,
                              number) if entry.state == RETIRED else []
        found.append({**item, "superseded_by": chain} if chain else item)
    return tuple(found)


def name_verdicts(table: CitationTable, named: NamesJudgement, lasting: bool,
                  chain: Callable[[int], list[dict[str, Any]]]) -> list[Diagnostic]:
    """C4's verdict on each name citation of `table` (ADR-23.2.4): it resolves, unless its name is retired
    and the judged tree no longer declares it, which a staged tree or a commit (`lasting`) refuses
    `E-CITE-NAME-RETIRED`; the working tree drafts. A name a row still declares resolves, retired or not: a tombstone
    the tree holds declares it. The refusal names the successor the ledger records for the name, `next:` `tessr
    fix name --plan`; for a name retired with its entry, which has none, the entry's chain of successors (`chain`),
    `next:` the rewrite to the primary name of its last hop when that hop is a bound global entry. A name
    nothing replaces, retired alone with no successor or with an entry whose chain ends on no bound global entry, has
    no rewrite to offer: its `next:` is the edit by hand (`reworded`, ADR-26.2.24.7). A global entry is named by its
    name, never its number (ADR-23.2.10)."""
    if not lasting:
        return []
    out = []
    bindings = named.bindings()
    for citation, bound in retired_citations(table.names, named):
        if bound.successor:
            after, expected, remedy = (f', succeeded by "{bound.successor}"', f'its successor "{bound.successor}"',
                                       "tessr fix name --plan")
        elif named.entries.get(bound.number) != RETIRED:
            after, expected, remedy = " with no successor", "no retired name", reworded(citation.name, bindings)
        else:
            hops = chain(bound.number)
            last = hops[-1] if hops else None
            after = ", retired with its entry" + "".join(
                "; superseded by " + (f'"{hop["name"]}"' if hop.get("name") else hop["address"]
                                      + (" " + literal(hop["title"]) if hop["title"] is not None else ""))
                + f", {hop['state']}" for hop in hops)
            successor = (last["title"] if last is not None and last["title"] is not None and last["state"] == BOUND
                         and grammar.parse(last["address"]).prefix == named.registry.prefix else None)
            if successor is not None:
                expected, remedy = (f'the name "{successor}"',
                                    f"tessr fix name {quoted(citation.name)} {quoted(successor)} --plan")
            else:
                expected, remedy = "a name this tree declares", reworded(citation.name, bindings)
        out.append(Diagnostic("E-CITE-NAME-RETIRED", citation.location,
                              f'{literal(citation.name)} is a retired name{after}, and this tree no longer declares it', expected, f'the retired name {literal(citation.name)}', remedy,
                              path=citation.path))
    return out


COMMON_WORD_NEXT = "write it as a common word, in lower case or in other words"
OTHER_WORDS_NEXT = "write it in other words"


def reworded(name: str, bindings: Mapping[str, ledger.NameBinding]) -> str:
    """The `next:` of a Citation of a retired name that nothing replaces (ADR-26.2.24.7): no rewrite is proven, so the
    span is reworded by hand until it cites nothing. A name is matched in its declared case (ADR-23.2.3), so the
    same word in lower case cites nothing, and the line offers it, unless that would not clear the finding: its
    lower-case form is a name the ledger binds, active or retired, which the word would then cite. A name that
    holds no upper-case letter is that case, being the retired name itself. Derived from the name and the ledger,
    never left to the reader to test."""
    return OTHER_WORDS_NEXT if name.lower() in bindings else COMMON_WORD_NEXT


def retired_citations(citations: Iterable[NameCitation], named: NamesJudgement
                      ) -> list[tuple[NameCitation, ledger.NameBinding]]:
    """The name citations a staged tree or a commit refuses `E-CITE-NAME-RETIRED` (ADR-23.2.4), each with its
    name's binding: its name is retired, and the judged tree no longer declares it."""
    bindings = named.bindings()
    declared = named.declared()
    return [(citation, bindings[citation.name]) for citation in citations
            if citation.name in bindings and bindings[citation.name].state == ledger.RETIRED
            and citation.name not in declared]


def history_listing(table: CitationTable, verdicts: list[Diagnostic]) -> list[dict[str, Any]]:
    """Each history citation of `table` with the code C4 would have given it, in path, line and column
    order, each marked with its kind: an address citation resolves unless that code says the address names no node
    (an identity verdict names a node whose identity changed); a name citation of a bound name, with the span
    written, resolves unless that code refuses it (`name_verdicts`). A name no ledger row binds cites no entry and is
    not listed."""
    codes: dict[str, str] = {}
    for verdict in verdicts:
        codes.setdefault(verdict.location, verdict.code)
    rows: list[tuple[Citation | NameCitation, dict[str, Any]]] = []
    for citation in [*table.citations, *table.former]:
        code = codes.get(citation.location)
        rows.append((citation, {"path": citation.path, "line": citation.line, "kind": "address",
                                "address": citation.address, "resolves": code is None or code in RESOLVING_CODES,
                                "code": code}))
    for named in table.names:
        if named.address is not None:
            code = codes.get(named.location)
            rows.append((named, {"path": named.path, "line": named.line, "kind": "name", "address": named.address,
                                 "span": named.span, "resolves": code is None, "code": code}))
    rows.sort(key=lambda pair: (pair[0].path.encode("utf-8", "surrogateescape"), pair[0].line, pair[0].start))
    return [item for _, item in rows]


# -- --changed -------------------------------------------------------------------------------------------------

def base_commit(git: Git, tree: Tree) -> str | None:
    if tree.kind in ("index", "worktree"):
        return tree.commit
    return git.resolve(f"{tree.commit}^")


def changed_paths(git: Git, tree: Tree, base: str | None) -> set[str] | None:
    """The paths the judged tree changes relative to `base`; None when there is no base (every path changed)."""
    if base is None:
        return None
    if tree.kind == "commit":
        out = git.check("diff-tree", "-r", "--name-only", "--no-renames", "-z", base, tree.commit).stdout
    elif tree.kind == "index":
        out = git.check("diff-index", "--cached", "--name-only", "--no-renames", "-z", base).stdout
    else:
        out = (git.check("diff-index", "--name-only", "--no-renames", "-z", base).stdout
               + git.check("ls-files", "-z", "--others", "--exclude-standard").stdout)
    paths = {raw.decode("utf-8", "surrogateescape") for raw in out.split(b"\0") if raw}
    for path, (buffer, committed) in buffer_blobs(git, tree).items():
        if buffer == committed:
            paths.discard(path)
        else:
            paths.add(path)
    return paths


def base_state(git: Git, state: DesiredState, commit: str) -> DesiredState:
    """`state` with the registries `--changed`'s base commit declares (ADR-23.2.6), the names a registry declares
    before the change: none when its configuration does not read."""
    spec = f"{commit}:{REGISTRIES_FILE}"
    registries = registries_at(git, commit)
    return replace(state, registries=registries or {}, source=git.read_paths([spec])[spec] if registries else None)


def changed_declarations(git: Git, index: DerivedIndex, state: DesiredState, named: NamesJudgement | None,
                         base_tree: Tree | None, changed: set[str] | None,
                         heads_before: dict[str, ledger.LedgerHead | None]) -> set[str]:
    """The ids of the global entries whose declaring row `--changed`'s change adds, removes or edits (ADR-23.2.8): read
    only when a changed file is a declaring file. A declaring row's edit changes its entry's node, and
    so the verdict of a name citation in any file (a retired name the tree stops declaring is refused there), so
    `--changed` judges every citation of such an entry, by name and by address, wherever it stands. `heads_before`, the
    Ledger heads the base is judged against, its own projection where a Ledger is absent (ADR-8.2)."""
    if named is None or changed is None or base_tree is None or not (REGISTRIES_FILE in changed
                                                                     or any(map(state.names.declares_in, changed))):
        return set()
    base = judge_names(git, base_state(git, state, base_tree.commit), heads_before.get(state.names.key), base_tree,
                       index)
    return {state.names.entry_id(number) for number in changed_entries(named, base)}


@dataclass
class Edited:
    """What a change does to the nodes a Citation names (ADR-8.2): `nodes`, each Address it adds, removes or edits;
    `whole`, each id whose every Address may read otherwise, a missing one included: an Entry or a Draft one of the two
    trees alone resolves, or whose form one of them refuses, and a Global entry whose row changes."""

    nodes: set[str] = field(default_factory=set)
    whole: set[str] = field(default_factory=set)

    def holds(self, address: str | None) -> bool:
        """Whether the change adds, removes or edits what `address` names."""
        return address is not None and (address in self.nodes or address.split(".", 1)[0] in self.whole)

    def compare(self, index: DerivedIndex, registry: Registry, entry_id: str, now: tuple[str, str | None, bytes],
                before: tuple[str, str | None, bytes], base: Tree) -> None:
        """Adds what differs between the documents of `entry_id` in the two trees, each its path, its row key and its
        bytes, those of the tree `base` in `before`."""
        current, refused = _nodes(index, registry, entry_id, *now)
        with leftout.of(base):
            previous, was_refused = _nodes(index, registry, entry_id, *before)
        differing = {address for address in set(current) | set(previous) if current.get(address) != previous.get(address)}
        self.nodes |= differing
        if differing and (refused or was_refused):
            self.whole.add(entry_id)


def changed_nodes(index: DerivedIndex, state: DesiredState, tree: Tree, base_tree: Tree | None, changed: set[str],
                  judgements: dict[str, Judgement], judge_tree: Callable[[Registry, Tree], Judgement]) -> Edited:
    """What the change of the paths `changed` does to each Entry and each Draft (`Edited`), the Entry's state read in both
    trees: an exact move changes no node's bytes. A Draft is cited under its Provisional id, and a drafted adoption by
    the number its file or its row states too (ADR-34.2.11.1). An Entry is one of either tree: where a Ledger is absent,
    each tree is judged against its own projection, and an Entry the change deletes stands in the base's alone. With no
    base, every Address of each is added."""
    out = Edited()
    if base_tree is not None:
        base_tree.prepare(state.registries.values())
    for key, registry in state.registries.items():
        judgement = judgements[key]
        base = judge_tree(registry, base_tree) if base_tree is not None else None
        if base is not None:
            out.whole |= {base.entries[number].entry_id for number in base.entries.keys() - judgement.entries.keys()}
        for number, entry in judgement.entries.items():
            before = base.entries.get(number) if base is not None else None
            if before is None or entry.state != before.state and not (entry.resolves and before.resolves):
                out.whole.add(entry.entry_id)
            elif entry.resolves and (entry.path in changed or before.path in changed or entry.path != before.path):
                out.compare(index, registry, entry.entry_id,
                            (entry.path, entry.key, judgement.data if registry.is_file else tree.read(entry.path)),
                            (before.path, before.key, base.data if registry.is_file else base_tree.read(before.path)),
                            base_tree)
    if not any(registry.path == path if registry.is_file else registry.contains(path)
               for path in changed for registry in state.registries.values()):
        return out
    mine = {draft.entry_id: draft for draft in stated_drafts(state, tree, index.rows)}
    theirs = {draft.entry_id: draft for draft in stated_drafts(state, base_tree, index.rows)} \
        if base_tree is not None else {}
    for entry_id in {*mine, *theirs}:
        now, before = mine.get(entry_id), theirs.get(entry_id)
        draft = now or before
        number = stated_number(draft) if draft.member is not None else None
        cited = {entry_id} if number is None else {entry_id, draft.registry.entry_id(number)}
        if now is None or before is None:
            out.whole |= cited
        elif now.path in changed or before.path in changed:
            for name in cited:
                out.compare(index, now.registry, name,
                            (now.path, now.row.key if now.row is not None else None, tree.read(now.path)),
                            (before.path, before.row.key if before.row is not None else None,
                             base_tree.read(before.path)), base_tree)
    return out


def rebound(judgement: Judgement, base: Judgement) -> set[str]:
    """The files that are an Entry's or a Draft's of a registry in one of the two trees judged, and not the same one's in
    the other (ADR-8.2): what a file is decides the shape it is judged by and what it may cite."""
    def held(judged: Judgement) -> dict[str, set[str]]:
        out: dict[str, set[str]] = {path: {entry_id} for path, entry_id in judged.drafts.items()}
        for entry in judged.entries.values():
            if entry.path is not None and entry.declares:
                out.setdefault(entry.path, set()).add(entry.entry_id)
        return out

    now, before = held(judgement), held(base)
    return {path for path in {*now, *before} if now.get(path) != before.get(path)}


def _nodes(index: DerivedIndex, registry: Registry, entry_id: str, path: str, key: str | None, data: bytes
           ) -> tuple[dict[str, bytes], bool]:
    """Each Address of a document with its bytes, and whether its form is refused, or a reader failed on it."""
    if key is not None and index.rows(data, registry).find(key) is None:
        return {}, False
    table = index.entry_addresses(registry, path, data, entry_id, key)
    return ({node[0]: data[node[4]:node[5]] for node in [table["root"], *table["nodes"]]},
            bool(table["errors"]) or table is UNREAD_NODES)


# -- the run ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class IgnoreLists:
    """The ignore lists a run reads: whether either file is present, the judged tree's entries, both lists'
    defects (the judged tree's, reported; with any, nothing is ignored), whether the tree differs from the default
    branch's commit only at the list, and the entries that apply."""

    present: bool
    judged: tuple[ignore.Entry, ...]
    errors: list[Diagnostic]
    list_only: bool
    applies: dict[ignore.Finding, ignore.Applying]


def ignore_lists(git: Git, state: DesiredState, tree: Tree, tree_label: str) -> IgnoreLists:
    """The default branch's list and the judged tree's, read and intersected as `check` applies them; the
    LSP door's semantic tokens read the same. With neither file present nothing applies, and the list-only
    test, which lists the tree's differences, is not run."""
    context = format_context(git)
    source = state.coordinate if state.repair is None else state.repair.lenient_from
    default_list = git.read_paths([f"{source}:{ignore.IGNORE_FILE}"])[f"{source}:{ignore.IGNORE_FILE}"] \
        if source is not None else None
    judged_list = default_list if tree_label == DEFAULT else tree.read(ignore.IGNORE_FILE)
    default_entries, default_errors = ignore.read(default_list, context)
    judged_entries, list_errors = ignore.read(judged_list, context)
    present = default_list is not None or judged_list is not None
    list_only = (present and tree_label != DEFAULT and state.coordinate is not None
                 and only_list_differs(git, tree, state))
    if list_only:
        applies = ignore.applying((), judged_entries, True) if not list_errors else {}
    else:
        applies = ignore.applying(default_entries, judged_entries, False) if not (list_errors or default_errors) else {}
    return IgnoreLists(present, judged_entries, list_errors, list_only, applies)


def run(git: Git, index: DerivedIndex, tree_label: str, changed_only: bool, cache: dict,
        view: Callable[[DesiredState], LedgerView],
        overlay: dict[str, bytes] | None = None, proposed: str | None = None, fetched: bool = False,
        plan_shapes: bool = False, gate: bool = True, snapshot: Snapshot | None = None,
        reach: "Reach | None" = None, only: frozenset[str] | None = None, first: bool = False,
        refreshed: bool = False, validating: bool = False, history: bool = True, editor: bool = False,
        asked: "Asked | None" = None, looked: bool = False, was: Told | None = None) -> Outcome:
    """`check` over one judged tree; without `history`, the merge hook's judgement (ADR-26.2.18), no verdict that reads
    the commit that wrote a line: neither the identity of cited sections (`citation_verdicts`) nor the landing step
    (`landing_lines`); `validating`, the validation's own judgement of the working tree
    (ADR-34.2.11.1): its drafts read as a branch's are, on the Default branch's checkout and with `HEAD` detached
    too, since the validation grants every one of them, a draft another clone's validation already recorded included
    (`Drafts.validating`); `first`, `check`'s own request, judges the first configuration by its own while the
    default branch holds none (`configuration`, ADR-8.2); `refreshed`, this run follows the request's own fetch, so a
    Ledger still absent is absent on the remote: it is projected (`Reach.observed`, ADR-8.2), and where the projection
    does not decide the tree, its `E-CHECK-LEDGER` names the `next:` of the item it does not decide, never a fetch that
    cannot bring it; `looked`, a fetch of the ledgers ever ran in this clone, without which `fetched` shows no absent
    Ledger absent on the remote and is not stated where nothing else shows the fetch (ADR-8.2). With `proposed` (`check --propose`), the working tree with that path's
    bytes in `overlay` is judged as the staged tree would be once they were written and staged: no allowance of an unfinished finding
    (C3, C6 and `E-CITE-FROM` refused, a provisional id too), judged as `--changed` judges, and, under
    `policy.adopt_on_commit` outside a schema bump, no unregistered candidate refused, since the commit would adopt
    it. `changed_only`, `--changed` (ADR-8.2): the full check's findings less the old ones, those that the check of the
    base gives too (`caused`). A change that touches a file under `.tessera/`, or whose base no check can judge, is
    judged whole. Any other is judged from what it touches: C1 to C3, the Moves file's lines and the counts over the
    whole tree, then C4 to C6 over whole files, the changed ones, each a list names, and each that becomes an Entry's,
    another's or nobody's (`rebound`), and in every other file C4 at each Citation of a node the change edits (`Edited`)
    and C5 at each link to such a file. `editor`, the LSP door's diagnostics (ADR-25.2.6.1): the full check's
    findings located in the open buffers, which `overlay` holds, changed or not, and in the changed paths, never the full
    check itself; the base is asked nothing. `asked`, the judgement of a base (`given_before`), at the files `only`
    names. `fetched` (`check --fetched`) turns an id above the fetched counter from one to fetch into
    a wrong id in the `next:` of `E-CITE-UNKNOWN` and `E-ENTRY-UNREGISTERED`, and changes nothing else.
    With `plan_shapes` (`tessr fix`), C6 also runs on the working tree as a staged tree is judged, its
    findings kept apart for the plan (`Outcome.planned_shapes`), never among the run's own. `gate` off is
    `baseline_refusal`'s own check of the commit a change declares as the identity baseline, which verifies no
    declaration of its own. `snapshot`, a lazy fetch's second judgement (ADR-26.2.8), judges the tree the first read,
    stamped as the first was; the outcome's own `snapshot` is what a second judgement reads. `reach`, the reading of
    the tree a caller already made (`POST /v1/graph`, ADR-30.2.1), is judged in place of a new one, so the verdicts
    are of the tree, configuration and Ledger view the caller read. `only`, the reading of whole files of `debt_growth`
    and `given_before`, judges the citations and links located in those paths alone, with no growth of its own, and no
    stale entry but where `asked`. `was`, the old tips of a work git rewrote (`--was`, the `post-rewrite` hook), in
    place of those a squash not yet committed names (ADR-6.2, `rewritten`); read with `history` alone."""
    if reach is None:
        reach = Reach(git, index, tree_label, cache, view, overlay, proposed, gate,
                      snapshot.tree if snapshot is not None else None, first=first, observed=refreshed or fetched and looked)
    if reach.stop == STOP_SHALLOW:
        return shallow_refusal(git, tree_label, overlay)
    tree, state, configured, _, bump = reach.configured
    errors = list(configured)
    arms = ["C1"]
    if snapshot is not None:
        coordinate = snapshot.coordinate
    else:
        coordinate = stamp(git, tree, state) if tree is not None else {"tree": "commit", "commit": None}
        if proposed is not None and tree is not None:
            coordinate["proposed"] = {"path": proposed, "blob": tree.blobs([proposed])[proposed]}
    taken = Snapshot(tree, coordinate, state, reach=reach) if tree is not None and state is not None else None
    said = STATED if fetched else None
    if reach.stop == STOP_CONFIGURATION:
        return Outcome(coordinate, {}, _sorted(errors), arms, fetched=said, snapshot=taken)
    located = baselines.locate(git, state, tree)
    judged = {**selected_configuration(git, state, bump, ignore_list=True),
              "baseline": located.to_json() if located is not None else None}
    refs = reach.ledgers.refs
    if said is None and reach.earlier:
        said = FETCHED_EARLIER
    taken = replace(taken, view=reach.ledgers.view) if taken is not None else None
    ledgers = {key: refs.get(key) for key in sorted(state.ledger_keys())}
    if reach.stop == STOP_UNFETCHED:
        return Outcome(coordinate, ledgers, [*_sorted(errors), *ledger_errors(git, index, state, reach.ledgers, reach.ledgers.undo,
                                                                         refreshed, reach.declares)], arms,
                       judged, snapshot=taken, unobserved=True)
    projection = reach.projection
    if reach.stop == STOP_UNDECIDED:
        declares = bump.declares if isinstance(bump, Declaration) else ()
        refused = [undecided_error(key, item, key in declares, reach.ledgers.undo.get(key), isinstance(bump, Bump),
                                   reach.earlier) for key, item in projection.undecided.items()]
        return Outcome(coordinate, ledgers, _sorted(errors + refused + leftout.findings(leftout.files())), arms, judged,
                       fetched=said, snapshot=taken,
                       unobserved=projection.lacks)
    heads = projection.heads
    memo: dict[tuple[str, int], Judgement] = {}
    base_tree: Tree | None = None
    heads_before = heads

    def judge_tree(registry: Registry, judged: Tree) -> Judgement:
        slot = (registry.key, id(judged))
        if slot not in memo:
            head = heads_before.get(registry.key) if judged is base_tree else heads[registry.key]
            memo[slot] = judge(git, registry, head, judged, index, state.coordinate)
        return memo[slot]

    tree.prepare(state.registries.values())
    judgements = projection.judgements
    if judgements is None:
        judgements = judge_all(git, state.registries, heads, tree, index, state.coordinate)
    elif projection.table is not None:
        table = projection.table
    memo.update({(key, id(tree)): judgement for key, judgement in judgements.items()})
    if projection.table is None:
        table = citation_table(git, tree, state, index, judgements,
                               list(state.former_prefixes()), within=only if asked is None else None)
    rewriting = Rewriting(git, tree, table, was) if asked is None and history else None
    table = foreign_scopes.with_foreign_names(git, index, state, table)
    changed: set[str] | None = None
    touched: frozenset[str] | None = None
    base = beneath = None
    if only is not None:
        changed = set(only)
    elif changed_only:
        base = base_commit(git, tree)
        changed = changed_paths(git, tree, base)
        if changed is not None and editor:
            changed |= set(tree.overlay)
        elif changed is not None:
            touched = frozenset(changed)
            beneath = base_reach(git, index, cache, view, reach, base, touched, first)
            if beneath is None or any(path.startswith(TESSERA_DIR) for path in touched):
                changed = None
    whole = not editor and (only is None or asked is not None)
    listed_debt = debt_entries(tree) if not configured and (whole or editor) else []
    if editor and changed is not None and REGISTRIES_FILE in changed and listed_debt:
        entries = [path for path, _, _ in listed_debt]
        changed |= {*entries, *(file for files in tree.list_under(entries).values() for file in files)}
    named = judge_names(git, state, heads[state.names.key], tree, index) if state.names is not None else None
    if changed is not None and beneath is not None:
        base_tree, heads_before = beneath.configured[0], beneath.projection.heads
        memo.update({(key, id(base_tree)): judgement for key, judgement in (beneath.projection.judgements or {}).items()})
    elif changed is not None and base is not None:
        base_tree = CommitTree(git, "base", base)
    lists = asked.lists if asked is not None else ignore_lists(git, state, tree, tree_label)
    errors += lists.errors
    redeclared = changed_declarations(git, index, state, named, base_tree, changed, heads_before)
    tokens = {citation.location: citation for citation in [*table.citations, *table.former]}
    tokens.update({lookalike.location: lookalike for lookalike in table.padded})

    def in_scope(error: Diagnostic) -> bool:
        """Whether the run keeps `error`: always, but for the editor's diagnostics and `debt_growth`'s files, by the path
        it is located in, carried beside its location (ADR-8.2); one that states no path is kept, so a producer that
        omits it over-reports and never drops a finding."""
        return whole or changed is None or error.path is None or error.path in changed

    arms += list(ARMS[1:])
    allows_unfinished = tree.kind == "worktree" and proposed is None
    adopted = (proposed is not None or allows_unfinished) and state.adopt_on_commit and not isinstance(bump, Bump)
    changes = names_changed(git, index, state, judgements)
    hooked = adopted_by_the_hook(git, index, state, tree, judgements, heads, changes) if adopted and proposed is None else None
    branch = branch_of(git, state, tree, proposed)
    named_branch: list[str | None] = []

    def judging_branch() -> str | None:
        """The branch the staged tree of these bytes is judged on (`branch_of`), read once and only when a verdict
        depends on it: a Provisional id cited, or a candidate a moves file's `adopt` line names; for a base, the
        branch of the tree it is judged for."""
        if asked is not None:
            return asked.branch
        if not allows_unfinished:
            return branch
        if not named_branch:
            named_branch.append(checked_out_branch(git, state) or (state.default_branch if validating else None))
        return named_branch[0]
    facts: list[Drafts] = []

    def drafted() -> Drafts:
        if not facts:
            facts.append(draft_facts(state, heads, tree, index, validating))
        return facts[0]

    moves = moving.read(tree, state.as_declared).through(lambda: drafted().granted)

    drafted_adoptions, adoption_conflicts = adopted_drafts(state, judgements, moves, projection.shielded)
    adopting = frozenset(member for _, member in moves.adopts
                         if adoptable(state, judgements, member) is not None) | drafted_adoptions
    errors += adoption_conflicts
    claims_read: dict[tuple[str, str], set[int]] = {}
    flying = storages_in_flight(git, state, tree)
    flown: dict[str, tuple[Registry, str]] = {}
    relinking = relink_conflict_nexts(state, moves, judgements)
    unaddressable: dict[str, RefusedForm] = {}
    named_numbers: list[dict[str, Any]] = []
    retitled = [item.to_json(state.default_ref) for key in state.registries
                for item in told_titles(judgements[key], changes[key])
                if changed is None or judgements[key].entries[item.number].path in changed]
    for key, registry in state.registries.items():
        found, broken = entry_errors(state, registry, judgements[key], tree, index, relinking, changes[key])
        if isinstance(bump, Reform) and key in bump.reforms:
            found = migrating_labels(git, cache, registry, tree, found)
        unaddressable.update(broken)
        errors += found
        errors += [off_template_error(registry, judgements[key], path, stated)
                   for path, stated in off_template(registry, judgements[key])]
        named_numbers += [name_notice(registry, judgements[key], path, stated) for path, stated in numbered_off_template(
            registry, judgements[key],
            None if changed is None else [path for path in judgements[key].tree.files(registry.path) if path in changed])]
        if not adopted or hooked is not None and not hooked.issuperset(judgements[key].unregistered):
            members: dict[str, str] = {}
            held = projection.held.get(key, frozenset()) | projection.shielded.keys()
            left = replace(judgements[key], unregistered=[member for member in judgements[key].unregistered
                                                          if member not in held and member not in (hooked or ())]
                           ) if held or hooked else judgements[key]
            titles = LastTitles(git, index, left, state.coordinate)
            errors += [error for error in unregistered_errors(
                state, registry, left,
                lambda entry, registry=registry: removing_commit(git, registry, entry.row, tree.commit,
                                                                 state.coordinate, index), adopting, relinking, fetched,
                lambda member, number, registry=registry: claim(git, index, state, {registry.key: {number}}, [member],
                                                                 claims_read), members if key in flying else None,
                lambda number, key=key: tree.kind in ("worktree", "index")
                and uncommitted(git, index, state, key, number, claims_read),
                partial(stated_holder_next, git, index, state, registry, left, titles), changes[key], titles)
                       if error.next != "tessr sync" or judging_branch() is None]
            flown.update((location, (registry, member)) for location, member in members.items())
    errors += [error for entry_id in sorted(drafted().stated, key=lambda entry_id: entry_id.encode("utf-8"))
               for error in drafted().document(entry_id).errors]
    errors += removal_errors(git, state, bump.removes if isinstance(bump, Declaration) else (), heads, refs)
    errors += prefix_errors(git, state, refs)
    if named is not None:
        renames = bump.renames if isinstance(bump, Declaration) else ()
        drafted_found, drafted_rows = named_draft_errors(state, named, moves, projection.shielded)
        errors += [error for error in name_errors(state, named, lasting=True, renames=renames)
                   if not (error.code == "E-NAME-UNREGISTERED" and error.location.rsplit(":", 1)[0] in drafted_rows
                           and judging_branch() is not None)] + drafted_found
        drafted_names = len(drafted_rows) if branch is not None else 0
    else:
        drafted_rows, drafted_names = set(), 0

    def ungranted() -> int:
        """The drafts the judged tree holds that a validation would still grant (ADR-34.2.11.3): a draft under a
        Provisional id no `map` grants, a `draft` line of one, an adoption it drafts, and a drafted rename whose
        successor no row of the Global registry's Ledger, as recorded and not as the drafted acts project it, binds."""
        facts = drafted()
        renamed = [line for line in drafted_lines(moves) if line.kind == moving.RETIRE_NAME and line.successor]
        recorded = names_head(git, state, refs) if renamed and state.names is not None else None
        renames = [line for line in renamed if recorded is not None and recorded.binding(line.successor) is None]
        return len(facts.stated - set(facts.granted) - facts.lined) + len(adopting) + len(drafted_rows) + len(renames)

    def shapes(files: set[str] | None) -> list[Diagnostic]:
        """C6's findings of the entries and the drafts of `files`, of every one when None: a change turns the shape of the
        entries of the files judged whole alone, so selecting before judging gives what filtering after it gives
        (ADR-8.2)."""
        return [error for key, registry in state.registries.items()
                for error in shape_errors(git, index, state, registry, judgements[key], tree, heads[key],
                                          lambda entry: files is None or entry.path in files)] \
            + [error for entry_id in sorted(drafted().stated, key=lambda entry_id: entry_id.encode("utf-8"))
               for error in drafted().shaped(entry_id) if files is None or error.path in files]

    partly = touched is not None and changed is not None
    if partly:
        changed |= {*(entry.path for entry in lists.judged), *(path for path, _, _ in listed_debt), *state.citation_debt}
    shaped = shapes(changed)
    if partly:
        # note: the base is read after the judged tree's shapes, so that a shape's baseline is read down one history, once
        base_tree.prepare(state.registries.values())
        others = {path for key, registry in state.registries.items()
                  for path in rebound(judgements[key], judge_tree(registry, base_tree))} - changed
        changed |= others
        shaped += shapes(others)
    if isinstance(bump, Bump):
        shaped = [replace(error, next=CAP_RAISED.sub("", error.next)) for error in shaped]
    errors = [error for error in errors + shaped if in_scope(error)]
    if flown and asked is None:
        on_default: dict[str, frozenset[str]] = {}

        def landed(registry: Registry) -> frozenset[str]:
            if registry.key not in on_default:
                on_default[registry.key] = held_on_default(git, index, state, registry)
            return on_default[registry.key]

        changed_storage = in_flight_registries(git, tree)

        def left_out(registry: Registry, member: str) -> bool:
            after = changed_storage.get(registry.key)
            return after is not None and not after.is_file and not after.is_candidate(member)

        staged = tree.kind == "index"
        errors = in_flight_nexts(errors, flown, landing(git, tree, state.remote, state.default_branch)
                                 if staged else None, landed, left_out,
                                 placed_in(git, index, tree) if staged else None,
                                 landed_ahead(git, index, state, tree, judgements, [
                                     flown[error.location] for error in errors
                                     if error.code == "E-ENTRY-UNREGISTERED" and error.location in flown]),
                                 state.remote)
    planned_shapes = shaped if allows_unfinished and plan_shapes else []
    for key, registry in state.registries.items():
        counted = count_error(registry, judgements[key], tree)
        if counted is not None and in_scope(counted):
            errors.append(counted)
    names = naming.name_set(state, named) if named is not None else None
    if redeclared:
        table = naming.with_names(git, index, table, state.prefixes(), names)
    edited = changed_nodes(index, state, tree, base_tree, changed if touched is None else touched, judgements,
                           judge_tree) if base_tree is not None else Edited()
    edited.whole |= redeclared
    binary = {refused.path for refused in table.refused
              if refused.code == "E-CHECK-BINARY" and not state.in_history(refused.path)}
    if named is not None and not redeclared:
        table = naming.with_names(git, index, table, state.prefixes(), names, changed)
    if changed is not None:
        directives = table.directives if redeclared and not editor else None
        table = table.restricted(lambda citation: citation.path in changed or edited.holds(citation.address))
        table = table if directives is None else replace(table, directives=directives)
    errors += [conflict_error(state, conflict) for conflict in table.conflicts]
    carried_out, carried_history = carried_lists(state, bump)
    table = table.restricted(lambda citation: not carried_out(citation.path, getattr(citation, "address", None)))

    def in_history(citation: Any) -> bool:
        return state.in_history(citation.path) or carried_history(citation.path, getattr(citation, "address", None))
    historic = table.restricted(in_history)
    table = table.restricted(lambda citation: not in_history(citation))
    errors += [refused_error(refused) for refused in table.refused]
    taking = {(directive.path, directive.line, directive.start) for directive in table.directives if directive.unread}
    errors += [found for directive in table.directives if (found := directive_error(
        directive, (directive.path, *(directive.same_as or (directive.line, directive.start))) in taking)) is not None]
    directed = sorted([*table.directives, *historic.directives],
                      key=lambda directive: (directive.path.encode("utf-8", "surrogateescape"), directive.line,
                                             directive.start))
    errors += [former_error(state, citation, lambda: drafted().granted, named) for citation in table.former]
    errors += [scope_error(state, citation) for citation in table.foreign if citation.scope not in state.scopes]
    foreign = foreign_scopes.judged(git, index, state, table.foreign, snapshot is not None, fetch_dependent,
                                    table.foreign_names).recorded(git)
    errors += foreign.findings
    taken = replace(taken, scopes=foreign.coordinates()) if taken is not None else None
    skipped: set[tuple[str, str]] | None = None if history else set()

    withheld: set[tuple[str, str]] = set()
    errors += citation_verdicts(git, index, state, heads, tree, table, judgements, unaddressable, judge_tree, drafted,
                                lasting=True, named=named, branch=lambda: judging_branch() is not None, fetched=fetched,
                                located={(tree.kind, tree.commit): located}, ignoring=bool(lists.applies),
                                skipped=skipped, rewriting=rewriting, withheld=withheld)
    if moves.present:
        errors += moves_errors(state, moves, drafted(), judgements, changes)
    if projection.drafted is not None:
        acts = {told: projection.drafted.errors(told or state.local_mode) for told in (False, True)}
        errors += [fetch_dependent(lambda told, at=at: acts[told][at], fetched) for at in range(len(acts[True]))]
    if projection.shielded:
        owners = {owner for _, _, owner in projection.shielded.values()}
        errors = [error for error in errors
                  if not (error.code == "E-ENTRY-UNBOUND" and error.message.split(" ", 1)[0] in owners)]
    targets = Targets(git, index, state, judgements, named, tree)
    errors += [fetch_dependent(lambda fetched: lookalike_error(state, judgements, named, table, lookalike, fetched,
                                                               targets, tree.label), fetched) for lookalike in table.padded]
    errors = withheld_rewrites(errors, targets)
    left_out = unjudged(state)
    links = judge_links(index, git, tree, table, lambda path: not left_out(path), state.untracked_pattern, changed)
    errors += links.errors
    listed = None
    if state.declares_history or state.carried is not None and state.carried.declares_history:
        would = citation_verdicts(git, index, state, heads, tree, historic, judgements, unaddressable, judge_tree,
                                  drafted, historic=True, lasting=not allows_unfinished, named=named, fetched=fetched,
                                  located={(tree.kind, tree.commit): located}, skipped=None if history else set())
        would += [former_error(state, citation, lambda: drafted().granted, named) for citation in historic.former]
        listed = history_listing(historic, would)
    declared = declared_finding(state, bump, tokens)
    errors = [error for error in errors if not (declared(error) and error.path is not None
                                                and (carried_out(error.path, None) or carried_history(error.path, None)))]
    errors += landing_drafting(git, state, tree, branch if tree.kind == "index" and proposed is None
                               else checked_out_branch(git, state) if tree.kind in ("worktree", "index") else None,
                               ungranted)
    if tree.kind in ("worktree", "index") and (state.draft_all or moving.read(tree, state.as_declared).drafting):
        errors = [drafted_stale_said(drafted_adoption_said(error)) for error in errors]
    kept, ignored = ignore.apply(_sorted(errors), tokens, lists.applies, lists.judged,
                                 lambda entry: whole and (changed is None or not entry.code.startswith("E-CITE-")
                                                          or entry.path in changed)
                                 and not ((skipped or withheld) and entry.code in (*LINEAGE_CODES, "E-CITE-SECTION")
                                          and (entry.path, entry.address) in {*(skipped or ()), *withheld})
                                 and entry.path not in binary and entry.path not in leftout.files())
    lineage = None if changed is not None else any(error.code in LINEAGE_CODES
                                                   for error in [*kept, *(item.finding for item in ignored)])
    def is_debt(error: Diagnostic) -> bool:
        return counted_as_debt(state, error) or state.carried is not None and declared(error) \
            and counted_as_debt(state.carried, error)

    holds_debt = state.declares_debt or state.carried is not None and state.carried.declares_debt
    debt = [as_debt(error, tree.label) for error in kept if is_debt(error)] if holds_debt else None
    kept = [error for error in kept if not is_debt(error)]
    kept += stale_debt(state, tree, listed_debt, [*(debt or []), *kept], changed,
                       binary | leftout.files().keys() | {path for path, _ in (*(skipped or ()), *withheld)})
    if beneath is not None:
        waived = {entry.location: entry.path for entry in lists.judged}
        waived.update((_debt_at(line, column), path) for path, line, column in listed_debt)
        kept = caused(git, kept, touched, waived, base, lambda files: given_before(
            git, index, cache, view, beneath, lists, base, files, touched, judging_branch(), first, refreshed, history))
    grown = debt_growth(git, index, cache, view, reach, tree, state, bump, debt, tokens, fetched, coordinate, history) \
        if only is None and not editor and debt is not None else None
    if touched is not None and debt is not None:
        debt = [error for error in debt if error.path in touched]
    foreign_findings = foreign.findings
    allowed = [error for error in kept if allows_unfinished and allowed_unfinished(error, drafted)
               and error not in foreign_findings]
    kept = [error for error in kept if not (allows_unfinished and allowed_unfinished(error, drafted))
            or error in foreign_findings]
    if rewriting is not None:
        kept = rewriting.settled(kept, second_document(state, judgements, kept))
    listing = None if not lists.present else (ignore.TREE if lists.list_only else ignore.INTERSECTION)
    counted = len(drafted().stated - set(drafted().granted) - drafted().lined) + len(adopting) + drafted_names \
        if branch is not None else 0
    acted = branch_acts(git, state, projection.drafted) if branch is not None else 0
    held = branch is not None and moving.read(tree, state.as_declared).drafting
    drafting = branch is not None and (held or state.draft_all)
    ends = branch is not None and not held and moving.head_line(git) is not None and not ungranted()
    moving_on = [*unfollowed(git, state, judgements, changes),
                 *(landing_lines(git, state, tree, judgements,
                                 lambda: identity.CitationJudge(git, index, state, heads, judge_tree,
                                                                {(tree.kind, tree.commit): located}),
                                 table) if history else [])] \
        if branch is not None else []
    kept += [error for error in leftout.findings(leftout.files()) if in_scope(error)]
    return Outcome(coordinate, ledgers, _sorted(kept), arms, judged, projection.projected, listed,
                   ignored if listing is not None else None, listing, tokens,
                   {"branch": branch, "count": counted, "acts": acted, **({"drafting": True} if drafting else {}),
                    **({"ends": ending_next(state)} if ends else {})}
                   if counted or acted or drafting or ends else None,
                   {"branch": branch, "unfollowed": moving_on, "default_branch": state.default_branch} if moving_on else None,
                   links.untracked if state.links_untracked is not None else None,
                   {key: rollout.baseline(git, state.coordinate, key, state.horizon) for key, registry in sorted(state.registries.items())
                    if rollout.staged(registry)},
                   planned_shapes, held_notices(git, index, state, judgements, tree, heads) if branch is not None else [],
                   name_notices=named_numbers, retitled=retitled,
                   old_lines=told_old_lines(judgements), lines_again=told_lines_again(moves, judgements),
                   baseline_candidate=candidate(git, state, tree, lineage), lineage=lineage, fetched=said,
                   snapshot=taken, untracked_judged=table.untracked_judged(), unfinished=allowed, debt=debt,
                   debt_grown=grown, outcome_lists=state.outcome_lists, outcome_held=None if state.outcome_held is None
                   else {"lists": list(state.outcome_held[0]), "next": state.outcome_held[1]},
                   foreign=foreign, adopts=len(hooked or ()), directives=directed,
                   missing=_missing(projection.missing(state), reach.counted), counted=reach.counted,
                   horizon=horizon_notices(git, index, state, lambda _: reach.ledgers),
                   rewritten=rewriting.notices(kept) if rewriting is not None else {},
                   projected_rows=named is not None and state.names.key in projection.projected
                   and not (isinstance(bump, Declaration) and state.names.key in bump.declares)
                   and projected_only(git, state, named))


@dataclass(frozen=True)
class Asked:
    """What a base is judged with in place of its own (ADR-8.2): the branch of the tree it is judged for, whose drafts it
    allows, and the ignore lists, its own entries among them, the items that apply those of that tree
    (`ignores_before`)."""

    branch: str | None
    lists: IgnoreLists


def caused(git: Git, kept: list[Diagnostic], touched: frozenset[str], waived: dict[str, str], base: str,
           before: Callable[[frozenset[str]], dict[tuple[Any, ...], int]]) -> list[Diagnostic]:
    """`kept`, the findings of a tree that changes the paths `touched` of `base`, less the old ones (ADR-8.2): each
    located at another path, or that counts the entries of a registry, that `before`, asked only when there is one and
    at its file alone, gives too, by its subject and its count, never by its words. Never old: one located at no path,
    or that leaves the run unable to judge (exit 2), a stale entry where the change touches a list, and, in a schema
    bump, one of a rule changed since the base's schema. `waived` names, by location, the file each ignore item and debt
    entry names: a stale one is judged there."""
    was = plain_config(git, base)[REGISTRIES_FILE].get("schema") if REGISTRIES_FILE in touched else None
    never = rules_changed_since(was) if type(was) is int else ()
    if touched & {REGISTRIES_FILE, ignore.IGNORE_FILE}:
        never += ("E-IGNORE-STALE", "E-DEBT-STALE")
    asked = [error for error in kept if error.path not in (None, NOWHERE)
             and (error.path not in touched or error.code == "E-SHAPE-COUNT")
             and error.exit_code != EXIT_ENVIRONMENT and not error.code.startswith(never)]
    given = before(frozenset(waived.get(error.location, error.path) for error in asked)) if asked else {}
    old = {id(error) for error in asked if error.subject in given and error.excess <= given[error.subject]}
    return [error for error in kept if id(error) not in old]


def base_reach(git: Git, index: DerivedIndex, cache: dict, view: Callable[[DesiredState], LedgerView], reach: Reach,
               base: str | None, touched: frozenset[str], first: bool) -> Reach | None:
    """The reading of `base`, the commit the tree of `reach` changes the paths `touched` of, or None where no check can
    judge it (ADR-8.2): with the configuration that judges its own tree, one a released schema wrote included, and that
    tree's outcome lists (`outcomes_before`). Where the two trees hold the default branch's own bytes, that configuration
    is the one already read."""
    judged, state, errors, _, bump = reach.configured
    tree = CommitTree(git, "base", base)
    beneath = Reach(git, index, base, cache, view, opened=tree, first=first, observed=reach.observed, base=True)
    beneath._viewed = reach._viewed
    if REGISTRIES_FILE not in touched and not errors and bump is None and judged.read(REGISTRIES_FILE) == state.source:
        beneath.__dict__["configured"] = (tree, state, [], True, None)
        return beneath if beneath.stop is None else None
    _, own, refused, readable, form = beneath.configured
    if own is not None:
        own = outcomes_before(own, state, tree, judged) if REGISTRIES_FILE in touched \
            else with_outcomes(own, state, lambda name: ())
        beneath.__dict__["configured"] = (tree, own, refused, readable, form)
    return beneath if beneath.stop is None else None


def given_before(git: Git, index: DerivedIndex, cache: dict, view: Callable[[DesiredState], LedgerView], beneath: Reach,
                 lists: IgnoreLists, base: str, files: frozenset[str], touched: frozenset[str], branch: str | None,
                 first: bool, refreshed: bool, history: bool) -> dict[tuple[Any, ...], int]:
    """What the check of `base`, read by `beneath` (`base_reach`), gives, C4 to C6 at `files` alone (ADR-8.2): how far
    each finding is from what is expected (`Diagnostic.excess`), by its subject, and the finding each one hides, where the
    change leaves the Moves file as it was. It is judged with the ignore lists `lists` of the judged tree
    (`ignores_before`), and on its `branch`."""
    tree, own = beneath.configured[:2]
    asked = Asked(branch, ignores_before(lists, ignore_lists(git, own, tree, base))
                  if ignore.IGNORE_FILE in touched else lists)
    with leftout.of(tree):
        errors = run(git, index, base, False, cache, view, reach=beneath, only=files, first=first, refreshed=refreshed,
                     history=history, asked=asked).errors
    given = {error.subject: error.excess for error in errors}
    if moving.MOVES_FILE not in touched:
        given.update({(error.hides, error.location): 0 for error in errors if error.hides})
    return given


def with_outcomes(own: DesiredState, judging: DesiredState, more: Callable[[str], tuple[str, ...]]) -> DesiredState:
    """`own`, a base's state, with the three outcome lists of `judging`, the judged tree's, and the entries `more` adds
    to the list `name` of `citations` (ADR-8.2); so with the lists a declaration of its own carries."""
    def lists(state: DesiredState) -> dict[str, tuple[str, ...]]:
        return {"citation_exclude": (*state.citation_exclude, *more("exclude")),
                "citation_history": (*state.citation_history, *more("history")),
                "citation_debt": (*state.citation_debt, *more("debt"))}

    carried = own.carried and replace(own.carried, **lists(judging.carried or judging))
    return replace(own, **lists(judging), carried=carried)


def outcomes_before(own: DesiredState, judging: DesiredState, base: Tree, tree: Tree) -> DesiredState:
    """`with_outcomes`, adding each entry that judges the tree `base` with its own state `own` and that `tree`'s
    configuration takes out of its file: what the change stops accepting is new."""
    listed = {}
    for judged in (base, tree):
        try:
            listed[judged] = {REGISTRIES_FILE: toml.loads((judged.read(REGISTRIES_FILE) or b"").decode("utf-8"))}
        except (UnicodeDecodeError, toml.TOMLDecodeError):
            listed[judged] = {REGISTRIES_FILE: {}}

    def removed(name: str) -> tuple[str, ...]:
        was, now = ({entry for entry in _patterns(listed[judged], "citations", name) or [] if isinstance(entry, str)}
                    for judged in (base, tree))
        judges = {"exclude": own.citation_exclude, "history": own.citation_history, "debt": own.citation_debt}[name]
        return tuple(entry for entry in judges if entry in was and entry not in now)

    return with_outcomes(own, judging, removed)


def ignores_before(lists: IgnoreLists, own: IgnoreLists) -> IgnoreLists:
    """`own`, a base's ignore lists, its items that apply those of `lists`, the judged tree's, and each that judges the
    base and that the change takes out of its file, or whose count it lowers there, at the higher count (ADR-8.2)."""
    was, now = ({entry.finding: entry.count for entry in read.judged} for read in (own, lists))
    applies = dict(lists.applies)
    for finding, item in own.applies.items():
        if now.get(finding, 0) < was.get(finding, 0) and (
                finding not in applies or applies[finding].count < item.count):
            applies[finding] = item
    return replace(own, applies=applies)


def horizon_notices(git: Git, index: DerivedIndex, state: DesiredState,
                    viewing: Callable[[DesiredState], LedgerView]) -> list[dict[str, Any]]:
    """What the move of the horizon `state` carries frees (`horizon.freed`), as the wire carries it, the ledgers read
    by `viewing` only then; none without a move."""
    if state.horizon_move is None:
        return []
    view = viewing(state)
    old, new = state.horizon_move
    floors = horizon.floors_in_view(git, state, view.view).held
    return [item.to_json(new) for item in horizon.freed(git, index, state, view.heads, floors, old, new)]


DEBT_ARMS = ("E-CITE-", "E-LINK-")
"""The code prefixes of the findings debt takes (ADR-7.2): those of C4, the citations, and C5, the links."""
DEBT_EXCEPT = ("E-CITE-PROVISIONAL",)
"""The C4 codes debt never takes (ADR-7.2): a Provisional id stays refused in every file."""


def debt_identity(error: Diagnostic, tokens: dict[str, Any], path: str) -> tuple[str, str, str]:
    """A debt finding's identity (ADR-7.2), the ignore list's, read at `path`: its code, its path, and the Address,
    name or token as written for C4, the link's destination as written for C5; never its line."""
    token = tokens.get(error.location)
    written = token.address if token is not None and isinstance(getattr(token, "address", None), str) else error.found
    return error.code, path, written


def _debt_judgement(git: Git, index: DerivedIndex, cache: dict, view: Callable[[DesiredState], LedgerView],
                    reach: "Reach | None", tree: Tree, state: DesiredState, bump: Form | None, files: list[str],
                    fetched: bool, observed: bool, history: bool = True) -> Outcome:
    """The judgement of `files`, each judged whole in `tree` with `state` (`run`'s `only`): against the Ledger view and
    projection `reach` read, and whether its run's own fetch showed the ledgers were fetched (`Reach.observed`), so a
    Ledger it projects is projected here too; or, with no `reach`, those `view` reads for `state` on `tree`,
    `observed` the caller's own fetch."""
    inner = Reach(git, index, tree.label, cache, view, gate=False, opened=tree, first=True,
                  observed=reach.observed if reach is not None else observed)
    inner.__dict__.update(shallow=False, configured=(tree, state, [], True, bump))
    if reach is not None:
        inner.__dict__["projection"] = replace(reach.projection, judgements=None, table=None)
    return run(git, index, tree.label, False, cache, view, fetched=fetched, reach=inner, only=frozenset(files),
               history=history)


def _identities(judged: Outcome, files: list[str], renamed: dict[str, str]) -> dict[str, Counter]:
    """The identities (`debt_identity`) of `judged`'s debt findings located in `files`, by the path `renamed` maps
    each to, its own when absent."""
    out: dict[str, Counter] = {path: Counter() for path in files}
    for error in judged.debt or []:
        if error.path in out:
            out[error.path][debt_identity(error, judged.tokens, renamed.get(error.path, error.path))] += 1
    return out


def debt_growth(git: Git, index: DerivedIndex, cache: dict, view: Callable[[DesiredState], LedgerView],
                reach: "Reach", tree: Tree, state: DesiredState, bump: Form | None, debt: list[Diagnostic],
                tokens: dict[str, Any], fetched: bool, coordinate: dict[str, Any],
                history: bool) -> dict[str, Any] | None:
    """Debt that grows (ADR-8.2): with a base (`base_commit`), each debt file holding a debt finding `debt`,
    judged whole in the judged tree, as `run` judges every file a list names, and at the base, both with the state and
    Ledger view that judge the judged tree,
    a file moved whole read at its old path there; the findings it adds are the multiset difference of their
    identities (`debt_identity`), the judged tree's less the base's. `{"base", "files"}`, `files` one `{"path",
    "added", "before", "after"}` per file that adds one, in path order; None with no base. Read from the trees on
    every run, never stored. A judged tree that reads as its base adds none, judged with the same state and view, and
    the base is not judged again: a staged or working tree whose stamp, `coordinate`, counts no path differing from
    `HEAD`, a commit that changes no path of its first parent (`changed_paths`)."""
    base = base_commit(git, tree)
    if base is None:
        return None
    files = sorted({error.path for error in debt}, key=lambda path: path.encode("utf-8", "surrogateescape"))
    unchanged = coordinate.get("differ") == 0 if tree.kind in ("index", "worktree") \
        else not changed_paths(git, tree, base)
    if not files or unchanged:
        return {"base": base, "files": []}
    after: dict[str, Counter] = {path: Counter() for path in files}
    for error in debt:
        after[error.path][debt_identity(error, tokens, error.path)] += 1
    source = tree.read(REGISTRIES_FILE)
    try:
        documents = {REGISTRIES_FILE: toml.loads(source.decode("utf-8"))} if source is not None else {}
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        documents = {}
    moved = {new: old for old, new in moved_debt_files(git, tree, plain_config(git, base), documents)} \
        if documents else {}
    at_base = CommitTree(git, "base", base)
    olds = {path: moved.get(path, path) for path in files}
    present = at_base.read_many(sorted(set(olds.values())))
    held = [olds[path] for path in files if present[olds[path]] is not None]

    def listing(judging: DesiredState | None) -> DesiredState | None:
        return None if judging is None else replace(judging, citation_debt=tuple(held), carried=listing(judging.carried))

    with leftout.of(at_base):
        before = _identities(_debt_judgement(git, index, cache, view, reach, at_base, listing(state), bump, held,
                                             fetched, False, history), held,
                             {old: new for new, old in olds.items()}) if held else {}
    grown = []
    for path in files:
        was, now = before.get(olds[path], Counter()), after[path]
        added = sum((now - was).values())
        if added:
            grown.append({"path": path, "added": added, "before": sum(was.values()), "after": sum(now.values())})
    return {"base": base, "files": grown}


def debt_at(git: Git, index: DerivedIndex, cache: dict, view: Callable[[DesiredState], LedgerView], commit: str,
            paths: list[str], observed: bool) -> dict[str, int] | None:
    """The debt findings located in each of `paths` at `commit`, judged with `commit`'s own configuration and the
    Ledger view `view` reads (ADR-26.2.25.6), a Ledger absent from it projected where `check` projects it: `observed`,
    the caller's own fetch of the ledgers, which is then as `check`'s after its fetch both the observation
    (`Reach.observed`, ADR-8.2) and the fetch an id above the view is read against (`run`'s `fetched`): a commit's
    debt as its owner accepted it. None when `check --tree <commit>` would exit 2 there (ADR-26.2.25.6 as amended on
    2026-12-08): its configuration does not validate under this build, or its judgement stops at a refusal of exit 2,
    `E-CHECK-LEDGER` among them, or it reads a Ledger the view lost (`LedgerLost`); such a commit has no count, never
    0."""
    tree = CommitTree(git, commit, commit)
    contents, errors = _tree_config(git, tree)
    documents: dict[str, dict[str, Any]] = {}
    if not errors:
        documents, errors = validate_documents(contents, format_context(git))
    if errors or not documents:
        return None
    own = state_from(documents, commit, contents[REGISTRIES_FILE])
    try:
        state = reading(git, own, view(own).refs)
    except LedgerLost:
        return None
    with leftout.of(tree):
        judged = _debt_judgement(git, index, cache, view, None, tree, state, None, paths, observed, observed)
    if judged.findings_exit == EXIT_ENVIRONMENT:
        return None
    found = _identities(judged, paths, {})
    return {path: sum(found[path].values()) for path in paths}


def _debt_list(data: bytes | None) -> list[str] | None:
    """The `citations.debt` paths a configuration's bytes list; None when they are no TOML this build reads."""
    try:
        listed = toml.loads((data or b"").decode("utf-8")).get("citations", {}).get("debt", [])
    except (UnicodeDecodeError, toml.TOMLDecodeError, AttributeError):
        return None
    return [path for path in listed if isinstance(path, str)] if isinstance(listed, list) else []


def debt_adoptions(git: Git, commit: str) -> dict[str, tuple[str, str] | None]:
    """D_f (ADR-26.2.25.6, RUL-169.3), for each path `commit`'s configuration lists in `citations.debt`: the oldest
    first-parent commit of the default branch whose configuration lists it while its first parent's does not, with
    the path the file held there. An entry removed and listed again keeps its first D_f; an entry a commit rewrites
    from g to f, the debt file moved whole (`moved_debt_files`' rule: g gone, f's bytes g's at the first parent),
    keeps D_g. None when unknown: listed at a commit whose parents this clone's shallow boundary hides. Derived by one
    path-limited first-parent log of the configuration and one batch read of its versions; never stored."""
    shallow = identity.Shallow.read(git).commits
    logged = [line.split() for line in git.check("log", "--first-parent", "--reverse", "--format=%H %P", commit, "--",
                                                 REGISTRIES_FILE).text.splitlines() if line]
    read = git.read_paths([f"{entry[0]}:{REGISTRIES_FILE}" for entry in logged])
    origin: dict[str, tuple[str, str] | None] = {}
    first: dict[str, tuple[str, str] | None] = {}
    for entry in logged:
        at, parent = entry[0], entry[1] if len(entry) > 1 else None
        listed = _debt_list(read[f"{at}:{REGISTRIES_FILE}"])
        if listed is None:
            continue
        if at in shallow:
            origin = {path: first.setdefault(path, None) for path in listed}
            continue
        gone = [path for path in origin if path not in listed]
        added = [path for path in listed if path not in origin]
        moved: dict[str, str] = {}
        if gone and added and parent is not None:
            found = git.read_paths([*(f"{at}:{path}" for path in [*gone, *added]),
                                    *(f"{parent}:{path}" for path in gone)])
            for old in gone:
                was = found[f"{parent}:{old}"]
                new = next((path for path in added if path not in moved and was is not None
                            and found[f"{at}:{old}"] is None and found[f"{at}:{path}"] == was), None)
                if new is not None:
                    moved[new] = old
        now: dict[str, tuple[str, str] | None] = {}
        for path in listed:
            if path in origin:
                now[path] = origin[path]
            elif path in moved:
                now[path] = origin[moved[path]]
            else:
                now[path] = first.setdefault(path, (at, path))
        origin = now
    return origin


def debt_entries(tree: Tree) -> list[tuple[str, int, int]]:
    """The judged tree's own `citations.debt` (ADR-8.2): each path its configuration lists, with the line and column
    where it is written. Empty when the configuration lists none, or is no UTF-8 text; `run` reads none from a
    configuration C1 refuses, whose own defects are the findings."""
    source = tree.read(REGISTRIES_FILE)
    try:
        text = source.decode("utf-8") if source is not None else ""
    except UnicodeDecodeError:
        return []
    return detect.citation_strings(text, "debt") if "debt" in text else []


def _debt_at(line: int, column: int) -> str:
    """Where a string of `citations.debt` stands (`debt_entries`), as `E-DEBT-STALE` is located."""
    return f"{REGISTRIES_FILE}:{line}:{column}"


FIX = "tessr fix"
"""The action that writes a finding's one rewrite (ADR-26.2.5)."""


def as_debt(error: Diagnostic, tree: str) -> Diagnostic:
    """A debt finding's `next:`, in both its forms (`after_fetch`): one that ends on the action `tessr fix` with its
    path after it, as a shell word (ADR-26.2.25.7, RUL-184), since a bare `tessr fix` leaves every debt file; and the
    fetch route of the check of `tree` listing debt (`listing_debt`, ADR-26.2.24.7), since `check --fetched` alone
    lists no debt finding. Any other finding as it is."""
    def pathed(text: str) -> str:
        text = listing_debt(text, tree)
        return f"{text} {operand(error.path)}" if text == FIX or text.endswith((f" {FIX}", f":{FIX}")) else text

    if error.path is None:
        return error
    form = error.after_fetch
    return replace(error, next=pathed(error.next),
                   after_fetch=None if form is None else replace(form, built_next=pathed(form.built_next),
                                                                 next=pathed(form.next)))


DEBT_NEXT = 'remove {path} from citations.debt in ' + REGISTRIES_FILE
NO_DEBT_FOUND = "a file with no such finding"
"""What `E-DEBT-STALE` found for a listed file it holds with no finding counted as debt, neither list matching it
(ADR-8.2): a case `tessr setup detect` and `tessr setup declare` drop in their write."""
STALE_LISTED = " is listed in citations.debt"
"""What follows the path in `E-DEBT-STALE`'s message."""
DEBT_MOVED_NEXT = DEBT_NEXT + "; if the file moved, write its new path in place of the old one in the commit that moves it"
DEBT_RENAMED_NEXT = "{path} moved whole to {to}, which keeps its debt: tessr setup detect"
"""`E-DEBT-STALE`'s `next:` for a listed file the working tree holds unchanged at a new path (ADR-8.2, `moved_whole`):
`detect` writes the new path in place of the old one."""


def moved_whole(git: Git, listed: list[str]) -> dict[str, str]:
    """Each path of `listed` the working tree no longer holds whose blob at `HEAD` it holds, unchanged, at one new path
    `HEAD` does not hold, as `git mv` or `mv` leaves it, to that path (ADR-8.2, "A debt file moved whole keeps its
    debt"): the new paths read are the files `git add` would hold, hashed by `Git.hashed`. A blob found at two new
    paths is no move. Empty with no commit, or when no listed path is gone."""
    root = Path(git.worktree)
    gone = [path for path in listed if not clonefiles.exists(root / path)]
    head = head_commit(git) if gone else None
    if head is None:
        return {}
    at_head = git.check("ls-tree", "-r", "-z", head).stdout
    head_blobs: dict[str, str] = {}
    for record in at_head.split(b"\0"):
        if record:
            meta, _, path = record.partition(b"\t")
            head_blobs[path.decode("utf-8", "surrogateescape")] = meta.split()[2].decode("ascii")
    listed_now = git.check("ls-files", "-z", "--cached", "--others", "--exclude-standard").stdout
    new = [path for path in (record.decode("utf-8", "surrogateescape") for record in listed_now.split(b"\0") if record)
           if path not in head_blobs and clonefiles.is_file(root / path)]
    if not new:
        return {}
    by_blob: dict[str, list[str]] = {}
    for path, blob in git.hashed(new, lambda path: clonefiles.content(root / path)).items():
        by_blob.setdefault(blob, []).append(path)
    return {path: by_blob[head_blobs[path]][0] for path in gone
            if path in head_blobs and len(by_blob.get(head_blobs[path], [])) == 1}


def stale_debt(state: DesiredState, tree: Tree, listed: list[tuple[str, int, int]], judged: list[Diagnostic],
               changed: set[str] | None, skipped: set[str]) -> list[Diagnostic]:
    """`E-DEBT-STALE` (ADR-8.2): each entry of the judged tree's own `citations.debt`, `listed`, naming a file that holds
    no finding debt takes (`debt_code`) among `judged`, the findings the run counts as debt and those of its verdict,
    located at the entry's string. A finding of the verdict keeps an entry: it is one the entry does not count yet,
    since the lists that judge the tree are the Default branch's until the entry lands on its own (the outcome-only
    change), and the commit is refused for that finding, never for the entry. Under `--changed`, `changed`, only when
    the change set holds the configuration or the file the entry names: either change can make the entry stale, and
    the run then judges all of that file's findings. No entry is stale whose file is among `skipped`, those that hold a
    Citation the merge hook gives no verdict, and those with a NUL byte, whose findings nobody read. The reason is the
    first that holds of: the entry names a folder (`folder_debt_next`), the file is gone, `citations.exclude` or
    `citations.history` matches it, it holds no such finding. A file gone that the working tree holds unchanged at a new path (`moved_whole`) names `tessr setup
    detect`, which carries the entry there. For a file that stands, the removal is a rewrite the engine has proven,
    and it only tightens (ADR-8.2, AC-392): its `next:` is `tessr fix`, and the finding holds the entry's string as
    its one rewrite, which `tessr fix` applies by deleting the entry from the list (`detect.drop_citation_entries`)."""
    holding = {error.path for error in judged if error.path is not None and debt_code(error)}
    present = tree.read_many([path for path, _, _ in listed if path not in holding])
    absent = [path for path in present if present[path] is None]
    folders = {prefix: files for prefix, files in tree.list_under(absent).items() if files}
    renamed = moved_whole(tree.git, [path for path in absent if path not in folders])
    out = []
    for path, line, column in listed:
        if path in holding or path in skipped \
                or changed is not None and REGISTRIES_FILE not in changed and path not in changed:
            continue
        if path in folders:
            found, next_action = "a folder", folder_debt_next(path, folders[path], holding, listed)
        elif present[path] is None and path in renamed:
            found, next_action = "no such file", DEBT_RENAMED_NEXT.replace("{to}", in_next(renamed[path], "a new name"))
        elif present[path] is None:
            found, next_action = "no such file", DEBT_MOVED_NEXT
        else:
            found = ("a file citations.exclude matches" if state.citation_excluded(path)
                     else "a file citations.history matches" if state.in_history(path) else NO_DEBT_FOUND)
            written = detect.toml_string(path)
            out.append(Diagnostic("E-DEBT-STALE", _debt_at(line, column),
                                  f"{path}{STALE_LISTED} and holds no finding counted as debt", "a file that holds debt",
                                  found, FIX, path=REGISTRIES_FILE,
                                  rewrites=(Rewrite(REGISTRIES_FILE, line, column - 1, column - 1 + len(written),
                                                    written, ""),)))
            continue
        out.append(Diagnostic("E-DEBT-STALE", _debt_at(line, column),
                              f"{path}{STALE_LISTED} and holds no finding counted as debt",
                              "a file that holds debt", found, next_action.replace("{path}", file_in_next(
                                  path, quotes=not next_action.startswith("{path}")), 1), path=REGISTRIES_FILE))
    return out


DEBT_FOLDER_NEXT = ('replace {path} in citations.debt in ' + REGISTRIES_FILE
                    + " with the path of each of its files that holds a finding: {files}")
"""`E-DEBT-STALE`'s `next:` for an entry naming a folder (ADR-8.2, RUL-169.1): the folder's files that hold a finding
debt takes and no entry lists yet, each as a TOML string, the list's own form."""


def folder_debt_next(folder: str, files: dict[str, str | None], holding: set[str],
                     listed: list[tuple[str, int, int]]) -> str:
    """`E-DEBT-STALE`'s `next:` for an entry naming `folder`, whose regular files are `files` (ADR-8.2): debt is held
    per file (RUL-169.1), so the entry is replaced by the paths of its files in `holding` that `listed` does not name
    yet, in byte order; with none, the entry is removed (`DEBT_NEXT`)."""
    named = {path for path, _, _ in listed}
    owed = sorted((path for path in files if path in holding and path not in named),
                  key=lambda path: path.encode("utf-8", "surrogateescape"))
    if not owed:
        return DEBT_NEXT
    files_said = ", ".join(detect.toml_string(path) for path in owed) if all(in_next(path, "") for path in owed) else \
        "those whose findings tessr check --debt lists"
    return DEBT_FOLDER_NEXT.replace("{files}", files_said)


def _declared_prefixes(state: DesiredState, bump: Form | None) -> tuple[list[Registry], list[str]]:
    """The registries the judged declaration adds (ADR-8.2) and their prefixes, the Global registry's when it adds
    `[global]`; none outside a declaration."""
    if not isinstance(bump, Declaration) or state.carried is None:
        return [], []
    added = [state.registries[key] for key in bump.declares if key in state.registries]
    prefixes = [registry.prefix for registry in added]
    if state.names is not None and state.names.key in bump.declares:
        prefixes.append(state.names.prefix)
    return added, prefixes


def _of_prefixes(address: Any, prefixes: list[str]) -> bool:
    return isinstance(address, str) and any(address.startswith(prefix + "-") for prefix in prefixes)


def declared_finding(state: DesiredState, bump: Form | None, tokens: dict[str, Any]) -> Callable[[Diagnostic], bool]:
    """Whether a finding is of a Registry the judged declaration adds (ADR-8.2), whose outcomes the declaration carries:
    a C4 finding whose Citation, name or lookalike (`tokens`, by location) is of that Registry's prefix, the Global
    registry's when it adds `[global]`, or a C5 finding located in its storage. None is, outside a declaration."""
    added, prefixes = _declared_prefixes(state, bump)
    return findings_of(added, prefixes, tokens)


def registries_findings(state: DesiredState, keys: Iterable[str], tokens: dict[str, Any]
                        ) -> Callable[[Diagnostic], bool]:
    """Whether a finding is of one of the registries `keys` that `state` declares (ADR-8.2's attribution), as
    `declared_finding` reads it: `tessr setup declare`'s, which asks about the findings of the Registry it declares
    alone (ADR-26.2.25.2)."""
    added = [state.registries[key] for key in keys if key in state.registries]
    prefixes = [registry.prefix for registry in added]
    if state.names is not None and state.names.key in keys:
        prefixes.append(state.names.prefix)
    return findings_of(added, prefixes, tokens)


def findings_of(added: list[Registry], prefixes: list[str], tokens: dict[str, Any]) -> Callable[[Diagnostic], bool]:
    """Whether a finding is a C4 finding whose Citation, name or lookalike (`tokens`, by location) is of one of
    `prefixes`, or a C5 finding located in the storage of one of `added`."""
    if not prefixes:
        return lambda error: False

    def of(error: Diagnostic) -> bool:
        if error.path is None:
            return False
        if error.code.startswith("E-LINK-"):
            return any(registry.holds(error.path) for registry in added)
        return error.code.startswith("E-CITE-") and _of_prefixes(getattr(tokens.get(error.location), "address", None),
                                                                 prefixes)
    return of


def carried_lists(state: DesiredState, bump: Form | None
                  ) -> tuple[Callable[[str, Any], bool], Callable[[str, Any], bool]]:
    """What a declaration's own `citations.exclude` and `citations.history` take (ADR-8.2, a declaration carries its
    own outcomes): two tests of a path and an Address, None for a finding already known to be the declaration's, each
    true where the Address is of a declared prefix and the judged tree's own list matches the path while the Desired
    state's does not. Outside a declaration neither ever holds."""
    _, prefixes = _declared_prefixes(state, bump)
    if not prefixes:
        return (lambda path, address: False), (lambda path, address: False)
    own = state.carried

    def ours(address: Any) -> bool:
        return address is None or _of_prefixes(address, prefixes)

    def out(path: str, address: Any) -> bool:
        return ours(address) and own.citation_excluded(path) and not state.citation_excluded(path)

    def history(path: str, address: Any) -> bool:
        return ours(address) and own.in_history(path) and not state.in_history(path) and not out(path, address)
    return out, history


def debt_code(error: Diagnostic) -> bool:
    """Whether debt takes `error`'s code (ADR-7.2): a finding of C4 or C5, `DEBT_EXCEPT` aside. An Entry's findings
    (C2, C3) and a shape's (C6) stay findings in a debt file."""
    return error.code.startswith(DEBT_ARMS) and error.code not in DEBT_EXCEPT


def counted_as_debt(state: DesiredState, error: Diagnostic) -> bool:
    """Whether `error` is counted as debt (ADR-7.2, ADR-8.2): a finding debt takes (`debt_code`) located in a file
    `state` holds as debt."""
    return error.path is not None and debt_code(error) and state.in_debt(error.path)


def landing_drafting(git: Git, state: DesiredState, tree: Tree, branch: str | None,
                     ungranted: Callable[[], int]) -> list[Diagnostic]:
    """`E-MOVES-DRAFTING` (ADR-34.2.9): the line `drafting` of the judged tree's Moves file, in a tree that lands: a
    commit tree, the Default branch's included, and a staged or working tree whose checkout is the Default branch or a
    detached `HEAD` (`branch` None); in the working tree an unfinished finding (`UNFINISHED_CODES`). A tree on another
    branch drafts, and holds no finding there; where it does not hold the line and `HEAD`'s tree does, it is the commit
    that ends the mode (ADR-34.2.11.3), refused at `.tessera/moves` while it holds a draft a validation would still
    grant (`ungranted`), its `next:` the start that writes the line back."""
    if branch is not None and tree.kind in ("worktree", "index"):
        if moving.read(tree, state.as_declared).drafting or moving.head_line(git) is None:
            return []
        count = ungranted()
        if not count:
            return []
        drafts = quantity(count, "draft", "drafts")
        return [Diagnostic("E-MOVES-DRAFTING", moving.MOVES_FILE,
                           f'this commit deletes the line "drafting" while its tree holds {drafts} no validation '
                           "granted", 'the line "drafting", or no draft left to grant', f"no line and {drafts}",
                           "tessr draft start", path=moving.MOVES_FILE)]
    at = moving.read(tree, state.as_declared).drafting_at
    if at is None:
        return []
    return [Diagnostic("E-MOVES-DRAFTING", moving.located(at), 'the line "drafting" stands in a tree that lands, and a '
                       "drafting branch leaves the mode by its validation before it lands",
                       'no line "drafting" in a tree that lands', f'the line "drafting" at {moving.MOVES_FILE}:{at}',
                       moving.REVIEW_NEXT, path=moving.MOVES_FILE)]


def ending_next(state: DesiredState) -> str:
    """The `next:` of the commit that ends drafting (ADR-34.2.11.3): its landing on the Default branch."""
    return land("that commit", state.remote, state.default_branch)


def allowed_unfinished(error: Diagnostic, drafted: Callable[[], Drafts]) -> bool:
    """Whether the working tree allows `error`, a finding judged as the staged tree judges it (ADR-8.2): a code of
    `UNFINISHED_CODES`, a Provisional id among them only where a draft of the tree states it; a Provisional id
    no draft states is refused in the working tree too."""
    return error.code in UNFINISHED_CODES and (error.code != "E-CITE-PROVISIONAL" or error.found in drafted().stated)


def only_list_differs(git: Git, tree: Tree, state: DesiredState) -> bool:
    """Whether `tree` differs from the default branch's commit only at `.tessera/ignore.toml` (the list-only
    change): `only_file_differs`."""
    return only_file_differs(git, tree, state, ignore.IGNORE_FILE)


def only_file_differs(git: Git, tree: Tree, state: DesiredState, only: str) -> bool:
    """Whether `tree` lists the same paths as the default branch's commit (`state.coordinate`), each with the same blob
    and mode, the file `only` aside, and its `only` differs from the commit's (the list-only change; ADR-8.2,
    the outcome-only change): a tree equal to the commit is none. The paths compared are those the
    judgement reads, the ones the stamp counts: of the working tree's untracked files and editor buffers,
    those `untracked_read` names, so an untracked file nothing reads changes neither the stamp nor the list."""
    commit = state.coordinate
    spec = f"{commit}:{only}"
    if tree.read(only) == git.read_paths([spec])[spec]:
        return False
    if tree.kind == "commit":
        out = git.check("diff-tree", "-r", "--name-only", "--no-renames", "-z", commit, tree.commit).stdout
    elif tree.kind == "index":
        out = git.check("diff-index", "--cached", "--name-only", "--no-renames", "-z", commit).stdout
    else:
        out = git.check("diff-index", "--name-only", "--no-renames", "-z", commit).stdout
    paths = {raw.decode("utf-8", "surrogateescape") for raw in out.split(b"\0") if raw}
    unread: set[str] = set()
    if tree.kind == "worktree":
        others = {raw.decode("utf-8", "surrogateescape") for raw in
                  git.check("ls-files", "-z", "--others", "--exclude-standard").stdout.split(b"\0") if raw}
        read = untracked_read(state, others)
        unread = others - read
        paths = _differing_files(git, commit, (paths | read) - {only})
    overlay = sorted((path for path in (tree.overlay if tree.kind == "worktree" else {}) if path not in unread),
                     key=lambda path: path.encode("utf-8", "surrogateescape"))
    if overlay:
        committed: dict[str, str] = {}
        for record in git.check("ls-tree", "-z", "--full-tree", commit, "--", *overlay).stdout.split(b"\0"):
            if record:
                meta, _, path = record.partition(b"\t")
                committed[path.decode("utf-8", "surrogateescape")] = meta.decode("ascii").split()[2]
        buffers = tree.blobs(overlay)
        paths |= {path for path in overlay if buffers[path] != committed.get(path)}
    return paths <= {only}


def _differing_files(git: Git, commit: str, paths: set[str]) -> set[str]:
    """The working-tree paths among `paths` (those `diff-index` names, whose stat may merely be stale) whose bytes or
    mode (unless `core.fileMode` is false, as git itself reads it) differ from `commit`'s, read without refreshing the
    index: a validator never writes."""
    if not paths:
        return set()
    listed = sorted(paths, key=lambda path: path.encode("utf-8", "surrogateescape"))
    committed: dict[str, tuple[str, str]] = {}
    for record in git.check("ls-tree", "-r", "-z", "--full-tree", commit).stdout.split(b"\0"):
        if record:
            meta, _, name = record.partition(b"\t")
            if (path := name.decode("utf-8", "surrogateescape")) in paths:
                mode, _, blob = meta.decode("ascii").split()
                committed[path] = (mode, blob)
    regular = [path for path in listed if path in committed and clonefiles.regular(git.worktree / path)]
    hashed = git.hashed(regular, lambda path: clonefiles.content(git.worktree / path)) if regular else {}
    modes = git.run("config", "--bool", "core.fileMode").stdout.strip() != b"false"
    differ = set()
    for path in listed:
        if path not in hashed:
            differ.add(path)
            continue
        mode = "100755" if clonefiles.runs(git.worktree / path) else "100644"
        if hashed[path] != committed[path][1] or (modes and mode != committed[path][0]):
            differ.add(path)
    return differ


def _sorted(errors: list[Diagnostic]) -> list[Diagnostic]:
    """`errors` without repeats, each kept at its first place, in `identity.sort_key` order. A finding is compared
    only with the kept findings of its own code, location and message, so the pass is linear in the findings: a
    `Diagnostic` holds dicts (`suggestions`) and does not hash, and equality stays the dataclass's own."""
    unique: list[Diagnostic] = []
    kept: dict[tuple[str, str, str], list[Diagnostic]] = {}
    for error in errors:
        same = kept.setdefault((error.code, error.location, error.message), [])
        if error not in same:
            same.append(error)
            unique.append(error)
    return sorted(unique, key=identity.sort_key)

