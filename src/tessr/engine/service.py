"""The engine's operations. Every side effect lives here; clients only call the API."""

from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import os
import posixpath
import random
import re
import stat
import sys
import threading
import time
import traceback
from collections import Counter
from concurrent.futures import Future
from contextlib import ExitStack, contextmanager, nullcontext
from contextvars import ContextVar
from functools import cache, partial, wraps
from dataclasses import dataclass, field, replace
from itertools import islice
from datetime import date
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Collection, Iterable, Iterator, Mapping, NamedTuple, Sequence, TypeVar

from .. import product_version, quantity
from ..citations import check as checking, identity, released, scanpool
from ..citations import brief as briefing, hints, navigation, rollout, suggestions as suggesting
from ..citations import find as finder, knowledge, links as linking, parts as finder_parts
from ..citations.citations import (Citation, CitationTable, ForeignCitation, NameCitation, Parsed, byte_offset, citation_table,
                                   evidence_of, markdown_links, other_width, read_parse, rewrite, rewrite_spans, scan_bytes,
                                   token_pattern, untracked_citations)
from ..citations import horizon as horizons
from ..citations import resolution, scopes as foreign_scopes
from ..citations.again import WrittenAgain
from ..citations.rewritten import NOTHING, Rewriting, Told, changed_files, in_number, told_by_hand
from ..citations.resolution import ABOVE_VIEW_PLAN_NEXT, above_view, relaxed_reading, resolve as resolve_address
from ..config import declare as declaring
from ..documents import address as grammar
from ..config import debt as owed, wildmatch
from ..config import detect
from ..config.config import (CANDIDATES_ALL, CANDIDATES_NAMED, CANDIDATES_NUMBERED, DURABLE, NEVER_ENTRIES, REGISTRIES_FILE, RESERVED_FOLDERS, ROOT, STRICT, REWRITTEN_LISTS, DefaultUnlocated, DesiredAbsent, DesiredElsewhere, DesiredRefused,
                             DesiredState,
                             GlobalRegistry, Registry, SCHEMA_VERSION, bump_in_flight, coordinate_state, fetch_coordinate,
                             checked_out, checked_remote, fetch_and_record_next, SET_UP, bringing, declared_line, drafted_line, head_pointers, head_ref, recorded_head, source_ref,
                             hook_reading, remote_empty, unfetched_refusal,
                             worktree_pointers,
                             load_desired, locate_coordinate, declared_registries, format_context, make_registry, parse_toml, state_from, storage_defects,
                             read_worktree_files, validate_documents, validate_worktree)
from ..config.template import (COMPONENT_MAX_BYTES, NOT_NUMBERED, NUMBERED, REFUSED, Folded, name_title,
                               oversized_component, unportable)
from ..documents import rows as rowform
from ..documents.address import parse as parse_address, provisional_prefix
from ..documents.anchors import heading_anchors
from ..documents.destinations import redirect
from ..documents.markdown import parse as parse_markdown, split_lines
from ..documents.forms import SAME, DocumentForm, node_table, outline, root_title, supported_pair
from ..documents.shapes import GRANTED, HEADINGS_OPEN, FieldLine, fields_of, skeleton
from ..foundation.continuation import continued
from ..foundation.environment import Pauses, Unnamed, author_date, caller, carried
from ..foundation.errors import (CATALOG, COMMAND_SUGGESTION, EXIT_OK, NOWHERE, Blank, Diagnostic, TesseraError,
                                 branch_in_next, cause_of, declaration, fail, file_in_next, file_operand,
                                 flagged, from_folder, in_next, is_utf8, key_in_next, listed_in_next, literal,
                                 name_in_next, operand, pattern_in_next, place_in_next, quoted, renaming, sent, visible)
from ..foundation.errors import adoption as adopting, command as suggested
from ..foundation import clonefiles, cloneowner, denied, gitio, hooksfolder, leftout, objectview, ownfiles, toml, wire
from ..foundation import landing as landings
from ..foundation.gitio import Git, Memo, failed
from ..foundation.numbers import number_of
from ..foundation.opened import Misplaced, beyond, is_root, make_folder, refuse_misplaced, repair, spot
from ..foundation.runtime import Answer, Runtime, Unwritten, no_room, said, temporary_name, write_atomic
from ..foundation.slug import DEFAULT_POLICY, casefold
from ..foundation.spelling import distance
from ..foundation.wire import (AGENTS_NEXT, BRIEF_LISTS, FETCH_NEXT, NEIGHBOUR_LISTS, UNANSWERED, agents_ask_refusal, answered_yes,
                               canonical_json, yes_no,
                               init_ask_refusal)
from ..citations import naming
from . import bounds as bounding
from . import limits
from ..foundation.wire import coordinate_text, ledger_digest, marked
from ..registries.converge import NO_WORD
from ..registries.deciding import OUT, READ, Files, following
from ..registries.granting import Given, LandedAbove, LandedNumbers, Removal, Taken
from ..registries import (adoption, converge, drafted, drafts, fetchlines, ledger, moves as movesfile,
                          mapped, names as naming_rows)
from ..registries.held_head import Held, Known, Said, Stepped, passed_over
from ..registries.granted import committer_day, committer_instant
from ..registries.allocator import (DRAFTS, MARK_AGAIN, MARK_NEXT, Allocator, ConvergenceRefusal, Fetched, First, Gone, Granted, LedgerLost,
                                    Minted, NotReadBack, Pace, Seen, Trusted, Wanting, in_key_order, mint_taken, nobody_told)
from ..registries.kept_places import entry_title, holds
from ..registries.returning import ASKS as CONVERGE, ASKS_DRAFTING as STOP_PLAN, Absent, asking_command
from ..registries.changed_names import changed_names
from ..registries.entries import (BOUND, FOLLOWED, OTHER_KIND, RELINKED, SHALLOW, UNBOUND, EntryState, Judgement,
                                  declared_place, final_removals, judge, judge_all, keys_seen, old_lines, relink_path, removing_commit, shallow_error,
                                  recorded_removals, stated_numbers, worktree_names)
from ..registries.history import first_parent_of
from ..registries.index import IN_FLIGHT, DerivedIndex, nodes_key
from ..registries.kept_places import given_titles
from ..foundation.settings import DEFAULT_RETRY_SECONDS, RECORD_CACHE_BYTES, mint_retry_seconds
from ..registries.trees import (DEFAULT, MODIFIED, STAGED, WORKTREE, CommitTree, IndexTree, Tree, WorktreeTree,
                                head_commit, history_cut, open_tree)
from .connections import capacity

if TYPE_CHECKING:
    # The migrations, the recovery verbs and `setup agents` are imported by the methods that run them, so an engine
    # start does not load them; these names serve the annotations alone.
    from ..migrations import move as moving
    from ..recovery import purge as purging
    from ..recovery import reset as resetting

T = TypeVar("T")

PRESETS = ("decisions", "planning", "full")
"""The presets `init --preset` takes, each the `[registries.<key>]` tables of `config/presets/<name>/registries.toml`."""
DRAFT_BRANCH_LINE = 'default_branch = "__BRANCH__"\n'
"""The `project.default_branch` line of `config/draft.toml`, the draft's head, which `init` writes in Local mode only
(ADR-1.2): in remote mode the default branch is the remote's HEAD as the clone records it."""
LAZY_FETCH_SECONDS = 5.0
"""The deadline of a lazy fetch (ADR-26.2.8): fixed, with no setting, until a measured case needs another; a slow
remote gets the answer of a run that never tried, and `tessr system fetch` fetches with no deadline."""
LAZY_FETCH_PAUSE_SECONDS = 60.0
"""How long the engine attempts no lazy fetch after one that failed or passed its deadline (ADR-26.2.8): fixed, with no
setting; `tessr sync` and `tessr system fetch` fetch all the same, and one that succeeds ends the pause."""
SESSION_FETCH_SECONDS = 5.0
"""The deadline of the session's fetch (ADR-22.2.5), counted from its queuing, as the lazy fetch's (ADR-26.2.8)."""
Refresh = Callable[[], "Fetched | None"]
"""A lazy fetch of the ledgers, run on the engine's serial queue (ADR-26.2.8): True when they were fetched. The engine
gives one to `check`, `brief` and `resolve` asked by the CLI door alone; every other door's request gets None."""
BIND_FIRST = "bind each first, as its own finding says: tessr check --tree worktree"
"""The `next:` of a move or a migration refused while an entry is unbound or a candidate unregistered."""
AGAIN = "then run it again: "
MIGRATE_DIRTY = ("commit those changes in a commit that leaves out .tessera/registries.toml, " + AGAIN +
                 "tessr registry migrate {key}")
"""The `next:` of `E-REWRITE-DIRTY` for `registry migrate` (ADR-26.2.9, AC-49): the document's own changes committed
first, judged by the form the default branch declares, then the migration, which labels every heading."""
MOVE_DIRTY = "commit those changes, " + AGAIN
MOVE_IN_FLIGHT = "commit the move in flight, " + AGAIN
"""What the `next:` of `E-REWRITE-DIRTY` for `registry move` and `setup clear` holds before the command as typed
(ADR-26.2.9), the second over an earlier move that no commit holds."""
AGENTS_COMMIT = "Set up Tessera for agents"
"""The message of the commit `setup agents`'s `next` names (ADR-26.2.12)."""
SYNC_COMMIT = "Record what tessr sync wrote"
"""The message of the commit a sync's `next` names when it wrote files (`_synced_next`)."""
VALIDATE_COMMIT = "Validate the draft"
"""The message of the commit the validation's `next` names (`tessr draft stop`, ADR-34.2.9)."""
VALIDATE_WHY = "until this commit, the branch still drafts and cannot land"
"""Why the validation's commit is due (ADR-34.2.11.3), the clause its `next:` gives after the commit: the line
`drafting` is deleted in the working tree alone, and the hook and CI refuse a tree that lands it."""
STOP = "tessr draft stop"
SYNC_AGAIN = "fix the cause, then sync again: tessr sync"
STOP_AGAIN = "fix the cause, then validate again: tessr draft stop --plan"
"""The `next:` of a sync, and of a validation, stopped by a file or a mark it could not write once it had granted."""
START_COMMIT = "Draft every act"
"""The message of the commit `tessr draft start` names (ADR-34.2.11.7)."""


HOOKS = tuple(wire.HOOK_CHECKS)
"""The hooks `tessr setup hooks` writes, in the order it reads, writes and prints them (ADR-26.2.18): git runs the
second before a merge it completes on its own, which runs no `pre-commit` hook, the third after it, and the last once a
rebase or an amend is made."""
HOOK_MARK = "# Tessera {hook} hook"
"""What recognises a hook this or an earlier build wrote at the path of `{hook}`, after `#!/bin/sh` (ADR-26.2.11): its
second line beginning so; the rest of that line is a note for a reader, never matched, and names no command. No
hook's marker begins with another's."""
GLOBAL_DEFAULTS = ("lexicon", "TERM", "Lexicon")
"""The key, the prefix and the title `tessr setup declare <file> --global` gives the global registry when no option
names them (ADR-32.2.12)."""
DECLARING_COLUMNS = ("Name", "Term")
"""The header cells, in order, that name a declaring table's rows when `--column` names none (ADR-32.2.12)."""
ALIASES_COLUMN = "Aliases"
"""The header cell that holds a declaring row's aliases, when its table holds one."""
NEW_DECLARING_TABLE = b"| Name | Aliases | Meaning |\n|---|---|---|\n"
"""The declaring file `tessr setup declare <file> --global` creates when it does not exist."""
SHELL_KINDS = frozenset({"entry", "address", "term", "name", "pair"})
"""The completion kinds of ADR-31.2.5 whose candidates a graph gives (`navigation.shell_candidates`); `registry` and
`tree` read the configuration and the refs."""
NAMED_TREES = (("default", "the default branch's tip"), ("worktree", "the working tree"),
               ("staged", "the index: what a commit holds"))
"""The trees every `--tree` names, with their descriptions, first among `tree`'s candidates (ADR-31.2.5)."""
MARKS_LOST = "a head this clone saw after its last fetch is no longer protected"
"""What `tessr system fetch --rebuild-marks` says it lost (ADR-34.2.7)."""
GLOBAL_DECLARE_NEXT = "declare one: tessr setup declare docs/lexicon.md --global"
"""The `next` of every refusal that needs a global registry the project lacks (ADR-32.2.12)."""
INIT_TAIL = "tessr init"
"""The command a declaration's `next` names last, in a clause of its own after the adoption's plan, `; then, once
adopted: tessr init` (ADR-26.2.24.7's rule 1), while the default branch holds no configuration, or the clone has no
`pre-commit` hook Tessera wrote or recognises as running the gate (ADR-26.2.21): `init` then validates and converges
what landed, installs the hooks if they are missing and names `tessr setup agents`."""
def hook_script(hook: str, version: str) -> str:
    """The script `tessr setup hooks` writes at `hook` (ADR-26.2.11, ADR-26.2.18): its `#!` line, its marker with the
    build's `version`, the guard for that hook's name and the current install line (`wire.hook_guard`) and its own
    gate line, `exec tessr system <hook>`, with `"$1"` after it for `post-rewrite`."""
    return (f"#!/bin/sh\n{HOOK_MARK.format(hook=hook)} (tessr {version}); edits are replaced.\n"
            f"{wire.hook_guard(hook, wire.INSTALL_LINE)}\n"
            f"{wire.hook_exec(hook)}\n")


def _toml_at(table: dict[str, Any], path: tuple[str, ...]) -> Any:
    """The value at `path` in a parsed TOML `table`, None where a key on the way is absent."""
    for name in path:
        table = table.get(name) if isinstance(table, dict) else None
    return table


@dataclass(frozen=True)
class _Gate:
    """How a hook Tessera did not write runs the gate (ADR-26.2.18, `_gate`): `recognised`, its first command carries
    the gate's verdict to the hook's exit; else `line`, the 1-based number of its first line that runs a hook's command
    otherwise, and `runs`, that command, `tessr system <hook>`; `stops`, that this line is its first command and ends
    the hook at a finding, before the commands below it; `crlf`, a file git cannot run as written."""

    recognised: bool = False
    stops: bool = False
    line: int | None = None
    runs: str | None = None
    crlf: bool = False


HOOK_SHELLS = ("sh", "bash", "zsh")
HOOK_SET_LINES = frozenset({"set -e", "set -u", "set -eu", "set -ue", "set -o errexit", "set -o nounset"})
"""The `set` lines that may stand between a recognised hook's `#!` line and its gate line (ADR-26.2.18): each only
makes the shell stricter, and none can skip the gate line or change its verdict; the list is closed."""
"""The shells a recognised hook's `#!` line names (ADR-26.2.18): their first command is reached."""


def _words(line: str) -> list[str]:
    """A hook line's words, ending at the first word that begins with `#`, as the shell reads a comment."""
    words = []
    for word in line.split():
        if word.startswith("#"):
            break
        words.append(word)
    return words


def _shell_line(line: str) -> bool:
    """Whether a hook's first line is a `#!` line naming `sh`, `bash` or `zsh` and nothing after it: a path whose last
    component is that name, or `/usr/bin/env` followed by that name."""
    if not line.startswith("#!"):
        return False
    words = line[2:].split()
    if len(words) == 1:
        return words[0].rsplit("/", 1)[-1] in HOOK_SHELLS
    return len(words) == 2 and words[0] == "/usr/bin/env" and words[1] in HOOK_SHELLS


def _gate(script: bytes, hook: str) -> _Gate:
    """How a hook Tessera did not write runs the gate (ADR-26.2.18), read in order from its first byte. Recognised only
    when it holds no carriage return byte, its first line is a `#!` line naming a shell (`_shell_line`), every line
    after it up to the first command is blank, a comment, one of `HOOK_SET_LINES` or a guard Tessera wrote for
    `hook`'s name, of any install line a build wrote (`wire.hook_guards`), byte for byte, its indentation aside, and
    that first command's words, a trailing comment aside, are one of `hook`'s own gate lines (`wire.hook_gate_lines`),
    the word git gives the hook written `$1` or `"$1"`. In a hook git runs once the work is made (`wire.MADE_FIRST`), a
    line that ends the hook at a finding is recognised only where no command follows it, and `stops` it else.
    Else, a carriage return makes it `crlf`; otherwise the first line, a comment aside, whose words, an `exec` before
    them aside, begin `tessr system <hook>`, or for `pre-merge-commit` `tessr system pre-commit`, the gate an earlier
    build and hook managers ran there, is the line whose verdict is lost; with none, nothing is said of it. Only the
    file git runs is read, never a hook manager's own configuration."""
    if b"\r" in script:
        return _Gate(crlf=True)
    lines = script.decode("utf-8", "replace").split("\n")
    shell = _shell_line(lines[0])
    guards = wire.hook_guards(hook)
    first = True
    gate_lines = wire.hook_gate_lines(hook)
    runs = [wire.hook_command(named).split() for named in (hook, *(HOOKS[:1] if hook == HOOKS[1] else ()))]
    for number, line in enumerate(lines[1:], start=2):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        words = _words(line)
        if " ".join(words) in HOOK_SET_LINES or stripped in guards:
            continue
        written = " ".join("$1" if word == '"$1"' else word for word in words)
        if first and shell and written in gate_lines:
            if hook in wire.MADE_FIRST and written == wire.hook_stop_line(hook) and any(map(_words, lines[number:])):
                return _Gate(line=number, runs=wire.hook_command(hook), stops=True)
            return _Gate(recognised=True)
        first = False
        run = words[1:] if words[:1] == ["exec"] else words
        found = next((gate for gate in runs if run[:len(gate)] == gate), None)
        if found is not None:
            return _Gate(line=number, runs=" ".join(found))
    return _Gate()


def _counting(counted: checking.Counted | None, answer: dict[str, Any], asked: bool = False,
              under: str = "missing") -> dict[str, Any]:
    """A read's `answer`, which says of each name's number it holds that the rows were counted for want of the Global
    registry's Ledger (`checking.Counted.told`); as it is where the clone holds that Ledger."""
    return answer if counted is None else counted.told(answer, asked, under)


def _told(answer: dict[str, Any], told: Told | None) -> dict[str, Any]:
    """`answer`, its stamp naming the old tips the request told (ADR-8.2)."""
    return answer if told is None else {**answer, "coordinate": {**answer["coordinate"], "was": list(told.tips)}}


def _hook_marker(hook: str) -> bytes:
    """The bytes a hook Tessera wrote at the path of `hook` begins with (ADR-26.2.11)."""
    return f"#!/bin/sh\n{HOOK_MARK.format(hook=hook)}".encode("utf-8")
MIXED_CHANGES = ("E-CHECK-DECLARE", "E-CHECK-RELOCATE", "E-CHECK-FORM", "E-CHECK-BUMP")
"""The refusals of a configuration change that `check` judges mixed, which `detect` never writes (ADR-26.2.21)."""
FINDING_LISTS = ("errors", "ignored", "unfinished", "debt")
"""The lists of findings a judgement's answer holds, which `tessr fix`'s answer drops (ADR-26.2.5, AC-368): it prints
the plan, and `tessr check` lists the findings."""
TITLE_MAX = 200
UNREGISTERED_MAX = 20
"""The names an answer's `unregistered` lists (ADR-23.2.6): they stand outside its paging, so a door's bound holds them."""


_RECORDED = (((FOLLOWED, OTHER_KIND), "record-move"), ((RELINKED,), "relink"))
"""What `sync` records on the default branch, in order: each entry followed or bound by a locator of
the other storage kind, in one `record-move` commit, then each entry a `relink` line binds, in one `relink` commit."""
HINT_TABLES = 4
REASON_MAX = 200
_PROJECT_NAME = re.compile(r"[^a-z0-9-]+")


@dataclass(frozen=True)
class MintRequest:
    registry: str
    title: str
    provisional: bool
    aliases: tuple[str, ...] = ()
    into: str | None = None
    plan: bool = False
    also: tuple[str, ...] = ()
    author_date: str | None = None
    """The author's date its own command brought, whichever others share its operation."""

    def command(self, key: str) -> str:
        """This request as a suggestion writes it under `key` (ADR-26.2.16): the title quoted, then its options in the
        order `--also "<title>"`…, `--alias <name>`…, `--in <path>`, `--provisional`, `--plan`, each operand
        quoted."""
        return (f"tessr mint {key} {quoted(self.title)}" + "".join(f" {flagged('--also', title, quoted)}" for title in self.also)
                + "".join(f" --alias {operand(alias)}" for alias in self.aliases)
                + (f" {flagged('--in', self.into)}" if self.into is not None else "")
                + (" --provisional" if self.provisional else "") + (" --plan" if self.plan else ""))

    def as_typed(self) -> str:
        return self.command(self.registry)


def _misnamed(state: DesiredState, request: MintRequest) -> TesseraError | None:
    """`E-MINT-REGISTRY` for a `<registry>` that no declared key is but exactly one declared registry, or the global
    registry, has as its prefix or as its key under case folding (ADR-26.2.16), its `next:` the whole command under
    that key; None otherwise, the refusal then left to the verb. A prefix is never accepted in a key's place."""
    given = request.registry
    keys = [*state.registries, *([state.names.key] if state.names is not None else [])]
    if given in keys:
        return None
    prefixes = {key: reg.prefix for key, reg in state.registries.items()}
    if state.names is not None:
        prefixes[state.names.key] = state.names.prefix
    folded = casefold(given)
    matched = [key for key in keys if folded in (casefold(key), casefold(prefixes[key]))]
    if len(matched) == 1:
        key = matched[0]
        said = (f"{given} is registry {key} written in another case"
                if folded == casefold(key) and given != prefixes[key] else f"{given} is the prefix of registry {key}")
        return _typed(state, request, [key], f"{said}: {request.command(key)}")
    if matched:
        return None
    near = sorted((distance(given, key), key) for key in keys if distance(given, key) <= NEAR_KEY_EDITS)
    if not near:
        return None
    return _typed(state, request, [key for _, key in near], request.command(near[0][1]))


NEAR_KEY_EDITS = 2
"""A key this many edits or fewer from a declared one is a typo of it (ADR-32.2.12): the refusal names the command under
the declared key, never the declaration of a global registry."""


FOR_GOOD = {"key": "permanent", "prefix": "taken for good"}
"""What a declaration's `next:` says of each part it asks the reader to choose (ADR-26.2.19): a registry's key names
its ledger and never changes; its prefix can be changed, and one a ledger records stays that registry's."""


def _asked_registry(state: DesiredState, address: str) -> str | None:
    """The key of the Registry whose Ledger a read of `address` reads (ADR-8.2): a declared Registry's, or the Global
    registry's, by the Address's prefix; None for anything else, a Provisional id, a former prefix or a name, whose
    reads refuse or answer by their own rules."""
    parsed = parse_address(address)
    if parsed is None:
        return None
    if state.names is not None and parsed.prefix == state.names.prefix:
        return state.names.key
    return next((key for key, registry in state.registries.items() if registry.prefix == parsed.prefix), None)


def _status_of(key: str) -> str:
    """The `status` that `list` and `find` name after the fetch of the Ledger they need (ADR-22.2.5): it answers
    before the first convergence too, where a fetch changes nothing."""
    return f"tessr status {operand(key)}"


def _declared_keys(state: DesiredState) -> str:
    """The keys a verb that takes the global registry's key accepts, as an `expected` lists them: each declared
    registry's, then the global registry's when one is declared."""
    return ", ".join([*state.registries, *([state.names.key] if state.names is not None else [])])


def _typed(state: DesiredState, request: MintRequest, keys: list[str], next_action: str) -> TesseraError:
    """`E-MINT-REGISTRY` for a key typed for another, each command under `keys`, nearest first, named by its `did you
    mean:` (ADR-26.2.24.2), and `next_action` its `next:`."""
    given = request.registry
    refused = fail("E-MINT-REGISTRY", given, "unknown registry", f"one of {_declared_keys(state)}", f'"{given}"',
                   next_action)
    return TesseraError(replace(refused.diagnostics[0], suggestions=tuple(
        {"argument": given, "address": request.command(key), "title": None, "why": COMMAND_SUGGESTION}
        for key in keys)))


def _global_only(state: DesiredState, key: str) -> TesseraError:
    """A name's declaration aimed at a key that is not the global registry's."""
    if state.names is None:
        return fail("E-MINT-REGISTRY", key, "this project declares no global registry, so it binds no name",
                    "a [global] table on the default branch", "no [global] table", GLOBAL_DECLARE_NEXT)
    return fail("E-CLI-USAGE", key, "--alias and --in apply to the global registry alone",
                f"tessr mint {state.names.key} <name> [--alias <name>]… [--in <file>] [--plan]", key,
                f"mint into {state.names.key}, or drop the option")


def _also_global(key: str, request: MintRequest) -> TesseraError:
    """`--also` aimed at the global registry (RUL-193.4): a declaration binds one name, with its aliases, to one number,
    and with several names no `--alias` would say which name it goes with, so it declares each name by a mint of its
    own, the first being the request without `--also`."""
    return fail("E-CLI-USAGE", "--also", "the global registry binds one name and its aliases to one number, so --also, "
                "which grants several numbers, does not apply to it",
                f"tessr mint {key} <name> [--alias <name>]… [--in <file>] [--plan]", "--also",
                f"declare each name by a mint of its own: {replace(request, also=()).command(key)}")


def _batches(requests: list[MintRequest]) -> tuple[list[MintRequest], list[int]]:
    """Each title of `requests` as a request of its own, a unit, in order, a request's own title first, then its
    `--also` titles as typed (RUL-193.4); and, for each unit, the index of the request it comes from."""
    units: list[MintRequest] = []
    owners: list[int] = []
    for index, request in enumerate(requests):
        for title in (request.title, *request.also):
            units.append(replace(request, title=title, also=()))
            owners.append(index)
    return units, owners


def _spread(found: dict[int, TesseraError], owners: list[int], pending: list[int]
            ) -> tuple[dict[int, TesseraError], bool]:
    """`found`, refusals of units of `pending`, spread to every unit of `pending` that comes from the same request:
    a batch is granted whole or not at all (RUL-193.4), each of its units refused by its first refused unit's
    refusal. Read in the order of `pending`, the refusals of a pass are each judged on the numbers the units before
    it take; a batch refused while one of its units was not frees the numbers that unit would have taken, so the units
    after it expect others: the spread then stops, and answers True, the units left to be judged again."""
    refused: dict[int, TesseraError] = {}
    for index in pending:
        if index in refused or index not in found:
            continue
        batch = [member for member in pending if owners[member] == owners[index]]
        refused.update({member: found[index] for member in batch})
        if any(member not in found for member in batch):
            return refused, True
    return refused, False


def _folded(requests: list[MintRequest], owners: list[int],
            outcomes: list[dict[str, Any] | TesseraError | None]) -> list[dict[str, Any] | TesseraError]:
    """One outcome per request from its units' outcomes (`_batches`): the first refusal among them, which every unit of a
    batch refused before its grant shares; every one after it, since each names its own number, the last one's `found`
    naming each Entry of the batch that was written (ADR-2.2); else, without `--also`, its one Entry; else the Entry of
    its own title with `also`, the Entries of its `--also` titles in order."""
    folded: list[dict[str, Any] | TesseraError] = []
    for index, request in enumerate(requests):
        mine = [outcome for outcome, owner in zip(outcomes, owners) if owner == index]
        refused = next((outcome for outcome in mine if isinstance(outcome, TesseraError)), None)
        written = [outcome for outcome in mine if isinstance(outcome, dict)]
        if refused is not None and any(outcome is not refused for outcome in mine) \
                and not any(outcome["provisional"] for outcome in written):
            told = [error for outcome in mine if isinstance(outcome, TesseraError) for error in outcome.diagnostics]
            if written:
                listed = ", ".join(f"{outcome['id']} in {outcome['path']}" for outcome in written)
                told[-1] = replace(told[-1], found=f"{told[-1].found}; granted and written: {listed}")
            folded.append(_single(told))
        elif refused is not None:
            folded.append(refused)
        elif request.also:
            stepped = [item for outcome in mine for item in outcome.get("passed_over", ())]
            folded.append({**mine[0], "also": [{key: value for key, value in outcome.items() if key != "passed_over"}
                                               for outcome in mine[1:]],
                           **({"passed_over": stepped} if stepped else {})})
        else:
            folded.append(mine[0])
    return folded


def _undeclared_global(member: str) -> TesseraError:
    """The apply of a name's adoption while the default branch declares no global registry (ADR-23.2.6): no ledger
    can bind it before the declaration lands, and the creation then binds it."""
    return fail("E-MINT-REGISTRY", member, "the default branch declares no global registry, so no ledger can bind a "
                "name yet", "a [global] table on the default branch", "no [global] table",
                "land the declaration: the global ledger's creation then binds every registry and every declaring row "
                "it declares")


def _kept_entry(desired: DesiredState, key: str | None, head: ledger.LedgerHead) -> int | None:
    """The number of the entry the desired state's declaration of registry `key` is bound to in `head`, None when the
    desired state declares no registry under `key` or `head` binds none of its names: a kept key keeps its entry,
    whatever its names now say, so a renamed registry is never granted a new number (ADR-23.2.6). Its names are its
    `names`, and its title where `head` binds it to the entry whose row is that registry's
    (`.tessera/registries.toml#<key>`), bound when a title was a name."""
    kept = desired.registries.get(key) if key is not None else None
    if kept is None:
        return None
    found = next((bound.number for bound in map(head.binding, kept.names)
                  if bound is not None and bound.state != ledger.RELEASED), None)
    if found is not None:
        return found
    titled = head.binding(kept.title)
    own = {row.number for row in head.rows if row.locator == f"{REGISTRIES_FILE}#{key}"}
    return titled.number if titled is not None and titled.state != ledger.RELEASED and titled.number in own else None


def _retire_command(entry_id: str, by: str | None, reason: str, release: bool, force: bool, plan: bool,
                    now: bool = False) -> str:
    """`tessr retire` as a suggestion writes it (ADR-5.2): `entry_id` and `by` as given, already written as operands,
    then its options in the order `--by`, `--reason`, `--release`, `--force`, `--now`, `--plan`, each operand
    quoted."""
    return (f"tessr retire {entry_id}" + (f" --by {by}" if by is not None else "")
            + (f" {flagged('--reason', reason)}" if reason else "")
            + (" --release" if release else "")
            + (" --force" if force else "") + (" --now" if now else "") + (" --plan" if plan else ""))


def _restore_confirmed(key: str, command: str, confirm: str | None, digest: str | None) -> None:
    """`E-RESTORE-CONFIRM` (ADR-34.2.3): a restore's apply with no key typed, another Registry's key, or no digest,
    refused before anything is read or written, as a reset's."""
    from ..recovery import restore as restoring

    again = f"read the plan: {command} --plan; then confirm it with its digest: {command} --now --confirm {key} " \
            f"{restoring.DIGEST_NEXT}"
    if confirm != key:
        raise fail("E-RESTORE-CONFIRM", "confirm", "a restore is applied only when the registry's key is typed",
                   f'the registry key "{key}"', "no key" if confirm is None else f'"{confirm}"', again)
    if digest is None:
        raise fail("E-RESTORE-CONFIRM", "digest", "a restore is applied only with the digest of the plan it confirms",
                   f"the digest {command} --plan printed", "no digest", again)


def _unheaded(plan: dict[str, Any]) -> dict[str, Any]:
    """A restore's plan but for what the Ledger's history says of it, the head it was read from and the commit that
    recorded the act it undoes, and for its digest and its printed lines: what an apply compares with the plan
    confirmed, once that plan was confirmed against the remote and the convergence may have recorded, before the
    apply, the lines the Default branch drafts, which the plan already read applied (ADR-34.2.9)."""
    return {key: value for key, value in plan.items()
            if key not in ("head", "undoes", "digest", "configuration", "next")}


def _restore_moved(key: str, digest: str | None, planned: str, command: str) -> TesseraError:
    """`E-RESTORE-MOVED` (ADR-34.2.3): the digest typed is not the plan's as it now stands."""
    return fail("E-RESTORE-MOVED", ledger.ledger_ref(key), "the plan changed since it was confirmed", f"digest {digest}",
                planned, f"plan it again, read it, and confirm the new digest: {command} --plan")


def _record_lines(verb: str, previews: list, coordinate: str) -> str:
    """The lines of a retirement's ledger commit message (ADR-23.2.4): what each retired name cited when it was
    signed."""
    return "".join(f'{verb} "{item.name}": {item.counts()} at {coordinate}\n' for item in previews)


def _bind_lines(registry: GlobalRegistry, number: int, previews: list, coordinate: str) -> str:
    """The lines of a binding's ledger commit message: what each name signed for."""
    return "".join(f'bind "{item.name}" to {registry.entry_id(number)}: {item.counts()} at {coordinate}\n'
                   for item in previews)


INIT_EMPTY_NEXT = ("if your documents are in a folder, as a not declared: line above names it: tessr setup declare "
                   "<folder> --prefix <PREFIX>; if you have none yet: mkdir -p docs/adr && tessr setup declare docs/adr")
"""The `next:` of `E-INIT-EMPTY` (ADR-26.2.21): the declaration a `not declared:` line names, or the conventional
folder created and declared, which `tessr setup declare` runs on a working tree holding no configuration."""
INIT_UNREPORTED_NEXT = ("if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; if you have "
                        "none yet: mkdir -p docs/adr && tessr setup declare docs/adr")
"""`INIT_EMPTY_NEXT` when no `not declared:` line prints above it: folders of documents, none numbered and none
recognised (ADR-26.2.21)."""
INIT_UNCOMMENT_NEXT = ("uncomment the table of each folder to declare in .tessera/registries.toml, then run again: "
                       "tessr init")
"""The `next:` of `E-INIT-EMPTY` for a configuration declaring nothing, as `init --plan` writes one (ADR-26.2.24.2)."""


def _init_empty_next(proposals: list[dict[str, Any]]) -> str:
    """The `next:` of `E-INIT-EMPTY` for a draft (ADR-26.2.24.2): the declaration of each folder a `not declared:` line
    names with one, and the move of the numbered records at the repository root (`ROOT_REASON`), `;`-separated in the
    order the lines print, when each runs as printed; when the one line declares the repository root and leaves its
    key and its prefix to choose, that line's command led by the choice (`ROOT_CHOICE`); else `INIT_EMPTY_NEXT`, when
    none runs, or when one leaves its key or its prefix for the reader to choose (AC-299), which that `next` names how
    to choose."""
    reported = [proposal for proposal in proposals if proposal.get("reason") in (NUMBERED_REASON, ROOT_REASON)]
    commands = [proposal["command"] for proposal in reported]
    if commands and not any("<" in command for command in commands):
        return "; ".join(commands)
    if len(reported) == 1 and reported[0]["path"] == ROOT:
        return f"{ROOT_CHOICE}: {commands[0]}"
    return INIT_EMPTY_NEXT if reported else INIT_UNREPORTED_NEXT


ROOT_CHOICE = "choose the key and the prefix of these records"
"""What leads `E-INIT-EMPTY`'s `next:` when its one `not declared:` line declares the repository root, the numbered
records there stating no prefix (`_root_reports`): the choice its command leaves, so the line runs only once made
(AC-39)."""


NUMBERED_REASON = "numbered"
"""The `reason` of a folder `init` reports, numbered and not recognised (ADR-26.2.21)."""
SECOND_NUMBERING_REASON = "second-numbering"
"""The `reason` of a reported folder whose titles number a drafted prefix a second time (ADR-26.2.21)."""
ROOT_REASON = "root"
"""The `reason` of the numbered records of one prefix at a repository root whose numbered names state several: one
folder holds one Registry, beside another prefix's records (RUL-182), so their report names their move into a folder
and its declaration (ADR-26.2.21, `declaring.move_command`)."""


@dataclass(frozen=True)
class _Taken:
    """What a declaration may not take (ADR-26.2.19): each key and each prefix declared or recorded, by itself, with
    why and the registry that holds it (None for the global registry); and `empty`, the registries of the working tree
    that hold no entry."""

    keys: dict[str, tuple[str, str | None]]
    prefixes: dict[str, tuple[str, str | None]]
    empty: frozenset[str]

    def choose(self, path: str, key: str | None, prefix: str | None, title: str | None) -> str:
        """`E-DECLARE-PREFIX`'s `next` (ADR-26.2.21): the whole command for `path`, a key or a prefix taken left for the
        reader to choose, the reason named before it."""
        named = [value for value, held in ((key, self.keys), (prefix, self.prefixes)) if value in held]
        why = f"; {' and '.join(named)} {'is' if len(named) == 1 else 'are'} taken" if named else ""
        return ("choose the key and the prefix, the key permanent and the prefix taken for good once the ledger exists"
                f"{why}: "
                + declaring.command(path, None if key in self.keys else key,
                                    None if prefix in self.prefixes else prefix, title))


class _Undrafted(TesseraError):
    """`E-INIT-EMPTY`, carrying the folders the draft did not declare, `proposals`, as its answer would have."""

    def __init__(self, diagnostic: Diagnostic, proposals: list[dict[str, Any]]):
        super().__init__(diagnostic)
        self.proposals = proposals


class _Unlanded(TesseraError):
    """`E-CONFIG-SOURCE` of `init`'s validation (ADR-26.2.3): the default branch, as last fetched, holds no
    configuration, a stop before which the chain installs the hooks."""


def _with_unregistered(unit: owed.Unit, unregistered: dict[str, str]) -> dict[str, Any]:
    """`unit`'s words, with `"unregistered"`, `{"path", "registry"}` per file of the unit `unregistered` names, in
    path order, when it holds one (ADR-26.2.24.7)."""
    held = [{"path": path, "registry": unregistered[path]} for path in unit.paths if path in unregistered]
    return {**unit.to_json(), **({"unregistered": held} if held else {})}


class _Asking(Exception):
    """The question an interactive `init` asks next (ADR-26.2.23): `prompt`, its words with its default in brackets;
    `answered`, the answers given before it that stand; `refused`, why the answer given to it was refused, the reason
    the terminal prints on its own line, None when it was given none yet; `before`, a line the terminal prints before
    the question the first time it is asked, the debt line before the first folder's question (ADR-26.2.25.3); `after`,
    the lines it prints once the question is answered the first time, each file of a debt unit that stays an
    unregistered candidate (ADR-26.2.24.7)."""

    def __init__(self, prompt: str, answered: int, refused: str | None, before: str | None = None,
                 after: tuple[str, ...] = ()):
        super().__init__(prompt)
        self.prompt = prompt
        self.answered = answered
        self.refused = refused
        self.before = before
        self.after = after

    def to_json(self) -> dict[str, Any]:
        return {"prompt": self.prompt, "answered": self.answered, "refused": self.refused,
                **({"before": self.before} if self.before is not None else {}),
                **({"after": list(self.after)} if self.after else {})}


EVIDENCE_RECORD = "evidence"
"""The derived index's record of what a draft reads of one file (`_Readings.corpus`)."""


class LazyFetch:
    """The one lazy fetch a run may make (ADR-26.2.8): `refresh`, the door's, asked at most once, None where the run has
    none; and what the run reads once a mark refused what it brought (ADR-2.2, rule 1)."""

    def __init__(self, refresh: Refresh | None):
        self._refresh = refresh
        self._asked = False
        self.fetched: Fetched | None = None

    def fetch(self) -> Fetched | None:
        """The fetch, made the first time it is asked; None where it could not run."""
        if not self._asked:
            self._asked = True
            self.fetched = self._refresh() if self._refresh is not None else None
        return self.fetched

    def reading(self, read: Callable[[], T]) -> T:
        """`read`'s answer. Where a Ledger it reads is lost, the run fetches, once, and reads again: a Ledger repaired on
        the remote answers with nothing run first, and one still lost is refused as that fetch refused it. Without a
        fetch, the reader's refusal stands."""
        for _ in range(2):
            fetched = self.fetched
            try:
                return read()
            except LedgerLost as lost:
                if self.fetch() is None:
                    raise
                refusal = self.fetched.refused.get(lost.registry, lost)
            if fetched is not None:
                break
        raise refusal

    def settle(self, state: DesiredState, asking: Iterable[Diagnostic]) -> None:
        """Refuse, with the fetch's own refusal, where a finding of `asking` asked it for a number above a Ledger it
        refused: that number may be among the grants the Ledger lost."""
        refused = self.fetched.refused if self.fetched is not None else {}
        for key in sorted(refused.keys() & checking.asked_ledgers(state, asking)):
            raise refused[key]


class _Readings:
    """What a draft reads of the tree once (ADR-26.2.26), at the first question that needs it: every token and link
    of the Citation scope, the default branch's tracked files as the working tree holds them, outside `.tessera/`;
    the root title of each markdown file; and each markdown file's parse, which the draft's citation
    table scans from (`parsed`): one parse of each file for all three, and none of a file whose reading the derived
    index records (`evidence`), whose citation table record the index holds as well."""

    def __init__(self, service: "Service", tracked: list[str], folders: list[declaring.Folder]):
        self.service, self.tracked, self.folders = service, tracked, folders
        self._read: tuple[list[declaring.Written], list[declaring.Written], list[declaring.Linked]] | None = None
        self._titles: dict[str, str] = {}
        self.parsed: dict[str, Parsed] = {}

    def corpus(self) -> tuple[list[declaring.Written], list[declaring.Written], list[declaring.Linked]]:
        if self._read is None:
            dashed: list[declaring.Written] = []
            spaced: list[declaring.Written] = []
            links: list[declaring.Linked] = []
            for path in self.tracked:
                if path.split("/", 1)[0] in RESERVED_FOLDERS:
                    continue
                full = self.service.worktree / path
                if not clonefiles.regular(full):
                    continue
                with leftout.refusing(path):
                    found, title = self._reading(path, clonefiles.content(full))
                if title is not None:
                    self._titles[path] = title
                dashed.extend(found[0])
                spaced.extend(found[1])
                links.extend(found[2])
            self._read = dashed, spaced, links
        return self._read

    def _reading(self, path: str, data: bytes
                 ) -> tuple[tuple[list[declaring.Written], list[declaring.Written], list[declaring.Linked]], str | None]:
        """What `corpus` reads of one file: its evidence (`evidence_of`) and, for a markdown file, its root title, from
        one parse, kept in `parsed`; None for the title of any other file. Recorded in the derived index (`evidence`)
        by the path and the digest of the bytes, so a later draft of the same bytes, a repeated `init --plan`, parses
        nothing: the citation table it builds reads its own record of each file."""
        digest = hashlib.sha256(data).hexdigest()
        key = {"path": path, "object": "sha256:" + digest}
        cached = self.service.index.get(EVIDENCE_RECORD, key, decode=lambda value: value)
        if cached is None:
            document = parse_markdown(data, tables=True) if path.endswith(".md") else None
            reading = read_parse(document) if document is not None else None
            if reading is not None:
                self.parsed[path] = Parsed(digest, reading)
            found = evidence_of(path, data, reading, document.source if document is not None else None)
            title = root_title(document) if document is not None else None
            cached = [[[item.line, item.prefix, item.number, item.text] for item in found[0]],
                      [[item.line, item.prefix, item.number, item.text] for item in found[1]],
                      [[item.line, item.text, item.target, item.fragment] for item in found[2]], title]
            self.service.index.put(EVIDENCE_RECORD, key, cached, cached)
        dashed, spaced, links, title = cached
        return ([declaring.Written(path, *item) for item in dashed], [declaring.Written(path, *item) for item in spaced],
                [declaring.Linked(path, *item) for item in links]), title

    def titles(self, found: declaring.Folder) -> list[tuple[str, str | None]]:
        """Each markdown file of `found` by name, with its root title read in the working tree under the default
        Document form (`forms.root_title`), from the parse `corpus` read it with; a file `corpus` does not read, a
        symbolic link, read on its own; None for a file the working tree does not hold."""
        self.corpus()
        out = []
        for name in found.files:
            path = f"{found.path}/{name}"
            full = self.service.worktree / path
            title = self._titles.get(path)
            if title is None and clonefiles.is_file(full):
                with leftout.refusing(path):
                    title = root_title(parse_markdown(clonefiles.content(full), tables=True))
            out.append((name, title))
        return out

    def prefix(self, folder: str, default: str | None) -> declaring.PrefixReading:
        """What the evidence says of `folder`'s prefix, `default` today's (`declaring.read_prefixes`)."""
        dashed, _, links = self.corpus()
        return declaring.read_prefixes(self.folders, dashed, links, {folder: default})[folder]

    def spaced(self, prefix: str | None) -> declaring.Evidence | None:
        """The `held:` line on `prefix`'s tokens written with a space (`declaring.spaced_held`)."""
        return declaring.spaced_held(prefix, self.corpus()[1]) if prefix is not None else None


class _Answers:
    """The answers a draft is written from (ADR-26.2.23): `given`, each answer a terminal gave so far, in the order of
    the questions, as typed less its line end; None for every default, nothing asked (`--defaults`, `--plan`). The
    walk of the questions reads them one by one, so the same answers, typed, given by Enter or taken by default,
    reach the same decisions, which one writer renders."""

    def __init__(self, given: list[str] | None):
        self.given = given
        self.used = 0
        self.taken: list[str] = []
        """Each question a default answered, as a terminal would ask it, in order: what `init --plan` shows."""

    def ask(self, prompt: str, default: str | None, problem: Callable[[str], str | None],
            before: tuple[str, ...] = (), after: tuple[str, ...] = (), listed: tuple[str, ...] = ()) -> str:
        """The answer to `prompt`, the lines `listed` under it, each of them and of the others `visible`: under every default, `default`; else the next answer given, trimmed, `default`
        for an empty one (the empty string where the question has none), which `problem` refuses with its reason or
        takes (None). With no answer left, or the next one refused, the question is asked (`_Asking`, with the lines
        `before` and `after` it) and the answers after it are dropped."""
        prompt, after = "\n".join(map(visible, (prompt, *listed))), tuple(map(visible, after))
        if self.given is None and default is not None:
            self.taken.append(prompt)
            return default
        if self.given is None or self.used == len(self.given):
            raise _Asking(prompt, self.used, None, "\n".join(map(visible, before)) if before else None, after)
        typed = self.given[self.used]
        value = typed.strip() if typed != "" else default if default is not None else ""
        why = problem(value)
        if why is not None:
            raise _Asking(prompt, self.used, why, after=after)
        self.used += 1
        return value


ADDED, MOVED, OWNED, TAKEN = "added", "moved", "owned", "taken"
"""How a folder `init` asked about enters the draft (ADR-26.2.23): a table of its own appended; a preset's table
moved there; a preset's table that already names it; or none, its recognised key held, as `reason` says."""


JUDGED_ONCE = ("judged once",)
"""The key under which a request remembers each judgement of a working tree it made (`Service._judged_once`)."""


@dataclass(frozen=True)
class _Judged:
    """One judgement a request made of a working tree: what was judged (`kind`), the coordinate it read
    (`checking.Coordinate`), the other inputs it was given, and its answer."""

    kind: str
    coordinate: checking.Coordinate
    inputs: tuple[Any, ...]
    answer: Any


@dataclass(frozen=True)
class _Declared:
    """A registry the draft declares while it is asked: its prefix, its title, its folder, and whether it is a
    preset's table at a folder holding no markdown file, which a folder may take by its key (`movable`)."""

    prefix: str
    title: str
    path: str
    movable: bool = False


@dataclass(frozen=True)
class _Chosen:
    """A folder's answer the draft renders (ADR-26.2.23): how it enters (`ADDED`, `MOVED`, `OWNED`, `TAKEN`), its
    key, prefix and title, the folder a moved table leaves, and why a `TAKEN` folder's key is held."""

    folder: str
    how: str
    key: str
    prefix: str = ""
    title: str = ""
    moved_from: str = ""
    reason: str = ""
    records: tuple[tuple[int, str], ...] = ()
    """For each number two files of the folder state, the locator of the one answered the record (ADR-26.2.21);
    a number answered `neither` has none."""
    evidence: tuple[declaring.Evidence, ...] = ()
    """Each value of its declaration the tree's evidence set, with its line (ADR-26.2.26.1)."""
    held: tuple[declaring.Evidence, ...] = ()
    """Each value the tree's evidence holds below its bar, or against an earlier rank, with its `held:` line."""
    include: tuple[str, ...] = ()
    """The paths its `storage.include` lists (ADR-26.2.26.3): a single file drafted as a Registry."""
    taken: detect.Taken | None = None
    """How its owner said that the names give the numbers (ADR-26.2.21), None where nobody did."""


@dataclass(frozen=True)
class _Decided:
    """Every decision of a draft (ADR-26.2.23), in the order the questions took them: the configuration's head (its
    `schema` line, `[project]` and `[allocator]` tables, and a preset's tables), the remote, the default branch and
    the branch checked out; the folders of documents; each folder declared or held (`chosen`); each folder excluded,
    with its pattern as answered, in answer order;
    whether an answer declined a registry; whether the default registry is created where no folder holds documents;
    whether a terminal gave the answers, whose session ends `nothing declared` when they declare nothing
    (ADR-26.2.24.2)."""

    header: str
    remote: str
    branch: str
    checked_out: str | None
    folders: list[declaring.Folder]
    chosen: list[_Chosen]
    excluded: dict[str, str]
    declined: bool
    fallback: bool
    asked: bool
    readings: _Readings
    """What the questions read of the tree (ADR-26.2.26), which detection and the reports read again, read once."""
    commit: str | None = None
    """The default branch's commit, None while it has none."""
    horizon: str | None = None
    """The `[horizon] start` the head holds, the newest ever declared (ADR-6.2), None when none ever was."""
    roots: tuple[dict[str, Any], ...] = ()
    """The reports of the numbered records at the repository root no Registry is drafted at (`_root_reports`), one per
    prefix their names state: none when it holds none, or when their one prefix's Registry is drafted there."""
    judged: frozenset[str] = frozenset()
    """The numbered folders a terminal answered `judge`, judged as they stand (ADR-26.2.23)."""
    held: tuple[declaring.Evidence, ...] = ()
    """The `held:` lines on files no folder holds (ADR-26.2.26.3): a document cited by section the draft declares
    nothing for, with the declaration that would."""
    beside: bool = False
    """Whether the default registry was offered beside folders of documents, none numbered and none recognised, and
    declined (ADR-26.2.21): the draft then declares nothing, and `init` refuses `E-INIT-EMPTY`, which its plan
    states as writing nothing."""


def _naming(registry: Registry, files: list[str], held: dict[int, str] | None = None,
            records: dict[int, str] | None = None, taken: detect.Taken | None = None
            ) -> tuple[detect.Proposal, tuple[str, ...], Registry]:
    """The naming detection proposes for `registry` over its markdown `files`: its template, its `exclude`,
    and the registry as proposed with both. `held`, the numbers a row of its Ledger binds, each to its locator, which
    are no duplicates; `records`, for a number two files state, the one its owner answered is the record, which the
    proposed `exclude` leaves a candidate (ADR-26.2.21); `taken`, how its owner said that the names give the numbers."""
    naming = detect.propose(registry, files, held, taken)
    proposed = make_registry(registry.key, registry.prefix, registry.title, registry.counter_start, registry.path,
                             naming.file_name, registry.slugs, registry.form, registry.exclude,
                             candidates=taken.value if taken == detect.NUMBERED_NAMES else registry.candidates,
                             include=registry.include)
    exclude = detect.propose_exclude(proposed, files, naming.duplicates, records)
    return naming, exclude, replace(proposed, exclude=exclude)


def _one_document(decided: _Decided) -> list[str]:
    """The folders that hold one numbered document each and that the draft neither recognises nor declares, alone or with a
    folder above them: `init` proposes none, and says so on one line (ADR-26.2.21)."""
    declared = [item.folder for item in decided.chosen if item.how != TAKEN]
    return [found.path for found in decided.folders if found.numbered == 1 and found.recognised is None
            and not any(folder == ROOT or found.path == folder or found.path.startswith(folder + "/") for folder in declared)]


def _name_said(registry: Registry, locator: str) -> dict[str, Any]:
    """What an adoption that numbers a document by the counter says of its name (ADR-5.2): the number that it holds and the
    declaration does not read, or that it is a date; nothing of a name that numbers its document."""
    held = registry.unread(registry.repo_path(locator))
    if held is not None:
        return {"holds": held}
    return {"dated": True} if registry.bears(locator) is None and detect.dated(registry.template, locator) else {}


def _plain_beside_records(registry: Registry, files: list[str]) -> list[str]:
    """The files `detect`'s hint names (ADR-5.2): in a folder `init` does not recognise by name, the markdown
    candidates whose names state no number, by the proposed template, a candidate template or a date lead, beside two
    or more records that all match the proposed template; none otherwise, and none under `"named"`, whose candidates
    its template names. Under `"all"` each of them is a record the next adoption numbers, which the hint names, and
    changes nothing: a declared `"named"` would leave them out."""
    if registry.is_file or registry.at_root or declaring.recognised(registry.path) is not None:
        return []
    candidates = [path for path in files if registry.is_candidate(path)]
    stating = [path for path in candidates
               if registry.read(registry.locator(path)).kind != NOT_NUMBERED
               or detect.dated(registry.template, registry.locator(path))
               or detect.stated_number(registry.template.source, registry.prefix, registry.locator(path)) is not None]
    plain = [path for path in candidates if path not in stating]
    numbered = all(registry.read(registry.locator(path)).kind == NUMBERED for path in stating)
    return plain if numbered and len(stating) >= declaring.NUMBERED_LEAST else []


def _beside_numberings(report: dict[str, Any], numberings: list[str]) -> dict[str, Any]:
    """`report` with no file of `numberings`, the folders below its Registry's that hold a numbering of their own
    (ADR-26.2.19), among its `not_candidates`: they are another numbering's records, no file the Registry leaves
    out."""
    if "not_candidates" not in report:
        return report
    kept = [path for path in report["not_candidates"] if not any(path.startswith(folder + "/") for folder in numberings)]
    rest = {name: value for name, value in report.items() if name != "not_candidates"}
    return {**rest, "not_candidates": kept} if kept else rest


def _entry_folders(registry: Registry, files: list[str], plain: list[str]) -> list[str]:
    """The folders that hold every file of `plain` (`_plain_beside_records`), when each lies in a folder of its own
    Entry (ADR-5.2): a folder directly in the storage whose name, `.md` added, is a file of `files`, which the
    template numbers, since `plain` lies beside records the template numbers alone, as `text/3392-leadership-council/` beside `text/3392-leadership-council.md`. Those files are that Entry's
    companions, its translations and annexes, no records. Their folders in byte order; none when `plain` is empty or
    one of its files lies elsewhere."""
    folders = set()
    for path in plain:
        locator = registry.locator(path)
        own = locator.split("/", 1)[0] + ".md"
        if "/" not in locator or registry.repo_path(own) not in files:
            return []
        folders.add(registry.repo_path(locator.split("/", 1)[0]))
    return sorted(folders, key=lambda folder: folder.encode("utf-8"))


def drafted_count(folder: str, key: str, prefix: str, files: list[str]) -> int:
    """The files of a recognised `folder`'s `drafted` line (ADR-26.2.23), which its question counts too: its markdown
    `files` less those the `exclude` detection proposes for a registry `key` of `prefix` there leaves out, a
    `README.md` among them."""
    _, _, judged = _naming(make_registry(key, prefix, key, 1, folder, None, DEFAULT_POLICY), files)
    return sum(1 for path in files if not judged.excluded(judged.locator(path)))


def _reported(declared: dict[str, Any], folders: list[declaring.Folder],
              titles: Callable[[declaring.Folder], list[tuple[str, str | None]]],
              excluded: dict[str, str], judged: frozenset[str] = frozenset()) -> list[dict[str, Any]]:
    """One report per folder of `folders` that `init` names and does not declare, numbered and not recognised
    (ADR-26.2.21), in their order. A folder whose files `titles` (each by name, with its root title) number a second
    time a prefix of the draft's registries in `declared` is reported with no declaration
    (`declaring.second_numbering`), and with the `citations.exclude` pattern the draft holds for it when its answer
    excluded it (`excluded`, each folder's pattern as answered), else null: judged as it stands. Any other a terminal
    answered `exclude` (`excluded`) or `judge` (`judged`) is reported so too, with no declaration. Any other names its
    declaration: its key derived from its name and the one prefix its numbered names state, each left to the reader to
    choose (`<key>`, `<PREFIX>`) when none derives, or when the draft's registries or a folder reported before it takes
    it, so that no command it names declares a key or a prefix twice."""
    keys = set(declared)
    prefixes = {decl["prefix"] for decl in declared.values()}
    holders = {decl["prefix"]: name for name, decl in declared.items()}
    out = []
    for found in folders:
        if not found.reported:
            continue
        numbered_twice = declaring.second_numbering(titles(found), holders)
        if numbered_twice is not None:
            holder = holders[numbered_twice]
            out.append({"path": found.path, "registry": holder, "declared": False, "reason": SECOND_NUMBERING_REASON,
                        "numbered": found.numbered, "prefix": numbered_twice,
                        "at": declared[holder][detect.STORAGE_TABLE]["path"], "exclude": excluded.get(found.path)})
            continue
        if found.path in excluded or found.path in judged:
            out.append({"path": found.path, "registry": None, "declared": False, "reason": NUMBERED_REASON,
                        "numbered": found.numbered, "exclude": excluded.get(found.path)})
            continue
        key = declaring.derived_key(found.path)
        key = key if key not in keys else None
        prefix = found.prefix if found.prefix not in prefixes else None
        keys.add(key)
        prefixes.add(prefix)
        out.append({"path": found.path, "registry": key, "declared": False, "reason": NUMBERED_REASON,
                    "numbered": found.numbered, "command": declaring.command(found.path, key, prefix)})
    return out


def _numbering_found(files: list[str], padded: list[Citation]) -> str:
    """What shows another numbering, as `E-MINT-NUMBERING` and `init`'s line name it (ADR-2.2): the numbered files
    counted, the first named, then the padded ids counted with the files that hold them, the first named, or each where the `next:` does not
    repeat them."""
    citing = list(dict.fromkeys(item.path for item in padded))
    return "; ".join(part for part in (
        f"{quantity(len(files), 'numbered file', 'numbered files')} ({_first_of(files)})" if files else "",
        f"{quantity(len(padded), 'padded id', 'padded ids')} in "
        f"{quantity(len(citing), 'file', 'files')} ({padded[0].address} in "
        f"{padded[0].path if all(in_next(path, '') for path in citing) else ', '.join(citing)})" if padded else "") if part)


def _first_of(paths: list[str]) -> str:
    """The first of `paths`, then `…` when there are more: how a refusal names what it counted."""
    return paths[0] + (" …" if len(paths) > 1 else "")


def _commented_move(root: dict[str, Any]) -> str:
    """What `init --plan` writes, in a draft that declares no registry, for the numbered records at the repository root
    (ADR-26.2.21, ADR-26.2.24.2): an empty line, why no table is offered for them, then their move and its
    declaration, commented, to run in place of this draft."""
    stated = f" ({root['prefix']})" if root["prefix"] is not None else ""
    return (f"\n# the repository root: {quantity(root['numbered'], 'numbered document', 'numbered documents')}{stated}, "
            "which no registry can hold at the root.\n# To declare them, move them into a folder and declare it:\n"
            f"# {visible(root['command'])}\n")


def _oversized_error(path: str, owned: str) -> TesseraError | None:
    component = oversized_component(path)
    if component is None:
        return None
    return fail("E-MINT-TITLE", "title", f"a rendered path component is too long{owned}",
                f"every component of the entry path at most {COMPONENT_MAX_BYTES} bytes",
                f"{len(component.encode('utf-8'))} bytes in {component[:40]}…",
                "pass a shorter title, or declare a file_name template without {title}")


def _unportable_error(reg: Registry, path: str) -> TesseraError | None:
    """`E-MINT-TITLE` when the rendered entry path's locator is not a portable name (UGD-16.1)."""
    why = unportable(reg.locator(path))
    if why is None:
        return None
    return fail("E-MINT-TITLE", "title", "the rendered entry path is not a portable name",
                "an entry path Linux, macOS and Windows can all create (UGD-16.1)", f"{path}: {why}",
                "pass another title")


def _misread_error(reg: Registry, path: str, number: int, next_action: str = "pass another title") -> TesseraError | None:
    """`E-MINT-TITLE` when the name of the rendered entry path reads back as no number, or as another one, than the
    `number` it is rendered from (ADR-4.2)."""
    read = reg.read(reg.locator(path))
    if read.kind == NUMBERED and read.number == number:
        return None
    found = "a date" if read.dated else "no number" if read.kind != NUMBERED else reg.entry_id(read.number)
    return fail("E-MINT-TITLE", "title", f"the rendered file name does not read back as {reg.entry_id(number)}",
                f"an entry path whose name reads as {reg.entry_id(number)}", f"{path}, which reads as {found}", next_action)


def provisional_text(entry_id: str, title: str, reg: Registry) -> bytes:
    """A provisional entry file: its heading and its shape's skeleton, a `granted` field left empty, since no number
    is granted yet."""
    return (f"# {entry_id} — {title}\n" + skeleton(reg.shape, None, entry_id, reg.form)).encode("utf-8")


def _afar(refused: ConvergenceRefusal) -> TesseraError:
    """A convergence refusal about a registry a side effect's arguments do not name, each message prefixed with
    it."""
    prefix = f"while converging registry {refused.registry} (not among your arguments): "
    diagnostics = [replace(diag, message=prefix + diag.message) for diag in refused.diagnostics]
    return TesseraError(diagnostics if refused.is_list else diagnostics[0])


def _single(errors: list[Diagnostic]) -> TesseraError:
    return TesseraError(errors if len(errors) > 1 else errors[0])


def _with_refusal(plan: dict[str, Any], refused: TesseraError | None) -> dict[str, Any]:
    """A plan's answer, and the refusal its command would give after it (ADR-26.2.24.3, RUL-167.4): a refusal that
    guards a write rather than decides the plan is given after the plan, as `"refusal"`, its exit code as `"exit"`, so
    the reader sees the change and what to do before it."""
    return plan if refused is None else {**plan, "refusal": refused.to_json(), "exit": refused.exit_code}


def _plannable(finding: Diagnostic) -> bool:
    """Whether `tessr fix` plans `finding`'s rewrite (ADR-26.2.5, ADR-26.2.24.1): it holds exactly one, and that one is
    no answer of a choice (`Diagnostic.choice`): neither a fixture's (ADR-7.2) nor one onto a removed or retired
    Entry."""
    return len(finding.rewrites) == 1 and not finding.choice


def _planned(read, edits: dict[str, list[tuple]], rewriter=rewrite
             ) -> tuple[list[str], dict[str, bytes], dict[str, bytes], str]:
    """A citation-rewrite plan (`renumber`, the LSP rename, `readdress`): each touched file's bytes before and after
    the exact-token rewriter (`rewrite`, or `rewrite_spans` for a span that may cross a line ending), and their unified
    diff, files in path order."""
    from ..migrations import migrate as migration

    touched = sorted(edits, key=lambda path: path.encode("utf-8", "surrogateescape"))
    before = {path: read(path) for path in touched}
    after = {path: rewriter(before[path], edits[path]) for path in touched}
    return touched, before, after, "".join(migration.unified(path, before[path], after[path]) for path in touched)


def _row_edit(judgement: naming_rows.NamesJudgement, name: str, by: str | None, entry_id: str) -> str | None:
    """The `next:` of `tessr retire --name` while the working tree's row still declares `name` (ADR-26.2.24.13): the
    one edit of the row the act leaves, which Tessera never makes, since a Meaning cell often quotes the name; None
    when no row of the working tree declares it."""
    declared = next((item for row in judgement.rows for item in row.names if item.name == name), None)
    if declared is None:
        return None
    at = f"{declared.path}:{declared.line}"
    if not declared.primary:
        return f'remove {name_in_next(name)} from the aliases of its row at {place_in_next(at)}'
    if by is not None:
        return f'write {name_in_next(by)} in place of {name_in_next(name)} as the name of its row at {place_in_next(at)}'
    return f'write another active name of {entry_id} in place of {name_in_next(name)} as the name of its row at {place_in_next(at)}'


def _keyed_prefixes(state: DesiredState) -> list[str]:
    """Every declared prefix, the registries' and the global registry's, in the order of their Registry keys."""
    declared = {key: registry.prefix for key, registry in state.registries.items()}
    if state.names is not None:
        declared[state.names.key] = state.names.prefix
    return [declared[key] for key in sorted(declared, key=lambda key: key.encode("utf-8"))]


def _check_pairs(pairs: list[tuple[str, str]]) -> None:
    """`renumber`'s pairs, refused `E-CLI-USAGE` before any read: two pairs with one `<from>`, or a
    `<from>` equal to its `<to>`, which renumbers nothing and names the confirmation it may mean."""
    seen: set[str] = set()
    for source, target in pairs:
        if source == target:
            raise fail("E-CLI-USAGE", source, "a pair to the same address renumbers nothing",
                       "a <to> other than <from>", f"{source}={target}",
                       f"if the section at {in_next(source, '<from>')} is the same section renamed: tessr fix confirm {operand(source)}")
        if source in seen:
            raise fail("E-CLI-USAGE", source, "two pairs name one <from>", "one pair per <from>", source,
                       f"keep the one pair that says where {in_next(source, '<from>')} went")
        seen.add(source)


def _citation_edits(rewrites: list[tuple[Citation, str]]) -> dict[str, list[tuple[int, int, int, str]]]:
    """The exact-token rewriter's edits of `rewrites` (each Citation, then the text it is rewritten to), by path."""
    edits: dict[str, list[tuple[int, int, int, str]]] = {}
    for citation, new in rewrites:
        edits.setdefault(citation.path, []).append((citation.line, citation.start, citation.end,
                                                    citation.replacement(new)))
    return edits


def _location(rewrite: tuple[Citation, str]) -> tuple[bytes, int, int]:
    """A rewrite's place in location order: path (UTF-8 bytes), line, column."""
    return rewrite[0].path.encode("utf-8", "surrogateescape"), rewrite[0].line, rewrite[0].column


def claim_next(claimed: str) -> str:
    """The `next` of a number the default branch states above this clone's ledger view (ADR-26.2.21): the fetch, then
    `claimed`, the claim of a number the fetch leaves above (`resolution.claim`, the Registry's storage its operand)."""
    return f"fetch the ledgers: {FETCH_NEXT}; if this notice stays, claim the number: {claimed}"


SUBMODULE = "160000 "
"""How the index's record of a submodule starts. `git mv` alone moves one: its `.gitmodules` and git directory name it too."""
SYNC_WRITES = ("ledgers", "grants", "bound", "relinks", "landing", "acts", "moves", "removed", "deleted_lines", "rewrites", "days", "links", "stale")
"""The lists of a sync's plan each of whose items the apply writes."""


def _endings_then(count: int, policy: bool, remote: str) -> str:
    """What follows the landing of a validation whose branch carries `count` drafted endings (ADR-34.2.11.7): their
    record on the Default branch, by `tessr sync`, or under `policy.draft = "all"` by the validation there, after
    the fetch from `remote` (ADR-26.2.24.2)."""
    if not count:
        return ""
    acts = "its drafted act" if count == 1 else f"its {count} drafted acts"
    return (f", then validate {acts} there: {landings.after_fetch(remote, STOP_PLAN)}" if policy
            else f", then record {acts} there: tessr sync")


def _writes(plan: dict[str, Any]) -> bool:
    """Whether the apply of a sync's plan writes anything (`SYNC_WRITES`)."""
    return any(plan.get(key) for key in SYNC_WRITES)


def _rewrites_json(rewrites: list[tuple[Citation, str]]) -> list[dict[str, Any]]:
    return [{"path": citation.path, "line": citation.line, "column": citation.column, "from": citation.address,
             "to": new} for citation, new in rewrites]


def _met(refused: OSError | Misplaced) -> str:
    """What stopped a write once a number was granted: the system, or a link put on its way since that was judged."""
    return refused.diagnostics[0].found if isinstance(refused, Misplaced) else said(refused)


def _unwritten(granted: str, location: str, what: str, expected: str, found: OSError | Misplaced | str) -> TesseraError:
    """A step sync could not make after the numbers `granted` names were granted (AC-275): they stay granted and
    recorded in the map, sync stops there, and the next run goes on (ADR-2.2)."""
    return fail("E-SYNC-CONFLICT", location, f"{what} after {granted} were granted; they stay granted and "
                "sync stops here", expected, found if isinstance(found, str) else _met(found),
                STOP_AGAIN if movesfile.VALIDATING.get() else SYNC_AGAIN)


def _undelivered(entry_id: str, path: str, data: bytes, refused: OSError | Misplaced, row: bool) -> TesseraError:
    """`E-MINT-WRITE` (ADR-2.2): a mint whose number was granted and whose Entry `data`, its file or its `row`, could not
    be written: no second mint writes it, so the refusal holds what to write by hand, its first line, in `expected`
    alone, as it is to be written: a title may hold the text of a command, which no `next:` repeats."""
    shown = visible(data.split(b"\n", 1)[0].decode("utf-8").rstrip("\r"))
    return fail(
        "E-MINT-WRITE", path, f"{entry_id} is granted, and {path} could not be written",
        f'in {path}, the row "{shown}"' if row else f'a file at {path} whose first line is "{shown}"', _met(refused),
        repair(f"fix the cause, then write the row expected above in {file_in_next(path)} by hand" if row
               else f"fix the cause, then write {file_in_next(path)} by hand with the first line expected above"))


def _section_left(line: str, moved: dict[str, str]) -> str:
    """The `section` line `line`, computed before a sync writes, with each stale Address the sync rewrites (`moved`)
    rewritten in its target's title."""
    old = "|".join(re.escape(token) for token in sorted(moved, key=len, reverse=True))
    kind, source, source_title, target, title, body = line.split("\t")
    title = re.sub(rf"(?<![A-Za-z0-9_-])({old})(?![A-Za-z0-9_-]|\.[A-Za-z0-9])", lambda found: moved[found[1]], title)
    return "\t".join([kind, source, source_title, target, title, body])


def _moves_conflict(line: int, source: str, target: str, verb: str = "renumber") -> TesseraError:
    """`renumber`'s refusal of a pair, or `confirm`'s of a confirmation, whose line would conflict with line `line` of
    the moves file: one address, title and body, another target."""
    return fail("E-MOVES-CONFLICT", movesfile.located(line), f"this line of the moves file moves {source} to another "
                "target; nothing is written", f"one target per section, as this {verb} says {target}",
                f"line {line} of {movesfile.MOVES_FILE}", movesfile.MOVES_NEXT + " first")


def _link_json(link: moving.LinkRewrite) -> dict[str, Any]:
    """A link destination sync rewrites (AC-276): the linking file, the link's line and column, the destination before
    and after."""
    return {"path": link.path, "line": link.line, "column": link.column, "from": link.before, "to": link.after}


class Landed(NamedTuple):
    """What recording the Default branch's drafted acts did (`Service._record_landed`, ADR-34.2.9): the acts it
    recorded, `{"registry", "line"}` each, the `relink` lines it recorded, and the findings of that tree's lines that
    kept a Registry's acts unrecorded (AC-456)."""

    acts: list[dict[str, Any]]
    relinks: list[dict[str, Any]]
    refused: list[dict[str, Any]]

    @property
    def wrote(self) -> bool:
        """Whether it wrote a Ledger: an act or a relink recorded."""
        return bool(self.acts or self.relinks)


@dataclass
class _Grant:
    """One grant of a sync: a draft (`kind` `draft`, `name` its Provisional id, `draft` where the tree states
    it) or a candidate an `adopt` line names (`kind` `adopt`, `name` the line's member, `candidate` as `adopt` records
    it); the moves file's lines naming it, which the sync consumes; a draft's title, and the bytes its row records (a
    draft file's, or its row's); `path`, the final path a draft file's grant recorded, None while no Ledger holds it."""

    registry: Registry
    kind: str
    name: str
    draft: drafts.Draft | None = None
    lines: list[int] = field(default_factory=list)
    candidate: adoption.Candidate | None = None
    title: str = ""
    source: bytes = b""
    provisional: str | None = None
    """The Provisional id of a drafted adoption's `draft` line (ADR-34.2.9), which the grant records in the `map`."""
    path: str | None = None
    kept: int | None = None
    """The number that a Ledger head this clone holds gave the draft, and that it keeps (ADR-2.2); None for none."""


@dataclass
class _Edits:
    """The rewrites that give drafts their final ids (`Service._grant_edits`): the edits by path, in the shape
    `rewrite` applies; each Citation rewritten and its new text; the paths citing each draft; the links rewritten,
    each attributed to its draft by its location; and each draft file's final path, by its path now."""

    edits: dict[str, list[tuple[int, int, int, str]]] = field(default_factory=dict)
    citations: list[tuple[Citation, str]] = field(default_factory=list)
    citing: dict[str, set[str]] = field(default_factory=dict)
    links: list[moving.LinkRewrite] = field(default_factory=list)
    linked: dict[tuple[str, int, int], str] = field(default_factory=dict)
    targets: dict[str, str] = field(default_factory=dict)
    days: list[dict[str, Any]] = field(default_factory=list)
    """Each grant day written on a draft's empty `granted` field line: `{"draft", "name", "day", "path",
    "line"}`, the path the entry has after the sync."""


@dataclass
class _Layout:
    """A sync's grants by registry, in key order then grant order; the moves file's lines each registry consumes
    granting nothing; each grant's final id, number and whether it is granted now, at the heads the layout read; and
    its rewrites and stale rewrites there."""

    allocator: Allocator
    """What the layout read the view of the ledgers with, for the caller to read it once."""
    grants: dict[str, list[_Grant]]
    known: list[dict[str, str]]
    """Each drafted adoption whose number the `map` already gives (ADR-2.2), `{"adopt", "id", "path"}`: a sync answers it
    and grants nothing."""
    consumed: dict[str, set[int]]
    finals: dict[str, list[tuple[str, int, bool]]]
    passed: dict[str, frozenset[int]]
    """The numbers the grants of each registry step over (`_passed`), as `finals` gives them."""
    edits: _Edits = field(default_factory=_Edits)
    stale: list[tuple[Citation, str]] = field(default_factory=list)

    @staticmethod
    def final_path(grant: _Grant, number: int) -> str:
        """The path an Entry has after the sync: a draft file at the path its grant recorded, else at the
        file-name template's rendering of its number, an adopted file at its own path, a row in its registry's file."""
        if grant.registry.is_file:
            return grant.registry.path
        if grant.kind == movesfile.ADOPT:
            return grant.candidate.path
        return grant.path or grant.registry.entry_path(number, grant.title)

    def gaps(self, counters: dict[str, int]) -> list[dict[str, Any]]:
        """Each run of numbers above a registry's counter on record and below the counter the sync leaves that no grant takes, a
        stated number having skipped them, those that a held head records aside (`passed`): `{"registry", "prefix", "from", "to"}`, the prefix the desired state
        the grants were numbered in declares, registries in key order, each one's runs ascending."""
        return [{"registry": key, "prefix": self.grants[key][0].registry.prefix, "from": first, "to": last}
                for key, finals in self.finals.items()
                for first, last in converge.skipped_runs(counters[key], [
                    *(number for _, number, fresh in finals if fresh), *self.passed[key]])]

    def drafted(self) -> list[tuple[_Grant, str, str]]:
        """Each draft grant, its final id and its final path."""
        return [(grant, final, self.final_path(grant, number)) for key, items in self.grants.items()
                for grant, (final, number, _) in zip(items, self.finals[key]) if grant.kind == movesfile.DRAFT]


def _creation_items(creating: naming_rows.Creation, judgement: naming_rows.NamesJudgement) -> list[dict[str, Any]]:
    """Each Entry the Global registry's first Ledger commit binds (ADR-23.2.6), as `adopt .tessera/registries.toml
    --plan` lists it, marked `"at": "creation"`, with its names' counts as the creation's message records them: a
    Registry by its key; a declaring row by its file and the line of the row of `judgement`, the working tree's, that
    declares its primary name, `"row"` null when that tree holds none."""
    out = []
    for row in creating.rows:
        path, _, key = row.locator.partition("#")
        names = [item.to_json() for item, bound in zip(creating.previews, creating.names) if bound.number == row.number]
        item = {"path": path, "id": creating.registry.entry_id(row.number), "number": row.number, "at": "creation",
                "names": names}
        if path == REGISTRIES_FILE:
            out.append({**item, "row": None, "registry": key})
            continue
        primary = names[0]["name"]
        line = next((declared.line for written in judgement.rows if written.path == path
                     for declared in written.names[:1] if declared.name == primary), None)
        out.append({**item, "row": line})
    return out


def _created_rows(creating: naming_rows.Creation | None, viewed: ledger.LedgerHead, state: DesiredState,
                  judgement: naming_rows.NamesJudgement, members: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
    """What a plan of `adopt <declaring file>[#<name>]…` lists of the Global registry's first Ledger commit
    (`creating`, ADR-23.2.6), and the members left for an act after it. A row the creation binds is one the tree
    accepts (`row_findings`, judged under `state` against the creation's head `viewed`) whose names it binds: each such
    row of a member is listed once, in member then line order, marked `"at": "creation"`, with each of its names'
    counts as the creation's message records them. A member is left when the row it names, the first writing the
    name, is not one, or, a declaring file named whole, when one of its rows holds a name nothing binds. With no
    creation, nothing is listed and every member is left."""
    if creating is None:
        return [], members
    previews = {item.name: item for item in creating.previews}
    numbers = {binding.number for binding in creating.names}
    refused = naming_rows.refused_rows(naming_rows.row_findings(state, judgement)[1])

    def made(row: naming_rows.DeclaringRow) -> bool:
        return (row.path, row.line) not in refused and all(
            viewed.binding(declared.name) is not None and viewed.binding(declared.name).number in numbers
            for declared in row.names)

    created: list[dict[str, Any]] = []
    left: list[str] = []
    listed: set[tuple[str, int]] = set()
    for member in members:
        path, mark, written = member.partition("#")
        rows = sorted((row for row in judgement.rows if row.path == path), key=lambda row: row.line)
        if mark:
            rows = [row for row in rows if any(declared.name == written for declared in row.names)][:1]
            if not rows or not made(rows[0]):
                left.append(member)
        elif any(viewed.binding(declared.name) is None for row in rows for declared in row.names):
            left.append(member)
        for row in rows:
            if not made(row) or (row.path, row.line) in listed:
                continue
            listed.add((row.path, row.line))
            number = viewed.binding(row.names[0].name).number
            created.append({"path": row.path, "row": row.line, "id": creating.registry.entry_id(number),
                            "number": number, "at": "creation",
                            "names": [previews[name].to_json() for name in dict.fromkeys(
                                declared.name for declared in row.names)]})
    return created, left


def _declaring_rows(viewed: ledger.LedgerHead, judgement: naming_rows.NamesJudgement, members: list[str]
                    ) -> list[tuple[str, naming_rows.DeclaringRow]]:
    """The declaring rows an `adopt` of the global registry's names acts on, each with the member that names
    it: `<file>#<name>`, the row of `<file>` whose name or aliases cell holds `<name>` (`E-ADOPT-MISSING` when none
    does); a declaring file named whole, every row of it holding a name no ledger row binds, in file order
    (`E-ADOPT-KNOWN` when none does)."""
    out = []
    for member in members:
        path, mark, written = member.partition("#")
        if not mark:
            rows = sorted((row for row in judgement.rows if row.path == path
                           and any(viewed.binding(declared.name) is None for declared in row.names)),
                          key=lambda row: row.line)
            if not rows:
                raise fail("E-ADOPT-KNOWN", path, f"every name of the rows of {path} is bound",
                           "a row holding a name no ledger row binds", "every name bound",
                           "nothing to do: the file's names are bound")
            out += [(f"{path}#{row.names[0].name}", row) for row in rows]
            continue
        row = next((row for row in judgement.rows if row.path == path
                    and any(declared.name == written for declared in row.names)), None)
        if row is None:
            raise fail("E-ADOPT-MISSING", member, "no declaring row writes this name",
                       f"a row of {path} whose name or aliases cell holds {literal(written)}", "no such row",
                       "name a row as <declaring file>#<one of its names>")
        out.append((member, row))
    return out


def _day_edits(registry: Registry, draft: drafts.Draft, piece: bytes, day: str
               ) -> list[tuple[int, int, int, str, str]]:
    """The edits that write `day` on a draft's empty `granted` field lines, `piece` its bytes (a draft file,
    or its row): for each `granted` field of the shape, its first field line when nothing follows the label, the rest
    of the line replaced by one space and the day, as `mint` writes it; a line holding a value is the author's. Each is
    (line of the file, start, end, replacement, field name)."""
    names = [rule.name for rule in registry.shape.fields if rule.value == GRANTED] if registry.shape is not None else []
    if not names:
        return []
    shift = draft.row.line - 1 if draft.row is not None else 0
    lines = split_lines(piece)
    first: dict[str, FieldLine] = {}
    for found in fields_of(outline(piece, registry.form, row=registry.is_file), names):
        first.setdefault(found.name, found)
    out = []
    for name, found in first.items():
        if not found.block:
            continue
        text = lines[found.line - 1].text
        start = text.index(f"**{name}:**") + len(f"**{name}:**")
        out.append((found.line + shift, start, len(text), f" {day}", name))
    return out


def _granted_locator(layout: _Layout, grant: _Grant, final: str, number: int) -> str:
    """The place the Ledger row of a grant records: a candidate's own, a draft row's `#<final id>`, or a draft file's final
    path."""
    if grant.kind == movesfile.ADOPT:
        return grant.candidate.locator
    return rowform.LOCATOR_MARK + final if grant.registry.is_file \
        else grant.registry.locator(layout.final_path(grant, number))


def _draft_taken(layout: _Layout, items: list[_Grant], numbered: list[tuple[str, int, bool]]
                 ) -> Callable[[Taken], TesseraError]:
    """The validation's refusal of a grant of `items` whose place another Entry holds, `E-DRAFT-CONFLICT` (ADR-2.2, *A
    place holds one Entry*)."""

    def refused(found: Taken) -> TesseraError:
        placed = [grant for grant, (final, number, _) in zip(items, numbered)
                  if _granted_locator(layout, grant, final, number) == found.row.locator]
        grant = placed[-1]
        registry, owner_id = grant.registry, grant.registry.entry_id(found.holder.number)
        path = registry.repo_path(found.row.locator)
        if found.beside:
            return adoption.place_twice(registry, path, registry.repo_path(found.holder.locator))
        if grant.kind == movesfile.ADOPT:
            return TesseraError(movesfile.taken_draft(registry, grant.name, owner_id, grant.provisional or grant.name,
                                                      min(grant.lines), grant.name))
        return fail("E-DRAFT-CONFLICT", grant.draft.path, f"{owner_id} holds {path}, the final path of {grant.name}, in the "
                    f"ledger; nothing of {registry.key} is granted", f"a place no entry of {registry.key} holds", owner_id,
                    "to give this draft a number of its own, change the title in its first line, then grant it: tessr sync")
    return refused


def _claimed(grants: list[_Grant]) -> frozenset[int]:
    """The numbers that `grants` take of themselves, none that the counter gives: those their candidates state, and those
    their drafts keep (`_keeping`)."""
    return frozenset(number for grant in grants for number in (
        grant.candidate.number if grant.candidate is not None else None, grant.kept) if number is not None)


def _keeping(allocator: Allocator, registry: Registry, grants: list[_Grant], head: ledger.LedgerHead) -> None:
    """Give each draft of `grants` that a Ledger head this clone holds granted the number it had there (`_Grant.kept`,
    ADR-2.2): but one that `head` records, that a floor covers or that another of `grants` takes."""
    for grant in grants:
        grant.kept = None
    drafted = [(grant, grant.name if grant.kind == movesfile.DRAFT else grant.provisional) for grant in grants
               if (grant.candidate is None or grant.candidate.number is None)
               and drafts.given(head, grant.name, None, registry.declared_form) is None]
    held = allocator.held(registry, head, whole=True) if drafted else Held()
    if not held.heads:
        return
    recorded, floor = head.by_number(), allocator.floors(allocator.listed()).get(registry.prefix)
    for grant, provisional in drafted:
        number = held.drafted(provisional, registry.declared_form) if provisional is not None else None
        if number is not None and number not in recorded and number not in _claimed(grants) \
                and (floor is None or number > floor.counter):
            grant.kept = number


def _stating(allocator: Allocator, registry: Registry, candidates: list[adoption.Candidate],
             head: ledger.LedgerHead | None) -> Held:
    """The held heads an adoption of `candidates` on `head` is judged against (ADR-2.2): every one where a candidate states
    a number that `head` does not record."""
    recorded = head.by_number() if head is not None else {}
    return allocator.held(registry, head, whole=any(
        candidate.number is not None and candidate.number not in recorded for candidate in candidates))


def _passed(allocator: Allocator, registry: Registry, grants: list[_Grant], numbered: list[tuple[str, int, bool]],
            head: ledger.LedgerHead) -> frozenset[int]:
    """The numbers that `grants`, given `numbered` on `head`, step over (`Allocator.passed`)."""
    claimed = _claimed(grants)
    given = [number for _, number, fresh in numbered if fresh and number not in claimed]
    return allocator.passed(registry, head, given, allocator.drafts_start(registry, head, claimed)) if given \
        else frozenset()


_TEMPORARY = re.compile(r"(?:^|/)\.[^/]*\.\d+\.\d+\.tmp$")
"""The temporary file of a write (`runtime.temporary_name`), which a killed process leaves and no commit takes."""
_FINAL_ID = re.compile(rb"(?<![A-Za-z0-9_-])[A-Z][A-Z0-9]*-[0-9]+(?![A-Za-z0-9_-])")


def _destinations(data: bytes) -> list[tuple[int, int]]:
    """Where the destination of each link of the markdown file `data` stands, in bytes, in order."""
    lines = {line.number: line for line in split_lines(data)}
    return sorted({(line.start + byte_offset(data[line.start:line.end], link.destination_start),
                    line.start + byte_offset(data[line.start:line.end], link.destination_end))
                   for link in markdown_links(data) for line in [lines[link.destination_line]]})


def _tokens(data: bytes) -> set[bytes]:
    """Every final id written in `data`, wherever it stands."""
    return set(_FINAL_ID.findall(data))


def _recorded_path(registry: Registry, head: ledger.LedgerHead, number: int) -> str | None:
    """The path `head`'s row of `number` records in a directory registry, where a draft granted already goes whatever its
    title says now (ADR-2.2); None where no row records a file."""
    row = head.row(number)
    return None if row is None or registry.is_file or row.locator.startswith(rowform.LOCATOR_MARK) \
        else registry.repo_path(row.locator)


def _numbered(allocator: Allocator, registry: Registry, grants: list[_Grant], head: ledger.LedgerHead
              ) -> list[tuple[str, int, bool]]:
    """Each grant's final id and number against `head`, in grant order, and whether this sync grants it: a draft the
    head's map records keeps its id, and its path (`_Grant.path`); a candidate whose name or row states a number keeps it wherever its line sits, as
    `adopt` gives it; a draft that a Ledger head this clone holds granted keeps the number it had there (`_keeping`); every
    other grant takes the next number above the counter and those the others take (`Allocator.numbers`, ADR-2.2)."""
    _keeping(allocator, registry, grants, head)
    numbers: Iterator[int] | None = None
    kept, out = allocator.kept(head), []
    for grant in grants:
        grant.path = None
        recorded = drafts.given(head, grant.name, None, registry.declared_form) if grant.kind == movesfile.DRAFT else None
        if recorded is not None:
            grant.path = _recorded_path(registry, head, parse_address(recorded).number)
            out.append((recorded, parse_address(recorded).number, False))
            continue
        if grant.kind == movesfile.ADOPT and grant.candidate.locator in kept:
            number = kept[grant.candidate.locator]
            out.append((registry.entry_id(number), number, False))
            continue
        if grant.candidate is not None and grant.candidate.number is not None:
            number = grant.candidate.number
        else:
            claimed = _claimed(grants)
            numbers = numbers or allocator.numbers(registry, head, claimed, allocator.drafts_start(registry, head, claimed))
            number = grant.kept if grant.kept is not None else next(numbers)
        out.append((registry.entry_id(number), number, True))
    return out


def _draft_source(root: Path, draft: drafts.Draft) -> tuple[bytes, str]:
    """A draft file's bytes on the disk and the title its first line gives, `E-SYNC-CONFLICT` when that line no longer
    carries its Provisional id: found before any grant, so nothing is granted in any registry."""
    data = clonefiles.content(root / draft.path)
    title = drafts.file_title(draft.written, data)
    if title is None:
        lead = f"# {draft.written}"
        raise fail("E-SYNC-CONFLICT", draft.path, "the id line no longer carries the provisional id; nothing is granted",
                   f"a first line starting with `{lead}`", data.split(b"\n", 1)[0].decode("utf-8", "replace").rstrip("\r")[:80],
                   f'restore the first line "{lead} — <title>", then sync again: tessr sync')
    return data, title


def _address_forms(registry: Registry) -> list[dict[str, Any]]:
    """The address forms a registry serves (UGD-21): its entry ids, then the segments of its default form or of
    each declared label rule; a table row has no address inside it."""
    forms: list[dict[str, Any]] = [{"form": "id"}]
    if registry.is_file and registry.rows.on == rowform.TABLE:
        return forms
    if registry.form is None:
        return forms + [{"form": "default"}]
    return forms + [{"form": "label", **rule.to_json()} for rule in registry.form.labels]


def _declared(registry: Registry | GlobalRegistry) -> dict[str, Any]:
    """What a Registry declares that a reader of its entries reads (`kinds`' `declared`, ADR-30.2.1, RUL-198): its
    Registry form, `file_name` its file-name template for a Directory registry and `rows` its Row form for a File
    registry, each `null` for the other, the Global registry's `rows` the table column of its names and of their
    aliases; its Entry shape's `headings`, its
    `sections`, each with its `label`, `title` and `required`, and its `fields`, each with its `name`, `value`,
    `values`, `cites` and `required`, an undeclared shape reading as the open one with none of either; and
    `cite_policy`, the one key of its declaration the Citation grammar reads that this build declares (ADR-4.2), as
    declared or its default; and `former`, its former prefixes (ADR-1.2) in byte order, which a reader of an exported
    file rewrites a span by as the clone does (ADR-30.2.6)."""
    former = sorted(registry.former, key=lambda prefix: prefix.encode("utf-8"))
    if isinstance(registry, GlobalRegistry):
        return {"file_name": None, "rows": {"on": rowform.TABLE, "column": registry.column, "aliases": registry.aliases},
                "headings": HEADINGS_OPEN, "sections": [], "fields": [], "cite_policy": registry.cite_policy,
                "former": former}
    rows, shape = registry.rows, registry.shape
    return {"file_name": None if registry.is_file else registry.template.source,
            "rows": None if rows is None else {"on": rows.on, "level": rows.level, "syntax": rows.syntax,
                                               "column": rows.column, "key": rows.key,
                                               "title_column": rows.title_column},
            "headings": shape.headings if shape is not None else HEADINGS_OPEN,
            "sections": [{"label": rule.label, "title": rule.title, "required": rule.required}
                         for rule in (shape.sections if shape is not None else ())],
            "fields": [{"name": rule.name, "value": rule.value, "values": list(rule.values),
                        "cites": list(rule.cites), "required": rule.required}
                       for rule in (shape.fields if shape is not None else ())],
            "cite_policy": registry.cite_policy, "former": former}


def _declarations(state: DesiredState) -> list[dict[str, Any]]:
    """Each Registry `state` declares, the Global registry last, with what a query of `find` is read against: its
    key, prefix, title and declarations, as `kinds` lists them, and no counter, so that reading them reads no
    Ledger."""
    rows = [{"registry": key, "prefix": registry.prefix, "title": registry.title, "declared": _declared(registry)}
            for key, registry in sorted(state.registries.items())]
    if state.names is not None:
        rows.append({"registry": state.names.key, "prefix": state.names.prefix, "title": state.names.title,
                     "declared": _declared(state.names), "global": True})
    return rows


def _proposed_path(propose: Any) -> str:
    """The path of a `check --propose` request, refused `E-CLI-USAGE` unless it is a repository-relative
    POSIX path of the working tree, not under `.git`, carried with its proposed text."""
    path = propose.get("path") if isinstance(propose, dict) else None
    text = propose.get("text") if isinstance(propose, dict) else None
    parts = path.split("/") if isinstance(path, str) else []
    why = None
    if not isinstance(path, str) or not isinstance(text, str):
        why = "no path and text"
    elif path == "" or path.startswith("/") or "\\" in path or any(part in ("", ".", "..") for part in parts):
        why = "a path outside the working tree, or not relative to the repository root"
    elif parts[0] == ".git":
        why = "a path under .git"
    if why is not None:
        raise fail("E-CLI-USAGE", "--propose", "a proposed write names one file of the working tree",
                   "a path relative to the repository root, not under .git, and the proposed bytes as UTF-8 text",
                   why, "pass --propose <path relative to the repository root> with the bytes on standard input")
    return path


def _buffers(overlay: dict[str, str] | None) -> dict[str, bytes]:
    """Editor buffers as the API carries them (repository path -> text) as bytes."""
    return {str(path): str(text).encode("utf-8") for path, text in (overlay or {}).items()}


def _reset_includes(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise fail("E-CLI-USAGE", "include", "include is a list of commit names", "a list of SHAs", sent(value),
                   "pass --include <sha> once per commit")
    return tuple(value)


def _reset_floor(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise fail("E-CLI-USAGE", "floor", "the floor is a number", "an integer >= 0", sent(value),
                   "pass --floor <n>")
    return value


def _reset_unknown(value: Any) -> str | None:
    if value not in (None, "released"):
        raise fail("E-CLI-USAGE", "unknown", "unknown numbers are only ever released", '"released"', sent(value),
                   "pass --unknown released")
    return value


def _foreign_token(graph: briefing.Graph, path: str, line: int, column: int) -> ForeignCitation | None:
    """The foreign Citation at a position whose scope the configuration declares (ADR-33.2.5), None off one."""
    return next((item for item in graph.table.foreign if item.path == path and item.line == line
                 and item.start <= column < item.end and item.scope in graph.state.scopes), None)


def _units(units: Any) -> str:
    value = navigation.UTF16 if units is None else str(units)
    if value not in navigation.UNITS:
        raise fail("E-CLI-USAGE", "units", "unknown column unit", " or ".join(navigation.UNITS), f'"{value}"',
                   "send utf-16 or utf-32")
    return value


def _occupied(paths: list[str]) -> TesseraError:
    """`move` or migrate pair 3 would write onto paths the working tree already holds, or two moves render one path
    (UGD-7.1)."""
    listed = ", ".join(paths)
    return fail("E-MIGRATE-TARGET", listed, "the plan would write onto paths the working tree already holds",
                "free target paths", listed, "choose another target or move what is there, then plan again")


CHECK_LINKS = "check_links"
CITE_POLICY = "cite_policy"
WARM_GIT_FILES = ("index", "shallow", "info/grafts", "objects/info/alternates")


def _nothing() -> None:
    """A prompt's own build of a title table, or read of the Global registry's creation, pauses for nothing."""


HINT_CREATION = "creation"
"""The Derived index record the Prompt hint's background build writes once it read the Global registry's creation for
a key (`_creation_key`): every record that creation reads is then in the index, so a prompt reads it on its own path
(ADR-22.2.4)."""


def _creation_key(git: Git, state: DesiredState, view: checking.LedgerView, coordinate: dict[str, Any]
                  ) -> dict[str, Any]:
    """What the Global registry's creation on a judged tree is computed from (`naming.creation`): the tree's stamp
    (`checking.stamp`, two equal stamps two equal judgements), the Default branch's commit, the Global prefix's floor,
    the configuration's bytes and the object view, whose history the creation reads."""
    return {"stamp": coordinate, "default": state.coordinate, "floor": view.floors.get(state.names.prefix),
            "configuration": hashlib.sha256(state.source or b"").hexdigest(),
            "view": git.view().digest}


def _unread() -> None:
    """The Global registry's creation as a hint holds it while it is not read (ADR-22.2.4): none."""
    return None


def _waiting(refused: dict[str, TesseraError]) -> converge.Waiting | None:
    """The refusal of the missing ledgers among those of a convergence (`_converged`), one for them all."""
    return next((refusal for refusal in refused.values() if isinstance(refusal, converge.Waiting)), None)


def _refusal(refused: dict[str, TesseraError]) -> TesseraError:
    """The refusals of a convergence as one, each once, with what the first that holds more than findings adds."""
    found = _single(list(dict.fromkeys(diagnostic for refusal in refused.values() for diagnostic in refusal.diagnostics)))
    fuller = next((refusal for refusal in refused.values() if refusal.extra), None)
    return found if fuller is None else TesseraError(found.diagnostics if found.is_list else found.diagnostics[0],
                                                     fuller.extra, fuller.listing)


class _Moved(Exception):
    """A convergence's own fetch moved the default branch past the commit it began at, before it wrote anything."""


def _landed_beside(refused: TesseraError, actions: list[converge.Action]) -> TesseraError:
    """`refused`, the `E-ALLOC-ABSENT` of a convergence that wrote `actions` first, its message ending with what landed, as a
    push of several ledgers says it (`allocator.Landing.refuse`): the ledgers in key order, the floors, the witness."""
    records = [action.detail for action in actions if action.kind == converge.RECORDS]
    landed = [*in_key_order({action.registry for action in actions if action.kind not in ("create-directory", converge.RECORDS)}),
              *(f"floor {item['prefix']} at {item['counter']}" for item in records if "prefix" in item),
              *("the clear's witness" for item in records if "prefix" not in item)]
    if not landed:
        return refused
    said = [replace(item, message=f"{item.message}; already landed: {', '.join(landed)}") if item.code == "E-ALLOC-ABSENT"
            else item for item in refused.diagnostics]
    return TesseraError(said if refused.is_list else said[0], refused.extra, refused.listing)


def _noticed(answer: dict[str, Any], waiting: converge.Waiting | None) -> dict[str, Any]:
    """`init`'s answer, and the registries whose Ledger waits (ADR-2.2)."""
    if waiting is None:
        return answer
    diagnostic = waiting.diagnostics[0]
    return {**answer, "waiting": waiting.keys, "notice": diagnostic.to_json(),
            "next": answer["next"] if answer["next"] is not None else diagnostic.next}


class _Landings:
    """What landed on `state`'s default branch, as the last fetch, or the plan's read of the remote, left it
    (`granting.Landings`): `state` is the configuration the run began with, and the branch may be ahead of it."""

    def __init__(self, git: Git, index: DerivedIndex, state: DesiredState):
        self.git, self.index, self.state = git, index, state
        self._found: dict[tuple[str, str], LandedNumbers] = {}
        self._files: dict[str, Files] = {}
        self._tip: str | None = None

    def moved(self, tip: str | None = None) -> None:
        self._tip = tip

    def of(self, key: str) -> LandedNumbers | None:
        registry = self.state.registries.get(key)
        if registry is None:
            return None
        if self._tip is None:
            self._tip = self.git.resolve(source_ref(self.state.default_branch, self.state.remote))
        if self._tip is None:
            return None
        found = self._found.get((self._tip, key))
        if found is None:
            with leftout.giving():
                found = self._found[self._tip, key] = converge.landed(self.git, self.index, self.state, registry,
                                                                      self._tip)
        return found

    def cut(self) -> str | None:
        return None if self._tip is None else history_cut(self.git, self._tip, self.state.horizon)

    def removals(self, key: str, numbers: Collection[int]) -> dict[int, Removal]:
        registry, landed = self.state.registries.get(key), self.of(key)
        if registry is None or landed is None:
            return {}
        if registry.is_file:
            return converge.removed_rows_of(self.git, self.index, registry, landed.tip, landed.gone.intersection(numbers))
        found = {number: landed.documents[number] for number in numbers if number in landed.documents}
        reused = {number: commit for number, commit in registry.reused if number in numbers and number not in found}
        read = {number: converge.reused_document(self.git, registry, number, commit) for number, commit in reused.items()}
        return {**found, **{number: document for number, document in read.items() if document is not None}}

    def removal(self, key: str, head: ledger.LedgerHead | None, number: int) -> Removal | None:
        registry, landed = self.state.registries.get(key), self.of(key)
        row = head.row(number) if head is not None else None
        if registry is None or row is not None and (row.state != ledger.REMOVED or registry.is_temporary):
            return None
        if row is not None:
            removals = recorded_removals(self.git, head.commit, self.index) if head.commit else {}
            return Removal(removals.get(number) or row.removed_by or "", row.locator, row.blob)
        if landed is not None and number in landed.stated:
            return None
        return self.removals(key, (number,)).get(number)

    def files(self, key: str) -> Files:
        registry, landed = self.state.registries.get(key), self.of(key)
        if registry is None or registry.is_file:
            return landed.names if landed is not None else {}
        if key not in self._files:
            self._files[key] = {place: (OUT, held[1]) for place, held in worktree_names(
                Path(self.git.worktree), registry, converge.inner_storages(self.state, registry)).items()}
        return {**self._files[key], **(landed.names if landed is not None else {})}

    def refusal(self, key: str, counter: int, number: int, granted: str | None = None) -> TesseraError:
        """Its `next:` puts the condition first, since nothing in the clone tells a number written by hand from a grant
        the Ledger lost: `tessr explain` says how to know, then what a record written by hand takes: the claim
        (ADR-26.2.21); its number given back, where the act was granted that very one (`_given_back`); or `reused` where
        the file is gone."""
        registry, found = self.state.registries[key], self.of(key)
        entry, branch = registry.entry_id(number), self.state.default_ref
        if number not in found.stated and number not in found.removed:
            return self._held_since(registry, found, number)
        added = converge.added_by(self.git, self.index, self.state, registry, number, found.tip)
        if number in found.removed:
            written = adoption.removed_ways(registry, number, found.removed[number], found.documents[number])
        elif granted is not None:
            written = self._given_back(registry, found, number, granted)
        else:
            claimed = resolution.claim(self.git, self.index, replace(self.state, coordinate=found.tip), {key: {number}},
                                       [registry.path])
            written = f"if it is a record written by hand, claim it: {claimed}"
        again = registry.entry_id(next(following(counter, registry.reused_numbers)))
        return fail("E-ALLOC-LANDED", ledger.ledger_ref(key),
                    f"{entry} landed on {branch} at {added[:12]}, above the ledger's counter {counter}: it was written by "
                    f"hand, or the ledger lost its grant and {again} may be given already" if number > counter else
                    f"{entry} landed on {branch} at {added[:12]}, in {self._landed_at(registry, found, number)}, and no "
                    "ledger entry holds it: it is that document's number",
                    f"no number of {key} on {branch} above {counter}" if number > counter else
                    f"a number {branch} states in no other document", entry,
                    f"if tessr gave {entry}, if it is a mistake or if you do not know: tessr explain E-ALLOC-LANDED; "
                    f"{written}")

    def _held_since(self, registry: Registry, found: LandedNumbers, number: int) -> TesseraError:
        """`E-ALLOC-LANDED` of a number just given that the name of a file which landed meanwhile holds, unread by the
        declaration: nobody has it, and the next grant passes over it."""
        entry, branch = registry.entry_id(number), self.state.default_ref
        path = registry.repo_path(min((place for place, held in found.names.items() if held is not None and held[1] == number),
                                      key=lambda place: place.encode("utf-8", "surrogateescape")))
        return fail("E-ALLOC-LANDED", ledger.ledger_ref(registry.key),
                    f"{path} landed on {branch} and holds {entry} in its name, so this act does not give it",
                    f"a number that no name on {branch} holds", entry, "run the command again: it takes the next number")

    @staticmethod
    def _landed_at(registry: Registry, found: LandedNumbers, number: int) -> str:
        """The document in which the default branch states `number`, the first in byte order of several."""
        return registry.repo_path(min(found.stated[number], key=lambda place: place.encode("utf-8", "surrogateescape")))

    def _given_back(self, registry: Registry, found: LandedNumbers, number: int, granted: str) -> str:
        """What gives `number` to the document that landed under it, after an act was granted it at `granted` (ADR-2.2,
        *The number then goes to the document that landed*): the relink that records it there, the merge that brings the
        file first; the merge alone where the Ledger records that very place."""
        entry = registry.entry_id(number)
        brought = partial(resolution.brought, self.git, self.index, replace(self.state, coordinate=found.tip),
                          {registry.key: {number}})
        if granted in found.stated[number]:
            return f"if it is a record written by hand, {entry} is its number: {brought(f'tessr resolve {entry}')}"
        relink = suggested("tessr relink", [entry, self._landed_at(registry, found, number)], "--now")
        return f"if it is a record written by hand, give it its number: {brought(relink)}"


def _judged_again(run: Callable[..., T]) -> Callable[..., T]:
    """`run`, a command that reads the remote before it writes, run a second time where it is refused `E-ALLOC-LANDED`
    before a second read (`LandedAbove.settled`)."""
    @wraps(run)
    def judged(*args: Any, **kwargs: Any) -> T:
        try:
            return run(*args, **kwargs)
        except LandedAbove as refused:
            if refused.settled:
                raise
            return run(*args, **kwargs)

    return judged


@contextmanager
def _asking(asks: bool, returning: bool = True) -> Iterator[None]:
    """With `asks`, and for the second one with `returning`, the refusal of a Ledger that is missing (`converge.Waiting`) or gone (`allocator.Gone`), its answer
    holding what a terminal is asked in its place: `question`, and what a `y` speaks for (`asked`)."""
    try:
        yield
    except (converge.Waiting, Gone) as refused:
        if asks and refused.question is not None and (returning or isinstance(refused, converge.Waiting)):
            refused.extra = {"question": refused.question, **refused.asked()}
        raise


VALIDATION_WORD: ContextVar[converge.Word] = ContextVar("tessr_validation_word", default=NO_WORD)
"""The word a validation carries to the sync it runs, about the missing ledgers it writes in (ADR-2.2). `tessr sync`
alone takes none, so it starts no Ledger."""


@contextmanager
def _validating_on(word: converge.Word) -> Iterator[None]:
    token = VALIDATION_WORD.set(word)
    try:
        yield
    finally:
        VALIDATION_WORD.reset(token)


def _would_ask(plan: Callable[[converge.Word], T]) -> tuple[T, dict[str, str]]:
    """What `plan` answers of a run whose every question is answered `y`, and those questions as `asks`, one a line, in
    the order they are asked: a Ledger that is gone comes before one never started. It writes nothing."""
    word, asked = NO_WORD, []
    while True:
        try:
            return plan(word), {"asks": "\n".join(map(visible, asked))} if asked else {}
        except (converge.Waiting, Gone) as refused:
            if refused.question is None or refused.answered(word) == word:
                raise
            word = refused.answered(word)
            asked += refused.words


def _relink_drafted_next(identifier: str, path: str) -> str:
    """The `next:` of `E-RELINK-BOUND` (ADR-34.2.9): the command without `--now`."""
    return f"relink it without --now, and land its line with the move: {suggested('tessr relink', [identifier, path])}"


def _spelled(address: str, read_by: tuple[DesiredState, ...], to: DesiredState) -> str:
    """`address` with the prefix that `to` declares for its Ledger, found by the first of `read_by` that declares its
    prefix (ADR-5.2: the working tree's configuration, else the Default branch's); as it is where none does, or where `to`
    declares no such Ledger."""
    def prefixes(state: DesiredState) -> dict[str, str]:
        return {held.prefix: held.key for held in (*state.registries.values(), *([state.names] if state.names else []))}

    prefix = parsed.prefix if (parsed := parse_address(address)) is not None else None
    key = next((held[prefix] for held in map(prefixes, read_by) if prefix in held), None)
    spelled = next((mine for mine, its in prefixes(to).items() if its == key), None)
    return address if key is None or spelled is None else spelled + address[len(prefix):]


def _by_key(refs: dict[str, str], namespace: str) -> dict[str, str]:
    """The Ledger heads of `refs`, refs under `namespace` by full name, by key."""
    return {name[len(namespace):]: oid for name, oid in refs.items() if name.startswith(namespace)}


def _put_back_json(absent: Iterable[Absent]) -> list[dict[str, str]]:
    return [{"registry": item.registry, "ledger": item.head} for item in absent]


def _prefixes(state: DesiredState, keys: frozenset[str]) -> frozenset[str]:
    """Every prefix, former ones included, of the registries `keys`, the Global registry among them."""
    declared = [*state.registries.values(), *([state.names] if state.names is not None else [])]
    return frozenset(prefix for registry in declared if registry.key in keys
                     for prefix in (registry.prefix, *registry.former))


def _held(held: naming_rows.Creation | TesseraError) -> Callable[[], naming_rows.Creation]:
    """`held`, a creation read, as `checking.project` reads it: the creation, or its refusal raised again."""

    def read() -> naming_rows.Creation:
        if isinstance(held, TesseraError):
            raise held.with_traceback(None)
        return held

    return read


class WorktreeReading(NamedTuple):
    """What a name act reads of the working tree (ADR-23.2.4, UGD-7.1): the tree and the configuration `check --tree
    worktree` selects for it, with the form of that selection; a mint's and a name retirement's previews, a release's
    guard, its plans and their staged verdicts read these, and only the names record comes from the desired state's
    ledger."""

    tree: Tree
    judging: DesiredState
    form: Any


class Warm(NamedTuple):
    """The warm graph's slot (AC-225): the key, the graph and the reach its build returned, and the coordinate
    that build read (`read` false where it read none); and what was not read for the graph since (`leftout.share`)."""

    key: bytes
    graph: briefing.Graph | None
    reach: checking.Reach
    read: bool
    coordinate: str | None
    left: leftout.Left


def _lstat_mode(full: bytes) -> int:
    """The mode of what the disk holds at a path, a link itself and not its target; 0 where it holds nothing."""
    try:
        return os.lstat(full).st_mode if not is_root() else clonefiles.standing(full)
    except (FileNotFoundError, NotADirectoryError):
        return 0


def _keyed(digest: Any, tag: bytes, data: bytes) -> None:
    """One item of the warm graph's key: its fixed tag, its length and its bytes (ADR-25.2.10)."""
    digest.update(tag + b"\0" + len(data).to_bytes(8, "big") + data)


def _stores(root: Path) -> list[tuple[bytes, Path, tuple[bytes, bytes], bool]]:
    """The listing of the Scope stores' directory (ADR-25.2.10): each directory `<scope>.git` under `root`, in name
    order (UTF-8 bytes), with its name, its path, its `HEAD`'s key item (`_disk_item`: its bytes, or its absence) and
    whether it holds a `HEAD` file, as `scopes.opened` tests it: the build reads no store that does not, and no git
    process of the key runs in one."""
    names = sorted(os.fsencode(name) for name in clonefiles.names(root)
                   if len(name) > len(".git") and name.endswith(".git") and clonefiles.is_folder(root / name))
    found = []
    for name in names:
        path = root / os.fsdecode(name)
        head = path / "HEAD"
        found.append((name, path, _disk_item(os.fsencode(head)), clonefiles.is_file(head)))
    return found


def _disk_item(full: bytes) -> tuple[bytes, bytes]:
    """The key's item for a path the disk is read at: a file's bytes, a link's target, its absence, or the kind of
    anything else (a directory where an embedded repository stands)."""
    mode = _lstat_mode(full)
    try:
        if stat.S_ISLNK(mode):
            return b"link", os.fsencode(clonefiles.target(full))
        if stat.S_ISREG(mode):
            data = clonefiles.read_regular(os.fsdecode(full))
            return (b"other", b"replaced since") if data is None else (b"file", data)
    except (FileNotFoundError, NotADirectoryError):
        return b"absent", b""
    except IsADirectoryError:
        return b"other", b"%o" % stat.S_IFDIR
    return (b"absent", b"") if mode == 0 else (b"other", b"%o" % stat.S_IFMT(mode))


def _named_item(worktree: Path, path: str) -> tuple[bytes, bytes]:
    """The key's item for `path`, a file that Tessera names itself: its bytes, or its absence, or that a link keeps it from
    being read, and nothing of what the link's end holds (ADR-39.2.2)."""
    if ownfiles.leads_out(worktree, path):
        return b"refused", b""
    try:
        data = ownfiles.held(worktree, path)
    except ownfiles.LeadsOut:
        return b"refused", b""
    return (b"absent", b"") if data is None else (b"file", data)


def _view_namespaces(remote: str) -> dict[str, str]:
    """Where a clone holds its view of `remote` (ADR-26.2.7): the ledgers, the reset refs and the floors, as fetched."""
    return {"ledgers": f"refs/tessera/fetched/{remote}/", "resets": f"{ledger.FETCHED_RESET_PREFIX}{remote}/",
            "floors": f"{ledger.FETCHED_FLOOR_PREFIX}{remote}/"}


def _tracking(remote: str, branch: str) -> str:
    """The default branch's remote-tracking ref."""
    return f"refs/remotes/{remote}/{branch}"


def _unreached(remote: str, what: str, result: Any, again: str) -> TesseraError:
    """`E-ALLOC-REMOTE` for a fetch or a read of `remote` that failed, its `next:` naming `again`, the command to run
    once the remote answers."""
    return fail("E-ALLOC-REMOTE", remote, what, "a reachable remote that serves its default branch and refs/tessera/*",
                result.stderr.decode("utf-8", "replace").strip() or "no output from git",
                f"check that this clone reaches the remote: git ls-remote {operand(remote)}; once it answers, run it again: {again}")


@dataclass(frozen=True)
class FetchRead:
    """What a fetch of the Coordinate's remote moved, or what a plan's read of it found (ADR-26.2.7): the remote and
    the default branch it located, each ref of the view `held` before and `now` after by kind, and the default branch's
    commit `before` and `after`. It is read before any configuration is (RUL-208), so its answer (`answer`) lists the
    registries of the configuration read after it."""

    remote: str
    branch: str
    held: dict[str, dict[str, str]]
    now: dict[str, dict[str, str]]
    before: str | None
    after: str | None
    extra: dict[str, Any] = field(default_factory=dict)
    """What the answer carries beside the moves: the repair of the fetch lines (`fetch`), a plan's `"read": true`."""
    returned: tuple[Absent, ...] = ()
    """The ledgers that were gone and that a person's word puts back: written by a fetch, still gone where a plan read
    them (ADR-2.2)."""

    def answer(self, keys: Iterable[str]) -> dict[str, Any]:
        """The answer, each Registry of `keys`, the ledgers the configuration read after the fetch declares, listed."""
        return {**_fetch_answer(self.remote, self.branch, tuple(keys), self.held, self.now, self.before, self.after),
                **self.extra}


def _fetch_answer(remote: str, branch: str, keys: tuple[str, ...], held: dict[str, dict[str, str]],
                  now: dict[str, dict[str, str]], before: str | None, after: str | None) -> dict[str, Any]:
    """The answer of a fetch of `remote`, or of a plan's read of it (ADR-26.2.7): the default branch `branch`'s commit
    `before` and `after`, None where the clone cannot locate the default branch and fetched none (ADR-1.2), then each ref of the view, `held` before and `now` after by kind, by name in byte order, each
    Registry of `keys`, the ledgers the configuration declares, listed."""
    namespaces = _view_namespaces(remote)

    def moves(kind: str, field: str, named: str = "", keys: list[str] | tuple[str, ...] = ()) -> list[dict[str, Any]]:
        prefix = namespaces[kind]
        names = sorted({*keys, *(name[len(prefix):] for name in (*held[kind], *now[kind]))},
                       key=lambda name: name.encode("utf-8", "surrogateescape"))
        return [{field: named + name, "before": held[kind].get(prefix + name), "after": now[kind].get(prefix + name)}
                for name in names]

    return {"mode": "remote", "remote": remote,
            "default_branch": {"branch": branch, "before": before, "after": after} if branch else None,
            "ledgers": moves("ledgers", "registry", keys=keys),
            "resets": moves("resets", "ref", ledger.RESET_PREFIX), "floors": moves("floors", "prefix")}


def brief_usage(listed: Any, short: bool) -> None:
    """A brief's `list` refused before anything is read: a value that is no list of the long brief, or one sent with
    `short`."""
    if listed is not None and listed not in BRIEF_LISTS:
        raise fail("E-CLI-USAGE", "list", "list names one list of the long brief",
                   f"one of {', '.join(BRIEF_LISTS)}", canonical_json(listed).decode("utf-8"),
                   f"send list as one of {', '.join(BRIEF_LISTS)}")
    if listed is not None and short:
        raise fail("E-CLI-USAGE", "list", "list reads one list of the long brief", "list without short",
                   "list with short", "send list without short")


def brief_shaped(answer: dict[str, Any], listed: Any, short: bool, offset: int | None,
                 row_node: Callable[[str], bool]) -> dict[str, Any]:
    """A long brief as its request reads it, for a clone and an import alike (ADR-30.2.6): one neighbour list's page
    or one coverage list (`listed`), the short brief (`short`, a row's cites listed, `row_node` saying whether its
    Registry's nodes are rows), else the long brief itself."""
    if listed in NEIGHBOUR_LISTS:
        return briefing.neighbour_page(answer, listed, offset)
    if listed is not None:
        return briefing.listed(answer, listed)
    if short:
        return briefing.counted(answer, row_node(answer["node"]["registry"]))
    return answer


def clone_measure(state: DesiredState) -> bounding.Measure:
    """The form `max_bytes` measures a clone's answer in (ADR-12.2): its bare Addresses of a prefix its configuration
    declares counted under its own Scope, `project.scope`; bare when it declares none."""
    if state.scope is None:
        return bounding.BARE
    prefixes = {registry.prefix for registry in state.registries.values()}
    if state.names is not None:
        prefixes.add(state.names.prefix)
    return bounding.Measure(state.scope, prefixes.__contains__)


def _with_highest(rows: list[dict[str, Any]], graph: briefing.Graph) -> list[dict[str, Any]]:
    """`kinds`' rows of a clone, each with `highest`, the last Address `list` gives of its Registry in the judged tree
    `graph` reads (`brief.highest_entry`, ADR-12.2)."""
    return [{**row, "highest": briefing.highest_entry(graph, row["registry"])} for row in rows]


def _freshness(reach: checking.Reach, fetched: bool) -> str | None:
    """What the stamp of an answer read by `reach` says of its ledgers (ADR-26.2.8): `fetched`, by the run's own fetch."""
    return checking.FETCHED_BY_RUN if fetched else checking.FETCHED_EARLIER if reach.earlier else None


def find_answer(body: dict[str, Any], declarations: list[dict[str, Any]], slugs: str, source: finder.Source,
                rows: Callable[[], list[dict[str, Any]]], stamp: Callable[[], dict[str, Any]],
                scope: str | None, measure: bounding.Measure,
                told: Callable[[finder.Query, dict[str, Any]], dict[str, Any]] = lambda _, answer: answer
                ) -> dict[str, Any]:
    """`POST /v1/find`'s answer over `source`, for a clone and an import alike (ADR-30.2.6, ADR-36.2.10): the query
    read against `declarations` before anything else is (`find.parsed`), an Address of a `where` value written after
    `scope`, the scope of the repository that declares them, read bare; then `rows`, the Registry rows as `kinds`
    answers them, and `stamp`, the answer's stamp, each asked only once the query parses. `bounds`, a door's, are the
    outer ones (ADR-12.2): no more results than its `max_results`, and the last hits left out until the answer less
    its stamp, in `measure`'s form, fits its `max_bytes`, refused `E-MCP-BOUND` when even its first hit does not.
    `told` adds to an answer what a clone says of its Ledgers, before those bounds are applied."""
    query = finder.parsed(body, declarations, slugs, source, scope)
    outer = body.get("bounds")
    if outer is not None:
        query = replace(query, max_results=min(query.max_results, outer["max_results"]))
    listed = rows()
    stamped = stamp()
    if query.row is None and not query.every:
        answer = {**finder.plan_of_all(listed, source), **stamped}
    elif query.every:
        answer = {**finder.find(query, source, listed), **stamped}
    else:
        row = next(row for row in listed if row["registry"] == query.key)
        answer = {**finder.find(replace(query, row=row), source, listed), **stamped}
    return fitted_find(told(query, answer), outer, measure)


def fitted_find(answer: dict[str, Any], outer: dict[str, Any] | None, measure: bounding.Measure) -> dict[str, Any]:
    """A `find` answer within a door's outer `bounds` (ADR-12.2): as it is with none; else its last hits left out until
    the answer less its stamp, in `measure`'s form, fits `max_bytes`, refused `E-MCP-BOUND` when even its first hit
    does not."""
    if outer is None:
        return answer
    fitting = finder.fitted(answer, outer["max_bytes"],
                            lambda payload: bounding.content_size({**payload, "engine_version": product_version()},
                                                                         measure))
    if fitting is None and (fewer := bounding.fewer_names(answer)) is not None:
        return fitted_find(fewer, outer, measure)
    if fitting is None:
        raise fail("E-MCP-BOUND", "bounds.max_bytes",
                   "the response less its stamp exceeds the byte bound with every hit but its first left out",
                   f"at most {quantity(outer['max_bytes'], 'byte', 'bytes')}", "a larger answer",
                   "raise max_bytes in the [mcp] table on the default branch, or ask for a smaller answer")
    return fitting


class Service:
    def __init__(self, worktree: Path, retry_seconds: float = DEFAULT_RETRY_SECONDS,
                 cache_bytes: int = RECORD_CACHE_BYTES, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep, rng: random.Random | None = None,
                 beside: Service | None = None):
        """`clock`: the monotonic clock the lazy fetch's pause is counted on (`lazy_fetch_paused`), and every Ledger
        write's pace (`Pace`); `sleep` and `rng`, what the winner's wait sleeps with and draws its length from
        (`Allocator`). `lost`, what each lost attempt of a Ledger write that goes on tells (`Allocator`): nothing,
        until an engine serving this service names its own (`Engine.lost`). `beside`, the engine's first service, whose
        files, Derived index and pauses this one shares: it serves another environment of the same clone, and shares
        nothing else that it remembers (ADR-3.2.2)."""
        self.git = Git(worktree, opened=None if beside is None else Path(beside.runtime.git_dir))
        self.lost: Callable[[], None] = nobody_told
        self.clock = clock
        self.sleep = sleep
        self.rng = rng
        # The session's fetch (ADR-22.2.5), in memory alone, under `_session_lock`: the remote of the one fetch queued
        # or running, None when none is, with its deadline, a `time.monotonic()` instant, and the future its end
        # answers, which a read waits on (`session_wait`). What a success answers for is the clone's
        # (`Runtime.answered`). A failure starts the lazy fetch's pause, the engine's one pause (`pause_lazy_fetch`).
        self._session_lock = threading.Lock()
        self._session_queued: str | None = None
        self._session_deadline = float("-inf")
        self._session_ended: Future[bool] | None = None
        self.worktree = worktree
        self.retry_seconds = retry_seconds
        self.ledger_commits: Memo[str, Said | None] = Memo() if beside is None else beside.ledger_commits
        self.ledger_search: Memo[str, tuple[tuple, tuple[str, ...]]] = Memo()
        self.unserved_heads: Memo[str, bool] = Memo()
        """With the two above, what `_known_heads` hands to each command (ADR-2.2)."""
        if beside is None:
            self.pauses = Pauses()
            """Until when no lazy fetch is attempted, on `clock` (`pause_lazy_fetch`), in memory alone."""
            self.pace: dict[str, Pace] = {}
            if is_root() and cloneowner.found(worktree) is None:
                raise cloneowner.unfound(worktree) or fail("E-GIT", str(worktree), "not inside a git working tree", "a git repository",
                                                       "no repository", "run the command inside a clone")
            self.runtime = Runtime(self.git.git_dir())
            self.git = self.git.opened_at(Path(self.runtime.git_dir))
            self.index = DerivedIndex(self.runtime.dir, cache_bytes=cache_bytes, through=(self.git,))
            self.limit = capacity()
            identity.POOL.size(self.limit.workers)
            scanpool.POOL.size(self.limit.workers)
        else:
            self.pauses, self.pace, self.runtime, self.limit = beside.pauses, beside.pace, beside.runtime, beside.limit
            self.index = beside.index.read_through(self.git)
            self.lost = beside.lost
        self._cache: Memo = Memo()
        self._operation = threading.local()
        self._hint_tables: dict[str, hints.Titles] = {}
        self._hint_creations: dict[bytes, naming_rows.Creation | TesseraError] = {}
        self._hint_sets = hints.TokenSets(self.index)
        self._hint_lock = threading.Lock()
        self._hint_building = False
        self._hint_prompts = threading.Condition()
        self._hint_answering = 0
        self._warm: Warm | None = None
        self._warm_files: tuple[Path, ...] | None = None

    def renew_views(self) -> None:
        """Delete the object views of the clone and of each Scope's store, which another process may have written, and
        the clone's is then written by the first command that reads an object (ADR-29.2.5): for the engine once it holds
        the clone's lock."""
        git_dir = Path(self.runtime.git_dir)
        try:
            stores = [path for _, path, _, _ in _stores(git_dir.joinpath(*foreign_scopes.STORES))]
        except TesseraError:  # a link in root's way, which refuses the command that reads there
            stores = []
        for path in (git_dir, *stores):
            try:
                if path != git_dir:  # the clone's own was judged as this process opened it (`cloneowner.enter`)
                    cloneowner.store(path)
                objectview.clear(path)
            except TesseraError as refusal:  # root's: the command that needs the store is refused, and says it
                print(f"tessr engine {os.getpid()}: views not deleted: {visible(refusal.diagnostics[0].found)}", file=sys.stderr,
                      flush=True)
        try:
            foreign_scopes.forget_failures(git_dir)
        except TesseraError:  # a link in root's way, which refuses the command that writes there
            return

    default_tree = "worktree"
    """The tree a read names when its request names none."""

    def kb_import(self, path: Any, door: str | None) -> dict[str, Any]:
        """`POST /v1/kb/import` in a clone: refused, a clone's engine serves its own tree and imports nothing; a file
        is imported into a knowledge folder's engine, which `--kb` names inside a clone too (ADR-30.2.7). Its `next:`
        is the one action of the door that sent it: for the MCP door, `door`, a door started on the folder; for
        `tessr kb import`, the same command naming the folder, `path` the file it sent."""
        sent_path = path if isinstance(path, str) and path else None
        action = ("start a door on the knowledge folder: tessr system mcp --kb <folder>" if door == wire.MCP_DOOR
                  else "send the file to the knowledge folder: tessr kb import "
                  f"{operand(sent_path) if sent_path is not None else '<path>'} --kb <folder>")
        raise fail("E-KB-IN-CLONE", sent_path if sent_path is not None else "/v1/kb/import",
                   "this folder is a clone of a Tessera repository, whose engine serves "
                   "its own tree and imports no knowledge base", "a knowledge folder", self.worktree.as_posix(),
                   action)

    # -- shared steps ----------------------------------------------------------------

    def coordinate(self) -> str | None:
        try:
            return locate_coordinate(self.git)[1]
        except (TesseraError, Unnamed):
            return None

    def begin_operation(self) -> None:
        """Start recording the desired state an operation reads, on this thread; a deleted index reads as cold, and
        drops the warm graph with the record cache (AC-225)."""
        if self.index.begin_request():
            self._warm = None
        self._operation.coordinate = None
        self._operation.read = False
        self._operation.seen = {}
        self._operation.passed = {}
        DRAFTS.set(False)
        MARK_AGAIN.set(MARK_NEXT)

    def coordinate_read(self) -> str | None:
        """The coordinate of the desired state the current operation read last (UGD-21), never one located
        after the operation, which a fetch may have moved; an operation that read none (an `init` before any
        configuration) is stamped with the coordinate located now."""
        if getattr(self._operation, "read", False):
            return self._operation.coordinate
        return self.coordinate()

    def desired(self, pointers: tuple[str | None, str] | None = None) -> DesiredState:
        """The desired state, reading the former prefixes the ledgers as last fetched (or local) record (ADR-1.2). It
        reads them where another Ledger is lost (`Allocator.trusted`): it says what the project declares, on which the
        commands that repair a Ledger run, and answers nothing from one."""
        state = load_desired(self.git, self._cache, pointers)
        self._operation.coordinate = state.coordinate
        self._operation.read = True
        allocator = self.allocator(state)
        return self._reading(state, allocator.local_view(allocator.trusted().refs))

    def measure(self) -> bounding.Measure:
        """The form `max_bytes` measures this clone's answers in (`clone_measure`), by the Desired state."""
        return clone_measure(self.read_desired()[0])

    def read_desired(self) -> tuple[DesiredState, dict[str, Any]]:
        """The configuration a read that names no tree reads, and its configuration line: the Desired state; where the
        default branch's commit cannot be located in remote mode (`DefaultUnlocated`, ADR-1.2 as amended on
        2026-12-17), the working tree's own, as a read judges it (`judged`, `checking.Unlocated`). Never a side
        effect's: each reads `desired`, and refuses there."""
        try:
            state = self.desired()
        except DefaultUnlocated:
            _, state, configuration = self.judged(WORKTREE, read=True)
            return state, configuration
        return state, self._configuration(state)

    def _reading(self, state: DesiredState, refs: dict[str, str]) -> DesiredState:
        """`state` reading the former prefixes the ledger heads of `refs` record (ADR-1.2): a verb that fetched reads
        them again from the heads it fetched."""
        return checking.reading(self.git, state, refs)

    def judged(self, tree_label: str, overlay: dict[str, bytes] | None = None, opened: Tree | None = None,
               read: bool = False) -> tuple[Tree, DesiredState, dict[str, Any]]:
        """The judged tree, the configuration that judges it, chosen as `check` chooses it (UGD-7.1): the desired
        state, or the judged tree's own during a schema bump, a relocation or a declaration, and that choice's
        configuration line; a tree `check` would not judge past C1 refuses with C1's defects. `opened`, a tree an
        earlier judgement of the request read, judged again in place of the one `tree_label` names now; `read`, a read
        verb's, which judges the tree by its own configuration where the default branch cannot be located
        (`checking.Unlocated`, ADR-1.2), and never a side effect's."""
        return self._configured(self._reach(tree_label, overlay, opened, read=read))

    def _reach(self, tree_label: str, overlay: dict[str, bytes] | None = None, opened: Tree | None = None,
               observed: bool = False, read: bool = False) -> checking.Reach:
        """What `check` reads of the tree `tree_label` names, in its order (`checking.Reach`), as `judged` reads it;
        `observed`, after the run's own fetch of the ledgers, which shows they were fetched (ADR-8.2); `read`, as
        `judged` reads it."""
        return checking.Reach(self.git, self.index, tree_label, self._cache,
                              self._ledgers_read if observed else self._answered_view, overlay,
                              opened=opened, observed=observed, read=read)

    def _read_view(self, reach: checking.Reach, address: str, read: str) -> dict[str, ledger.LedgerHead | None]:
        """The ledger heads `resolve`, `brief`, `cites` or `citers` reads `address` against (`_needed_view`), needing
        the Ledger of the Registry it names, the Global registry's for a name the tree declares: a number counted from
        the rows that stand is another's once a row has left (ADR-22.2.5). Where only that count can be read, a number
        that no row reaches is refused, never said to be unallocated (ADR-23.2.6). `read` is the read as typed."""
        tree, state = reach.configured[0], reach.configured[1]
        key = _asked_registry(state, relaxed_reading(state, address) or address)
        if key is None and state.names is not None and reach.ledger_refusal(state.names.key, read) is not None:
            judged = naming_rows.judge_names(self.git, state, None, tree, self.index)
            if briefing.declares_name(judged, address, state.slugs):
                key = state.names.key
        heads = self._needed_view(reach, [] if key is None else [key], lambda _: read)
        counted, parsed = reach.counted, parse_address(relaxed_reading(state, address) or address)
        if counted is not None and key == counted.names.key and parsed is not None and all(
                row.number != parsed.number for row in heads[key].rows):
            raise TesseraError(counted.refusal(self._drafting() is not None, read))
        return heads

    def _needed_view(self, reach: checking.Reach, keys: Iterable[str], read: Callable[[str], str]
                     ) -> dict[str, ledger.LedgerHead | None]:
        """The ledger heads a read whose answer needs the Ledgers of `keys` reads, as `check` judges the tree of
        `reach`: its projection (`checking.Reach.projection`), the run's own fetch counted as the observation
        (ADR-8.2). A clone that lacks the history an absent ledger's initialisation reads refuses `E-RESOLVE-SHALLOW`
        (ADR-5.2); the first of `keys` whose Ledger is neither in the view nor projected refuses with the finding
        `check` gives that Ledger (`checking.Reach.ledger_refusal`), so no answer states a fact nothing decided
        (ADR-22.2.5, ADR-8.2 as amended on 2026-12-08). `read` gives what the `next:` runs after the fetch, by the
        key refused."""
        projection = reach.projection
        if projection.shallow is not None:
            raise TesseraError(projection.shallow)
        for key in keys:
            refused = reach.ledger_refusal(key, read(key))
            if refused is not None:
                raise TesseraError(refused)
        return projection.heads

    def _configured(self, reach: checking.Reach) -> tuple[Tree, DesiredState, dict[str, Any]]:
        """`judged`'s answer from a reach's C1 reading: refused with C1's defects where the other arms cannot run. The
        operation is stamped with the configuration's commit, none for a tree read with no default branch located
        (`checking.Unlocated`): its stamp names no commit of a default branch (ADR-1.2)."""
        tree, state, errors, readable, form = reach.configured
        if not readable:
            raise TesseraError(errors)
        self._operation.coordinate = None if isinstance(form, checking.Unlocated) else state.coordinate
        self._operation.read = True
        return tree, state, checking.selected_configuration(self.git, state, form)

    def _configuration(self, state: DesiredState, **reads: str) -> dict[str, Any]:
        """The configuration line of a verb that reads the desired state (UGD-7.1), and what else it read from the
        working tree."""
        return checking.default_configuration(self.git, state, **reads)

    def allocator(self, state: DesiredState, git: Git | None = None) -> Allocator:
        """`state`'s allocator, recording the Ledger heads the current operation reads (`Allocator.trusted`), driving
        `git` when given (the session's fetch, `Git.noninteractive`), else the clone's."""
        operation = getattr(self._operation, "seen", None)
        seen = None if operation is None else operation.setdefault((state.local_mode, state.remote), ({}, state))[0]
        return self._allocator(state, self.git if git is None else git, seen)

    def _allocator(self, state: DesiredState, git: Git, seen: Seen | None) -> Allocator:
        return Allocator(git, self.runtime, state, retry_seconds=self._write_seconds(), pace=self.pace, rng=self.rng,
                         sleep=self.sleep, clock=self.clock, seen=seen, lost=self.lost, landings=_Landings(self.git, self.index, state),
                         known=self._known_heads())

    def _known_heads(self) -> Known:
        return Known(self.ledger_commits, self.ledger_search, self.unserved_heads)

    def _write_seconds(self) -> float:
        """How long a Ledger write tries again: as the command that asks sets it, never as its engine was started."""
        asking = caller()
        return self.retry_seconds if asking is None else mint_retry_seconds(asking.variables)

    def _step_over(self, registry: Registry | GlobalRegistry, runs: Iterable[Stepped]) -> None:
        """Keep `runs`, which an act or a plan of this operation steps over in `registry`, for its answer (`_passed_over`)."""
        kept = getattr(self._operation, "passed", {})
        kept.update({(registry.key, run): registry for run in runs})

    def _passed_over(self, state: DesiredState) -> dict[str, Any]:
        """The field of an answer that says each number its operation stepped over (ADR-2.2), once."""
        kept = getattr(self._operation, "passed", {})
        return passed_over(state.remote, [(kept[key, run], [run]) for key, run in sorted(
            kept, key=lambda item: (item[0].encode("utf-8", "surrogateescape"), item[1].first))])

    def seen(self) -> list[tuple[Allocator, Seen]]:
        """The Ledger heads that the current operation read, as they stand now, each with the mark that it was read by
        (`Allocator.trusted`), beside an allocator of the view they were read in."""
        found = getattr(self._operation, "seen", {})
        return [(self._allocator(state, self.git, None), dict(heads))
                for heads, state in (found[view] for view in sorted(found)) if heads]

    def advance(self, seen: Iterable[tuple[Allocator, Seen]]) -> dict[str, Any]:
        """Rule 2 of the High-water mark (ADR-2.2), on the thread of the command that read `seen`, once it has its answer: each
        mark moved to the head read, or left, and the command refused where a mark that moved meanwhile is of another
        history (`Allocator.settle`). It reads no network, no Desired state and no working tree, answers no coordinate."""
        return {"moved": self._settled(seen), "coordinate": None}

    @staticmethod
    def _settled(seen: Iterable[tuple[Allocator, Seen]]) -> list[str]:
        return [key for allocator, heads in seen for key in allocator.settle(heads)]

    def _converge(self, state: DesiredState, apply: bool, named: frozenset[str] | None = None,
                  every: bool = False, fetched: bool = False, record: bool = True,
                  starting: frozenset[str] | None = None, word: converge.Word = NO_WORD
                  ) -> tuple[list[converge.Action], dict[str, str]]:
        """Converge every registry (ADR-1). `named` are the registries a side effect's arguments name: a refusal
        about any other one says so, the fetch's refusal of a regressed ledger among them (ADR-2.2); None for a
        verb naming no registry. A registry whose ref holds no ledger head of it is planned nothing while every other
        one converges (ADR-1.2): `every`, for `tessr setup converge` and its plan, refuses it at its ref once the others
        have; any other verb leaves the refusal to that registry's own reads, once its own checks pass. `fetched`: the
        operation fetched every ledger just before (`_fetch_all`), so the view is read, not fetched again. An apply then
        records what the Default branch's tree drafts (`_record_landed`, ADR-34.2.9), unless `record` is false, for
        `tessr sync`, which records it itself and lists it. `starting`, the ledgers it starts where they are missing
        (ADR-2.2): when None, every declared one for `every`, else the `named` ones, else none, so that a missing Ledger
        holds up the commands that write in it alone. `word`, what was said of them (`converge.Word`). No apply reaches here from a
        drafting tree (ADR-34.2.9): each command that would apply one is refused `E-DRAFT-SHARED` first, and the
        Ledger's writers refuse it again (`movesfile.guard_shared`)."""
        if apply:
            denied.before_ledger(self.git, state.local_mode)
        actions, heads, refused = self._converged(
            state, apply, named, fetched, record, word,
            starting if starting is not None else frozenset(state.ledger_keys()) if every else named or frozenset(),
            every)
        if every and refused:
            raise _landed_beside(_refusal(refused), actions if apply else [])
        return actions, heads

    def _converged(self, state: DesiredState, apply: bool, named: frozenset[str] | None, fetched: bool, record: bool,
                   word: converge.Word, starting: frozenset[str], every: bool, asks: bool = False
                   ) -> tuple[list[converge.Action], dict[str, str], dict[str, TesseraError]]:
        """`_converge`, and the refusal of each Registry that did not converge. Before anything is written, a missing
        Ledger that waits (`converge.Waiting`) refuses the command, but for `every`, which converges the others first;
        with `asks`, it refuses where there is a question to ask in its place. A Ledger that is gone and that `word` speaks
        for is put back first (ADR-2.2), as a `put-back-ledger` action, once no question is left to ask. For `every`,
        `_Moved` before anything is written where its own fetch moved the default branch past `state`."""
        allocator = self.allocator(state)

        def planned(heads: dict[str, str]) -> tuple[list[converge.Action], dict[str, TesseraError]]:
            actions, refused = converge.plan(self.git, self.index, state, allocator, heads, self._creation(state),
                                             self._starting(state, starting, word))
            waiting = _waiting(refused)
            if waiting is not None and (not every or asks and waiting.question is not None):
                raise waiting
            if every:
                actions += converge.removed_actions(self.git, state, allocator, {
                    key: head for key, head in heads.items() if key not in refused})
            return actions, refused

        returned: list[converge.Action] = []
        try:
            if fetched:
                heads = allocator.local_view()
            elif every:
                heads, gone = self._returning(state, allocator, word, apply)
                if self.git.resolve(source_ref(state.default_branch, state.remote)) != state.coordinate:
                    raise _Moved()
                with gitio.overlaid({allocator.view_ref(item.registry): item.head for item in gone}):
                    if gone:
                        actions, refused = planned(allocator.local_view())
                if gone and apply:
                    heads = allocator.put_back(gone, allocator.fetch)
                    gone = tuple(item for item in gone if heads.get(item.registry) == item.head)
                returned = [converge.Action("put-back-ledger", item.registry, {"ledger": item.head}) for item in gone]
                if returned and not apply:
                    return returned + actions, {**heads, **{item.registry: item.head for item in gone}}, refused
            else:
                heads = allocator.fetch()
            actions, refused = planned(heads)
            if apply:
                heads = converge.apply(self.git, allocator, actions, heads)
                if record and self._record_landed(state).wrote:
                    heads = allocator.local_view()
        except ConvergenceRefusal as refusal:
            if named is None or refusal.registry in named:
                raise
            raise _afar(refusal) from refusal
        return returned + actions, heads, refused

    def _returning(self, state: DesiredState, allocator: Allocator, word: converge.Word, apply: bool
                   ) -> tuple[dict[str, str], tuple[Absent, ...]]:
        """The Ledger heads a convergence fetches, and the ledgers gone that `word` speaks for (`Allocator.gone`). The head
        the view stood at when the run began may be newer than the mark, and the fetch prunes it: an act moves the mark
        to it first, and a plan, which moves none, puts the view back there."""
        view = {} if state.local_mode else allocator.fetched_view()
        if apply:
            self._level_marks(state, view)
        allocator.before, allocator.asks = view, True
        try:
            return allocator.fetch(), ()
        except Gone as refused:
            if not apply:
                marks = self.runtime.high_water()
                for item in refused.absent:
                    if view.get(item.registry) == item.head != marks[item.registry]["ledger"]:
                        self.git.check("update-ref", allocator.view_ref(item.registry), item.head, "")
            if any(item.word not in word.returned for item in refused.absent):
                raise
            return allocator.fetched_view(), refused.absent

    def _starting(self, state: DesiredState, keys: frozenset[str], word: converge.Word = NO_WORD
                  ) -> converge.Starting:
        """The ledgers `keys`, started on `word`; a tree that drafts refuses `tessr setup converge` (ADR-34.2.9), so its
        refusal names the validation's plan."""
        return converge.Starting(keys, word, lambda: asking_command(self.git, state))

    def _creation(self, state: DesiredState) -> Callable[[int | None], naming_rows.Creation] | None:
        """The global ledger's creation on the default branch's commit (ADR-23.2.6), from the prefix's floor; None when
        the configuration declares no global registry."""
        if state.names is None:
            return None
        tree = CommitTree(self.git, DEFAULT, state.coordinate)
        return lambda floor: naming.creation(self.git, self.index, state, tree, floor, state.coordinate)

    def _registry(self, state: DesiredState, key: str, again: Callable[[], str]) -> Registry:
        """The registry `state` declares under `key`, else `E-MINT-REGISTRY`: for a key the working tree's
        configuration declares and the default branch's does not, saying so, its `next` the configuration landed and
        then what `again` gives, the command run again (ADR-32.2.11); in a project that declares no global registry, its `next`
        the declaration of one (ADR-32.2.12); else naming the declared keys, the global registry's among them: each
        caller answered that key before, `mint`, `status` and `ledger reset` by taking it."""
        if key in state.registries:
            return state.registries[key]
        declared = _declared_keys(state)
        if key in self._worktree_registries():
            _, _, branch, remote = locate_coordinate(self.git)
            raise fail("E-MINT-REGISTRY", key, f"{key} is declared in your working tree and not yet on "
                       f"{state.default_ref}", f"one of {declared}, as the default branch declares them",
                       f'"{key}", declared in the working tree alone',
                       self._landing_then("Declare Tessera registries", remote, branch, again()))
        if state.names is None:
            raise fail("E-MINT-REGISTRY", key, "unknown registry, and this project declares no global registry to "
                       "declare a name in", f"one of {declared}", f'"{key}"', GLOBAL_DECLARE_NEXT)
        raise fail("E-MINT-REGISTRY", key, "unknown registry", f"one of {declared}", f'"{key}"',
                   "declare the registry on the default branch, or use a declared key")

    def _worktree_global(self) -> GlobalRegistry | None:
        """The global registry the working tree's configuration declares; None when it declares none, or holds no
        configuration that validates."""
        try:
            return validate_worktree(self.git).names
        except TesseraError:
            return None

    def _worktree_registries(self) -> frozenset[str]:
        """The registry keys the working tree's configuration declares; none when it holds none, or one that does not
        validate."""
        try:
            return frozenset(validate_worktree(self.git).registries)
        except TesseraError:
            return frozenset()

    def _heads(self, state: DesiredState, heads: dict[str, str]) -> dict[str, ledger.LedgerHead | None]:
        allocator = self.allocator(state)
        return allocator.heads(state.registries, heads)

    def _view(self, state: DesiredState) -> dict[str, ledger.LedgerHead | None]:
        """Every declared registry's ledger head as last fetched (or local), without touching the network."""
        return self._heads(state, self.allocator(state).local_view())

    def _own_heads(self, state: DesiredState, view: dict[str, str]) -> dict[str, ledger.LedgerHead | None]:
        """Each declared registry's ledger head in `view`, read by one `git cat-file --batch`; None where the view has
        none or its commit holds another registry's ledger."""
        read = ledger.read_heads(self.git, [view[key] for key in state.registries if key in view])
        found = {key: read[view[key]] if key in view else None for key in state.registries}
        return {key: head if head is not None and head.registry == key else None for key, head in found.items()}

    def _answers(self, answer: Answer, state: DesiredState, refs: dict[str, str]) -> bool:
        """Whether `answer`, the clone's last fetch of the ledgers as it stood before the view `refs` was read, answers for
        a Ledger of `state` that `refs` lacks and still stands (`Runtime.answered`), a state read with no default branch
        located included, whose coordinate is none of a default branch's. A view that shows a fetch and lacks none has
        nothing to answer for: git is not asked for the address, nor where no fetch answered."""
        if state.local_mode or answer.remote is None:
            return False
        self.runtime.ledgers_met(answer, refs)
        lacking = set(state.ledger_keys()) - refs.keys()
        if checking.fetched(state, refs) and not lacking or lacking & set(answer.ledgers):
            return False
        return (answer.holds(state.remote, self.git.fetch_address(state.remote),
                             state.coordinate if state.default_branch else None)
                and answer.stands(self.runtime.answered))

    def _answered_view(self, state: DesiredState) -> checking.LedgerView:
        """The ledgers as a read reads them (ADR-22.2.5): `_ledgers_read`, and whether the clone's last fetch answers for
        them (`LedgerView.answered`), taken before them: a fetch between the two that brought a Ledger leaves it in the
        view, never read as absent on the remote. No side effect, plan or graph export reads it."""
        answer = self.runtime.answered
        view = self._ledgers_read(state)
        return replace(view, answered=self._answers(answer, state, view.refs))

    def _ledgers_read(self, state: DesiredState, listed: dict[str, str] | None = None) -> checking.LedgerView:
        """The ledgers and the floors a judgement reads, as last fetched (or local); from `listed`, a listing of the view
        that lost none (`Trusted.refs`), when given."""
        allocator = self.allocator(state)
        view = allocator.view_refs() if listed is None else listed
        refs = allocator.local_view(view)
        floors = allocator.floors(view)
        undo = {key: found for key, registry in state.registries.items() if key not in refs and registry.prefix in floors
                and (found := ledger.held_purge(self.git, floors, registry.prefix, key,
                                                converge.cleared_counter(self.git, state, registry.prefix))) is not None}
        return checking.LedgerView(refs, self._heads(state, refs),
                                   {prefix: floor.counter for prefix, floor in floors.items()}, view, undo)

    def _judged_view(self, state: DesiredState, tree: Tree, reads: bool = False, view: checking.LedgerView | None = None
                     ) -> dict[str, ledger.LedgerHead | None]:
        """The ledger heads `tree` is judged against, as `check` judges it, by a read's view where one `reads`
        (`_answered_view`): an absent ledger's projection where it decides the tree, so `resolve`, `brief` and the language server never contradict `check`. A clone
        that lacks the history an absent ledger's initialisation reads refuses `E-RESOLVE-SHALLOW` (ADR-5.2), never
        reads that ledger as one that granted nothing. `view`, the ledgers an answer already read: one that says what
        its numbers are reads them once, since a fetch can end while it is made."""
        view = view if view is not None else (self._answered_view if reads else self._ledgers_read)(state)
        projection = checking.project(self.git, self.index, state, tree, view)
        if projection.shallow is not None:
            raise TesseraError(projection.shallow)
        return projection.heads

    def _judge(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: Tree) -> dict[str, Judgement]:
        tree.prepare(state.registries.values())
        return {key: judge(self.git, registry, heads[key], tree, self.index, state.coordinate)
                for key, registry in state.registries.items()}

    def _moved_documents(self, state: DesiredState, judgements: dict[str, Judgement]) -> dict[str, adoption.Withheld]:
        """The documents an adoption of a folder, or the hook's, leaves: those that moved where names changed hands."""
        return adoption.moved_documents(checking.names_changed(self.git, self.index, state, judgements).values())

    def _entry(self, state: DesiredState, entry_id: str) -> tuple[Registry, int]:
        parsed = parse_address(entry_id)
        registry = next((reg for reg in state.registries.values() if parsed and reg.prefix == parsed.prefix), None)
        if parsed is None or registry is None or parsed.segments:
            declared = ", ".join(sorted(reg.prefix for reg in state.registries.values()))
            raise fail("E-RESOLVE-ADDRESS", entry_id, "not an entry id", f"<PREFIX>-<n> with a declared prefix ({declared})",
                       f'"{entry_id}"', "name the entry by its id, <PREFIX>-<n>")
        return registry, parsed.number

    # -- reads ------------------------------------------------------------------------------

    def status(self, refresh: Refresh | None = None) -> dict[str, Any]:
        """Each registry's counter, ledger and epoch are read from its ledger head as last fetched (or local), the
        view `check`, `resolve` and `brief` judge against, never from the high-water mark: a clone whose ledger refs
        were fetched by git alone has heads in its view and no mark yet. A registry's pending count is what sync would
        grant in it: the Provisional ids the working tree states that the head's map does not hold, and the
        `adopt` lines of the working tree's moves file whose candidate the working tree holds and no row binds. With a
        remote and no declared Registry's Ledger in the clone, the ledgers were never fetched (ADR-26.2.4): each
        Registry's `fetched` is false, its counter unknown, and `next` the refresh then `status` again; `refresh`, the
        CLI door's lazy fetch, is run first, once, and a fetch that answers shows the ledgers were fetched
        (`_observed`). A Registry whose Ledger is absent where the ledgers show a fetch is read as its projection
        (ADR-26.2.4 as amended on 2026-12-08, ADR-8.2): its counter the projection's, `"projected": true`; where the
        projection leaves it undecided, its counter null and `next` the one `check` gives its `E-CHECK-LEDGER`, the
        first such Registry's in key order. A Registry whose Ledger is lost (`Allocator.trusted`) has no counter, its
        `next` its refusal's, and no other Ledger is projected beside it, since what is shared then reads as absent; one
        read at its mark is listed under `behind` (AC-628), one a landed number shows may be missing under
        `missing` (ADR-2.2)."""
        state, view, observed, listed = self._observed(refresh)
        read = ledger.read_heads(self.git, [view[key] for key in state.registries if view.get(key) is not None])
        heads = {key: read[view[key]] if view.get(key) is not None else None for key in state.registries}
        checked_commit, checked_branch = self.git.head_and_branch()
        tree = WorktreeTree(self.git, "worktree", checked_commit)
        pending = self._pending(state, heads, tree)
        registries = []
        unfetched = not (observed or listed.lost or checking.fetched(state, view))
        projection = (checking.project(self.git, self.index, state, tree,
                                       self._ledgers_read(state, listed.refs), observed=observed)
                      if not unfetched and not listed.lost and any(key not in view for key in state.registries) else None)
        for key, reg in state.registries.items():
            commit, head = view.get(key), heads[key]
            projected = projection.projected.get(key) if projection is not None and key not in view else None
            registries.append({
                "registry": key, "prefix": reg.prefix, "path": reg.path, "title": reg.title,
                "counter": head.counter if head else projected.head().counter if projected is not None else None,
                "ledger": commit if head else None, "fetched": not unfetched,
                "provisional_pending": pending.count(key),
                "epoch": head.epoch if head else 0, "resets": self._reset_ids(state, key),
                **({"projected": True} if projected is not None else {}),
            })
        if state.names is not None:
            key = state.names.key
            head = ledger.read_head(self.git, view[key]) if view.get(key) is not None else None
            registries.append({"registry": key, "prefix": state.names.prefix, "path": ", ".join(state.names.files),
                               "title": state.names.title, "counter": head.counter if head else None,
                               "ledger": view.get(key) if head else None,
                               "provisional_pending": 0, "epoch": head.epoch if head else 0, "resets": [],
                               "global": True})
        naming: dict[str, list[str]] = {}
        for copy in listed.copies.values():
            naming.setdefault(copy.of, []).append(copy.commit)
        contained = {of: ledger.contained(self.git, listed.heads.get(of), commits) for of, commits in naming.items()}
        copies = [{"registry": key, "ref": copy.ref, "ledger": copy.commit, "counter": copy.counter, "of": copy.of,
                   "contained": copy.commit in contained[copy.of]} for key, copy in sorted(listed.copies.items())]
        undeclared = []
        for key, head in sorted(view.items()):
            if not state.declares_ledger(key):
                info = ledger.read_head(self.git, head)
                withdrawal = converge.withdrawal(self.git, info) if info else None
                undeclared.append({"registry": key, "ref": ledger.ledger_ref(key), "ledger": head,
                                   "counter": info.counter if info else None, "is_ledger": info is not None,
                                   "status": withdrawal, "prefixes": list(info.prefixes) if info else [],
                                   "next": f"tessr ledger purge {visible(operand(key))}" if withdrawal == converge.EMPTY else None})
        debt = self._status_debt(state, observed) if state.declares_debt and state.coordinate is not None else None
        return {"mode": "local" if state.local_mode else "remote", "remote": state.remote,
                "drafting": self._drafting_status(state, checked_commit, checked_branch),
                "registries": registries, "undeclared": undeclared, **({"copies": copies} if copies else {}),
                **({"debt": debt} if debt is not None else {}),
                "notices": (self._age_notices(state, view) + self._agents_notices(state)
                            + linking.links_notices(self.git, self.index, state)
                            + self._name_notices(state, heads) + self._shape_notices(state, view)
                            + self._view_notices(state, heads)), **({} if listed.lost else self._moves_waiting(state)),
                "configuration": self._configuration(state),
                **({"next": lost.diagnostics[0].next} if (lost := listed.first_lost()) is not None else
                   self._status_next(state, projection, unfetched, "tessr status")),
                **({"behind": [item.to_json() for item in listed.behind]} if listed.behind else {}),
                **({"missing": missing} if projection is not None and (missing := projection.missing(state)) else {}),
                **ledger.floor_notices(self.allocator(state).floor_refs(listed.refs))}

    def _pending(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: Tree) -> list[str]:
        """The key of the Registry each grant `tessr sync` would make in `tree` falls in, against `heads`, once per
        grant: each Provisional id the tree states that its Registry's head does not grant, and each `adopt` line, a
        drafted name's of a Registry's file included, whose candidate the tree holds and no row binds."""
        heads = self._as_drafted(state, heads, tree)
        pending = [draft.registry.key for draft in drafts.stated(state, tree, self.index.rows)
                   if draft.member is None and drafts.given(heads[draft.registry.key], draft.entry_id, None,
                                                            draft.registry.declared_form) is None]
        held = movesfile.read(tree, state.as_declared)
        adopts = {**{member: None for _, member in held.adopts},
                  **{member: provisional for _, provisional, member in held.named_drafts
                     if state.names is None or not state.names.declares_in(member.partition("#")[0])}}
        if adopts:
            judgements = self._judge(state, heads, tree)
            pending += [registry.key for member, provisional in adopts.items()
                        if (registry := checking.adoptable(state, judgements, member)) is not None
                        and (provisional is None or drafts.given(heads[registry.key], provisional, member,
                                                                 state.as_declared) is None)]
        return pending

    def _refuse_sync_floors(self, state: DesiredState) -> ledger.Floors:
        """Refuse `tessr sync`, its plan and the validation's, before anything is written, where a floor ref holding no
        floor commit of its prefix refuses a Registry it would grant in (`_pending`), or the Global registry while the
        working tree's Moves file drafts a name (`_refuse_floors`, ADR-13.2), or where a copy of a Ledger records the prefix
        that such a Registry would take (`_copied_prefixes`); else the view's floor refs, whose notices its answer carries.
        Nothing more is read while no ref is such a floor and no copy records such a prefix."""
        floors = self.allocator(state).floor_refs()
        if not floors.unread and not self._copied_prefixes(state):
            return floors
        view = self.allocator(state).local_view()
        read = ledger.read_heads(self.git, [view[key] for key in state.registries if key in view])
        heads = {key: read.get(view[key]) if key in view else None for key in state.registries}
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        writers: list[Registry | GlobalRegistry] = [state.registries[key]
                                                    for key in dict.fromkeys(self._pending(state, heads, tree))]
        if state.names is not None and any(state.names.declares_in(member.partition("#")[0]) for _, _, member
                                           in movesfile.read(tree, state.as_declared).named_drafts):
            writers.append(state.names)
        return self._refuse_floors(state, writers)

    def _observed(self, refresh: Refresh | None) -> tuple[DesiredState, dict[str, str], bool, Trusted]:
        """The desired state `status` reads, its Ledger view as last fetched, whether the run's own fetch shows the
        ledgers were fetched (ADR-26.2.4 as amended on 2026-12-08), and the listing of the view that Ledger view was
        read from (`Allocator.trusted`), which holds its floor refs too, and each Ledger `status` leaves out as lost:
        `refresh`, the CLI door's lazy fetch, run once
        when nothing else shows it (`checking.fetched`, or the clone's last fetch, where it answers: `_answers`), all
        read again after a fetch that answered."""
        state = self.desired()
        answer = self.runtime.answered
        listed = self.allocator(state).trusted()
        view = self.allocator(state).local_view(listed.refs)
        answered = self._answers(answer, state, view)
        if answered or refresh is None or checking.fetched(state, view) or refresh() is None:
            return state, view, answered, listed
        state = self.desired()
        listed = self.allocator(state).trusted()
        return state, self.allocator(state).local_view(listed.refs), True, listed

    def _status_next(self, state: DesiredState, projection: checking.Projection | None, unfetched: bool,
                     again: str) -> dict[str, str]:
        """`status`'s `next` (ADR-26.2.4 as amended on 2026-12-08): where nothing shows the ledgers were fetched, the
        fetch, then `again`, the `status` asked, whose own fetch the fetch does not stand for, so the line never leads
        back to itself; else, a Ledger the projection leaves undecided, the `next:` `check` gives its
        `E-CHECK-LEDGER`, the first such Registry's in key order, before that check's own fetch where a landed number
        shows a missing Ledger (ADR-2.2); else none."""
        if unfetched:
            return {"next": f"{FETCH_NEXT} && {again}"}
        undecided = sorted(key for key in (projection.undecided if projection is not None else {})
                           if key in state.registries)
        if not undecided:
            return {}
        key = undecided[0]
        undo = self._ledgers_read(state).undo.get(key)
        item = projection.undecided[key]
        if item.unfetched is not None:
            item = replace(item, landed=item.unfetched)
        return {"next": checking.undecided_error(key, item, False, undo).next}

    def _moves_waiting(self, state: DesiredState) -> dict[str, Any]:
        """`notice[moves]`'s count (ADR-26.2.24.13): the lines of the Default branch's Moves file, as last fetched,
        that `tessr sync` would record over the Ledger view (`_planned_acts`), with no network read: `{"moves":
        {"count": <n>}}`, nothing when it would record none. A line a branch holds before it lands is the branch's
        `notice[draft]`'s, and no line of this one."""
        if state.coordinate is None:
            return {}
        moves = movesfile.read(CommitTree(self.git, DEFAULT, state.coordinate), state.as_declared)
        if not drafted.lines_of(moves):
            return {}
        acts, _, _ = self._planned_acts(state, self.allocator(state).local_view())
        return {"moves": {"count": len(acts)}} if acts else {}

    def _status_debt(self, state: DesiredState, observed: bool) -> dict[str, Any]:
        """`status`'s debt (ADR-26.2.25.6): the debt findings of each file the default branch's commit C lists in
        `citations.debt`, judged at C, and how they moved since each file first became debt, D_f
        (`debt_adoptions`): its debt findings at C less those at D_f, under the path it held there, each commit judged
        with its own configuration and the Ledger view as last fetched, a Ledger absent from it projected as `check`
        projects it after the fetch `status` made (`observed`, `_observed`), so the count is the one `check --tree
        default` lists. A commit no check can judge has no count (`debt_at`, as amended on 2026-12-08): C not judged,
        `judged` is false and every count of C null; a file whose D_f is beyond this clone's history or not judged
        has no `at_adoption`, its `unknown` naming which (`"history"`, `"unjudged"`); `since_adoption` is null when C
        or any file's `at_adoption` is. Derived from the default branch's history on every read, never stored;
        nothing more is fetched."""
        commit = state.coordinate
        listed = sorted(state.citation_debt, key=lambda path: path.encode("utf-8", "surrogateescape"))
        now = checking.debt_at(self.git, self.index, self._cache, self._ledgers_read, commit, listed, observed)
        adopted = checking.debt_adoptions(self.git, commit)
        by_commit: dict[str, list[str]] = {}
        for path in listed:
            if adopted.get(path) is not None:
                by_commit.setdefault(adopted[path][0], []).append(adopted[path][1])
        then = {at: checking.debt_at(self.git, self.index, self._cache, self._ledgers_read, at, paths, observed)
                for at, paths in by_commit.items()}
        by_file = []
        for path in listed:
            origin = adopted.get(path)
            counted = then[origin[0]] if origin is not None else None
            by_file.append({"path": path, "findings": now[path] if now is not None else None,
                            "adopted": origin[0] if origin else None,
                            "at_adoption": counted[origin[1]] if counted is not None else None,
                            "unknown": None if counted is not None else wire.DEBT_UNKNOWN_HISTORY if origin is None
                            else wire.DEBT_UNKNOWN_UNJUDGED})
        findings = sum(item["findings"] for item in by_file) if now is not None else None
        known = findings is not None and all(item["unknown"] is None for item in by_file)
        return {"judged": now is not None, "findings": findings, "files": len(listed), "commit": commit,
                "by_file": by_file,
                "since_adoption": findings - sum(item["at_adoption"] for item in by_file) if known else None}

    def _age_notices(self, state: DesiredState, view: dict[str, str]) -> list[dict[str, Any]]:
        """The age notices: one per entry of a registry declaring `max_age` that the default branch's
        commit C holds (bound or followed), whose age, C's committer day minus the grant day its ledger head records
        (both UTC), is more than `max_age`; by registry key, then number. A function of C and the ledger heads: no
        clock and no working tree is read."""
        aged = sorted(key for key, registry in state.registries.items() if registry.max_age is not None)
        if not aged or state.coordinate is None:
            return []
        heads = self._own_heads(state, view)
        if not any(heads[key] is not None and heads[key].granted for key in aged):
            return []
        if state.names is not None:
            heads[state.names.key] = checking.names_head(self.git, state, view)
        commit_date = committer_day(self.git, state.coordinate)
        day = date.fromisoformat(commit_date)
        graph = briefing.Graph(self.git, self.index, state, CommitTree(self.git, DEFAULT, state.coordinate), heads)
        notices = []
        for key in aged:
            registry, head = state.registries[key], heads[key]
            if head is None:
                continue
            granted = dict(head.granted)
            for number in sorted(graph.judgements[key].entries):
                entry = graph.judgements[key].entries[number]
                if not entry.resolves or number not in granted:
                    continue
                age = (day - date.fromisoformat(granted[number])).days
                if age <= registry.max_age:
                    continue
                root = graph.spans(registry, entry)[:1]
                notices.append({"kind": "age", "address": entry.entry_id, "title": root[0].title if root else None,
                                "granted": granted[number], "commit": state.coordinate, "commit_date": commit_date,
                                "age_days": age, "max_age": registry.max_age})
        return notices

    def _shape_notices(self, state: DesiredState, view: dict[str, str]) -> list[dict[str, Any]]:
        """The shape notices: one per registry whose shape the desired state enforces on new entries only,
        judged at the default branch's commit against the ledger heads as last fetched (or local)."""
        if not any(rollout.staged(registry) for registry in state.registries.values()):
            return []
        heads = self._own_heads(state, view)
        return checking.shape_notices(self.git, self.index, state, heads)

    def _name_notices(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None]) -> list[dict[str, Any]]:
        """The name notices of `tessr status` (ADR-5.2): those `check` gives the default branch's commit C, a file of a
        `"named"` storage whose name starts with a number its template does not name (`numbered_off_template`), by
        registry key then path; none without a `"named"` storage or a commit."""
        named = [key for key in sorted(state.registries) if state.registries[key].named
                 and not state.registries[key].is_file]
        if not named or state.coordinate is None:
            return []
        tree = CommitTree(self.git, DEFAULT, state.coordinate)
        notices = []
        for key in named:
            registry = state.registries[key]
            judgement = judge(self.git, registry, heads[key], tree, self.index)
            notices += [{"kind": "name", **adoption.name_notice(registry, judgement, path, stated)}
                        for path, stated in adoption.numbered_off_template(registry, judgement)]
        return notices

    def _view_notices(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None]) -> list[dict[str, Any]]:
        """The view notices: one per registry, by key, whose ledger in the view stands below the greatest
        number the default branch's commit C states (`_stated_above`); its `next` fetches, then claims a number the
        fetch leaves above by adopting the Registry's storage (ADR-26.2.21): a number a file states is a file to adopt,
        never a wrong id."""
        return [{"kind": "view", "registry": key, "path": state.registries[key].path, "commit": state.coordinate,
                 "counter": heads[key].counter, "address": state.registries[key].entry_id(max(above)),
                 "next": claim_next(resolution.claim(self.git, self.index, state, {key: above},
                                                     [state.registries[key].path]))}
                for key, above in self._stated_above(state, heads).items()]

    def _stated_above(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None]) -> dict[str, set[int]]:
        """For each registry, by key, the numbers the default branch's commit C states above its ledger in the view, the
        registries C states none above left out: the test of `tessr status`'s view notice, and the count
        of `notice[sync]` (ADR-26.2.7). A function of C's tree and the ledger heads: no clock, no network and no
        history (so not `judge`, which walks it), and a shallow clone gets the same answer. None in local mode."""
        if state.local_mode or state.coordinate is None:
            return {}
        viewed = [key for key in sorted(state.registries) if heads[key] is not None and heads[key].registry == key]
        specs = {key: f"{state.coordinate}:{state.registries[key].path}" for key in viewed}
        stored = self.git.object_ids(list(specs.values())) if specs else {}
        found = {}
        for key in viewed:
            stated = (stated_numbers(self.git, self.index, state.registries[key], state.coordinate, *stored[specs[key]])
                      if stored[specs[key]] is not None else set())
            above = {number for number in stated if above_view(state, heads[key], number) is not None}
            if above:
                found[key] = above
        return found

    def _reset_ids(self, state: DesiredState, key: str) -> list[int]:
        """The epochs of the registry's reset refs this clone holds: its own, and in remote mode the fetched ones."""
        prefixes = [f"{ledger.RESET_PREFIX}{key}/"]
        if not state.local_mode:
            prefixes.append(f"{ledger.FETCHED_RESET_PREFIX}{state.remote}/{key}/")
        found = {ledger.ref_epoch(prefix, name) for prefix in prefixes for name in self.git.refs(prefix)}
        return sorted(epoch for epoch in found if epoch is not None)

    def validate(self, source: str) -> dict[str, Any]:
        """`tessr setup validate [--worktree]` (Q1): the configuration alone, each defect of the default
        branch's at its own key and with its own `next`, the validation asked for; every tree judgement is
        `check`'s. The default branch's validation carries its `configuration`, the line's default form, which names a
        working tree's configuration that differs and takes effect once it lands (ADR-32.2.11). A schema bump that the
        working tree holds is refused as a side effect is, its `next` the landing (ADR-8.2)."""
        if source == "worktree":
            validate_worktree(self.git)
        elif source == "default":
            try:
                state = self.desired()
            except DesiredRefused as refused:
                if bump_in_flight(self.git) is not None and self._worktree_bumped():
                    raise
                raise TesseraError(refused.refused) from None
            if state.coordinate is not None:
                return {"valid": True, "source": source,
                        "configuration": checking.default_configuration(self.git, state)}
        else:
            raise fail("E-CLI-USAGE", "source", "unknown validation source", '"default" or "worktree"',
                       f'"{source}"', "pass source default or worktree")
        return {"valid": True, "source": source}

    def _worktree_bumped(self) -> bool:
        """Whether the working tree's configuration states this build's schema."""
        document, _ = parse_toml(REGISTRIES_FILE, read_worktree_files(self.git)[REGISTRIES_FILE])
        return isinstance(document, dict) and document.get("schema") == SCHEMA_VERSION

    def _citation_judge(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                        rewriting: Rewriting | None = None) -> identity.CitationJudge:
        """The identity judge of `state` at `heads`, each Registry judged once per tree it reads, as `check` judges it
        (`checking.run`): the judge asks for a Registry's judgement of a tree (a `HEAD` commit's, the index beneath a
        judged working tree) once per cited entry it reads there."""
        judged: dict[tuple[str, Tree], Judgement] = {}

        def judge_tree(registry: Registry, tree: Tree) -> Judgement:
            slot = (registry.key, tree)
            if slot not in judged:
                judged[slot] = judge(self.git, registry, heads[registry.key], tree, self.index, state.coordinate)
            return judged[slot]

        return identity.CitationJudge(self.git, self.index, state, heads, judge_tree, rewriting=rewriting)

    def _identity(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: Tree,
                  rewriting: Rewriting | None = None) -> identity.Report:
        """The identity of cited sections in `tree`, with the old tips of `rewriting` where it is given; a citation that
        cannot be judged (a shallow boundary, grafts) refuses with exit 2, whatever else is found."""
        report = self._citation_judge(state, heads, rewriting).judge(tree)
        cannot = report.errors + [verdict.diagnostic for verdict in report.verdicts if verdict.kind == identity.SHALLOW]
        if cannot:
            raise _single(sorted(cannot, key=identity.sort_key))
        return report

    def check(self, tree_label: str, changed: bool, index_file: str | None, overlay: dict[str, str] | None = None,
              units: str | None = None, propose: dict[str, Any] | None = None,
              fetched: bool = False, refresh: Refresh | None = None, files: bool = False, first: bool = False,
              hook: bool = False, history: bool = True, was: Sequence[str] = (),
              left: Sequence[str] = ()) -> dict[str, Any]:
        """`tessr check [--tree …] [--changed] [--fetched]`: reads the ledgers as last fetched, writes nothing.
        `first`, the request's `"first": true`, which the CLI door's `check` and commit hook send: a tree declaring the
        first configuration while the default branch holds none is judged by its own (ADR-8.2); the editor's
        diagnostics, which send none, keep the refusal (AC-222). `hook`, the commit hook's `"hook": true`: the Desired
        state read as the hook reads it (`config.hook_reading`); the hook's notice is named by `adopt_staged`. Without
        `history`, the merge hook's `"history": false` (ADR-26.2.18), no verdict that reads the commit that wrote a line
        is given (`checking.run`).
        With `files`, which the CLI's text asks for, the response adds `files`, the count its verdict names
        (ADR-26.2.13): the distinct paths the findings are located in, `NOWHERE` (a ref, a clone's own state) counted
        by none, a finding that states no path by its location, so it is never dropped from the count, and
        `unfinished_files`, the same count of the Unfinished findings, when there is one; and `paths`,
        per error in its order, that path, or None for a finding located in no file of the tree (`NOWHERE`): the
        summary's folders and `--path`'s selection read it (ADR-32.2.10).
        `fetched` (`--fetched`) is the caller's statement that the ledgers were fetched just before: it
        changes only the `next:` of an id above the fetched counter, never verified.
        `index_file` is the index a pre-commit hook judges (`GIT_INDEX_FILE`), for the staged tree only;
        `overlay` holds the editor buffers that overlay the working tree (UGD-5); with `changed`, each buffer's path
        is judged as a changed path is, changed or not (ADR-25.2.6.1). With `units`, the
        response adds `ranges`: per error, its path, line, start and end in those units, the whole citation or
        zero-padded lookalike it is located at, else a zero-width range at its location, or None for an error
        located in no file of the tree (AC-224). `propose` (`{"path", "text"}`) judges the working tree with that
        file's proposed text as the staged tree would be judged once it was written and staged, scoped as
        `--changed`; it takes no other tree, no editor buffer, no index file and no full judgement (UGD-21).
        `refresh`, the CLI door's lazy fetch (ADR-26.2.8), is run at most once, when the judgement holds a finding
        whose `next:` names the refresh (`checking.asks_fetch`), or whose verdict reads a declaring row as bound only
        through the global ledger's projected creation (`Outcome.projected_rows`, ADR-23.2.6); for the staged tree, the
        commit hook's among them, only when every finding names the refresh (`checking.only_asks_fetch`, RUL-187), so
        a commit that passes, or is refused for anything else, never reaches the network; never under `fetched`, with
        `propose`, or with editor buffers, nor with an index file but the staged tree's. A fetch that leaves every ref of the view where the judgement
        read it moved none of its inputs: the first judgement is answered as `--fetched` would give it
        (`Outcome.as_fetched`), judged no second time, `"fetched": "run"`, unless it stopped because no Ledger of the
        view showed a fetch (`Outcome.unobserved`): the fetch itself shows it, so a Ledger it found absent is
        projected (ADR-8.2), and the tree is judged again as below. A fetch that moved one, once the working
        tree's stamp taken again is the first's (`checking.unwritten`), has the tree the first judgement read judged
        again, as `--fetched` judges it, under the first's stamp, and that second judgement alone is answered,
        `"fetched": "run"`; else the first is. The staged tree's answer carries `sync`, the count of
        `notice[sync]` (ADR-26.2.7), when the default branch states a number above a ledger in the view. `was`
        (`--was`), the tips the work had before git rewrote it (ADR-8.2, `rewritten`). `left`, the commits the branch was
        reset from, of which the staged tree's answer says the lines it writes again (`_left`)."""
        if hook:
            denied.writable(self.git)
        if not hook:
            return self._check(tree_label, changed, index_file, overlay, units, propose, fetched, refresh, files, first,
                               history, was)
        with hook_reading():
            return self._check(tree_label, changed, index_file, overlay, units, propose, fetched, refresh, files,
                               first, history, was, left)

    def _check(self, tree_label: str, changed: bool, index_file: str | None, overlay: dict[str, str] | None,
               units: str | None, propose: dict[str, Any] | None, fetched: bool, refresh: Refresh | None, files: bool,
               first: bool, history: bool, was: Sequence[str], left: Sequence[str] = ()) -> dict[str, Any]:
        if was and (changed or propose is not None):
            given = "--changed" if propose is None else "--propose"
            raise fail("E-CLI-USAGE", "--was", f"{given} compares two trees, which --was would read differently",
                       f"--was without {given}", f"--was with {given}",
                       f"drop {given}: --was judges the whole tree")
        proposed = None
        if propose is not None:
            proposed = _proposed_path(propose)
            if tree_label != WORKTREE or overlay or index_file is not None or not changed:
                raise fail("E-CLI-USAGE", "--propose", "a proposed write is judged on the working tree alone, scoped "
                           "as --changed", '"tree": "worktree" and "changed": true, without editor buffers or an '
                           "index file", f"tree {tree_label}, changed {str(changed).lower()}"
                           + (", editor buffers" if overlay else "") + (", an index file" if index_file else ""),
                           "drop --tree: --propose judges the working tree with the proposed file, as a commit would")
            overlay = {proposed: propose["text"]}
        if index_file is not None and (tree_label != STAGED or not os.path.isabs(index_file)):
            raise fail("E-CLI-USAGE", "GIT_INDEX_FILE", "an index file names the staged tree only, by absolute path",
                       "--tree staged with an absolute index path", f"--tree {tree_label}, {index_file}",
                       "run it from the commit hook, which names the index: tessr check --tree staged")
        if left:
            gitio.remember_histories()
        git = self.git.with_index(index_file)
        told = told_by_hand(git, was)

        buffers = _buffers(overlay)
        editor = changed and proposed is None and (units is not None or bool(buffers))
        lazy = (refresh is not None and not fetched and propose is None and not overlay
                and (index_file is None or tree_label == STAGED))
        run = LazyFetch(refresh if lazy else None)
        judged = run.reading(lambda: checking.run(git, self.index, tree_label, changed, self._cache,
                                                  self._answered_view, buffers, proposed, fetched, first=first, history=history,
                                                  editor=editor, looked=fetched and self.runtime.has_fetched(),
                                                  was=told))
        asked = judged.errors
        wants = (checking.only_asks_fetch(judged.errors) if tree_label == STAGED else
                 checking.asks_fetch(judged.errors) or judged.foreign is not None and judged.foreign.wants_fetch
                 or judged.fetched != checking.FETCHED_EARLIER and (judged.projected_rows or bool(judged.missing))
                 or run.fetched is not None)
        fetch = run.fetch() if judged.snapshot is not None and wants else None
        if fetch is not None and not judged.unobserved and fetch.view == judged.snapshot.view and all(
                fetch.scopes.get(scope) == held for scope, held in judged.snapshot.scopes.items()):
            judged = judged.as_fetched()
            if judged.foreign is not None:
                judged = replace(judged, foreign=judged.foreign.recorded(git))
        elif fetch is not None and checking.unwritten(git, judged.snapshot.tree, judged.snapshot.state,
                                                      judged.snapshot.coordinate):
            snapshot = judged.snapshot
            judged = run.reading(lambda: checking.run(
                git, self.index, tree_label, changed, self._cache, self._ledgers_read, buffers, proposed, True,
                snapshot=snapshot, first=first, refreshed=True, history=history, editor=editor, was=told))
            judged.fetched = checking.FETCHED_BY_RUN
        if judged.snapshot is not None:
            run.settle(judged.snapshot.state, asked)
        outcome = _told(judged.to_json(), told)
        if judged.snapshot is not None:
            allocator = self.allocator(judged.snapshot.state)
            listed = allocator.trusted()
            outcome.update(ledger.floor_notices(allocator.floor_refs(listed.refs)))
            if listed.behind:
                outcome["behind"] = [item.to_json() for item in listed.behind]
                if files:
                    outcome["behind_next"] = [allocator.level(item) for item in listed.behind]
            if judged.missing and files:
                outcome["remote"] = judged.snapshot.state.remote
        if judged.snapshot is not None and tree_label in (STAGED, WORKTREE) and judged.snapshot.state.coordinate:
            outcome.update(self._moves_waiting(judged.snapshot.state))
        if tree_label == STAGED and judged.snapshot is not None:
            state = judged.snapshot.state
            behind = sum(len(above) for above in self._stated_above(state, self._view(state)).values())
            if behind:
                outcome["sync"] = {"count": behind}
        if units is not None:
            tree = WorktreeTree(self.git, "worktree", head_commit(self.git), buffers)
            outcome["ranges"] = navigation.error_ranges(tree, judged.errors, judged.tokens, _units(units))
            if judged.debt:
                outcome["debt_ranges"] = navigation.error_ranges(tree, judged.debt, judged.tokens, _units(units))
        if files:
            located = [error.location if error.path is None else error.path for error in judged.errors]
            outcome["files"] = len({path for path in located if path != NOWHERE})
            outcome["paths"] = [None if path == NOWHERE else path if error.path is None else from_folder(path)
                                for error, path in zip(judged.errors, located)]
            if judged.unfinished:
                outcome["unfinished_files"] = len({path for error in judged.unfinished
                                                   if (path := error.location if error.path is None else error.path)
                                                   != NOWHERE})
        if left and tree_label == STAGED and "C4" in judged.arms_run and judged.snapshot.tree.commit is not None:
            said = self._left(git, list(left), judged)
            if said:
                own = outcome.get("rewritten", {})
                outcome["rewritten"] = {**own, **said, "alike": [*own.get("alike", ()), *said.get("alike", ())],
                                        "positions": sorted({*own.get("positions", ()), *said.get("positions", ())},
                                                            key=in_number)}
                outcome["rewritten"] = {name: value for name, value in outcome["rewritten"].items() if value}
        return outcome

    def rewritten(self, was: Sequence[str], word: str, refresh: Refresh | None = None) -> dict[str, Any]:
        """`tessr system post-rewrite`, and `tessr system post-merge` for a squash (ADR-26.2.18): the findings that `HEAD`
        gets when it is told the old tips `was` of a rebase or an amend, `word`, and that `check --tree HEAD` does not
        give with the same code and the same `next:`; for a squash, those of the staged tree. Judged twice in the files
        the rewritten work changes, the one set a line of it can stand in. `judged`, whether the citations were read at
        all, `errors` then being that difference, else what stopped the reading; `once`, whether one of them stands
        where no later check finds anything; `rewritten`, as `check` answers it. `refresh`, the hook's fetch, is made at
        most once, where the reading stops for want of a Ledger alone (ADR-26.2.8)."""
        git = self.git
        told = told_by_hand(git, was, word)
        if told is None:
            raise fail("E-CLI-USAGE", "/v1/rewritten", "was names the old tips of the rebase, the amend or the squash",
                       '"was": one commit or more', "none", "send the head of each old commit git listed")
        label = STAGED if told.squash else "HEAD"
        run = LazyFetch(refresh)
        found, plain = run.reading(lambda: self._apart(git, told, label))
        if plain is None and run.fetched is None and checking.only_asks_fetch(found.errors) and run.fetch() is not None:
            found, plain = run.reading(lambda: self._apart(git, told, label))
        if plain is None:
            return {"judged": False, "errors": [error.to_json() for error in found.errors], "exit": found.exit}
        known = {(error.code, error.location, error.next) for error in plain.errors}
        refused = {error.location for error in plain.errors}
        moved = [error for error in found.errors if (error.code, error.location, error.next) not in known]
        return {"judged": True, "errors": [error.to_json() for error in moved],
                "once": any(error.location not in refused for error in moved),
                "exit": max((error.exit_code for error in moved), default=EXIT_OK),
                **({"rewritten": found.rewritten} if found.rewritten else {})}

    def _apart(self, git: Git, told: Told, label: str) -> tuple[checking.Outcome, checking.Outcome | None]:
        """The tree `label` judged twice in the files the rewritten work changes, the one set a line of it can stand in:
        told the old tips, and told nothing, the ledgers read as a read's (ADR-22.2.5). Where no citation can be
        read, what stopped the reading, and None."""
        reach = checking.Reach(git, self.index, label, self._cache, self._answered_view, first=True)
        if reach.stop is not None:
            return checking.run(git, self.index, label, False, self._cache, self._answered_view, reach=reach), None
        tree, state = reach.configured[:2]
        files = frozenset(changed_files(git, tree, told, state.coordinate))
        told_so, told_nothing = (checking.run(git, self.index, label, False, self._cache, self._answered_view, reach=reach,
                                              only=files, was=was) for was in (told, NOTHING))
        return told_so, told_nothing

    def _left(self, git: Git, left: list[str], judged: checking.Outcome) -> dict[str, Any]:
        """What the commit hook says of the lines a commit writes again after a `git reset` from `left`, the last commit
        left first (ADR-6.2, `again`): `left`, each one that `judged`, the check just made, passes; `alike`; `positions`,
        the Addresses of either that a list position gives. Whatever fails here is `unread`, with its cause: the check's
        answer stands, and the commit goes on."""
        taken = judged.snapshot
        refused = {error.location for error in (*judged.errors, *(judged.debt or ()))}
        names = taken.state.names.files if taken.state.names is not None else ()
        stored = [checking.TESSERA_DIR.rstrip("/"), *("" if registry.path == ROOT else registry.path
                                                      for registry in taken.state.registries.values()), *names]

        def told(tip: Told, files: frozenset[str]) -> dict[str, Any]:
            return checking.run(git, self.index, STAGED, False, self._cache, self._ledgers_read, reach=taken.reach,
                                snapshot=taken, only=files, was=tip).rewritten

        cited = [token for token in judged.tokens.values() if isinstance(token, Citation)]
        again = WrittenAgain(git, taken.tree, cited, list(dict.fromkeys(stored)), told)
        try:
            said = gitio.serve_apart(lambda: again.said(left))
        except Exception as exc:
            if not isinstance(exc, (TesseraError, OSError)):
                print("\n".join(map(visible, traceback.format_exc().splitlines())), file=sys.stderr, flush=True)
            return {"unread": {"cause": cause_of(again.lost() or exc, self.worktree), "was": left[0]}}
        lines = [item for item in said.get("left", ()) if item["location"] not in refused]
        positions = {*said.get("unproved", ()), *(item["position"] for item in lines if "position" in item)}
        return {name: value for name, value in {
            "left": [{name: value for name, value in item.items() if name != "position"} for item in lines],
            "alike": said.get("alike", []), "positions": sorted(positions, key=in_number)}.items() if value}

    def fix(self, plan_only: bool, paths: list[str] | None = None, *was: str) -> dict[str, Any]:
        """`tessr fix [<path>…] [--plan]` (ADR-26.2.5, ADR-26.2.25.7): `check --tree worktree`'s judgement of the whole
        working tree, the first configuration judged by its own while the default branch holds none, as the CLI's
        `check` asks (`first`, ADR-8.2), so that a `next: tessr fix` printed before the first landing does what it
        says, the notice that configuration's landing is owed being `check`'s and the commit hook's alone; with the
        plan of every finding whose `next:` names exactly one rewrite of its text and no other
        choice (`_fix_plan`), written only in the run's scope: with no path, every file `citations.debt` does not
        list; with `paths`, repository paths the door resolved, the files they name alone, a folder naming every file
        under it, debt files included. A path that names no file or folder of the working tree, or lies outside it or
        under `.git`, is refused `E-CLI-USAGE` before anything is read. The plan writes nothing, the act writes each
        file the plan rewrites, refused before any write when a file's git conversion changes more than its line
        endings, and lists them as `written`. The answer holds no finding (AC-368): the plan and its counts are
        `fix_plan`'s, its `paths` the repository paths named, `.` for the root, and `tessr check` lists the rest; its
        `exit` is the judgement's findings', an Unfinished finding setting none (`Outcome.findings_exit`, ADR-26.2.13).
        Nothing is committed, staged or
        written to a ledger: `next` stages each file the act wrote, and each path whose change a rewrite it wrote
        follows (`Rewrite.follows`) while its working-tree file differs from the index (`_unstaged`), in path order, so that `check
        --tree staged` and the commit hook judge them as written; when it wrote none, as on a plan, the merge that a finding
        it leaves waits for (ADR-5.2), else None. `was`, as
        `check` reads it."""
        told = told_by_hand(self.git, was)
        named = [self._fix_path(path) for path in paths or []]
        judged = checking.run(self.git, self.index, WORKTREE, False, self._cache, self._ledgers_read,
                              _buffers(None), None, False, plan_shapes=True, first=True, was=told)
        outcome = {**{key: value for key, value in _told(judged.to_json(), told).items()
                      if key not in (*FINDING_LISTS, "first", "rewritten")},
                   "exit": judged.findings_exit}
        if judged.counted is not None:  # It fetches nothing, and nothing else in its answer tells whether a fetch could help.
            outcome["missing_next"] = replace(judged.counted, observed=self._answers(
                self.runtime.answered,
                judged.snapshot.state, {key: head for key, head in judged.ledgers.items() if head is not None})).next()
        scope = (lambda path: any(name in ("", ROOT) or path == name or path.startswith(name + "/") for name in named)) \
            if paths else self._outside_debt()
        before, after, follows = self._fix_plan(judged.errors, judged.planned_shapes, judged.unfinished, outcome,
                                        judged.debt or [], scope, [path or ROOT for path in paths or []])
        if not plan_only:
            for path in after:
                ownfiles.put(self.worktree, path, after[path], before[path])
        written = [] if plan_only else self._placed(after)
        staged = sorted({*written, *self._unstaged(follows)} if written else written,
                        key=lambda path: path.encode("utf-8", "surrogateescape"))
        merge = next((error.next for error in judged.errors if error.next.startswith("git merge ")), None)
        return {**outcome, "plan": plan_only, "written": written,
                "next": landings.stage(staged) or merge}

    def _placed(self, paths: Iterable[str]) -> list[str]:
        """The true path of each file of `paths` that a command wrote, once each (`ownfiles.place`)."""
        return list(dict.fromkeys(ownfiles.place(self.worktree, path) for path in paths))

    def _outside_debt(self) -> Callable[[str], bool]:
        """Whether a path is outside the files the working tree's `citations.debt` lists, the scope of a `tessr fix`
        given no path (ADR-26.2.25.7); every path when that configuration does not validate, which lists no debt
        `check` reads, and whose refusal the judgement reports."""
        try:
            state = validate_worktree(self.git)
        except TesseraError:
            return lambda path: True
        return lambda path: not state.in_debt(path)

    def _fix_path(self, path: str) -> str:
        """`path`, a repository path the door resolved from a `tessr fix` operand (ADR-26.2.25.7), when it names a file
        or a folder of the working tree; refused `E-CLI-USAGE` otherwise (`wire.fix_path_refusal`)."""
        refused = wire.fix_path_refusal(self.worktree, path)
        if refused is not None:
            raise refused
        return path

    def _fix_plan(self, errors: list[Diagnostic], shapes: list[Diagnostic], unfinished: list[Diagnostic],
                  outcome: dict[str, Any], debt: list[Diagnostic], scope: Callable[[str], bool] = lambda path: True,
                  paths: list[str] | None = None) -> tuple[dict[str, bytes], set[str]]:
        """`tessr fix`'s additions to `outcome` (ADR-26.2.5): `fix_plan`, the diff of every finding holding
        exactly one rewrite that is no answer of a choice (`Diagnostic.choice`, ADR-7.2), with the counts planned and
        not planned; `rewrites`, one `{"location", "code", "rewrites", "planned"}` per finding of the judgement or
        unfinished finding holding a rewrite, `planned` true when the diff holds its rewrite and false for one of a
        choice (ADR-26.2.24.1), in
        `check`'s order, the findings themselves left to `tessr check`; and `shapes`, the shape findings C6 gives the
        working tree judged as a staged tree, each with its `rewrites`, a `granted` field's day planned, every other
        not planned (ADR-8.2). An unfinished `E-CITE-FROM` (`unfinished`) holding the identity judge's one certain rewrite
        of its Address (ADR-8.2) is planned and counted planned: it stays an unfinished finding, since a rewrite never
        moves where the Citation stands, so it is never counted not planned. A debt finding (`debt`, ADR-26.2.25.7)
        holding one rewrite is planned and counted planned, so `fix <path>` pays debt down; one it withholds is never
        counted not planned, since debt blocks no commit. A rewrite is planned only in a file of the run's `scope`
        (ADR-26.2.25.7); one outside it is listed with `"outside": true` and counted apart: `outside_left`, the
        findings of the verdict, with `paths` given; `debt_left`, the debt findings. `paths`, the operands as given.
        History is never judged, so never rewritten. Returns each file the plan rewrites, in path order, with its bytes
        after the rewrite, and the paths whose change a planned rewrite follows (`Rewrite.follows`)."""
        edits: dict[str, list[tuple[int, int, int, str]]] = {}
        follows: set[str] = set()
        shown = []
        for shape in shapes:
            shown.append({**shape.to_json(), "rewrites": [item.to_json() for item in shape.rewrites]})

        def inside(finding: Diagnostic) -> bool:
            return all(scope(item.path) for item in finding.rewrites)

        paid: list[str] = []

        def plan(findings: Iterable[Diagnostic]) -> tuple[int, int]:
            """The one rewrite of each finding holding exactly one that is no answer of a choice
            (`Diagnostic.choice`), planned when its file is in the run's scope; how many are, and how many are not
            for their file alone. A paid debt entry's (`E-DEBT-STALE`, ADR-8.2) is the entry deleted from
            `citations.debt`, the one write `fix` makes to the configuration, never its string rewritten in place."""
            count = left = 0
            for finding in findings:
                if not _plannable(finding):
                    continue
                if not inside(finding):
                    left += 1
                    continue
                (item,) = finding.rewrites
                if finding.code == "E-DEBT-STALE":
                    paid.append(toml.loads(f"v = {item.old}")["v"])
                    count += 1
                    continue
                edits.setdefault(item.path, []).append((item.line, item.start, item.end, item.new))
                follows.update(item.follows)
                count += 1
            return count, left

        planned, outside = plan([*errors, *shapes])
        plannable = sum(1 for finding in [*errors, *shapes] if _plannable(finding))
        behind = [error for error in unfinished if error.code == "E-CITE-FROM"]
        drafted, drafted_outside = plan(behind)
        repaid, debt_left = plan(debt)
        offered = [{"location": finding.location, "code": finding.code,
                    "rewrites": [item.to_json() for item in finding.rewrites],
                    "planned": _plannable(finding) and inside(finding), "outside": not inside(finding)}
                   for finding in [*errors, *behind, *debt] if finding.rewrites]
        WorktreeTree(self.git, "worktree", head_commit(self.git)).rewritable(list(edits))
        touched, before, after, diff = _planned(lambda path: clonefiles.judged(self.worktree / path), edits)
        if paid:
            from ..migrations import migrate as migration

            declared = ownfiles.held(self.worktree, REGISTRIES_FILE)
            text = declared.decode("utf-8")
            ending = detect.line_ending(text)
            dropped = detect.with_ending(detect.drop_citation_entries(detect.as_lf(text, ending), "debt", set(paid)),
                                         ending).encode("utf-8")
            touched = sorted({*touched, REGISTRIES_FILE}, key=lambda path: path.encode("utf-8", "surrogateescape"))
            before, after = {**before, REGISTRIES_FILE: declared}, {**after, REGISTRIES_FILE: dropped}
            diff = "".join(migration.unified(path, before[path], after[path]) for path in touched)
        outcome["fix_plan"] = {"diff": diff, "planned": planned + drafted + repaid,
                               "not_planned": len(errors) + len(shapes) - plannable, "shapes": shown,
                               "rewrites": offered, "paths": list(paths or []),
                               "outside_left": outside + drafted_outside if paths else 0, "debt_left": debt_left}
        return before, {path: after[path] for path in touched}, follows

    def brief(self, argument: str, tree_label: str, overlay: dict[str, str] | None = None,
              short: bool = False, listed: Any = None, refresh: Refresh | None = None,
              offset: int | None = None, named: bool = False) -> dict[str, Any]:
        """`tessr brief [--short] <term> [--tree …]`: reads the ledgers as last fetched, or as the CLI door's
        lazy fetch brings them (`_lazily`), writes nothing; the short brief is the long one with its coverage and its
        neighbours as counts, a row's cites listed (ADR-10.2). `listed`, one of `BRIEF_LISTS` (the MCP door's `list`),
        answers the long brief's coordinate, node line and that one list alone (`briefing.listed`,
        `briefing.neighbour_page`); `offset`, given without bounds by the command line's `--list`, pages a neighbour
        list by `briefing.PAGE` items. `listed` with `short` is refused, as is any other value, before anything is
        read. `named`, which the command line's text asks for, adds `global`, the Global registry's key and its
        prefixes, by which the text names a global entry by its name, never its number (ADR-23.2.10); the JSON a
        program reads is unchanged. An argument written with this repository's own scope is read bare
        (`own_argument`, ADR-30.2.6), `resolved.argument` keeping it as written."""
        brief_usage(listed, short)

        def built(reach: checking.Reach, configuration: dict[str, Any], fetched: bool) -> dict[str, Any]:
            tree, state = reach.configured[0], reach.configured[1]
            counted.append(reach.counted)
            foreign = foreign_scopes.foreign_argument(argument, state)
            if foreign is not None:
                view = foreign_scopes.read_view(self.git, self.index, state, foreign[0])
                held = replace(reach.ledgers, answered=reach.observed or self._answers(self.runtime.answered, state, reach.ledgers.refs))
                graph = briefing.Graph(self.git, self.index, state, tree, self._judged_view(state, tree, view=held))
                global_.append(state.names)
                judging.append(view.state)
                return {**foreign_scopes.briefed(view, foreign[1], fetched, short, graph),
                        **foreign_scopes.read_notice(self.git, view), "configuration": configuration}
            bare = foreign_scopes.own_argument(argument, state)
            heads = self._read_view(reach, bare, f"tessr brief {operand(argument)}")
            refused = resolution.former_refusal(state, bare, "brief", lambda: drafts.granted_all(state, heads),
                                                (" --short" if short else "")
                                                + (f" --tree {operand(tree_label)}" if tree_label != "worktree" else ""))
            if refused is not None:
                raise refused
            payload = briefing.build(self.git, self.index, state, tree, heads,
                                     resolution.relaxed_reading(state, bare) or bare, fetched, short)
            leftout.answering(payload["node"]["path"])
            if bare != argument:
                payload["resolved"] = {**payload["resolved"], "argument": argument}
            global_.append(state.names)
            judging.append(state)
            return {**payload, "configuration": configuration,
                    **({"outcome_lists": state.outcome_lists} if state.outcome_lists is not None else {})}

        global_: list[GlobalRegistry | None] = []
        judging: list[DesiredState] = []
        counted: list[checking.Counted | None] = []
        answer = self._lazily(argument, tree_label, _buffers(overlay), refresh, True, built)
        noticed = {key: answer[key] for key in ("scopes", *(("resolved",) if named else ())) if key in answer}
        answer = {**brief_shaped(answer, listed, short, offset,
                                 lambda key: briefing.row_node(judging[-1], key)), **noticed}
        answer = _counting(counted[-1], answer)
        names = global_[-1] if global_ else None
        if named and names is not None:
            answer = {**answer, "global": {"key": names.key, "prefixes": [names.prefix, *names.former]}}
        return answer

    def hint(self, text: str, tree_label: str) -> dict[str, Any]:
        """`POST /v1/hint` (ADR-22): the declared addresses a prompt names, in the judged tree (the working
        tree), stamped with that tree's coordinate; reads the ledgers as last fetched, writes nothing, and never
        writes or logs the prompt's text. Where a fetch could bring declared Ledgers (`checking.never_fetched`), the
        answer is `unfetched`: before any projection where the clone holds none, else with no item of their registries,
        the Global registry's creation then left unread; a Global registry whose creation is not read yet gets `reading`
        (`_hint_creation`, ADR-22.2.4)."""
        with self._hint_prompts:
            self._hint_answering += 1
        try:
            reach = self._reach(tree_label, read=True)
            tree, state, _ = self._configured(reach)
            coordinate = checking.stamp(self.git, tree, state)
            view = self._answered_view(state)
            unread = checking.never_fetched(self.git, self.index, state, view, reach.declares)
            if unread and not checking.fetched(state, view.refs):
                return {"coordinate": coordinate, **hints.unfetched(text)}
            creation, named = ((_unread, False) if state.names is not None and state.names.key in unread
                               else self._hint_creation(state, tree, view, coordinate))
            projection = checking.project(self.git, self.index, state, tree, view, creation=creation)
            if projection.shallow is not None:
                raise TesseraError(projection.shallow)
            graph = briefing.Graph(self.git, self.index, state, tree, projection.heads)
            return _counting(checking.counted(state, view.refs, reach.declares, view.answered), {
                "coordinate": coordinate, **hints.hint(hints.Clone(graph), text, lambda: self._titles(graph), named,
                                                       state.scope, _prefixes(state, unread))}, under="missing_ledgers")
        finally:
            with self._hint_prompts:
                self._hint_answering -= 1
                self._hint_prompts.notify_all()

    def _after_prompts(self) -> None:
        """The background build's pause before each document: it waits while a hint is answered, so a prompt never
        shares the interpreter with the build (ADR-22.2.1: the build runs off every prompt's path)."""
        with self._hint_prompts:
            self._hint_prompts.wait_for(lambda: self._hint_answering == 0)

    def _hint_creation(self, state: DesiredState, tree: Tree, view: checking.LedgerView, coordinate: dict[str, Any]
                       ) -> tuple[Callable[[], naming_rows.Creation | None] | None, bool]:
        """What a hint reads of the Global registry's creation (ADR-22.2.4), and whether it reads it: nothing to read
        (None) where no Global registry is declared or its Ledger is in the view; else the creation kept in memory for
        its key (`_creation_key`), or read on the prompt's path where the Derived index says the background build read
        it, every record it reads being there (`HINT_CREATION`); else none read, the background build started, and
        the answer `reading`, never the creation computed from every document on the prompt's path."""
        if state.names is None or state.names.key in view.refs:
            return None, True
        key = _creation_key(self.git, state, view, coordinate)
        slot = canonical_json(key)
        with self._hint_lock:
            held = self._hint_creations.get(slot)
        if held is None and self.index.get(HINT_CREATION, key) is not None:
            held = self._created(state, tree, view, slot, _nothing)
        if held is None:
            self._build_hint((state, tree, view, key), None)
            return _unread, False
        return _held(held), True

    def _created(self, state: DesiredState, tree: Tree, view: checking.LedgerView, slot: bytes,
                 between: Callable[[], None]) -> naming_rows.Creation | TesseraError:
        """The Global registry's creation on `tree`, or its refusal, kept in memory under `slot` for the last
        `HINT_TABLES` slots, none kept once the request's reader has failed (ADR-29.2.2); `between` runs before each
        file its scans read."""
        try:
            held: naming_rows.Creation | TesseraError = naming.creation(
                self.git, self.index, state, tree, view.floors.get(state.names.prefix), state.coordinate, between)
        except TesseraError as refusal:
            held = refusal
        if failed() or not leftout.complete():
            return held
        if isinstance(held, TesseraError):
            # Kept with its frames, it would keep the variables of the command that met it (ADR-3.2.2, *Secrets*).
            held.__traceback__ = held.__context__ = held.__cause__ = None
        with self._hint_lock:
            self._hint_creations.pop(slot, None)
            self._hint_creations[slot] = held
            while len(self._hint_creations) > HINT_TABLES:
                self._hint_creations.pop(next(iter(self._hint_creations)))
        return held

    def _titles(self, graph: briefing.Graph) -> hints.Titles | None:
        """The judged tree's title table, kept for the last `HINT_TABLES` keys it was computed for (ADR-22), or None
        while it is incomplete (ADR-22.2.1): a prompt tokenises at most `hints.PROMPT_TOKENISE_BYTES` of documents
        whose token sets the index lacks, in memory only; past that bound it starts the background build, unless one
        runs, and gets None. A table kept for another key is never used for this one. The engine's start builds
        nothing: a build at start would run git and write records no request asked for, concurrently with the
        request that started the engine (AC-31: the index's bytes follow from the requests it served)."""
        key = hints.title_key(graph)
        table = self._kept_titles(key)
        if table is not None:
            return table
        corpus = hints.Corpus(graph)
        known = self._hint_sets.known(corpus)
        if hints.missing_bytes(corpus, known) > hints.PROMPT_TOKENISE_BYTES:
            self._build_hint(None, (key, corpus))
            return None
        titled, sections = corpus.titled(_nothing)
        table = hints.Titles(corpus.policy, titled,
                             self._hint_sets.complete(corpus, known, record=False, between=_nothing), sections)
        self._keep_titles(key, table)
        return table

    def _kept_titles(self, key: str) -> hints.Titles | None:
        """The title table kept under `key`, made the most recent; None when none is."""
        with self._hint_lock:
            table = self._hint_tables.pop(key, None)
            if table is not None:
                self._hint_tables[key] = table
        return table

    def _build_hint(self, creation: tuple[DesiredState, Tree, checking.LedgerView, dict[str, Any]] | None,
                    titles: tuple[str, hints.Corpus] | None) -> None:
        """The hint's one background build (ADR-22.2.4), started unless one runs: `creation`, the Global registry's
        creation to read, first, kept in memory and its `HINT_CREATION` record written, then the title table of the
        tree it judges, or `titles`, a title table's key and corpus. The title table: the titles of the corpus first,
        which records every node table they parse, then every token set, each missing one tokenised and recorded,
        then its table kept under its key. In that order a document whose token set is recorded has its node table
        recorded too, so a prompt that finds the sets within its bound never parses a corpus the build has not
        finished parsing. The build pauses before each document while a hint is answered (`_after_prompts`). It
        reads git as one request of its own (`gitio.serve`): a failure of its reader leaves no record, no creation and
        no table (ADR-29.2.2). No build starts in a request whose reader has failed: what it would read may hold what a
        call site computed from that failure."""
        if failed():
            return
        with self._hint_lock:
            if self._hint_building:
                return
            self._hint_building = True

        def build() -> None:
            table = titles
            if creation is not None:
                state, tree, view, key = creation
                held = self._created(state, tree, view, canonical_json(key), self._after_prompts)
                if failed() or not leftout.complete():
                    return
                self.index.put(HINT_CREATION, key, True)
                graph = briefing.Graph(self.git, self.index, state, tree, checking.project(
                    self.git, self.index, state, tree, view, creation=_held(held)).heads)
                found = hints.title_key(graph)
                if self._kept_titles(found) is not None:
                    return
                table = (found, hints.Corpus(graph))
            key, corpus = table
            titled, sections = corpus.titled(self._after_prompts)
            sets = self._hint_sets.complete(corpus, self._hint_sets.known(corpus), record=True,
                                            between=self._after_prompts)
            self._keep_titles(key, hints.Titles(corpus.policy, titled, sets, sections))

        def run() -> None:
            try:
                with leftout.request(leaves=True):
                    gitio.serve(build)
            finally:
                with self._hint_lock:
                    self._hint_building = False

        threading.Thread(target=carried(run), daemon=True).start()

    def _keep_titles(self, key: str, table: hints.Titles) -> None:
        """`table` kept under `key`, the oldest past `HINT_TABLES` dropped; none kept once the request's reader has
        failed (ADR-29.2.2), nor one that leaves out a file (`leftout.complete`)."""
        if failed() or not leftout.complete():
            return
        with self._hint_lock:
            self._hint_tables.pop(key, None)
            self._hint_tables[key] = table
            while len(self._hint_tables) > HINT_TABLES:
                self._hint_tables.pop(next(iter(self._hint_tables)))

    # -- the registry reads: kinds and list (UGD-21, ADR-12.2) ---------------------------------------------

    def kinds(self) -> dict[str, Any]:
        """`GET /v1/kinds` (the MCP door's `kinds`): every declared registry in key order, with its counter
        and row counts by state from its ledger as last fetched (or local), the address forms it serves, and
        `highest`, the last Address `list` gives of it in the default tree (ADR-12.2), null, as its counter, where a
        fetch could bring its Ledger (`checking.never_fetched`, ADR-22.2.5); reads only."""
        state, configuration = self.read_desired()
        tree, judging, _ = self.judged(self.default_tree, read=True)
        view = self._answered_view(state)
        same = ((judging.coordinate, judging.remote, tuple(judging.ledger_keys()))
                == (state.coordinate, state.remote, tuple(state.ledger_keys())))
        graph = briefing.Graph(self.git, self.index, judging, tree,
                               self._judged_view(judging, tree, reads=True, view=view if same else None))
        unread = checking.never_fetched(self.git, self.index, state, view)
        return _counting(checking.counted(state, view.refs, observed=view.answered), {
            "registries": [{**row, "highest": None} if row["registry"] in unread else row
                           for row in _with_highest(self._kind_rows(state, view), graph)], "configuration": configuration})

    def _kind_rows(self, state: DesiredState, view: checking.LedgerView) -> list[dict[str, Any]]:
        """Each Registry `state` declares, the Global registry last, as `kinds` lists it, its Ledgers those of `view`."""
        heads = dict(view.heads)
        if state.names is not None:
            heads[state.names.key] = checking.names_head(self.git, state, view.refs)
        return self._kind_rows_in(state, heads)

    def _kind_rows_in(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None]) -> list[dict[str, Any]]:
        """`_kind_rows`, every counter and count read from the heads `heads`, the Global registry's among them: a
        tree's, its drafted acts applied (ADR-34.2.9), for a read that judges a tree."""
        registries = []
        for key in sorted(state.registries):
            registry = state.registries[key]
            head = heads.get(key)
            rows = head.rows if head is not None else ()
            counts = {name: sum(1 for row in rows if row.state == name)
                      for name in (ledger.ACTIVE, ledger.RETIRED, ledger.RELEASED, ledger.REMOVED)}
            registries.append({"registry": key, "prefix": registry.prefix, "title": registry.title,
                               "lifetime": registry.lifetime, "storage": registry.kind, "path": registry.path,
                               "counter": head.counter if head is not None else None, "counts": counts,
                               "forms": _address_forms(registry), "declared": _declared(registry)})
        if state.names is not None:
            names = state.names
            head = heads.get(names.key)
            counts = {name: sum(1 for row in (head.rows if head is not None else ()) if row.state == name)
                      for name in (ledger.ACTIVE, ledger.RETIRED, ledger.RELEASED, ledger.REMOVED)}
            registries.append({"registry": names.key, "prefix": names.prefix, "title": names.title,
                               "lifetime": DURABLE, "storage": "global", "path": ", ".join(names.files),
                               "counter": None if head is None or head.projected else head.counter, "counts": counts,
                               "forms": [{"form": "id"}], "declared": _declared(names), "global": True})
        return registries

    def registry_entries(self, key: str, tree_label: str, offset: int, refresh: Refresh | None = None) -> dict[str, Any]:
        """`tessr status <registry> [--tree …] [--offset n]` (`POST /v1/registry`, ADR-26.2.4): the Registry's row as
        `kinds` lists it, as `kind`, then its numbers as `list` lists them, both read from the one configuration the
        judged tree selects, under one stamp, whose `ledger_digest` names the Ledger heads its counter and its states
        were read from (ADR-26.2.20). `refresh`, the CLI door's lazy fetch, is run once where a
        fetch could bring the Registry's Ledger (`checking.Reach.never_fetched`), and a fetch that answers shows it (ADR-26.2.4 as amended on
        2026-12-08); where nothing does, the counter is unknown, `null`, the counts `null`, no number is listed,
        `fetched` is false and `next` the fetch, then this `status` again. A Registry whose Ledger is absent is read
        as its projection (ADR-8.2): its counter the projection's and `"projected": true`; where the projection leaves
        it undecided, the counter and the counts `null`, no number listed, and `next` the one `check` gives its
        `E-CHECK-LEDGER`."""
        reach, refreshed = self._reach(tree_label, read=True), False
        if reach.readable and reach.never_fetched(key) and refresh is not None and refresh() is not None:
            reach, refreshed = self._reach(tree_label, observed=True, read=True), True
        tree, state, configuration = self._configured(reach)
        again = f"tessr status {operand(key)}"
        stamped = self._ledger_stamp(state, _freshness(reach, refreshed))
        if reach.never_fetched(key):
            listed = self._entries(tree, state, configuration, key, offset, reach.projection.heads)
            kind = next(row for row in self._kind_rows_in(state, reach.projection.heads) if row["registry"] == key)
            return {**listed, "entries": [], "kind": {**kind, "counter": None, "counts": None, "fetched": False,
                                                      "highest": None},
                    "next": f"{FETCH_NEXT} && {again}", **stamped}
        projection = reach.projection
        if projection.shallow is not None:
            raise TesseraError(projection.shallow)
        listed = self._entries(tree, state, configuration, key, offset, projection.heads)
        kind = next(row for row in _with_highest(self._kind_rows_in(state, projection.heads), briefing.Graph(
            self.git, self.index, state, tree, projection.heads)) if row["registry"] == key)
        if key in state.registries and key not in reach.ledgers.refs:
            if key in projection.undecided:
                return {**listed, "entries": [], "kind": {**kind, "counter": None, "counts": None, "highest": None},
                        "next": reach.ledger_refusal(key, again).next, **stamped}
            kind = {**kind, "projected": True}
        return _counting(reach.counted, {**listed, "kind": kind, **stamped}, asked=key not in state.registries)

    def list_entries(self, key: str, tree_label: str, offset: int) -> dict[str, Any]:
        """`POST /v1/list` (the MCP door's `list`): every allocated number of one registry, ascending, with its
        title, its state as `resolve` judges it in that tree, its path and the line of its root; `offset` drops the
        numbers before that position (a bounded request's offset is the bounds' own). It needs the Ledger of `key`
        (`_needed_view`)."""
        reach = self._reach(tree_label, read=True)
        tree, state, configuration = self._configured(reach)
        heads = self._needed_view(reach, [key] if state.declares_ledger(key) else [], _status_of)
        return _counting(reach.counted, self._entries(tree, state, configuration, key, offset, heads),
                         asked=key not in state.registries)

    def _undrafted(self, tree: Tree, state: DesiredState, judged: naming_rows.NamesJudgement
                   ) -> list[naming_rows.DeclaringRow]:
        """The rows of which the Ledger at hand holds no name (`NamesJudgement.unnumbered`), those a `draft` line of the
        tree names aside: a draft is told as one. None where there is no Ledger, whose names are counted instead."""
        rows = judged.unnumbered() if judged.head is not None and not judged.counted else []
        if not rows:
            return rows
        drafted_rows = {member for _, _, member in movesfile.read(tree, state.as_declared).named_drafts}
        return [row for row in rows if not any(
            f"{row.path}#{naming_rows.name_key(declared.name, state.slugs)}" in drafted_rows for declared in row.names)]

    def _left_out(self, state: DesiredState, rows: list[naming_rows.DeclaringRow], named: bool = True) -> dict[str, Any]:
        """`unregistered`, what a read that leaves out `rows` says of them (ADR-23.2.6): their first names and how many
        `more`, none where it could not search which it leaves out (`named`), and the way to their numbers, the fetch
        of a newer Ledger, then the adoption; nothing for none."""
        if not rows:
            return {}
        adopts = adopting(*dict.fromkeys(row.path for row in rows))
        names = list(dict.fromkeys(row.names[0].name for row in rows)) if named else []
        more = len(names) - UNREGISTERED_MAX
        return {"unregistered": {
            "registry": state.names.key, "names": names[:UNREGISTERED_MAX], **({"more": more} if more > 0 else {}),
            "next": adopts if state.local_mode else f"{checking.OLDER_LEDGER}if this notice stays: {adopts}"}}

    def _entries(self, tree: Tree, state: DesiredState, configuration: dict[str, Any], key: str,
                 offset: int, heads: dict[str, ledger.LedgerHead | None]) -> dict[str, Any]:
        """`key`'s numbers in `tree` as `list` answers them, an undeclared key refused `E-MINT-REGISTRY`. A global
        entry is answered with the row that declares it, a retired one too: a retired name whose row a declaring file
        still holds is a tombstone (ADR-26.2.24.11). A retired entry no row declares is answered with the primary name
        its ledger row records (`ledger_primary`). Each global entry lists, `names`, every name of it the tree does not
        read active, as `naming_rows.name_state` answers it, in the order of the ledger's names record (ADR-34.2.8); and the names that
        the ledger does not hold are said to be left out (`_left_out`).
        `heads`, the ledger heads the tree is judged against."""
        graph = briefing.Graph(self.git, self.index, state, tree, heads)
        if state.names is not None and key == state.names.key:
            entries = []
            bindings = graph.names.bindings()
            ended: dict[int, list[dict[str, Any]]] = {}
            for name, bound in bindings.items():
                if bound.state != ledger.ACTIVE:
                    ended.setdefault(bound.number, []).append(naming_rows.name_state(graph.names, bound))
            rows = {row.number: row for row in graph.names.head.rows} if graph.names.head is not None else {}
            for number in sorted(graph.names.entries):
                entry_state = graph.names.entries[number]
                row = resolution.global_row(tree, graph.names, number)
                title = row["name"] if row else (
                    naming_rows.ledger_primary(rows[number], bindings, state.slugs) if entry_state == ledger.RETIRED else None)
                entries.append({"address": state.names.entry_id(number), "title": title,
                                "state": entry_state, "path": row["path"] if row else None,
                                "line": row["line"] if row else None, "names": ended.get(number, [])})
            return {"registry": key, "coordinate": checking.stamp(self.git, tree, state), "entries": entries[offset:],
                    "configuration": configuration,
                    **self._left_out(state, self._undrafted(tree, state, graph.names))}
        registry = self._registry(state, key, lambda: f"tessr status {operand(key)}")
        judgement = graph.judgements[key]
        entries = []
        for number in sorted(judgement.entries):
            entry = judgement.entries[number]
            root = graph.spans(registry, entry)[:1] if entry.declares else []
            entries.append({"address": entry.entry_id, "title": root[0].title if root else None, "state": entry.state,
                            "path": entry.path if root else None, "line": root[0].line if root else None})
        return {"registry": key, "coordinate": checking.stamp(self.git, tree, state), "entries": entries[offset:],
                "configuration": configuration}

    # -- find (ADR-36) -------------------------------------------------------------------------------------------

    def find(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST /v1/find` (`tessr find`, the MCP door's `find`, ADR-36): one Registry of the Judged tree narrowed in
        four stages by what its configuration declares, each hit in its node. The query is read against the
        declarations before any Ledger or document is (`find.parsed`): a Registry, a field, a value or a section they
        do not declare is refused with the tree's configuration alone read. The tree is then judged as `list` judges
        it, and the answer carries its stamp. `bounds`, a door's, are the outer ones (ADR-12.2): no more results than
        its `max_results`, and the last hits left out until the answer fits its `max_bytes`. It needs the Ledger of
        the Registry it names, or every declared one's (`_needed_view`, ADR-22.2.5). Reads only: it writes no file and
        no Ledger, and the engine fetches before it only as ADR-22.2.5 says (`_fetched_first`)."""
        reach = self._reach(str(body.get("tree", self.default_tree)), read=True)
        tree, state, configuration = self._configured(reach)
        declarations = _declarations(state)

        def graph() -> briefing.Graph:
            named = [row for row in declarations if body.get("registry") in (row["registry"], row["prefix"])]
            keys = [row["registry"] for row in named[:1] or declarations]
            return briefing.Graph(self.git, self.index, state, tree, self._needed_view(reach, keys, _status_of))

        source = finder_parts.Cloned(state, tree, graph)

        def told(query: finder.Query, answer: dict[str, Any]) -> dict[str, Any]:
            named = state.names is not None and query.row is not None and query.key == state.names.key
            if reach.counted is not None:
                return reach.counted.told(answer, asked=named)
            if not named and (state.names is None or not query.every):
                return answer
            rows = self._undrafted(tree, state, source.graph.names)
            left = finder.left_out(query, answer, source.unnumbered(rows))
            return {**answer, **self._left_out(state, rows if left is None else [rows[-entry.number - 1] for entry in left],
                                               left is not None)}

        return find_answer(body, declarations, state.slugs, source,
                           lambda: _with_highest(self._kind_rows_in(state, source.graph.heads), source.graph),
                           lambda: {"coordinate": checking.stamp(self.git, tree, state), "configuration": configuration,
                                    **self._ledger_digest(state)}, state.scope, clone_measure(state), told)

    # -- the Knowledge graph (ADR-30.2.1) -------------------------------------------------------------------

    def graph(self, tree_label: str) -> dict[str, Any]:
        """`POST /v1/graph` (`tessr system graph`, ADR-30.2.1, AC-323): what a brief answers for every node of one
        Judged tree at once (`knowledge.answer`), under one stamp. The tree, its configuration and the Ledger view are
        read once, by one reading (`checking.Reach`): `check` judges that reading first, its findings the citations'
        codes, its foreign verdicts the foreign citations' and its stamp the graph's; the heads it was judged against,
        the `kinds` rows and `ledger_digest` all come from that one view. A tree whose judgement `check` stops before
        C4 is refused with its findings, and so is one whose names' numbers would only be counted (ADR-23.2.6): a file
        outlives its notice. It never fetches and writes nothing but the Derived index.

        The answer is a function of the commit and of what the clone fetched, never of the clone's depth or of a clock
        (ADR-30.2.1, second amendment of 2026-12-13): **every shallow clone is refused** `E-CHECK-SHALLOW`, one cut at
        the horizon its configuration declares included, which `check` judges as a full one, since an ended Entry's last
        text lies past the boundary; `committed` is the commit's own committer date, `null` for a tree that is no
        commit; `verdict` the exit and the count of findings of the one judgement the answer reads, and `foreign`, how
        many of them are foreign Citations `check` refuses at a scope it declares (`scopes.judged`); `identity` the
        repository's fingerprint as the clone holds it (`ledger.identity_ref`), fetched with the ledgers; and each
        `kinds` row's `ledger` the Ledger head `ledger_digest` was computed from."""
        reach = checking.Reach(self.git, self.index, tree_label, self._cache, self._ledgers_read)
        outcome = checking.run(self.git, self.index, tree_label, False, self._cache, self._ledgers_read, reach=reach)
        if reach.stop is not None:
            raise TesseraError(outcome.errors)
        if self.git.is_shallow():
            raise TesseraError(checking.shallow_refusal(self.git, tree_label, None).errors)
        if reach.counted is not None:
            raise TesseraError(reach.counted.refusal(self._drafting() is not None))
        tree, state, configuration = self._configured(reach)
        coordinate = outcome.coordinate
        projection = reach.projection
        if projection.shallow is not None:
            raise TesseraError(projection.shallow)
        view = reach.ledgers
        refused = outcome.foreign.findings if outcome.foreign is not None else []
        graph = briefing.Graph(self.git, self.index, state, tree, projection.heads)
        untracked = [item.link for item in outcome.untracked_links or []]
        kinds = [{**row, "ledger": view.refs.get(row["registry"])}
                 for row in self._kind_rows_in(state, projection.heads)]
        return {"format": knowledge.FORMAT, "coordinate": coordinate, "configuration": configuration,
                "ledger_digest": ledger_digest({key: view.refs.get(key) for key in state.ledger_keys()}),
                "fetched": None,
                "committed": committer_instant(self.git, tree.commit) if tree.kind == "commit" else None,
                "verdict": {"exit": outcome.exit, "findings": len(outcome.errors),
                            "foreign": sum(error in refused for error in outcome.errors)},
                "identity": ledger.read_identity(self.git, ledger.identity_ref(state.remote)),
                "kinds": kinds, **knowledge.answer(graph, outcome.errors, untracked, outcome.foreign)}

    # -- the LSP door's reads (UGD-21) ---------------------------------------------------------

    def _graph(self, overlay: dict[str, str] | None) -> briefing.Graph:
        """The working tree with the editor buffers overlaid, its entries and its citation table."""
        return self._read_graph(overlay)[0]

    def _read_graph(self, overlay: dict[str, str] | None) -> tuple[briefing.Graph, checking.Reach]:
        """`_graph`, and the reading it was made from."""
        reach = self._reach(WORKTREE, _buffers(overlay), read=True)
        tree, state, _ = self._configured(reach)
        heads = self._judged_view(state, tree, view=reach.ledgers)
        return briefing.Graph(self.git, self.index, state, tree, heads), reach

    def _asked_graph(self, address: str, overlay: dict[str, str] | None) -> tuple[briefing.Graph, checking.Reach]:
        """`_read_graph` for a read of `address`, which needs the Ledger of the Registry it names (`_read_view`), refused
        as `brief` of it is; an Address of a foreign scope names none here."""
        reach = self._reach(WORKTREE, _buffers(overlay), read=True)
        tree, state, _ = self._configured(reach)
        heads = (self._judged_view(state, tree, view=reach.ledgers)
                 if foreign_scopes.foreign_argument(address, state) is not None
                 else self._read_view(reach, foreign_scopes.own_argument(address, state),
                                      f"tessr brief {operand(address)}"))
        return briefing.Graph(self.git, self.index, state, tree, heads), reach

    def _lenient_graph(self, overlay: dict[str, str] | None) -> tuple[briefing.Graph | None, checking.Reach]:
        """The warm graph (AC-225): `_build_lenient_graph`'s graph and reach, answered from the slot when the key
        computed now equals the kept one's, else built, and kept when the key computed again after the build equals
        the one computed before it and the request's reader has not failed (ADR-29.2.2). The slot is read once and
        replaced whole, never under a lock.
        Each request that reads the graph shares what is not read for it (`leftout.share`): a file that a later request
        fails on, in what the graph computes lazily, is said by every one that holds it, and the graph is not read again."""
        buffers = _buffers(overlay)
        key = self._warm_key(buffers)
        kept = self._warm
        if key is not None and kept is not None and kept.key == key and not kept.left.every():
            leftout.share(kept.left)
            self._operation.read, self._operation.coordinate = kept.read, kept.coordinate
            return kept.graph, kept.reach
        graph, reach = self._build_lenient_graph(buffers)
        if key is not None and self._warm_key(buffers) == key and not failed() and leftout.complete():
            self._warm = kept = Warm(key, graph, reach, getattr(self._operation, "read", False),
                                     getattr(self._operation, "coordinate", None), leftout.Left())
            leftout.share(kept.left)
        return graph, reach

    def _warm_key(self, buffers: dict[str, bytes]) -> bytes | None:
        """The warm graph's key (ADR-25.2.10): a SHA-256 digest over every input its build reads, in the table's order.
        The refs (`show-ref --head`); the index file's bytes; the build's own listing of the tracked paths whose stat
        data differs from the index (`diff-files --name-only`, `trees.MODIFIED`), then the listing of the untracked,
        not ignored files (`ls-files -o --exclude-standard`), then each path either lists, in listing order, its bytes,
        link target or absence; the attributes git applies to every listed or buffered path (`check-attr -a`); the configuration
        as git resolves it (`config --list`); for each remote it declares (a `remote.<name>.url` key), in name order,
        the output of `symbolic-ref --quiet refs/remotes/<name>/HEAD`: the ref the record names, empty when the clone
        records none (the refs hold only the object the record resolves to, the same for two branches at one commit);
        the bytes of `shallow`, `info/grafts` and `objects/info/alternates`; the working tree's moves file
        (`.tessera/moves`) and the configuration file, each as C1 opens it (`_named_item`); the
        High-water file, whose marks a judgement reads (`Allocator.marked`, ADR-2.2); what the clone's last fetch
        answers for (`Runtime.answered`, ADR-22.2.5); each buffer's path, bytes and
        whether the disk holds a regular file there, in path order; and each Scope's store
        (`_stores`): its name and its `HEAD`'s bytes or absence, then for each store holding a `HEAD`, every ref
        (`for-each-ref`), its configuration (`config --list -z`, both run in the store, never read through
        `scopes.held_refs`, which a request remembers) and the bytes of its `shallow`, `info/grafts` and
        `objects/info/alternates`. The first five git processes and each store's two start together, the
        `symbolic-ref` reads once the configuration's listing has named the remotes. None, so nothing is kept, where
        one of them fails."""
        files = self._warm_files
        if files is None:
            located = self.git.check("rev-parse", *(arg for name in WARM_GIT_FILES for arg in ("--git-path", name)))
            files = tuple(Path(self.worktree) / line for line in located.lines)
            if not failed():
                self._warm_files = files
        index_file, *history_files = files
        buffered = sorted((path.encode("utf-8", "surrogateescape"), data) for path, data in buffers.items())
        stores = _stores(self.git.git_dir().joinpath(*foreign_scopes.STORES))
        holding = [path for _, path, _, held in stores if held]
        with ExitStack() as running:
            refs, modifying, untracking, attributes, configuration = [
                running.enter_context(self.git.start(*args, piped_input=args[0] == "check-attr")) for args in (
                    ("show-ref", "--head"), MODIFIED, ("ls-files", "-z", "-o", "--exclude-standard"),
                    ("check-attr", "-a", "-z", "--stdin"), ("config", "--list", "-z"))]
            started = [[running.enter_context(foreign_scopes.store_git(path).start(*args))
                        for args in (("for-each-ref",), ("config", "--list", "-z"))] for path in holding]
            modified, untracked = self.git.finish(modifying), self.git.finish(untracking)
            paths = [path for done in (modified, untracked) for path in done.stdout.split(b"\0") if path]
            attributed = self.git.finish(attributes, b"".join(path + b"\0" for path in
                                                              [*paths, *(path for path, _ in buffered)]))
            shown = self.git.finish(refs)
            configured = self.git.finish(configuration)
            remotes = sorted({key[len(b"remote."):-len(b".url")] for key in
                              (entry.partition(b"\n")[0] for entry in configured.stdout.split(b"\0"))
                              if key.startswith(b"remote.") and key.endswith(b".url") and len(key) > len(b"remote..url")})
            records = [running.enter_context(self.git.start(
                "symbolic-ref", "--quiet", f"refs/remotes/{name.decode('utf-8', 'surrogateescape')}/HEAD"))
                for name in remotes]
            recorded = [self.git.finish(record) for record in records]
            read = [[self.git.finish(process) for process in pair] for pair in started]
        if (any(done.returncode != 0 or gitio.broken_ref(done) for done in (
                modified, untracked, attributed, configured, *(done for pair in read for done in pair)))
                or shown.returncode not in (0, 1) or (shown.returncode == 1 and shown.stdout)
                or any(done.returncode not in (0, 1) for done in recorded)):
            return None
        root = os.fsencode(self.worktree)
        digest = hashlib.sha256()
        _keyed(digest, b"refs", shown.stdout)
        _keyed(digest, *_disk_item(os.fsencode(index_file)))
        _keyed(digest, b"modified", modified.stdout)
        _keyed(digest, b"untracked", untracked.stdout)
        for path in paths:
            _keyed(digest, *_disk_item(os.path.join(root, path)))
        _keyed(digest, b"attributes", attributed.stdout)
        _keyed(digest, b"configuration", configured.stdout)
        for name, done in zip(remotes, recorded):
            _keyed(digest, b"remote", name)
            # A record always names a ref, so an empty output means no record: the output alone is exact.
            _keyed(digest, b"head", done.stdout)
        for path in history_files:
            _keyed(digest, *_disk_item(os.fsencode(path)))
        _keyed(digest, *_named_item(self.worktree, movesfile.MOVES_FILE))
        _keyed(digest, *_named_item(self.worktree, REGISTRIES_FILE))
        _keyed(digest, *_disk_item(os.fsencode(self.runtime.high_water_path)))
        _keyed(digest, b"answered", json.dumps(self.runtime.answered).encode())
        for path, data in buffered:
            _keyed(digest, b"buffer", path)
            _keyed(digest, b"bytes", data)
            _keyed(digest, b"regular", b"1" if stat.S_ISREG(_lstat_mode(os.path.join(root, path))) else b"0")
        for name, _, head, _ in stores:
            _keyed(digest, b"store", name)
            _keyed(digest, *head)
        for path, (store_refs, store_configuration) in zip(holding, read):
            _keyed(digest, b"store refs", store_refs.stdout)
            _keyed(digest, b"store configuration", store_configuration.stdout)
            for name in WARM_GIT_FILES[1:]:
                _keyed(digest, *_disk_item(os.fsencode(path / name)))
        return digest.digest()

    def _build_lenient_graph(self, buffers: dict[str, bytes]) -> tuple[briefing.Graph | None, checking.Reach]:
        """The LSP door's hover, definition, references, completion and semantic tokens (UGD-7.1): the
        graph `_graph` reads, and the working tree's `checking.Reach`, which says whether the default branch's
        configuration stands in for the working tree's (it is not `readable`) and whether `check` judges its
        citations. A working tree whose `.tessera/` is unreadable (C1's E-CONFIG-SYNTAX, -SCHEMA,
        -SOURCE) is read with the desired state, located by the working tree's own names or, when it cannot name
        them or the default branch it names is absent from the clone (AC-83), by `HEAD`'s committed `.tessera/`; the
        graph is None when that copy cannot name them either, or when
        the default branch they name cannot be read (it is absent, or holds no `.tessera/`, as on a branch that adds
        Tessera before it lands), whichever configuration code that read carries (AC-83). A readable working tree
        is judged against the ledger heads of the reach's own projection, as `check` judges it."""
        reach = checking.Reach(self.git, self.index, WORKTREE, self._cache, self._answered_view, buffers, read=True)
        try:
            tree, state, _ = self._configured(reach)
        except TesseraError as exc:
            if not any(error.code in checking.UNREADABLE for error in exc.diagnostics):
                raise
            try:
                locate_coordinate(self.git)
                pointers = None
            except TesseraError:
                pointers = head_pointers(self.git)
                if pointers is None:
                    return None, reach
            try:
                state = self.desired(pointers)
            except TesseraError as unread:
                if not any(error.code in checking.UNREADABLE for error in unread.diagnostics):
                    raise
                return None, reach
            tree = WorktreeTree(self.git, WORKTREE, head_commit(self.git), buffers)
            return briefing.Graph(self.git, self.index, state, tree, self._judged_view(state, tree, reads=True)), reach
        return briefing.Graph(self.git, self.index, state, tree, reach.projection.heads), reach

    def _at(self, graph: briefing.Graph, body: dict[str, Any]) -> tuple[briefing.Graph, str, int, int, str]:
        units = _units(body.get("units"))
        path, line = str(body.get("path", "")), int(body.get("line", 1))
        column = navigation.from_units(navigation.Lines(graph.tree).text(path, line), int(body.get("character", 0)),
                                       units)
        return graph, path, line, column, units

    def locate(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST /v1/locate`: hover's card and definition's location for the citation or node at a position, and
        whether they were read with the default branch's configuration (`unreadable_configuration`);
        `{UNANSWERED: True}` when no configuration can be read."""
        graph, reach = self._lenient_graph(body.get("overlay"))
        if graph is None:
            return {UNANSWERED: True}
        located = self._foreign_located(*self._at(graph, body))
        return {**(located if located is not None else _counting(reach.counted, navigation.locate(*self._at(graph, body)))),
                "unreadable_configuration": not reach.readable}

    def _foreign_located(self, graph: briefing.Graph, path: str, line: int, column: int,
                         units: str) -> dict[str, Any] | None:
        """`locate` on a foreign Citation (ADR-33.2.5, ADR-33.2.9): its token's range, the hover card of its node read
        from its scope's store, and the definition the local clone setting opens (`scopes.definition`), None without
        it, the card then carrying the setting to write as `clone_setting`, `{"scope", "command"}`; a card of None
        where the Address does not resolve there. None off a foreign Citation. The card is read once
        per graph (`Graph.foreign_card`), so a hit runs no git process beyond the key's; the clone's file, which no key
        reads, is read by each request and never kept."""
        token = _foreign_token(graph, path, line, column)
        if token is None:
            return None
        lines = navigation.Lines(graph.tree)
        answer = {"address": token.written, "range": lines.range(path, line, token.start, token.end, units),
                  "card": None, "definition": None}
        found = graph.foreign_card(token.scope, token.address, lambda: self._foreign_card(token.scope, token.address))
        if found is None:
            return answer
        unopened = None if found.clone is not None else {"scope": token.scope,
                                                         "command": foreign_scopes.clone_command(token.scope)}
        return {**answer, "card": {**found.card, "address": token.written, "clone_setting": unopened},
                "definition": foreign_scopes.definition(found)}

    def _foreign_citers(self, graph: briefing.Graph, token: ForeignCitation, include_declaration: bool,
                        units: str) -> dict[str, Any]:
        """References on a foreign Citation (ADR-33.2.5): this repository's Citations of its Address
        (`scopes.citers_of`), which need no setting; with `include_declaration`, first the node's heading in the local
        clone the setting names, where definition opens it, None without one. Nothing, as on a local Citation that
        does not resolve (AC-83), where its card is None: the scope unfetched, or the Address not resolving there."""
        found = graph.foreign_card(token.scope, token.address, lambda: self._foreign_card(token.scope, token.address))
        if found is None:
            return {"address": None, "declaration": None, "citers": []}
        view = foreign_scopes.read_view(self.git, self.index, graph.state, token.scope)
        answer = foreign_scopes.citers_of(view, token.address, graph, units)
        opened = foreign_scopes.definition(found) if include_declaration else None
        declaration = None if opened is None else {"path": opened["path"], "address": answer["address"],
                                                   "range": {"line": opened["line"], "start": 0, "end": 0}}
        return {**answer, "declaration": declaration}

    def _foreign_card(self, scope: str, address: str) -> foreign_scopes.Card | None:
        """The card of `address` read in the store of `scope` (`scopes.card_of`), None where the scope was never
        fetched, its configuration cannot be read at the tip, or the Address does not resolve there."""
        view = foreign_scopes.opened(self.git, self.index, scope)
        if view is None or view.state is None:
            return None
        try:
            found = foreign_scopes.resolved(view, address, False)
        except TesseraError:
            return None
        heads = {key: view.head(key) for key in view.state.ledger_keys()}
        shown = navigation.card(briefing.Graph(view.git, self.index, view.state, view.tree, heads), found)
        return foreign_scopes.card_of(view, found, shown)

    def text_links(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST /v1/text-links` (terminal links): the links of one text (a terminal line, a reply's lines),
        its first `hints.INPUT_BYTES` bytes read as the hint reads a prompt's (`hints.judged_text`), each with its
        offsets in `units` and its `kind` as the editor's semantic tokens classify it (`navigation.text_links`:
        `opens`, `refused`, `retired`, the working tree's `check.Reach` judging the refusals), one that opens with
        its card and definition as `/v1/locate` answers them, read from the warm graph (`_lenient_graph`);
        `{UNANSWERED: True}` when no configuration can be read. Its `coordinate` is the
        default-branch commit every response carries (`Engine.read`), as `/v1/locate`'s is, never the working tree's
        stamp: the door consumes the answer within the request and never reads it, so no `git status` and no
        `hash-object` (UGD-21, the coordinate)."""
        tree = str(body.get("tree", WORKTREE))
        if tree != WORKTREE:
            raise fail("E-CLI-USAGE", "tree", "the links of a text are read in the working tree", f'"{WORKTREE}"',
                       f'"{tree}"', f'send "tree": "{WORKTREE}"')
        graph, reach = self._lenient_graph(body.get("overlay"))
        if graph is None:
            return {UNANSWERED: True}
        text = hints.judged_text(str(body.get("text", "")))
        links = [] if text is None else navigation.text_links(graph, text, _units(body.get("units")), reach)
        return _counting(reach.counted, {"links": links})

    def citers(self, body: dict[str, Any], stamped: bool) -> dict[str, Any]:
        """`POST /v1/citers`: the citers of an address, or of the node or resolving citation at a position
        (`navigation.reference_target`: no address on a citation that does not resolve, AC-83), an address written
        with this repository's own scope read bare (`own_argument`, ADR-30.2.6). `stamped` (an
        answer through the MCP door, UGD-21) carries the coordinate stamp of the tree it read
        in place of the default-branch commit, refuses an unreadable working-tree configuration, and needs the Ledger
        of the Registry its address names (`_asked_graph`);
        the LSP door's answer is read as `_lenient_graph` reads, `{UNANSWERED: True}` when no configuration can
        be read."""
        if not stamped:
            graph, reach = self._lenient_graph(body.get("overlay"))
        elif body.get("address") is not None:
            graph, reach = self._asked_graph(str(body["address"]), body.get("overlay"))
        else:
            graph, reach = self._read_graph(body.get("overlay"))
        if graph is None:
            return {UNANSWERED: True}
        if body.get("address") is not None:
            address, units = str(body["address"]), _units(body.get("units"))
        else:
            graph, path, line, column, units = self._at(graph, body)
            token = _foreign_token(graph, path, line, column)
            if token is not None:
                found = self._foreign_citers(graph, token, bool(body.get("include_declaration", False)), units)
                return _counting(reach.counted, {"coordinate": checking.stamp(self.git, graph.tree, graph.state),
                                                 **found} if stamped else found)
            target = navigation.reference_target(graph, path, line, column)
            address = None if target is None else target.address
        foreign = foreign_scopes.foreign_argument(address, graph.state) if address is not None else None
        if foreign is not None:
            view = foreign_scopes.read_view(self.git, self.index, graph.state, foreign[0])
            found = foreign_scopes.citers_of(view, foreign[1], graph, units)
        else:
            found = ({"address": None, "declaration": None, "citers": []} if address is None
                     else navigation.citers(graph, foreign_scopes.own_argument(address, graph.state),
                                            bool(body.get("include_declaration", False)), units))
        return _counting(reach.counted, {"coordinate": checking.stamp(self.git, graph.tree, graph.state),
                                         **found} if stamped else found)

    def cites(self, address: str) -> dict[str, Any]:
        """`POST /v1/cites` (UGD-21): the brief's cites of the node at `address`, in the working tree, stamped
        with that tree's coordinate, as the brief is; `address` written with this repository's own scope is read bare
        (`own_argument`, ADR-30.2.6). It needs the Ledger of the Registry the address names (`_asked_graph`)."""
        graph, reach = self._asked_graph(address, None)
        foreign = foreign_scopes.foreign_argument(address, graph.state)
        if foreign is not None:
            view = foreign_scopes.read_view(self.git, self.index, graph.state, foreign[0])
            return {"coordinate": checking.stamp(self.git, graph.tree, graph.state),
                    **foreign_scopes.cites_of(view, foreign[1])}
        return _counting(reach.counted, {"coordinate": checking.stamp(self.git, graph.tree, graph.state),
                                         **briefing.node_cites(graph, foreign_scopes.own_argument(address, graph.state))})

    def complete(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST /v1/complete`: the completions at a position (the editor's body, `{"path", "line", "character"}`), the
        hover card of the Citation an editor's item writes (`{"card": <label>}`, `completionItem/resolve`,
        ADR-25.2.13), with whether it was read with the default branch's configuration, as `locate` answers it; or a
        shell's word of a completion kind (`{"kind", "word"}`, ADR-31.2.7); `{UNANSWERED: True}` when no
        configuration can be read. Each reads the warm graph of the working tree; none fetches nor writes."""
        graph, reach = self._lenient_graph(body.get("overlay") if "kind" not in body else None)
        if graph is None:
            return {UNANSWERED: True}
        if "kind" in body:
            return self._shell_complete(graph, str(body["kind"]), str(body.get("word", "")))
        if "card" in body:
            return _counting(reach.counted, {"card": navigation.completion_card(graph, str(body["card"])),
                                             "unreadable_configuration": not reach.readable})
        return navigation.complete(*self._at(graph, body))

    def _shell_complete(self, graph: briefing.Graph, kind: str, word: str) -> dict[str, Any]:
        """The shell's candidates for `word` of the completion `kind` (ADR-31.2.5), continued past 200
        (`continuation.continued`), stamped with the working tree's coordinate and the Ledger heads' digest, so two
        answers of one stamp are one answer (ADR-31.2.8). Each candidate is `[candidate, "word" | "stem",
        description]`."""
        state = graph.state
        if kind == "registry":
            listed = [(key, registry.title) for key, registry in state.registries.items()]
            if state.names is not None:
                listed.append((state.names.key, state.names.title))
            candidates = [(key, navigation.WORD, title) for key, title in listed if key.startswith(word)]
        elif kind == "tree":
            candidates = [(name, navigation.WORD, said) for name, said in self._revisions() if name.startswith(word)]
        elif kind == "revision":
            candidates = [(name, navigation.WORD, said) for name, said in self._revisions()[len(NAMED_TREES):]
                          if name.startswith(word)]
        elif kind in SHELL_KINDS:
            candidates = navigation.shell_candidates(graph, kind, word)
        else:
            raise fail("E-CLI-USAGE", "kind", "no completion kind of the engine is named so",
                       f"one of registry, tree, revision, {', '.join(sorted(SHELL_KINDS))}", sent(kind),
                       "send a kind the engine completes")
        return {"coordinate": checking.stamp(self.git, graph.tree, state), **self._ledger_digest(state),
                "candidates": [list(candidate) for candidate in continued(candidates)]}

    def _revisions(self) -> list[tuple[str, str]]:
        """`tree`'s candidates (ADR-31.2.5): the three named trees, `HEAD`, then the local branches and the tags,
        each group in byte order, with their descriptions."""
        listed = self.git.check("for-each-ref", "--format=%(refname)", "refs/heads", "refs/tags").lines
        branches = sorted((ref[len("refs/heads/"):] for ref in listed if ref.startswith("refs/heads/")),
                          key=lambda name: name.encode("utf-8", "surrogateescape"))
        tags = sorted((ref[len("refs/tags/"):] for ref in listed if ref.startswith("refs/tags/")),
                      key=lambda name: name.encode("utf-8", "surrogateescape"))
        return [*NAMED_TREES, ("HEAD", "HEAD"), *((name, "branch") for name in branches),
                *((name, "tag") for name in tags)]

    def citations(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST /v1/citations`: the ranges of a file's citations that have a definition; of those with no location
        that cite a retired entry whose file or row is gone, carrying `retired`, or that `check` refuses where they
        stand, carrying `refused`; and of its definition spans, each carrying `declaration` (UGD-5); with
        `"definitions": true`, each citation that opens also carries its `definition` as `/v1/locate` answers it (the
        Markdown preview's spans); `{UNANSWERED: True}` when no configuration can be read. Both are served
        from the file's classification the warm graph keeps per path and unit (`Graph.classification`,
        AC-231), computed by the first of them on that graph."""
        graph, reach = self._lenient_graph(body.get("overlay"))
        if graph is None:
            return {UNANSWERED: True}
        path, units = str(body.get("path", "")), _units(body.get("units"))
        ranges = graph.classification(path, units, lambda: navigation.classification(graph, path, units, reach))
        return navigation.served(ranges, body.get("definitions") is True)

    def rename(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST /v1/rename`: a label or anchor rename's plan (`new_name` given) or its preparation; never applied
        by the engine. The edits are computed by `renumber`'s planner over the same rewriter."""
        graph, path, line, column, units = self._at(self._graph(body.get("overlay")), body)
        new_name = body.get("new_name")
        result = navigation.rename(graph, path, line, column, None if new_name is None else str(new_name), units)
        plan = result.pop("plan", None)
        if plan is not None:
            graph.tree.rewritable(list(plan))
            _, _, _, result["diff"] = _planned(graph.tree.shown, plan)
        return result

    def brief_at(self, body: dict[str, Any]) -> dict[str, Any]:
        """The long brief of the address or the word at a position (the LSP's `tessr.brief` command), a global entry
        named by its name in the text the door renders when the request is `named` (ADR-23.2.10)."""
        graph, path, line, column, _ = self._at(self._graph(body.get("overlay")), body)
        term = navigation.term_at(graph, path, line, column)
        if term is None:
            raise fail("E-BRIEF-TERM", f"{path}:{line}:{column + 1}", "no address and no word at this position",
                       "an address or a term under the cursor", "nothing", "place the cursor on an address or a term")
        return self.brief(term, "worktree", body.get("overlay"), named=body.get("named") is True)

    def hooks_install(self, plan: bool = False) -> dict[str, Any]:
        """`tessr setup hooks` (ADR-26.2.18): the `pre-commit`, `pre-merge-commit`, `post-merge` and `post-rewrite` hooks,
        each `exec tessr system <hook>` under `git rev-parse --git-path hooks`, byte-determined by the hook and the tool version. Each
        path is judged alone, in `HOOKS`' order: one that is free, or holds a hook Tessera wrote, is written; one that
        holds another hook is never written, and is listed `unchanged` when it carries the gate's verdict (`_gate`),
        else under `foreign`, which the door names with its notice; a hook whose line runs the gate in another form is
        also listed under `lost`, `{"path", "line", "runs"}`, the line the door's notice names and the command it runs,
        from which alone the door prints that notice; one whose gate line ends it before the commands below, in the same
        shape, under `stops`; one git cannot run as written, under `crlf`. It refuses no hook that it finds, only a link
        that leads one, or the configuration, out of the clone, and a folder that cannot be made (`_allow_hooks`), before
        it writes any: it wrote what it may. Every hook is read before one is written, so a hook that the account may not
        read, and a folder at a hook's name, are refused before any too (`hooksfolder.refusing`). Then the lines of
        Tessera's in git's own fetch
        configuration (`_fetch_lines`, ADR-2.2), under `fetch`, and, when the view then holds no Ledger of a Registry the
        working tree's configuration declares, `next`, the fetch that brings them. Under `plan` (`init --plan`,
        ADR-26.2.24.3) it writes nothing and answers what it would write, `changed` as the run would set it."""
        hooks: list[dict[str, Any]] = []
        foreign: list[str] = []
        lost: list[dict[str, Any]] = []
        stops: list[dict[str, Any]] = []
        crlf: list[str] = []
        self._allow_hooks()
        found: list[tuple[str, Path, bytes | None]] = []
        for hook in HOOKS:
            path = hooksfolder.hook_path(self.git, hook)
            if beyond(path):
                foreign.append(hooksfolder.shown(self.worktree, path))
                continue
            with hooksfolder.refusing(self.worktree, path.parent):
                hooksfolder.replaceable(path)
                found.append((hook, path, ownfiles.configured(self.worktree, path)))
        for hook, path, before in found:
            shown = ownfiles.shown(self.worktree, path)
            if before is not None and not before.startswith(_hook_marker(hook)):
                gate = _gate(before, hook)
                if gate.recognised:
                    hooks.append({"path": shown, "changed": False})
                    continue
                foreign.append(shown)
                if gate.crlf:
                    crlf.append(shown)
                elif gate.line is not None:
                    (stops if gate.stops else lost).append({"path": shown, "line": gate.line, "runs": gate.runs})
                continue
            script = hook_script(hook, product_version()).encode("utf-8")
            if before != script and not plan:
                with hooksfolder.refusing(self.worktree, path.parent):
                    inside = ownfiles.below(self.worktree, path)
                    for name in inside:
                        ownfiles.write(self.worktree, name, script, before, mode=0o755)
                    if not inside:  # the account's own folder, or git's
                        make_folder(path.parent)
                        write_atomic(path, script, mode=0o755, before=before)
            hooks.append({"path": shown, "changed": before != script})
        fetch, unfetched = self._fetch_lines(plan)
        return {"hooks": hooks, **({"plan": True} if plan else {}), **({"foreign": foreign} if foreign else {}),
                **({"lost": lost} if lost else {}), **({"stops": stops} if stops else {}), **({"crlf": crlf} if crlf else {}),
                **({"fetch": fetch} if fetch is not None else {}),
                **({"next": FETCH_NEXT} if unfetched and not plan else {})}

    def _allow_hooks(self) -> None:
        """What `hooks_install` refuses, for it and for each act that writes a file before it."""
        ownfiles.allow(self.worktree, REGISTRIES_FILE)
        for hook in HOOKS:
            path = hooksfolder.hook_path(self.git, hook)
            if beyond(path):
                continue
            with hooksfolder.refusing(self.worktree, path.parent):
                ownfiles.allow(self.worktree, *ownfiles.below(self.worktree, path))
                hooksfolder.makeable(path.parent)
        if is_root():  # git writes its own configuration by its path, after the hooks
            self._fetch_lines(plan=True)

    def _fetch_lines(self, plan: bool) -> tuple[dict[str, Any] | None, bool]:
        """`tessr setup hooks`' lines of Tessera's in git's own fetch configuration (ADR-2.2): the clone left holding
        the four values of `remote.<R>.fetch` under `<R>`, the remote the working tree's `allocator.remote` names, and
        no other line of Tessera's (`fetchlines.plan`), written unless `plan`; answered as `fetchlines.Repair.to_json`,
        and whether the view then holds no Ledger of a Registry the working tree declares. None, and nothing written,
        in Local mode, where `<R>` is no remote of the clone, and where the working tree holds no configuration that
        validates, which names no remote."""
        try:
            state = validate_worktree(self.git)
        except TesseraError:
            return None, False
        if state.local_mode or not fetchlines.is_remote(self.git, state.remote):
            return None, False
        repair = fetchlines.plan(self.git, state.remote)
        fetchlines.allow(self.git, repair)
        if not plan:
            fetchlines.apply(self.git, repair)
        view = self.allocator(state).fetched_view()
        return repair.to_json(), any(key not in view for key in state.ledger_keys())

    def _hooked(self) -> bool:
        """Whether this clone's `pre-commit` hook runs the gate: one Tessera wrote (ADR-26.2.11's marker), or another
        that carries its verdict (`_gate`). Root says so of a hook outside the clone, which it leaves alone. One that a
        link leads out of the clone does not: `tessr setup hooks`, which this answer names, refuses it, as it refuses a
        folder that the account may not read, and one that Windows and git take for two."""
        try:
            path = hooksfolder.hook_path(self.git, HOOKS[0])
            if beyond(path):
                return True
            if is_root() and any(ownfiles.leads_out(self.worktree, name) for name in ownfiles.below(self.worktree, path)):
                return False
            script = ownfiles.configured(self.worktree, path)
        except (ownfiles.LeadsOut, hooksfolder.TwoFolders, PermissionError):
            return False
        return script is not None and (script.startswith(_hook_marker(HOOKS[0])) or _gate(script, HOOKS[0]).recognised)

    def renumber(self, plan_only: bool, pairs: list[tuple[str, str]], *was: str) -> dict[str, Any]:
        """`tessr fix renumber <from>=<to>… [--plan]` (ADR-26.2.5): rewrite every citation of each `<from>`
        refused E-CITE-IDENTITY to its `<to>` (none for `-`), and append each move to the working tree's moves file
        (`moves.SectionMove`), refused `E-MOVES-CONFLICT` before any write where a line it holds gives the same section
        another target. It writes no ledger and needs no remote, never a commit nor the git index. It judges with
        `check --tree worktree`'s configuration selection (UGD-7.1), so it rewrites exactly the citations `check`
        refuses, `was` and the squash not yet committed read as `check` reads them. A request with no pair is refused:
        `tessr fix` rewrites every stale citation."""
        if not pairs:
            raise fail("E-CLI-USAGE", "pairs", "renumber takes one or more pairs", "<from>=<to>…", "none",
                       "send one pair or more; to rewrite every stale citation instead: tessr fix")
        _check_pairs(pairs)
        told = told_by_hand(self.git, was)
        tree, state, configuration = self.judged(WORKTREE)
        for source, _ in pairs:
            parsed = parse_address(source)
            prefix = parsed.prefix if parsed is not None else provisional_prefix(source.split(".", 1)[0])
            if prefix is None or not any(reg.prefix == prefix for reg in state.registries.values()):
                raise fail("E-RENUMBER-SOURCE", source, "no citation of this address is refused E-CITE-IDENTITY",
                           "an address of a declared registry's entry", source,
                           "list the refused citations: tessr check --tree worktree")
        heads = self._judged_view(state, tree)
        adopted = released.Renumbered([], [], [], [])
        judgements = self._judge(state, heads, tree)
        reader = released.Released(self.git, self.index, state, judgements, tree)
        for source, target in pairs:
            adoption = released.adoption_next(reader, source) if released.is_released(reader, source) else None
            self._renumber_target(state, heads, tree, target, adoption)
        held = movesfile.read(tree, state.as_declared).through(lambda: drafts.granted_all(state, heads))
        moved = [pair for pair in pairs if not released.is_released(reader, pair[0])]
        table = citation_table(self.git, tree, state, self.index, judgements)
        rewriting = Rewriting(self.git, tree, table, told)
        if len(moved) < len(pairs):
            adopted = released.renumber_pairs(reader, heads, table, state.in_history, held,
                                              [pair for pair in pairs if pair not in moved])
        self._moved_already(state, heads, tree, held, moved, rewriting)
        rewrites, records = self._paired_rewrites(state, heads, tree, moved, rewriting) if moved else ([], [])
        rewrites, records = sorted(rewrites + adopted.rewrites, key=_location), records + adopted.sections
        for record in records:
            clash = next((line for line, move in held.keyed_lines() if movesfile.clashes(record, move)), None)
            if clash is not None:
                raise _moves_conflict(clash.number, record.source, record.target)
        for source, target in adopted.released:
            clash = next((line for line, given, named in held.released_lines() if given == source and named != target),
                         None)
            if clash is not None:
                raise TesseraError(movesfile.released_refused(clash.number, source, target))
        edits = _citation_edits(rewrites)
        lines = [record.line() for record in records] + [movesfile.released_line(*pair) for pair in adopted.released]
        if plan_only:
            tree.rewritable(list(edits))
            touched, _, _, diff = _planned(lambda path: clonefiles.judged(self.worktree / path), edits)
        else:
            if lines:
                self._allow_moves()
            touched, diff = self._write_rewrites(tree, edits)
            if lines:
                touched += [movesfile.MOVES_FILE, *self._append_moves(lines)]
        return {"plan": plan_only, "diff": diff, "written": [] if plan_only else touched,
                "rewrites": _rewrites_json(rewrites),
                "pairs": [{"from": record.source, "from_title": record.source_title, "to": record.target,
                           "to_title": record.target_title} for record in records],
                "released": [{"from": source, "to": target} for source, target in adopted.released],
                "choices": [{"path": citation.path, "line": citation.line, "column": citation.column,
                             "address": citation.address, "next": choice} for citation, choice in adopted.choices],
                **({"configuration": configuration} if plan_only else {})}

    def _moved_already(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: WorktreeTree,
                       held: movesfile.Moves, pairs: list[tuple[str, str]], rewriting: Rewriting) -> None:
        """`E-MOVES-CONFLICT` before any write for a pair that would write no line, because a `section` line
        of the moves file already covers every break of its `<from>` (no Citation of it is refused `E-CITE-IDENTITY`
        at it), when a line covering one of its citations names another target: the line is found by the key the
        Citation's lineage held where the move covered it (`identity.Verdict.moved`), address, title and body, as
        `check` keys it (`movesfile.SectionMove.covers`). A pair that writes lines is checked on those lines alone,
        against every held line (`movesfile.clashes`, in `renumber`): a break another line already covers is not that
        pair's to answer (AC-278)."""
        lines = held.section_lines()
        if not any(move.source == source and move.target != target for _, move in lines for source, target in pairs):
            return
        verdicts = self._identity(state, heads, tree, rewriting).verdicts
        for source, target in pairs:
            if any(verdict.kind == identity.IDENTITY and verdict.citation.address == source
                   and verdict.broken_at == source for verdict in verdicts):
                continue
            for verdict in verdicts:
                if verdict.citation.address != source or verdict.moved is None or verdict.moved[0] != source:
                    continue
                line = next((line for line, move in lines if move.covers(*verdict.moved) and move.target != target),
                            None)
                if line is not None:
                    raise _moves_conflict(line.number, source, target)

    def _renumber_target(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: WorktreeTree,
                         target: str, adoption: str | None) -> None:
        """`E-RENUMBER-TARGET` before any work for a `<to>` that does not parse or resolve in the working tree, for
        every pair: parsed first, so no operand reaches the resolver unparsed, an operand that is no
        Address, no Provisional id and not `-`, an Address or a Provisional id of a prefix no ledger declares, and a
        Provisional id no draft of the working tree states are each refused as such; any other `<to>` is resolved, an
        Address of a draft the tree states included, its refusal named. `adoption`, for a released `<from>`, is the
        adoption, every refusal's `next:` (`released.adoption_next`)."""
        if target == movesfile.DROPPED:
            return
        head = target.split(".", 1)[0]
        parsed = parse_address(target)
        drafted = provisional_prefix(head) if parsed is None else None
        prefix = parsed.prefix if parsed is not None else drafted
        message, expected = ("the target address does not resolve in the working tree",
                             "an address that resolves, the entry of <from>, or -")
        if prefix is None:
            raise fail("E-RENUMBER-TARGET", target, message, expected,
                       f'"{target}", no address, no Provisional id and not -',
                       adoption or "name the address the section now has; to confirm it: tessr resolve <address>")
        if prefix not in state.prefixes() and prefix not in state.former_prefixes():
            raise fail("E-RENUMBER-TARGET", target, message, expected, f"{prefix}, a prefix no registry declares",
                       adoption or f"name an address of a declared prefix ({', '.join(_keyed_prefixes(state))})")
        registry = next((reg for reg in state.registries.values() if drafted in reg.prefixes), None)
        if registry is not None and state.as_declared(head) not in {
                draft.entry_id for draft in drafts.stated(state, tree, self.index.rows)}:
            raise fail("E-RENUMBER-TARGET", target, message, expected, "no draft of this tree states it",
                       adoption or "if it is mistyped: name an address that resolves; if the draft is not written yet: "
                       f'tessr mint {registry.key} --provisional "<title>"')
        try:
            self._resolve_in(state, heads, tree, target)
        except TesseraError as exc:
            raise fail("E-RENUMBER-TARGET", target, message, expected, exc.diagnostics[0].code,
                       adoption or "name the address the section now has; to confirm it: tessr resolve <address>") from exc

    def _paired_rewrites(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: WorktreeTree,
                         pairs: list[tuple[str, str]], rewriting: Rewriting
                         ) -> tuple[list[tuple[Citation, str]], list[movesfile.SectionMove]]:
        """Each pair's rewrites, every citation of `<from>` refused E-CITE-IDENTITY to `<to>` (none to `-`), and its
        moves: per distinct title and body the refused citations' lineages hold at `<from>` when they break, the line
        `<from>`, that title, `<to>`, the title of the node at `<to>` in the working tree (empty for `<from>`'s entry
        and for `-`), and that body's hash (ADR-6.2); each `<to>` already resolves (`_renumber_target`)."""
        report = self._identity(state, heads, tree, rewriting)
        verdicts = [verdict for verdict in report.verdicts if not state.in_history(verdict.citation.path)]
        rewrites: list[tuple[Citation, str]] = []
        records: set[movesfile.SectionMove] = set()
        for source, target in pairs:
            refused = [verdict for verdict in verdicts
                       if verdict.kind == identity.IDENTITY and verdict.citation.address == source]
            if not refused:
                raise fail("E-RENUMBER-SOURCE", source, "no citation of this address is refused E-CITE-IDENTITY",
                           "a citation refused E-CITE-IDENTITY", "none",
                           "list the refused citations: tessr check --tree worktree")
            if target != movesfile.DROPPED:
                rewrites.extend((verdict.citation, target) for verdict in refused)
            entry = source.split(".", 1)[0]
            title = "" if target in (movesfile.DROPPED, entry) else self._node_title(state, heads, tree, target)
            records.update(movesfile.SectionMove(source, verdict.broken_from, target, title, verdict.broken_body)
                           for verdict in refused if verdict.broken_at == source)
        return sorted(rewrites, key=_location), sorted(records, key=lambda pair: pair.line().encode("utf-8"))

    def _node_title(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: WorktreeTree,
                    address: str) -> str:
        """The title of the node at `address`, which resolves in the working tree: an entry's root title for an entry
        id, a section's title else, a draft's (written with its Provisional id) as any other; empty for an entry of the
        global registry, which holds no section."""
        head = address.split(".", 1)[0]
        parsed = parse_address(address)
        if parsed is None:
            draft = next(draft for draft in drafts.stated(state, tree, self.index.rows) if draft.entry_id == head)
            table = self.index.entry_addresses(draft.registry, draft.path, tree.read(draft.path), head,
                                               draft.row.key if draft.row is not None else None)
        else:
            registry = next((reg for reg in state.registries.values() if reg.prefix == parsed.prefix), None)
            if registry is None:
                return ""
            judgement = self._judge(state, heads, tree)[registry.key]
            entry = judgement.entries[parsed.number]
            data = judgement.data if registry.is_file else tree.read(entry.path)
            table = self.index.entry_addresses(registry, entry.path, data, entry.entry_id, entry.key)
        return next(node[6] for node in [table["root"], *table["nodes"]] if node[0] == address)

    def _stale_rewrites(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                        tree: WorktreeTree) -> tuple[list[tuple[Citation, str]], set[str]]:
        """The stale rewrites of `tree` (`_stale_planned`), planned once per coordinate within the request
        (`_judged_once`), `state` and `heads` compared whole: a validation plans them for its plan, then for its grants,
        then for its rewrites, and the tree its grants wrote is another coordinate."""
        reasons = tuple(sorted((key, head.drafted_reasons) for key, head in heads.items() if head is not None))
        kept, follows = self._judged_once("stale rewrites", self.git, tree, state, (state, heads, reasons),
                                          lambda: self._stale_planned(state, heads, tree))
        return list(kept), set(follows)

    def _judged_once(self, kind: str, git: Git, tree: WorktreeTree, state: DesiredState, inputs: tuple[Any, ...],
                     judge: Callable[[], T]) -> T:
        """What `judge` answers of `tree` judged by `state`, asked once per coordinate within the request
        (ADR-34.2.11.1): the answer of an earlier judgement of the same `kind` whose coordinate
        (`checking.judged_coordinate`) and `inputs` equal this one's, read now, immediately before it is used; else
        `judge` asked, and its answer kept only where the coordinate read again after it is the one read before, so
        no answer is kept that a write made while it ran could have reached. Kept in the request's memory alone
        (`gitio.remembered`), never across requests or processes: a validation applied by its digest in a request
        of its own judges again."""
        held: list[_Judged] = gitio.remembered(JUDGED_ONCE, list)
        coordinate = checking.judged_coordinate(git, tree, state)
        for judged in held:
            if judged.kind == kind and judged.coordinate == coordinate and judged.inputs == inputs:
                return judged.answer
        answer = judge()
        if checking.judged_coordinate(git, tree, state) == coordinate:
            held.append(_Judged(kind, coordinate, inputs, answer))
        return answer

    def _stale_planned(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                       tree: WorktreeTree) -> tuple[list[tuple[Citation, str]], set[str]]:
        """Renumber's planner with no pair: every Citation of the working tree, outside a recorded path, that
        `check --tree worktree` refuses `E-CITE-STALE` with exactly one rewrite, with the Address it is rewritten to, in
        location order: a section its lineage moved (UGD-8.3), a Provisional id the ledger's map records, to its final
        id, and a token written in a former prefix, to the declared one (ADR-1.2), never a token of a prefix
        two ledgers own; never one onto an Entry the tree reads removed or retired, which `check` offers as a choice
        (ADR-26.2.24.1). With them, the paths whose change those rewrites follow (`Rewrite.follows`): a lineage's, and
        the moves file for a released id's Citation its lines rewrite."""
        report = self._identity(state, heads, tree)
        follows = {verdict.citation.location: verdict.diagnostic.rewrites[0].follows for verdict in report.verdicts
                   if verdict.kind == identity.STALE and verdict.diagnostic is not None}
        rewrites = [(verdict.citation, verdict.target) for verdict in report.verdicts
                    if verdict.kind == identity.STALE and not state.in_history(verdict.citation.path)]
        rewrites += self._former_rewrites(state, heads, tree)
        facts = checking.draft_facts(state, heads, tree, self.index)
        granted = facts.granted
        held = movesfile.read(tree, state.as_declared).through(lambda: granted)
        if granted or held.released or held.sections:
            judgements = self._judge(state, heads, tree)
            table = citation_table(self.git, tree, state, self.index,
                                   judgements)
            for citation in table.citations:
                draft = citation.address.split(".", 1)[0]
                if (draft in granted and not state.in_history(citation.path)
                        and (citation.path, citation.line) not in facts.declared):
                    rewrites.append((citation, granted[draft] + citation.address[len(draft):]))
            freed = released.stale_rewrites(released.Released(self.git, self.index, state, judgements, tree),
                                            table, state.in_history, held)
            follows.update((citation.location, (movesfile.MOVES_FILE,)) for citation, _ in freed)
            rewrites += freed
        if not rewrites:
            return [], set()
        named = (naming_rows.judge_names(self.git, state, heads[state.names.key], tree, self.index)
                 if state.names is not None else None)
        targets = checking.Targets(self.git, self.index, state, self._judge(state, heads, tree), named, tree)
        kept = sorted([(citation, new) for citation, new in rewrites
                       if targets.of(new) is None or targets.own(citation.rewritten(new))], key=_location)
        return kept, {path for citation, _ in kept for path in follows.get(citation.location, ())}

    def _stale_apply(self) -> tuple[list[dict[str, Any]], set[str]]:
        """Sync's rewrite of every stale Citation of the working tree, as `tessr fix` rewrites it: the rewrites, and
        the paths whose change they follow (`_stale_rewrites`)."""
        tree, state, _ = self.judged(WORKTREE)
        rewrites, follows = self._stale_rewrites(state, self._judged_view(state, tree), tree)
        self._write_rewrites(tree, _citation_edits(rewrites))
        return _rewrites_json(rewrites), follows

    def _former_rewrites(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                         tree: Tree) -> list[tuple[Citation, str]]:
        """Each token of `tree` written in a former prefix (ADR-1.2) outside history, with its one rewrite: what
        `check` refuses `E-CITE-STALE` for it. A token of a prefix two ledgers own has no one rewrite, and none is
        planned; nor is one of the Global registry's former prefixes, a name's number, which a person replaces by the
        name (ADR-23.2.10)."""
        former = state.former_prefixes()
        if not former:
            return []
        table = citation_table(self.git, tree, state, self.index,
                               self._judge(state, heads, tree), list(former))
        facts: list[checking.Drafts] = []

        def granted() -> dict[str, str]:
            if not facts:
                facts.append(checking.draft_facts(state, heads, tree, self.index))
            return facts[0].granted

        named = state.names.former if state.names is not None else ()
        refusals = [(citation, checking.former_error(state, citation, granted)) for citation in table.former
                    if not state.in_history(citation.path)
                    and not self._names_a_number(citation.address, named)]
        return [(citation, refusal.expected) for citation, refusal in refusals if refusal.rewrites]

    @staticmethod
    def _names_a_number(address: str, former: tuple[str, ...]) -> bool:
        """Whether `address`, a token of a former prefix, is a global entry's number written in one of the Global
        registry's `former` prefixes (ADR-23.2.10); a Provisional id is none."""
        parsed = grammar.parse(address)
        return parsed is not None and parsed.prefix in former

    def readdress(self, plan_only: bool, source: str | None, target: str | None) -> dict[str, Any]:
        """`tessr fix name ["<old name>" "<new name>"] [--plan]` (ADR-23.2.4): rewrite every citation of
        a retired name the working tree no longer declares, those a staged tree refuses `E-CITE-NAME-RETIRED`, to the
        successor the ledger records for it, or every such citation of `<old name>` to `<new name>`, an active name.
        Exactly the matched span is replaced, written on one line; history, a block quote, markdown code, a file read
        whole and an address citation are never rewritten, nor is anything committed, staged or written to a ledger.
        It judges with `check --tree worktree`'s configuration selection (UGD-7.1)."""
        tree, state, configuration = self.judged(WORKTREE)
        registry = state.names
        head = self._judged_view(state, tree)[registry.key] if registry is not None else None
        if source is not None:
            bound = head.binding(target) if head is not None else None
            if bound is None or bound.state != ledger.ACTIVE:
                raise fail("E-READDRESS-TARGET", target, "the new name is not an active name",
                           "a name the ledger binds active", f'"{target}" ' + (bound.state if bound is not None
                                                                              else "bound by no ledger row"),
                           "name an active name; to read one: tessr brief <name>")
        refused = []
        if registry is not None:
            judgement = naming_rows.judge_names(self.git, state, head, tree, self.index)
            (table,) = self._name_tables(state, tree, [naming.name_set(state, judgement)])
            refused = [(citation, bound) for citation, bound in checking.retired_citations(table.names, judgement)
                       if not state.in_history(citation.path)]
        if source is None:
            rewrites = [(citation, bound.successor) for citation, bound in refused if bound.successor]
        else:
            rewrites = [(citation, target) for citation, _ in refused if citation.name == source]
            if not rewrites:
                raise fail("E-READDRESS-SOURCE", source, "no citation of this name is refused E-CITE-NAME-RETIRED",
                           "a retired name the working tree no longer declares, cited outside history", "none",
                           "list the refused citations: tessr check --tree staged")
        edits: dict[str, list[tuple[int, int, int, int, str]]] = {}
        for citation, new in rewrites:
            edits.setdefault(citation.path, []).append((citation.line, citation.start, *citation.last, new))
        tree.rewritable(list(edits))
        touched, before, after, diff = _planned(lambda path: clonefiles.judged(self.worktree / path), edits, rewrite_spans)
        if not plan_only:
            for path in touched:
                ownfiles.put(self.worktree, path, after[path], before[path])
        return {"plan": plan_only, "diff": diff, "written": [] if plan_only else self._placed(touched),
                "rewrites": [{"path": citation.path, "line": citation.line, "column": citation.column,
                              "from": citation.name, "span": citation.span, "to": new} for citation, new in rewrites],
                **({"configuration": configuration} if plan_only else {})}

    def confirm(self, addresses: list[str], plan_only: bool) -> dict[str, Any]:
        """`tessr fix confirm <address>… [--plan]` (ADR-6.2). For each Address, in the order given: per distinct
        (title before the breaking step, title after it, body before it) of its citations refused E-CITE-IDENTITY whose
        lineage broke at it, with a node there after the step, the line
        `confirm\t<address>\t<from-title>\t<to-title>\t<body>` (`movesfile.Confirmation`), the node now there being
        the one its citers meant, renamed; and per distinct (title, body) it holds at the readable boundary of its
        citations refused E-CITE-HISTORY, the line `confirm\t<address>\t<title>\t<title>\t<body>`. The working tree
        is judged once; every Address is taken before anything is written, the first that does not resolve or has no
        citation to take refused `E-CONFIRM-STATE`, and a line that would share its address, title and body with a
        `section` or `confirm` line of the file and name another target refused `E-MOVES-CONFLICT`, `--plan` too
        (`movesfile.clashes`). Then each Address's lines, in the UTF-8 byte order of the line, are appended to the
        working tree's moves file in the order the Addresses are given; no ledger is written and no remote is needed.
        An Address given twice, or none, is `E-CLI-USAGE`. It judges with `check --tree worktree`'s configuration
        selection (UGD-7.1), as `renumber` does, so it confirms exactly the breaks `check` reports."""
        if not addresses or len(set(addresses)) != len(addresses):
            twice = sorted({address for address in addresses if addresses.count(address) > 1})
            raise fail("E-CLI-USAGE", "tessr fix confirm", "confirm takes one or more addresses, each once",
                       "each address once", f"{', '.join(twice)} given twice" if twice else "no address",
                       "name each address once: tessr fix confirm <address>…")
        tree, state, configuration = self.judged(WORKTREE)
        heads = self._judged_view(state, tree)
        report = None
        held = movesfile.read(tree, state.as_declared).through(lambda: drafts.granted_all(state, heads))
        taken: list[tuple[str, Registry | GlobalRegistry, list[movesfile.Confirmation]]] = []
        for address in addresses:
            try:
                registry = self._resolve_in(state, heads, tree, address)
            except TesseraError as exc:
                raise fail("E-CONFIRM-STATE", address, "the address does not resolve in the working tree",
                           "an address that resolves, with citations refused E-CITE-IDENTITY or E-CITE-HISTORY",
                           exc.diagnostics[0].code, f"rewrite it to the section's new address: tessr fix renumber --plan {operand(address)}=<its new address>") from exc
            report = report if report is not None else self._identity(state, heads, tree)
            records = sorted({movesfile.Confirmation(address, verdict.broken_from, verdict.broken_to,
                                                     verdict.broken_body)
                              for verdict in report.verdicts
                              if verdict.kind in (identity.IDENTITY, identity.HISTORY)
                              and verdict.citation.address == address and verdict.broken_at == address
                              and verdict.broken_to is not None},
                             key=lambda record: record.line().encode("utf-8"))
            if not records:
                raise fail("E-CONFIRM-STATE", address,
                           "no citation of this address is refused E-CITE-IDENTITY or E-CITE-HISTORY",
                           "a citation refused E-CITE-IDENTITY or E-CITE-HISTORY at this address", "none",
                           "nothing to confirm; list the refused citations: tessr check --tree worktree")
            for record in records:
                clash = next((line for line, move in held.keyed_lines() if movesfile.clashes(record, move)), None)
                if clash is not None:
                    raise _moves_conflict(clash.number, address, f'{address} titled {literal(record.target_title)}',
                                          "confirm")
            taken.append((address, registry, records))
        lines = [record.line() for _, _, records in taken for record in records]
        confirming = {address for address, _, _ in taken}

        def confirmed(verdict: identity.Verdict) -> bool:
            return verdict.kind == identity.RESOLVES or verdict.kind == identity.IDENTITY \
                and verdict.citation.address in confirming and verdict.broken_at == verdict.citation.address \
                and verdict.broken_to is not None

        landing = [item for item in self._branch_landing(state, heads, tree, confirmed)
                   if item["address"] in confirming and item["kind"] == "confirm"]
        lines = list(dict.fromkeys([*lines, *(item["line"] + "\n" for address, _, _ in taken for item in landing
                                              if item["address"] == address)]))
        self._refuse_clash(held, lines, lambda: drafts.granted_all(state, heads), "confirm")
        if not plan_only:
            self._append_moves(lines)
        return {"plan": plan_only,
                "addresses": [{"address": address, "registry": registry.key} for address, registry, _ in taken],
                "lines": [line.rstrip("\n") for line in lines],
                **({"configuration": configuration} if plan_only else {})}

    def _resolve_in(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: Tree,
                    address: str) -> Registry | GlobalRegistry:
        """The registry of `address`, the global registry's included, once it resolves in `tree` against `heads`
        (every declared ledger's head)."""
        resolve_address(state, tree, address, self.index,
                        judge=lambda registry: judge(self.git, registry, heads[registry.key], tree, self.index,
                                                     state.coordinate),
                        reasons=lambda registry: ledger.reasons_of(self.git, heads[registry.key]),
                        releases=lambda registry: ledger.release_epochs(self.git, heads[registry.key].commit),
                        removal=lambda registry, entry: removing_commit(self.git, registry, entry.row,
                                                                        tree.commit, state.coordinate, self.index),
                        successors=lambda registry: ledger.successors(heads[registry.key], state.as_declared),
                        named=lambda: naming_rows.judge_names(self.git, state, heads[state.names.key],
                                                              tree, self.index))
        parsed = parse_address(address)
        prefix = parsed.prefix if parsed is not None else provisional_prefix(address.split(".", 1)[0])
        if state.names is not None and prefix == state.names.prefix:
            return state.names
        return next(reg for reg in state.registries.values() if reg.prefix == prefix)

    def resolve(self, address: str, tree_label: str, refresh: Refresh | None = None) -> dict[str, Any]:
        """One address against one judged tree; reads the ledgers as last fetched, or as the CLI door's lazy
        fetch brings them (`_lazily`), writes nothing."""
        return self._lazily(address, tree_label, None, refresh, False,
                            lambda reach, configuration, fetched: _counting(reach.counted, {
                                **self._resolved(reach, address, fetched), "configuration": configuration}))

    def _lazily(self, argument: str, tree_label: str, overlay: dict[str, bytes] | None, refresh: Refresh | None,
                stamped: bool,
                answer: Callable[[checking.Reach, dict[str, Any], bool], dict[str, Any]]) -> dict[str, Any]:
        """`brief`'s or `resolve`'s answer of `argument` (ADR-26.2.8): `answer` of what `check` reads of the judged tree
        (`checking.Reach`), the configuration's line, and whether the ledgers were just fetched, the second reading
        counting the fetch as observed (`observed`, ADR-8.2). When it refuses with a finding whose `next:` names the
        refresh (`checking.asks_fetch`), or `argument` names a scope whose record of a tip kept out this build has
        outlived (`scopes.outlived`, ADR-33.2.3), or the answer holds a name's number that is only counted
        (`checking.Counted`, ADR-23.2.6), and `refresh`, the CLI door's lazy fetch, fetched them, the same tree
        is judged again, as an answer after a fetch, and that answer alone is given; else the first. A fetch that left the
        view as the first judgement read it leaves what that one read of it (`checking.Reach.as_fetched`). Never for the
        staged tree; and a stamped answer's tree is judged again only when no write changed it during the fetch
        (`checking.unwritten`), else the first is given.
        `stamped` adds the tree's stamp, computed once, before the first answer. Every answer ends with the ledger
        clause of its stamp (`_ledger_stamp`)."""
        run = LazyFetch(None if overlay else refresh)

        def first() -> tuple[checking.Reach, Tree, DesiredState, dict[str, Any]]:
            reach = self._reach(tree_label, overlay, observed=run.fetched is not None, read=True)
            return reach, *self._configured(reach)

        reach, tree, state, configuration = run.reading(first)
        coordinate = {"coordinate": checking.stamp(self.git, tree, state)} if stamped else {}
        observed = run.fetched is not None
        foreign = foreign_scopes.foreign_argument(argument, state)
        wants = foreign is not None and foreign[0] in state.scopes and foreign_scopes.outlived(self.git, foreign[0])
        found, refused = {}, None
        try:
            found = answer(reach, configuration, observed)
        except TesseraError as refusal:
            refused, wants = refusal, wants or checking.asks_fetch(refusal.diagnostics)
        counted = reach.counted if refused is None else None
        wants = wants or counted is not None and counted.fetchable and counted.held(found)
        if (wants and not observed and run.fetch() is not None
                and (not stamped or checking.unwritten(self.git, tree, state, coordinate["coordinate"]))):
            if refused is not None:
                run.settle(state, refused.diagnostics)

            brought = run.fetched
            unmoved = None if brought.scopes or brought.refused else reach.as_fetched(brought.view)

            def again() -> dict[str, Any]:
                reach = unmoved or self._reach(tree_label, overlay, opened=tree, observed=True, read=True)
                _, state, configuration = self._configured(reach)
                return {**answer(reach, configuration, True), **self._ledger_stamp(state, checking.FETCHED_BY_RUN)}
            return {**coordinate, **run.reading(again)}
        if refused is not None:
            raise refused
        return {**coordinate, **found, **self._ledger_stamp(state, _freshness(reach, observed))}

    def _ledger_stamp(self, state: DesiredState, fetched: str | None) -> dict[str, Any]:
        """The ledger clause of the stamp of `brief`, `resolve` and `status <registry>` (ADR-26.2.8): `ledger_digest` (`_ledger_digest`); and
        `fetched`, `FETCHED_BY_RUN`, `FETCHED_EARLIER` or None."""
        return {**self._ledger_digest(state), "fetched": fetched}

    def _ledger_digest(self, state: DesiredState) -> dict[str, str]:
        """`ledger_digest` (`wire.ledger_digest`) over every Ledger `state` declares, its head as the view holds it,
        empty when the view holds none. Two clones holding the same heads give the same digest."""
        view = self.allocator(state).local_view()
        return {"ledger_digest": ledger_digest({key: view.get(key) for key in state.ledger_keys()})}

    def lazy_fetch(self, deadline: float, behind: Iterable[tuple[Allocator, Seen]] = ()) -> dict[str, Any]:
        """The lazy fetch's Ledgers (ADR-26.2.8), a job of the serial queue: the ledgers of the desired state, as last
        fetched, git given what remains before `deadline`, a `time.monotonic()` instant `LAZY_FETCH_SECONDS` after the
        run asked for it (`Allocator.fetch_within`), answered `{"fetched": <the view after it>, "scopes": <the foreign
        scopes the desired state declares, each its URL>}`, once the marks of `behind`, the heads that the run
        read (`seen`), moved (`Allocator.settle`): while one cannot be written, nothing is fetched (ADR-2.2); those scopes are fetched
        after it, beside the queue (`lazy_fetch_scopes`). `{"fetched": None}` in local mode declaring no scope,
        offline or past the deadline, `E-ALLOC-REGRESSION` for a regressed ledger; in local mode declaring scopes, the
        view as it stands. A None answer pauses the lazy fetch (`pause_lazy_fetch`): offline or past the deadline, since
        in local mode no run asks for one, no finding there naming the fetch (`checking.fetch_next`). Nor is there an
        answer where no configuration is read after the fetch: the run keeps its first judgement (ADR-8.2). A job the queue
        starts past its deadline runs no git: it reads no desired state, and its answer carries its own null
        coordinate, so the queue locates none; it pauses nothing, the run that gave up on it having paused the lazy
        fetch then, and a `tessr sync` it waited behind may have ended that pause since. The Ledgers are fetched from
        the Coordinate alone, before any configuration is read, and the scopes are those of the configuration
        `_fetched_configuration` reads after it (RUL-208)."""
        if time.monotonic() >= deadline:
            return {"fetched": None, "coordinate": None}
        located = fetch_coordinate(self.git)
        allocator = self.allocator(located)
        if located.local_mode:
            scopes = self._lazy_scopes()
            if not scopes:
                return {"fetched": None}
            return {"fetched": Fetched(allocator.trusted().refs), "scopes": scopes}
        try:
            self._settled(behind)
            fetched = allocator.fetch_within(deadline - time.monotonic())
        except OSError as failed:
            if failed.filename != str(self.runtime.high_water_path):
                raise
            fetched = None
        if fetched is None:
            self.pause_lazy_fetch()
            return {"fetched": None}
        scopes = self._lazy_scopes()
        return {"fetched": None} if scopes is None else {"fetched": fetched, "scopes": scopes}

    def _lazy_scopes(self) -> dict[str, str] | None:
        """The foreign scopes of the configuration `_fetched_configuration` reads, None where it reads none."""
        try:
            return self._fetched_configuration()[0].scopes
        except TesseraError:
            return None

    def lazy_fetch_scopes(self, fetched: Fetched, declared: dict[str, str]) -> Fetched:
        """The lazy fetch's foreign scopes (ADR-33.2.3), on the request's thread, beside the serial queue, once its
        Ledgers are fetched (`lazy_fetch`): every scope `declared`, the desired state's as the Ledger fetch read it,
        within `scopes.LAZY_SECONDS` of their own (`scopes.fetch_all`), a scope whose store another fetch holds left as
        it stands; `fetched` with each scope's coordinate after it. A scope that cannot be fetched keeps its last
        coordinate and records why, and never fails the answer."""
        foreign_scopes.fetch_all(self.git, declared, lazy=True)
        return replace(fetched, scopes={scope: foreign_scopes.coordinate(self.git, scope) for scope in sorted(declared)})

    def lazy_fetch_paused(self) -> bool:
        """Whether a lazy fetch failed or passed its deadline less than `LAZY_FETCH_PAUSE_SECONDS` ago, with no
        `tessr sync` or `tessr system fetch` succeeding since (ADR-26.2.8): the run then attempts none, and answers as
        a run whose fetch failed."""
        return self.pauses.held("lazy fetch", self.clock()) is not None

    def pause_lazy_fetch(self) -> None:
        """A lazy fetch failed or passed its deadline: none is attempted for `LAZY_FETCH_PAUSE_SECONDS` from now."""
        now = self.clock()
        self.pauses.begin("lazy fetch", now, now + LAZY_FETCH_PAUSE_SECONDS)

    def session_asked(self) -> tuple[str | None, bool]:
        """`POST /v1/session` (ADR-22.2.5), and a read that waits for the session's fetch, read on the
        request's thread: the remote the session's fetch fetches from, and whether this request queues it, its deadline
        `SESSION_FETCH_SECONDS` from now. The one already queued or running is answered again and queues nothing,
        so a request sent again after a lost answer queues no second fetch. None, and nothing queued, while the lazy
        fetch is paused (`lazy_fetch_paused`), and where no fetch could bring a declared Ledger that the clone lacks
        (`_shows_fetched`). An allocator remote that is no remote of the clone's own git configuration
        is refused `E-CONFIG-SOURCE` before anything is queued (`fetch_coordinate`): a name the clone lacks fetches
        nothing, and no committed file can name a URL or an option."""
        with self._session_lock:
            if self._session_queued is not None:
                return self._session_queued, False
            if self.lazy_fetch_paused():
                return None, False
        located = fetch_coordinate(self.git)
        if self._shows_fetched():
            return None, False
        with self._session_lock:
            if self._session_queued is not None:
                return self._session_queued, False
            if self.lazy_fetch_paused():  # another request's fetch failed since the first look
                return None, False
            self._session_queued = located.remote
            self._session_deadline = time.monotonic() + SESSION_FETCH_SECONDS
            self._session_ended = Future()
        return located.remote, True

    def _shows_fetched(self) -> bool:
        """Whether no fetch could bring a declared Ledger that the clone lacks: the hint's `unfetched` test
        (`checking.never_fetched`), which Local mode always passes, over the configuration that judges the working tree;
        a lost Ledger shows it, since this clone saw its head, and the read that follows names the fetch.
        Where the clone lacks none, it reads the view's refs alone, never the heads, floors and purges a judgement reads
        (`_ledgers_read`)."""
        try:
            reach = self._reach("worktree", read=True)
            _, state, _ = self._configured(reach)
            if state.local_mode or self.allocator(state).local_view().keys() >= set(state.ledger_keys()):
                return True
            return not checking.never_fetched(self.git, self.index, state, self._answered_view(state), reach.declares)
        except LedgerLost:
            return True

    def cold_scan(self) -> None:
        """The cold Citation scan of the working tree at HEAD, made beside the session's fetch in a clone that never
        fetched its ledgers (ADR-3.2), each file scanned in the scan pool and its records written here, the answer
        dropped; then, once the fetch has ended, the address table of every entry the working tree holds. A read that
        needs a record being made waits for it (`index.IN_FLIGHT`). Between the two, where the project declares a global
        registry, the name matcher and the name records of the names the working tree declares, keyed by that name
        set's digest (ADR-3.2): a read whose Ledgers bind the same set reuses them, one that binds another derives its
        own, and none reads a record of a set other than its own."""
        state = self.read_desired()[0]
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        table = citation_table(self.git, tree, state, self.index, {}, list(state.former_prefixes()))
        if state.names is not None:
            declared = naming.name_set(state, naming_rows.judge_names(self.git, state, None, tree, self.index))
            naming.with_names(self.git, self.index, foreign_scopes.with_foreign_names(self.git, self.index, state, table),
                              state.prefixes(), declared)
        self.session_wait()
        state = self.read_desired()[0]
        self._cold_nodes(briefing.Graph(self.git, self.index, state, tree, self._view(state)))

    def cold_rows(self) -> None:
        """The row table of every version of each file registry's file on HEAD's first-parent history, which reads no
        Ledger, made beside the session's fetch and its cold scan (ADR-3.2), each derived in the scan pool and written
        here: the keys that history held, which judging the registry reads (`keys_seen`)."""
        commit = head_commit(self.git)
        if commit is None:
            return
        for registry in self.read_desired()[0].registries.values():
            if registry.is_file and registry.rows is not None:
                self._cold_rows(registry, commit)

    def _cold_rows(self, registry: Registry, tip: str) -> None:
        """The keys `registry`'s file held on `tip`'s first-parent history (`keys_seen`), each version's keys derived
        in the scan pool, in the history's order, so each worker reads versions that share most of their headings."""
        inputs = (registry.rows, registry.prefix, list(registry.peers), registry.slugs, registry.former)

        def pooled(blobs: dict[str, str]) -> dict[str, tuple[tuple[str, int | None], ...]]:
            found = self.git.read_objects(list(blobs)) if blobs else {}
            jobs = [(blob, found[blob][1]) for blob in blobs if found.get(blob)]
            keys = {}
            for blob, value in scanpool.POOL.derive(scanpool._keys_chunk, inputs, jobs):
                if isinstance(value, leftout.Failure):
                    with leftout.older(blobs[blob]):
                        leftout.met({registry.path: (value, found[blob][1])})
                else:
                    keys[blob] = value
            return keys

        keys_seen(self.git, registry, tip, self.index, pooled)

    def _cold_nodes(self, graph: briefing.Graph) -> None:
        """The address table of every entry of `graph`'s tree no record holds, derived in the scan pool: each entry's
        document, or a file registry's row, as the brief reads it (`Graph.spans`)."""
        jobs: list[tuple[str, tuple[bytes, str, Any, str, bool]]] = []
        keys: list[dict[str, Any]] = []
        for judgement in graph.judgements.values():
            registry = judgement.registry
            for entry in judgement.entries.values():
                data = graph.document(registry, entry.path) if entry.path is not None else None
                if data is None:
                    continue
                row = False
                if entry.key is not None:
                    found = self.index.rows(data, registry).find(entry.key)
                    if found is None or found.kind == "table":
                        continue
                    data, row = data[found.start:found.end], True
                key = nodes_key(data, entry.entry_id, registry.form, registry.slugs, row)
                if self.index.get("nodes", key) is None and key not in keys:
                    jobs.append((str(len(keys)), (data, entry.entry_id, registry.form, registry.slugs, row)))
                    keys.append(key)
        positions, _ = IN_FLIGHT.claim("nodes", keys, lambda taken: self.index.get("nodes", taken) is not None)
        pending = {jobs[at][0]: keys[at] for at in positions}
        try:
            for name, value in scanpool.POOL.derive(scanpool._nodes_chunk, None, [jobs[at] for at in positions]):
                if not isinstance(value, leftout.Failure):  # the read that needs it reads it, and says so
                    self.index.put("nodes", pending[name], value)
                IN_FLIGHT.release("nodes", [pending.pop(name)])
        finally:
            IN_FLIGHT.release("nodes", list(pending.values()))

    def session_wait(self) -> None:
        """A read's wait for the session's fetch queued or running (ADR-22.2.5): until it ends, and no later than
        its own deadline; at once when none is."""
        with self._session_lock:
            ended, deadline = self._session_ended, self._session_deadline
        if ended is None:
            return
        try:
            ended.result(max(0.0, deadline - time.monotonic()))
        except TimeoutError:
            return

    def session_fetch(self, remote: str) -> bool:
        """The session's fetch (ADR-22.2.5), a job of the serial queue: the ledgers, the reset refs and the floors of
        `remote`, as the lazy fetch fetches them (`Allocator.fetch_within`), never a scope, branch or tag, git given
        what remains before the deadline `session_asked` set, with no prompt, askpass or credential dialog
        (`Git.noninteractive`). True when they were fetched. False, fetching
        nothing, where a command queued ahead of it has fetched them since (`_shows_fetched`), or where the
        remote changed since it was queued; and False, starting the lazy fetch's pause (`pause_lazy_fetch`), when
        git failed or passed the deadline (`fetch_within`, which starts no git with none of it left, the case of a job
        that starts too late). A regressed ledger (`E-ALLOC-REGRESSION`) starts the pause too and is raised, for the
        engine's log. Whatever its end, the future `session_wait` waits on is answered."""
        fetched = failed = False
        try:
            with self._session_lock:
                deadline = self._session_deadline
            located = fetch_coordinate(self.git)
            if located.remote != remote or self._shows_fetched():
                return False
            failed = True
            allocator = self.allocator(located, self.git.noninteractive())
            fetched = allocator.fetch_within(deadline - time.monotonic()) is not None
            failed = not fetched
        finally:
            with self._session_lock:  # the pause with the end: no request finds neither
                if failed:
                    self.pause_lazy_fetch()
                self._session_queued = None
                ended, self._session_ended = self._session_ended, None
            if ended is not None:
                ended.set_result(fetched)
        return fetched

    def _resolved(self, reach: checking.Reach, address: str, fetched: bool) -> dict[str, Any]:
        """`resolve`'s answer of `address` in the tree of `reach`, judged by its configuration, against its heads
        (`_read_view`); `fetched`, the ledgers were just fetched. An address written with this repository's own scope
        is read bare (`own_argument`, ADR-30.2.6), and one written with leading zeros in a prefix read under the cite
        policy `relaxed` is its Address (`relaxed_reading`, ADR-7.2)."""
        tree, state = reach.configured[0], reach.configured[1]
        typed = address
        bare = foreign_scopes.own_argument(typed, state)
        address = relaxed_reading(state, bare) or bare
        foreign = foreign_scopes.foreign_argument(address, state)
        if foreign is not None:
            view = foreign_scopes.read_view(self.git, self.index, state, foreign[0])
            return {**foreign_scopes.resolved(view, foreign[1], fetched),
                    **foreign_scopes.read_notice(self.git, view)}
        heads = self._read_view(reach, bare, f"tessr resolve {operand(typed)}")
        try:
            return resolve_address(
                state, tree, address, self.index,
                judge=lambda registry: judge(self.git, registry, heads[registry.key], tree, self.index, state.coordinate),
                reasons=lambda registry: ledger.reasons_of(self.git, heads[registry.key]),
                releases=lambda registry: ledger.release_epochs(self.git, heads[registry.key].commit),
                removal=lambda registry, entry: removing_commit(self.git, registry, entry.row,
                                                                tree.commit, state.coordinate, self.index),
                successors=lambda registry: ledger.successors(heads[registry.key], state.as_declared),
                named=lambda: naming_rows.judge_names(self.git, state, heads[state.names.key], tree, self.index),
                granted=lambda: drafts.granted_all(state, heads), fetched=fetched)
        except TesseraError as refusal:
            raise suggesting.suggested(briefing.Graph(self.git, self.index, state, tree, heads), address,
                                       refusal) from None

    # -- side effects --------------------------------------------------------------------

    def converge(self, plan_only: bool, new_ledgers: list[str], command: str = CONVERGE,
                 asks: bool = False, answered: frozenset[str] = frozenset(), returned: frozenset[str] = frozenset(),
                 waits: bool = False) -> dict[str, Any]:
        """`tessr setup converge [--plan] [--new-ledger <key>]…` (ADR-26.2.18): every Registry's convergence,
        on the default branch as this run's own fetch brings it (ADR-26.2.24.2), then the `merge-union` action of each table-row file whose line the block of `.gitattributes` lacks
        (`attributes.written`), each Registry in key order, then the Global registry. `next` is the commit of
        `.gitattributes` while the file is not committed as written (`_attributes_next`); a plan writes nothing and
        names none. In a tree that drafts, `tessr init` leaves a missing Ledger to the validation and asks nothing
        (ADR-34.2.9). A Ledger that is gone is put back on `returned`, the word of the question answered `y`, and `tessr
        init` neither asks nor takes it. The words that start a Ledger (`converge.Word`): `answered`, those of the question answered `y`, and
        `new_ledgers`, each a declared key with no Ledger, else refused `E-CLI-USAGE`; where one is wanted and not given,
        the others converge, then it is refused, or with `waits`, `tessr init`'s, the answer holds the refusal as
        `waiting`, a `converge.Waiting`. With `asks`, the question is raised before anything is written (`_asking`); a
        plan carries it as `asks`, its actions those of a run answered `y`. Applied in a drafting tree where it would write in a
        Ledger, refused `E-DRAFT-SHARED` at
        `command` before any write (ADR-34.2.9)."""
        from ..registries import attributes

        ownfiles.allow(self.worktree, attributes.ATTRIBUTES_FILE)
        state = self.desired()
        unknown = [key for key in new_ledgers if not state.declares_ledger(key)]
        if unknown:
            raise fail("E-CLI-USAGE", "--new-ledger", "--new-ledger names a declared registry by its key",
                       "a key the configuration declares", unknown[0],
                       "name a declared registry; to list the keys: tessr status")
        word = converge.Word(answered, frozenset(new_ledgers), returned)
        drafting = not plan_only and self._drafting() is not None

        def run(word: converge.Word) -> tuple[list[converge.Action], dict[str, str], dict[str, TesseraError]]:
            nonlocal state
            while True:
                try:
                    return self._converged(state, not plan_only and not drafting, None, False, True, word,
                                           frozenset(state.ledger_keys()), True, asks and not drafting)
                except _Moved:
                    state = self.desired()

        asked: dict[str, str] = {}
        with _asking(asks and not drafting, returning=not waits):
            if plan_only and not waits:
                (actions, heads, refused), asked = _would_ask(lambda said: run(replace(word, returned=said.returned)))
                word = replace(word, returned=frozenset(f"{action.registry}@{action.detail['ledger']}" for action in actions
                                                        if action.kind == "put-back-ledger"))
            else:
                actions, heads, refused = run(word)
        waiting = _waiting(refused)
        left = drafting and waits and all(action.kind == "create-directory" for action in actions)
        if drafting and not left and (actions or waiting is not None):
            self._shared(command)
        if left:
            converge.apply(self.git, self.allocator(state), actions, heads)
        if plan_only and not (waits and self._drafting() is not None) and waiting is not None and waiting.question is not None:
            asked = {"asks": "\n".join([*asked.values(), *map(visible, waiting.words)])}
            actions, _, refused = run(replace(word, answered=word.answered | set(waiting.keys)))
            waiting = _waiting(refused)
        if refused and not (waits and all(refusal is waiting for refusal in refused.values())):
            raise _landed_beside(_refusal(refused), [] if plan_only else actions)
        held = {"waiting": waiting} if waiting is not None else {}
        attributed = ownfiles.held(self.worktree, attributes.ATTRIBUTES_FILE)
        before = None if attributed is None else attributed.decode("utf-8", "surrogateescape")
        after, added = attributes.written(before, attributes.union_files(state))
        if added and not plan_only:
            ownfiles.write(self.worktree, attributes.ATTRIBUTES_FILE, after.encode("utf-8", "surrogateescape"), attributed)
        done = [action.to_json() for action in actions] + [
            {"action": "merge-union", "registry": key, "path": file} for key, file in added]
        if plan_only:
            creating = {action.registry: action.first.rows for action in actions
                        if action.kind == "init-ledger" and action.registry in state.registries}
            return {"plan": True, **asked, **held, "actions": done,
                    "removed": self._creation_removals(state, creating),
                    "configuration": self._configuration(state), **ledger.floor_notices(self.allocator(state).floor_refs())}
        return {"plan": False, **held, "actions": done, "next": self._attributes_next(state),
                **ledger.floor_notices(self.allocator(state).floor_refs())}

    def _creation_removals(self, state: DesiredState, created: dict[str, tuple[ledger.Row, ...]]) -> list[dict[str, Any]]:
        """Each number a Ledger's creation records removed (ADR-5.2, RUL-167.3), by registry key then ascending: its id,
        the commit that removed it, at 40 hexadecimal digits, and the path that last stated it. A plan that lists the
        adoptions lists them too: they decide which Citations the first check refuses `E-CITE-REMOVED`."""
        return [{"id": state.registries[key].entry_id(row.number), "commit": row.removed_by,
                 "path": state.registries[key].repo_path(row.locator)}
                for key in sorted(created) for row in sorted(created[key], key=lambda row: row.number)
                if row.state == ledger.REMOVED and row.removed_by is not None]

    def _attributes_next(self, state: DesiredState) -> str | None:
        """The `next` of `setup converge` (ADR-26.2.18), from the state of `.gitattributes`, never from what this run
        wrote: while the block it holds differs from `HEAD`'s, the commit of the file and its landing (`_named_next`)
        when its one change against `HEAD` is the block, else `commit .gitattributes, then land it on <branch>`; once
        `HEAD` holds it as the working tree does, its push or landing while the default branch's block differs; else
        None, as for a configuration with no table-row file."""
        from ..registries import attributes

        files = attributes.union_files(state)
        if not files:
            return None
        name = attributes.ATTRIBUTES_FILE
        head = self.git.resolve("HEAD")
        specs = [f"{commit}:{name}" for commit in (head, state.coordinate) if commit]
        stored = self.git.read_paths(specs) if specs else {}

        def committed(commit: str | None) -> str | None:
            data = stored.get(f"{commit}:{name}") if commit else None
            return None if data is None else data.decode("utf-8", "surrogateescape")

        attributed, current = ownfiles.held(self.worktree, name), None
        if attributed is not None:
            current = self.git.committed_bytes({name: attributed}, {})[name][1].decode("utf-8", "surrogateescape")
        held = committed(head)
        if attributes.block_lines(current) != attributes.block_lines(held):
            if current != attributes.written(held, files)[0]:
                return f"commit {name}, then land it on {branch_in_next(state.default_branch)}"
            return self._named_next(state, [name], attributes.MESSAGE, landed=False, holding=name)
        landed = attributes.block_lines(committed(state.coordinate)) == attributes.block_lines(held)
        return self._named_next(state, [], attributes.MESSAGE, landed=landed, holding=name)

    def fetch(self, plan_only: bool, rebuild: bool = False) -> dict[str, Any]:
        """`tessr system fetch [--plan]` (ADR-2.2): one `git fetch --prune` of the working tree's `allocator.remote`,
        its default branch and the refspecs a mint fetches (`ledger.fetch_argv`), then what a mint does after its own
        fetch and nothing more: every Ledger head is checked against this clone's high-water mark, `E-ALLOC-REGRESSION`
        refusing before any mark moves and keeping the fetched refs, and each mark moves to its head. It writes no
        Ledger, no file of the tree and no branch of the user's. `--plan` answers the command and runs nothing. Each
        ref is answered before and after, None for a ref it did not hold or no longer holds; in Local mode there is
        nothing to fetch (`{"mode": "local"}`), and the act's answer says `"mode": "remote"`. The foreign
        scopes are fetched after it, beside the serial queue (`fetch_scopes`). `rebuild` (`--rebuild-marks`,
        ADR-34.2.7) first writes a High-water file that does not read again (`_rebuilt_marks`), then fetches as ever.

        **During a schema bump in flight** (RUL-208): the fetch reads the Coordinate alone before it fetches
        (`fetch_coordinate`), then the configuration of `_fetched_configuration`, whose line it answers; in Local
        mode, that line only where the working tree's configuration stands in. Where neither configuration is read,
        what it fetched stays fetched, and the refusal is the Desired state's.

        **Where the default branch cannot be located** (`DefaultUnlocated`, ADR-1.2 as amended on 2026-12-17): it needs
        the remote alone, fetches its ledgers and no branch, and answers the working tree's own configuration, as a read
        judges it (`_fetched_configuration`)."""
        located = fetch_coordinate(self.git)
        rebuilt = self._rebuilt_marks(located) if rebuild else {}
        if located.local_mode:
            _, configuration, bump = self._fetched_configuration()
            return {"mode": "local", **({} if plan_only else rebuilt),
                    **({"configuration": configuration} if bump else {})}
        if plan_only:
            return {"mode": "remote", "command": ledger.fetch_command(located.remote, located.default_branch),
                    **self._repaired_lines(located, plan=True), "configuration": self._fetched_configuration()[1]}
        denied.before_ledger(self.git, False)
        moved = self._fetch_all(located, "tessr system fetch", repair=True)
        state, configuration, _ = self._fetched_configuration()
        return {**rebuilt, **moved.answer(state.ledger_keys()), "configuration": configuration}

    def identity(self) -> dict[str, Any]:
        """`tessr system identity` (`POST /v1/identity`, ADR-30.2.1): the repository's fingerprint, created once and
        answered ever after. With a remote, the fingerprint is the remote's: one `git fetch` of its ref into this
        clone's view (`ledger.identity_refspec`), which a remote that holds none answers with nothing; where it holds
        none, a commit of 32 bytes of the system's randomness (`ledger.build_identity`) is pushed create-only, leased
        to no ref, and a push another clone's creation beat is answered with the one the remote holds, read by a
        second fetch. In Local mode the ref is the clone's own, created by one `git update-ref` that fails where it
        exists. `created` says whether this run made it. It is a write: it reads the Desired state first, so while a
        schema bump is in flight it is refused with the bump's `next:` as every writer is (RUL-208). It is no drafted
        act (ADR-34.2.11.4): a tree that drafts every act creates it too, and writes no Ledger and no line of the
        Moves file. It never moves or deletes the ref: a remote whose ref names no fingerprint commit
        (`ledger.read_identity`) is refused, and left as it is."""
        state = self.desired()
        ref = ledger.identity_ref(state.remote)
        again = "tessr system identity"
        held = self._identity_read(state, again)
        if held is not None:
            return {"identity": held, "created": False}
        if self.git.refs(ref).get(ref) is not None:
            raise self._identity_unreadable(state, ref)
        built = ledger.build_identity(self.git, os.urandom(32))
        built.write(self.git)
        if state.local_mode:
            made = self.git.run("update-ref", "--stdin",
                                input_bytes=f"create {ledger.IDENTITY_REF} {built.commit}\n".encode("ascii"))
        else:
            made = self.git.run("push", "--porcelain", f"--force-with-lease={ledger.IDENTITY_REF}:", state.remote,
                                f"{built.commit}:{ledger.IDENTITY_REF}")
        held = self._identity_read(state, again)
        if held is not None:
            return {"identity": held, "created": made.returncode == 0 and held == built.commit}
        if self.git.refs(ref).get(ref) is not None:
            raise self._identity_unreadable(state, ref)
        refusal = gitio.push_refusal(made, None if state.local_mode else state.remote)
        raise fail(refusal.code, ledger.IDENTITY_REF, "the fingerprint could not be written; the repository holds none",
                   f"{ledger.IDENTITY_REF} created", refusal.words, refusal.next)

    def _identity_read(self, state: DesiredState, again: str) -> str | None:
        """The fingerprint where it lives, read now: with a remote, fetched into this clone's view, pruning the view
        of one the remote no longer holds; in Local mode, the clone's own ref. None where there is none."""
        if not state.local_mode:
            fetched = self.git.run("fetch", "--prune", "--no-tags", "--no-write-fetch-head", "--no-auto-maintenance",
                                   state.remote, ledger.identity_refspec(state.remote))
            if fetched.returncode != 0:
                raise _unreached(state.remote, "fetching the repository's fingerprint failed", fetched, again)
        return ledger.read_identity(self.git, ledger.identity_ref(state.remote))

    def _identity_unreadable(self, state: DesiredState, ref: str) -> TesseraError:
        where = "this clone" if state.local_mode else f"the remote {state.remote}"
        return fail("E-ALLOC-REMOTE", ledger.IDENTITY_REF,
                    f"{ledger.IDENTITY_REF} of {where} names no fingerprint commit, and no command of Tessera's "
                    "wrote it so", "a commit with no parent whose tree holds one file of 64 hexadecimal digits",
                    f"{self.git.refs(ref)[ref]}",
                    f"see what it names, and delete it by hand if it names nothing you keep: git cat-file -p "
                    f"{self.git.refs(ref)[ref]}; then run it again: tessr system identity")

    def _fetched_configuration(self) -> tuple[DesiredState, dict[str, Any], bool]:
        """The configuration a fetch reads once it has fetched (RUL-208, point 2): the Desired state, its configuration
        line, False; while the working tree changes the mode or repairs a refused Desired state (ADR-8.2), the
        configuration `check` judges it by and its line, True, the Desired state's refusal where it judges it by none;
        while a schema bump is in flight (`bump_in_flight`), the working tree's own configuration in its
        place, where this tool validates it, with the line `check` prints for a bump of the working tree (`Bump`),
        True. A fetch writes this clone's view alone, so reading a configuration that has not landed shares nothing;
        the bump's `check` refuses one whose Coordinate or scopes differ (`check._bump_changes`). Where this tool
        validates neither, the Desired state's refusal, its `next:` the bump's (`bump_next`). Where the default branch
        cannot be located (`DefaultUnlocated`, ADR-1.2), the working tree's own, as a read judges it, True."""
        try:
            state = self.desired()
        except (DefaultUnlocated, DesiredElsewhere):
            _, state, configuration = self.judged(WORKTREE, read=True)
            return state, configuration, True
        except DesiredRefused as refused:
            bump = bump_in_flight(self.git)
            if bump is None:
                try:
                    _, state, configuration = self.judged(WORKTREE, read=True)
                except TesseraError:
                    raise refused from None
                return state, configuration, True
            contents = read_worktree_files(self.git)
            documents, diagnostics = validate_documents(contents, format_context(self.git))
            if diagnostics:
                raise refused from None
            tree = state_from(documents, None, contents[REGISTRIES_FILE], bump[1] if refused.remote != "" else None)
            return tree, checking.Bump(WORKTREE, bump[2], SCHEMA_VERSION).to_json(), True
        return state, self._configuration(state), False

    def _rebuilt_marks(self, state: DesiredState) -> dict[str, Any]:
        """`tessr system fetch --rebuild-marks` (ADR-34.2.7): one mark per Ledger of this clone's view, at the view's
        head and its counter, written in place of a High-water file that does not read; refused `E-CLI-USAGE` while
        the file reads, since a mark is never lowered on request. Answers each mark and what was lost: a head this
        clone saw after its last fetch, which no mark protects any more."""
        if self.runtime.high_water_found() is None:
            raise fail("E-CLI-USAGE", "--rebuild-marks", "this clone's high-water file reads: a mark is never lowered "
                       "on request", f"a {self.runtime.high_water_location()} that does not read",
                       "a file that reads" if clonefiles.exists(self.runtime.high_water_path) else "no file, which reads empty",
                       "fetch as ever: tessr system fetch")
        view = self.allocator(state).fetched_view()
        read = ledger.read_heads(self.git, list(view.values())) if view else {}
        marks = {key: {"ledger": view[key], "counter": read[view[key]].counter}
                 for key in sorted(view) if read.get(view[key]) is not None}
        self.runtime.rebuild_high_water(marks)
        return {"marks": [{"registry": key, **mark} for key, mark in marks.items()],
                "lost": MARKS_LOST}

    def fetch_scopes(self, pulse: foreign_scopes.Pulse) -> dict[str, Any]:
        """The foreign scopes of `tessr system fetch` and `tessr sync` (ADR-33.2.3), on the request's thread, beside
        the serial queue, once the queued part has fetched the remote's Ledgers: every scope the desired state then
        declares fetched into its store, `pulse` told of the bytes each fetch receives, answered `{"scopes": [{"scope",
        "fetched", "error"}]}` in scope order, a scope that cannot be fetched answered with git's first line of error,
        credentials removed, never refused; nothing when it declares none. The store of a scope it declares no table for
        is deleted first (`scopes.undeclared_stores`). The scopes are those of the configuration the fetch read
        (`_fetched_configuration`, RUL-208)."""
        state = self._fetched_configuration()[0]
        foreign_scopes.undeclared_stores(self.git, state)
        if not state.scopes:
            return {}
        return {"scopes": [item.to_json() for item in foreign_scopes.fetch_all(self.git, state.scopes, pulse=pulse)]}

    def _fetch_all(self, state: DesiredState, again: str, repair: bool = False, word: converge.Word | None = None
                   ) -> FetchRead:
        """`tessr system fetch`'s act, which `tessr sync` runs first (ADR-26.2.7): one `git fetch --prune` of the
        default branch, the ledgers, the reset refs and the floors of `state`'s remote, then each Ledger head checked
        against the high-water mark and each mark moved. It reads `state`'s remote and default branch alone, so `state`
        may be the Coordinate's (`coordinate_state`, RUL-208). Each ref is answered before and after. A failed fetch is
        `E-ALLOC-REMOTE`, its `next:` naming `again`, the command to run once the remote answers. With `repair`
        (`tessr system fetch`, `tessr sync`), the lines of Tessera's in git's fetch configuration are put right first
        (`_repaired_lines`), answered under `fetch`. The marks move to the heads of the view first, which the fetch may
        prune. A Ledger that is gone and that `word` speaks for is put back, then all is fetched again; with no `word`,
        the command asks nobody for one (`Allocator.asks`)."""
        self.runtime.high_water()
        repaired = self._repaired_lines(state, plan=False) if repair else {}
        remote, branch = state.remote, state.default_branch
        namespaces = _view_namespaces(remote)
        held = {kind: self.git.refs(prefix) for kind, prefix in namespaces.items()}
        tracked = self.git.resolve(_tracking(remote, branch)) if branch else None
        allocator = self.allocator(state)
        self._level_marks(state, _by_key(held["ledgers"], namespaces["ledgers"]))

        def fetch() -> dict[str, str]:
            fetched = self.git.run(*ledger.fetch_argv(remote, branch))
            if fetched.returncode != 0:
                raise _unreached(remote, "fetching the default branch and the ledgers failed" if branch
                                 else "fetching the ledgers failed", fetched, again)
            return allocator.fetched_refs()

        def accepted() -> dict[str, str]:
            listed = fetch()
            allocator.accept(listed)
            return listed

        def judged() -> tuple[dict[str, str], tuple[Absent, ...]]:
            listed = fetch()
            gone = allocator.gone(listed, (word or NO_WORD).returned)
            if not gone:
                allocator.accept(listed)
            return listed, gone

        allocator.settle_published()
        address = self.git.fetch_address(remote)
        self.runtime.fetch_begins(remote, address)
        allocator.asks = word is not None
        listed, gone = allocator.fetched(judged)
        if gone:
            listed = allocator.put_back(gone, lambda: allocator.fetched(accepted))
            gone = tuple(item for item in gone if listed.get(allocator.view_ref(item.registry)) == item.head)
        tip = self.git.resolve(_tracking(remote, branch)) if branch else None
        self.runtime.fetch_answered(remote, address, tip, allocator.local_view(listed))
        self.pauses.end("lazy fetch")
        now = {kind: self.git.refs(prefix) for kind, prefix in namespaces.items()}
        return FetchRead(remote, branch, held, now, tracked, tip, repaired, gone)

    def _level_marks(self, state: DesiredState, view: dict[str, str]) -> None:
        """Move each mark to the head of `view`, the Ledger heads of the view by key as an act finds them before it
        fetches (rule 2 of the High-water mark, ADR-2.2): git's own fetch moves the view and no mark, and the act's fetch
        prunes a Ledger that is gone."""
        self.allocator(state).raise_marks(view)

    def _repaired_lines(self, state: DesiredState, plan: bool) -> dict[str, Any]:
        """`tessr system fetch`'s and `tessr sync`'s repair of the lines of Tessera's in git's fetch configuration
        (ADR-2.2), before they fetch: in a clone that holds at least one, the clone left holding the four of `state`'s
        remote under it and no other (`fetchlines.plan`), written unless `plan`; `{"fetch": <the repair>}` when it
        changes a value, else nothing. A clone that holds none was never given them, or its user removed them, and is
        left alone. `state`'s remote is a remote of the clone: its fetch reads it."""
        if not fetchlines.is_remote(self.git, state.remote):
            return {}
        repair = fetchlines.plan(self.git, state.remote)
        if not repair.held or not repair.changes:
            return {}
        if not plan:
            fetchlines.apply(self.git, repair)
        return {"fetch": repair.to_json()}

    def _read_remote(self, state: DesiredState, again: str, word: converge.Word | None = None
                     ) -> tuple[FetchRead, dict[str, str | None]]:
        """What a plan reads in place of `_fetch_all` (ADR-26.2.24.3, RUL-167.4): the default branch, the ledgers,
        the reset refs and the floors of `state`'s remote, listed by one `git ls-remote` and their objects brought by
        one `git fetch --no-auto-maintenance --no-write-fetch-head --refmap=`, which moves no ref, no remote-tracking
        ref and no high-water mark, and writes no `FETCH_HEAD`, as `ledger reset --plan` reads them. Each Ledger head
        read is checked against the high-water mark as a fetch checks it, and refused as the command refuses it.
        Returns what `_fetch_all` returns, its answer marked `"read": true`, and the refs read by the name the clone's
        view gives each, None for one the remote no longer holds: the plan computes against them (`gitio.overlaid`). A
        Ledger that is gone and that `word` speaks for is among them at the head it would be put back at.
        A failed read is `E-ALLOC-REMOTE`, its `next:` naming `again`."""
        allocator = self.allocator(state)
        return allocator.fetched(lambda: self._read_remote_once(allocator, state, again, word))

    def _read_remote_once(self, allocator: Allocator, state: DesiredState, again: str, word: converge.Word
                          ) -> tuple[FetchRead, dict[str, str | None]]:
        remote, branch = state.remote, state.default_branch
        namespaces = _view_namespaces(remote)
        sources = {"ledgers": ledger.REF_PREFIX, "resets": ledger.RESET_PREFIX, "floors": ledger.FLOOR_PREFIX}
        held = {kind: self.git.refs(prefix) for kind, prefix in namespaces.items()}
        tracking = _tracking(remote, branch)
        tracked = self.git.resolve(tracking)
        listed = self.git.run("ls-remote", "--refs", remote, f"refs/heads/{branch}", ledger.CLEARED_REF,
                              *(f"{prefix}*" for prefix in sources.values()))
        if listed.returncode != 0:
            raise _unreached(remote, "reading the default branch and the ledgers failed", listed, again)
        found: dict[str, str] = {}
        for line in listed.lines:
            oid, _, name = line.partition("\t")
            if name in (f"refs/heads/{branch}", ledger.CLEARED_REF) or any(name.startswith(prefix) for prefix in sources.values()):
                found[name] = oid
        if found:
            brought = self.git.run("fetch", "--no-auto-maintenance", "--no-write-fetch-head", "--refmap=", remote,
                                   *sorted(found))
            if brought.returncode != 0:
                raise _unreached(remote, "reading the default branch and the ledgers failed", brought, again)
            moved = ledger.unheld(self.git, found)
            if moved:
                raise fail("E-ALLOC-REMOTE", ", ".join(moved), "the remote refs moved while the plan read them",
                           "the commits git ls-remote listed", "other commits after the fetch",
                           f"plan it again: {again}")
        read: dict[str, str | None] = {tracking: found.get(f"refs/heads/{branch}"),
                                       ledger.cleared_ref(remote): found.get(ledger.CLEARED_REF)}
        now: dict[str, dict[str, str]] = {}
        for kind, prefix in namespaces.items():
            now[kind] = {prefix + name[len(sources[kind]):]: oid for name, oid in found.items()
                         if name.startswith(sources[kind])}
            read.update({name: None for name in held[kind] if name not in now[kind]})
            read.update(now[kind])
        allocator.before, allocator.asks = _by_key(held["ledgers"], namespaces["ledgers"]), word is not None
        with gitio.overlaid(read):
            gone = allocator.gone(allocator.fetched_refs(), (word or NO_WORD).returned)
        read.update({allocator.view_ref(item.registry): item.head for item in gone})
        return FetchRead(remote, branch, held, now, tracked, read[tracking], {"read": True}, gone), read

    def mint(self, requests: list[MintRequest]) -> list[dict[str, Any] | TesseraError]:
        """Serve a group of mint requests in one operation: one convergence, then one ledger commit per
        registry granting every number of that registry's requests, in request order. A request with
        `--also` is a batch (RUL-193.4): its titles, its own first, then each `--also` title as typed, take
        consecutive numbers of its one Registry in that commit, and a refusal of any one of them refuses them all
        before any number is granted (`_batches`, `_spread`). The commits of every Registry are pushed in one push
        (ADR-2.2, *One push for several ledgers*). Where the clone holds, for every Registry, a head it wrote with its
        parent, that push is made before any fetch (`_mint_first`, ADR-2.2), and the convergence reads what its
        read-back brought; a refusal about a Registry the requests do not name, a regression a read-back found among
        them, says so (`_afar`).

        Returns one outcome per request, in request order: the entry, with a batch's other entries under `also`, or
        the error refusing that request alone. A `--provisional` request is granted its Provisional id in every mode
        and no number, and runs no git command against the remote, whether it answers or not (ADR-2.2, *A draft mint
        reads nothing from the remote*): it creates, publishes and stamps no ledger, moves no fetched ref and no
        High-water mark, and a Ledger regressed on the remote is refused by the validation. A mint never finalises a draft, only `sync` does (RUL-153). In a
        tree that drafts every act (`_drafts_every_act`, ADR-34.2.9), every request but one with `--plan` is a
        `--provisional` one: no option grants at once there (ADR-34.2.11.4)."""
        DRAFTS.set(True)
        units, owners = _batches(requests)
        return _folded(requests, owners, self._mint_units(units, owners))

    def _mint_units(self, requests: list[MintRequest], owners: list[int]
                    ) -> list[dict[str, Any] | TesseraError | None]:
        """`mint` on its units (`_batches`), `owners[i]` the request unit `i` comes from: one outcome per unit."""
        outcomes: list[dict[str, Any] | TesseraError | None] = [None] * len(requests)
        try:
            state = self.desired()
        except DesiredAbsent as exc:
            drafted = self._drafting_state() if all(request.provisional for request in requests) else None
            if drafted is None:
                return [exc] * len(requests)
            state = drafted
        except TesseraError as exc:
            return [exc] * len(requests)
        typed = requests
        if any(not request.plan for request in requests) and self._drafts_every_act(state):
            requests = [replace(request, provisional=True) if not request.plan else request for request in requests]
        groups: dict[str, list[int]] = {}
        drafting: list[int] = []
        planned: dict[str, set[str]] = {}
        renders: dict[str, Any] = {}
        batches: dict[int, list[int]] = {}
        for index, owner in enumerate(owners):
            batches.setdefault(owner, []).append(index)
        declaring = {members[0] for members in batches.values()
                     if len(members) == 1 and state.names is not None
                     and requests[members[0]].registry == state.names.key}
        for members in batches.values():
            request = requests[members[0]]
            if members[0] in declaring:
                continue
            whole = replace(request, also=tuple(requests[index].title for index in members[1:]))
            try:
                misnamed = _misnamed(state, whole)
                if misnamed is not None:
                    raise misnamed
                if state.names is not None and request.registry == state.names.key:
                    raise _also_global(request.registry, whole)
                if request.aliases or request.into is not None:
                    raise _global_only(state, request.registry)
                reg = self._registry(state, request.registry, partial(self._mint_again,
                    replace(whole, provisional=typed[members[0]].provisional)))
                if reg.is_file:
                    converge.allow_row(self.git, state, reg.key, reg.path)
                else:
                    converge.allow_storage(self.git, state, reg.key, reg.path, False)
                kept = set(planned.get(reg.key, ()))
                try:
                    for count, index in enumerate(members):
                        self._check_title(reg, requests[index].title)
                        self._check_count(reg, groups.get(request.registry, []) + members[:count] + [
                            other for other in drafting if requests[other].registry == request.registry])
                        if reg.is_file:
                            self._may_write([reg.path])
                            renders[reg.key] = self._check_row(reg, requests[index].title,
                                                               planned.setdefault(reg.key, set()))
                except TesseraError:
                    planned[reg.key] = kept
                    raise
            except TesseraError as exc:
                for index in members:
                    outcomes[index] = exc
                continue
            if request.provisional:
                drafting.extend(members)
                continue
            groups.setdefault(request.registry, []).extend(members)
        for index in drafting:
            outcomes[index] = self._provisional_outcome(state.registries[requests[index].registry],
                                                        requests[index].title)
        named = frozenset(groups)
        try:
            if groups:
                allocator = self.allocator(state)
                allocator.gives()
                first = self._mint_first(state, allocator, groups, requests, owners, renders, outcomes)
                if first is not None:
                    for key, refusal in first.below.items():
                        for index in groups[key]:
                            outcomes[index] = refusal
                    groups = {key: indices for key, indices in groups.items()
                              if key not in first.won and key not in first.below}
                if groups:
                    try:
                        self._grant(state, allocator, groups, requests, owners, renders, outcomes, first, named)
                    finally:
                        allocator.release()
        except ConvergenceRefusal as refused:
            exc = refused if refused.registry in named else _afar(refused)
            for index in range(len(requests)):
                if outcomes[index] is None and index not in declaring:
                    outcomes[index] = exc
        except TesseraError as exc:
            for index in range(len(requests)):
                if outcomes[index] is None and index not in declaring:
                    outcomes[index] = exc
        for index in sorted(declaring):
            try:
                outcomes[index] = self.declare(requests[index], plan_only=False)
            except TesseraError as exc:
                outcomes[index] = exc
        if any(isinstance(outcome, dict) for outcome in outcomes):
            noticed = gitio.noticing(lambda: ledger.floor_notices(self.allocator(state).floor_refs()), {})
            outcomes = [{**outcome, **noticed} if isinstance(outcome, dict) else outcome for outcome in outcomes]
        return outcomes

    def _grant(self, state: DesiredState, allocator: Allocator, groups: dict[str, list[int]],
               requests: list[MintRequest], owners: list[int], renders: dict[str, Any],
               outcomes: list[dict[str, Any] | TesseraError | None], first: First | None,
               named: frozenset[str]) -> None:
        """Grant each Registry of `groups` its requests' numbers, one Ledger commit each, in order, the
        commits pushed together (`Allocator.mint`, ADR-2.2, *One push for several ledgers*), after one convergence: on a
        fetch of its own, or, after a first push (`_mint_first`), on what its read-back brought, the registries of
        `groups` then those that lost it, whose retries go on from that read-back within the budget counted from that
        push. A refusal of one unit refuses every unit of its batch (`_spread`, RUL-193.4): before any number is
        granted, judged on the converged heads and the units left judged again on the numbers they then expect; then
        by the grant itself, on each head it is built on (`Wanting.batches`). Each Registry's files are written once
        its commit landed. A Registry a floor ref holding no floor commit of its prefix refuses (`Allocator.floor_refusal`,
        ADR-13.2) has every unit refused, before any number is granted, and so has one whose next number stands below one
        that landed (`Allocator.next_refused`)."""
        try:
            _, heads = self._converge(state, apply=True, named=named, fetched=first is not None)
        except converge.Waiting as waiting:
            for key in groups.keys() & waiting.keys:
                titles = {index: requests[index].title for index in groups[key]}
                for index, refusal in self._led_away(state, key, titles, waiting).items():
                    for member in groups[key]:
                        if owners[member] == owners[index]:
                            outcomes[member] = refusal
            raise
        allocator.reread()
        heads, landed_above = allocator.next_refused(groups, heads)
        wanted: dict[str, Wanting] = {}
        pending: dict[str, list[int]] = {}
        floors = allocator.floor_refs(allocator.listed())
        for key, indices in groups.items():
            reg = state.registries[key]
            blocked = allocator.floor_refusal(key, reg.prefix, heads, read=floors) or landed_above.get(key)
            if blocked is not None:
                for index in indices:
                    outcomes[index] = blocked
                continue
            refuse = None if reg.is_file else self._locator_refusal(reg)
            left = list(indices)
            again = not reg.is_file
            while again and left:
                found = self._grant_refusals(state, allocator, reg, allocator.head(key, heads), requests, owners, left, refuse)
                spread, again = _spread(found, owners, left)
                for index, refusal in spread.items():
                    outcomes[index] = refusal
                    left.remove(index)
            if left:
                pending[key] = left
                wanted[key] = Wanting(reg, [requests[index].title for index in left], renders.get(key), refuse,
                                      [owners[index] for index in left])

        def landed(key: str, granted: Granted) -> None:
            for position, refusal in granted.refused.items():
                outcomes[pending[key][position]] = refusal
            self._write_granted(allocator, state.registries[key],
                                [pending[key][position] for position in granted.positions], granted.minted, requests,
                                outcomes)

        if wanted:
            try:
                allocator.mint(wanted, prefetched=heads, started=first.started if first is not None else None,
                               landing=first.landing if first is not None else None, landed=landed)
            except NotReadBack as unknown:
                self._not_read_back(unknown, pending, requests, owners, outcomes)
                raise

    def _led_away(self, state: DesiredState, key: str, titles: dict[int, str], waiting: converge.Waiting
                  ) -> dict[int, TesseraError]:
        """The refusal of each of `titles` that a link would lead away on the numbers which the Ledger of `key` would give
        first, told in the place of the question `waiting`: a word that leads to a refusal is not worth asking for."""
        reg, refused = state.registries[key], {}
        if waiting.question is None:
            return refused
        for index, number in zip(titles, self.allocator(state).numbers(reg, self._simulated_initial(state, reg))):
            try:
                converge.allow_documents(self.git, key, [] if reg.is_file else [reg.entry_path(number, titles[index])])
            except TesseraError as refusal:
                refused[index] = refusal
        return refused

    def _grant_refusals(self, state: DesiredState, allocator: Allocator, reg: Registry, head: ledger.LedgerHead | None,
                        requests: list[MintRequest], owners: list[int], pending: list[int],
                        refuse: Callable[[int, str], TesseraError | None] | None) -> dict[int, TesseraError]:
        """The refusal of each unit of `pending`, all of one directory registry `reg`, judged on `head` before any
        number is granted: `E-MINT-NUMBERING` for every one of them (`_other_numbering`), its `next:` ending in the
        whole command of the first one's request, else each file already at the path its number would take
        (`_existing_refusals`)."""
        batch = [requests[index].title for index in pending if owners[index] == owners[pending[0]]]
        again = replace(requests[pending[0]], also=tuple(batch[1:])).command(reg.key)
        numbering = self._other_numbering(state, reg, head, again)
        if numbering is not None:
            return {index: numbering for index in pending}
        return self._existing_refusals(reg, allocator.numbers(reg, head), requests, pending, refuse)

    def _write_granted(self, allocator: Allocator, reg: Registry, pending: list[int], granted: list[Minted],
                       requests: list[MintRequest], outcomes: list[dict[str, Any] | TesseraError | None]) -> None:
        """Write the Entry file, or the row, of each number `granted` to the requests of `pending`, in order. Where the
        mark could not be written, each answer is that refusal, naming its own number, after its file's own. Where a Ledger
        regressed meanwhile, the write's refusal is the answer of each (`Allocator.regressed`), after its file's own."""
        for index, minted in zip(pending, granted):
            title = requests[index].title
            outcomes[index] = outcome = (self._write_row(reg, minted, title) if reg.is_file
                                         else self._write_entry(reg, minted, title))
            if isinstance(outcome, dict):
                outcome.update(passed_over(allocator.remote, [(reg, minted.passed)]))
            if allocator.regressed is not None:
                outcomes[index] = None if isinstance(outcome, dict) else TesseraError(
                    [*outcome.diagnostics, *allocator.regressed.diagnostics])
            elif allocator.unmarked is not None:
                path = reg.path if reg.is_file else reg.entry_path(minted.number, title)
                marked = allocator.mark_refusal(f"{minted.entry_id} is granted, its place {path}")
                outcomes[index] = marked if isinstance(outcome, dict) else TesseraError(
                    [*outcome.diagnostics, *marked.diagnostics])

    def _mint_first(self, state: DesiredState, allocator: Allocator, groups: dict[str, list[int]],
                    requests: list[MintRequest], owners: list[int], renders: dict[str, Any],
                    outcomes: list[dict[str, Any] | TesseraError | None]) -> First | None:
        """A mint's push with no fetch before it (ADR-2.2, *When a mint pushes first*): one push carrying the commit
        of every Registry of `groups`, on the view the clone holds, where `_held` finds the six conditions for each;
        each Registry's Entries written once its commit won. None where a condition fails in one of them, the push
        never sent: the mint then fetches first, as every other command that writes a Ledger does. Else what the push
        did (`First`): a lost Registry wrote nothing, and the read-back is the fetch the mint goes on from."""
        refuses = {key: None if state.registries[key].is_file else self._locator_refusal(state.registries[key])
                   for key in groups}
        view = self._held(state, allocator, groups, requests, owners, refuses)
        if view is None:
            return None

        def landed(key: str, granted: Granted) -> None:
            self._write_granted(allocator, state.registries[key], groups[key], granted.minted, requests, outcomes)

        try:
            return allocator.mint_first({key: Wanting(state.registries[key], [requests[index].title for index in indices],
                                                      renders.get(key), refuses[key]) for key, indices in groups.items()},
                                        view, landed=landed)
        except NotReadBack as unknown:
            self._not_read_back(unknown, groups, requests, owners, outcomes)
            raise

    @staticmethod
    def _not_read_back(unknown: NotReadBack, pending: dict[str, list[int]], requests: list[MintRequest], owners: list[int],
                       outcomes: list[dict[str, Any] | TesseraError | None]) -> None:
        """The refusal of each request whose push could not be read back, naming the numbers that it may have taken and the
        same mint, as typed (`NotReadBack.of_mint`)."""
        for key, (commit, granted) in unknown.given.items():
            asked: dict[int, list[tuple[int, str]]] = {}
            for position, minted in zip(granted.positions, granted.minted):
                index = pending[key][position]
                asked.setdefault(owners[index], []).append((index, minted.entry_id))
            for units in asked.values():
                first, *also = [requests[index] for index, _ in units]
                refused = unknown.of_mint([entry_id for _, entry_id in units], commit, replace(
                    first, also=tuple(request.title for request in also)).as_typed())
                for index, _ in units:
                    outcomes[index] = refused

    def _held(self, state: DesiredState, allocator: Allocator, groups: dict[str, list[int]],
              requests: list[MintRequest], owners: list[int],
              refuses: dict[str, Callable[[int, str], TesseraError | None] | None]) -> dict[str, str] | None:
        """The Ledger view a mint of the registries of `groups` pushes first on (ADR-2.2, *When a mint pushes first*),
        read in the clone, never on the network: None unless every condition holds, for each of them, each read where
        it is cheapest first.

        1. The repository is in Remote mode (a draft or a plan never reaches a grant).
        2. Every Ledger of the view stands at its High-water mark, rule 2 having moved the mark of a view ahead of it
           first (`Allocator.raise_marks`): no view behind its mark, of another history, with no mark, or a mark with no
           Ledger in the view.
        3. This clone wrote the head of each Registry's Ledger and that head's parent: both record its clone id.
        4. Its engine's last write of each of those ledgers ended at least as long ago as that write took
           (`Allocator.idle`).
        5. Convergence would write nothing and refuse nothing on the view (`converge.plan`, which then asks the remote
           nothing), and no line of the Default branch's Moves file awaits its record (`_awaiting_record`).
        6. Nothing refuses the requests of `groups` on those heads (`_grant_refusals`); a title the grant refuses sends
           the mint to its fetch too (`Allocator.mint_first`)."""
        if state.local_mode:
            return None
        view = allocator.fetched_view()
        if allocator.landings is not None:
            allocator.landings.moved(state.coordinate)
        allocator.raise_marks(view)
        marks = self.runtime.high_water_read()
        if marks is None or any(view.get(name) != mark["ledger"] for name, mark in marks.items()):
            return None
        unmarked = [head for name, head in view.items() if name not in marks]
        if unmarked and any(ledger.read_heads(self.git, unmarked).values()):  # a ref that holds no Ledger takes no mark
            return None
        if any(key not in view for key in state.ledger_keys()):  # it waits for a word, so no plan holds an action for it
            return None
        clone_id = self.runtime.clone_id()
        for key in groups:
            head = view.get(key)
            parent = ledger.first_parent(self.git, head) if head is not None else None
            if parent is None or not self.git.has_commit(parent):  # a shallow fetch brings the head alone
                return None
            read = ledger.read_heads(self.git, [head, parent])
            if any(found is None or found.minter_clone != clone_id for found in read.values()):
                return None
            if not allocator.idle(key):
                return None
        try:
            actions, refused = converge.plan(self.git, self.index, state, allocator, view, self._creation(state),
                                             self._starting(state, frozenset(groups)), confirm=False)
            if actions or refused or self._awaiting_record(state, view):
                return None
            for key, pending in groups.items():
                reg = state.registries[key]
                if not reg.is_file and self._grant_refusals(state, allocator, reg, allocator.head(key, view), requests, owners,
                                                            pending, refuses[key]):
                    return None
        except TesseraError:
            return None
        return view

    def _other_numbering(self, state: DesiredState, reg: Registry, head: ledger.LedgerHead | None,
                         again: str) -> TesseraError | None:
        """`E-MINT-NUMBERING` (ADR-2.2, AC-464): the first grant of a directory registry's prefix, its Ledger holding no
        row, while the working tree shows another numbering of that prefix (`_numbering_evidence`): numbered files
        stating it outside the storage, or in it under a name the declared template does not number, and the
        zero-padded ids of it that the citation scope reads. The grant is the act no command undoes, so it is refused
        before it, and the evidence classified as history or excluded, in the working tree's configuration, lifts it.
        Its `next:` numbers the files in the Registry (`_numbering_next`), else names the classification, then
        `again`, the mint as typed. None when the Ledger holds a row, or a counter a floor or a clear raised past
        `counter_start - 1`, whose numbers already account for an earlier numbering of the prefix (ADR-13.2); for a
        File registry; or with no evidence."""
        if reg.is_file or head is not None and (head.rows or head.counter != reg.counter_start - 1):
            return None
        files, padded = self._numbering_evidence(reg, validate_worktree(self.git))
        if not files and not padded:
            return None
        return fail("E-MINT-NUMBERING", reg.key,
                    f"{reg.prefix} has no grant yet, and the working tree holds another numbering of it: a first grant "
                    "would start a second numbering beside it, for good",
                    f"no other numbering of {reg.prefix} before its first grant", _numbering_found(files, padded),
                    self._numbering_next(state, reg, files, padded, again))

    def _numbering_evidence(self, reg: Registry, judging: DesiredState) -> tuple[list[str], list[Citation]]:
        """What shows another numbering of `reg`'s prefix in the working tree (ADR-2.2), as its own configuration
        classifies it: each numbered file of a folder of documents, or of the repository root, whose names state the
        prefix, two or more (`declaring.discover`, `declaring.root_records`), outside the storage or under a name the
        declared template does not number, among the files `git add` would hold; and each zero-padded lookalike of the
        prefix the citation scope reads (`CitationTable.padded`) padded to another width than the Registry's file
        names, `E-CITE-WIDTH`'s (`other_width`, ADR-7.2): one padded as they are is `E-CITE-PADDED`, of the same
        numbering. A padded id of a Registry whose cite policy is `relaxed` cites it, and is no lookalike: no
        evidence. A file `citations.exclude` or `citations.history`
        matches is classified, and none of either, as `judging`, the configuration the tree is read with, says.
        Both lists in byte order of their paths."""

        def classified(path: str) -> bool:
            return judging.citation_excluded(path) or judging.in_history(path)

        files = self._numbered_elsewhere(reg, judging)
        table = citation_table(self.git, WorktreeTree(self.git, WORKTREE, head_commit(self.git)), judging, self.index,
                               {})
        padded = [item for item in table.padded if item.address.split(".", 1)[0].rpartition("-")[0] == reg.prefix
                  and not classified(item.path) and other_width(judging, item) is not None]
        def by_path(path: str) -> bytes:
            return path.encode("utf-8", "surrogateescape")

        return files, sorted(padded, key=lambda item: (by_path(item.path), item.line, item.start))

    def _numbered_elsewhere(self, reg: Registry, judging: DesiredState) -> list[str]:
        """The numbered files that show another numbering of `reg`'s prefix (ADR-2.2, `_numbering_evidence`): each
        numbered file of a folder of documents, or of the repository root, whose names state the prefix, two or more,
        outside the storage or under a name the declared template does not number, among the files `git add` would
        hold, less those `citations.exclude` or `citations.history` of `judging` classify; in byte order."""
        paths = self._candidate_paths()
        files: list[str] = []
        for found in [*declaring.discover(paths), *declaring.root_records(paths)]:
            if found.prefix != reg.prefix or found.numbered < declaring.NUMBERED_LEAST:
                continue
            for name in declaring.numbered_names(found):
                path = posixpath.join(found.path, name) if found.path else name
                own = (found.path or ROOT) == reg.path and reg.read(reg.locator(path)).kind == NUMBERED
                if not own and not judging.citation_excluded(path) and not judging.in_history(path):
                    files.append(path)
        return sorted(files, key=lambda path: path.encode("utf-8", "surrogateescape"))

    def _numbering_next(self, state: DesiredState, reg: Registry, files: list[str], padded: list[Citation],
                        again: str) -> str:
        """`E-MINT-NUMBERING`'s `next:` (ADR-2.2): with numbered files, their numbering made the Registry's: all in one
        other folder, the repository root included, the Registry moved there (`registry move`, which writes `candidates
        = "named"` for the root, ADR-5.2), else the files outside its storage moved into it (`git mv`, `mv -n` when the
        index does not hold one); then the template their names state detected, the change landed, and the convergence
        that adopts them, each under the number its name states, as the projection of a Ledger that has granted no
        number (ADR-8.2); with padded
        ids alone, whose records the tree does not hold, the files citing them recorded as history, then `again`."""
        if not files:
            citing = sorted({item.path for item in padded}, key=lambda path: path.encode("utf-8", "surrogateescape"))
            return (f"if they cite another numbering kept elsewhere, add the files that cite them to citations.history "
                    f"in {REGISTRIES_FILE} ({listed_in_next(citing, 'file')}), then mint again: {again}")
        outside = [path for path in files if (posixpath.dirname(path) or ROOT) != reg.path]
        folders = {posixpath.dirname(path) or ROOT for path in outside}
        home = reg.path
        indexed = {record.decode("utf-8", "surrogateescape") for record in self.git.check(
            "ls-files", "-z", "--cached", "--", *outside).stdout.split(b"\0") if record} if outside else set()
        if len(folders) == 1 and len(outside) == len(files):
            home = folders.pop()
            steps = [f"tessr registry move {operand(reg.key)} {flagged('--path', home)}"]
        else:
            move = renaming(all(path in indexed for path in outside), [*outside, Blank(f"{operand(reg.path)}/")])
            steps = [f"{suggested('mkdir -p', [reg.path])} && {move}"] if outside else []
        steps.append(f"tessr setup detect {operand(reg.key)}")
        index = landings.changes(self.git)
        standing = {reg.repo_path(posixpath.basename(path)) if path in outside and home == reg.path else path: path
                    for path in files}
        moved = [path for path, source in standing.items() if path != source]
        brought = landings.naming([*moved, *(path for path, source in standing.items() if path == source
                                             and path in index.changed)], ["" if home == ROOT else home], index)
        gone = tuple(standing[path] for path in moved if standing[path] in indexed - index.staged)
        brought, staged = replace(brought, gone=(*brought.gone, *gone)), landings.Files()
        if moved and set(moved) == brought.paths and all(standing[path] in indexed for path in moved):
            brought, staged = staged, brought
        return self._landing_then(
            f"Number the {reg.prefix} records in {reg.key}", state.remote, state.default_branch, "tessr setup converge",
            brought, said="and adopt them", written=True, index=index, held=staged,
            lead=f"number those records in {reg.key}, each under the number its name states: {' && '.join(steps)} && ")

    # -- the global registry's declarations ------------------------------------------------------------

    def mint_plan(self, request: MintRequest) -> dict[str, Any]:
        """`tessr mint <registry> "<title>" --plan` (ADR-26.2.24.3): for the global registry, the preview of its names;
        for any other, what the mint would grant and write (`_entry_plan`). Either writes nothing."""
        state = self.desired()
        if state.names is not None and request.registry == state.names.key:
            if request.also:
                raise _also_global(request.registry, request)
            planned = self.declare(request, plan_only=True)
            if isinstance(planned, TesseraError):
                raise planned
            return {**planned, **ledger.floor_notices(self.allocator(state).floor_refs())}
        return self._entry_plan(state, request)

    @_judged_again
    def _entry_plan(self, state: DesiredState, request: MintRequest) -> dict[str, Any]:
        """`tessr mint <registry> "<title>" --plan` for a registry other than the global one (ADR-26.2.24.3, RUL-167.4):
        refused as the mint refuses it, then the id the next number of its Ledger, as the plan read the remote
        (`_read_remote`), would be, the path the mint would write, and the bytes the entry's file or its row would
        hold; it writes nothing and grants nothing, so another clone may take that number first. A registry with no
        Ledger is read as the convergence the mint runs first would create it. With `--also` (RUL-193.4), each title
        is refused as the batch's mint refuses it, the first refusal refusing the plan, and each `--also` title's id,
        path and bytes, at the numbers after the first, are listed under `also`, in order. In a tree that drafts, whose mint
        gives no number, no number that landed and no place an Entry holds refuses it (AC-626)."""
        misnamed = _misnamed(state, request)
        if misnamed is not None:
            raise misnamed
        if request.aliases or request.into is not None:
            raise _global_only(state, request.registry)
        if request.provisional:
            raise fail("E-CLI-USAGE", "--provisional", "a provisional mint writes its draft and grants nothing, so it has "
                       "no plan", "--provisional or --plan", "both",
                       "drop --plan; to see the ids its drafts would get: tessr sync --plan")
        reg = self._registry(state, request.registry, partial(self._mint_again, request))
        if reg.is_file:
            converge.allow_row(self.git, state, reg.key, reg.path)
        else:
            converge.allow_storage(self.git, state, reg.key, reg.path, False)
        units, _ = _batches([request])
        rows: set[str] = set()
        render = None
        for count, unit in enumerate(units):
            self._check_title(reg, unit.title)
            self._check_count(reg, list(range(count)))
            if reg.is_file:
                render = self._check_row(reg, unit.title, rows)
        found, read = (None, {}) if state.local_mode else self._read_remote(state, request.command(reg.key))
        fetch = None if found is None else found.answer(state.ledger_keys())
        with gitio.overlaid(read):
            state = self.desired()
            reg = state.registries[reg.key]
            floors = self._refuse_floors(state, [reg])
            allocator = self.allocator(state)
            head = allocator.head(reg.key, allocator.local_view())
            if head is None:
                try:
                    self._planned_start(state, [reg.key])
                except converge.Waiting as waiting:
                    titles = {count: unit.title for count, unit in enumerate(units)}
                    raise next(iter(self._led_away(state, reg.key, titles, waiting).values()), waiting)
                head = self._simulated_initial(state, reg)
            drafting = self._drafts_every_act(state)
            above = None if drafting else allocator.next_landed(reg.key, head)
            if above is not None:
                raise above
            numbering = self._other_numbering(state, reg, head, request.command(reg.key))
            if numbering is not None:
                raise numbering
            day = allocator.today()
            if not reg.is_file:
                refused = self._existing_refusals(reg, allocator.numbers(reg, head), units, list(range(len(units))),
                                                  self._locator_refusal(reg))
                if refused:
                    raise refused[min(refused)]
            planned = []
            numbers = list(islice(allocator.numbers(reg, head), len(units)))
            stepped = allocator.runs(reg, head, allocator.passed(reg, head, numbers))
            rows = [ledger.Row(number, ledger.ACTIVE, render(number, unit.title, day)[0] if reg.is_file
                               else reg.locator(reg.entry_path(number, unit.title)), "")
                    for number, unit in zip(numbers, units)]
            occupied = None if drafting else allocator.taken_refusal(head, rows, partial(mint_taken, reg))
            if occupied is not None:
                raise occupied
            for number, unit in zip(numbers, units):
                if reg.is_file:
                    path, data = reg.path, render(number, unit.title, day)[1]
                else:
                    path, data = reg.entry_path(number, unit.title), reg.entry_bytes(number, unit.title, day)
                planned.append({"id": reg.entry_id(number), "number": number, "path": path,
                                "bytes": data.decode("utf-8", "surrogateescape")})
            return {"plan": True, **planned[0], **({"also": planned[1:]} if request.also else {}), "fetch": fetch,
                    "configuration": self._configuration(state),
                    **({"drafting": True} if drafting else {}), **ledger.floor_notices(floors),
                    **passed_over(state.remote, [(reg, stepped)])}

    def declare(self, request: MintRequest, plan_only: bool) -> dict[str, Any] | TesseraError:
        """`tessr mint <global> "<name>" [--alias <name>]… [--in <file>] [--plan]`: refuse every name the
        grammar, the ledger or the working tree refuses before any number is allocated, preview every citation each
        name would make, and, without `--plan`, grant the next number and bind every name to it in one ledger commit
        signed by its author, whose message records the counts, then write the row. The working tree's refusals and
        the preview read it under the configuration `check --tree worktree` selects (UGD-7.1), whose line the plan
        prints, so a preview made during a configuration change is the commit's verdict; the ledger, the numbers and
        the declaring files are the desired state's. With `--provisional` (ADR-34.2.9), refused and previewed the same,
        it writes the declaring row and its `draft` line (`_name_draft`): no number is granted and no name bound
        until `tessr sync` grants the line's Provisional id."""
        state = self.desired()
        misnamed = _misnamed(state, request)
        if misnamed is not None:
            raise misnamed
        registry = self._global(state, request.registry)
        if request.aliases and registry.aliases is None:
            raise fail("E-CLI-USAGE", "--alias", "[global.rows] declares no aliases column, so a name has no place for "
                       "an alias", "an aliases column declared under [global.rows]", "--alias",
                       "mint the name without --alias, or declare aliases under [global.rows]")
        target = request.into if request.into is not None else registry.files[0]
        if not registry.declares_in(target):
            raise fail("E-CLI-USAGE", target, "--in names a file that declares no name",
                       "one of " + ", ".join(registry.files), target, "name a declaring file of [global]")
        converge.allow_row(self.git, state, registry.key, target)
        wanted = [request.title, *request.aliases]
        reading = self._worktree_reading()
        judging = reading.judging
        refusals = naming_rows.shape_refusals(wanted, judging.prefixes(), f"{registry.key}#{request.title}")
        if refusals:
            raise TesseraError(refusals if len(refusals) > 1 else refusals[0])
        viewed = checking.names_head(self.git, state, self.allocator(state).local_view())
        default = naming_rows.default_declares(self.git, state, registry)

        def refuse_taken(head: ledger.LedgerHead | None) -> None:
            taken = naming_rows.taken_refusal(registry, head, wanted, None, state.slugs, default)
            if taken is not None:
                own = self._own_row(state, judging, registry, head, taken.location.partition("#")[2], default, reading.tree)
                raise TesseraError(taken if own is None else replace(taken, message=f"{taken.message}; its row is {own[0]}", next=own[1]))

        refuse_taken(viewed)
        judgement = naming_rows.judge_names(self.git, judging, viewed, reading.tree, self.index)
        duplicate = naming_rows.tree_refusal(judging, judgement, wanted, None)
        if duplicate is not None:
            raise TesseraError(duplicate)
        data = self._worktree_bytes(target)
        header = naming_rows.table_header(data, registry)
        if header is None or (request.aliases and registry.aliases not in header[0]):
            missing = registry.column if header is None else registry.aliases
            raise fail("E-MINT-NO-TABLE", target, "the declaring file holds no table to write the row into",
                       f"a table whose header holds the column {missing}", "no such table" if data else "no file",
                       f"write the table's header row and delimiter row in {file_in_next(target)}, then mint; no number was allocated")
        previews, coordinate = self._previews(judging, reading.tree, judgement, wanted)
        if plan_only:
            self._refuse_floors(state, [registry])
            self._planned_start(state, [registry.key])
            return {"plan": True, "registry": registry.key, "path": target,
                    "names": naming.texts_once(item.to_json() for item in previews),
                    "configuration": checking.selected_configuration(self.git, state, reading.form)}
        if request.provisional:
            self._allow_moves()
            try:
                self._write_declaring_row(registry, target, naming_rows.row_bytes(
                    registry, header[0], request.title, list(request.aliases)), "; no name was bound")
            except TesseraError as exc:
                return exc
            drafted_id = self._name_draft(registry, f"{target}#{naming_rows.name_key(request.title, state.slugs)}")
            return {"plan": False, "id": drafted_id, "number": None, "address": drafted_id, "path": target,
                    "provisional": True, "names": naming.texts_once(item.to_json() for item in previews)}
        _, heads = self._converge(state, apply=True, named=frozenset({registry.key}))
        self._refuse_floors(state, [registry], heads)
        allocator = self.allocator(state)
        author = self._signer(request.author_date)
        day = allocator.today()
        row = naming_rows.row_bytes(registry, header[0], request.title, list(request.aliases))
        locator = f"{target}#{naming_rows.name_key(request.title, state.slugs)}"

        def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit, tuple[int, str, tuple[Stepped, ...]]]:
            refuse_taken(head)
            number = next(allocator.numbers(registry, head))
            entry = ledger.Row(number, ledger.ACTIVE, locator, self.git.object_oid("blob", row))
            bound = ledger.with_names(head.names, [ledger.NameBinding(name, number, ledger.ACTIVE) for name in wanted])
            message = f"Mint {registry.entry_id(number)}\n\n" + _bind_lines(registry, number, previews, coordinate)
            passed = allocator.passed(registry, head, [number])
            built = allocator.child(head, number, ledger.with_rows(head, [entry]),
                                    f"mint {number} {request.title}\n" + ledger.bind_op(number, wanted), message,
                                    dates={number: day}, names=bound, author=author)
            return built, (number, built.commit, allocator.runs(registry, head, passed))

        self._may_write([target])

        def landed(_key: str, granted: tuple[int, str, tuple[Stepped, ...]], _attempts: int) -> None:
            entry_id = registry.entry_id(granted[0])

            def undelivered(refused: OSError | Misplaced) -> TesseraError:
                return _undelivered(entry_id, target, row, refused, row=True)

            try:
                with clonefiles.told_as(undelivered):
                    self._write_declaring_row(registry, target, row, f"; {entry_id} stays owned")
            except OSError as failed:
                raise undelivered(failed) from failed

        allocator.gives()
        try:
            (number, commit, stepped), _ = allocator.write({registry.key: compute}, heads, landed=landed, ids=lambda _, granted: [
                registry.entry_id(granted[0])])[registry.key]
        except NotReadBack as unknown:
            pushed, granted = unknown.given[registry.key]
            raise unknown.of_mint([registry.entry_id(granted[0])], pushed, request.as_typed()) from unknown
        entry_id = registry.entry_id(number)
        return {"plan": False, "id": entry_id, "number": number, "address": entry_id, "path": target,
                "provisional": False, "ledger": commit,
                "names": naming.texts_once(item.to_json() for item in previews),
                **passed_over(state.remote, [(registry, stepped)])}

    def _own_row(self, state: DesiredState, judging: DesiredState, registry: GlobalRegistry, head: ledger.LedgerHead, name: str,
                 default: frozenset[str], tree: Tree) -> tuple[str, str] | None:
        """The row to write, as a message shows it, and the `next:` of a mint refused for the name `name` that this clone
        itself bound and that neither the working tree nor the default branch declares, as after a push that could not be
        read back (ADR-2.2). None for any other, whose refusal keeps its own."""
        key = naming_rows.name_key(name, state.slugs)
        bound = next((binding for binding in head.names if naming_rows.name_key(binding.name, state.slugs) == key), None)
        row = head.row(bound.number) if bound is not None and bound.state == ledger.ACTIVE else None
        if row is None or key in default:
            return None
        given = ledger.granted_under(self.git, head.commit, {row.number}).get(row.number)
        if not given or given[0].clone != self.runtime.clone_id():
            return None
        judgement = naming_rows.judge_names(self.git, judging, head, tree, self.index)
        if any(naming_rows.name_key(declared.name, state.slugs) == key for each in judgement.rows for declared in each.names):
            return None
        bindings = {binding.name: binding for binding in head.names}
        primary, path = naming_rows.ledger_primary(row, bindings, state.slugs), row.locator.rpartition("#")[0]
        header = naming_rows.table_header(self._worktree_bytes(path), registry) if registry.declares_in(path) else None
        if primary is None or header is None:
            return None
        aliases = [binding.name for binding in head.names if binding.number == row.number and binding.name != primary]
        text = naming_rows.row_bytes(registry, header[0], primary, aliases, b"").decode("utf-8")
        entry_id = registry.entry_id(row.number)
        return visible(text), repair(
            f"if another branch or worktree of this clone declares it: cite {entry_id} once the default branch declares it; "
            f"if none does: write the row given above by hand in {file_in_next(path)}")

    def adopt_names(self, members: list[str], plan_only: bool, drafted: dict[str, str] | None = None) -> dict[str, Any]:
        """`tessr adopt <file>[#<name>]… [--plan]` (ADR-23.2.2): bind every name of the declaring row that
        writes `<name>` and that no ledger row binds, to the entry another name of the row is bound to, or to the next
        number when none is; a declaring file named whole, every row of it holding such a name, in file order. One
        signed ledger commit per row, its message recording each name's counts. Every row's refusals are found before
        the first commit, so the act is whole or nothing. The plan previews and writes nothing. The row lookup, the
        working tree's refusals and the preview read it once, under the configuration `check --tree worktree` selects
        (`_worktree_reading`, UGD-7.1), whose line the plan prints, so a plan made during a configuration change is the
        commit's verdict; the ledger and the numbers are the desired state's."""
        state = self.desired()
        reading = self._worktree_reading()
        judging = reading.judging
        if state.names is None and not plan_only:
            raise _undeclared_global(members[0])
        registry = judging.names
        default = naming_rows.default_declares(self.git, state, registry)
        allocator = self.allocator(judging)
        creating = None
        if plan_only:
            heads = None
            creating = self._planned_creation(judging, reading.tree, state)
            viewed = creating.head() if creating is not None else checking.names_head(self.git, state,
                                                                                      allocator.local_view())
        else:
            _, heads = self._converge(state, apply=True, named=frozenset({registry.key}))
            viewed = checking.names_head(self.git, state, heads)
        floors = self._refuse_floors(judging, [registry], heads)
        judgement = naming_rows.judge_names(self.git, judging, viewed, reading.tree, self.index)
        created, members = _created_rows(creating, viewed, judging, judgement, members)
        previewing = self._previewer(judging, reading.tree, judgement)
        acts = []
        for member, row in _declaring_rows(viewed, judgement, members):
            unbound = [declared.name for declared in row.names if viewed.binding(declared.name) is None]
            if not unbound:
                numbers = sorted({viewed.binding(declared.name).number for declared in row.names})
                raise fail("E-ADOPT-KNOWN", member, f"every name of the row is bound to {registry.entry_id(numbers[0])}",
                           "a row holding a name no ledger row binds", ", ".join(literal(d.name) for d in row.names),
                           "nothing to do: the row's names are bound")
            refusals = naming_rows.shape_refusals(unbound, judging.prefixes(), member)
            if refusals:
                raise TesseraError(refusals if len(refusals) > 1 else refusals[0])
            refused = naming_rows.row_refusal(registry, viewed, judgement, row, member)
            if refused is not None:
                raise TesseraError(refused)
            numbers = sorted({viewed.binding(declared.name).number for declared in row.names
                              if viewed.binding(declared.name) is not None})
            number = numbers[0] if numbers else None
            taken = (naming_rows.taken_refusal(registry, viewed, unbound, number, state.slugs, default)
                     or naming_rows.tree_refusal(judging, judgement, unbound, row))
            if taken is not None:
                raise TesseraError(taken)
            previews, coordinate = previewing(unbound)
            acts.append((row, unbound, number, previews, coordinate, [item.to_json() for item in previews]))
        naming.texts_once([*(name for item in created for name in item["names"]),
                           *(name for *_, names in acts for name in names)])
        adopted = []
        author = None if plan_only else self._signer()
        for row, unbound, number, previews, coordinate, names in acts:
            path = row.path
            item = {"path": path, "row": row.line, "names": names}
            if plan_only:
                adopted.append({**item, "id": registry.entry_id(number) if number is not None else None,
                                "number": number})
                continue
            day = allocator.today()
            data = self._worktree_bytes(path)
            source = split_lines(data)[row.line - 1]
            blob = self.git.object_oid("blob", data[source.start:source.end_with_newline])
            locator = f"{path}#{naming_rows.name_key(row.names[0].name, state.slugs)}"

            def compute(head: ledger.LedgerHead, unbound=unbound, number=number, previews=previews, blob=blob,
                        locator=locator, row=row) -> tuple[ledger.BuiltCommit, tuple[int, str, tuple[Stepped, ...]]]:
                unbound = [name for name in unbound if head.binding(name) is None]
                if not unbound:
                    raise fail("E-ADOPT-KNOWN", f"{row.path}#{row.names[0].name}", "every name of the row is bound",
                               "a row holding a name no ledger row binds", "every name bound by another clone",
                               "nothing to do: the row's names are bound")
                previews = [item for item in previews if item.name in unbound]
                again = naming_rows.row_refusal(registry, head, judgement, row, f"{row.path}#{row.names[0].name}")
                if again is not None:
                    raise TesseraError(again)
                granted = number
                if granted is None:
                    granted = next((head.binding(declared.name).number for declared in row.names
                                    if head.binding(declared.name) is not None), None)
                refused = naming_rows.taken_refusal(registry, head, unbound, granted, state.slugs, default)
                if refused is not None:
                    raise TesseraError(refused)
                rows, counter, dates, op, passed = list(head.rows), head.counter, {}, "", frozenset()
                if granted is None:
                    granted = counter = next(allocator.numbers(registry, head))
                    passed = allocator.passed(registry, head, [granted])
                    rows = ledger.with_rows(head, [ledger.Row(granted, ledger.ACTIVE, locator, blob)])
                    dates = {granted: day}
                    op = f"adopt {granted}\n"
                bound = ledger.with_names(head.names, [ledger.NameBinding(name, granted, ledger.ACTIVE)
                                                       for name in unbound])
                message = (f"Adopt {registry.entry_id(granted)}\n\n"
                           + _bind_lines(registry, granted, previews, coordinate))
                pairs = head.drafts
                if drafted and locator in drafted:
                    pairs = (*head.drafts, (drafted[locator], registry.entry_id(granted)))
                built = allocator.child(head, counter, rows, op + ledger.bind_op(granted, unbound), message,
                                        dates=dates, names=bound, author=author, drafts=pairs)
                return built, (granted, built.commit, allocator.runs(registry, head, passed))

            allocator.gives()
            (granted, commit, stepped), _ = allocator.write({registry.key: compute}, heads, ids=lambda _, bound: [
                registry.entry_id(bound[0])])[registry.key]
            heads = None
            self._step_over(registry, stepped)
            adopted.append({**item, "id": registry.entry_id(granted), "number": granted, "ledger": commit})
        return {"plan": plan_only, "registries": [], "names": created + adopted,
                **({"configuration": checking.selected_configuration(self.git, state, reading.form)}
                   if plan_only else {}), **ledger.floor_notices(floors), **self._passed_over(state)}

    def adopt_registries(self, members: list[str], plan_only: bool) -> dict[str, Any]:
        """`tessr adopt .tessera/registries.toml[#<name>]… [--plan]` (ADR-23.2.6): bind every name of each named
        registry (`#<name>`, any one of its `names`; the file alone, every registry that lists names, in key order) that
        no ledger row binds, to the entry its other names are bound to, else to the next number, in one ledger commit
        signed by its author, previewed as a row's adoption is. The registries are those of the configuration `check
        --tree worktree` selects (UGD-7.1): the working tree's during a declaration, else the desired state's. A name this clone's ledger view left unbound before the act, and that another clone has bound
        since to another entry, is refused `E-NAME-TAKEN`, a compare-and-swap on the global ledger. Where the desired
        state declares no global registry, the working tree that declares one gets the plan of its ledger's creation,
        each binding marked as such, and an apply is refused `E-MINT-REGISTRY`; where the desired state declares one
        whose ledger this clone has not created, the apply converges first, and the plan lists the creation's bindings
        first. Its plan names, under `display`, each registry that lists no names: its title is a display string, which
        nothing binds."""
        desired = self.desired()
        reach = checking.Reach(self.git, self.index, WORKTREE, self._cache, self._ledgers_read, None)
        tree, judging, errors, readable, form = reach.configured
        if not readable:
            raise TesseraError(errors)
        if judging.names is None:
            raise _global_only(judging, REGISTRIES_FILE)
        registry = judging.names
        keys = [key for key in getattr(form, "keys", ()) if key in judging.registries]
        configuration = self._configuration(desired, **({"registry_from": "worktree"} if keys else {}))
        if keys:
            configuration["registries"] = keys
        allocator = self.allocator(judging)
        creating: naming_rows.Creation | None = None
        seen: ledger.LedgerHead | None = None
        if desired.names is None and not plan_only:
            raise _undeclared_global(members[0])
        if plan_only:
            heads = None
            creating = self._planned_creation(judging, tree, desired)
            viewed = creating.head() if creating is not None else checking.names_head(self.git, judging,
                                                                                      allocator.local_view())
        else:
            refs = allocator.local_view()
            seen = checking.names_head(self.git, judging, refs) if registry.key in refs else None
            _, heads = self._converge(desired, apply=True, named=frozenset({registry.key}))
            viewed = checking.names_head(self.git, judging, heads)
        floors = self._refuse_floors(judging, [registry], heads)
        known = seen if not plan_only and desired.names is not None and seen is not None else viewed
        default = naming_rows.default_declares(self.git, desired, registry)
        judgement = naming_rows.judge_names(self.git, judging, viewed, tree, self.index)
        rows = [row for row in judgement.rows if row.registry is not None]
        chosen: list[tuple[str, naming_rows.DeclaringRow]] = []
        for member in members:
            _, _, written = member.partition("#")
            if not written:
                chosen.extend((f"{REGISTRIES_FILE}#{row.names[0].name}", row) for row in rows)
                continue
            row = next((row for row in rows if any(declared.name == written for declared in row.names)), None)
            if row is None:
                raise fail("E-ADOPT-MISSING", member, "no registry the configuration declares holds this name",
                           f"a registry whose names hold {literal(written)}", "no such registry",
                           f"name a registry as {REGISTRIES_FILE}#<one of its names>")
            chosen.append((member, row))
        whole = any("#" not in member for member in members)
        bindings: list[tuple[str, naming_rows.DeclaringRow, list[str], int | None]] = []
        for member, row in chosen:
            unbound = [declared.name for declared in row.names if known.binding(declared.name) is None]
            if not unbound:
                if whole:
                    continue
                number = known.binding(row.names[0].name).number
                raise fail("E-ADOPT-KNOWN", member, f"every name of registry {row.registry} is bound to "
                           f"{registry.entry_id(number)}", "a registry holding a name no ledger row binds",
                           ", ".join(f'"{declared.name}"' for declared in row.names),
                           "nothing to do: the registry's names are bound")
            refusals = naming_rows.shape_refusals(unbound, judging.prefixes(), member)
            if refusals:
                raise TesseraError(refusals if len(refusals) > 1 else refusals[0])
            numbers = sorted({known.binding(declared.name).number for declared in row.names
                              if known.binding(declared.name) is not None})
            number = numbers[0] if numbers else _kept_entry(desired, row.registry, known)
            taken = naming_rows.taken_refusal(registry, viewed, unbound, number, judging.slugs, default)
            if taken is not None:
                raise TesseraError(taken)
            refused = (naming_rows.row_refusal(registry, viewed, judgement, row, member)
                       or naming_rows.tree_refusal(judging, judgement, unbound, row))
            if refused is not None:
                raise TesseraError(refused)
            bindings.append((member, row, unbound, number))
        wanted = [name for _, _, unbound, _ in bindings for name in unbound]
        previews, coordinate = self._previews(judging, tree, judgement, wanted) if wanted else ([], "")
        by_name = {item.name: item for item in previews}
        created = [] if creating is None else _creation_items(creating, judgement)
        planned = [{"path": REGISTRIES_FILE, "row": row.line, "registry": row.registry,
                    "id": registry.entry_id(number) if number is not None else None, "number": number,
                    "names": [by_name[name].to_json() for name in unbound]} for _, row, unbound, number in bindings]
        naming.texts_once(name for item in created + planned for name in item["names"])
        if plan_only:
            display = [{"registry": key, "title": judging.registries[key].title} for key in sorted(judging.registries)
                       if not judging.registries[key].names]
            return {"plan": True, "registries": [], "names": created + planned, "display": display,
                    "configuration": configuration, **ledger.floor_notices(floors)}
        if not bindings:
            return {"plan": False, "registries": [], "names": [], **ledger.floor_notices(floors)}
        author = self._signer()
        day = allocator.today()
        data = ownfiles.held(self.worktree, REGISTRIES_FILE)
        lines = split_lines(data)

        def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit, tuple[list[int], str, tuple[Stepped, ...]]]:
            rows, counter, dates, bound, adopted, op, message = list(head.rows), head.counter, {}, [], [], "", ""
            kept = allocator.kept(head)
            granted_numbers, fresh = [], allocator.numbers(registry, head)
            for member, row, unbound, number in bindings:
                if number is None and f"{REGISTRIES_FILE}#{row.registry}" in kept:
                    granted_numbers.append(kept[f"{REGISTRIES_FILE}#{row.registry}"])
                    continue
                refused = naming_rows.taken_refusal(registry, head, unbound, number, judging.slugs, default)
                if refused is not None:
                    raise TesseraError(refused)
                unbound = [name for name in unbound if head.binding(name) is None]
                if not unbound:
                    raise fail("E-ADOPT-KNOWN", member, f"every name of registry {row.registry} is bound",
                               "a registry holding a name no ledger row binds", "every name bound by another clone",
                               "nothing to do: the registry's names are bound")
                again = naming_rows.row_refusal(registry, head, judgement, row, member)
                if again is not None:
                    raise TesseraError(again)
                granted = number if number is not None else next(
                    (head.binding(declared.name).number for declared in row.names
                     if head.binding(declared.name) is not None), _kept_entry(desired, row.registry, head))
                refused = naming_rows.taken_refusal(registry, head, unbound, granted, judging.slugs, default)
                if refused is not None:
                    raise TesseraError(refused)
                if granted is None:
                    granted = counter = next(fresh)
                    source = lines[row.line - 1]
                    blob = self.git.object_oid("blob", data[source.start:source.end_with_newline])
                    rows = [*rows, ledger.Row(granted, ledger.ACTIVE, f"{REGISTRIES_FILE}#{row.registry}", blob)]
                    dates[granted] = day
                    adopted.append(granted)
                bound.extend(ledger.NameBinding(name, granted, ledger.ACTIVE) for name in unbound)
                op += ledger.bind_op(granted, unbound)
                message += _bind_lines(registry, granted, [by_name[name] for name in unbound], coordinate)
                granted_numbers.append(granted)
            names = ledger.with_names(head.names, bound)
            title = "Adopt " + ", ".join(registry.entry_id(number) for number in dict.fromkeys(granted_numbers))
            passed = allocator.passed(registry, head, adopted) if adopted else frozenset()
            built = allocator.child(head, counter, sorted(rows, key=lambda row: row.number),
                                    (ledger.adopt_op(adopted) if adopted else "") + op, f"{title}\n\n{message}",
                                    dates=dates, names=names, author=author)
            return built, (granted_numbers, built.commit, allocator.runs(registry, head, passed))

        allocator.gives()
        (granted, commit, stepped), _ = allocator.write({registry.key: compute}, heads, ids=lambda _, bound: [
            registry.entry_id(number) for number in dict.fromkeys(bound[0])])[registry.key]
        return {"plan": False, "registries": [], "ledger": commit,
                "names": [{**item, "id": registry.entry_id(number), "number": number}
                          for item, number in zip(planned, granted)], **ledger.floor_notices(floors),
                **passed_over(desired.remote, [(registry, stepped)])}

    def _global(self, state: DesiredState, key: str) -> GlobalRegistry:
        if state.names is None or key != state.names.key:
            raise _global_only(state, key)
        return state.names

    def _planned_creation(self, judging: DesiredState, tree: Tree, desired: DesiredState | None
                          ) -> naming_rows.Creation | None:
        """The Global registry's first Ledger commit as a plan lists it (ADR-23.2.6): while the default branch
        declares no global registry (`desired`, None when it holds no configuration), its creation on `tree` under
        `judging`, the configuration that declares it; once it does, its creation on the default branch's commit,
        unless this clone holds its ledger; None when `judging` declares no global registry."""
        if judging.names is None:
            return None
        allocator = self.allocator(judging)
        floor = allocator.floors().get(judging.names.prefix)
        if desired is None or desired.names is None:
            return naming.creation(self.git, self.index, judging, tree, floor,
                                   desired.coordinate if desired is not None else None)
        if desired.names.key in allocator.local_view():
            return None
        return naming.creation(self.git, self.index, desired, CommitTree(self.git, DEFAULT, desired.coordinate), floor,
                               desired.coordinate)

    def _previews(self, state: DesiredState, tree: WorktreeTree, judgement: naming_rows.NamesJudgement,
                  wanted: list[str]) -> tuple[list[naming.Preview], str]:
        """Each name's preview in the working tree (ADR-23.2.2), `_previewer`'s for `wanted`."""
        return self._previewer(state, tree, judgement)(wanted)

    def _previewer(self, state: DesiredState, tree: WorktreeTree, judgement: naming_rows.NamesJudgement
                   ) -> Callable[[list[str]], tuple[list[naming.Preview], str]]:
        """The preview of each name of a list to bind, in the working tree (ADR-23.2.2): the name scan `check` runs,
        over the working tree's citation table, with that list added to the tree's name set (`naming.name_set`), and
        the working tree's coordinate stamp. The table and the stamp are read once, at the first list, and serve every
        list after it: an adoption previews each row of a file against the one tree it judged (ADR-23.2.2), so a file
        of many rows costs one scan of the tree and one stamp, not one per row."""
        read: list[tuple[CitationTable, str]] = []
        declared = naming.name_set(state, judgement)
        matched: dict[tuple[str, ...], CitationTable] = {}

        def previews(wanted: list[str]) -> tuple[list[naming.Preview], str]:
            if not read:
                read.append((self._name_base(state, tree), coordinate_text(checking.stamp(self.git, tree, state))))
            table, coordinate = read[0]
            names = declared.adding(wanted)
            if names.names not in matched:  # A row of the tree adds no name to the tree's own: one table for them all.
                matched.clear()
                matched[names.names] = naming.with_names(self.git, self.index, table, state.prefixes(), names)
            return naming.preview(self.git, matched[names.names], wanted), coordinate
        return previews

    def _name_base(self, state: DesiredState, tree: Tree) -> CitationTable:
        """The citation table of `tree` that a name scan matches names in, the foreign scopes' names included."""
        return foreign_scopes.with_foreign_names(self.git, self.index, state,
                                                 citation_table(self.git, tree, state, self.index, {}))

    def _name_tables(self, state: DesiredState, tree: Tree, sets: list[naming.NameSet]) -> list[CitationTable]:
        """The citation table of `tree`, read once, with its name rows matched with each name set of `sets`: the one
        name scan `check` runs (ADR-23.2.2), never a second matcher."""
        table = self._name_base(state, tree)
        return [naming.with_names(self.git, self.index, table, state.prefixes(), names) for names in sets]

    def _worktree_bytes(self, path: str) -> bytes | None:
        full = self.worktree / path
        return clonefiles.read_regular(full) if clonefiles.regular(full) else None

    def _write_declaring_row(self, registry: GlobalRegistry, path: str, row: bytes, owned: str) -> None:
        """Insert a minted row after the last body row of the declaring file's last declaring table."""
        data = self._worktree_bytes(path)
        header = naming_rows.table_header(data, registry)
        if header is None:
            raise fail("E-MINT-NO-TABLE", path, f"the declaring file holds no table{owned}",
                       f"a table whose header holds the column {registry.column}", "no such table",
                       repair(f"write the table's header row and delimiter row in {file_in_next(path)}, then write the row by hand"))
        _, line = header
        terminator = rowform.line_terminator(data, line)
        ownfiles.put(self.worktree, path, rowform.insert_after_line(data, line, row[:-1] + terminator), data)

    def _signer(self, date: str | None = None) -> bytes:
        """The author of a signed ledger act, a name's binding: git's author identity in this clone."""
        found = self.git.signer(author_date() if date is None else date)
        if found.returncode != 0:
            raise fail("E-GIT", "git var GIT_AUTHOR_IDENT", "a name's binding is signed by its author, and git names none",
                       "a configured user.name and user.email", found.stderr.decode("utf-8", "replace").strip()
                       or "no identity", 'no number was allocated; set your identity, then bind again: git config user.name "<name>" && git config '
                       'user.email "<email>"')
        return found.stdout.strip()

    def refuse_left(self) -> None:
        """Refuse an act that would write a Ledger in Local mode in a clone whose place a copy took (`denied.left`); a tree
        that drafts every act writes none."""
        if denied.is_left(self.git):
            state = self.desired()
            if state.local_mode and not self._drafts_every_act(state):
                denied.left(self.git)

    def _may_write(self, paths: list[str]) -> None:
        """Refuse a command that will write the files `paths` before it takes a number, where a link stands in root's way, or a
        folder of another account's in any other's (ADR-3.2.2)."""
        places = [self.worktree / path for path in paths]
        refuse_misplaced(places)
        denied.folders(self.git, places)

    def _locator_refusal(self, reg: Registry):
        """What refuses a directory registry's title against the number it would be granted, before the ledger moves: a
        rendered locator that is not portable, or that does not read back as that number, `E-MINT-TITLE`; a link on the way
        to the entry's folder (`converge.allow_documents`); an entry path equal to a tracked path of the
        storage under full case folding and NFC, `E-MINT-EXISTS`."""
        tracked = Folded(record.decode("utf-8", "surrogateescape")
                         for record in self.git.check("ls-files", "-z", "--", reg.path).stdout.split(b"\0") if record)

        def refuse(number: int, title: str) -> TesseraError | None:
            path = reg.entry_path(number, title)
            unnamed = _unportable_error(reg, path) or _misread_error(reg, path, number)
            if unnamed is not None:
                return unnamed
            try:
                self._may_write([path])
                converge.allow_documents(self.git, reg.key, [path])
            except TesseraError as refused:
                return refused
            others = tracked.matching(path)
            if others:
                return fail("E-MINT-EXISTS", path, "a tracked file holds the entry path under case folding and NFC",
                            "no tracked path equal to the entry path under full case folding and NFC (UGD-16.1)",
                            ", ".join(others), "rename or move the tracked file, then mint again")
            return None
        return refuse

    def _existing_refusals(self, reg: Registry, numbers: Iterator[int], requests: list[MintRequest],
                           pending: list[int], refuse: Callable[[int, str], TesseraError | None]
                           ) -> dict[int, TesseraError]:
        """Each pending request refused before any number is taken, for the number it expects, the next of `numbers`
        (`Allocator.numbers`): first by `refuse`, the locator's refusal (`_locator_refusal`); then `E-MINT-EXISTS` (AC-13) when
        its entry path already holds a file, tracked or not. Nothing is granted for a refused request, and
        the requests after it expect the numbers it would have taken. The locator's refusal comes first so that a
        tracked file equal to the entry path under case folding is named as such on every disk (AC-187): a
        case-folding disk also finds that file at the entry path itself."""
        refused: dict[int, TesseraError] = {}
        number = next(numbers)
        for index in pending:
            path = reg.entry_path(number, requests[index].title)
            full = self.worktree / path
            located = refuse(number, requests[index].title)
            if located is not None:
                refused[index] = located
                continue
            if clonefiles.exists(full) or clonefiles.is_link(full):
                refused[index] = fail("E-MINT-EXISTS", path, f"a file is already at the path of {reg.entry_id(number)}, "
                                      "the number this mint expects; nothing is granted", "no file at the entry path",
                                      "an existing file",
                                      f"if it is a document of yours: {suggested('tessr adopt', [path], '--plan')}; if it is not: "
                                      "move it away, then mint again")
                continue
            number = next(numbers)
        return refused

    def _write_entry(self, reg: Registry, minted: Minted, title: str) -> dict[str, Any] | TesseraError:
        path = reg.entry_path(minted.number, title)
        oversized = _oversized_error(path, f"; {minted.entry_id} stays owned")
        if oversized is not None:
            return oversized
        data = reg.entry_bytes(minted.number, title, minted.day)
        try:
            with clonefiles.told_as(lambda refused: _undelivered(minted.entry_id, path, data, refused, row=False)):
                created = ownfiles.create(self.worktree, path, data)
        except TesseraError as undelivered:
            return undelivered
        except OSError as failed:
            return _undelivered(minted.entry_id, path, data, failed, row=False)
        if not created:
            return fail("E-MINT-EXISTS", path, f"{minted.entry_id} is granted, and the file already at its path is now "
                        f"its document", "no file at the entry path", "an existing file",
                        f"keep it as {minted.entry_id}, or move it away and retire {minted.entry_id}")
        return {"id": minted.entry_id, "number": minted.number, "address": minted.entry_id,
                "path": path, "provisional": False}

    def _file_bytes(self, reg: Registry) -> bytes | None:
        path = self.worktree / reg.path
        return clonefiles.read_regular(path) if clonefiles.regular(path) else None

    def _check_row(self, reg: Registry, title: str, planned: set[str]):
        """Refuse a mint into a file registry before any number is allocated: a table-row file
        without a row table (`E-MINT-NO-TABLE`), a text key the file or this group already holds
        (`E-MINT-EXISTS`), a row the file would not read back as an entry (`_check_read_back`). Returns the rendering of
        the rows this registry's mint writes."""
        form = reg.rows
        if form.on == rowform.HEADING:
            self._check_read_back(reg, self._file_bytes(reg), title)
            return lambda number, title, day: (rowform.LOCATOR_MARK + reg.entry_id(number),
                                               self._heading_row(reg, reg.entry_id(number), title, day))
        data = self._file_bytes(reg)
        header = rowform.table_header(data, form) if data is not None else None
        if header is None:
            raise fail("E-MINT-NO-TABLE", reg.path, "the registry's file holds no row table",
                       f"a table whose header holds the column {form.column}",
                       "no file" if data is None else "no such table",
                       f"write the table's header row and delimiter row in {file_in_next(reg.path)}, then mint")
        names, _ = header
        if form.key == rowform.TEXT_KEY:
            key = rowform.row_text_key(title, reg.slugs)
            existing = set(self.index.rows(data, reg).keys())
            if key in existing or key in planned:
                raise fail("E-MINT-EXISTS", reg.path, "a row with this key already exists",
                           "a title whose key no row of the file has", f"the key {key}",
                           "mint another title, or use the existing row")
            planned.add(key)
        self._check_read_back(reg, data, title)

        def render(number: int, title: str, day: str) -> tuple[str, bytes]:
            entry_id = reg.entry_id(number)
            locator = entry_id if form.key == rowform.ID_KEY else rowform.row_text_key(title, reg.slugs)
            return rowform.LOCATOR_MARK + locator, rowform.table_row_bytes(form, names, entry_id, title)

        return render

    def _check_read_back(self, reg: Registry, data: bytes | None, title: str) -> None:
        """Refuse a mint whose row the file would not read back as an entry, before a number or a draft is spent on it
        (ADR-9.2): the file's bytes with the row in place are read as every reader reads them, under a number no row
        holds. Where a plain title is not read back either, the file is at fault, `E-FORM-ROWS`: it ends inside a block
        that holds whatever is appended. Else the title is, `E-MINT-TITLE`: its text leaves the row with no key or no
        title."""
        def read(data: bytes | None) -> rowform.RowTable:
            with leftout.refusing(reg.path, data):
                return rowform.read_rows(data, reg.rows, reg.prefix, list(reg.peers), reg.slugs, reg.former)

        before = read(data)
        entry_id = reg.entry_id(max([reg.counter_start - 1, *(row.number or 0 for row in before.rows)]) + 1)

        def reads(title: str) -> bool:
            after, key, _ = self._with_row(reg, data, entry_id, title, "", None)
            table = read(after)
            return key != "" and table.find(key) is not None and len(table.errors) <= len(before.errors)

        if reads(title):
            return
        if reg.rows.on == rowform.HEADING and not reads("Title"):
            raise fail("E-FORM-ROWS", reg.path, "a row appended to the file would be read as no entry; nothing is granted",
                       "a file whose last block is closed", "a code fence, a comment or an HTML block still open at its "
                       "end", f"close it at the end of {file_in_next(reg.path)}, then mint again")
        raise fail("E-MINT-TITLE", "title", "the title is not acceptable",
                   f"a title whose row {reg.path} reads back as an entry", f"{sent(title)}, whose row states no title",
                   "write markup as code, or pass a title in plain words")

    def _write_row(self, reg: Registry, minted: Minted, title: str) -> dict[str, Any] | TesseraError:
        """Write a minted row into the registry's file: a heading row appended at its end (the
        file created with the row alone when absent), a table row inserted after the last body row of its
        last row table."""
        def undelivered(refused: Misplaced) -> TesseraError:
            row = (self._heading_row(reg, minted.entry_id, title, minted.day) if reg.rows.on == rowform.HEADING
                   else f"| {minted.entry_id} | {title} |".encode("utf-8"))
            return _undelivered(minted.entry_id, reg.path, row, refused, row=True)

        try:
            with clonefiles.told_as(undelivered):
                data = self._file_bytes(reg)
                self._write_file_row(reg, data, minted.entry_id, title, f"; {minted.entry_id} stays owned", minted.day)
        except TesseraError as exc:
            return exc
        return {"id": minted.entry_id, "number": minted.number, "address": minted.entry_id, "path": reg.path,
                "provisional": False}

    @staticmethod
    def _heading_row(reg: Registry, entry_id: str, title: str, granted: str | None) -> bytes:
        return (rowform.heading_row_bytes(reg.rows, entry_id, title)
                + skeleton(reg.shape, granted, entry_id, reg.form, reg.rows.level).encode("utf-8"))

    def _check_count(self, reg: Registry, planned: list[int]) -> None:
        """`E-MINT-COUNT` before any number is allocated: the working tree already holds `max_entries`
        entries of the registry, its drafts counted as `check` counts them (`checking.counted_members`), and the mints
        this group already plans into it."""
        cap = reg.shape.max_entries if reg.shape is not None else None
        if cap is None:
            return
        if reg.is_file:
            held = len(self.index.rows(self._file_bytes(reg), reg).rows)
        else:
            held = sum(1 for path in WorktreeTree(self.git, "worktree", head_commit(self.git)).files(reg.path)
                       if reg.is_candidate(path) or reg.draft_of(path) is not None)
        count = held + len(planned)
        if count >= cap:
            raise fail("E-MINT-COUNT", reg.key,
                       f"registry {reg.key} already holds {quantity(count, 'entry', 'entries')} in the working tree, "
                       "its shape's max_entries", f"fewer than {quantity(cap, 'entry', 'entries')} before a mint",
                       quantity(count, "entry", "entries"),
                       f"close an entry of {reg.key} first (remove it, UG-13.2), then mint; no number was allocated")

    def _write_file_row(self, reg: Registry, data: bytes | None, entry_id: str, title: str, owned: str,
                        granted: str | None = None) -> str:
        """Write one row carrying `entry_id` (final or provisional) and return its key; a heading row carries its
        shape's skeleton, a `granted` field filled with `granted` (None for a provisional row). A write that fails is
        `E-MINT-WRITE` where the number is granted (`owned` says so), else raised."""
        keys = set(self.index.rows(data, reg).keys())
        after, key, row = self._with_row(reg, data, entry_id, title, owned, granted)
        if key in keys:
            raise fail("E-MINT-EXISTS", f"{reg.path}#{key}", f"a row with this key already exists{owned}",
                       "a key no row of the file has", f"the row {key}", "remove or rename the existing row")
        try:
            ownfiles.put(self.worktree, reg.path, after, data)
        except (OSError, Misplaced) as failed:
            if not owned:
                raise
            raise _undelivered(entry_id, reg.path, row, failed, row=True) from failed
        return key

    def _with_row(self, reg: Registry, data: bytes | None, entry_id: str, title: str, owned: str,
                  granted: str | None) -> tuple[bytes, str, bytes]:
        """The file's bytes `data` with the row of `entry_id` in place, as a mint writes it, that row's key, and the row."""
        form = reg.rows
        if form.on == rowform.HEADING:
            row = self._heading_row(reg, entry_id, title, granted)
            return row if data is None else data + b"\n" + row, entry_id, row
        header = rowform.table_header(data, form) if data is not None else None
        if header is None:
            raise fail("E-MINT-NO-TABLE", reg.path, f"the registry's file holds no row table{owned}",
                       f"a table whose header holds the column {form.column}", "no such table",
                       f"write the table's header row and delimiter row in {file_in_next(reg.path)}")
        names, line = header
        key = entry_id if form.key == rowform.ID_KEY else rowform.row_text_key(title, reg.slugs)
        row = rowform.table_row_bytes(form, names, entry_id, title, rowform.line_terminator(data, line))
        return rowform.insert_after_line(data, line, row), key, row

    def _provisional_outcome(self, reg: Registry, title: str) -> dict[str, Any] | TesseraError:
        try:
            return self._mint_provisional(reg, title)
        except TesseraError as exc:
            return exc

    def _check_title(self, reg: Registry, title: str) -> None:
        """Refuse a title before any number is allocated: its text, and its rendering by the file-name
        template with the narrowest number, its components' length and portability (a wider number's length is
        checked again once it is owned; its portability and collisions before, by `_locator_refusal`)."""
        problem = None
        if title == "":
            problem = "an empty title"
        elif len(title) > TITLE_MAX:
            problem = f"{len(title)} characters"
        elif "\n" in title or "\r" in title:
            problem = "a newline"
        elif title != title.strip():
            problem = "leading or trailing whitespace"
        elif not is_utf8(title):
            problem = f"{sent(title)}, which holds a byte that is no UTF-8"
        if problem:
            raise fail("E-MINT-TITLE", "title", "the title is not acceptable",
                       f"1 to {TITLE_MAX} characters in UTF-8, one line, no surrounding whitespace", problem,
                       "pass a one-line title in UTF-8")
        if reg.is_file:
            return
        narrowest = reg.entry_path(reg.counter_start, title)
        refusal = _oversized_error(narrowest, "") or _unportable_error(reg, narrowest)
        if refusal is not None:
            raise refusal

    def _mint_provisional(self, reg: Registry, title: str) -> dict[str, Any]:
        """A Provisional id, `<PREFIX>-draft-<clone6>-<k>`: a directory registry's draft is the file named after
        it, whatever the file-name template; a file registry's draft is a row carrying it where the id is written (a row
        heading, an id key cell). A text-keyed row states no id: the mint writes the row and appends its `draft` line,
        `draft<TAB><Provisional id><TAB><file>#<key>`, a drafted adoption (ADR-34.2.9), which sync adopts in its turn,
        recording the id in the Ledger's `map`. The tree is the draft's whole state; the clone records only its
        sequence of `k`."""
        text_keyed = reg.is_file and reg.rows.on == rowform.TABLE and reg.rows.key == rowform.TEXT_KEY
        if text_keyed:
            self._allow_moves()
        entry_id = f"{reg.prefix}-draft-{self.runtime.clone_id()[:6]}-{self.runtime.next_provisional()}"
        if text_keyed:
            key = self._write_file_row(reg, self._file_bytes(reg), "", title, "")
            member = f"{reg.path}{rowform.LOCATOR_MARK}{key}"
            self._append_moves([movesfile.named_draft_line(entry_id, member)])
            return {"id": entry_id, "number": None, "address": entry_id, "path": reg.path, "provisional": True,
                    "member": member}
        if reg.is_file:
            path = reg.path
            self._write_file_row(reg, self._file_bytes(reg), entry_id, title, "")
        else:
            directory = self.worktree / reg.path
            if clonefiles.exists(directory) and not clonefiles.is_folder(directory):
                raise fail("E-CONVERGE-PATH", reg.key, "the storage path cannot be a directory",
                           f"a directory at {reg.path}", "a file", "move that file away or change the storage path")
            converge.make_storage(self.worktree, reg.key, reg.path)
            path = reg.repo_path(f"{entry_id}.md")
            if not ownfiles.create(self.worktree, path, provisional_text(entry_id, title, reg)):
                raise fail("E-MINT-EXISTS", path, "the provisional entry file already exists",
                           "no file at the entry path", "an existing file", "move the existing file away")
        return {"id": entry_id, "number": None, "address": entry_id, "path": path, "provisional": True}

    def _unheld_moves(self, lines: list[str]) -> list[str]:
        """The lines of `lines` (each ending in LF) the working tree's moves file does not hold, once each, in order:
        what `_append_moves` would append (`migrate --plan` prints them, its apply writes them)."""
        held = set((ownfiles.held(self.worktree, movesfile.MOVES_FILE) or b"").split(b"\n"))
        return [line for line in dict.fromkeys(lines) if line.encode("utf-8").rstrip(b"\n") not in held]

    def _append_moves(self, lines: list[str]) -> list[str]:
        """Append `lines` to the working tree's moves file, creating it, and `.tessera/`, when absent; a line
        it holds already is not written twice. Every command that writes the moves file writes it here, so the one
        that creates it also writes `.tessera/.gitattributes` holding `moves merge=union` (ADR-6.2), unless a file is
        at that path already: an existing one is never rewritten, and git's own attribute precedence decides.
        Answers the paths it wrote beside the moves file, for a command that lists what it wrote: that attributes
        file when this call created it, else none."""
        data = ownfiles.held(self.worktree, movesfile.MOVES_FILE)
        after = movesfile.appended(data, lines)
        return self._write_moves(data, after) if after != data else []

    def _allow_moves(self) -> None:
        """Refuse an act that will write the moves file before it writes anything: for that file, and for the attributes
        file that is created with it."""
        if not ownfiles.is_file(self.worktree, movesfile.MOVES_FILE):
            ownfiles.allow(self.worktree, movesfile.ATTRIBUTES_FILE)

    def _write_moves(self, data: bytes | None, after: bytes) -> list[str]:
        """The moves file that held `data` left holding `after`, `.tessera/.gitattributes` created with it (`_append_moves`),
        both refused before either is written. Answers the attributes file when this call created it, else none."""
        self._allow_moves()
        ownfiles.write(self.worktree, movesfile.MOVES_FILE, after, data, mode=None)
        if data is None and ownfiles.create(self.worktree, movesfile.ATTRIBUTES_FILE, movesfile.ATTRIBUTES):
            return [movesfile.ATTRIBUTES_FILE]
        return []

    def _act_heads(self, state: DesiredState, refs: dict[str, str]) -> dict[str, ledger.LedgerHead | None]:
        """Each declared Registry's Ledger head among `refs`, and the Global registry's (`checking.names_head`): the
        heads a drafted act is applied over (ADR-34.2.9). A missing Ledger's is its initialisation's, as `check` reads it
        (ADR-8.2), None where convergence would refuse to write it."""
        heads = self._heads(state, refs)
        for key in [key for key, head in heads.items() if head is None]:
            try:
                heads[key] = self._simulated_initial(state, state.registries[key])
            except TesseraError:
                continue
        if state.names is not None:
            heads[state.names.key] = checking.names_head(self.git, state, refs)
        return heads

    def _as_drafted(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: Tree
                    ) -> dict[str, ledger.LedgerHead | None]:
        """`heads` with their `map` read as `tree`'s drafts read it (`mapped.with_drafts`), as `checking.project` does."""
        return mapped.with_drafts(self.git, self.index, state, heads, tree)

    def _as_granting(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: Tree
                     ) -> dict[str, ledger.LedgerHead | None]:
        """`_as_drafted` for an act that gives `tree`'s drafts their numbers, or its plan: each deleted Ledger head that alone
        tells whether a draft's number was another document's (`DraftState.lacking`) is brought by its id, its objects only.
        Refused `E-RESOLVE-SHALLOW` where the remote gives it no more: a number is released on proof alone."""
        judged = self._as_drafted(state, heads, tree)
        lacking = list(dict.fromkeys(commit for head in judged.values() if head is not None
                                     for draft in head.stated for commit in draft.lacking))
        if not lacking:
            return judged
        if not state.local_mode:
            for commit in lacking:
                self.git.run("fetch", "--quiet", "--no-tags", "--no-auto-maintenance", "--no-write-fetch-head", "--refmap=",
                             state.remote, commit)
            judged = self._as_drafted(state, heads, tree)
        for key, head in judged.items():
            for draft in head.stated if head is not None else ():
                if draft.lacking:
                    again = "tessr draft stop --plan" if movesfile.VALIDATING.get() or self._drafting() is not None else "tessr sync --plan"
                    raise fail("E-RESOLVE-SHALLOW", ledger.ledger_ref(key), f"{draft.draft} was given {draft.final}, a number "
                               "that a purge or a clear recorded, and only the ledger it deleted tells whether another "
                               f"document had {draft.final}; nothing is granted", f"the ledger head {draft.lacking[0]} in this "
                               "clone", "no such commit" + ("" if state.local_mode else f", and {state.remote} does not give it"),
                               f"validate this branch in a clone that holds {draft.lacking[0][:12]}: {again}")
        return judged

    def _worktree_overlay(self, state: DesiredState, refs: dict[str, str]) -> drafted.Overlay:
        """The working tree's drafted acts applied over the heads among `refs` (ADR-34.2.9): what a drafted act reads,
        since the tree's lines are made in it."""
        return checking.drafted_acts(self.git, self.index, state,
                                     WorktreeTree(self.git, "worktree", head_commit(self.git)), self._act_heads(state, refs))

    def _draft_acts(self, state: DesiredState, refs: dict[str, str], acts: list[tuple[str, str, str, str]]) -> list[str]:
        """Append to the working tree's Moves file the line of each of `acts`, `(kind, key, successor, reason)`, in
        order (ADR-34.2.9): each names the generation its Entry or name reads in the working tree, its lines and the
        lines before it applied over the heads among `refs`. No Ledger is written. The lines, as written."""
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        heads = self._act_heads(state, refs)
        reading = checking.act_reading(self.git, self.index, state, tree)
        held = tree.read(movesfile.MOVES_FILE)
        lines: list[str] = []
        for kind, key, successor, reason in acts:
            overlay = drafted.apply(heads, movesfile.parse(movesfile.appended(held, lines)).reading(state.as_declared),
                                    reading)
            if kind in drafted.ENTRY_KINDS:
                registry, number = reading.owner(key)
                at = drafted.generation(overlay.heads.get(registry.key), "entry", str(number))
            else:
                at = drafted.generation(overlay.heads.get(state.names.key), "name", key)
            lines.append(drafted.line_text(kind, key, at, successor, reason))
        self._append_moves(lines)
        return [line.rstrip("\n") for line in lines]

    def _awaiting_record(self, state: DesiredState, view: dict[str, str]) -> bool:
        """Whether `_record_landed` would write over `view`, the Ledger heads as this clone holds them: a line of a
        drafted act of the Default branch's Moves file that applies in a Registry no line of that tree contradicts, or
        a `relink` line whose Entry the Ledger still records elsewhere. Read in the clone alone, for a mint's probe
        (ADR-2.2, *When a mint pushes first*, condition 5)."""
        if state.coordinate is None:
            return False
        default = CommitTree(self.git, DEFAULT, state.coordinate)
        moves = movesfile.read(default, state.as_declared)
        if drafted.lines_of(moves):
            reading = checking.act_reading(self.git, self.index, state, default)
            overlay = drafted.apply(self._act_heads(state, view), moves, reading)
            refused = overlay.refused(reading.key_of)
            if any(key not in refused and overlay.recorded(key)[0]
                   for key in dict.fromkeys(registry for _, registry, _, _ in overlay.applied)):
                return True
        if moves.relink_lines:
            heads = self._heads(state, view)
            return any(self._moved_rows(state, registry, heads[key], default, (RELINKED,))[0]
                       for key, registry in state.registries.items())
        return False

    def _record_landed(self, state: DesiredState) -> Landed:
        """Record what the Default branch's tree drafts (ADR-34.2.9): every line of a drafted act of its Moves file
        that applies over the Ledgers as this clone holds them, in the order of the lines, in one Ledger commit per
        Registry, signed by your git identity where it changes the names record, the commits pushed in one push
        (`Allocator.write`, ADR-2.2, *One push for several ledgers*); none in a Registry where a line of that tree is
        contradicted, or two conflict (AC-456). Then every `relink` line of that tree, as `tessr sync` records it, in a
        step of its own. A recorded line is inert in every tree that still holds it. The convergence of every
        command that writes a Ledger, and `tessr sync`, run it, so a landed ending is recorded before any act made
        with `--now` reads the Ledger. The acts recorded, `{"registry", "line"}` each, the relinks recorded, as
        `_record_moved` lists them, and the findings of that tree's lines that kept a Registry's acts unrecorded, as
        `--plan` lists them (`_planned_acts`)."""
        if state.coordinate is None:
            return Landed([], [], [])
        allocator = self.allocator(state)
        default = CommitTree(self.git, DEFAULT, state.coordinate)
        moves = movesfile.read(default, state.as_declared)
        reading = checking.act_reading(self.git, self.index, state, default)
        recorded: list[dict[str, Any]] = []
        findings: list[dict[str, Any]] = []
        if drafted.lines_of(moves):
            view = allocator.local_view()
            overlay = drafted.apply(self._act_heads(state, view), moves, reading)
            refused = overlay.refused(reading.key_of) | {key for key in state.ledger_keys() if key not in view}
            findings = [error.to_json() for error in overlay.errors()]
            order = [key for key in dict.fromkeys(registry for _, registry, _, _ in overlay.applied) if key not in refused]

            def compute(head: ledger.LedgerHead, key: str) -> tuple[ledger.BuiltCommit | None, list[drafted.Drafted]]:
                heads = {**self._act_heads(state, allocator.local_view()), key: head}
                again = drafted.apply(heads, moves, reading)
                if key in again.refused(reading.key_of):
                    return None, []
                op, acts = again.recorded(key)
                if not op:
                    return None, []
                lines = [line for line, registry, _, _ in again.applied if registry == key]
                after = again.heads[key]
                message = (f"Record {quantity(len(lines), 'drafted act', 'drafted acts')} in {key}\n\n"
                           + "".join(line.text + "\n" for line in lines))
                author = self._signer() if after.names != head.names else ledger.IDENTITY
                built = allocator.child(head, head.counter, list(after.rows), op, message,
                                        superseded=after.superseded, names=after.names, author=author, acts=acts)
                return built, lines

            if order:
                done = allocator.write({key: partial(compute, key=key) for key in order}, allocator.local_view(),
                                       ids=lambda _, lines: [line.key for line in lines])
                recorded += [{"registry": key, "line": line.text} for key in order for line in done[key][0]]
        relinked: list[dict[str, Any]] = []
        if moves.relink_lines:
            relinked = [item for items in self._record_moved(allocator, default, state, (RELINKED,), "relink").values()
                        for item in items]
        return Landed(recorded, relinked, findings)

    def _delete_inert(self, state: DesiredState) -> list[dict[str, str]]:
        """Delete from the working tree's Moves file every line of a drafted act that is inert over the Ledgers as
        this clone now holds them (ADR-34.2.9): recorded, or the same act made by another clone; and every `draft` line
        of a drafted adoption or name whose Provisional id a Ledger's `map` grants. No other byte changes, and you commit the
        deletion. The lines deleted, `{"line"}` each, in file order."""
        data = ownfiles.held(self.worktree, movesfile.MOVES_FILE)
        if data is None:
            return []
        held = movesfile.parse(data).reading(state.as_declared)
        if not drafted.lines_of(held) and not held.named_drafts:
            return []
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        heads = self._as_drafted(state, self._act_heads(state, self.allocator(state).local_view()), tree)
        overlay = drafted.apply(heads, held, checking.act_reading(self.git, self.index, state, tree))
        inert = {line.line.number: line.text for line in overlay.inert}
        inert.update((line.number, movesfile.named_draft_line(provisional, member).rstrip("\n"))
                     for line, provisional, member in held.named_drafts
                     if any(drafts.given(head, provisional, member, state.as_declared) is not None for head in heads.values()))
        if not inert:
            return []
        self._rest_of_moves(data, movesfile.without(data, set(inert)))
        return [{"line": inert[number]} for number in sorted(inert)]

    @_judged_again
    def sync(self, plan_only: bool = False, digest: str | None = None, validate: bool = False,
             judge: Callable[[], None] | None = None) -> dict[str, Any]:
        """`tessr sync [--plan]` (ADR-2.2, RUL-153): grant the drafts and the `adopt` lines of
        the working tree their final ids, each registry whole or not at all (`_sync_drafts`), rewrite every stale
        Citation, then record the moves and removals of the default branch, and delete from the working tree's moves
        file every `relink` line the ledger then records (ADR-5.2), listed as `"deleted_lines"`. `--plan` is a read:
        the grants in grant order with the ids they would get at the ledger heads it fetched, every Citation and link
        it would rewrite, the stale rewrites, the moves and removals it would record, the `relink` lines it would
        delete, and the heads (ADR-26.2.7: sync prints each grant it makes). `sync` first fetches what `tessr system
        fetch` fetches (`_fetch_all`), located by the Coordinate alone (`coordinate_state`), answered as `fetch`, then
        reads the configuration from the default branch as just fetched, so a schema bump in flight is refused after
        the fetch, never before it (RUL-208, point 4); `--plan` reads the same refs of the remote and moves none
        (`_read_remote`, ADR-26.2.24.3), answered as `fetch` marked `"read"`, and computes against them; in local mode
        there is nothing to fetch, and `fetch` is None. The foreign scopes are fetched after the act, beside the serial
        queue (`fetch_scopes`).

        **The apply of a draft** (ADR-34.2.9): sync records what the Default branch's tree drafts, in the order of its
        lines, one Ledger commit per Registry (`_record_landed`), lists each act as `"acts"` and each name it binds as
        `"bound"`, in the plan too (`_planned_names`), and deletes from the
        working tree's Moves file every line of a drafted act then inert (`_delete_inert`), listed in
        `"deleted_lines"` as `{"line"}`. `--plan` lists those acts, the findings that keep a Registry's acts from being
        recorded (`"refused"`), and ends with a digest of the plan and of every Ledger head it read; `digest`, `sync
        --digest`, applies only the plan of that digest, refused `E-SYNC-MOVED` before any fetch, ref or file moves
        otherwise.

        **In a drafting tree** (`_drafting`, ADR-34.2.9, RUL-186) sync writes nothing: `tessr sync` and `--plan`
        answer the validation's plan (`_validation_plan`), and `--digest` is refused `E-DRAFT-SHARED`. `validate`,
        `tessr draft stop`'s apply under `movesfile.VALIDATING`, binds the successor of each drafted rename before any
        grant (`_bind_drafted_successors`), and once every step has written, deletes the line `drafting`
        (`_stop_drafting`), its `next` committing it under `VALIDATE_COMMIT`. `judge`, the validation's findings
        (`_validation_findings`), runs before anything moves, against the refs the act reads from the remote, never the
        clone's older ones (`_read_remote`, `gitio.overlaid`): a validation never grants against a Default branch, or
        a Ledger, its tree was not judged against. The missing ledgers it would write in are started first, on the
        validation's word (`VALIDATION_WORD`), or refused before the tree is judged (`_sync_starts`), as is a grant below
        a number that landed; every other one waits."""
        word = VALIDATION_WORD.get()
        drafting = self._drafting()
        if drafting is not None:
            if digest is not None:
                raise movesfile.shared_refusal("--digest", drafting, movesfile.REVIEW_NEXT)
            return self._validation_plan(drafting, "tessr sync")
        MARK_AGAIN.set(STOP_AGAIN if movesfile.VALIDATING.get() else SYNC_AGAIN)
        located = coordinate_state(self.git)
        if plan_only or digest is not None:
            found, read, gone = self._sync_read(located, "tessr sync --plan", word)
            with gitio.overlaid(read):
                state = self.desired()
                starts = self._sync_starts(state, word)
                if judge is not None:
                    judge()
                floors = self._refuse_sync_floors(state)
                fetch = None if found is None else {**found.answer(state.ledger_keys()),
                                                    **self._repaired_lines(located, plan=True)}
                planned = {**self._sync_plan(state, fetch is not None, starts, word), "fetch": fetch,
                           "configuration": self._configuration(state), **ledger.floor_notices(floors),
                           **({"put_back": _put_back_json(gone)} if gone else {}), **self._passed_over(state)}
            if plan_only:
                return planned
            if digest != planned["digest"]:
                command, again = (STOP, STOP_PLAN) if validate else ("tessr sync", "tessr sync --plan")
                raise fail("E-SYNC-MOVED", command, "the plan changed since its digest was printed: a Ledger, the "
                           "Default branch or this tree moved; nothing is written", f"the plan of digest {digest}",
                           f"the plan of digest {planned['digest']}",
                           f"read the plan again, then apply it by its digest: {again}")
        elif judge is not None:
            with gitio.overlaid(self._sync_read(located, STOP, word)[1]):
                self._sync_starts(self.desired(), word)
                judge()
        denied.before_ledger(self.git, located.local_mode)
        found, returned = None, ()
        if located.local_mode:
            allocator = self.allocator(located)
            returned = allocator.gone(allocator.fetched_refs(), word.returned)
            if returned:
                allocator.put_back(returned, allocator.fetch)
        else:
            found = self._fetch_all(located, "tessr sync", repair=True, word=word)
            returned = found.returned
        state = self.desired()
        floors = self._refuse_sync_floors(state)
        read = self._scope_read(state)
        fetch = None if found is None else found.answer(state.ledger_keys())
        reach = {"fetch": fetch, "configuration": self._configuration(state), **ledger.floor_notices(floors),
                 **({"put_back": _put_back_json(returned)} if returned else {})}
        made, fetched = self._converge(state, apply=True, fetched=fetch is not None, record=False,
                                       starting=self._sync_starts(state, word), word=word)
        landed = self._record_landed(state)
        refs = self.allocator(state).local_view() if landed.wrote else fetched
        # note: judged before any number is granted, so what it is refused for refuses the sync whole (ADR-6.2).
        tree, heads, layout = self._act_layout(state, refs, None if made else read)
        relinks, landing = self._branch_lines(
            state, heads if refs is fetched else self._granting_heads(state, fetched, tree), tree, layout)
        if relinks or landing:
            self._allow_moves()
        if state.names is not None and self._planned_names(state, self.allocator(state).local_view()):
            # What a name or a grant after it is refused for is found before the first of them is pushed.
            self._signer()
            self._refuse_places(state, layout.allocator, tree, layout, heads)
        successors = self._bind_drafted_successors(state) if validate else []
        with self._after_grants("the successors of this sync" if successors else ""):
            if successors:
                refs = self.allocator(state).local_view()
                tree, heads, layout = self._act_layout(state, refs)
            if any(layout.grants.values()):
                # note: a grant rewrites the untracked files too, so one that no reader can read is refused before it
                untracked_citations(self.git, state.prefixes(), state.relaxed(), state.citation_excluded, (), state.scope)
            mappings, known, written = self._sync_drafts(state, refs, tree, heads, layout)
        with self._after_grants("the numbers of this sync" if mappings or successors else ""):
            bound = successors + self._sync_drafted_names(state)
        with self._after_grants("the numbers of this sync" if mappings or bound else ""):
            stale, follows = self._stale_apply()
            written |= set(self._placed(item["path"] for item in stale))
            if relinks:
                written |= {movesfile.MOVES_FILE, *self._append_moves([movesfile.relink_line(item["id"], item["path"])
                                                                       for item in relinks])}
            if landing:
                written |= {movesfile.MOVES_FILE, *self._append_moves([item["line"] + "\n" for item in landing])}
            moves, removed = self._record_moves(state), self._record_removals(state)
            deleted = self._delete_recorded_relinks(state) + self._delete_inert(state)
            if deleted:
                written.add(movesfile.MOVES_FILE)
            stopped = self._stop_drafting() if validate else None
            if stopped is not None:
                written.add(movesfile.MOVES_FILE)
        endings = self._endings(state, self._heads(state, self.allocator(state).local_view()), set()) if validate else []
        return {"mappings": mappings, **({"known": known} if known else {}), "stale": stale, "relinks": relinks, "landing": landing,
                "moves": landed.relinks + moves,
                "removed": removed, **self._waiting_moves(state, self._view(state)),
                "acts": landed.acts, "refused": landed.refused, "bound": bound,
                "deleted_lines": deleted, **({"stopped": stopped} if stopped is not None else {}),
                **({"endings": endings} if endings else {}),
                "next": self._synced_next(state, written, follows, VALIDATE_COMMIT if validate else SYNC_COMMIT,
                                          _endings_then(len(endings), state.draft_all, state.remote),
                                          VALIDATE_WHY if validate and not state.draft_all else "",
                                          self._heads(state, fetched)),
                **reach, **self._passed_over(state)}

    def _scope_read(self, state: DesiredState) -> WorktreeTree:
        """Every file of the working tree's Citation scope read, before a command that rewrites it moves a ref or a file:
        one that a reader fails on refuses it here (`leftout.Unread`), since the command would leave a dead id in it
        (ADR-40.2.5). Each scan is the record that the command reads again. The tree so read, for a command that
        has written nothing in it since."""
        tree = WorktreeTree(self.git, WORKTREE, head_commit(self.git))
        citation_table(self.git, tree, state, self.index, {}, list(state.former_prefixes()))
        return tree

    def _sync_read(self, located: DesiredState, again: str, word: converge.Word
                   ) -> tuple[FetchRead | None, dict[str, str | None], tuple[Absent, ...]]:
        """What a sync judges and plans against, before it writes: the remote as `_read_remote` reads it, None in Local
        mode; the refs to read in place of the clone's; and the ledgers that `word` puts back, among those refs."""
        if not located.local_mode:
            found, read = self._read_remote(located, again, word)
            return found, read, found.returned
        allocator = self.allocator(located)
        gone = allocator.gone(allocator.fetched_refs(), word.returned)
        return None, {allocator.view_ref(item.registry): item.head for item in gone}, gone

    def _sync_starts(self, state: DesiredState, word: converge.Word) -> frozenset[str]:
        """The missing ledgers a sync of the working tree writes in (ADR-2.2), read in the view it fetched: those of a
        Registry whose drafts or `adopt` lines it would grant (`_grants`), and the Global registry's where it would bind
        a drafted name (`_drafted_names`); refused here for want of a word, before the tree is judged and before anything
        is written. So is a grant below a number that landed (`Allocator.landed_refusal`): the tree holds that number too,
        unregistered, and a judgement would name it alone. So is a storage reached through a link, of any Registry: a draft
        in it is one that no listing of the tree shows (`converge.allow_storage`); and so is a link on the way to a
        document, before anybody is asked to start a Ledger for it."""
        for key, registry in state.registries.items():
            converge.allow_storage(self.git, state, key, registry.path, registry.is_file)
        for path in state.names.files if state.names is not None else ():
            converge.allow_storage(self.git, state, state.names.key, path, True)
        allocator = self.allocator(state)
        view = allocator.local_view()
        waiting = allocator.local_ledgers() if not state.local_mode else {}
        missing = frozenset(key for key in state.ledger_keys() if key not in view and key not in waiting)
        above = []
        for key, head in self._heads(state, view).items():
            with leftout.passing():  # a grant in the Registry whose file is not read refuses, no other
                if head is not None and allocator.next_landed(key, head) is not None:
                    above.append(key)
        if not missing and not above:
            return missing
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        heads = self._projected(state, view)
        judgements = self._judge(state, heads, tree)
        grants = self._grants(state, tree, judgements)[0]
        self._name_candidates(state, tree, judgements, grants)
        for key in above:
            items = grants.get(key, [])
            numbered = _numbered(allocator, state.registries[key], items, heads[key])
            refused = allocator.landed_refusal(key, heads[key], Given(
                {number: grant.candidate.locator if grant.candidate is not None else ""
                 for grant, (_, number, fresh) in zip(items, numbered) if fresh},
                _claimed(items), passed=_passed(allocator, state.registries[key], items, numbered, heads[key])))
            if refused is not None:
                raise refused
        written = set(grants)
        if state.names is not None and state.names.key in missing and self._drafted_names(state, view):
            written.add(state.names.key)
        starts = missing & written
        if starts:
            try:
                self._act_layout(state, view)
            except TesseraError as refused:  # any other cause is told once the ledgers stand
                if isinstance(refused, ownfiles.LeadsOut) or refused.diagnostics[0].code == "E-CONVERGE-PATH":
                    raise
            self._converge(state, apply=False, fetched=True, starting=starts, word=word)
        return starts

    def _validation_plan(self, drafting: movesfile.Drafting, location: str) -> dict[str, Any]:
        """The validation's plan in a tree that drafts by its line (`drafting`, ADR-34.2.9): `tessr sync --plan`'s,
        computed as the validation would apply it, marked `drafting` with the working tree's line, which it deletes,
        None where `HEAD`'s alone holds one (ADR-34.2.11.3), its `next` the validation by its digest, named for its
        owner. Refused `E-DRAFT-FINDINGS` at `location`, the command typed, where the tree holds a finding a commit
        refuses (`_validation_findings`), judged against the refs the plan reads from the remote, so that a Default
        branch or a Ledger that moved since the clone's last fetch is judged as the validation will grant against it. `tessr
        draft stop --plan` carries the question the validation asks as `asks` (`_would_ask`). It writes nothing."""
        def plan(word: converge.Word) -> dict[str, Any]:
            with _validating_on(word):
                return self.sync(plan_only=True, judge=lambda: self._validation_findings(location))

        token = movesfile.VALIDATING.set(True)
        try:
            planned, asks = _would_ask(plan) if location == STOP else (plan(NO_WORD), {})
        finally:
            movesfile.VALIDATING.reset(token)
        return {**planned, **asks, "drafting": {"line": drafting.here, "policy": drafting.policy is not None,
                                        "branch": self.desired().default_branch},
                "next": wire.VALIDATION_NEXT.format(planned["digest"])}

    def _validation_findings(self, location: str) -> None:
        """Refuse `E-DRAFT-FINDINGS` at `location` where the working tree holds a finding a commit refuses
        (ADR-34.2.11.1): judged as the commit hook judges a staged tree, every finding `tessr check` reports there, the
        unfinished ones included, less what the validation itself clears: the drafts it grants, read as a drafting
        branch reads them wherever the tree stands (`checking.run`'s `validating`), what the run of a stopped one
        finishes (`_finals_left`, `_as_finished`), and the line `drafting` it deletes.
        A validation grants nothing to a tree its own commit would be refused in. Its caller read the remote just
        before, which shows that the ledgers were fetched (`Reach.observed`); nothing is read from it here and nothing is
        written. Judged once per coordinate within the request (`_judged_once`): the apply of a validation
        reuses its plan's judgement while nothing the judgement reads moved."""
        tree = open_tree(self.git, WORKTREE, "")
        reach = checking.Reach(self.git, self.index, WORKTREE, self._cache, self._ledgers_read, opened=tree,
                               observed=True)

        def judged(reach: checking.Reach) -> list[Diagnostic]:
            found = checking.run(self.git, self.index, WORKTREE, False, self._cache, self._ledgers_read,
                                 overlay=reach.overlay, reach=reach, refreshed=True, validating=True)
            return [error for error in [*found.errors, *found.unfinished] if error.code != "E-MOVES-DRAFTING"]

        state = reach.configured[1]
        heads = self._as_drafted(state, reach.ledgers.heads, reach.configured[0]) if state is not None else {}
        finals = self._finals_left(state, reach.configured[0], heads) if state is not None else {}

        def findings() -> list[Diagnostic]:
            left = judged(reach)
            after = self._as_finished(state, reach.configured[0], heads, {error.path for error in left}, finals) if left and state is not None else {}
            if after:
                left = judged(checking.Reach(self.git, self.index, WORKTREE, self._cache, self._ledgers_read,
                                             after, observed=True))
            return [error for error in left if error.path not in finals.values()]

        left = findings() if state is None else self._judged_once("validation", self.git, tree, state, (),
                                                                   findings)
        if left:
            counted = quantity(len(left), "finding", "findings")
            raise fail("E-DRAFT-FINDINGS", location, f"this tree holds {counted} a commit refuses, and a validation "
                       "grants nothing to a tree its own commit would be refused in", "a tree tessr check passes",
                       counted, "tessr check")

    def _finals_left(self, state: DesiredState, tree: Tree, heads: dict[str, ledger.LedgerHead | None]) -> dict[str, str]:
        """The final file a stopped run left beside each draft file it had not deleted (`_left_by_a_stop`, ADR-2.2), by the
        draft's path; any other file at a final path the `map` of `heads` gives is refused `E-SYNC-CONFLICT`."""
        # What the judgement after it lists, listed in the same one git process.
        tree.list_under([checking.TESSERA_DIR, *(registry.path for registry in state.registries.values())])
        found = {}
        for draft in drafts.stated(state, tree, self.index.rows):
            head = heads.get(draft.registry.key)
            final = drafts.given(head, draft.entry_id, draft.member, state.as_declared)
            if draft.row is None and draft.member is None and final is not None:
                path, number = self._final_path(draft, final, head), parse_address(final).number
                grant = _Grant(draft.registry, movesfile.DRAFT, draft.entry_id, draft,
                               path=_recorded_path(draft.registry, head, number))
                self._final_path_refusal(state, tree, grant, path, final, number, fresh=False)
                if clonefiles.exists(self.worktree / path):
                    found[draft.path] = path
        return found

    def _final_path(self, draft: drafts.Draft, final: str, head: ledger.LedgerHead) -> str:
        """The final path of the draft file `draft`, which the `map` of `head` gives `final`: `_Layout.final_path`'s."""
        number, title = parse_address(final).number, _draft_source(self.worktree, draft)[1]
        return _recorded_path(draft.registry, head, number) or draft.registry.entry_path(number, title)

    def _as_finished(self, state: DesiredState, tree: Tree, heads: dict[str, ledger.LedgerHead | None],
                     paths: set[str | None], finals: dict[str, str]) -> dict[str, bytes]:
        """Each file of `paths` that the validation judges as its run will leave it (ADR-2.2), and its bytes so: each
        Provisional id a `map` of `heads` gives one final id, and that the tree states no draft of, rewritten to it, and in
        a draft file of `finals` each link to a file named after one; the Moves file without its `draft` lines of one;
        and a final id or a final file the run has yet to write, as `tessr fix` names one between two runs, read as its
        draft."""
        from ..migrations import move as moving

        drafted = drafts.stated(state, tree, self.index.rows)
        stated = {draft.entry_id for draft in drafted}
        waiting: dict[bytes, bytes] = {}
        unmoved: list[moving.Move] = []
        for draft in drafted:
            final = drafts.given(heads.get(draft.registry.key), draft.entry_id, draft.member, state.as_declared)
            if final is None or draft.member is not None or self._worktree_bytes(finals.get(draft.path, "")):
                continue
            waiting[final.encode("ascii")] = draft.written.encode("ascii")
            if draft.row is None:
                unmoved.append(moving.Move(self._final_path(draft, final, heads[draft.registry.key]), draft.path))
        drafts_of = moving.Relocated(unmoved, [move.source for move in unmoved])
        ids = re.compile(rb"(?<![A-Za-z0-9_-])(?:" + b"|".join(waiting) + rb")(?![A-Za-z0-9_-])") if waiting else None
        settled = self._settling(state, {key: head for key, head in heads.items() if head is not None}, stated)
        out = {}
        for path in sorted(path for path in paths if path is not None and not path.startswith(".tessera/")):
            data = self._worktree_bytes(path)
            if data is None:
                continue
            after = settled(path, data, path in finals)
            if ids is not None:
                after = rewrite(after, moving.edits(moving.link_rewrites(path, after, drafts_of, True), path))
                after = ids.sub(lambda found: waiting[found[0]], after)
            if after != data:
                out[path] = after
        if movesfile.MOVES_FILE in paths:
            data, given = ownfiles.held(self.worktree, movesfile.MOVES_FILE), drafts.granted_all(state, heads)
            out[movesfile.MOVES_FILE] = movesfile.without(data, {
                line for line, draft in movesfile.parse(data).reading(state.as_declared).drafts
                if draft in given and draft not in stated})
        return out

    def _rest_of_moves(self, before: bytes, left: bytes) -> None:
        """The working tree's Moves file, read as `before`, left holding `left`, or deleted when nothing is left."""
        if left:
            ownfiles.write(self.worktree, movesfile.MOVES_FILE, left, before, mode=None)
        else:
            ownfiles.remove(self.worktree, movesfile.MOVES_FILE)

    def _stop_drafting(self) -> dict[str, list[str]] | None:
        """The line `drafting` deleted from the working tree's Moves file and nothing else, the file deleted when no
        line is left (ADR-34.2.9): the paths written and deleted; None when the file holds no such line."""
        data = ownfiles.held(self.worktree, movesfile.MOVES_FILE)
        if data is None or movesfile.parse(data).drafting_at is None:
            return None
        after = movesfile.without_drafting(data)
        if not movesfile.parse(after).present and not after.strip():
            ownfiles.remove(self.worktree, movesfile.MOVES_FILE)
            return {"written": [], "deleted": [movesfile.MOVES_FILE]}
        ownfiles.write(self.worktree, movesfile.MOVES_FILE, after, data, mode=None)
        return {"written": [movesfile.MOVES_FILE], "deleted": []}

    def draft_stop(self, plan_only: bool = False, digest: str | None = None, asks: bool = False,
                   answered: frozenset[str] = frozenset(), returned: frozenset[str] = frozenset()) -> dict[str, Any]:
        """`tessr draft stop [--plan | --digest <digest>]` (ADR-34.2.9, RUL-186): the validation. It runs `tessr
        sync` in this tree, under `movesfile.VALIDATING`, the one request of a drafting tree that writes what others
        share, then deletes the line `drafting` last (`sync`'s `validate`): a refusal on the way leaves the line, and
        the same command run again resumes. `--plan` is the validation's plan (`_validation_plan`), and `--digest`
        applies that plan alone. With no line in the working tree or in `HEAD`'s, nothing is written, `"already"`.
        Where `HEAD`'s tree alone holds it, the validation applied and not committed yet (ADR-34.2.11.3), it grants what
        was drafted since, and with nothing to write answers `"validated"` and the `next` of that commit, writing
        nothing. Under `policy.draft = "all"` (ADR-34.2.11.4) it is the one writer of every tree, line or none, and with
        nothing to write answers `"validated"` with no `next`. The answer holds sync's under `"sync"`, `"committed"`,
        whether `HEAD`'s tree holds the line, so that the tree drafts until the validation's commit, and `"policy"`.
        `answered` and `returned`, the missing ledgers a person said to start, and those said to put back
        (`converge.Word`); where it needs a word for another, refused, with `asks` as `_asking` answers it.
        A Default branch whose configuration this build refuses, one that waits for a schema bump among them, is refused
        before anything answers that the tree drafts nothing: that configuration may hold the policy (ADR-8.2)."""
        drafting = movesfile.worktree_drafting(self.git, self._policy())
        if not drafting.on:
            try:
                self.desired()
            except DesiredRefused:
                raise
            except TesseraError:
                pass
            return {"written": [], "deleted": [], "drafting": False, "already": True}
        if plan_only:
            planned = self._validation_plan(drafting, STOP)
            noticed = {"floor_notices": planned.pop("floor_notices")} if "floor_notices" in planned else {}
            return {"sync": planned, "drafting": True, "already": False, **noticed}
        policy = drafting.policy is not None
        judge = partial(self._validation_findings, STOP)
        token = movesfile.VALIDATING.set(True)
        try:
            word = converge.Word(answered, returned=returned)
            with _asking(asks), _validating_on(word):
                planned = self.sync(plan_only=True, judge=judge) if drafting.here is None \
                    and digest is None else None
            if planned is not None and not _writes(planned):
                state = self.desired()
                return {"written": [], "deleted": [], "drafting": False, "already": False, "policy": policy,
                        "validated": True, "next": None if policy else self._synced_next(
                            state, set(self._changed_paths()), set(), VALIDATE_COMMIT, why=VALIDATE_WHY),
                        **({"floor_notices": planned["floor_notices"]} if "floor_notices" in planned else {})}
            with _asking(asks), _validating_on(word):
                synced = self.sync(digest=digest, validate=True, judge=judge)
        finally:
            movesfile.VALIDATING.reset(token)
        stopped = synced.pop("stopped", None) or {"written": [], "deleted": []}
        noticed = {"floor_notices": synced.pop("floor_notices")} if "floor_notices" in synced else {}
        return {"sync": synced, **stopped, "drafting": False, "already": False,
                "committed": drafting.head is not None, "policy": policy, "branch": self.desired().default_branch,
                **noticed}

    def _drafting_status(self, state: DesiredState, commit: str | None, branch: str | None) -> dict[str, Any]:
        """Whether the working tree drafts every act, as `tessr status` says it (ADR-34.2.11.7): `on`; `by`, `"policy"`
        where the Default branch's configuration sets `policy.draft = "all"`, `"line"` where the line `drafting` stands
        in the working tree's Moves file or in `HEAD`'s, else None; `branch`, the branch checked out, None with `HEAD`
        detached; `committed`, whether `HEAD`'s tree holds the line; `working_tree`, whether the working tree's does.
        `commit` and `branch` are `HEAD`'s, as `status` read them for its own tree."""
        drafting = movesfile.Drafting(movesfile.parse(ownfiles.held(self.worktree, movesfile.MOVES_FILE)).drafting_at,
                                      movesfile.head_line(self.git, commit) if commit is not None else None,
                                      state.default_branch if state.draft_all else None)
        by = "policy" if drafting.policy is not None else "line" if drafting.on else None
        return {"on": drafting.on, "by": by, "branch": branch, "committed": drafting.head is not None,
                "working_tree": drafting.here is not None}

    def _changed_paths(self) -> list[str]:
        """Every path git reports staged, changed or untracked in the working tree, its ignored files aside: what the
        commit of a validation already applied holds (ADR-34.2.11.3)."""
        listed = self.git.check("status", "--porcelain=v1", "-z", "--untracked-files=all").stdout.split(b"\0")
        paths, skip = [], False
        for record in listed:
            if skip or not record:
                skip = False
                continue
            skip = record[:1] in (b"R", b"C")
            paths.append(record[3:].decode("utf-8", "surrogateescape"))
        return paths

    def _synced_next(self, state: DesiredState, written: set[str], follows: set[str],
                     message: str = SYNC_COMMIT, then: str = "", why: str = "",
                     heads: Mapping[str, ledger.LedgerHead | None] | None = None) -> str | None:
        """The `next` of a sync that wrote files, as `tessr fix`'s names every file it wrote: the commit of each path of
        `written` git reports untracked, staged or changed, in path order, a draft file renamed by both its paths and
        the Moves file with `.tessera/.gitattributes` while git reports it untracked or changed, then the commit's
        landing (`_named_next`), `then` after the landing; None when git reports none of them, as for a sync that wrote
        nothing or deleted whole a file it never tracked. Where a rewrite follows a change of its reader's that no commit
        holds, one of `follows` (`Rewrite.follows`) but the Moves file, the commit hook takes the two only together, and
        that commit is the reader's: the `git add` alone, of what the index lacks, then words that name each such file
        (ADR-26.2.24.2). `why`, a clause after the commit saying why it is due, the validation's (`VALIDATE_WHY`). With
        `heads`, the Ledger heads the sync began at, the commit holds what an earlier run gave its number there and no
        commit holds yet too (`_left_uncommitted`): a stopped run named none of it."""
        theirs = sorted((follows - {movesfile.MOVES_FILE}) & landings.changes(self.git).changed,
                        key=lambda path: path.encode("utf-8", "surrogateescape")) if follows else []
        written = written | self._unstaged(follows)
        if written and heads is not None and any(head is not None and head.drafts for head in heads.values()):
            dirty = set(self._changed_paths())
            written = written | self._left_uncommitted(state, heads, dirty)
        else:
            dirty = self._dirty(sorted({*written, movesfile.ATTRIBUTES_FILE})) if written else set()
        if movesfile.MOVES_FILE in written:
            written = written | {movesfile.ATTRIBUTES_FILE}
        pending = sorted((path for path in written if path in dirty and not _TEMPORARY.search(path)),
                         key=lambda path: path.encode("utf-8", "surrogateescape"))
        if not pending:
            return None
        if theirs:
            lacking = self._unstaged(set(pending))
            return "; ".join(clause for clause in (
                landings.stage(path for path in pending if path in lacking),
                f"commit that with your change to {' and '.join(map(operand, theirs))}", why) if clause)
        return self._named_next(state, pending, message, landed=False, holding="it", then=then, why=why)

    def _left_uncommitted(self, state: DesiredState, heads: Mapping[str, ledger.LedgerHead | None],
                          changed: set[str]) -> set[str]:
        """The files among `changed`, those git reports changed, that a run wrote or deleted for the drafts the `map` of
        `heads` holds and `HEAD` does not hold yet (ADR-2.2): each one's final file or its row's file, its draft file, the
        Moves file, and each file that cites one or links to its file, or whose Citation of a draft was rewritten."""
        from ..migrations import move as moving

        commit = head_commit(self.git)
        if commit is None:
            return set()
        paths = sorted(changed)
        now: dict[str, bytes | None] = {}
        before = CommitTree(self.git, "commit", commit).read_many(paths)
        out: set[str] = set()
        finals: dict[str, str] = {}
        waiting: set[bytes] = set()
        for key, registry in state.registries.items():
            head = heads.get(key)
            given = [(state.as_declared(name), state.as_declared(final)) for name, final in head.giving] \
                if head is not None else []
            finals.update(drafts.granted(registry, head))
            rows = {registry.entry_id(row.number): row.locator for row in head.rows} if given else {}
            for name, final in given:
                path = registry.path if registry.is_file else self._recorded(registry, rows.get(final, ""))
                if path not in before:
                    continue
                if path not in now:
                    now[path] = self._worktree_bytes(path)
                held, token = before[path], final.encode("ascii")
                if now[path] is None or held is not None and (not registry.is_file or token in _tokens(held)) \
                        or registry.is_file and token not in _tokens(now[path]):
                    continue
                waiting.add(token)
                out |= {path, movesfile.MOVES_FILE, *(registry.repo_path(f"{prefix}{name[name.index('-draft-'):]}.md")
                                                      for prefix in registry.prefixes if not registry.is_file)}
        placed = moving.Relocated([moving.Move(path, f"{path}~") for path in out & now.keys()], sorted(out))
        for path in paths:
            held = before[path] or b""
            if path in out or not (held or waiting) or path.startswith(".tessera/") or state.in_history(path) \
                    or state.citation_excluded(path):
                continue
            data = self._worktree_bytes(path)
            if data is None:
                continue
            rewritten = _tokens(drafts.settled(held, finals, state.as_declared)) - _tokens(held)
            if _tokens(data) & (waiting | rewritten) or path.endswith(".md") and moving.link_rewrites(path, data, placed,
                                                                                                      True):
                out.add(path)
        return out & changed

    def _drafted_names(self, state: DesiredState, refs: dict[str, str]) -> dict[str, tuple[str, str]]:
        """The drafted names sync binds against the Global registry's Ledger among `refs` (ADR-34.2.9): each `draft`
        line of a declaring row to which the Ledger's `map` gives no number (`drafts.given`) and none of whose names the
        Ledger binds, by the operand `tessr adopt` takes for it, `<file>#<name>`: its locator and its Provisional id."""
        if state.names is None:
            return {}
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        listed = movesfile.read(tree, state.as_declared).named_drafts
        if not listed:
            return {}
        key = state.names.key
        head = self._as_drafted(state, {key: checking.names_head(self.git, state, refs)}, tree)[key]
        judged = naming_rows.judge_names(self.git, state, head, tree, self.index)
        rows = {f"{row.path}#{naming_rows.name_key(row.names[0].name, state.slugs)}": row for row in judged.rows
                if row.registry is None}
        bound = {name.name for name in head.names}
        return {f"{rows[member].path}#{rows[member].names[0].name}": (member, provisional)
                for _, provisional, member in listed
                if drafts.given(head, provisional, member, state.as_declared) is None and member in rows
                and state.names.declares_in(member.partition("#")[0])
                and bound.isdisjoint(declared.name for declared in rows[member].names)}

    def _planned_names(self, state: DesiredState, refs: dict[str, str]) -> list[dict[str, Any]]:
        """The names sync would bind against the Ledgers among `refs`, in the order it binds them (ADR-34.2.9): under a
        validation the successor of each drafted rename (`_drafted_successors`), then each drafted name
        (`_drafted_names`) with the number it would get, every refusal of its binding raised. Each `{"path", "row",
        "id", "number", "names": [{"name"}]}`, a successor's path and row those of its line of the Moves file."""
        out = self._drafted_successors(state, refs) if movesfile.VALIDATING.get() else []
        succeeding = {name["name"] for item in out for name in item["names"]}
        drafted = self._drafted_names(state, refs)
        if not drafted:
            return out
        head = checking.names_head(self.git, state, refs) if state.names.key in refs else self._planned_creation(
            state, WorktreeTree(self.git, "worktree", head_commit(self.git)), state).head()
        allocator, granted = self.allocator(state), []
        numbers = allocator.numbers(state.names, head)
        for item in self.adopt_names(list(drafted), True)["names"]:
            names = [{"name": name["name"]} for name in item["names"]]
            if "at" in item or any(name["name"] in succeeding for name in names):
                continue
            number = item["number"]
            if number is None:
                granted.append(number := next(numbers))
            out.append({"path": item["path"], "row": item["row"], "id": state.names.entry_id(number), "number": number,
                        "names": names})
        if granted:
            self._step_over(state.names, allocator.runs(state.names, head, allocator.passed(state.names, head, granted)))
        return out

    def _sync_drafted_names(self, state: DesiredState) -> list[dict[str, Any]]:
        """The drafted names sync binds once the drafts and the drafted adoptions are granted (`_sync_drafts`,
        ADR-34.2.9), each bound as `tessr adopt <file>#<name>` binds it, its grant recorded in the `map`. The rows
        bound, as `adopt` answers them."""
        drafted = self._drafted_names(state, self.allocator(state).local_view()) if state.names is not None else {}
        return self.adopt_names(list(drafted), False, {locator: provisional for locator, provisional
                                                       in drafted.values()})["names"] if drafted else []

    def _branch_lines(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: WorktreeTree,
                      layout: _Layout) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
        """The `relink` lines (`_branch_relinks`) and the landing's lines (`_branch_landing`) a sync writes on a branch
        other than the default, for its plan and its apply alike, computed before it writes anything (ADR-6.2). The
        `relink` lines are judged on `tree` as `layout`'s rewrites of Citations and links leave it; the landing's on
        `tree` with the stale Citations rewritten and the `relink` lines in the moves file, each draft named by its
        Provisional id, since another clone may take its number before the push: a line that names one is read through
        the Ledger's `map`. A citing line that rewriting introduces again needs none: the `section` line of a stale
        Citation it rewrites is judged on `tree` as it stands, its title written as the sync leaves it, and left
        out where it gives a line of the moves file another target, since the branch then lands without it. Any other
        landing's line that does so is refused `E-MOVES-CONFLICT`."""
        if checking.checked_out_branch(self.git, state) is None:
            return [], []
        edits = _citation_edits(layout.stale)
        followed = {path: rewrite(tree.shown(path), changes) for path, changes in edits.items()}
        cited = {(citation.path, citation.line, citation.start) for citation, _ in layout.edits.citations}
        cited |= {(link.path, link.destination_line, link.start) for link in layout.edits.links}
        for path, changes in layout.edits.edits.items():
            # note: a draft's own id stays, so that a `section` line leading to the draft still finds it.
            kept = [change for change in changes if (path, change[0], change[1]) in cited]
            if kept:
                edits.setdefault(path, []).extend(kept)
        rewritten = {path: rewrite(tree.shown(path), changes) for path, changes in edits.items()}
        relinks = self._branch_relinks(state, heads, WorktreeTree(self.git, "worktree", tree.commit, rewritten))
        held = tree.shown(movesfile.MOVES_FILE)
        moves = {movesfile.MOVES_FILE: movesfile.appended(held, [movesfile.relink_line(item["id"], item["path"])
                                                                 for item in relinks])} if relinks else {}
        created = movesfile.MOVES_FILE if relinks and held is None else None

        def judged(overlay: dict[str, bytes]) -> list[dict[str, str]]:
            return self._branch_landing(state, heads, WorktreeTree(self.git, "worktree", tree.commit,
                                                                   {**overlay, **moves}, created))

        again = {f"{path}:{line}" for path, line, _ in cited}
        landing = [item for item in judged(followed) if item["location"] not in again]
        granted = cache(lambda: drafts.granted_all(state, heads))
        lines = movesfile.read(tree, state.as_declared).through(granted)
        if layout.stale:
            moved = {citation.address: new for citation, new in layout.stale}
            rewriting = {(citation.address, f"{citation.path}:{citation.line}") for citation, _ in layout.stale}
            left = [{**item, "line": _section_left(item["line"], moved)} for item in judged({})
                    if item["kind"] == movesfile.SECTION]
            landing += [item for item in left if (item["address"], item["location"]) not in rewriting
                        or self._clash(lines, item["line"], granted) is None]
            landing = sorted({tuple(item.values()): item for item in landing}.values(),
                             key=lambda item: (item["address"].encode("utf-8"), item["location"].encode("utf-8")))
        self._refuse_clash(lines, [item["line"] + "\n" for item in landing], granted, "sync")
        return relinks, landing

    @staticmethod
    def _clash(held: movesfile.Moves, line: str, granted: Callable[[], dict[str, str]]
               ) -> tuple[movesfile.Line, movesfile.SectionMove | movesfile.Confirmation] | None:
        """The first line of the moves file `held` that the `section` or `confirm` line `line` gives another target
        (`movesfile.clashes`), and what `line` states; None when there is none. Both are read through the Ledgers' `map`
        (`granted`, `movesfile.Moves.through`), `held` by its caller."""
        for _, record in movesfile.parse(line.encode("utf-8")).through(granted).keyed_lines():
            for other, move in held.keyed_lines():
                if movesfile.clashes(record, move):
                    return other, record
        return None

    def _refuse_clash(self, held: movesfile.Moves, lines: list[str], granted: Callable[[], dict[str, str]],
                      verb: str) -> None:
        """Refuse `E-MOVES-CONFLICT` the first of `lines`, the `section` and `confirm` lines `verb` would append to the
        moves file `held`, that gives a line of it another target (`_clash`)."""
        for line in lines:
            clash = self._clash(held, line, granted)
            if clash is not None:
                other, record = clash
                section = isinstance(record, movesfile.SectionMove)
                raise _moves_conflict(other.number, record.source if section else record.address,
                                      f'{record.target if section else record.address} titled {literal(record.target_title)}',
                                      verb)

    def _branch_relinks(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                        tree: WorktreeTree) -> list[dict[str, str]]:
        """The `relink` lines sync writes on a branch other than the default (ADR-5.2): one per entry the working
        tree `tree` follows by a proven move that a squash would not follow, to a file that is not the same entry as its
        file on the default branch or to a path that branch still holds (`check.unfollowed`), so the line lands with it;
        none on the default branch or a detached `HEAD`."""
        if checking.checked_out_branch(self.git, state) is None:
            return []
        judgements = self._judge(state, heads, tree)
        changes = checking.names_changed(self.git, self.index, state, judgements)
        return [{"id": item["id"], "path": item["path"]}
                for item in checking.unfollowed(self.git, state, judgements, changes)]

    def _branch_landing(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None], tree: Tree | None = None,
                        resolved: Callable[[identity.Verdict], bool] | None = None) -> list[dict[str, str]]:
        """The `confirm` and `section` lines a branch's landing needs (ADR-6.2, `check.landing_lines`), judged on the
        working tree, or on `tree`, against `heads`: none on the default branch or a detached `HEAD`. `resolved`: which
        of the branch's own verdicts count as resolved, by default those its walk resolves or follows."""
        if checking.checked_out_branch(self.git, state) is None:
            return []
        tree = tree if tree is not None else WorktreeTree(self.git, "worktree", head_commit(self.git))
        extra = {"resolved": resolved} if resolved is not None else {}
        return checking.landing_lines(self.git, state, tree, self._judge(state, heads, tree),
                                      lambda: self._citation_judge(state, heads), **extra)

    def _record_moves(self, state: DesiredState) -> list[dict[str, Any]]:
        """Write one `record-move` commit per registry for every move proven on the default branch at the
        coordinate, and one `relink` commit per registry for every entry a `relink` line of the default
        branch's moves file binds (ADR-5.2), so the ledger's locators describe the default branch; a line
        already recorded binds nothing, and nothing is written for it again. Each kind is one step, its commits in one
        push (`_record_moved`, ADR-2.2). The entries recorded, by registry, each registry's moves before its relinks."""
        allocator = self.allocator(state)
        tree = CommitTree(self.git, "default", state.coordinate)
        recorded = [self._record_moved(allocator, tree, state, states, verb) for states, verb in _RECORDED]
        return [item for key in state.registries for step in recorded for item in step.get(key, [])]

    def _moved_rows(self, state: DesiredState, registry: Registry, head: ledger.LedgerHead | None,
                    tree: CommitTree, states: tuple[str, ...]) -> tuple[list[ledger.Row], dict[int, str]]:
        """The rows of `registry` whose new locator `sync` records against `head`: every entry in one of `states` in
        `tree`, the default branch's commit (`adoption.moves_of`), save one that stands elsewhere than at its document
        where names changed hands, one whose file's text is recorded for another and not for it, and one that goes to the
        place of another active entry which is not recorded elsewhere in the same sync, and one that the working tree asks
        about (`_questioned_here`, ADR-5.2); and where each pointed before, by number."""
        if head is None:
            return [], {}
        judgement = judge(self.git, registry, head, tree, self.index)
        names = changed_names(self.git, self.index, judgement, state.coordinate, state.default_ref)
        movable = {row.number: row for row in adoption.moves_of(judgement, tree.files(registry.path),
                                                                 (FOLLOWED, OTHER_KIND, RELINKED))
                   if row.number not in names.misplaced and row.number not in names.questioned
                   and not judgement.holds_another(row.number)}
        held_by = {row.locator: row.number for row in head.rows if row.state == ledger.ACTIVE}
        while waits := [number for number, row in movable.items()
                        if (owner := held_by.get(row.locator, number)) != number and owner not in movable]:
            for number in waits:
                del movable[number]
        if movable:
            for number in self._questioned_here(state, registry, head):
                movable.pop(number, None)
        moved = [row for number, row in movable.items() if judgement.entries[number].state in states]
        held = head.by_number()
        return moved, {row.number: judgement.entries[row.number].followed_from
                       or self._recorded(registry, held[row.number].locator) for row in moved}

    def _questioned_here(self, state: DesiredState, registry: Registry, head: ledger.LedgerHead) -> frozenset[int]:
        """The entries of which `check` asks, in the working tree, which of two files is their document (ADR-5.2, *Two files
        for one Entry*): a place recorded before the answer, by the adoption that is that answer too, would contradict it."""
        judgement = judge(self.git, registry, head, WorktreeTree(self.git, "worktree", head_commit(self.git)), self.index)
        return frozenset(changed_names(self.git, self.index, judgement, state.coordinate, state.default_ref).questioned)

    def _waiting_moves(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None]) -> dict[str, list[str]]:
        """The field `waiting` of a sync's answer: the id of every entry whose file the default branch moved to a name
        that is no UTF-8, which no row can hold (ADR-4.2), so that its move waits for another name; no field when
        there is none."""
        tree = CommitTree(self.git, "default", state.coordinate)
        waiting = [entry.entry_id for key, registry in state.registries.items()
                   if heads[key] is not None and not all(map(is_utf8, tree.files(registry.path)))
                   for _, entry in sorted(judge(self.git, registry, heads[key], tree, self.index).entries.items())
                   if entry.state in (FOLLOWED, OTHER_KIND) and not is_utf8(entry.path or "")]
        return {"waiting": waiting} if waiting else {}

    def _record_moved(self, allocator: Allocator, tree: CommitTree, state: DesiredState, states: tuple[str, ...],
                      verb: str) -> dict[str, list[dict[str, Any]]]:
        """One ledger commit per registry recording the new locator of every entry in one of `states` in `tree`, its op
        `<verb> <n>…` (`record-move`) or one `relink <n>` line per entry, the commits written in one step on the heads
        the last read brought (`Allocator.write`, ADR-2.2, *One push for several ledgers*); the entries recorded, by
        registry."""
        view = allocator.local_view()
        computes = {}
        before: dict[str, dict[int, str]] = {}
        for key, registry in state.registries.items():
            judged = allocator.head(key, view)
            moved, before[key] = self._moved_rows(state, registry, judged, tree, states)
            if moved:
                computes[key] = partial(self._moved_commit, allocator, registry, verb, moved,
                                        {row.number: judged.row(row.number).locator for row in moved})
        if not computes:
            return {}
        done = allocator.write(computes, view, ids=lambda key, rows: [state.registries[key].entry_id(row.number)
                                                                       for row in rows])
        return {key: [{"id": state.registries[key].entry_id(row.number), "from": before[key][row.number],
                       "to": state.registries[key].repo_path(row.locator)} for row in done[key][0]]
                for key in state.registries if key in done}

    @staticmethod
    def _moved_commit(allocator: Allocator, registry: Registry, verb: str, moved: list[ledger.Row],
                      origin: dict[int, str], head: ledger.LedgerHead
                      ) -> tuple[ledger.BuiltCommit | None, list[ledger.Row]]:
        """The commit recording `moved`, rows of `registry` whose locator stood at `origin` (by number), on `head`
        (`_record_moved`): the rows still active there at that locator; none when none is."""
        held = head.by_number()
        still = [row for row in moved if (current := held.get(row.number)) is not None
                 and current.state == ledger.ACTIVE and current.locator == origin[row.number]]
        if not still:
            return None, []
        numbers = [str(row.number) for row in still]
        if verb == "relink":
            op = "".join(f"relink {number}\n" for number in numbers)
            message = (f"Relink {registry.entry_id(still[0].number)}\n" if len(still) == 1
                       else f"Relink {len(still)} in {registry.key}\n")
        else:
            op, message = f"{verb} {' '.join(numbers)}\n", f"Record moves in {registry.key}\n"
        return allocator.child(head, head.counter, ledger.with_rows(head, still), op, message), still

    def _removed_rows(self, registry: Registry, head: ledger.LedgerHead | None, tree: CommitTree) -> list[ledger.Row]:
        """The rows of a temporary `registry` whose removal `sync` records against `head`: every active row whose
        removal is on the first-parent history of `tree`, the default branch's commit, final whatever later commits
        hold (`entries.final_removals`)."""
        if head is None or not registry.is_temporary:
            return []
        active = tuple(row for row in head.rows if row.state == ledger.ACTIVE)
        gone = final_removals(self.git, registry, active, tree.commit, self.index, head.drafts)
        return [row for row in active if row.number in gone]

    def _record_removals(self, state: DesiredState) -> list[dict[str, Any]]:
        """Write one `remove` commit per temporary registry for every entry removed on the default branch at the
        coordinate, the commits in one step (`Allocator.write`, ADR-2.2): the row keeps its last locator and
        blob, in state `removed`, and is never granted again."""
        allocator = self.allocator(state)
        tree = CommitTree(self.git, "default", state.coordinate)
        view = allocator.local_view()
        computes = {}
        for key, registry in state.registries.items():
            gone = self._removed_rows(registry, allocator.head(key, view), tree)
            if gone:
                computes[key] = partial(self._removal_commit, allocator, registry, gone)
        if not computes:
            return []
        done = allocator.write(computes, view, ids=lambda key, rows: [state.registries[key].entry_id(row.number)
                                                                       for row in rows])
        return [self._removal_json(state, state.registries[key], row) for key in state.registries if key in done
                for row in done[key][0]]

    @staticmethod
    def _removal_commit(allocator: Allocator, registry: Registry, gone: list[ledger.Row], head: ledger.LedgerHead
                        ) -> tuple[ledger.BuiltCommit | None, list[ledger.Row]]:
        """The commit recording the removal of `gone`, rows of `registry`, on `head` (`_record_removals`): the rows
        still as they were there; none when none is."""
        held = head.by_number()
        still = [replace(row, state=ledger.REMOVED) for row in gone
                 if (current := held.get(row.number)) is not None and current == row]
        if not still:
            return None, []
        op = "remove " + " ".join(str(row.number) for row in still) + "\n"
        return allocator.child(head, head.counter, ledger.with_rows(head, still), op,
                               f"Record removals in {registry.key}\n"), still

    def _removal_json(self, state: DesiredState, registry: Registry, row: ledger.Row) -> dict[str, Any]:
        return {"id": registry.entry_id(row.number),
                "commit": removing_commit(self.git, registry, row, None, state.coordinate, self.index)}

    def _recorded_relinks(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                          moved: dict[str, str]) -> list[tuple[movesfile.Line, str, str]]:
        """Each `relink` line of the working tree's moves file, as its bytes are on disk, that names its entry's
        recorded locator once `sync` has recorded `moved` (an id's new locator, as a `relink` line names it) against
        `heads`: such a line is inert, and `sync` deletes it (ADR-5.2, ADR-6.2), once the default branch's commit holds
        a document at that place: until then the line says whose document stands there. Each old line too
        (`entries.old_lines`), which `sync` deletes whatever that commit holds."""
        data = ownfiles.held(self.worktree, movesfile.MOVES_FILE)
        if data is None:
            return []
        recorded = checking.recorded_locators(state, heads)
        held = movesfile.parse(data).reading(state.as_declared)
        old = old_lines(self.git, self.index, state.registries.values(), heads,
                        WorktreeTree(self.git, "worktree", head_commit(self.git))) if held.relink_lines else frozenset()
        return [(line, entry_id, path) for line, entry_id, path in held.relink_lines
                if line.number in old or moved.get(entry_id, recorded(entry_id)) == path and self._landed_at(state, path)]

    def _landed_at(self, state: DesiredState, member: str) -> bool:
        """Whether the default branch's commit holds a document at `member`, a place the ledger records."""
        registry = adoption.owning_registry(state, member.partition(rowform.LOCATOR_MARK)[0])
        return registry is not None and state.coordinate is not None \
            and holds(self.git, self.index, registry, state.coordinate, member)

    def _delete_recorded_relinks(self, state: DesiredState) -> list[dict[str, str]]:
        """Delete from the working tree's moves file every `relink` line the ledgers, as this sync left them, record
        (`_recorded_relinks`): the moves file keeps no line the ledger holds; the user commits the deletion. The lines
        deleted, `{"id", "path"}` each, in file order."""
        found = self._recorded_relinks(state, self._view(state), {})
        if not found:
            return []
        data = ownfiles.held(self.worktree, movesfile.MOVES_FILE)
        self._rest_of_moves(data, movesfile.without(data, {line.number for line, _, _ in found}))
        return [{"id": entry_id, "path": path} for _, entry_id, path in found]

    @staticmethod
    def _recorded(registry: Registry, locator: str) -> str:
        """Where a recorded locator pointed: under the storage, or as written when it is of the other storage kind
        (a file registry's ledger still naming a file, a directory registry's still naming a row)."""
        if registry.is_file != locator.startswith(rowform.LOCATOR_MARK):
            return locator
        return registry.repo_path(locator)

    def _act_layout(self, state: DesiredState, refs: dict[str, str], tree: WorktreeTree | None = None
                    ) -> tuple[WorktreeTree, dict[str, ledger.LedgerHead | None], _Layout]:
        """The working tree, `tree` where the command has read it and written nothing in it since, the heads among `refs` a
        sync writes on, and its layout there (`_sync_layout`)."""
        tree = tree or WorktreeTree(self.git, "worktree", head_commit(self.git))
        heads = self._granting_heads(state, refs, tree)
        return tree, heads, self._sync_layout(state, tree, heads)

    def _granting_heads(self, state: DesiredState, refs: dict[str, str], tree: WorktreeTree
                        ) -> dict[str, ledger.LedgerHead | None]:
        """The heads among `refs` a sync writes on, their `map` read as `tree`'s drafts read it (`_as_granting`)."""
        return self._as_granting(state, {**self._act_heads(state, refs), **self._projected(state, refs)}, tree)

    def _sync_layout(self, state: DesiredState, tree: WorktreeTree, heads: dict[str, ledger.LedgerHead | None]
                     ) -> _Layout:
        """What a sync of `tree` grants, against `heads` (each declared registry's, a projected initial head where it
        has no ledger, and the Global registry's, which judges the targets of the stale Citations it rewrites,
        `_stale_rewrites`): the grants of each registry in grant order (`_grants`), every refusal found before any grant
        raised (a draft file whose first line lost its id, `E-SYNC-CONFLICT`; a candidate an `adopt` line names that
        `adopt` would refuse; a file to rewrite whose git conversion changes more than its line endings,
        `E-REWRITE-FILTER`), and the ids, paths and rewrites they would get at those heads. The stale Citations are those
        the working tree's own configuration gives, a prefix it changes included, as sync rewrites them."""
        judgements = self._judge(state, heads, tree)
        grants, known, consumed = self._grants(state, tree, judgements)
        self._name_candidates(state, tree, judgements, grants)
        for items in grants.values():
            for grant in items:
                if grant.kind == movesfile.DRAFT and not grant.registry.is_file:
                    grant.source, grant.title = _draft_source(self.worktree, grant.draft)
                elif grant.kind == movesfile.DRAFT:
                    row = grant.draft.row
                    grant.source, grant.title = tree.read(grant.registry.path)[row.start:row.end], grant.draft.title or ""
        allocator = self.allocator(state)
        allocator.gives()
        floors = allocator.floors(allocator.listed())
        finals = {key: _numbered(allocator, state.registries[key], items, heads[key])
                  for key, items in grants.items()}
        passed = {key: _passed(allocator, state.registries[key], items, finals[key], heads[key]) for key, items in grants.items()}
        for key, numbers in passed.items():
            self._step_over(state.registries[key], allocator.runs(state.registries[key], heads[key], numbers))
        layout = _Layout(allocator, grants, known, consumed, finals, passed)
        for grant, _, path in layout.drafted():
            converge.allow_documents(self.git, grant.registry.key, [path])
        for key, items in grants.items():
            registry = state.registries[key]
            candidates = [grant.candidate for grant in items if grant.kind == movesfile.ADOPT]
            if candidates:
                adoption.AdoptionPlan(registry, candidates).assign(
                    heads[key], partial(allocator.numbers, registry, heads[key]),
                    floors[registry.prefix].counter if registry.prefix in floors else None,
                    _draft_taken(layout, items, finals[key]), _stating(allocator, registry, candidates, heads[key]),
                    **self._whose(allocator, registry, heads[key]))
        today = allocator.today()
        days = {grant.name: day for key, items in grants.items()
                for grant, (_, number, fresh) in zip(items, finals[key])
                if (day := today if fresh else dict(heads[key].granted).get(number)) is not None}
        edits = self._grant_edits(state, tree, layout.drafted(), days)
        granting = {(path, line, start) for path, changes in edits.edits.items() for line, start, _, _ in changes}
        judging = state
        if tree.read(REGISTRIES_FILE) not in (None, state.source):  # the rewrites are judged as `_stale_apply` judges
            _, judging, _ = self.judged(WORKTREE, opened=tree)
        stale = [(citation, new) for citation, new
                 in self._stale_rewrites(judging, heads if judging is state else self._judged_view(judging, tree), tree)[0]
                 if (citation.path, citation.line, citation.start) not in granting]
        paths = {*edits.edits, *edits.targets, *(citation.path for citation, _ in stale),
                 *(grant.registry.path for items in grants.values() for grant in items
                   if grant.kind == movesfile.DRAFT and grant.registry.is_file)}
        if any(grant.lines for items in grants.values() for grant in items) or consumed:
            paths.add(movesfile.MOVES_FILE)
        tree.rewritable(sorted(paths, key=lambda path: path.encode("utf-8", "surrogateescape")))
        for path, changes in [*edits.edits.items(), *_citation_edits(stale).items()]:
            # Computed here and thrown away: a rewrite that cannot be made fails before any number is granted.
            rewrite(clonefiles.judged(self.worktree / path), changes)
        paths.update(layout.final_path(grant, number) for key, items in grants.items()
                     for grant, (_, number, _) in zip(items, finals[key])
                     if grant.kind == movesfile.DRAFT and not grant.registry.is_file)
        self._may_write(sorted(paths))
        if is_root():
            refuse_misplaced(self._linked_documents(tree, {grant.name for grant, _, _ in layout.drafted()}))
        layout.edits, layout.stale = edits, stale
        return layout

    def _linked_documents(self, tree: WorktreeTree, granting: set[str]) -> list[Path]:
        """The links that stand in the place of a document which cites a draft of `granting`: the sync would rewrite the
        document, and lists no link. Root reads nothing outside the clone, so a link that leads there counts as one."""
        named = [name.encode("utf-8") for name in granting]

        def cites(link: Path) -> bool:
            document = Path(os.path.normpath(link.parent / clonefiles.target(link)))
            if not document.is_relative_to(self.worktree):
                return True
            data = clonefiles.held(document)
            return data is not None and any(name in data for name in named)

        return [link for link in map(self.worktree.joinpath, tree.links()) if cites(link)]

    @staticmethod
    def _name_candidates(state: DesiredState, tree: WorktreeTree, judgements: dict[str, Judgement],
                         grants: dict[str, list[_Grant]]) -> None:
        """Give each `adopt` line of `grants` the candidate it names; one that `adopt` would refuse is refused."""
        members = [grant.name for items in grants.values() for grant in items if grant.kind == movesfile.ADOPT]
        if members:
            plans, _ = adoption.plan_adoption(state, tree, judgements, members, {})
            found = {candidate.path: candidate for plan in plans.values() for candidate in plan.candidates}
            for items in grants.values():
                for grant in items:
                    if grant.kind == movesfile.ADOPT:
                        grant.candidate = found[grant.name]

    def _grants(self, state: DesiredState, tree: WorktreeTree, judgements: dict[str, Judgement]
                ) -> tuple[dict[str, list[_Grant]], list[dict[str, str]], dict[str, set[int]]]:
        """Each registry's grants in grant order, the registries in key order (UTF-8 bytes): first what the
        tree's moves file lists, in the order of its lines, a `draft` line naming a Provisional id the tree states and
        an `adopt` line naming an unregistered candidate; then the drafts no line lists, by clone part, then `k`. A
        line naming what the tree does not hold is kept and grants nothing; an `adopt` line whose candidate a ledger
        row binds already is consumed, by registry, granting nothing, and so is a `draft` line of a draft the `map` gives
        a number and the tree no longer states, whose run was stopped before the Moves file (ADR-2.2); a drafted adoption
        the `map` gives a number is answered with it."""
        moves = movesfile.read(tree, state.as_declared)
        stated = drafts.stated(state, tree, self.index.rows)
        by_id = {draft.entry_id: draft for draft in stated}
        found: dict[str, dict[str, _Grant]] = {}
        known: list[dict[str, str]] = []
        consumed: dict[str, set[int]] = {}
        named = {line.number: provisional for line, provisional, member in moves.named_drafts
                 if state.names is None or not state.names.declares_in(member.partition("#")[0])}
        listed = [*moves.grants, *((line.number, movesfile.ADOPT, member) for line, _, member in moves.named_drafts
                                   if line.number in named)]
        for number, kind, name in sorted(listed):
            if kind == movesfile.DRAFT:
                draft = by_id.get(name)
                if draft is None:
                    for key, judgement in judgements.items():
                        if name in drafts.granted(state.registries[key], judgement.head):
                            consumed.setdefault(key, set()).add(number)
                    continue
                grant = found.setdefault(draft.registry.key, {}).setdefault(
                    name, _Grant(draft.registry, movesfile.DRAFT, name, draft))
            else:
                registry = adoption.owning_registry(state, name)
                if registry is None:
                    continue
                judgement = judgements[registry.key]
                if number in named:
                    final = drafts.given(judgement.head, named[number], name, state.as_declared)
                    inert = final is not None
                    if inert:
                        known.append({movesfile.ADOPT: name, "id": final,
                                      "path": registry.path if registry.is_file else name})
                else:
                    inert = name not in judgement.unregistered and judgement.owner_of(name) is not None
                if inert:
                    consumed.setdefault(registry.key, set()).add(number)
                if inert or name not in judgement.unregistered:
                    continue
                grant = found.setdefault(registry.key, {}).setdefault(name, _Grant(registry, movesfile.ADOPT, name))
                if number in named:
                    grant.provisional = named[number]
            grant.lines.append(number)
        for draft in stated:
            if draft.member is not None:
                continue
            found.setdefault(draft.registry.key, {}).setdefault(
                draft.entry_id, _Grant(draft.registry, movesfile.DRAFT, draft.entry_id, draft))
        return ({key: list(found[key].values()) for key in sorted(found, key=lambda key: key.encode("utf-8"))},
                known, consumed)

    def _sync_plan(self, state: DesiredState, fetched: bool, starts: frozenset[str], word: converge.Word
                   ) -> dict[str, Any]:
        """`tessr sync --plan`: a read, after the fetch `sync` ran (`fetched`), or convergence's own; it lists
        under `"ledgers"` each Ledger its convergence would create, as `tessr setup converge --plan` lists it, where
        there is one (ADR-34.2.11.4), and under `"bound"` each name it would bind, where there is one
        (`_planned_names`)."""
        actions, fetched = self._converge(state, apply=False, fetched=fetched, starting=starts, word=word)
        created = [{"registry": action.registry, "ref": action.detail["ref"]} for action in actions
                   if action.kind == "init-ledger"]
        heads = self._heads(state, fetched)
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        judged = self._as_granting(state, {key: head if head is not None else self._simulated_initial(
            state, state.registries[key]) for key, head in self._act_heads(state, fetched).items()}, tree)
        layout = self._sync_layout(state, tree, judged)
        allocator = layout.allocator
        self._refuse_places(state, allocator, tree, layout, judged)
        relinks, landing = self._branch_lines(state, judged, tree, layout)
        grants = []
        for key, items in layout.grants.items():
            for grant, (final, number, _) in zip(items, layout.finals[key]):
                grants.append({grant.kind: grant.name, "id": final, "path": layout.final_path(grant, number)})
        default = CommitTree(self.git, "default", state.coordinate)
        moves: list[dict[str, Any]] = []
        removed: list[dict[str, Any]] = []
        recorded: dict[str, str] = {}
        for key, registry in state.registries.items():
            for states, _ in _RECORDED:
                moved, before = self._moved_rows(state, registry, heads[key], default, states)
                moves += [{"id": registry.entry_id(row.number), "from": before[row.number],
                           "to": registry.repo_path(row.locator)} for row in moved]
                recorded.update((registry.entry_id(row.number), relink_path(registry, row.locator)) for row in moved)
            removed += [self._removal_json(state, registry, row)
                        for row in self._removed_rows(registry, heads[key], default)]
        deleted = [{"id": entry_id, "path": path}
                   for _, entry_id, path in self._recorded_relinks(state, heads, recorded)]
        acts, refused, inert = self._planned_acts(state, fetched)
        above = self._stated_above(state, heads)
        endings = self._endings(state, heads, {item["line"] for item in inert}) if movesfile.VALIDATING.get() else []
        names = self._planned_names(state, fetched)
        plan = {**({"ledgers": created} if created else {}), **({"endings": endings} if endings else {}),
                **({"bound": names} if names else {}), **({"known": layout.known} if layout.known else {}),
                "grants": grants, "gaps": layout.gaps({key: allocator.counter(state.registries[key], judged[key]) for key in layout.finals}),
                "relinks": relinks, "landing": landing,
                "acts": acts, "refused": refused, "moves": moves, "removed": removed, "deleted_lines": deleted + inert,
                **self._waiting_moves(state, heads),
                "rewrites": _rewrites_json(layout.edits.citations),
                "days": [{key: item[key] for key in ("draft", "name", "day", "path", "line")}
                         for item in layout.edits.days],
                "links": [_link_json(link) for link in layout.edits.links], "stale": _rewrites_json(layout.stale),
                "heads": {key: heads[key].commit if heads[key] is not None else None for key in layout.grants},
                "above": [{"registry": key, "path": state.registries[key].path, "count": len(numbers)}
                          for key, numbers in above.items()],
                "claim": resolution.claim(self.git, self.index, state, above,
                                          [state.registries[key].path for key in above]) if above else None}
        from ..recovery import reset as resetting

        plan["digest"] = resetting.digest_of({**plan, "ledgers": dict(sorted(fetched.items()))})
        return plan

    def _endings(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                 inert: set[str]) -> list[dict[str, Any]]:
        """The drafted endings of the validation's plan (ADR-34.2.11.7): each line of the working tree's Moves file
        that a sync on the Default branch will record once the branch lands, a retirement, a release, a restore of an
        Entry or a name, and a relink, which no validation writes, in the order of the lines, the inert ones aside
        (`inert`, their texts): a line the Default branch's tree holds is recorded by the validation's own sync and is
        inert, or refused, and then `E-DRAFT-FINDINGS` refuses the validation first. Each `{"line", "act", "key",
        "title", "successor", "reason", "path"}`, the act its kind, the title an Entry's in the working tree."""
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        moves = movesfile.read(tree, state.as_declared)
        found = [(line.line.number, line.text, {"act": line.kind, "key": line.key, "successor": line.successor,
                                                "reason": line.reason}) for line in drafted.lines_of(moves)]
        found += [(line.number, f"{movesfile.RELINK}\t{entry_id}\t{path}", {"act": movesfile.RELINK, "key": entry_id,
                                                                            "path": path})
                  for line, entry_id, path in moves.relink_lines]
        found = sorted(item for item in found if item[1] not in inert)
        titles = self._default_titles(self._here(state), heads, [item["key"] if item["act"] in (movesfile.RETIRE, movesfile.RESTORE)
                                                     else None for _, _, item in found], tree)
        return [{"line": text, **item, "title": title} for (_, text, item), title in zip(found, titles)]

    def _planned_acts(self, state: DesiredState, fetched: dict[str, str]
                      ) -> tuple[list[dict[str, str]], list[dict[str, Any]], list[dict[str, str]]]:
        """What `tessr sync` would record of the Default branch's drafted acts against the heads among `fetched`
        (ADR-34.2.9, `_record_landed`): each act, `{"registry", "line"}`, in the order of the lines; each finding of
        that tree's lines that keeps its Registry's acts from being recorded (AC-456); and each line of the working
        tree's Moves file that would then be inert, which sync deletes, `{"line"}`."""
        if state.coordinate is None:
            return [], [], []
        default = CommitTree(self.git, DEFAULT, state.coordinate)
        reading = checking.act_reading(self.git, self.index, state, default)
        moves = movesfile.read(default, state.as_declared)
        heads = self._act_heads(state, fetched)
        overlay = drafted.apply(heads, moves, reading)
        refused = overlay.refused(reading.key_of) | {key for key in state.ledger_keys() if key not in fetched}
        acts = [{"registry": key, "line": line.text} for line, key, _, _ in overlay.applied if key not in refused]
        after = {**heads, **{key: head for key, head in overlay.heads.items() if key not in refused}}
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        inert = [{"line": line.text} for line in drafted.apply(after, movesfile.read(tree, state.as_declared),
                                                               checking.act_reading(self.git, self.index, state,
                                                                                    tree)).inert]
        return acts, [error.to_json() for error in overlay.errors()], inert

    def _sync_drafts(self, state: DesiredState, fetched: dict[str, str], tree: WorktreeTree,
                     heads: dict[str, ledger.LedgerHead | None], layout: _Layout
                     ) -> tuple[list[dict[str, Any]], list[dict[str, str]], set[str]]:
        """Grant what the working tree drafts (AC-275): one ledger commit per registry, consecutive numbers in
        grant order, a draft the ledger's map records keeping its final id, so a draft is granted once whichever clone
        syncs it; the commits of every registry pushed in one push, and each registry landed or not on its own
        read-back (`Allocator.write`, ADR-2.2, *One push for several ledgers*). Every refusal found before any grant
        refuses all (`_act_layout`, whose answer on `fetched` is `tree`, `heads` and `layout`); inside each registry's
        commit computation, before the push and again on each retry, a final path held by another file (`E-SYNC-CONFLICT`) or holding a component over 255 bytes
        (`E-MINT-TITLE`), a candidate `adopt` refuses against that head, refuse that registry and stop the sync, the
        registries that landed granted and written. Each registry's files are written once its commit landed, in key
        order, before the ledgers that lost are built again: its final files, its rows' ids, every Citation of
        its drafts and every link to a renamed file rewritten, the moves file's lines it consumed deleted, then its draft
        files, last (ADR-2.2). A step that fails or a process killed there keeps every number of that commit granted, and
        the next sync goes on (`_left_by_a_stop`). The mappings, in key order, the drafted adoptions granted before (`_Layout.known`), and every
        path it wrote, removed or created."""
        allocator = layout.allocator
        moves_bytes = ownfiles.held(self.worktree, movesfile.MOVES_FILE)
        deleted: set[int] = set()
        mappings: dict[str, list[dict[str, Any]]] = {}
        written: set[str] = set()
        day = allocator.today()

        def compute(head: ledger.LedgerHead, key: str):
            registry = state.registries[key]
            head = heads[key] if head.commit == heads[key].commit else self._as_granting(state, {key: head}, tree)[key]
            items = layout.grants.get(key, [])
            numbered = _numbered(allocator, registry, items, head)
            candidates = [grant.candidate for grant, (_, _, fresh) in zip(items, numbered)
                          if grant.kind == movesfile.ADOPT and fresh]
            if candidates:
                held = allocator.floors(allocator.listed()).get(registry.prefix)
                adoption.AdoptionPlan(registry, candidates).assign(head, partial(allocator.numbers, registry, head),
                                                                   held.counter if held is not None else None,
                                                                   _draft_taken(layout, items, numbered),
                                                                   _stating(allocator, registry, candidates, head),
                                                                   **self._whose(allocator, registry, head))
            for grant, (final, number, granted) in zip(items, numbered):
                if grant.kind == movesfile.DRAFT and not registry.is_file:
                    if granted:
                        self._another_final_refusal(grant, head, tree)
                    self._final_path_refusal(state, tree, grant, layout.final_path(grant, number), final, number, granted)
            fresh = [(grant, final, number) for grant, (final, number, granted) in zip(items, numbered) if granted]
            recorded = dict(head.granted)
            days = {grant.name: day if granted else recorded.get(number)
                    for grant, (_, number, granted) in zip(items, numbered)}
            if not fresh:
                return None, (numbered, days, ())
            passed = _passed(allocator, registry, items, numbered, head)
            rows = [ledger.Row(number, ledger.ACTIVE, *self._granted_row(layout, grant, final, number, day))
                    for grant, final, number in fresh]
            op = "".join(f"mint {number} {ledger.title_line(grant.title)}\n" if grant.kind == movesfile.DRAFT else
                         ledger.adopt_op([number], {number: entry_title(registry, grant.candidate.title)}, head)
                         for grant, _, number in fresh)
            first, last = fresh[0][1], fresh[-1][1]
            verb = "Mint" if all(grant.kind == movesfile.DRAFT for grant, _, _ in fresh) else "Sync"
            named = {grant.name if grant.kind == movesfile.DRAFT else grant.provisional for grant, _, _ in fresh}
            taken = sorted({number for draft in head.stated if draft.draft in named for number in draft.taken})
            rows += [ledger.Row(number, ledger.RELEASED, "", "") for number in taken]
            op = "".join(f"release {number}\n" for number in taken) + op
            built = allocator.child(
                head, max([head.counter, *(number for _, _, number in fresh)]), ledger.with_rows(head, rows), op,
                f"{verb} {first}\n" if len(fresh) == 1 else f"{verb} {first} to {last}\n",
                dates={number: day for _, _, number in fresh},
                drafts=(*head.drafts, *((grant.name if grant.kind == movesfile.DRAFT else grant.provisional, final)
                                        for grant, final, _ in fresh
                                        if grant.kind == movesfile.DRAFT or grant.provisional is not None)),
                claimed=_claimed(items), taken=_draft_taken(layout, items, numbered),
                start_of_drafts=allocator.drafts_start(registry, head, _claimed(items)))
            return built, (numbered, days, allocator.runs(registry, head, passed))

        held_moves = [moves_bytes or b""]
        """What this command read in the Moves file, then each text that it left there."""

        def landed(key: str, result: tuple[list[tuple[str, int, bool]], dict[str, str | None], tuple[Stepped, ...]], _: int
                   ) -> None:
            with self._after_grants(f"the numbers of {key}"):
                write(key, result)

        def write(key: str, result: tuple[list[tuple[str, int, bool]], dict[str, str | None], tuple[Stepped, ...]]) -> None:
            nonlocal deleted
            numbered, days, stepped = result
            self._step_over(state.registries[key], stepped)
            items = layout.grants.get(key, [])
            mappings[key], paths = self._write_grants(state, layout, state.registries[key], items, numbered,
                                                      {name: day for name, day in days.items() if day is not None})
            written.update(paths)
            deleted |= layout.consumed.get(key, set()) | {line for grant in items for line in grant.lines}
            if moves_bytes is not None and deleted:
                left = movesfile.without(moves_bytes, deleted)
                self._rest_of_moves(held_moves[-1], left)
                held_moves.append(left)
                written.add(movesfile.MOVES_FILE)
            for grant in items:
                if grant.kind == movesfile.DRAFT and not grant.registry.is_file:
                    ownfiles.remove(self.worktree, grant.draft.path)

        keys = sorted({*layout.grants, *layout.consumed}, key=lambda key: key.encode("utf-8"))
        if keys:
            allocator.write({key: partial(compute, key=key) for key in keys}, fetched, landed=landed,
                            ids=lambda _, result: [final for final, _, fresh in result[0] if fresh])
        return [mapping for key in keys for mapping in mappings.get(key, [])], layout.known, written

    def _granted_row(self, layout: _Layout, grant: _Grant, final: str, number: int, day: str) -> tuple[str, str]:
        """The locator and the blob a grant's ledger row records: a draft file's final path and its bytes with the
        id line rewritten; a draft row's `#<final id>` and its bytes with its id rewritten; each with its empty
        `granted` field lines given `day`; a candidate's own, as `adopt` records it. The blob is a witness,
        never the binding."""
        registry, locator = grant.registry, _granted_locator(layout, grant, final, number)
        if grant.kind == movesfile.ADOPT:
            return locator, grant.candidate.blob
        days = [(line - grant.draft.row.line + 1 if grant.draft.row is not None else line, start, end, written)
                for line, start, end, written, _ in _day_edits(registry, grant.draft, grant.source, day)]
        source = rewrite(grant.source, days) if days else grant.source
        if not registry.is_file:
            lead = f"# {grant.draft.written}".encode("utf-8")
            data = f"# {final}".encode("utf-8") + source[len(lead):]
            return locator, self.git.object_oid("blob", data)
        data = re.sub(rf"(?<![A-Za-z0-9_-]){re.escape(grant.draft.written)}(?![A-Za-z0-9_-])".encode("ascii"),
                      final.encode("ascii"), source, count=1)
        return locator, self.git.object_oid("blob", data)

    def _refuse_places(self, state: DesiredState, allocator: Allocator, tree: WorktreeTree,
                       layout: _Layout, heads: dict[str, ledger.LedgerHead | None]) -> None:
        """Refuse for a plan of `layout` what its grants would be refused for: a final path that is taken or that does
        not read back (`_final_path_refusal`), and a place another Entry holds (`Allocator.taken_refusal`)."""
        for key, items in layout.grants.items():
            registry, numbered, head = items[0].registry, layout.finals[key], heads[key]
            for grant, (final, number, fresh) in zip(items, numbered):
                if grant.kind == movesfile.DRAFT and not registry.is_file and fresh:
                    self._another_final_refusal(grant, head, tree)
                    self._final_path_refusal(state, tree, grant, layout.final_path(grant, number), final, number, True)
            occupied = allocator.taken_refusal(head, [
                ledger.Row(number, ledger.ACTIVE, _granted_locator(layout, grant, final, number), "")
                for grant, (final, number, fresh) in zip(items, numbered) if fresh], _draft_taken(layout, items, numbered))
            if occupied is not None:
                raise occupied

    def _final_path_refusal(self, state: DesiredState, tree: Tree, grant: _Grant, path: str, final: str, number: int,
                            fresh: bool) -> None:
        """A draft file's final path, `_Layout.final_path`'s for `final`, refused before its registry's commit is
        pushed: a component over 255 bytes, or a rendered name that does not read back as `number` (`E-MINT-TITLE`), or
        a link on the way to it (`converge.allow_documents`), which a number that another clone took can bring, or
        another file at it, or equal to it under case folding (`E-SYNC-CONFLICT`); nothing is granted in that registry.
        A file a stopped run left there is sync's own, unless this run grants the number (`fresh`)."""
        oversized = _oversized_error(path, f"; nothing of {grant.registry.key} is granted")
        if oversized is not None:
            raise oversized
        misread = None if grant.path is not None else _misread_error(grant.registry, path, number,
                                 f"change the title in the first line of {file_in_next(grant.draft.path)}, then sync again: tessr sync")
        if misread is not None:
            raise misread
        converge.allow_documents(self.git, grant.registry.key, [path])
        others = [other for other in tree.folded(grant.registry.path).collisions(path) if other != grant.draft.path]
        if others:
            raise fail("E-SYNC-CONFLICT", path, f"a file equal to the final path of {grant.name}, {final}, under case "
                       f"folding and NFC holds it; nothing of {grant.registry.key} is granted",
                       "no file equal to the final path under full case folding and NFC (UGD-16.1)", ", ".join(others),
                       f"move {file_in_next(others[0])} away, then sync again: tessr sync")
        full = self.worktree / path
        if path != grant.draft.path and (clonefiles.exists(full) or clonefiles.is_link(full)) \
                and (fresh or self._left_by_a_stop(state, tree, grant.draft, final, path) is None):
            raise fail("E-SYNC-CONFLICT", path, f"another file holds the final path of {grant.name}, {final}; nothing "
                       f"of {grant.registry.key} is granted", "no file at the final path", "an existing file",
                       f"move {file_in_next(path)} away, then sync again: tessr sync")

    def _another_final_refusal(self, grant: _Grant, head: ledger.LedgerHead, tree: Tree) -> None:
        """Refuse `E-SYNC-CONFLICT` a new number for the draft file of `grant` where the `map` of `head` gives its id a
        number read as another document's, and the path that number's row records holds a file that `HEAD` does not
        (ADR-2.2): the draft retitled after a run stopped beside it, or a second document under its id, which nothing on
        the disk tells apart. A number given to a drafted adoption is another document's: no draft file ever had it."""
        registry = grant.registry
        own = {number for draft in head.stated if draft.draft == grant.name for number in draft.taken}
        for name, final in head.giving:
            number = parse_address(final).number
            if registry.declared_form(name) != grant.name or number in own:
                continue
            path = _recorded_path(registry, head, number)
            if path is None or path == grant.draft.path or not clonefiles.stands(self.worktree / path):
                continue
            held = f"{tree.commit}:{path}"
            if tree.commit is not None and self.git.read_paths([held])[held] is not None:
                continue
            given = ledger.granted_under(self.git, head.commit, {number}).get(number) or ()
            title = next((one.title for one in given if one.title is not None), None)
            if title is None:
                continue
            again = "validate again: tessr draft stop --plan" if movesfile.VALIDATING.get() else "sync again: tessr sync"
            raise fail("E-SYNC-CONFLICT", path, f"{grant.name} was given {registry.declared_form(final)} under another title, "
                       f"and no commit holds this file: it is that draft, retitled since, or another document; nothing of "
                       f"{registry.key} is granted", f'this file committed, or {grant.draft.path} titled "{visible(title)}"',
                       f"an uncommitted file, and the title {literal(grant.title)}",
                       f"if {file_in_next(path)} is another document, commit it; if it is the same one, give "
                       f"{in_next(grant.draft.path, 'the draft named above')} back the "
                       f"title expected above, and change the title once it has its number; then {again}")

    def _left_by_a_stop(self, state: DesiredState, tree: Tree, draft: drafts.Draft, final: str, path: str) -> bytes | None:
        """The bytes at `path`, the final path of the draft file `draft` that the `map` gives `final`, where a run stopped
        after that grant left them (ADR-2.2): none, or byte for byte what this run would write there, compared once every
        Provisional id a `map` gives one final id, and every link to a file named after one, is rewritten in both, so a
        draft already deleted changes nothing. None for any other file. Asked only where a file stands at `path`."""
        full = self.worktree / path
        if clonefiles.is_link(full) or not clonefiles.is_file(full):
            return None
        held = clonefiles.content(full)
        if not held:
            return held
        viewed = self._act_heads(state, self.allocator(state).local_view())
        heads = {key: head for key, head in self._as_drafted(state, viewed, tree).items() if head is not None}
        settled = self._settling(state, heads, set(), (draft, final, path))
        data = clonefiles.content(self.worktree / draft.path)
        day = dict(heads[draft.registry.key].granted).get(parse_address(final).number)
        if day is not None:
            data = rewrite(data, [edit[:4] for edit in _day_edits(draft.registry, draft, data, day)])
        return held if settled(path, held, True) == settled(draft.path, data, True) else None

    def _settling(self, state: DesiredState, heads: dict[str, ledger.LedgerHead], but: set[str],
                  own: tuple[drafts.Draft, str, str] | None = None) -> Callable[[str, bytes, bool], bytes]:
        """How the bytes of a file read once each Provisional id a `map` of `heads` gives one final id, those of `but`
        aside, is rewritten to it, and, where asked, each link to a file named after one to its final file, else no link's
        destination, which no run rewrites: `own`, a draft, its final id and its final path, over what the ledgers say of
        it."""
        from ..migrations import move as moving

        ids: dict[str, str] = {}
        renamed = []
        for key, head in heads.items():
            registry = state.registries.get(key)
            if registry is None:
                pairs = {(state.as_declared(name), state.as_declared(given)) for name, given in head.giving}
                once = Counter(name for name, _ in pairs)
                ids.update((name, given) for name, given in pairs if once[name] == 1 and name not in but)
                continue
            meant = {name: given for name, given in drafts.granted(registry, head).items() if name not in but}
            ids.update(meant)
            if registry.is_file:
                continue
            rows = {registry.entry_id(row.number): row.locator for row in head.rows}
            renamed += [moving.Move(registry.repo_path(f"{prefix}{name[name.index('-draft-'):]}.md"),
                                    self._recorded(registry, rows[given]))
                        for name, given in meant.items() if given in rows for prefix in registry.prefixes]
        if own is not None:
            ids[own[0].entry_id] = own[1]
            renamed.append(moving.Move(own[0].path, own[2]))
        listed: list[str] = []

        def settled(path: str, data: bytes, links: bool) -> bytes:
            if links:
                listed.extend(() if listed else [*self._listed(), *(move.source for move in renamed)])
                data = rewrite(data, moving.edits(moving.link_rewrites(path, data, moving.Relocated(renamed, listed), True),
                                                  path))
            out, at = b"", 0
            for start, end in [] if links or not path.endswith(".md") else _destinations(data):
                out, at = out + drafts.settled(data[at:start], ids, state.as_declared) + data[start:end], end
            return out + drafts.settled(data[at:], ids, state.as_declared)
        return settled

    def _listed(self) -> list[str]:
        """Every file git lists in the working tree, tracked or not, its ignored files aside, in path order."""
        return sorted({record.decode("utf-8", "surrogateescape") for record in self.git.check(
            "ls-files", "-z", "--cached", "--others", "--exclude-standard").stdout.split(b"\0") if record},
            key=lambda path: path.encode("utf-8", "surrogateescape"))

    @contextmanager
    def _after_grants(self, granted: str) -> Iterator[None]:
        """Refuse `E-SYNC-CONFLICT` a file of the working tree that cannot be written or deleted once `granted` are
        granted (`_unwritten`), and one that root may not read or write there; any other failure is raised as it is, and
        each one where `granted` is empty."""
        def misplaced(refused: Misplaced) -> TesseraError:
            told = refused.diagnostics[0]
            return gitio.refused_read(_unwritten(granted, told.location, f"{told.location} could not be read or written",
                                                 told.expected, told.found))

        try:
            with clonefiles.told_as(misplaced) if granted and is_root() else nullcontext():
                yield
        except OSError as failed:
            path = self._file_of(failed)
            if path is None or not granted:
                raise
            raise _unwritten(granted, path, f"{path} could not be written or deleted", f"a writable {path}",
                             failed) from failed
        except ownfiles.LeadsOut as failed:
            if not granted:
                raise
            told = failed.diagnostics[0]
            raise _unwritten(granted, told.location, f"{told.location} could not be written or deleted", told.expected,
                             failed) from failed

    def _file_of(self, failed: OSError) -> str | None:
        """The file of the working tree `failed` names, None where it names none."""
        try:
            path = Path(failed.filename).relative_to(self.worktree).as_posix()
        except (TypeError, ValueError):
            return None
        return None if path.startswith(".git/") else path

    def _write_grants(self, state: DesiredState, layout: _Layout, registry: Registry, items: list[_Grant],
                      numbered: list[tuple[str, int, bool]], days: dict[str, str]) -> tuple[list[dict[str, Any]], set[str]]:
        """Write one registry's grants, its ledger commit pushed (or none needed): first each draft's final file, its id
        line rewritten, every other byte kept, the draft file left for the caller to delete, and a final file a stopped
        run left kept, or filled where it is empty (`_left_by_a_stop`); each draft row's id rewritten in place; every Citation of
        its drafts rewritten to the final id, a segment kept, and every link to a renamed file rewritten as `tessr
        move` rewrites it (RUL-125), each read from the working tree as it stands now. A text-keyed row and a
        candidate an `adopt` line names keep their bytes. The mappings, in grant order, and every path written: each
        file rewritten, a renamed draft file's old path among them since its id line is, and each draft's new path."""
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        drafted = [(grant, final, layout.final_path(grant, number)) for grant, (final, number, _) in zip(items, numbered)
                   if grant.kind == movesfile.DRAFT]
        edits = self._grant_edits(state, tree, drafted, days)
        given = {grant.name for grant, (_, _, fresh) in zip(items, numbered) if not fresh}
        for grant, final, target in drafted:
            source = grant.draft.path
            if source not in edits.targets:
                continue
            data = rewrite(clonefiles.content(self.worktree / source), edits.edits.get(source, []))
            found: OSError | Misplaced | str = "an existing file"
            try:
                if ownfiles.create(self.worktree, target, data):
                    continue
                left = self._left_by_a_stop(state, tree, grant.draft, final, target) if grant.name in given else None
                if left == b"":
                    ownfiles.put(self.worktree, target, data, b"")
                if left is not None:
                    continue
            except (OSError, Misplaced) as failed:
                found = failed
            raise _unwritten(f"the numbers of {registry.key}", grant.name, f"the draft {grant.name}, whose text is still in "
                             f"{source}, could not be written at {target}", f"a writable {target} with no file at it", found)
        for path, changes in sorted(edits.edits.items(), key=lambda item: item[0] != registry.path):
            if path in edits.targets:
                continue
            with self._after_grants(f"the numbers of {registry.key}"):
                held = clonefiles.content(self.worktree / path)
                ownfiles.put(self.worktree, path, rewrite(held, changes), held)
        out = []
        for grant, (final, number, _) in zip(items, numbered):
            draft = grant.kind == movesfile.DRAFT
            out.append({"provisional": grant.name if draft else None, "adopt": None if draft else grant.name,
                        "id": final, "number": number, "path": layout.final_path(grant, number),
                        "rewritten": sorted({edits.targets.get(cited, cited) for cited in edits.citing.get(grant.name, ())},
                                            key=lambda cited: cited.encode("utf-8", "surrogateescape")),
                        "links": [{**_link_json(link), "path": edits.targets.get(link.path, link.path)}
                                  for link in edits.links
                                  if edits.linked.get((link.path, link.line, link.column)) == grant.name],
                        "days": [{key: item[key] for key in ("name", "day", "path")} for item in edits.days
                                 if item["draft"] == grant.name]})
        return out, {*edits.targets.values(), *edits.edits}

    def _grant_edits(self, state: DesiredState, tree: WorktreeTree, drafted: list[tuple[_Grant, str, str]],
                     days: dict[str, str]) -> _Edits:
        """The rewrites that give the drafts `drafted` (each grant, its final id and its final path) their final ids
        in the working tree `tree`: each draft's own id (a draft file's first line, a row's id) and every Citation of
        it, outside a recorded path, with the exact-token rewriter, a segment kept; each draft's empty
        `granted` field line given its grant day in `days`, by Provisional id; and every link of a markdown
        file, tracked or not, outside a recorded or excluded path, whose destination resolves to a draft file that is
        renamed (`movesfile.link_rewrites`)."""
        out = _Edits()
        finals = {grant.name: final for grant, final, _ in drafted}
        if not finals:
            return out
        declared: dict[tuple[str, int, int], str] = {}
        for grant, final, path in drafted:
            draft = grant.draft
            if draft.row is None:
                out.targets[draft.path] = path
                declared[(draft.path, 1, 2)] = final
            else:
                line = split_lines(tree.read(draft.path))[draft.row.line - 1].text
                found = re.search(rf"(?<![A-Za-z0-9_-]){re.escape(draft.written)}(?![A-Za-z0-9_-])", line)
                declared[(draft.path, draft.row.line, found.start())] = final
        for (path, line, start), final in declared.items():
            written = next(grant.draft.written for grant, granted, _ in drafted if granted == final)
            out.edits.setdefault(path, []).append((line, start, start + len(written), final))
        for grant, _, path in drafted:
            if grant.name not in days:
                continue
            draft = grant.draft
            data = tree.read(draft.path)
            piece = data[draft.row.start:draft.row.end] if draft.row is not None else data
            for line, start, end, written, name in _day_edits(grant.registry, draft, piece, days[grant.name]):
                out.edits.setdefault(draft.path, []).append((line, start, end, written))
                out.days.append({"draft": grant.name, "name": name, "day": days[grant.name], "path": path,
                                 "line": line})
        for citation in self._draft_citations(state, tree, set(finals)):
            if (citation.path, citation.line, citation.start) in declared:
                continue
            written = citation.address.split(".", 1)[0]
            draft = state.as_declared(written)
            new = finals[draft] + citation.address[len(written):]
            out.edits.setdefault(citation.path, []).append((citation.line, citation.start, citation.end, new))
            out.citations.append((citation, new))
            out.citing.setdefault(draft, set()).add(citation.path)
        if out.targets:
            from ..migrations import move as moving

            names = {target: grant.name for grant, _, target in drafted}
            listed = self._listed()
            relocated = moving.Relocated([moving.Move(source, target)
                                                for source, target in out.targets.items()], listed)
            markdown = [path for path in listed if path.endswith(".md") and not path.startswith(".tessera/")
                        and not state.in_history(path) and not state.citation_excluded(path)]
            contents = tree.read_many(markdown)
            for path in markdown:
                if contents[path] is None:
                    continue
                with leftout.refusing(path):
                    links = moving.link_rewrites(path, contents[path], relocated, True)
                for link in links:
                    out.links.append(link)
                    out.linked[(link.path, link.line, link.column)] = names.get(link.target, "")
                    out.edits.setdefault(path, []).append((link.destination_line, link.start, link.end, link.after))
        self._true_edits(out)
        out.citations.sort(key=lambda rewrite: (rewrite[0].path.encode("utf-8", "surrogateescape"), rewrite[0].line,
                                                rewrite[0].column))
        out.links.sort(key=lambda link: (link.path.encode("utf-8", "surrogateescape"), link.line, link.column))
        return out

    def _true_edits(self, out: _Edits) -> None:
        """`out` by true path. Below a folder that is a link on the disk alone, a file is listed at two names: it is rewritten
        once, and what is read at its true name, from where its links lead, stands for both."""
        true = {path: ownfiles.place(self.worktree, path) for path in out.edits}
        moved = {path for path, name in true.items() if name != path}
        if not moved:
            return
        twice = {path for path in moved if true[path] in out.edits}
        out.edits = {true[path]: changes for path, changes in out.edits.items() if path not in twice}
        out.citing = {draft: {true[path] for path in paths} for draft, paths in out.citing.items()}
        out.citations = [(replace(citation, path=true[citation.path]), new) for citation, new in out.citations
                         if citation.path not in twice]
        out.links = [replace(link, path=true[link.path]) for link in out.links if link.path not in twice]
        out.linked = {(true[path], line, column): name for (path, line, column), name in out.linked.items()
                      if path not in twice}

    def _draft_citations(self, state: DesiredState, tree: WorktreeTree, ids: set[str]) -> list[Citation]:
        """The Citations of the Provisional ids `ids` in the working tree, outside a recorded path: those of the
        citation table, its untracked candidates included, and of the other untracked text files, read as the scope
        reads a file, so never markdown code nor a link's destination; one written in a former prefix of its
        registry is a Citation of the draft in the declared one (ADR-2.2)."""
        former = list(state.former_prefixes())
        table = citation_table(self.git, tree, state, self.index,
                               self._judge(state, self._view(state), tree), former)
        scanned = [*table.citations, *table.former,
                   *untracked_citations(self.git, [*state.prefixes(), *former], state.relaxed(),
                                        state.citation_excluded, table.untracked, state.scope)]
        return [citation for citation in scanned
                if state.as_declared(citation.address.split(".", 1)[0]) in ids
                and not state.in_history(citation.path)]

    def _write_rewrites(self, tree: WorktreeTree, edits: dict[str, list[tuple[int, int, int, str]]]) -> tuple[
            list[str], str]:
        """Apply citation rewrites to the working tree's files, refused before any write when a file's git conversion
        changes more than its line endings (`WorktreeTree.rewritable`); the files written, in path order, and the
        diff."""
        tree.rewritable(list(edits))
        touched, before, after, diff = _planned(lambda path: clonefiles.judged(self.worktree / path), edits)
        for path in touched:
            ownfiles.put(self.worktree, path, after[path], before[path])
        return self._placed(touched), diff

    # -- adoption and the explicit transitions -------------------------------------------------

    def _plan_counting(self, desired: DesiredState, plan: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        """The plan of an adoption of names, which fetches nothing, with what it says of numbers only counted
        (ADR-23.2.6), and `missing_next`, the `next:` of that notice, which nothing else in a plan tells."""
        names = desired.names or self._worktree_global()
        refs = self.allocator(desired).local_view()
        if names is None or names.key in refs:
            return plan()
        counted = checking.counted(replace(desired, names=names), refs, () if names is desired.names else (names.key,),
                                   self._answers(self.runtime.answered, desired, refs))
        answer = _counting(counted, plan())
        return {**answer, "missing_next": counted.next()} if "missing" in answer else answer

    def adopt(self, paths: list[str], plan_only: bool, provisional: bool = False) -> dict[str, Any]:
        """`tessr adopt <path>… [--plan | --provisional]`: record files in place, in one ledger commit per
        registry; with `provisional`, write each path's `adopt` line instead (`adopt_provisional`).
        The plan is computed against the ledger heads as last fetched and names them; the apply converges
        (fetching every ledger), then recomputes each registry's rows against the head it is built on. A plan holding
        an assignment above the ledger view names the view notice's fetch once, as its `next`. A `<file>#<name>` of a
        declaring file names a row of the global registry, whose names are bound apart (`adopt_names`). In a
        tree that drafts every act (ADR-34.2.9), an adoption without `--plan` is drafted: a candidate's
        `adopt` line, each candidate of a folder named in its turn, and for a declaring row nothing, its names read as
        drafted names, which `tessr sync` on the branch binds (`_drafted_adoption`)."""
        if provisional:
            return self.adopt_provisional(paths, plan_only)
        state = self.desired()
        if not plan_only and self._drafts_every_act(state):
            return self._drafted_adoption(state, paths)
        configured = [path for path in paths if path.partition("#")[0] == REGISTRIES_FILE]
        if configured and len(configured) != len(paths):
            raise fail("E-CLI-USAGE", "tessr adopt", "a registry's names are adopted apart from files and rows",
                       f"tessr adopt {REGISTRIES_FILE}[#<name>]…, or tessr adopt <path>…", " ".join(paths),
                       "run one adopt for the registries, another for the rest")
        if configured:
            self._planned_names_start(state, plan_only)
            if plan_only:
                return self._plan_counting(state, lambda: self.adopt_registries(configured, True))
            return self.adopt_registries(configured, False)
        DRAFTS.set(not plan_only)
        names = state.names if state.names is not None else self._worktree_global()
        named = [path for path in paths if names is not None and names.declares_in(path.partition("#")[0])]
        if named and len(named) != len(paths):
            raise fail("E-CLI-USAGE", "tessr adopt", "a declaring row's names are adopted apart from files",
                       "tessr adopt <declaring file>[#<name>]…, or tessr adopt <path>…", " ".join(paths),
                       "run one adopt for the names, another for the files")
        if named:
            self._planned_names_start(state, plan_only)
            if plan_only:
                return self._plan_counting(state, lambda: self.adopt_names(named, True))
            return self.adopt_names(named, False)
        self._refuse_config_in_flight(state, paths)
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        grantless: list[str] = []
        firsts: dict[str, converge.Initial] = {}
        named = frozenset(registry.key for registry in
                          (adoption.owning_registry(state, path.strip("/")) for path in paths) if registry is not None)
        if plan_only:
            view = self._view(state)
            absent = [key for key in state.registries if view[key] is None and key in named]
            self._planned_start(state, absent)
            firsts = {key: self._simulated_first(state, state.registries[key]) for key in absent}
            heads = {**self._projected(state, self.allocator(state).local_view()),
                     **{key: first.head() for key, first in firsts.items()}}
        else:
            actions, fetched = self._converge(state, apply=True, named=named)
            state = self._reading(state, fetched)
            heads = self._projected(state, fetched)
            absent = [action.registry for action in actions
                      if action.kind == "init-ledger" and action.registry in state.registries]
            grantless = [action.registry for action in actions if action.kind == "adopt-ledger"]
            absent += grantless
            firsts = {action.registry: action.first for action in actions
                      if action.registry in absent and action.first is not None}
        created = {key: tuple(row for row in heads[key].rows if row.state == ledger.ACTIVE) for key in absent}
        removals = self._creation_removals(state, {key: heads[key].rows for key in absent}) if plan_only else []
        recorded = {key: frozenset(state.registries[key].repo_path(row.locator) for row in rows)
                    for key, rows in created.items()}
        judgements = self._judge(state, heads, tree)
        plans, withheld = adoption.plan_adoption(state, tree, judgements, paths, recorded,
                                                 checking.names_changed(self.git, self.index, state, judgements))
        held = adoption.withheld_json(withheld)
        floors = self._refuse_floors(state, [state.registries[key] for key in sorted(plans)],
                                     None if plan_only else fetched)
        held.update(ledger.floor_notices(floors))
        reports = self._record_adoption(state, plans, heads, plan_only, created,
                                        frozenset(grantless), {key: first.skipped for key, first in firsts.items()})
        for report in [report for report in reports if plan_only and report["registry"] in absent]:
            removed = self._creation_removals(state, {report["registry"]: heads[report["registry"]].rows})
            if removed:
                report["removed"] = removed
        if not plan_only:
            return {"plan": False, "registries": reports, **held, **self._passed_over(state)}
        above = any("above_view" in row for report in reports for row in report["adopted"])
        leave, pairs = released.adoption_notes(released.Released(self.git, self.index, state, judgements, tree),
                                               heads, [(state.registries[report["registry"]], row["id"], row["path"])
                                                       for report in reports for row in report["adopted"]
                                                       if "at" not in row])
        if self._drafts_every_act(state):
            return {"plan": True, "registries": reports, **held, "removed": removals,
                    "configuration": self._configuration(state), "leave": leave, "drafting": True}
        return {"plan": True, "registries": reports, **held, "removed": removals,
                "configuration": self._configuration(state), "leave": leave, **self._passed_over(state),
                **({"next": ABOVE_VIEW_PLAN_NEXT} if above else {}),
                **({"renumber": "tessr fix renumber " + " ".join(f"{source}={target}" for source, target in pairs)
                    + " --plan"} if pairs else {})}

    def _refuse_floors(self, state: DesiredState, registries: list[Registry | GlobalRegistry],
                       view: dict[str, str] | None = None) -> ledger.Floors:
        """Refuse a write under each of `registries`, in that order, that a floor ref holding no floor commit of its
        prefix, or of a prefix its Ledger records in `view` (the view's when None), refuses (`Allocator.floor_refusal`,
        ADR-13.2), before anything is written; else the view's floor refs, read once, whose notices the command's answer
        carries."""
        allocator = self.allocator(state)
        floors = allocator.floor_refs()
        for registry in registries:
            blocked = allocator.floor_refusal(registry.key, registry.prefix, *(() if view is None else (view,)),
                                              read=floors)
            if blocked is not None:
                raise blocked
        taken = self._copied_prefixes(state, view)
        for registry in registries:
            if registry.key in taken:
                raise taken[registry.key]
        return floors

    def _copied_prefixes(self, state: DesiredState, view: dict[str, str] | None = None) -> dict[str, TesseraError]:
        """The refusal of each declared Registry whose Ledger, in `view`, lacks its prefix while a copy records it (ADR-1.2):
        convergence recorded no prefix there, so no number is given under it."""
        allocator = self.allocator(state)
        heads = allocator.local_view() if view is None else view
        if not allocator.copies():
            return {}
        read = ledger.read_heads(self.git, [heads[key] for key in state.ledger_keys() if key in heads])
        return {key: refused for key, prefix, table in converge.declarations(state)
                if key in heads and (head := read[heads[key]]) is not None
                and (refused := allocator.prefix_refusal(key, prefix, table, head)) is not None}

    def _refuse_config_in_flight(self, state: DesiredState, paths: list[str]) -> None:
        """Refuse `E-ADOPT-CONFIG`, before anything is written, each argument naming files of a registry, as the
        Desired state or the working tree declares it, whose storage table differs between the two (ADR-26.2.21): an
        adoption grants for good, so it never numbers a file the working tree's configuration excludes or names
        otherwise; its `next` lands that change first (`_config_landing`), then adopts again."""
        worktree = validate_worktree(self.git)
        desired = checking.plain_config(self.git, state.coordinate)[REGISTRIES_FILE]
        written = toml.loads(ownfiles.text(self.worktree, REGISTRIES_FILE))
        errors = []
        for path in paths:
            member = path.strip("/")
            owners = {registry.key for registry in (adoption.owning_registry(state, member),
                                                    adoption.owning_registry(worktree, member)) if registry is not None}
            changes = adoption.storage_changes(desired, written, sorted(key for key in owners if key in state.registries
                                                                         and key in worktree.registries))
            if changes:
                errors.append(adoption.config_error(member, changes, partial(self._config_landing, state), paths))
        if errors:
            raise TesseraError(errors)

    def _config_landing(self, state: DesiredState, then: str) -> str:
        """The act that lands the working tree's configuration change on the default branch (ADR-8.2): its commit when
        the configuration file differs from `HEAD`'s, then, on the default branch, its push when there is a remote; on
        another branch or a detached `HEAD`, its landing on the default branch (`landings.land`); then `then`, the
        adoption again."""
        branch, remote = state.default_branch, state.remote
        said = "then adopt again"
        changed = self.git.check("status", "--porcelain=v1", "-z", "--", REGISTRIES_FILE).stdout != b""
        if self._checked_out() != branch:
            what = "it" if changed else f"the commit that changes {REGISTRIES_FILE}"
            lead = f"commit the change to {REGISTRIES_FILE} and " if changed else ""
            return lead + landings.land(what, remote, branch, then, said)
        landing = (f"push the commit that changes {REGISTRIES_FILE} to {in_next(remote, 'the remote')} {branch_in_next(branch)}" if not changed else
                   f"commit the change to {REGISTRIES_FILE}" + (f" and push it to {in_next(remote, 'the remote')} {branch_in_next(branch)}" if remote else ""))
        return f"{landing}, {said}: {then}"

    def _drafted_locators(self, state: DesiredState, registry: Registry) -> dict[str, str]:
        """The Provisional id of each drafted adoption of `registry` the working tree's Moves file states, by the
        locator of its file or row (ADR-34.2.9): an act that grants such a locator, `--now` or a sync, grants that
        id, its `map` line written with the number."""
        moves = movesfile.read(WorktreeTree(self.git, "worktree", head_commit(self.git)), state.as_declared)
        return {registry.locator(member): provisional for _, provisional, member in moves.named_drafts
                if adoption.owning_registry(state, member) is registry}

    def _name_draft(self, registry: GlobalRegistry, member: str) -> str:
        """Append the `draft` line of a drafted name (ADR-34.2.9), `draft<TAB><Provisional id><TAB><member>`, its id
        allocated as a number's is, the Global registry's prefix then this clone's part and its next draft; the
        id."""
        drafted_id = f"{registry.prefix}-draft-{self.runtime.clone_id()[:6]}-{self.runtime.next_provisional()}"
        self._append_moves([movesfile.named_draft_line(drafted_id, member)])
        return drafted_id

    def _drafting(self) -> movesfile.Drafting | None:
        """How the working tree drafts every act: by its line, read from its Moves file and from `HEAD`'s
        (ADR-34.2.11.3), or by the policy (`_policy`, ADR-34.2.11.4); None when nothing makes it draft, or the running
        request is the validation (`movesfile.VALIDATING`): while it drafts, nothing this tree runs writes a Ledger or
        a ref of the remote (ADR-34.2.9, RUL-186)."""
        if movesfile.VALIDATING.get():
            return None
        drafting = movesfile.worktree_drafting(self.git, self._policy())
        return drafting if drafting.on else None

    def _policy(self) -> str | None:
        """The Default branch when its configuration, as this clone last read it, sets `policy.draft = "all"`
        (ADR-34.2.11.4): read from the Default branch's commit, never from the working tree; None otherwise, and where
        no configuration is readable, whose readers refuse before any write."""
        try:
            state = self.desired()
        except TesseraError:
            return None
        return state.default_branch if state.draft_all else None

    def _shared(self, location: str, next_action: str = movesfile.MEANT_NEXT) -> None:
        """Refuse `E-DRAFT-SHARED` at `location` before a command of a drafting tree writes anything (ADR-34.2.9): its
        own act would write a Ledger or a ref of the remote. `next_action`, the command as typed without `--now`,
        drafted, else the words that tell its reader to stop (ADR-34.2.11.6)."""
        drafting = self._drafting()
        if drafting is not None:
            raise movesfile.shared_refusal(location, drafting, next_action)

    def _drafts_every_act(self, state: DesiredState) -> bool:
        """Whether the working tree drafts every act (ADR-34.2.11): its Default branch sets `policy.draft = "all"`, or
        the line `drafting`, which `tessr draft start` writes, stands in its Moves file or in `HEAD`'s
        (ADR-34.2.11.3)."""
        return movesfile.worktree_drafting(self.git, state.default_branch if state.draft_all else None).on

    def draft_start(self) -> dict[str, Any]:
        """`tessr draft start` (ADR-34.2.9): the line `drafting` written at the head of the working tree's Moves file,
        so every act of the tree is drafted until the line goes; a file that holds it already is unchanged. No Ledger
        is written and no remote read. The paths written, and whether the line was there. Under `policy.draft = "all"`
        it writes nothing, `"policy"`: every tree drafts already, and a line would add a refusal at the landing and no
        protection (ADR-34.2.11.4). Refused `E-MOVES-DRAFTING`
        on the Default branch, whose tree never holds the line; with `HEAD` detached it writes the line, as on a
        branch."""
        if self._policy() is not None:
            return {"written": [], "drafting": True, "already": True, "policy": True}
        branch = self.desired().default_branch
        if self._checked_out() == branch:
            raise fail("E-MOVES-DRAFTING", "tessr draft start", f"{branch} is the default branch, whose tree never "
                       "holds the line \"drafting\"", f"a branch other than {branch}", branch,
                       "to draft on a branch of your own: git switch -c <branch> && tessr draft start")
        data = ownfiles.held(self.worktree, movesfile.MOVES_FILE)
        after = movesfile.drafting_head(data)
        if after == (data or b""):
            return {"written": [], "drafting": True, "already": True, "next": self._start_next()}
        written = [movesfile.MOVES_FILE, *self._write_moves(data, after)]
        return {"written": written, "drafting": True, "already": False, "next": self._start_next()}

    def _start_next(self) -> str | None:
        """The `next` of `tessr draft start` (ADR-34.2.11.7): while `HEAD`'s tree does not hold the line, the commit of
        `.tessera/moves`, and of `.tessera/.gitattributes` while git reports it untracked or changed, under `Draft
        every act`, so that the mode is a fact of the branch; None once `HEAD`'s tree holds it."""
        if movesfile.head_line(self.git) is not None:
            return None
        dirty = self._dirty([movesfile.MOVES_FILE, movesfile.ATTRIBUTES_FILE])
        paths = [path for path in (movesfile.MOVES_FILE, movesfile.ATTRIBUTES_FILE) if path in dirty]
        index = landings.changes(self.git)
        return landings.after_operation(index, landings.commit(START_COMMIT, paths, index)) if paths else None

    def _drafted_adoption(self, state: DesiredState, paths: list[str]) -> dict[str, Any]:
        """An adoption in a tree that drafts every act (ADR-34.2.9): one `adopt` line per unregistered candidate the
        paths name, a folder's in order (`adopt_provisional`); a declaring row's names, read as drafted names, write
        nothing."""
        names = state.names
        if names is not None and all(names.declares_in(path.partition("#")[0]) for path in paths):
            reading = self._worktree_reading()
            head = checking.names_head(self.git, state, self.allocator(state).local_view())
            judged = naming_rows.judge_names(self.git, reading.judging, head, reading.tree, self.index)
            members, bound = [], {name.name for name in head.names}
            for path in paths:
                file, _, written = path.partition("#")
                members += [f"{row.path}#{naming_rows.name_key(row.names[0].name, state.slugs)}" for row in judged.rows
                            if row.registry is None and row.path == file
                            and (not written or any(declared.name == written for declared in row.names))
                            and bound.isdisjoint(declared.name for declared in row.names)]
            held = {member for _, _, member in movesfile.read(reading.tree, state.as_declared).named_drafts}
            lines = [self._name_draft(names, member) for member in dict.fromkeys(members) if member not in held]
            return {"provisional": True, "lines": lines, "names": list(paths)}
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        judgements = self._judge(state, self._view(state), tree)
        changes = checking.names_changed(self.git, self.index, state, judgements)
        plans, withheld = adoption.plan_adoption(state, tree, judgements, [path.strip("/") for path in paths], {},
                                                 changes)
        members = [candidate.path for plan in plans.values() for candidate in plan.candidates
                   if checking.adoptable(state, judgements, candidate.path, changes) is not None]
        drafted = self.adopt_provisional(members, False)
        return {**drafted, **adoption.withheld_json(withheld)}

    def adopt_provisional(self, paths: list[str], plan_only: bool) -> dict[str, Any]:
        """`tessr adopt --provisional <path>[#<key>]…` (ADR-34.2.9): append one line per path to the working
        tree's moves file, in the order given, `draft<TAB><Provisional id><TAB><path>`, its id allocated as a draft's,
        and grant nothing; `tessr sync` adopts each in its turn and records its id in the Ledger's `map`. A path a line
        names already writes none. Each path names one
        unregistered candidate, file or row, of the working tree, refused as `adopt` refuses it otherwise; no ledger is
        written and no remote read. `holds`, the number that the name of each holds and the declaration does not read."""
        if plan_only:
            raise fail("E-CLI-USAGE", "--provisional", "a provisional adoption writes its lines and grants nothing, so it "
                       "has no plan", "--provisional or --plan", "both", "drop --plan; to see the grants: tessr sync --plan")
        state = self.desired()
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        heads = self._view(state)
        judgements = self._judge(state, heads, tree)
        members = [path.strip("/") for path in paths]
        changes = checking.names_changed(self.git, self.index, state, judgements)
        adoption.plan_adoption(state, tree, judgements, members, {}, changes)
        for member in members:
            if checking.adoptable(state, judgements, member, changes) is None:
                raise fail("E-CLI-USAGE", member, "an adopt line names one unregistered file or row",
                           "a candidate file, or <file>#<key> for a row", member,
                           "name each file or row to adopt, not a directory or a whole file")
        held = {member for _, _, member in movesfile.read(tree, state.as_declared).named_drafts}
        lines, holds = [], {}
        for member in members:
            if member in held:
                continue
            registry = adoption.owning_registry(state, member)
            provisional = f"{registry.prefix}-draft-{self.runtime.clone_id()[:6]}-{self.runtime.next_provisional()}"
            lines.append(movesfile.named_draft_line(provisional, member).rstrip("\n"))
            unread = registry.unread(member)
            if unread is not None:
                holds[member] = unread
        self._append_moves([line + "\n" for line in lines])
        return {"provisional": True, "lines": lines, **({"holds": holds} if holds else {})}

    def adopt_staged(self, index_file: str | None) -> dict[str, Any]:
        """The commit hook's adoption, the first step of `tessr system pre-commit`: with the desired state's
        `policy.adopt_on_commit` true, adopt in one `adopt` every candidate `check` would refuse unregistered in
        the staged tree (`index_file`: the index the commit records) but those an existing entry may own, each listed
        under `withheld` with no ledger row written for it (ADR-5.2, AC-30), and every candidate of a registry whose
        `storage` table the commit changes, withheld until that change lands (`_storage_in_flight`, ADR-8.2);
        otherwise write nothing. The policy is never
        read from the staged configuration: a branch cannot grant itself the consent. During a schema bump the
        consent is absent: a desired state of another schema is never read for it, so nothing converges; and
        while the default branch holds no configuration, or one refused, which a commit lands, or while the working tree
        locates it otherwise, as a move between Local mode and a remote does (ADR-8.2): an adoption writes a Ledger, a
        side effect that waits for that commit to land. A commit that holds no configuration while none has landed
        (`_unjudged`) is answered `unjudged`, before anything is read: the hook then exits 0 and prints nothing but
        `offline`. In a staged tree that drafts every act (ADR-34.2.9) it adopts nothing, whatever the policy says: an
        adoption is a grant in the shared Ledger, and such a tree makes none. It claims no number that landed above a
        Ledger's counter, which a person claims (ADR-2.2): an adoption there is refused. Read as the hook reads (`config.hook_reading`): `offline`, when present, the remotes it read as
        cloned, empty, since they do not answer, which the hook names in its notice (ADR-26.2.3)."""
        with hook_reading() as reading:
            out = self._adopt_staged(index_file)
        return {**out, "offline": sorted(reading.offline)} if reading.offline else out

    def _adopt_staged(self, index_file: str | None) -> dict[str, Any]:
        if index_file is not None and not os.path.isabs(index_file):
            raise fail("E-CLI-USAGE", "GIT_INDEX_FILE", "an index file is named by absolute path",
                       "an absolute index path", index_file, "run it from the commit hook, which names the index by absolute path: tessr system pre-commit")
        if self._unjudged(index_file):
            return {"plan": False, "policy": False, "registries": [], "unjudged": True}
        if bump_in_flight(self.git) is not None:
            return {"plan": False, "policy": False, "registries": []}
        try:
            state = self.desired()
        except (DesiredAbsent, DesiredRefused, DesiredElsewhere):
            return {"plan": False, "policy": False, "registries": []}
        if not state.adopt_on_commit:
            return {"plan": False, "policy": False, "registries": []}
        staged = IndexTree(self.git.with_index(index_file), STAGED, head_commit(self.git))
        if state.draft_all or movesfile.drafting_of(self.git, staged.read(movesfile.MOVES_FILE)).on:
            return {"plan": False, "policy": False, "registries": [], "drafting": True}
        _, fetched = self._converge(state, apply=True)
        state = self._reading(state, fetched)
        heads = self._projected(state, fetched)
        git = self.git.with_index(index_file)
        tree = IndexTree(git, STAGED, head_commit(git))
        tree.prepare(state.registries.values())
        judgements = judge_all(git, state.registries, heads, tree, self.index, state.coordinate)
        plans, withheld = adoption.plan_unregistered(state, tree, judgements,
                                                     self._storage_in_flight(state, git, tree, heads),
                                                     self._moved_documents(state, judgements))
        missing = frozenset(key for key in plans if key not in fetched)
        if missing:
            self._converge(state, apply=True, fetched=True, starting=missing)
        self._refuse_floors(state, [state.registries[key] for key in sorted(plans)], fetched)
        _, landed_above = self.allocator(state).next_refused(set(plans) - missing, fetched)
        if landed_above:
            raise landed_above[min(landed_above)]
        out: dict[str, Any] = {"plan": False, "policy": True,
                               "registries": self._record_adoption(state, plans, heads, False), **self._passed_over(state)}
        return {**out, **adoption.withheld_json(withheld)}

    def _unlanded(self) -> bool:
        """Whether the default branch, located as every command locates it, holds no configuration or has no commit
        yet (ADR-26.2.3, ADR-8.2); False when it cannot be located, a refusal of its own."""
        try:
            _, commit, _, _ = locate_coordinate(self.git)
        except DesiredAbsent:
            return True
        except TesseraError:
            return False
        return self._unconfigured(commit)

    def _unconfigured(self, commit: str | None) -> bool:
        """Whether `commit`, None for no commit yet, holds no configuration."""
        label = f"{commit}:{REGISTRIES_FILE}"
        return commit is None or self.git.read_paths([label])[label] is None

    def _unjudged(self, index_file: str | None) -> bool:
        """Whether a commit gives the hook nothing to judge (ADR-8.2): the staged tree, the index `index_file` names,
        holds no configuration file, and the default branch, located (`_landed_defaults`), holds none or has no commit
        yet. Another branch of the clone is no evidence either way. A default branch that cannot be located refuses the
        commit, and one holding a configuration refuses a commit on a branch that never held one, its `next:` the
        merge that brings it; a commit whose `HEAD` holds a configuration, one that removes it, is judged."""
        if self.git.with_index(index_file).check("ls-files", "--cached", "--", REGISTRIES_FILE).stdout:
            return False
        head = self.git.resolve("HEAD")
        if head is not None and self.git.read_paths([f"{head}:{REGISTRIES_FILE}"])[f"{head}:{REGISTRIES_FILE}"]:
            return False
        landed = self._landed_defaults()
        if not landed:
            return True
        shown, ref = landed[0]
        raise fail("E-CONFIG-SOURCE", REGISTRIES_FILE, f"the default branch {shown} holds a configuration, and this "
                   "branch never held one", "the configuration the default branch holds", "none in the staged tree",
                   f"git merge {operand(shown)}")

    def _landed_defaults(self) -> list[tuple[str, str]]:
        """The default branches a commit's hook reads, located, that hold a configuration, each as a merge names it and
        by its ref (ADR-8.2): with a configuration in the working tree, else in `HEAD`, the one every command locates;
        with none, in a clone with a remote, the branch each remote's `HEAD` record names; in Local mode, the branches
        `project.default_branch` names in the configurations at the local tips, a remote beside it or not, so a remote
        added and never fetched hides no Local-mode landing. A remote the clone records no ref of, and no `HEAD` record,
        cloned empty (`_cloned_empty`), is a default branch with no commit yet. A remote whose default branch cannot be
        located refuses (`_unlocated`), a `HEAD` record naming a branch the clone no longer holds among them."""
        declared = ownfiles.is_file(self.worktree, REGISTRIES_FILE)
        named = None if declared else head_pointers(self.git)
        if declared or named is not None:
            try:
                ref, commit, branch, remote = locate_coordinate(self.git, named)
            except DesiredAbsent:
                return []
            except TesseraError:
                remote = (named or worktree_pointers(self.git))[1]
                if not remote or self._cloned_empty(checked_remote(self.git, remote)):
                    return []  # Local mode's branch not created yet, or a remote cloned empty: nothing has landed
                raise self._unlocated(remote) from None
            targets = [(f"{remote}/{branch}" if remote else branch, ref)]
        else:
            remotes = self.git.remotes()
            targets = []
            for remote in remotes:
                if self._cloned_empty(remote):
                    continue
                record = self.git.run("symbolic-ref", "--quiet", head_ref(remote))
                target = record.name if record.returncode == 0 else ""
                if not target.startswith(f"refs/remotes/{remote}/") or self.git.resolve(target) is None:
                    raise self._unlocated(remote)
                targets.append((target[len("refs/remotes/"):], target))
            tips = self.git.refs("refs/heads/")
            read = self.git.read_paths([f"{oid}:{REGISTRIES_FILE}" for oid in tips.values()])
            branches = set()
            for data in read.values():
                try:
                    project = toml.loads(data.decode("utf-8")).get("project", {}) if data is not None else {}
                except (UnicodeDecodeError, toml.TOMLDecodeError):
                    continue
                if isinstance(project, dict) and isinstance(project.get("default_branch"), str):
                    branches.add(project["default_branch"])
            targets += [(branch, f"refs/heads/{branch}") for branch in sorted(branches)
                        if f"refs/heads/{branch}" in tips]
        commits = {ref: self.git.resolve(ref) for _, ref in targets}
        specs = {ref: f"{commit}:{REGISTRIES_FILE}" for ref, commit in commits.items() if commit is not None}
        read = self.git.read_paths(list(specs.values()))
        return [(shown, ref) for shown, ref in targets if ref in specs and read[specs[ref]] is not None]

    def _cloned_empty(self, remote: str) -> bool:
        """Whether `remote` is empty (ADR-8.2, ADR-26.2.3): the clone records no ref of it and no `HEAD` record of it,
        and asked, it answers that it holds no branch (`config.ask_remote`). One that holds branches, or does not
        answer, refuses the commit with that answer's `next:` (`config.unfetched_refusal`); a `HEAD` record naming a
        branch the clone does not hold, after a prune, is no empty remote."""
        if self.git.refs(f"refs/remotes/{remote}/") or \
                self.git.run("symbolic-ref", "--quiet", head_ref(remote)).returncode == 0:
            return False
        if remote_empty(self.git, remote):
            return True
        raise unfetched_refusal(self.git, remote)

    def _unlocated(self, remote: str) -> TesseraError:
        """`E-CONFIG-SOURCE` at the remote's `HEAD` record when the hook cannot locate its default branch (ADR-8.2): no
        record, or one naming a branch the clone does not hold, as a single-branch, a shallow or a tag-only clone leaves
        it; its `next:` the fetch and the record, with the refspec that brings every branch first when the remote's
        fetch refspecs do not cover `refs/heads/*` (`config.fetch_and_record_next`)."""
        return fail("E-CONFIG-SOURCE", head_ref(remote), f"the clone records no default branch for remote {remote}, so "
                    "the hook cannot tell whether Tessera has landed", f"a HEAD record of {remote} naming a branch "
                    "this clone holds", "none, or one naming a branch this clone does not hold",
                    fetch_and_record_next(self.git, remote))

    def _storage_in_flight(self, state: DesiredState, git: Git, tree: IndexTree,
                           heads: dict[str, ledger.LedgerHead | None]) -> dict[str, list[str]]:
        """For each registry, by key, declared by the Desired state and by the configuration the commit records, whose
        `storage` table the two declare otherwise (ADR-8.2), the candidates that configuration gives it in the staged
        `tree`, read through `git`: the hook's adoption withholds them with the Desired state's own, as `tessr adopt`
        refuses them `E-ADOPT-CONFIG`. A staged configuration that does not parse changes nothing here, and one that
        does not validate gives no candidate: `check` refuses the commit for it."""
        staged = tree.read_many([REGISTRIES_FILE])[REGISTRIES_FILE]
        if staged is None:
            return {}
        try:
            written = toml.loads(staged.decode("utf-8"))
        except (UnicodeDecodeError, toml.TOMLDecodeError):
            return {}
        desired = checking.plain_config(self.git, state.coordinate)[REGISTRIES_FILE]
        declared = written.get("registries")
        changed = [key for key in sorted(state.registries) if isinstance(declared, dict) and key in declared
                   and adoption.storage_changes(desired, written, [key])]
        if not changed:
            return {}
        documents, diagnostics = validate_documents({REGISTRIES_FILE: staged}, format_context(self.git))
        if diagnostics:
            return {key: [] for key in changed}
        committed = state_from(documents, None, staged)
        moving = replace(committed, registries={key: committed.registries[key] for key in changed})
        tree.prepare(moving.registries.values())
        judgements = {key: judge(git, registry, heads[key], tree, self.index, state.coordinate)
                      for key, registry in moving.registries.items()}
        return adoption.unregistered_candidates(moving, judgements)

    def _record_adoption(self, state: DesiredState, plans: dict[str, adoption.AdoptionPlan],
                         heads: dict[str, ledger.LedgerHead | None], plan_only: bool,
                         created: dict[str, tuple[ledger.Row, ...]] | None = None,
                         converged: frozenset[str] = frozenset(),
                         skipped: dict[str, list[tuple[int, int]]] | None = None) -> list[dict[str, Any]]:
        """One ledger commit per registry, pushed in one push, each registry landing or not on its own read-back
        (`Allocator.write`, ADR-2.2, *One push for several ledgers*; ADR-5.2), a refusal after a landing in part naming
        each registry that landed, with its ids, and each that did not; reports in registry-key order; for a plan,
        the rows against `heads`. A registry
        whose ledger this invocation's convergence creates (`created`, its rows) reports them first, each with
        `"at": "creation"`, or `"at": "convergence"` for one of `converged`, a Ledger that had granted no number
        whose projection this convergence wrote (ADR-8.2), a registry with no assignment of its own included. On a plan, an assignment
        stating a number above the counter of this clone's ledger view carries `"above_view"`, that counter: the plan
        never fetches, so it cannot tell a number granted since from one written by hand (AC-219), and it refuses none
        below a number that landed, but in Local mode. An
        assignment whose name is dated carries `"dated": true`: its name states no number (ADR-4.2, ADR-5.2); one whose
        name holds a number that the declaration does not read carries it, `"holds"` (`Registry.unread`, ADR-5.2). A report
        whose acts move the counter past numbers no row holds lists them under `"skipped"` (`converge.skipped_json`,
        ADR-5.2): those of the creation, `skipped` by registry key, then those of its assignments, above the counter
        of the head they are computed against."""
        allocator = self.allocator(state)
        created = created or {}
        skipped = skipped or {}
        reports = []

        def skips(registry: Registry, runs: list[tuple[int, int]]) -> dict[str, Any]:
            listed = [*skipped.get(registry.key, ()), *runs]
            return {"skipped": converge.skipped_json(registry, listed)} if listed else {}

        computes = {}
        landed: dict[str, tuple[list[ledger.Row], str | None, int, tuple[Stepped, ...]]] = {}
        if not plan_only:
            day = allocator.today()
            for key in sorted(plans, key=lambda key: key.encode("utf-8")):
                registry = state.registries[key]
                computes[key] = partial(self._adoption_commit, allocator, registry, plans[key], day,
                                        self._drafted_locators(state, registry))
        if computes:
            allocator.gives()
            written = allocator.write(computes, ids=lambda key, result: [state.registries[key].entry_id(row.number)
                                                                         for row in result[0]])
            landed = {key: result for key, (result, _) in written.items()}
        for key in sorted({*plans, *(key for key, rows in created.items() if rows)}, key=lambda key: key.encode("utf-8")):
            registry = state.registries[key]
            creation = [{"id": registry.entry_id(row.number), "number": row.number,
                         "path": registry.repo_path(row.locator), "at": "convergence" if key in converged else "creation"}
                        for row in created.get(key, ())]
            if key not in plans:
                reports.append({"registry": key, "ledger": heads[key].commit or None, "adopted": creation,
                                **skips(registry, [])})
                continue
            plan = plans[key]
            above: dict[int, int] = {}
            if plan_only:
                held = allocator.floors(allocator.listed()).get(registry.prefix)
                counted, heads_held = allocator.counter(registry, heads[key]), _stating(allocator, registry, plan.candidates, heads[key])
                rows = plan.assign(heads[key], partial(allocator.numbers, registry, heads[key]), held.counter if held is not None else None, held=heads_held,
                                   **self._whose(allocator, registry, heads[key]))
                passed = allocator.passed(registry, heads[key], [row.number for row in rows if row.number not in plan.claimed],
                                          plan.start(counted))
                stepped = allocator.runs(registry, heads[key], passed)
                refused = None if self._drafting() is not None or not state.local_mode else allocator.landed_refusal(
                    key, heads[key], Given({row.number: row.locator for row in rows}, plan.claimed, passed=passed))
                if refused is not None:
                    raise refused
                ledger_at, counter_at = heads[key].commit or None, allocator.counter(registry, heads[key])
                for candidate in plan.candidates:
                    counter = above_view(state, heads[key], candidate.number)
                    if counter is not None:
                        above[candidate.number] = counter
            else:
                rows, ledger_at, counter_at, stepped = landed[key]
            self._step_over(registry, stepped)
            reports.append({"registry": key, "ledger": ledger_at,
                            "adopted": creation + [{"id": registry.entry_id(row.number), "number": row.number,
                                                    "path": registry.repo_path(row.locator),
                                                    **({"above_view": above[row.number]} if row.number in above else {}),
                                                    **_name_said(registry, row.locator)}
                                                   for row in rows],
                            **skips(registry, converge.skipped_runs(counter_at, [
                                *(row.number for row in rows),
                                *(number for run in stepped for number in range(run.first, run.last + 1))]))})
        return reports

    def _whose(self, allocator: Allocator, registry: Registry, head: ledger.LedgerHead | None) -> dict[str, Any]:
        """What says whose number a document states, for `AdoptionPlan.assign` on `head`: the removed document that each number
        belongs to, and the titles that a held head gave its numbers under. Refused in a clone that lacks a part of the
        history that tells the first (`Allocator.whole`)."""
        allocator.whole(registry.key)
        return {"removal": partial(allocator.landings.removal, registry.key, head),
                "titles": lambda commit: given_titles(self.git, self.index, registry, commit)}

    def _adoption_commit(self, allocator: Allocator, registry: Registry, plan: adoption.AdoptionPlan, day: str,
                         drafted: dict[str, str], head: ledger.LedgerHead
                         ) -> tuple[ledger.BuiltCommit | None, tuple[list[ledger.Row], str, int, tuple[Stepped, ...]]]:
        """The commit adopting `plan`'s candidates of `registry` on `head` (`_record_adoption`): their rows, assigned
        on that head, a drafted adoption's grant recorded in the `map` (`drafted`, its Provisional id by locator); and
        the rows, the head, the counter they were counted from and the runs they step over. The floor is read on each attempt, as the counter is."""
        held, kept = allocator.floors(allocator.listed()).get(registry.prefix), allocator.kept(head)
        plan = replace(plan, candidates=[candidate for candidate in plan.candidates if candidate.locator not in kept])
        counted, heads_held = allocator.counter(registry, head), _stating(allocator, registry, plan.candidates, head)
        rows = plan.assign(head, partial(allocator.numbers, registry, head), held.counter if held is not None else None, held=heads_held,
                           **self._whose(allocator, registry, head))
        passed = allocator.passed(registry, head, [row.number for row in rows if row.number not in plan.claimed],
                                  plan.start(counted))
        given = sorted([*rows, *(row for row in head.rows if row.number in kept.values())], key=lambda row: row.number)
        if not rows:
            return None, (given, head.commit, counted, ())
        numbers = [row.number for row in rows]
        granted = tuple((drafted[row.locator], registry.entry_id(row.number)) for row in rows if row.locator in drafted)
        built = allocator.child(head, max([head.counter, *numbers]), ledger.with_rows(head, rows),
                                ledger.adopt_op(numbers, plan.titles(rows), head), f"Adopt {len(rows)} in {registry.key}\n",
                                dates={number: day for number in numbers}, drafts=(*head.drafts, *granted) if granted else None,
                                claimed=plan.claimed, taken=partial(plan.refused_place, head))
        return built, (given, head.commit, counted, allocator.runs(registry, head, passed))

    def _planned_start(self, state: DesiredState, keys: list[str]) -> None:
        """Refuse a plan that writes in the ledgers `keys` where its command is refused for want of a word
        (`converge.require_word`), one of them missing from this clone's view; a tree that drafts writes in none, so its
        plan is a draft's, as beside a Ledger (ADR-34.2.9). In Remote mode the view may be older than the Ledger, so the remote
        is asked (`Allocator.held_remotely`)."""
        if self._drafting() is not None:
            return
        allocator = self.allocator(state)
        view, own = allocator.local_view(), {} if state.local_mode else allocator.own_refs()
        waiting, unpublished = allocator.own_ledgers(own)
        missing = [key for key in keys if key not in view and key not in waiting]
        if missing and not state.local_mode:
            copied = allocator.copies().keys() | unpublished.keys()
            there = allocator.held_remotely(missing) - copied
            missing = [key for key in missing if key not in there]
        refused = converge.copy_refusals(allocator, state, view, own, missing, fetched=gitio.reads_overlaid())
        for key in missing:
            if key in refused:
                raise refused[key]
        if missing:
            converge.require_word(self.git, self.index, state, allocator, missing, self._starting(state, frozenset(missing)))

    def _planned_names_start(self, state: DesiredState, plan_only: bool) -> None:
        """`_planned_start` for the plan of an adoption of names, whose creation a sync's plan asks for itself."""
        if plan_only and state.names is not None:
            self._planned_start(state, [state.names.key])

    def _projected(self, state: DesiredState, refs: dict[str, str]) -> dict[str, ledger.LedgerHead | None]:
        """Each declared Registry's Ledger head among `refs`, and for one that is missing its initialisation's: what a
        command that writes in other registries judges the tree against while that one waits (ADR-2.2, ADR-8.2)."""
        return {key: head if head is not None else self._simulated_initial(state, state.registries[key])
                for key, head in self._heads(state, refs).items()}

    def _simulated_initial(self, state: DesiredState, registry: Registry) -> ledger.LedgerHead:
        """For a plan, a registry without a ledger: the head convergence would create, from the default branch's
        commit."""
        return self._simulated_first(state, registry).head()

    def _simulated_first(self, state: DesiredState, registry: Registry) -> converge.Initial:
        """For a plan, a registry without a ledger: the initial commit convergence would write, from the default
        branch's commit, written nowhere."""
        floor = self.allocator(state).floor_counter(registry.prefix)
        return converge.initial(self.git, self.index, registry, CommitTree(self.git, DEFAULT, state.coordinate), floor,
                                state.coordinate, state.horizon, branch=state.default_branch)

    def relink(self, entry_id: str, path: str, now: bool = False) -> dict[str, Any]:
        """`tessr relink <id> <path>` (ADR-5.2): this unregistered file or row IS that unbound or pending entry,
        stated by the line `relink\t<id>\t<path>` appended to the working tree's moves file, which travels with its
        branch; no ledger is written and no remote is needed, and `sync` records the line once it is on the default
        branch. The working tree is read by the configuration `check` judges it by (`_here`), and the id as it declares
        its prefix, else as the Default branch does, so a line `check` prints runs while a change of prefix has not
        landed. An id typed in a former prefix is refused with its rewrite, as `resolve`'s argument is; a line of the
        moves file that relinks the entry elsewhere refuses `E-MOVES-CONFLICT` before any write.

        `--now` (ADR-34.2.9) records the new locator in one Ledger commit, `relink <n>`, and writes no line, once the
        convergence has recorded what the Default branch's tree drafts; it is refused `E-RELINK-BOUND` at the Entry's
        recorded place, where another document or another title stands (ADR-5.2), and while the
        Default branch's tree binds the Entry at its recorded locator, since the Default branch would then hold the
        Entry pending and its file unregistered (`_relink_bound`). An Entry the Default branch holds pending is
        recorded at once. So is one that this tree binds, where the Default branch's tree states its number in the
        document at `path` and not at the recorded locator: the number goes to the document that landed (ADR-2.2,
        `converge.landed_instead`). No line of the moves file can state that, so a drafting tree is sent to its
        validation."""
        if not is_utf8(path):
            raise fail("E-RELINK-TARGET", path, f"the target cannot become {entry_id}",
                       "a file whose name is UTF-8", unportable(path), "rename the file, then relink it to its new name")
        state = self.desired()
        if now:
            self._shared("--now", self._relink_drafted(state, entry_id, path))
        here = self._here(state)
        entry_id = _spelled(entry_id, (here, state), state if now else here)
        state = state if now else here
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        heads = self._as_drafted(state, self._view(state), tree)
        former = resolution.former_refusal(state, entry_id, "relink", lambda: drafts.granted_all(state, heads),
                                           f" {file_operand(path)}")
        if former is not None:
            raise former
        registry, number = self._entry(state, entry_id)
        identifier = registry.entry_id(number)
        held = movesfile.read(tree, state.as_declared)
        recorded = checking.recorded_locators(state, heads)
        place = declared_place(registry, path)
        judgement = judge(self.git, registry, heads[registry.key], tree, self.index, state.coordinate)
        named_at = [(line, elsewhere) for line, named, elsewhere in held.relink_lines
                    if named == identifier and line.number not in judgement.old_lines]
        clash = next(((line, elsewhere) for line, elsewhere in named_at
                      if elsewhere not in (place, recorded(identifier))), None)
        if clash is not None:
            raise TesseraError(movesfile.relink_refused(clash[0].number, identifier, clash[1], path))
        entry = judgement.entries.get(number)
        if entry is not None and entry.state == SHALLOW:
            raise TesseraError(shallow_error(entry.entry_id, f"the state of {entry.entry_id}", judgement.shallow_reason))
        given_back = now and entry is not None and path != entry.member and converge.landed_instead(
            self.git, self.index, state, registry, entry.row, path)
        line = movesfile.relink_line(identifier, path)
        result = {"id": identifier, "path": path, "line": line.rstrip("\n")}
        if not now and entry is not None and entry.state == RELINKED and entry.member == path:
            return {**result, "previous": registry.repo_path(entry.row.locator)}
        names = changed_names(self.git, self.index, judgement, state.coordinate, state.default_ref)
        needed = names.needs(number, path)
        retitled = [item for item in judgement.retitled if item.number == number and item.member == path]
        if now and place == recorded(identifier) and (retitled or path in judgement.seconds or entry.state == RELINKED):
            raise fail("E-RELINK-BOUND", identifier, f"{path} is the recorded place of {identifier}, and the document there "
                       "has another title, so a text that no review has seen would have the number",
                       "the relink drafted, its line landed with the document", f"{identifier} at {path}",
                       _relink_drafted_next(identifier, path))
        retitled = any(item.again for item in retitled)
        if not (names.accepts(number, path) and (needed or not now)) and not (retitled and not now) \
                and not (now and entry is not None and entry.state == RELINKED and entry.member == path):
            adoption.relink_check(registry, judgement, number, path, given_back, names)
        if not now and names.left_before(number, path):
            raise fail("E-RELINK-TARGET", path, f"the target cannot become {identifier}", f"a file whose text or title the "
                       f"Ledger records for {identifier}, which was at this path before", "a file it does not know",
                       names.renamed(path))
        previous = registry.repo_path(entry.row.locator)
        if not now:
            if place not in (elsewhere for _, elsewhere in named_at):
                self._append_moves([line])
            return {**result, "previous": previous}
        if needed or not given_back:
            self._relink_bound(state, registry, heads[registry.key], number, path, needed)
        self._converge(state, apply=True, named=frozenset({registry.key}))
        allocator = self.allocator(state)

        def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit | None, ledger.Row]:
            judged = judge(self.git, registry, head, tree, self.index, state.coordinate)
            held = judged.entries.get(number)
            if not (held is not None and held.state == RELINKED and held.member == path):
                adoption.relink_check(registry, judged, number, path, given_back)
            if registry.is_file:
                key = registry.locator(path)[len(rowform.LOCATOR_MARK):]
                found = judged.rows.find(key)
                row = ledger.Row(number, ledger.ACTIVE, rowform.LOCATOR_MARK + key,
                                 self.git.object_oid("blob", judged.data[found.start:found.end]))
            else:
                row = ledger.Row(number, ledger.ACTIVE, registry.locator(path), tree.blobs([path])[path])
            built = allocator.child(head, head.counter, ledger.with_rows(head, [row]), f"relink {number}\n",
                                    f"Relink {identifier}\n")
            return built, row

        _, _ = allocator.write({registry.key: compute})[registry.key]
        return {**result, "previous": previous, "recorded": True}

    def _relink_drafted(self, state: DesiredState, entry_id: str, path: str) -> str:
        """What a drafting tree runs in place of `tessr relink <id> <path> --now`: the relink drafted, or its validation
        where the relink gives a number back to the document that landed, after which that command runs (ADR-2.2)."""
        registry = adoption.owning_registry(state, path)
        number = registry.id_number(entry_id) if registry is not None else None
        head = self._view(state).get(registry.key) if number is not None else None
        row = head.row(number) if head is not None else None
        if row is not None and converge.landed_instead(self.git, self.index, state, registry, row, path):
            return STOP_PLAN
        return suggested("tessr relink", [entry_id, path])

    def _relink_bound(self, state: DesiredState, registry: Registry, head: ledger.LedgerHead | None, number: int,
                      path: str, needed: bool = False) -> None:
        """`E-RELINK-BOUND` (ADR-34.2.9): the Default branch's tree binds the Entry `number` at its recorded locator,
        so `tessr relink --now` would leave that branch with a pending Entry and its file unregistered. Its `next:`
        is the command without `--now`, the relink drafted, whose line lands with the move. A line that a change of
        names needs (`needed`) is refused too where that tree binds the Entry nowhere: a locator recorded alone would
        give two entries one file."""
        if state.coordinate is None or head is None or head.row(number) is None:
            return
        judged = judge(self.git, registry, head, CommitTree(self.git, DEFAULT, state.coordinate), self.index)
        entry = judged.entries.get(number)
        identifier = registry.entry_id(number)
        relinked = _relink_drafted_next(identifier, path)
        if needed and (entry is None or entry.state != BOUND):
            raise fail("E-RELINK-BOUND", identifier, f"names changed hands, so a locator of {identifier} recorded now "
                       "would stand without the others'", "the relink drafted, its line landed with the others",
                       f"{identifier} at {path}", relinked)
        if entry is None or entry.state != BOUND:
            return
        at = registry.repo_path(head.row(number).locator)
        raise fail("E-RELINK-BOUND", identifier, f"{state.default_ref} binds {identifier} at {at}, so a locator "
                   "recorded now would leave it pending there", f"an Entry {state.default_ref} binds at no file, or "
                   "the relink drafted", f"{identifier} bound at {at}", relinked)

    def retire(self, entry_id: str, reason: str, by: str | None = None, release: bool = False,
               plan_only: bool = False, force: bool = False, now: bool = False) -> dict[str, Any]:
        """`tessr retire <id> [--by <address>] [--reason] [--release] [--force] [--plan]`: a tombstone,
        the number never reused, no file touched. It first fetches what `tessr system fetch` fetches (`_fetch_all`; nothing
        in local mode), its plan too, then reads the desired state from the default branch as just fetched; a bare
        retirement, with no `--by`, of an entry that branch's commit binds is refused `E-RETIRE-BOUND` unless `force`
        (`_bound_refusal`, ADR-5.2). `--by` names the successor in the same ledger commit, or, on an entry already retired,
        records its successor, the first or a correction that replaces it, the last one winning; naming the recorded
        successor writes nothing (`"unchanged"`). An entry the working tree's moves file relinks is refused
        `E-RETIRE-STATE`; a `--by` address typed in a former prefix is refused with its rewrite. A global
        entry's retirement retires every active name of it in the same commit, a signed act whose message records each
        name's citations (ADR-23.2.4). With `--release`, a global entry's alone, the same commit also releases
        every name of it the ledger has not released, the names retired before included, and on an entry already
        retired it releases those names alone; it is guarded as the release of each (`_release_refusal`). `--plan`
        writes nothing: it answers what the retire would record, the entry's title, the successor's and the one it
        would replace, and beside `--release` one release plan per name, computed with all of them released at once. A
        global entry's name previews and release plans read the working tree once, under the configuration `check
        --tree worktree` selects (`_worktree_reading`, UGD-7.1); the ledger and the numbers are the desired state's.

        **Drafted by default** (ADR-34.2.9): with no `--now` and no `--plan`, the retirement is refused as above against
        the Ledger as the plan reads it, with the working tree's drafted acts applied (`_worktree_overlay`), and writes
        no Ledger: it appends its line to the working tree's Moves file, `retire<TAB><id><TAB><generation>`, then the
        successor and the reason, or for a release `release-name` lines, one per name (`_draft_acts`), and reads the remote
        as the plan does, moving no ref. `--now` writes the Ledger at once, as built, once the convergence has recorded
        what the Default branch's tree drafts."""
        if now and not plan_only:
            self._shared("--now", _retire_command(operand(entry_id), operand(by) if by is not None else None, reason,
                                                  release, force, False))
        if "\n" in reason or "\r" in reason or len(reason) > REASON_MAX or reason != reason.strip():
            raise fail("E-CLI-USAGE", "--reason", "the reason is not acceptable",
                       f"at most {REASON_MAX} characters, one line, no surrounding whitespace", sent(reason[:40]),
                       "pass a one-line reason")
        state = self.desired()
        if plan_only and now:
            raise fail("E-CLI-USAGE", "--now", "--plan writes nothing and --now writes the ledger at once",
                       "--plan or --now", "both", "plan it first: " + _retire_command(
                           operand(entry_id), operand(by) if by is not None else None, reason, release, force, True))
        command = _retire_command(operand(entry_id), operand(by) if by is not None else None, reason, release, force,
                                  plan_only, now)
        if state.local_mode:
            return self._retire(state, command, entry_id, reason, by, release, plan_only, force, now)
        if not now:
            _, read = self._read_remote(state, command)
            with gitio.overlaid(read):
                return self._retire(self.desired(), command, entry_id, reason, by, release, plan_only, force, now)
        self._fetch_all(state, command)
        return self._retire(self.desired(), command, entry_id, reason, by, release, plan_only, force, now)

    def _retire(self, state: DesiredState, command: str, entry_id: str, reason: str, by: str | None, release: bool,
                plan_only: bool, force: bool, now: bool) -> dict[str, Any]:
        """`retire`'s act, draft or plan on `state`, read after the fetch, or the plan's read of the remote, in remote
        mode; `command`, the retirement as typed, which a refusal's `next:` repeats. A draft and a plan read the head
        with the working tree's drafted acts applied. An id is read as the working tree's configuration declares its
        prefix, else as the Default branch's does (`_here`, ADR-5.2), and a drafted line is spelled as the former; what
        the Default branch's tree and the Ledger hold is judged by the latter."""
        fetched_all = not state.local_mode
        here = self._here(state)
        registry, number = self._retired_entry(state, _spelled(entry_id, (here, state), state))
        by = by and _spelled(by, (here, state), state)
        if release and registry is not state.names:
            raise fail("E-CLI-USAGE", "--release", "a release returns a global entry's names to the language; a "
                       "number is released only by the registry's reset", "the id of a global entry",
                       f"{entry_id}, an entry of {registry.key}",
                       f"retire it without --release, since only a ledger reset releases a registry's numbers: tessr retire {entry_id}")
        if now or not here.declares_ledger(registry.key):
            here = state
        mine = here.names if registry is state.names else here.registries[registry.key]
        identifier = mine.entry_id(number)
        if by is not None:
            former = resolution.former_refusal(state, by, f"retire {operand(entry_id)} --by", after=(
                (f" {flagged('--reason', reason)}" if reason else "") + (" --release" if release else "")
                + (" --force" if force else "") + (" --plan" if plan_only else "")))
            if former is not None:
                raise former
        allocator = self.allocator(state)
        if not now:
            fetched = allocator.local_view()
            viewed = self._worktree_overlay(here, fetched).heads[registry.key]
        else:
            _, fetched = self._converge(state, apply=True, named=frozenset({registry.key}), fetched=fetched_all)
            viewed = allocator.head(registry.key, fetched)
        self._removed_refusal(here, mine, viewed, number)
        self._retirement(mine, viewed, number, by, reason, release)
        if by is None and not force:
            self._bound_refusal(state, registry, viewed, number, identifier, reason, release, plan_only, now)
        heads = allocator.heads(state.ledger_keys(), fetched)
        successor = _spelled(self._successor(state, here, heads, registry, number, by), (state,), here) \
            if by is not None else None
        replaced = ledger.successors(viewed, here.as_declared).get(number) if successor is not None else None
        if replaced == successor and successor is not None:
            return {"id": identifier, "state": ledger.RETIRED, "reason": "", "by": successor, "unchanged": True}
        guards = [refusal for refusal in [self._relinked_refusal(here, identifier, command)] if refusal is not None]
        named = registry is state.names
        retiring = [bound.name for bound in viewed.names if bound.number == number and bound.state == ledger.ACTIVE
                    ] if named and viewed.row(number).state == ledger.ACTIVE else []
        releasing = [bound.name for bound in viewed.names
                     if bound.number == number and bound.state != ledger.RELEASED] if release else []
        if release and not releasing:
            raise fail("E-RETIRE-STATE", identifier, f"{identifier} has no name left to release",
                       "a global entry holding a name the ledger has not released", "every name of it released",
                       "nothing to release: a released name is never released again")
        reading = self._worktree_reading() if retiring or release else None
        if release:
            released = self._release_refusal(registry, viewed, releasing, reading)
            guards += [released] if released is not None else []
            judgement = naming_rows.judge_names(self.git, reading.judging, viewed, reading.tree, self.index)
            with_all = naming.name_set(reading.judging, judgement).adding(releasing)
            held, left = self._name_tables(reading.judging, reading.tree, [with_all, with_all.without(*releasing)])
            previews = naming.preview(self.git, held, retiring)
            coordinate = coordinate_text(checking.stamp(self.git, reading.tree, reading.judging))
            plans = [self._release_plan(reading.judging, judgement, held, left, name, viewed.binding(name).successor,
                                        f"tessr retire {identifier} --release" + (" --force" if force else ""))
                     for name in releasing]
        elif retiring:
            judgement = naming_rows.judge_names(self.git, reading.judging, viewed, reading.tree, self.index)
            previews, coordinate = self._previews(reading.judging, reading.tree, judgement, retiring)
            plans = []
        else:
            previews, coordinate, plans = [], "", []
        result: dict[str, Any] = {"id": identifier, "state": ledger.RETIRED, "reason": reason}
        if retiring:
            result["names"] = [item.to_json() for item in previews]
        if successor is not None:
            result["by"] = successor
        if replaced is not None:
            result["replaces"] = replaced
        if release:
            result["releases"] = [plan for _, plan in plans]
        naming.texts_once([*result.get("names", ()), *result.get("releases", ())])
        if guards and not plan_only:
            raise guards[0]
        if plan_only:
            titles = self._default_titles(state, heads, [address and _spelled(address, (here,), state)
                                                         for address in (identifier, successor, replaced)])
            result.update({"plan": True, "retiring": viewed.row(number).state == ledger.ACTIVE, "title": titles[0],
                           "by_title": titles[1], "replaces_title": titles[2],
                           **({"drafting": True} if self._drafts_every_act(state) else {})})
            form = reading.form if reading is not None else None
            return _with_refusal({**result, "configuration": checking.selected_configuration(self.git, state, form)},
                                 guards[0] if guards else None)
        if not now:
            acts = [(movesfile.RETIRE, identifier, successor or "", reason)] \
                if viewed.row(number).state == ledger.ACTIVE or successor is not None else []
            acts += [(movesfile.RELEASE_NAME, name, "", "") for name in releasing]
            return {**result, "drafted": self._draft_acts(here, fetched, acts)}
        author = self._signer() if retiring or release else ledger.IDENTITY

        def compute(head: ledger.LedgerHead):
            row = self._retirement(registry, head, number, successor, reason, release)
            changed: list[ledger.NameBinding] = []
            acts: list[ledger.Recorded] = []
            record = None
            if row.state == ledger.ACTIVE or successor is not None:
                acts.append(ledger.Recorded(ledger.RETIRE_ACT, str(number), successor or ""))
            if row.state == ledger.ACTIVE:
                rows = ledger.with_rows(head, [ledger.retired(row)])
                op, headline = adoption.retire_op(number, reason), f"Retire {identifier}\n"
                if named:
                    active = [bound.name for bound in head.names
                              if bound.number == number and bound.state == ledger.ACTIVE]
                    if active != retiring:
                        raise fail("E-RETIRE-STATE", identifier, "the entry's names changed in the ledger meanwhile",
                                   ", ".join(f'"{name}"' for name in retiring), ", ".join(f'"{name}"' for name in active),
                                   f"to see the citations of its names, run it again: tessr retire {identifier}")
                    changed, names_op, names_acts = drafted.retired_with(
                        head, number, naming_rows.default_declared(self.git, state, registry))
                    op += names_op
                    acts += names_acts
                    record = _record_lines("retire", previews, coordinate)
            else:
                rows, op = list(head.rows), ""
                headline = f"Release {identifier}\n" if release else f"Supersede {identifier}\n"
            if successor is not None:
                op += ledger.supersede_op(number, successor)
            if release:
                left_now = [bound for bound in head.names if bound.number == number and bound.state != ledger.RELEASED]
                if [bound.name for bound in left_now] != releasing:
                    raise fail("E-RETIRE-STATE", identifier, "the entry's names changed in the ledger meanwhile",
                               ", ".join(f'"{name}"' for name in releasing),
                               ", ".join(f'"{bound.name}"' for bound in left_now),
                               f"plan it again: tessr retire {identifier} --release --plan")
                changed = [ledger.NameBinding(bound.name, number, ledger.RELEASED, bound.successor)
                           for bound in left_now]
                op += "".join(ledger.release_name_op(number, bound.name) for bound in left_now)
                acts += [ledger.Recorded(ledger.RELEASE_NAME_ACT, bound.name) for bound in left_now]
                record = (record or "") + _record_lines("release", [listed for listed, _ in plans], coordinate)
            message = headline + ("\n" + record if record is not None else "")
            names = ledger.with_names(head.names, changed) if named and (retiring or release) else None
            superseded = ledger.with_successor(head.superseded, number, successor) if successor is not None else None
            built = allocator.child(head, head.counter, rows, op, message, superseded=superseded, names=names,
                                    author=author, acts=tuple(acts))
            return built, built.commit

        commit, _ = allocator.write({registry.key: compute})[registry.key]
        return {**result, "ledger": commit} if release else result

    def retire_name(self, name: str, by: str | None, plan_only: bool, release: bool = False,
                    now: bool = False) -> dict[str, Any]:
        """`tessr retire --name "<name>" [--by "<name>" | --release] [--plan]` (ADR-23.2.4): retire one name of
        a global entry, the entry and its number kept; `--by` names its successor, an active name of the entry or a name
        no ledger row binds, which the same signed ledger commit binds to the entry; `--release` records the name, being
        retired or already retired, `released`, refused `E-RETIRE-RELEASE` while the working tree declares it.
        Refused in ADR-23.2.4's order before anything is written (`_name_retirement`); the preview lists the retired
        name's citations in the working tree and a newly bound successor's, a release's plan what each citation of the
        name becomes (`_release_plan`), and the commit's message records their counts. The working tree is read once,
        under the configuration `check --tree worktree` selects (`_worktree_reading`, UGD-7.1), whose line the plan
        prints, with or without `--release`; only the names record comes from the desired state's ledger.

        **Drafted by default** (ADR-34.2.9): with no `--now` and no `--plan`, the retirement or the release is refused
        as above against the names record with the working tree's drafted acts applied, and appends its line to the
        working tree's Moves file, `retire-name<TAB><name><TAB><generation>` with the successor, or
        `release-name<TAB><name><TAB><generation>`, a release of an active name both (`_draft_acts`). A successor no Ledger
        row binds is a grant, bound at once by one signed Ledger commit, as `--now` binds it, before the line is
        written. `--now` writes the Ledger at once, once the convergence has recorded what the Default branch's tree
        drafts."""
        state = self.desired()
        registry = state.names
        if registry is None:
            raise _global_only(state, "--name")
        if by is not None and by == name:
            raise fail("E-CLI-USAGE", "--by", "a name never succeeds itself", f'a successor other than "{name}"',
                       f'"{by}"', f'to name another successor: tessr retire --name {quoted(name)} --by "<another name>"; '
                       f'to name none: tessr retire --name {quoted(name)}')
        if by is not None and release:
            raise fail("E-CLI-USAGE", "--by", "a release names no successor: a released span is never rewritten",
                       "--by or --release, not both", f'--by "{by}" beside --release',
                       f"retire it by {name_in_next(by)} now: tessr retire --name {quoted(name)} --by {quoted(by)}; then "
                       f'release it, once the working tree declares only {name_in_next(by)}: tessr retire --name {quoted(name)} '
                       "--release")
        if plan_only and now:
            raise fail("E-CLI-USAGE", "--now", "--plan writes nothing and --now writes the ledger at once",
                       "--plan or --now", "both", f"plan it first: tessr retire --name {quoted(name)}"
                       + (f" --by {quoted(by)}" if by is not None else "") + (" --release" if release else "")
                       + " --plan")
        if now:
            self._shared("--now", f"tessr retire --name {quoted(name)}" + (f" --by {quoted(by)}" if by is not None else "")
                         + (" --release" if release else ""))
        if plan_only and not state.local_mode:
            _, read = self._read_remote(state, f"tessr retire --name {quoted(name)}"
                                        + (f" --by {quoted(by)}" if by is not None else "")
                                        + (" --release" if release else "") + " --plan")
            with gitio.overlaid(read):
                return self._retire_name(self.desired(), name, by, plan_only, release, now)
        return self._retire_name(state, name, by, plan_only, release, now)

    def _retire_name(self, state: DesiredState, name: str, by: str | None, plan_only: bool, release: bool,
                     now: bool) -> dict[str, Any]:
        """`retire_name`'s act, draft or plan on `state`; a plan's in remote mode is read from the remote, as `retire`'s
        is, so that it is refused as its command would be (ADR-26.2.24.3)."""
        registry = state.names
        if registry is None:
            raise _global_only(state, "--name")
        allocator = self.allocator(state)
        if plan_only:
            heads = None
            viewed = self._worktree_overlay(state, allocator.local_view()).heads[registry.key]
        elif not now:
            heads = allocator.local_view()
            viewed = self._worktree_overlay(state, heads).heads[registry.key]
            if by is not None and viewed.binding(by) is None and self._drafting() is None:
                _, heads = self._converge(state, apply=True, named=frozenset({registry.key}))
                viewed = self._worktree_overlay(state, heads).heads[registry.key]
        else:
            _, heads = self._converge(state, apply=True, named=frozenset({registry.key}))
            viewed = checking.names_head(self.git, state, heads)
        default_binds = self._default_binds(state, registry, viewed)
        number, binding = self._name_retirement(state, registry, viewed, name, by, release, default_binds)
        default = naming_rows.default_declares(self.git, state, registry)
        landed = naming_rows.default_declared(self.git, state, registry)
        retiring = viewed.binding(name).state == ledger.ACTIVE
        reading = self._worktree_reading()
        guard = self._release_refusal(registry, viewed, [name], reading) if release else None
        if guard is not None and not plan_only:
            raise guard
        scanned = reading.judging
        judgement = naming_rows.judge_names(self.git, scanned, viewed, reading.tree, self.index)
        if binding:
            refusals = naming_rows.shape_refusals([by], scanned.prefixes(), f"{registry.key}#{by}")
            if refusals:
                raise TesseraError(refusals[0])
        if by is not None:
            taken = naming_rows.taken_refusal(registry, viewed, [by], number, state.slugs, default, active_only=True)
            if taken is not None:
                raise TesseraError(taken)
        if binding:
            duplicate = naming_rows.tree_refusal(scanned, judgement, [by], judgement.row_of(number))
            if duplicate is not None:
                raise TesseraError(duplicate)
        wanted = ([name, by] if binding else [name]) if retiring else []
        names = naming.name_set(scanned, judgement).adding(wanted or [name])
        held, *left = self._name_tables(scanned, reading.tree, [names, names.without(name)] if release else [names])
        previews = naming.preview(self.git, held, wanted)
        coordinate = coordinate_text(checking.stamp(self.git, reading.tree, reading.judging))
        entry_id = registry.entry_id(number)
        result = {"plan": plan_only, "registry": registry.key, "id": entry_id, "name": name, "by": by,
                  "names": [item.to_json() for item in previews]}
        row_next = _row_edit(judgement, name, by, entry_id) if retiring and not plan_only else None
        released = None
        if release:
            released, result["release"] = self._release_plan(scanned, judgement, held, left[0], name,
                                                             viewed.binding(name).successor,
                                                             f'tessr retire --name {quoted(name)} --release')
        naming.texts_once([*result["names"], *([result["release"]] if release else [])])
        if plan_only:
            return _with_refusal({**result, "configuration": checking.selected_configuration(self.git, state, reading.form)},
                                 guard)
        author = self._signer()
        if not now:
            acts = [(movesfile.RETIRE_NAME, name, by or "", "")] if retiring else []
            acts += [(movesfile.RELEASE_NAME, name, "", "")] if release else []
            if acts:
                self._allow_moves()
            if binding and self._drafting() is None:
                self._bind_successor(state, registry, number, by, previews[1:], coordinate, author, heads)
            return {**result, "drafted": self._draft_acts(state, self.allocator(state).local_view(), acts),
                    **({"next": row_next} if row_next is not None else {})}

        def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit, str]:
            again, bound = self._name_retirement(state, registry, head, name, by, release, default_binds)
            if by is not None:
                refused = naming_rows.taken_refusal(registry, head, [by], again, state.slugs, default, active_only=True)
                if refused is not None:
                    raise TesseraError(refused)
            if bound != binding or (head.binding(name).state == ledger.ACTIVE) != retiring:
                raise fail("E-RETIRE-STATE", f"{registry.key}#{by or name}", "the names record changed in the ledger "
                           "meanwhile", f'"{name}" {"active" if retiring else "retired"}'
                           + (f', "{by}" {"unbound" if binding else "an active name of " + entry_id}' if by else ""),
                           f'"{name}" {head.binding(name).state}' + (f', "{by}" {"bound" if bound else "unbound"}'
                                                                     if by else ""),
                           f"plan it again: tessr retire --name {quoted(name)} --plan")
            successor = head.binding(name).successor if not retiring else by or ""
            ended = ledger.RELEASED if release else drafted.ended_state(head.binding(name), landed)
            changed = [ledger.NameBinding(name, number, ended, successor)]
            op, message = "", ""
            acts = ([ledger.Recorded(ledger.RETIRE_NAME_ACT, name, by or "")] if retiring else []) + (
                [ledger.Recorded(ledger.RELEASE_NAME_ACT, name)] if release else [])
            if retiring:
                op = ledger.retire_name_op(number, [name])
                if ended == ledger.RELEASED and not release:
                    op += ledger.release_name_op(number, name)
                headline = f'Retire "{name}" of {entry_id}' + (f', succeeded by "{by}"' if by is not None else "")
                message = (f"{headline}\n\n" + _record_lines("retire", previews[:1], coordinate)
                           + (_bind_lines(registry, number, previews[1:], coordinate) if binding else ""))
            if binding:
                changed.append(ledger.NameBinding(by, number, ledger.ACTIVE))
                op += ledger.bind_op(number, [by])
            if release:
                op += ledger.release_name_op(number, name)
                message = (message or f'Release "{name}" of {entry_id}\n\n') + _record_lines(
                    "release", [released], coordinate)
            built = allocator.child(head, head.counter, list(head.rows), op, message,
                                    names=ledger.with_names(head.names, changed), author=author, acts=tuple(acts))
            return built, built.commit

        commit, _ = allocator.write({registry.key: compute}, heads)[registry.key]
        return {**result, "ledger": commit, **({"next": row_next} if row_next is not None else {})}

    def _drafted_successors(self, state: DesiredState, refs: dict[str, str]) -> list[dict[str, Any]]:
        """The successor of each drafted rename of the working tree's Moves file that no row of the Global registry's
        Ledger among `refs` binds (ADR-34.2.9), in the order of the lines, as `_planned_names` lists it; a successor
        another clone bound to another Entry meanwhile refuses `E-DRAFT-CONFLICT` at its line."""
        registry = state.names
        if registry is None:
            return []
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        renames = [line for line in drafted.lines_of(movesfile.read(tree, state.as_declared))
                   if line.kind == movesfile.RETIRE_NAME and line.successor]
        if not renames:
            return []
        head = checking.names_head(self.git, state, refs)
        wanted = []
        for line in renames:
            renamed, successor = head.binding(line.key), head.binding(line.successor)
            if renamed is None:
                continue
            if successor is not None and successor.number != renamed.number:
                raise fail("E-DRAFT-CONFLICT", movesfile.located(line.line.number),
                           f'the successor "{line.successor}" this drafted rename names was bound to another Entry '
                           "meanwhile, so the validation binds nothing", f'"{line.successor}" bound by no Ledger row, '
                           f"or bound to {registry.entry_id(renamed.number)}",
                           f'"{line.successor}" bound to {registry.entry_id(successor.number)}',
                           f'name another successor, in this line and in the row of {name_in_next(line.key)}',
                           path=movesfile.MOVES_FILE)
            if successor is None:
                wanted.append({"path": movesfile.MOVES_FILE, "row": line.line.number,
                               "id": registry.entry_id(renamed.number), "number": renamed.number,
                               "names": [{"name": line.successor}]})
        return wanted

    def _bind_drafted_successors(self, state: DesiredState) -> list[dict[str, Any]]:
        """The validation's first write of the Global registry (ADR-34.2.9): each successor `_drafted_successors` lists
        bound to its Entry by the signed commit `_bind_successor` writes, before any other grant. Those it bound."""
        wanted = self._drafted_successors(state, self.allocator(state).local_view()) if state.names is not None else []
        if not wanted:
            return []
        reading = self._worktree_reading()
        coordinate = coordinate_text(checking.stamp(self.git, reading.tree, reading.judging))
        author = self._signer()
        for item in wanted:
            self._bind_successor(state, state.names, item["number"], item["names"][0]["name"], [], coordinate, author,
                                 None)
        return wanted

    def _bind_successor(self, state: DesiredState, registry: GlobalRegistry, number: int, name: str, previews: list,
                        coordinate: str, author: bytes, heads: dict[str, str] | None) -> str:
        """Bind `name`, the successor a drafted rename names, to the global entry `number` at once (ADR-34.2.9): a
        grant, which must win its name when it is made, by one signed Ledger commit, `bind <n> <name>`, whose message
        records its citations (`_bind_lines`); refused `E-NAME-TAKEN` should another clone have bound it meanwhile.
        The commit."""
        allocator = self.allocator(state)
        default = naming_rows.default_declares(self.git, state, registry)

        def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit, str]:
            refused = naming_rows.taken_refusal(registry, head, [name], number, state.slugs, default, active_only=True)
            if refused is not None:
                raise TesseraError(refused)
            message = (f'Bind "{name}" to {registry.entry_id(number)}\n\n'
                       + _bind_lines(registry, number, previews, coordinate))
            built = allocator.child(head, head.counter, list(head.rows), ledger.bind_op(number, [name]), message,
                                    names=ledger.with_names(head.names, [ledger.NameBinding(name, number, ledger.ACTIVE)]),
                                    author=author)
            return built, built.commit

        commit, _ = allocator.write({registry.key: compute}, heads)[registry.key]
        return commit

    def _worktree_reading(self) -> WorktreeReading:
        """The one reading of the working tree a name act makes (`WorktreeReading`), C1 of `check --tree worktree`
        once: a configuration it cannot read refuses the act with its errors."""
        reach = checking.Reach(self.git, self.index, WORKTREE, self._cache, self._ledgers_read, None)
        tree, judging, errors, readable, form = reach.configured
        if not readable:
            raise TesseraError(errors)
        return WorktreeReading(tree, judging, form)

    def _relinked_refusal(self, state: DesiredState, identifier: str, command: str) -> TesseraError | None:
        """`E-RETIRE-STATE` of an Entry the working tree's moves file relinks (ADR-26.2.24.2): the line guards the
        write and decides nothing, so it is judged after every refusal that decides the retirement, and its `next:`
        names both routes, each repeating `command`, the retirement as typed, which nothing else then refuses. None
        when no line relinks it."""
        tree, heads = WorktreeTree(self.git, "worktree", head_commit(self.git)), self._view(state)
        relinked = movesfile.read(tree, state.as_declared).relinks(
            checking.recorded_locators(state, heads),
            old_lines(self.git, self.index, state.registries.values(), heads, tree))
        if identifier not in relinked:
            return None
        return fail("E-RETIRE-STATE", identifier, "your working tree's moves file relinks the entry, so its file is "
                    "being moved", "an entry no relink line of the working tree names",
                    f"a line relinking {identifier} to {relinked[identifier]} in {movesfile.MOVES_FILE}",
                    f"to retire it now, delete that line of {movesfile.MOVES_FILE}, then run again: {command}; to keep "
                    f"the move, land the line on {branch_in_next(state.default_branch)}, then record it and retire it: tessr "
                    f"sync && {command}")

    def _release_refusal(self, registry: GlobalRegistry, head: ledger.LedgerHead, names: list[str],
                         reading: WorktreeReading) -> TesseraError | None:
        """`E-RETIRE-RELEASE` (ADR-23.2.4): the working tree still declares one of `names`, a row of a declaring file
        holding it or a registry among its names, under the configuration `check --tree worktree` selects (`reading`,
        UGD-7.1); refused at the first of them in `names`' order, naming the row. A release lands with the commit that
        removes the name, so it is done once the removal is written in the working tree, before that commit. Returned,
        never raised: a release's plan is computed all the same, and the refusal given after it (ADR-26.2.24.3)."""
        if reading.judging.names is None:
            return None
        declared = naming_rows.judge_names(self.git, reading.judging, head, reading.tree, self.index).declared()
        name = next((name for name in names if name in declared), None)
        if name is None:
            return None
        where = declared[name].location
        return fail("E-RETIRE-RELEASE", f"{registry.key}#{name}",
                    f'the working tree still declares "{name}" at {where}: a release lands with the commit that '
                    "removes it", f'a working tree no declaring row or registry of which holds "{name}"',
                    f'"{name}" declared at {where}',
                    f'delete {name_in_next(name)} from its declaration at {place_in_next(where)}, then release it, then commit')

    def _release_plan(self, state: DesiredState, judgement: naming_rows.NamesJudgement, held: CitationTable,
                      left: CitationTable, name: str, successor: str, act: str) -> tuple[naming.Preview, dict[str, Any]]:
        """A release's plan (ADR-23.2.4): the preview of the released name's citations in the working tree, and for
        each what it becomes, from the difference of the two name scans `held` (with the name) and `left` (without
        it): plain words, or a citation of the shorter name N7 then takes, with the entry it cites and its verdict
        in a staged tree (`resolves`, `E-CITE-NAME-RETIRED`, `history` for one in history, listed and never a finding, or
        `unbound` for a name no ledger row binds, which cites nothing). With a successor recorded, its `next:` names
        the readdress first, since a released span is no longer matched and no longer rewritten; then `act`, the
        release."""
        (listed,) = naming.preview(self.git, held, [name])
        refused = {citation for citation, _ in checking.retired_citations(left.names, judgement)}

        def verdict(citation: NameCitation) -> str:
            if state.in_history(citation.path):
                return "history"
            if citation.address is None:
                return "unbound"
            return "E-CITE-NAME-RETIRED" if citation in refused else "resolves"

        becomes = {citation: [{"name": other.name, "address": other.address, "span": other.span, "line": other.line,
                               "column": other.column, "verdict": verdict(other)} for other in others]
                   for citation, others in naming.fallbacks(name, held.names, left.names)}
        plan = listed.to_json()
        for line, (citation, _) in zip(plan["lines"], listed.citations, strict=True):
            line["becomes"] = becomes[citation]
        plan["next"] = (["tessr fix name --plan"] if successor else []) + [act]
        return listed, plan

    @staticmethod
    def _name_retirement(state: DesiredState, registry: GlobalRegistry, head: ledger.LedgerHead | None, name: str,
                         by: str | None, release: bool, default_binds: Callable[[int], bool]) -> tuple[int, bool]:
        """The number of the entry `name` is bound to, and whether `--by` binds a new name, once ADR-23.2.4's ledger
        refusals pass against `head`: `name` bound, compared exactly, and active, or retired under `--release` with
        no `--by`, since a retired name never gains a successor (`E-RETIRE-STATE`); the entry left with an active name
        (`E-RETIRE-NAME`, read on the ledger alone, so a `--by` of another entry is refused here before it could be
        `E-NAME-TAKEN`), whose `next:` retires the entry with `--force` when the default branch binds it
        (`default_binds`), as `E-RETIRE-BOUND` would refuse it bare (ADR-5.2)."""
        bound = head.binding(name) if head is not None else None
        if bound is None:
            near = next((other.name for other in (head.names if head is not None else ())
                         if naming_rows.name_key(other.name, state.slugs) == naming_rows.name_key(name, state.slugs)),
                        None)
            raise fail("E-RETIRE-STATE", f"{registry.key}#{name}", f'no ledger row binds the name "{name}"',
                       "a name the ledger binds, written exactly", f'"{name}" unbound'
                       + (f'; "{near}" is bound' if near is not None else ""),
                       f'tessr retire --name {quoted(near)}' if near is not None else "name a bound name")
        entry_id = registry.entry_id(bound.number)
        if bound.state == ledger.RETIRED and release and by is None:
            return bound.number, False
        if bound.state != ledger.ACTIVE:
            after = f', succeeded by "{bound.successor}"' if bound.successor else ""
            raise fail("E-RETIRE-STATE", f"{registry.key}#{name}", f'"{name}" of {entry_id} is already {bound.state}',
                       "an active name" + (", or a retired name released with no --by" if release else ""),
                       f'"{name}" {bound.state}{after}' + (f', --by "{by}"' if by is not None else ""),
                       "nothing to retire: a retired name is never retired again, and gains no successor"
                       + ("" if bound.state == ledger.RELEASED or not release
                          else f'; to release it: tessr retire --name {quoted(name)} --release'))
        successor = head.binding(by) if by is not None else None
        binding = by is not None and successor is None
        active = [other.name for other in head.names if other.number == bound.number and other.state == ledger.ACTIVE]
        kept = binding or (successor is not None and successor.number == bound.number and successor.state == ledger.ACTIVE)
        if active == [name] and not kept:
            raise fail("E-RETIRE-NAME", f"{registry.key}#{name}", f'"{name}" is the one active name of {entry_id}',
                       f"an entry keeping an active name: --by a name of {entry_id}, or a name no ledger row binds",
                       f'"{name}", its last active name' + (f', --by "{by}"' if by is not None else ""),
                       f"to keep {entry_id}, retire the name --by the name that replaces it; to retire the entry with its "
                       f"names: tessr retire {entry_id}" + (" --force" if default_binds(bound.number) else ""))
        return bound.number, binding

    def _bound_refusal(self, state: DesiredState, registry: Registry | GlobalRegistry, head: ledger.LedgerHead | None,
                       number: int, identifier: str, reason: str, release: bool, plan_only: bool, now: bool = False
                       ) -> None:
        """`E-RETIRE-BOUND` (ADR-5.2): the default branch binds entry `number` (`_default_binding`), and the
        retirement names no successor and carries no `--force`. Its `next:` offers the supersession first, then the
        withdrawal, each the command as given with `--by <its successor>` or `--force` added, on `identifier`, the entry
        as the working tree spells it."""
        at = self._default_binding(state, registry, head, number)
        if at is None:
            return
        raise fail("E-RETIRE-BOUND", identifier, f"{state.default_ref} binds {identifier} at {at}, and a retirement "
                   "ends it for every reader", "a successor named with --by, or --force to withdraw it", "neither",
                   f"if {identifier} is superseded: "
                   f"{_retire_command(identifier, '<its successor>', reason, release, False, plan_only, now)}; if it "
                   f"is withdrawn for good: {_retire_command(identifier, None, reason, release, True, plan_only, now)}")

    def _default_binds(self, state: DesiredState, registry: GlobalRegistry,
                       head: ledger.LedgerHead | None) -> Callable[[int], bool]:
        """Whether the default branch binds a global entry, by its number (`_default_binding`), judged only when a
        refusal asks."""
        return lambda number: self._default_binding(state, registry, head, number) is not None

    def _default_binding(self, state: DesiredState, registry: Registry | GlobalRegistry,
                         head: ledger.LedgerHead | None, number: int) -> str | None:
        """Where the default branch's commit at `state`'s coordinate, judged against `head`, binds entry `number`, bound
        or followed to its file: the file, or `<file>#<key>` for a File registry's row, or for a global entry the
        declaring file of its row there (ADR-5.2); None where it does not, or where no commit is located. A shallow
        clone whose history the judgement needs refuses `E-RESOLVE-SHALLOW`, as `relink` does."""
        if state.coordinate is None:
            return None
        tree = CommitTree(self.git, DEFAULT, state.coordinate)
        if registry is state.names:
            judged = naming_rows.judge_names(self.git, state, head, tree, self.index)
            row = judged.row_of(number) if judged.entries.get(number) == BOUND else None
            return row.path if row is not None else None
        judgement = judge(self.git, registry, head, tree, self.index)
        entry = judgement.entries.get(number)
        if entry is not None and entry.state == SHALLOW:
            identifier = registry.entry_id(number)
            raise TesseraError(shallow_error(identifier, f"the state of {identifier}", judgement.shallow_reason))
        return entry.member if entry is not None and entry.resolves else None

    def _here(self, state: DesiredState) -> DesiredState:
        """The configuration that `check` judges the working tree by (UGD-7.1), which spells the ids it prints there;
        `state`, the Desired state, where the working tree changes nothing of it, or holds one that cannot be read."""
        ours = ownfiles.held(self.worktree, REGISTRIES_FILE)
        landed = f"{state.coordinate}:{REGISTRIES_FILE}"
        if state.coordinate is None or ours is None or ours == self.git.read_paths([landed])[landed]:
            return state
        _, judging, _, readable, _ = self._reach(WORKTREE).configured
        return judging if readable else state

    def _retired_entry(self, state: DesiredState, entry_id: str) -> tuple[Registry | GlobalRegistry, int]:
        """The entry `retire` names: a registry's (`_entry`), or the global registry's."""
        parsed = parse_address(entry_id)
        if state.names is None or parsed is None or parsed.segments or parsed.prefix != state.names.prefix:
            return self._entry(state, entry_id)
        return state.names, parsed.number

    def _removed_refusal(self, state: DesiredState, registry: Registry | GlobalRegistry,
                         head: ledger.LedgerHead | None, number: int) -> None:
        """`E-RETIRE-STATE` of an Entry of a Temporary registry that is removed (ADR-16.2): recorded removed, removed
        on the Default branch's first-parent history, or deleted from the working tree (`checking.removal_reading`).
        Its removal ends it, so its line would be `E-DRAFT-CONFLICT` in every tree that reads it removed, and `--now`
        would record a retirement of what history already removed."""
        if not isinstance(registry, Registry) or not registry.is_temporary or head is None:
            return
        row = head.row(number)
        if row is None or row.state not in (ledger.ACTIVE, ledger.REMOVED):
            return
        if row.state == ledger.ACTIVE and not checking.removal_reading(
                self.git, self.index, state, WorktreeTree(self.git, "worktree", head_commit(self.git)))(
                    registry, head, number):
            return
        identifier = registry.entry_id(number)
        raise fail("E-RETIRE-STATE", identifier, "an Entry of a temporary registry ends by its removal, never by a "
                   "retirement", "an active entry", f"{identifier} removed from {registry.path}",
                   f"nothing to retire: deleting its row or file ends {identifier}, and the deletion lands as it is; "
                   f"its last text: tessr brief {identifier}")

    @staticmethod
    def _retirement(registry: Registry, head: ledger.LedgerHead | None, number: int, successor: str | None,
                    reason: str, release: bool = False) -> ledger.Row:
        """The row a retire changes, refused against `head`; a retired one gains its successor alone, or under
        `release` has its names released alone, its reason having been recorded when it was retired. A first successor
        and a release of a retired entry's names are two acts."""
        recorded = head.row(number) if head is not None else None
        if release and recorded is not None and recorded.state == ledger.RETIRED and successor is not None:
            raise fail("E-CLI-USAGE", "--by", f"{registry.entry_id(number)} is already retired: its first successor "
                       "and the release of its names are two acts", "--by or --release, on an entry already retired",
                       f"--by {successor} beside --release", f"tessr retire {registry.entry_id(number)} --by "
                       f"{operand(successor)} && tessr retire {registry.entry_id(number)} --release")
        row = recorded if release and recorded is not None and recorded.state == ledger.RETIRED else \
            adoption.retire_check(registry, head, number, successor)
        if row.state == ledger.RETIRED and reason:
            raise fail("E-CLI-USAGE", "--reason", "a retired entry's reason was recorded when it was retired",
                       f"--by alone for {registry.entry_id(number)}, already retired", sent(reason[:40]),
                       f"name its successor: tessr retire {registry.entry_id(number)} --by <address>")
        return row

    def _default_titles(self, state: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                        addresses: list[str | None], tree: Tree | None = None) -> list[str | None]:
        """The title of the node at each of `addresses` in the default branch's tree (`resolution.hop_title`), or in
        `tree`, None for an address of no registry's entry, of the global registry, or that the tree holds no node
        for."""
        tree = tree if tree is not None else CommitTree(self.git, DEFAULT, state.coordinate)
        out: list[str | None] = []
        for address in addresses:
            parsed = parse_address(address) if address is not None else None
            registry = next((reg for reg in state.registries.values() if parsed is not None
                             and reg.prefix == parsed.prefix), None)
            entry = (judge(self.git, registry, heads.get(registry.key), tree, self.index, state.coordinate).entries.get(
                parsed.number)
                     if registry is not None else None)
            out.append(resolution.hop_title(tree, self.index, registry, entry, address) if entry is not None else None)
        return out

    def _successor(self, state: DesiredState, here: DesiredState, heads: dict[str, ledger.LedgerHead | None],
                   registry: Registry | GlobalRegistry, number: int, by: str) -> str:
        """The successor `--by` names, as the address it resolves to: bound in the default branch's tree, of
        any declared registry, the global registry's included (judged in that tree against its head in `heads`),
        neither the entry nor an address inside it; otherwise E-RETIRE-BY. Since a retired entry is never bound, no
        chain of successors can close on itself: the retirements that tree's own Moves file drafts count, landed and
        not recorded in a Ledger yet, and those the working tree's drafts (`checking.drafted_acts`, ADR-34.2.9), read as
        `here`, its configuration, spells them: the
        `next:` for one is the successor's own successor, or its line deleted (AC-210)."""
        entry_id, typed = (_spelled(address, (state,), here) for address in (registry.entry_id(number), by))
        expected = f"an address bound in the default branch's tree, other than {entry_id} and its sections"

        def refused(found: str, next_action: str) -> TesseraError:
            return fail("E-RETIRE-BY", typed, "the successor cannot be named", expected, found, next_action)

        parsed = parse_address(by)
        if parsed is not None and parsed.prefix == registry.prefix and parsed.number == number:
            raise refused(f"{typed}, the entry itself" if not parsed.segments else
                          f"{typed}, an address inside {entry_id}",
                          "name another entry as the successor")
        def retired(held: dict[str, ledger.LedgerHead | None], address: str) -> str | None:
            """The id of the entry of `address` where `held` reads it retired."""
            named = parse_address(address)
            owner = next((reg for reg in (*state.registries.values(), *([state.names] if state.names else []))
                          if named is not None and reg.prefix == named.prefix), None)
            head = held.get(owner.key) if owner is not None else None
            row = head.row(named.number) if head is not None else None
            return named.entry_id if row is not None and row.state == ledger.RETIRED else None

        tree = CommitTree(self.git, DEFAULT, state.coordinate)
        recorded, heads = heads, checking.drafted_acts(self.git, self.index, state, tree, heads).heads
        try:
            found = resolve_address(
                state, tree, by, self.index,
                judge=lambda reg: judge(self.git, reg, heads[reg.key], tree, self.index),
                reasons=lambda reg: ledger.reasons_of(self.git, heads[reg.key]),
                releases=lambda reg: ledger.release_epochs(self.git, heads[reg.key].commit),
                removal=lambda reg, entry: removing_commit(self.git, reg, entry.row, None, state.coordinate, self.index),
                successors=lambda reg: ledger.successors(heads[reg.key], state.as_declared),
                named=lambda: naming_rows.judge_names(self.git, state, heads[state.names.key], tree, self.index))
        except TesseraError as refusal:
            raise refused(f"{typed} refused {refusal.diagnostics[0].code} in the default branch's tree",
                          "land the successor on the default branch first, or correct its address") from None
        ended = None if retired(recorded, found["address"]) else retired(heads, found["address"]) or retired(
            checking.drafted_acts(self.git, self.index, here, WorktreeTree(self.git, "worktree", head_commit(self.git)),
                                  recorded).heads, found["address"])
        if ended is not None:
            raise refused(f"{found['address']}, which a retire line of {movesfile.MOVES_FILE} ends",
                          f"if {ended} was replaced: name the entry that replaced it; if {ended} stays: delete its "
                          f"retire line from {movesfile.MOVES_FILE}")
        if found["state"] == ledger.RETIRED:
            raise refused(f"{found['address']}, retired", "name the entry that replaced it")
        return found["address"]

    def rebuild_index(self) -> dict[str, Any]:
        """`tessr system index rebuild`: delete the derived index, and drop the warm graph (AC-225); every answer is
        recomputed on demand."""
        self.index.clear()
        self._warm = None
        return {"rebuilt": True}

    def drop_index(self) -> bool:
        """The Derived index deleted with all that this engine remembers of what it read, for a defect that a record may
        have caused (ADR-29.2.5), in each environment that it serves (`Environments.drop_index`)."""
        self.rebuild_index()
        self._cache.clear()
        with self._hint_lock:
            self._hint_tables.clear()
            self._hint_creations.clear()
            self._hint_sets = hints.TokenSets(self.index)
        return True

    # -- form migrations ------------------------------------------------------------------------

    def migrate(self, key: str, plan_only: bool) -> dict[str, Any]:
        """`tessr registry migrate <registry> [--plan]`: source = the desired state's document form,
        target = the working-tree declaration's. The plan is computed in memory and writes nothing, and names its
        configuration (UGD-7.1); the apply writes exactly the planned documents and citing files, never a commit or
        a ledger."""
        state = self.desired()
        result = self._migrate(state, key, plan_only)
        return {**result, "configuration": self._configuration(state, target=WORKTREE)} if plan_only else result

    def _declared_in_both(self, state: DesiredState, key: str) -> DesiredState:
        """The working tree's declarations, `key` declared there and on the default branch (`state`), as a migration
        and a move need it; a key the working tree alone declares names its landing as next (AC-279)."""
        current = validate_worktree(self.git)
        if key not in state.registries or key not in current.registries:
            declared = ", ".join(sorted(set(state.registries) & set(current.registries)))
            next_action = (f"land the declaration of {in_next(key, 'the key named above')} on the default branch: until then it has no entry to "
                           "migrate or move" if key in current.registries else "name a declared registry")
            raise fail("E-MINT-REGISTRY", key, "unknown registry",
                       f"one declared on the default branch and in the working tree ({declared})", f'"{key}"',
                       next_action)
        return current

    def _judged_in_worktree(self, state: DesiredState, registry: Registry) -> tuple[WorktreeTree, Judgement]:
        """The working tree and `registry`'s entries judged in it, a shallow clone refused, as a migration and a move
        read them."""
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        judgement = judge(self.git, registry, self._view(state)[registry.key], tree, self.index, state.coordinate)
        if judgement.shallow_reason is not None:
            raise TesseraError(shallow_error(registry.key, f"registry {registry.key}", judgement.shallow_reason))
        return tree, judgement

    def _migrate(self, state: DesiredState, key: str, plan_only: bool) -> dict[str, Any]:
        from ..migrations import migrate as migration

        if state.names is not None and key == state.names.key:
            raise fail("E-MIGRATE-FORM", key, f"{key} is the global registry, which has no form migration",
                       "a registry with a form migration this version supports (UG-16.3)", "the global registry",
                       "nothing to migrate: name another registry")
        target_state = self._declared_in_both(state, key)
        registry = state.registries[key]
        declared = target_state.registries[key].prefix
        if declared != registry.prefix:
            raise fail("E-MIGRATE-STATE", f"{REGISTRIES_FILE}#registries.{key}.prefix",
                       "the working tree declares the registry under a prefix the default branch does not",
                       f"the prefix the default branch declares, {registry.prefix}", declared,
                       "land the prefix change alone first, then plan again")
        for each in (registry, target_state.registries[key]):
            converge.allow_storage(self.git, state, key, each.path, each.is_file)
        if not registry.is_file and target_state.registries[key].is_file:
            return self._migrate_rows(state, registry, target_state.registries[key], plan_only)
        if registry.is_file or target_state.registries[key].is_file:
            raise migration.form_error(f"{REGISTRIES_FILE}#registries.{key}.storage.kind",
                                       "a file registry's rows have no form migration", "a file registry",
                                       migration.ROWS_NEXT)
        source, target = registry.form, target_state.registries[key].form
        pair = supported_pair(source, target)
        if pair is None:
            raise migration.form_error(f"{REGISTRIES_FILE}#registries.{key}.document",
                                       "this pair of document forms has no migration",
                                       f"{'the default form' if source is None else 'a declared form'} to "
                                       f"{'the default form' if target is None else 'another declared form'}",
                                       migration.FORM_CHANGE_NEXT)
        tree, judgement = self._judged_in_worktree(state, registry)
        broken = [entry.entry_id for entry in judgement.entries.values() if entry.state == UNBOUND]
        if broken or judgement.unregistered:
            raise fail("E-MIGRATE-STATE", key, "the registry holds unbound or unregistered entries in the working tree",
                       "every entry bound and every candidate registered",
                       ", ".join([*broken, *judgement.unregistered]), BIND_FIRST)
        if pair == SAME:
            return {"plan": plan_only, "pair": pair, "diff": "", "rewrites": [], "moves": [], "written": []}
        changes: dict[str, migration.DocumentChange] = {}
        for entry in sorted((entry for entry in judgement.entries.values() if entry.resolves),
                            key=lambda entry: registry.locator(entry.path).encode("utf-8", "surrogateescape")):
            with leftout.refusing(entry.path):
                changes[entry.entry_id] = migration.migrate_document(
                    entry.path, entry.entry_id, tree.shown(entry.path), registry.slugs, source, target, pair,
                    lambda body: identity.body_identity(self.git, body))
        rewrites: list[migration.CitationRewrite] = []
        orphans: list[Diagnostic] = []
        table = citation_table(self.git, tree, state, self.index,
                               self._judge(state, self._view(state), tree))
        for citation in table.citations:
            if state.in_history(citation.path):
                continue
            parsed = parse_address(citation.address)
            change = changes.get(parsed.entry_id) if parsed is not None and parsed.segments else None
            if change is None or citation.address not in change.address_map:
                continue
            new = change.address_map[citation.address]
            if new is None:
                orphans.append(migration.orphan_error(citation))
            elif new != citation.address:
                rewrites.append(migration.CitationRewrite(citation, new))
        if orphans:
            raise _single(orphans)
        before = {change.path: change.before for change in changes.values()}
        after = {change.path: change.after for change in changes.values() if change.after != change.before}
        edits: dict[str, list[tuple[int, int, int, str]]] = {}
        for item in rewrites:
            edits.setdefault(item.citation.path, []).append(
                (item.citation.line, item.citation.start, item.citation.end, item.citation.replacement(item.target)))
        for path, path_edits in edits.items():
            before.setdefault(path, clonefiles.judged(self.worktree / path))
            after[path] = rewrite(after.get(path, before[path]), path_edits)
        documents = [change.path for change in changes.values() if change.path in after]
        others = sorted((path for path in after if path not in documents),
                        key=lambda path: path.encode("utf-8", "surrogateescape"))
        touched = [*documents, *others]
        moves = self._unheld_moves([move.line() for change in changes.values() for move in change.sections])
        dirty = self._refuse_dirty([*touched, *([movesfile.MOVES_FILE] if moves else [])],
                                   MIGRATE_DIRTY.format(key=operand(key)), plan_only)
        diff = "".join(migration.unified(path, before[path], after[path]) for path in touched)
        if not plan_only:
            if moves:
                self._allow_moves()
            for path in touched:
                ownfiles.put(self.worktree, path, after[path], before[path])
            if moves:
                touched = [*touched, movesfile.MOVES_FILE, *self._append_moves(moves)]
        return _with_refusal({"plan": plan_only, "pair": pair, "diff": diff,
                              "rewrites": [item.to_json() for item in rewrites],
                              "moves": [line.rstrip("\n") for line in moves], "written": [] if plan_only else touched},
                             dirty)

    def move(self, key: str, path: str | None, template: str | None, plan_only: bool) -> dict[str, Any]:
        """`tessr registry move <registry> [--path <path>] [--template <template>] [--plan]`: the working
        tree's declaration of the registry is the source; without `--plan` it moves the files (`_carry`) and stages both
        configuration files, never a commit and never a ledger write. An uncommitted change of the configuration, an
        earlier move's included, refuses it `E-REWRITE-DIRTY`: two moves make two commits (ADR-26.2.24.2)."""
        if path is None and template is None:
            raise fail("E-CLI-USAGE", "--path", "move names what moves", "--path, --template or both",
                       "neither", f"name the new path, the new template or both: tessr registry move {operand(key)} --path <path> --template <template>")
        state = self.desired()
        result = self._move(state, key, path, template, plan_only)
        return {**result, "configuration": self._configuration(state, registry_from=WORKTREE)} if plan_only else result

    def _move(self, state: DesiredState, key: str, path: str | None, template: str | None,
              plan_only: bool) -> dict[str, Any]:
        from ..migrations import migrate as migration
        from ..migrations import move as moving

        current = self._declared_in_both(state, key)
        registry = current.registries[key]
        if template is not None and registry.is_file:
            raise fail("E-MOVE-KIND", f"{REGISTRIES_FILE}#registries.{key}.storage.kind",
                       f"registry {key} is a file registry, which has no file-name template", "a directory registry",
                       "a file registry", f"move its one file: tessr registry move {key} --path <path>")
        target = registry.path if path is None else (path[:-1] if path.endswith("/") else path)
        defects = storage_defects(format_context(self.git), key, target, template)
        if defects:
            raise TesseraError(defects)
        files = {REGISTRIES_FILE: ownfiles.held(self.worktree, REGISTRIES_FILE)}
        registries = files[REGISTRIES_FILE].decode("utf-8")
        renamed = template is not None and template != registry.template.source
        head = self._view(state).get(key)
        empty = head is None or not head.rows
        unentered = empty and not registry.is_file
        if target != registry.path:
            registries = detect.set_storage_key(registries, key, detect.PATH_KEY, target)
        if target == ROOT and not registry.by_template:
            registries = detect.set_storage_key(registries, key, detect.CANDIDATES_KEY, CANDIDATES_NAMED)
        if renamed:
            registries = detect.set_storage_key(registries, key, detect.FILE_NAME_KEY, template)
        for name in REWRITTEN_LISTS:
            registries = detect.rewrite_patterns(registries, name, registry.path, target)
        if target != registry.path and empty:
            registries = self._links_rule(registries, [key])
        rewritten = {REGISTRIES_FILE: registries.encode("utf-8")}
        if rewritten == files:
            return {"plan": plan_only, "registry": key, "moves": [], "diff": "", "patterns": [], "links": [],
                    "mentions": [], "untracked": [], "stays": [], "written": [], "staged": [], "removed": None,
                    "next": None}
        documents, diagnostics = validate_documents(rewritten, format_context(self.git))
        if diagnostics:
            raise TesseraError(diagnostics)
        converge.allow_storage(self.git, state, key, registry.path, registry.is_file)
        converge.allow_storage(self.git, state, key, target, registry.is_file, lambda true: " ".join(
            ["tessr registry move", operand(key), flagged("--path", true),
             *([flagged("--template", template)] if template is not None else [])]))
        moved = state_from(documents, None, rewritten[REGISTRIES_FILE]).registries[key]
        self._scope_read(state)
        tree, judgement = self._judged_in_worktree(state, registry)
        staged = {path: held for held, _, path in (record.decode("utf-8", "surrogateescape").partition("\t") for record in
                  self.git.check("ls-files", "-s", "-z", "--", registry.path).stdout.split(b"\0") if record)}
        tracked = sorted(staged)
        broken = [entry.entry_id for entry in judgement.entries.values() if entry.state == UNBOUND]
        unregistered = [member for member in judgement.unregistered if registry.is_file or member in tracked]
        if (broken or unregistered) and not unentered:
            raise fail("E-MIGRATE-STATE", key,
                       "the registry holds unbound entries or tracked unregistered candidates in the working tree",
                       "every entry bound and every tracked candidate registered",
                       ", ".join([*broken, *unregistered]), BIND_FIRST)
        entries = ([self._move_entry(registry, entry, tree) for entry in sorted(
                       (entry for entry in judgement.entries.values() if entry.resolves), key=lambda entry: entry.row.number)]
                   if renamed else [])
        refused = moving.untitled(registry, moved.template, entries) if renamed else None
        if refused is not None:
            raise refused
        planned = [] if unentered else moving.moves(registry, tracked, target, moved.template if renamed else None,
                                                    entries)
        converge.allow_documents(self.git, key, [path for move in planned for path in (move.source, move.target)])
        clashes = moving.duplicates(planned)
        if clashes:
            raise _occupied(clashes)
        occupied = sorted(move.target for move in planned if clonefiles.exists(self.worktree / move.target)
                          or clonefiles.is_link(self.worktree / move.target))
        if occupied:
            raise _occupied(occupied)
        patterns = moving.judge_patterns(
            toml.loads(files[REGISTRIES_FILE].decode("utf-8")).get("citations", {}),
            toml.loads(registries).get("citations", {}), planned,
            [record.decode("utf-8", "surrogateescape") for record in self.git.check("ls-files", "-z").stdout.split(b"\0")
             if record])
        entries = {entry.path for entry in judgement.entries.values() if entry.resolves}
        links, contents = self._link_rewrites(current, planned, tree)
        edited = sorted({link.path for link in links if link.rewritten},
                        key=lambda path: path.encode("utf-8", "surrogateescape"))
        moved_from = {move.source for move in planned}
        configs = [label for label in rewritten if rewritten[label] != files[label]]
        touched = [*(move.source for move in planned), *(path for path in edited if path not in moved_from)]
        if not self._moved_only(state):
            touched += configs
        typed = " ".join(["tessr registry move", operand(key), *(
            flagged(flag, value) for flag, value in (("--path", path), ("--template", template))
            if value is not None), *(["--plan"] if plan_only else [])])
        dirty = self._refuse_operation(typed, plan_only) or self._refuse_dirty(
            touched, (MOVE_IN_FLIGHT if self._move_in_flight() else MOVE_DIRTY) + typed, plan_only)
        tree.rewritable(edited)
        for path in edited:
            if path in entries and path in moved_from:
                moving.prove_same_entry(path, contents[path], links)
        diff = "".join(migration.unified(label, files[label], rewritten[label]) for label in configs)
        mentions = self._mentions([move.source for move in planned], links, detect.moved_strings(
            files[REGISTRIES_FILE].decode("utf-8"), key, registry.path, target))
        untracked = [] if registry.is_file else tree.untracked(registry.path)
        stays: list[str] = []
        kept: list[dict[str, str]] = []
        if unentered and target != registry.path:
            stays, untracked = sorted([*tracked, *untracked], key=lambda path: path.encode("utf-8", "surrogateescape")), []
        removed = registry.path if unentered and target != registry.path \
            and self._holds_no_file(Path(registry.path)) else None
        # note: each file is read and rewritten in memory before the first move, so that none stops the moves halfway.
        relocated = {move.source: move.target for move in planned}
        held = {path: clonefiles.content(self.worktree / path) for path in edited}
        modes = {path: stat.S_IMODE(clonefiles.standing(self.worktree / path)) for path in edited}
        rewrites = {relocated.get(path, path): (held[path], rewrite(held[path], moving.edits(links, path)), modes[path])
                    for path in edited}
        if not plan_only:
            kept = self._carry(planned, staged, {**{label: (files[label], rewritten[label], None) for label in configs}, **rewrites})
            if removed is not None:
                self._remove_empty(Path(removed))
            try:
                self.git.stage([*configs, *rewrites])
            except TesseraError as refused:
                changed = [*configs, *rewrites]
                raise fail("E-GIT", key, "the move is made, and git refused to stage the files whose text it changed",
                           "each file changed staged", "; ".join([
                               refused.diagnostics[0].found, f"not staged: {', '.join(map(visible, changed))}",
                               *(f"not deleted: {visible(item['path'])}, a copy of {visible(item['of'])}" for item in kept)]),
                           f"with no other git command at work: {landings.stage(changed)}") from refused
        written = [] if plan_only else [*[move.target for move in planned], *configs,
                                        *[path for path in edited if path not in moved_from]]
        return _with_refusal({"plan": plan_only, "registry": key, "moves": [move.to_json() for move in planned],
                              "diff": diff, "patterns": [loss.to_json() for loss in patterns],
                              "links": [link.to_json() for link in links], "mentions": mentions,
                              "untracked": untracked, "stays": stays,
                              "written": written, "staged": configs, "removed": removed, **({"kept": kept} if kept else {}),
                              "next": self._moved_next(state, registry, target, [*written, *sorted(moved_from)])
                              if written else None}, dirty)

    def _uncommitted_configuration(self) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]] | None:
        """`HEAD`'s configuration and the working tree's, None before the first commit and where this one is not read."""
        commit = head_commit(self.git)
        if commit is None:
            return None
        try:
            after = toml.loads(ownfiles.text(self.worktree, REGISTRIES_FILE))
        except (UnicodeDecodeError, toml.TOMLDecodeError):
            return None
        return checking.plain_config(self.git, commit), {REGISTRIES_FILE: after}

    def _moved_only(self, state: DesiredState) -> bool:
        """Whether the working tree's configuration differs from `HEAD`'s by relocations alone (UGD-7.1), or by
        redeclarations of registries whose Ledger holds no row alone (ADR-8.2): then its uncommitted changes are an
        earlier move's, and a further move may add to them."""
        compared = self._uncommitted_configuration()
        if compared is None:
            return False
        before, after = compared
        keys = checking.relocated_keys(before, after)
        if keys and not checking.relocation_changes(before, after, keys):
            return True
        redeclared = checking.redeclared_keys(before, after, checking.tightened_keys(before, after), self._view(state))
        return bool(redeclared) and not [change for change in checking.declaration_changes(before, after, [])
                                         if not checking.redeclarable(change, redeclared)]

    def _move_in_flight(self) -> bool:
        """Whether the working tree's configuration moves a Registry against `HEAD`'s, as an earlier move leaves it until
        its commit (ADR-26.2.9)."""
        compared = self._uncommitted_configuration()
        return compared is not None and bool(checking.relocated_keys(*compared))

    def _moved_next(self, state: DesiredState, registry: Registry, target: str, staged: list[str]) -> str:
        """The `next` of `tessr registry move` (ADR-26.2.24.2): the commit of what it `staged`, the old names among it,
        with each agent file the move leaves stale, which `tessr setup agents` rewrites first (ADR-26.2.21), then that
        commit's landing (`_named_next`). Beside an earlier move of another Registry, the commit of the two is words,
        since git does not say which staged files are that move's."""
        stale = self._stale_agents()
        before, after = (documents.get(REGISTRIES_FILE, {}).get("registries", {})
                         for documents in self._uncommitted_configuration() or ({}, {}))
        moved = sorted({registry.key, *(key for key in after if after[key] != before.get(key))})
        if len(moved) > 1:
            together = f"commit the moves of {', '.join(map(key_in_next, moved[:-1]))} and {key_in_next(moved[-1])} together"
            return f"{AGENTS_NEXT} && {landings.stage(stale)}; {together}" if stale else together
        folders = {"" if place == ROOT else place for place in (registry.path, target)}
        held = landings.Files(tuple(landings.grouped(staged, folders, landings.changes(self.git))), frozenset(staged))
        message = f"Move {registry.key} to {target}" if target != registry.path else f"Rename the files of {registry.key}"
        line = self._named_next(state, stale, message, landed=False, holding="it", held=held)
        return f"{AGENTS_NEXT} && {line}" if stale else line

    def _carry(self, planned: list[moving.Move], staged: dict[str, str],
               rewrites: dict[str, tuple[bytes, bytes, int | None]]) -> list[dict[str, str]]:
        """Move the files `planned`, tell the index, whose record of each file moved, `staged`, goes to its new name as it is,
        then write `rewrites`, the bytes that each holds, those it is to hold, and its mode, by its new path. A step that fails puts back each file
        written or moved, and the index, and removes the folders made; one that cannot go back is named, with where it is.
        What the system refuses is `E-GIT`, in its words. No file is marked `--assume-unchanged` or `--skip-worktree` here:
        `_refuse_dirty` refused it. Answers each copy of an old text that the system would not delete, with its file."""
        def carried(source: str, target: str, held: str) -> None:
            if not held.startswith(SUBMODULE):
                ownfiles.move(self.worktree, source, target)
            else:
                ownfiles.entered(self.worktree, posixpath.dirname(target), make=True).close()
                self.git.check("mv", "--", source, target)

        def tell(moved: list[tuple[str, str, str]]) -> None:
            records = [f"0 {'0' * len(held.split()[1])}\t{old}\0" for old, _, held in moved]
            records += [f"{held}\t{new}\0" for _, new, held in moved]
            if records:
                self.git.check("update-index", "-z", "--index-info",
                               input_bytes="".join(records).encode("utf-8", "surrogateescape"))

        def deleted(kept: str) -> bool:
            with contextlib.suppress(OSError, TesseraError):
                ownfiles.remove(self.worktree, kept)
            return not clonefiles.stands(self.worktree / kept)

        def inode(path: str) -> int:
            with spot(self.worktree / path) as at:
                found = at.stat()
            if found is None:
                raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), str(self.worktree / path))
            return found.st_ino

        listed = [(move.source, move.target, staged[move.source]) for move in planned
                  if not staged[move.source].startswith(SUBMODULE)]
        folders = {folder.as_posix() for move in planned for folder in Path(move.target).parents}
        made = {folder for folder in folders if not clonefiles.stands(self.worktree / folder)}
        begun: dict[moving.Move, int] = {}
        before: dict[str, str] = {}
        path, changed = "", []
        try:
            for move in planned:
                begun[move] = inode(move.source)
                carried(move.source, move.target, staged[move.source])
                ownfiles.prune(self.worktree, posixpath.dirname(move.source))
            tell(listed)
            for count, (path, (held, data, mode)) in enumerate(rewrites.items()):
                # The old text stands beside it first: a full disk that refuses a write would refuse the one that puts it back.
                file, kept = self.worktree / path, temporary_name(Path(path).with_name(f"{count}.{Path(path).name}")).as_posix()
                try:
                    ownfiles.put(self.worktree, kept, clonefiles.content(file), None, stat.S_IMODE(clonefiles.standing(file)))
                    ownfiles.put(self.worktree, path, data, held, mode)
                except BaseException as refusal:  # the file holds its text still, and is the one to name
                    if not deleted(kept):
                        changed.append(f"{visible(kept)}, a copy of {visible(path)} to delete")
                    if isinstance(refusal, Unwritten):
                        refusal.filename = os.fspath(file)
                    raise
                before[path] = kept
        except BaseException as refused:
            at, to, left = (path, None, {}) if path else (move.source, move.target, {})
            for path, kept in before.items():
                try:
                    ownfiles.move(self.worktree, kept, path, over=True)
                except (OSError, TesseraError):
                    changed.append(f"the text of {visible(path)} is at {visible(kept)}")
            for move in begun:
                if move.target in before:  # written, so another file of the disk
                    with contextlib.suppress(OSError):
                        begun[move] = inode(move.target)
            for move in reversed(begun):
                try:
                    carried(move.target, move.source, staged[move.source])
                except (OSError, TesseraError):  # one that never moved too: it stands at its source
                    left[move] = begun[move]
                with contextlib.suppress(OSError, TesseraError):
                    ownfiles.prune(self.worktree, posixpath.dirname(move.target), made)
            if to is None:  # the index was told
                with contextlib.suppress(TesseraError):
                    tell([(new, old, held) for old, new, held in listed])
            places = self._places() if left else {}
            left = {move: places.get(inode) for move, inode in left.items() if places.get(inode) != move.source}
            if isinstance(refused, FileExistsError):
                refused = _occupied([to])
            elif isinstance(refused, OSError) and (left or changed or limits.refusal(refused) is None and not no_room(refused)
                                                   and (to or isinstance(refused, PermissionError))):
                refused = fail("E-GIT", at, "the system refuses the " + (f"move of this file to {to}" if to else "change of this file"),
                               "a file of the disk, in folders that this account can write", said(refused),
                               "fix that cause, or bring back the file that a sparse checkout leaves out, then run the "
                               "command again")
            if (left or changed) and isinstance(refused, TesseraError):
                told, places = refused.diagnostics[0], ", ".join([*changed, *(
                    f"{visible(move.source)} is {f'at {visible(place)}' if place else 'nowhere in the working tree'}"
                    for move, place in left.items())])
                refused = TesseraError(replace(told, found=f"{told.found}; and what could not be put back: {places}",
                                               next="put back each file that found names, never over a file that stands at its "
                                                    f"old name now, which another program may have written; then {told.next}"))
            raise refused
        return [{"path": kept, "of": path} for path, kept in before.items() if not deleted(kept)]

    def _places(self) -> dict[int, str]:
        """Where the file or folder of each inode stands in the working tree."""
        found: dict[int, str] = {}
        for at, folders, files in clonefiles.walk(self.worktree):
            for name in (*folders, *files):
                with contextlib.suppress(OSError, Misplaced), spot(at / name) as stands:
                    inode = stands.stat()
                    if inode is not None:
                        found[inode.st_ino] = (at / name).relative_to(self.worktree).as_posix()
            folders[:] = [name for name in folders if name != ".git"]
        return found

    def _links_rule(self, text: str, keys: list[str], parsed: Mapping[str, Parsed] | None = None) -> str:
        """The one rule, and the one writer, of `check_links` for a Registry's table, whatever writes it: `init`'s
        draft, `tessr setup declare`, `tessr setup detect` for a Registry the default branch does not declare, or
        `tessr registry move` of a Registry with no entry (ADR-26.2.21, ADR-8.2). `text` with `check_links = false` in
        the table of each registry of `keys` exactly when a markdown file of it, in the working tree, holds a link C5
        would refuse, judged as `tessr status`'s links notice judges one (`linking.links_notices`), the key absent,
        under the configuration `text` declares, on the working tree; a table that already sets the key is never
        rewritten. So the line stands only while a link it hides would be refused. A Registry at the repository root
        gets it whatever its links, as ADR-26.2.21 drafts one. A `text` that declares no valid configuration is returned unchanged: no link
        of it can be judged, and the writer refuses its defects. `parsed` holds the parses a draft read the tree with,
        which the citation table scans from (`citation_table`)."""
        tables = toml.loads(text).get("registries", {}) if keys else {}
        judged = [key for key in keys if CHECK_LINKS not in tables[key]]
        for key in [key for key in judged if tables[key].get(detect.STORAGE_TABLE, {}).get(detect.PATH_KEY) == ROOT]:
            text = detect.set_registry_key(text, key, CHECK_LINKS, False)
            judged.remove(key)
        if not judged:
            return text
        source = text.encode("utf-8")
        documents, defects = validate_documents({REGISTRIES_FILE: source}, format_context(self.git))
        if defects:
            return text
        state = state_from(documents, None, source)
        held = [key for key in judged if self._holds_markdown(state.registries[key])]
        if not held:
            return text
        tree = WorktreeTree(self.git, WORKTREE, head_commit(self.git))
        table = citation_table(self.git, tree, state, self.index, {}, parsed=parsed)
        for key in held:
            registry = state.registries[key]
            refused = linking.judge_links(self.index, self.git, tree, table,
                                          lambda path: registry.holds(path) and not state.in_history(path),
                                          state.untracked_pattern).errors
            if refused:
                text = detect.set_registry_key(text, key, CHECK_LINKS, False)
        return text

    def _holds_markdown(self, registry: Registry) -> bool:
        """Whether the working tree holds a markdown file of `registry`: a directory registry's, tracked or untracked
        and not ignored (`_markdown_files`), or a file registry's one file."""
        if registry.is_file:
            return clonefiles.is_file(self.worktree / registry.path)
        return bool(self._markdown_files(registry.path))

    def _holds_no_file(self, folder: Path) -> bool:
        """Whether `folder` is a folder of the working tree with no file below it, its own folders aside."""
        full = self.worktree / folder
        return clonefiles.is_folder(full) and not clonefiles.is_link(full) and not any(
            files for _, _, files in clonefiles.walk(full))

    def _remove_empty(self, folder: Path) -> None:
        """Remove `folder`, which holds no file (`_holds_no_file`), then its parents while that left them empty, up to
        the working tree's root (ADR-8.2: the old storage folder of a Registry that holds no Entry)."""
        for below, _, _ in sorted(clonefiles.walk(self.worktree / folder), key=lambda item: len(str(item[0])),
                                  reverse=True):
            ownfiles.prune(self.worktree, below.relative_to(self.worktree).as_posix())

    def _link_rewrites(self, current: DesiredState, planned: list[moving.Move], tree: Tree
                       ) -> tuple[list[moving.LinkRewrite], dict[str, bytes | None]]:
        """Every markdown link destination of the working tree's tracked markdown files that the moves change (RUL-125),
        read in the bytes git would commit, and those bytes by path: rewritten, a moving entry's file
        included (ADR-5.2), unless its file is history or excluded from the citation scope (the working tree's
        `citations.history` and `citations.exclude`): those are listed only."""
        from ..migrations import move as moving

        tracked = sorted(record.decode("utf-8", "surrogateescape")
                         for record in self.git.check("ls-files", "-z").stdout.split(b"\0") if record)
        relocated = moving.Relocated(planned, tracked)
        markdown = [path for path in tracked if path.endswith(".md") and not path.startswith(".tessera/")]
        contents = tree.read_many(markdown)
        out: list[moving.LinkRewrite] = []
        for path in markdown:
            data = contents[path]
            if data is None:
                continue
            kept = current.in_history(path) or current.citation_excluded(path)
            with leftout.refusing(path):
                out.extend(moving.link_rewrites(path, data, relocated, not kept))
        return out, contents

    def _move_entry(self, registry: Registry, entry: EntryState, tree: Tree) -> moving.Entry:
        """An entry `move --template` renders: its name title is read only when its file name holds no
        `{title}` text."""
        from ..migrations import move as moving

        locator = registry.locator(entry.path)
        title = ""
        if registry.template.title_text(locator) is None:
            root = self.index.entry_addresses(registry, entry.path, tree.shown(entry.path), entry.entry_id,
                                              None)["root"]
            title = name_title(root[6], (registry.prefix,), entry.row.number)
        return moving.Entry(entry.row.number, locator, title)

    def _mentions(self, paths: list[str], links: list[moving.LinkRewrite],
                  strings: list[tuple[int, int, int]]) -> list[dict[str, Any]]:
        """Every line of a tracked text file of the working tree that names one of `paths` literally, listed,
        never rewritten: a line whose every such name lies in a link destination the move rewrites, or in one of the
        configuration's `strings` it rewrites (`detect.moved_strings`), is no mention."""
        paths = [path for path in paths if "\n" not in path]  # no line names one, and git reads it as two patterns
        if not paths:
            return []
        rewritten: dict[tuple[str, int], list[tuple[int, int]]] = {}
        for line, start, end in strings:
            rewritten.setdefault((REGISTRIES_FILE, line), []).append((start, end))
        for link in links:
            if link.rewritten:
                rewritten.setdefault((link.path, link.destination_line), []).append((link.start, link.end))

        def covered(path: str, line: int, text: str) -> bool:
            ranges = rewritten.get((path, line))
            if not ranges:
                return False
            for name in paths:
                start = text.find(name)
                while start >= 0:
                    if not any(low <= start and start + len(name) <= high for low, high in ranges):
                        return False
                    start = text.find(name, start + 1)
            return True

        out = [{"path": path, "line": line} for path, line, text in self._lines_naming(paths) if not covered(path, line, text)]
        return sorted(out, key=lambda item: (item["path"].encode("utf-8", "surrogateescape"), item["line"]))

    def _lines_naming(self, names: list[str]) -> Iterable[tuple[str, int, str]]:
        """Each line of a tracked text file of the working tree that holds one of `names`: its path, its number and its text.
        Git opens each file by its path, so root's command reads them itself."""
        if is_root():
            wanted = [os.fsencode(name) for name in names]
            for path in self._indexed_paths():
                data = clonefiles.content(self.worktree / path) if clonefiles.regular(self.worktree / path) else b""
                for number, line in enumerate(data.split(b"\n") if b"\0" not in data else (), start=1):
                    if any(name in line for name in wanted):
                        yield path, number, line.decode("utf-8", "replace")
            return
        patterns = [part for name in names for part in ("-e", name)]
        found = self.git.run("grep", "-n", "-I", "-F", "-z", "--no-color", *patterns, "--")
        if found.returncode not in (0, 1):
            raise fail("E-GIT", "git grep", "a git command failed", "exit status 0 or 1",
                       f"exit status {found.returncode}: {found.stderr.decode('utf-8', 'replace').strip()}",
                       "run the command by hand in this clone to see why git refuses it")
        # A record is its file's name, whole up to its NUL byte, the line's number up to another, then the line.
        for record in re.finditer(rb"([^\0]+)\0([0-9]+)\0([^\n]*)\n?", found.stdout):
            yield (record[1].decode("utf-8", "surrogateescape"), int(record[2]),
                   record[3].decode("utf-8", "replace").replace("\0", "\ufffd"))

    def _indexed_paths(self) -> list[str]:
        listed = self.git.check("ls-files", "-z").stdout.split(b"\0")
        return [os.fsdecode(path) for path in dict.fromkeys(listed) if path]


    def _migrate_rows(self, state: DesiredState, registry: Registry, target: Registry, plan_only: bool) -> dict[str, Any]:
        """Pair 3: the directory registry's entries become heading rows of the target file, in id order;
        the entry files are deleted; no citation is rewritten, since no address changes. Writes only the working
        tree."""
        from ..migrations import migrate as migration

        if not migration.supported_rows(target.rows) or target.form != registry.form:
            raise migration.form_error(f"{REGISTRIES_FILE}#registries.{registry.key}.rows",
                                       "a directory registry becomes a file registry only with heading rows of level 2 "
                                       "whose syntax states the id first, and its document form unchanged",
                                       "another row form, or another document form",
                                       migration.ROWS_NEXT)
        tree = WorktreeTree(self.git, "worktree", head_commit(self.git))
        heads = self._view(state)
        judgement = judge(self.git, registry, heads[registry.key], tree, self.index, state.coordinate)
        if judgement.shallow_reason is not None:
            raise TesseraError(shallow_error(registry.key, f"registry {registry.key}", judgement.shallow_reason))
        landed = judge(self.git, target, heads[registry.key], tree, self.index, state.coordinate)
        entries = [entry for entry in judgement.entries.values() if entry.path is not None]
        if not entries and all(entry.resolves for entry in landed.entries.values() if entry.state != ledger.RETIRED):
            return {"plan": plan_only, "pair": migration.ROWS_PAIR, "diff": "", "rewrites": [], "written": [],
                    "deleted": []}
        broken = [entry.entry_id for entry in judgement.entries.values() if entry.state == UNBOUND]
        unnumbered = [entry.path for entry in entries
                      if registry.read(registry.locator(entry.path)).number != entry.row.number]
        if broken or judgement.unregistered or unnumbered:
            raise fail("E-MIGRATE-STATE", registry.key,
                       "the registry holds unbound, unregistered or unnumbered entries in the working tree",
                       "every entry bound, every candidate registered, every file name numbered by the template",
                       ", ".join([*broken, *judgement.unregistered, *unnumbered]),
                       f"rename each unnumbered file to its id, and {BIND_FIRST}")
        rows = [migration.row_text(entry.path, entry.entry_id, entry.row.number, tree.shown(entry.path), target.rows,
                                   registry.prefixes)
                for entry in sorted(entries, key=lambda entry: entry.row.number)]
        after = migration.rows_file(target.title, rows)
        deleted = sorted((entry.path for entry in entries), key=lambda path: path.encode("utf-8", "surrogateescape"))
        if clonefiles.exists(self.worktree / target.path):
            raise _occupied([target.path])
        dirty = self._refuse_dirty(deleted, MIGRATE_DIRTY.format(key=operand(registry.key)), plan_only)
        diff = migration.unified(target.path, b"", after) + "".join(
            migration.unified(path, tree.shown(path), b"") for path in deleted)
        if not plan_only:
            ownfiles.put(self.worktree, target.path, after, None)
            for path in deleted:
                ownfiles.remove(self.worktree, path)
                ownfiles.prune(self.worktree, path.rpartition("/")[0])
        return _with_refusal({"plan": plan_only, "pair": migration.ROWS_PAIR, "diff": diff, "rewrites": [],
                              "written": [] if plan_only else [target.path], "deleted": [] if plan_only else deleted},
                             dirty)

    def _dirty(self, paths: list[str]) -> set[str]:
        """The paths among `paths` that git reports untracked, staged or changed in the working tree."""
        return self._stated().keys() & set(paths)

    def _stated(self) -> dict[str, bytes]:
        """The two letters of each path `git status` names. It is given no path (`Git.indexed`)."""
        out = self.git.check("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames").stdout
        return {record[3:].decode("utf-8", "surrogateescape"): record[:2] for record in out.split(b"\0") if len(record) > 3}

    def _marked(self, paths: list[str]) -> dict[str, list[str]]:
        """The files among `paths` that stand in the working tree marked `--assume-unchanged`, which `git ls-files -v`
        tags in lower case, or `--skip-worktree`, tagged `S`, by the option that takes the mark off, in byte order."""
        out = self.git.check("ls-files", "-v", "-z", "--", *map(landings.literal, paths)).stdout
        marked: dict[str, list[str]] = {}
        for record in sorted(filter(None, out.split(b"\0")), key=lambda record: record[2:]):
            tag, path = record[:1], record[2:].decode("utf-8", "surrogateescape")
            if clonefiles.stands(self.worktree / path):
                for option, held in (("--no-assume-unchanged", tag.islower()), ("--no-skip-worktree", tag in b"Ss")):
                    if held:
                        marked.setdefault(option, []).append(path)
        return marked

    def _unstaged(self, paths: set[str]) -> set[str]:
        """The paths among `paths` whose working-tree file differs from the index, as `git status` names them:
        untracked, changed or deleted since they were staged; none when `paths` is empty."""
        if not paths:
            return set()
        stated = self._stated()
        return {path for path in paths if path in stated and stated[path][1:] != b" "}

    def _refuse_dirty(self, paths: list[str], then: str, plan_only: bool = False) -> TesseraError | None:
        """`E-REWRITE-DIRTY` when a file of `paths` that a write would change holds uncommitted changes, which `git
        restore` could not give back: raised for the act; for a plan, returned, since the refusal guards a write and
        does not decide the plan, which is computed and printed before it (ADR-26.2.24.3, `_with_refusal`). None when
        every file is clean. Its `next:` is one action (ADR-26.2.9, ADR-26.2.24.7): commit those changes, then `then`, the write
        again (`MIGRATE_DIRTY`, `MOVE_DIRTY`); never their restoration, which discards the work the refusal protects. Else,
        a file of `paths` that stands in the working tree marked `--assume-unchanged` or `--skip-worktree`, whose changes
        git reports nowhere, refuses it too: its marks taken off first (ADR-26.2.24.2)."""
        if not paths:
            return None
        dirty = sorted(self._dirty(paths), key=lambda path: path.encode("utf-8", "surrogateescape"))
        marked = {} if dirty else self._marked(paths)
        if dirty:
            refused = fail("E-REWRITE-DIRTY", ", ".join(dirty), "it would write files with uncommitted changes, which "
                           "git restore could not give back", "committed files", ", ".join(dirty), then)
        elif marked:
            files = ", ".join(dict.fromkeys(path for held in marked.values() for path in held))
            refused = fail("E-REWRITE-DIRTY", files, "it would write files marked --assume-unchanged or "
                           "--skip-worktree, whose changes git does not report", "files with neither mark",
                           files, f"{landings.unmarked(marked)}; {AGAIN}{then.partition(AGAIN)[2]}")
        else:
            return None
        if not plan_only:
            raise refused
        return refused

    def _refuse_operation(self, typed: str, plan_only: bool) -> TesseraError | None:
        """`E-REWRITE-DIRTY` for the command `typed`, which stages what it writes, while a git operation is under way,
        whose commit would take it (ADR-26.2.24.2): raised or returned as `_refuse_dirty`'s."""
        operation = landings.changes(self.git).operation
        if not operation:
            return None
        refused = fail("E-REWRITE-DIRTY", "HEAD", f"it would stage files that the commit of the {operation} under way "
                       "would take", f"no {operation} under way", f"a {operation} that is not finished",
                       f"{landings.finish(operation)}; then run it again: {typed}")
        if not plan_only:
            raise refused
        return refused

    # -- configuration drafting ----------------------------------------------------------------

    def init(self, preset: str | None, plan: bool = False, defaults: bool = False,
             answers: list[str] | None = None, asks: bool = False, answered: frozenset[str] = frozenset()
             ) -> dict[str, Any]:
        """`tessr init [--preset <name>] [--plan] [--defaults]` (ADR-26.2.3, ADR-26.2.23): the set-up chain, its steps
        in order, each answered as its own command answers it, `steps`; the first step that refuses stops it, the
        chain's answer then carrying that step's name, `refused`, its refusal and its exit code. Otherwise `next` is
        the command the text names last, null only once the set-up is complete: the draft's `next` when the draft
        ends the chain, as it does when it writes the configuration the later steps read from the default branch, when
        every answer declined, and under `plan`, which writes nothing; after the last step, `tessr setup agents` when a
        file it writes is absent or differs from what this build writes for the working tree's configuration, the
        rendering `setup agents` writes (ADR-26.2.21), or when that configuration does not validate, which `setup
        agents` refuses with its `next`; else null. Before that, while the default branch holds a candidate no Ledger row
        resolves to (`_unadopted`), which the convergence's answer lists as `unregistered` and `not_adopted` groups by
        folder, those whose names hold a number that the declaration does not read apart, `{"folder", "files", "holds",
        "template", "next"}` (`adoption.unread_next`, ADR-5.2), the plan of the adoption of the others, then `tessr init` again: the
        chain grants no number to a file whose name states none (ADR-26.2.3). A draft refused `E-INIT-EMPTY` carries the folders it did not
        declare, `proposals`, as its answer would have. `answers`, the answers a terminal gave so far (`_Answers`):
        while the draft needs one more, or refuses the last one given, the chain stops before its first step and
        carries the question, `ask`. A missing Ledger never stops it (ADR-2.2): with `asks`, the chain stops before the
        convergence writes anything and carries the `question` a terminal is asked, `answered` naming the ledgers of one
        answered `y`; else the others converge, the chain goes on, and its answer lists the keys that wait, `waiting`,
        and their refusal, `notice`, whose `next` is the chain's where it has none."""
        from ..registries import agents

        def converged() -> dict[str, Any]:
            if not plan:
                self._allow_hooks()
            return self.converge(plan, [], "tessr init", asks, answered, waits=True)

        steps: list[dict[str, Any]] = []
        chain: tuple[tuple[str, Callable[[], dict[str, Any]]], ...] = (
            ("draft", lambda: self._draft(preset, plan, defaults, answers)), ("validate", self._validate_landed),
            ("converge", converged),
            ("hooks", lambda: self.hooks_install(plan)))
        waiting: converge.Waiting | None = None
        for step, run in chain:
            try:
                answer = run()
            except _Asking as exc:
                return {"steps": steps, "ask": exc.to_json()}
            except _Undrafted as exc:
                return {"steps": steps, "refused": step, "error": exc.to_json(), "exit": exc.exit_code,
                        "proposals": exc.proposals}
            except _Unlanded as exc:
                steps.append({"step": "hooks", "answer": self.hooks_install(plan)})
                return {"steps": steps, "refused": step, "error": exc.to_json(), "exit": exc.exit_code}
            except TesseraError as exc:
                return {"steps": steps, "refused": step, "error": exc.to_json(), "exit": exc.exit_code, **exc.extra}
            if step == "converge":
                waiting = answer.pop("waiting", None)
            steps.append({"step": step, "answer": answer})
            if step == "draft" and (answer.get("plan") or answer["drafted"] or answer.get("nothing_declared")):
                if answer["drafted"] and self._unlanded():
                    steps.append({"step": "hooks", "answer": self.hooks_install()})
                return {"steps": steps, "next": answer.get("next")}
        if plan:
            creation = self._init_creation()
            return _noticed({"steps": steps, "next": None, **({"creation": creation} if creation is not None else {})},
                            waiting)
        unadopted = [item for item in self._unadopted() if waiting is None or item["registry"] not in waiting.keys]
        steps[2]["answer"]["unregistered"] = unadopted
        folders: dict[str, list[str]] = {}
        included: list[dict[str, Any]] = []
        unread: dict[str, dict[str, Any]] = {}
        for item in unadopted:
            registry = self.desired().registries[item["registry"]]
            if registry.unread(item["path"]) is not None:
                said = adoption.unread_json(registry, item["path"])
                group = unread.setdefault(registry.path, {**said, "files": [], "holds": []})
                group["files"].append(item["path"])
                group["holds"].append(said["holds"])
            elif registry.included(item["path"]):
                included.append({"path": item["path"], "registry": registry.key, "included": True})
            else:
                folders.setdefault(registry.path, []).append(item["path"])
        groups = [{"folder": folder, "files": files} for folder, files in folders.items()]
        named = {"not_adopted": [*groups, *included, *unread.values()]} if groups or included or unread else {}
        converged = steps[2]["answer"]["next"]
        if converged is not None:
            return _noticed({"steps": steps, "next": converged, **named}, waiting)
        adopted = [*folders, *(item["path"] for item in included)]
        if named and not adopted:
            return _noticed({"steps": steps, **named, "next": next(iter(unread.values()))["next"]}, waiting)
        if named:
            return _noticed({"steps": steps, **named, "next": f"{suggested('tessr adopt', adopted, '--plan')}"
                                                              f"; then, once adopted: {INIT_TAIL}"}, waiting)
        try:
            rendered = validate_worktree(self.git)
        except TesseraError:
            return _noticed({"steps": steps, "next": AGENTS_NEXT}, waiting)
        return _noticed({"steps": steps, "next": None if agents.current(self.worktree, rendered) else AGENTS_NEXT},
                        waiting)

    def _unadopted(self) -> list[dict[str, str]]:
        """The candidates of the default branch's commit no Ledger row resolves to, the files `tessr check --tree
        default` refuses `E-ENTRY-UNREGISTERED` (ADR-26.2.3): each `{"registry", "path"}`, by Registry key, then path
        in byte order. A file whose name the template refuses is that refusal's, not this one's."""
        state = self.desired()
        if state.coordinate is None:
            return []
        tree = CommitTree(self.git, DEFAULT, state.coordinate)
        judged = self._judge(state, self._judged_view(state, tree), tree)
        return [{"registry": key, "path": member} for key in sorted(judged) if not state.registries[key].is_file
                for member in sorted(judged[key].unregistered, key=lambda path: path.encode("utf-8", "surrogateescape"))
                if state.registries[key].read(state.registries[key].locator(member)).kind != REFUSED]

    def _draft(self, preset: str | None, plan: bool, defaults: bool, answers: list[str] | None) -> dict[str, Any]:
        """The chain's first step (ADR-26.2.3, ADR-26.2.14, ADR-26.2.21, ADR-26.2.23): with no configuration file in
        the working tree, the draft its owner decides (`_decide`), rendered by its one writer (`_drafted`) and
        written; under `plan`, every default taken and nothing written, the bytes it would write carried as `draft`,
        and each question of the draft whose default it took, as a terminal asks it, as `questions` (ADR-26.2.24.3);
        under `defaults`, every default taken. With neither and no `answers`, nobody can decide: refused `E-INIT-ASK`,
        nothing written. An answer that declines every registry offered, or a terminal's answers that declare none,
        write nothing, `nothing_declared`. With a configuration file, leave it, and refuse a `preset`, since init never
        overwrites a configuration, and a file that declares no registry, a plan saved with its tables still
        commented (`_declares_something`)."""
        if preset is not None and preset not in PRESETS:
            raise fail("E-CLI-USAGE", "--preset", "unknown preset", "one of " + ", ".join(PRESETS),
                       f'"{preset}"', "pass --preset decisions, planning or full")
        if ownfiles.is_file(self.worktree, REGISTRIES_FILE):
            if preset is not None:
                raise fail("E-INIT-EXISTS", REGISTRIES_FILE, "init never overwrites a configuration",
                           f"no {REGISTRIES_FILE} with --preset", f"{REGISTRIES_FILE} present",
                           f"to set up the configuration already there: tessr init; to change it: edit {REGISTRIES_FILE} "
                           "by hand")
            self._declares_something()
            return {"drafted": False, "path": REGISTRIES_FILE}
        if answers is None and not plan and not defaults:
            raise init_ask_refusal(preset)
        given = _Answers(None if plan or defaults else answers)
        decided = self._decide(preset, given)
        questions = list(given.taken)
        text, proposals = self._drafted(preset, decided, plan)
        if text is not None and toml.loads(text).get("registries"):
            text = self._draft_strict(text, proposals)
        debt = None
        if text is not None and toml.loads(text).get("registries"):
            text, debt = self._draft_debt(text, decided.branch, given, plan)
        numbering = self._draft_numbering(text) if text is not None and toml.loads(text).get("registries") else []
        told = {"files": [], "preset": preset, "remote": decided.remote, "default_branch": decided.branch,
                "proposals": proposals, "horizon": decided.horizon, "numbering": numbering,
                "held": [item.to_json() for item in decided.held],
                **({"one_document": alone} if (alone := _one_document(decided)) else {}),
                **({"debt": debt} if debt is not None else {})}
        if text is None and plan:
            return {"drafted": False, "plan": True, **told, "questions": questions, "draft": None,
                    "next": _init_empty_next(proposals)}
        if text is None:
            return {"drafted": False, **told, "nothing_declared": True,
                    "next": "; ".join(root["command"] for root in decided.roots) if decided.roots
                    else declaring.NOTHING_NEXT}
        if plan:
            if toml.loads(text).get("registries"):
                self._worktree_state(text)
            return {"drafted": False, "plan": True, **told, "questions": questions, "draft": text, "next": None}
        if self._unconfigured(self.git.resolve(source_ref(decided.branch, decided.remote))):
            self._allow_hooks()
        ownfiles.write(self.worktree, REGISTRIES_FILE, text.encode("utf-8"), None)
        validate_worktree(self.git)
        landing = drafted_line(self.git, decided.remote, decided.branch)
        return {"drafted": True, **told, "files": [REGISTRIES_FILE],
                "next": landing + "".join(f"; then, before its first mint, number the other {item['prefix']} records "
                                          f"in {item['registry']} as its refusal names: tessr mint "
                                          f"{operand(item['registry'])} \"<title>\" --plan" for item in numbering[:1])}

    def _draft_strict(self, text: str, proposals: list[dict[str, Any]]) -> str:
        """`text` with `cite_policy = "strict"` in the table of each directory Registry it declares whose prefix the
        tree shows another numbering of in documents (ADR-7.2, ADR-26.2.21, RUL-183.1): a folder reported as numbering
        it a second time (`SECOND_NUMBERING_REASON`), or numbered files stating it outside every Registry the draft
        declares (`_numbered_elsewhere`), never a padded id. Each such Registry's proposal carries `"cite_policy":
        "strict"`, `"reason": "second-numbering"` and `shown`, what shows it, the first named; a table that sets the
        key already is kept as written."""
        drafted = self._worktree_state(text)
        tables = toml.loads(text)["registries"]
        folders: dict[str, list[str]] = {}
        for proposal in proposals:
            if not proposal["declared"] and proposal.get("reason") == SECOND_NUMBERING_REASON:
                folders.setdefault(proposal["registry"], []).append(proposal["path"])
        for key, reg in sorted(drafted.registries.items()):
            if reg.is_file or CITE_POLICY in tables[key]:
                continue
            shown = [*folders.get(key, []), *self._numbered_elsewhere(reg, drafted)]
            if not shown:
                continue
            text = detect.set_registry_key(text, key, CITE_POLICY, STRICT)
            for proposal in proposals:
                if proposal["declared"] and proposal["registry"] == key:
                    proposal.update({CITE_POLICY: STRICT, "reason": SECOND_NUMBERING_REASON, "prefix": reg.prefix,
                                     "shown": f"{shown[0]} …"})
        return text

    def _draft_numbering(self, text: str) -> list[dict[str, Any]]:
        """Each directory Registry the draft `text` declares whose folder holds no file its template numbers, so that its
        Ledger's creation adopts nothing, and whose prefix the working tree shows another numbering of
        (`_numbering_evidence`, ADR-2.2), its first grant refused `E-MINT-NUMBERING` once the draft lands: its key,
        prefix and what shows it, in key order, which `init` states in its proposal and its `next:`."""
        drafted = self._worktree_state(text)
        out = []
        for key, reg in sorted(drafted.registries.items()):
            if reg.is_file or any(reg.read(reg.locator(path)).kind == NUMBERED
                                  for path in self._markdown_files(reg.path)):
                continue
            files, padded = self._numbering_evidence(reg, drafted)
            if files or padded:
                out.append({"registry": key, "prefix": reg.prefix, "found": _numbering_found(files, padded)})
        return out

    def _init_creation(self) -> dict[str, Any] | None:
        """What `init --plan` prints after its steps (ADR-26.2.24.3, AC-285): the Global registry the working tree's
        configuration declares and the default branch's does not, which no step of the run creates, since a Ledger is
        created only for a Registry the default branch declares (ADR-1.2): its key, every name its first Ledger commit
        would bind, each with its count of citations (`Creation.bound`, ADR-23.2.6), since a name bound then is bound
        for good, and `lands_on`, the default branch's ref its landing waits on. None when the working tree declares
        no global registry, or the default branch declares one, whose creation the convergence step plans."""
        judging = validate_worktree(self.git)
        desired = self.desired()
        if judging.names is None or desired.names is not None:
            return None
        creating = self._planned_creation(judging, WorktreeTree(self.git, "worktree", head_commit(self.git)), desired)
        if creating is None:
            return None
        return {"registry": creating.registry.key, "names": creating.bound(), "lands_on": desired.default_ref}

    def _decide(self, preset: str | None, answers: _Answers) -> _Decided:
        """The draft's decisions, each asked of `answers` in ADR-26.2.23's order, its default in brackets: the project's
        name, and the remote when the clone has two or more; each folder the draft recognises that holds a markdown
        file, in byte order, declared or not, then its key, prefix and title, the default no when its key or prefix is
        held, by an earlier answer, a preset's table, a Ledger or a floor; each numbered folder it does not recognise,
        in byte order, declared (its key and prefix asked), excluded (its pattern asked) or judged as it stands, the
        default `exclude` for a second numbering of a prefix declared so far and `judge` otherwise; and, without a
        preset, in a repository holding no folder of documents and no numbered records at its root, the default
        registry: the records at the root of one prefix are drafted where they stand, and those of several reported with
        their moves (`_root_reports`), never given a second numbering. A folder a preset's table
        already names is that table's, unasked. Each answer is checked where it is given (`_Answers`). What refuses before
        any answer is read first, the default branch the remote's recorded HEAD names, or Local mode's checked-out
        branch, unless the remote is itself asked: no question is asked for a run that cannot use it
        (ADR-26.2.24.2)."""
        derived, remote = self._draft_defaults()
        remotes = self.git.remotes()
        if len(remotes) <= 1:
            self._draft_header(derived, remote)
        name = answers.ask(f"Project name [{derived}]", derived, declaring.project_name_problem)
        if len(remotes) > 1:
            remote = answers.ask(f"The remote that holds the ledgers [{remote}]", remote,
                                 lambda value: None if value in remotes
                                 else f"{value} is no remote of this clone: {', '.join(remotes)}")
        derived_scope = self._derived_scope(remote)
        scope = answers.ask(f"Scope [{derived_scope}] (from {remote}'s URL)", derived_scope, declaring.scope_problem) \
            if derived_scope is not None else None
        header, branch, checked_out, horizon = self._draft_header(name, remote, scope)
        if preset is not None:
            header += "\n" + resources.files("tessr.config").joinpath(
                f"presets/{preset}/{Path(REGISTRIES_FILE).name}").read_text("utf-8")
        tracked = self._tracked_paths(remote, branch)
        commit = self.git.resolve(source_ref(branch, remote))
        folders = declaring.discover(tracked)
        recorded_keys, recorded_prefixes = self._held_by_records(DesiredState(None, name, branch, remote, {}))
        declared = {key: _Declared(decl["prefix"], decl["title"], decl[detect.STORAGE_TABLE]["path"],
                                   not self._markdown_files(decl[detect.STORAGE_TABLE]["path"]))
                    for key, decl in toml.loads(header).get("registries", {}).items()}

        def held_key(key: str) -> str | None:
            if key in declared and not declared[key].movable:
                return f"{key} already declared at {declared[key].path}"
            return recorded_keys.get(key)

        def held_prefix(prefix: str, moving: str | None) -> str | None:
            holder = next((key for key, held in declared.items() if held.prefix == prefix and key != moving), None)
            if holder is not None:
                return f"{prefix} already declared at {declared[holder].path}"
            return recorded_prefixes.get(prefix)

        drafted_root, roots = self._root_reports(tracked, held_key, held_prefix)
        if drafted_root is not None:
            declared[drafted_root.key] = _Declared(drafted_root.prefix, drafted_root.title, ROOT)

        readings = _Readings(self, tracked, folders)

        def evidenced(folder: str, prefix: str | None) -> declaring.PrefixReading:
            reading = readings.prefix(folder, prefix)
            if reading.prefix == prefix:
                return replace(reading, evidence=None)
            why = held_prefix(reading.prefix, None) if reading.prefix is not None else None
            return declaring.refused_prefix(reading, folder, why) if why is not None else reading

        def declaration(folder: str, key: str | None, prefix: str | None, title: str | None) -> _Chosen:
            key = answers.ask(f"  key [{key}]" if key is not None else "  key", key,
                              lambda value: declaring.key_problem(value) or held_key(value))
            moving = declared[key] if key in declared else None
            reading = evidenced(folder, prefix) if moving is None else declaring.PrefixReading(None, None, ())
            prefix = moving.prefix if moving is not None else reading.prefix or prefix
            shown = f"  {reading.evidence.line}" if reading.evidence is not None else f"  prefix [{prefix}]"
            prefix = answers.ask(shown if prefix is not None else "  prefix", prefix,
                                 lambda value: declaring.prefix_problem(value)
                                 or held_prefix(value, key if moving is not None else None))
            spaced = readings.spaced(prefix)
            evidence = (reading.evidence,) if reading.evidence is not None and reading.evidence.value == prefix else ()
            held = (*reading.held, *((spaced,) if spaced is not None else ()))
            named = moving.title if moving is not None else title if title is not None else declaring.derived_title(key)
            if title is not None:
                named = answers.ask(f"  title [{named}]", named, declaring.title_problem)
            declared[key] = _Declared(prefix, named, folder)
            drafted = make_registry(key, prefix, named, 1, folder, None, DEFAULT_POLICY)
            records = self._records(answers, drafted)
            taken = self._names_taken(answers, drafted, commit, records=dict(records))
            if moving is not None:
                return _Chosen(folder, MOVED, key, prefix, named, moving.path, records=records, held=held, taken=taken)
            return _Chosen(folder, ADDED, key, prefix, named, records=records, evidence=evidence, held=held, taken=taken)

        chosen: list[_Chosen] = [drafted_root] if drafted_root is not None else []
        declined = False
        offered = any(found.reported for found in folders)
        for found in folders:
            files = self._markdown_files(found.path) if found.recognised is not None else []
            if not files:
                continue
            offered = True
            owner = next((key for key, held in declared.items() if held.path == found.path), None)
            if owner is not None:
                chosen.append(_Chosen(found.path, OWNED, owner, taken=self._names_taken(answers, make_registry(
                    owner, declared[owner].prefix, declared[owner].title, 1, found.path, None, DEFAULT_POLICY), commit)))
                continue
            key, prefix, title = found.recognised
            moving = declared[key] if key in declared and declared[key].movable else None
            held = held_key(key) or held_prefix(moving.prefix if moving is not None
                                                else evidenced(found.path, prefix).prefix or prefix,
                                                key if moving is not None else None)
            counted = drafted_count(found.path, key, moving.prefix if moving is not None else prefix, files)
            asked = f"{found.path}: {quantity(counted, 'file', 'files')}. Declare it as a registry?"
            if answered_yes(answers.ask(f"{asked} {'[y/N]' if held else '[Y/n]'}", "n" if held else "y",
                                                  yes_no)):
                chosen.append(declaration(found.path, key, prefix, title))
            elif held:
                chosen.append(_Chosen(found.path, TAKEN, key, reason=held))
            else:
                declined = True
        single_held: list[declaring.Evidence] = []
        for path, reading in self._single_documents(tracked, [item.folder for item in chosen], readings):
            if reading.held:
                single_held.append(reading.evidence)
                continue
            offered = True
            folder, _, name = path.rpartition("/")
            folder = folder or ROOT
            key, prefix, title = reading.recognised
            held = held_key(key) or held_prefix(prefix, None)
            if answered_yes(answers.ask(f"{path}: a document cited by section. Declare it as a registry? "
                                        f"{'[y/N]' if held else '[Y/n]'}", "n" if held else "y", yes_no)):
                drafted = declaration(folder, key, prefix, title)
                chosen.append(replace(drafted, include=(name,), evidence=(*drafted.evidence, reading.evidence)))
            else:
                declined = True
        excluded: dict[str, str] = {}
        judged: set[str] = set()
        named = {item.folder for item in chosen}
        for found in folders:
            if not found.reported or found.path in named:
                continue
            holders = {held.prefix: key for key, held in declared.items()}
            twice = declaring.second_numbering(readings.titles(found), holders)
            default = declaring.EXCLUDE if twice is not None else declaring.JUDGE
            facts = declaring.folder_facts(found, twice, holders.get(twice))
            picked = answers.ask(f"{found.path}: {facts}. Declare it, exclude it, or judge it as it stands? "
                                 f"[{default}]", default, declaring.choice).lower()
            if picked == declaring.DECLARE:
                chosen.append(declaration(found.path, declaring.derived_key(found.path), found.prefix, None))
            elif picked == declaring.EXCLUDE:
                excluded[found.path] = answers.ask(f"  pattern [{found.path}/**]", f"{found.path}/**",
                                                   lambda value: declaring.pattern_problem(value, tracked))
            elif answers.given is not None:
                judged.add(found.path)
        fallback = beside = False
        if preset is None and not offered and drafted_root is None and not roots:
            fallback = answered_yes(answers.ask(declaring.fallback_question(len(folders)),
                                                "n" if folders else "y", yes_no))
            beside = bool(folders) and not fallback
            declined = declined or not fallback
        return _Decided(header, remote, branch, checked_out, folders, chosen, excluded, declined, fallback,
                        answers.given is not None, readings, commit, horizon, tuple(roots), frozenset(judged),
                        tuple(single_held), beside)

    def _single_documents(self, tracked: list[str], folders: list[str], readings: _Readings
                          ) -> list[tuple[str, declaring.SingleReading]]:
        """The markdown files of `tracked` the draft reads as a document of its own (ADR-26.2.26.3), in byte order of
        their paths: each that no folder of `folders` holds, that is none of the four names, and whose stem the draft
        recognises or that a link of another file targets by an anchor, read by `declaring.single_reading` over the
        heading rule the Document-form candidates propose for it alone."""
        links = readings.corpus()[2]
        anchored: dict[str, list[declaring.Linked]] = {}
        for link in links:
            if link.fragment and link.target != link.path:
                anchored.setdefault(link.target, []).append(link)
        out = []
        for path in sorted(tracked, key=lambda name: name.encode("utf-8", "surrogateescape")):
            folder, _, name = path.rpartition("/")
            if not path.endswith(".md") or name in NEVER_ENTRIES or any(part.startswith(".") for part in path.split("/")) \
                    or any(folder == held or held == ROOT or folder.startswith(held + "/") for held in folders):
                continue
            stem = declaring.recognised(path[:-len(".md")])
            if stem is None and path not in anchored:
                continue
            full = self.worktree / path
            if not clonefiles.regular(full):
                continue
            data = clonefiles.content(full)
            headings = heading_anchors(data)
            targeted = {link.fragment for link in anchored.get(path, [])}
            if stem is None and not any(anchor in targeted for _, anchor in headings):
                continue
            proposed = detect.propose_form(make_registry("x", "X", "X", 1, folder or ROOT, None, DEFAULT_POLICY),
                                           [(path, data)]).form
            if proposed is None or not any(rule.on == "heading" for rule in proposed.labels):
                continue
            table = node_table(data, "X-1", proposed)
            lines = {node.line for node in table.nodes if node.kind == "heading" and node.label is not None}
            anchors = {anchor for line, anchor in headings if line in lines}
            into = [link for link in anchored.get(path, []) if link.fragment in anchors]
            if stem is None and not into:
                continue
            out.append((path, declaring.single_reading(path, stem, len(lines), into)))
        return out

    def _root_reports(self, paths: list[str], held_key: Callable[[str], str | None] = lambda key: None,
                      held_prefix: Callable[[str, str | None], str | None] = lambda prefix, moving: None
                      ) -> tuple[_Chosen | None, list[dict[str, Any]]]:
        """The numbered records at the repository root among `paths` (ADR-26.2.21, `declaring.root_records`): when
        their names state one prefix, whose key and prefix no earlier declaration or Ledger holds (`held_key`,
        `held_prefix`), the Registry drafted at the root (`declaring.root_registry`) and no report; else a report per
        prefix, each with its count and `command`: for names stating no prefix, alone at the root, the declaration of
        the root with the key and the prefix left to choose; else each prefix's records moved into a folder and
        declared there, `git mv` when the index holds every one of them. Neither when the root holds none."""
        groups = declaring.root_records(paths)
        if len(groups) == 1 and groups[0].prefix is not None:
            key, title = declaring.root_registry(groups[0].prefix)
            if held_key(key) is None and held_prefix(groups[0].prefix, None) is None:
                return _Chosen(ROOT, ADDED, key, groups[0].prefix, title), []
        if len(groups) == 1 and groups[0].prefix is None:
            return None, [{"path": ROOT, "registry": None, "declared": False, "reason": NUMBERED_REASON,
                           "numbered": groups[0].numbered, "command": declaring.command(ROOT, None, None)}]
        reports = []
        for found in groups:
            moved = declaring.numbered_names(found)
            indexed = self.git.indexed(moved)
            reports.append({"path": "", "registry": None, "declared": False, "reason": ROOT_REASON,
                            "numbered": found.numbered, "prefix": found.prefix, "files": moved,
                            "command": declaring.move_command(found, all(name in indexed for name in moved))})
        return None, reports

    def _draft_debt(self, text: str, branch: str, given: _Answers, plan: bool) -> tuple[str, dict[str, Any]]:
        """The draft's fifth question (ADR-26.2.25.2 to .4): the debt its registries give (`_draft_findings`), asked per
        unit of `given` in byte order, the debt line before the first, a unit an earlier answer's pattern covers whole
        not asked; `text` with each answer written (`detect.add_citation_entries`), under `plan` every default taken
        and a comment above each unit's paths. Also `{"computed", "reason", "units"}`, every unit, in the order asked;
        `computed` false, with the stop's cause (`wire.debt_unjudged`), when that check cannot judge, and then
        nothing asked and no list written."""
        found = self._draft_findings(text, branch)
        if isinstance(found, Diagnostic):
            return text, wire.debt_unjudged(found, wire.INIT_COMMAND)
        findings, unregistered = found
        units = owed.units(findings)
        shown = [_with_unregistered(unit, unregistered) for unit in units]
        answered = owed.Answered()
        stake = wire.debt_stake_line(wire.DEBT_INIT_SUBJECT, shown)
        for unit, words in zip(units, shown):
            if owed.covered(unit, answered.patterns()):
                continue
            answer = given.ask(wire.debt_question(words), wire.DEBT_ANSWER, wire.debt_answer_problem,
                               (stake,) if unit is units[0] else (), wire.debt_candidate_lines(words)).lower()
            pattern = None
            if answer in (wire.HISTORY_ANSWER, wire.EXCLUDE_ANSWER):
                pattern = given.ask(wire.debt_pattern_prompt(words, answer), wire.debt_default_pattern(words),
                                    lambda value, unit=unit: owed.pattern_problem(value, unit))
            answered.take(unit, answer, pattern)
        comments = {unit.paths[0]: wire.debt_plan_comment(words) for unit, words in zip(units, shown)} if plan else None
        return detect.add_citation_entries(text, answered.lists(), comments), \
            {"computed": True, "reason": None, "units": shown}

    def _draft_findings(self, text: str, branch: str) -> tuple[list[tuple[str, str]], dict[str, str]] | Diagnostic:
        """The check the draft `text` would give (ADR-26.2.25.2, `_judged_draft`): each finding debt takes, as
        `(path, code)`, and each unregistered candidate of a Registry it declares, with that Registry's key
        (`_unregistered`); the first finding that stops the run when it cannot judge."""
        judged = self._judged_draft(text, branch, None)
        if isinstance(judged, Diagnostic):
            return judged
        outcome, state = judged
        return [(error.path, error.code) for error in outcome.errors if error.path is not None
                and checking.debt_code(error)], self._unregistered(outcome, state, state.registries)

    def _unregistered(self, outcome: checking.Outcome, state: DesiredState, keys: Iterable[str]) -> dict[str, str]:
        """Each file of the working tree that the initialisation `outcome` projects for a directory Registry of `keys`
        leaves an unregistered candidate, with that Registry's key (ADR-26.2.24.7): the draft's judgement holds it,
        never refused, but once the declaration lands every commit that changes it is refused `E-ENTRY-UNREGISTERED`,
        which debt never covers. A file whose name the template refuses is that refusal's, not this one's."""
        tree = WorktreeTree(self.git, WORKTREE, head_commit(self.git))
        out = {}
        for key in sorted(keys):
            registry, first = state.registries.get(key), outcome.projected.get(key)
            if registry is None or registry.is_file or not isinstance(first, converge.Initial):
                continue
            for member in judge(self.git, registry, first.head(), tree, self.index).unregistered:
                if registry.read(registry.locator(member)).kind != REFUSED:
                    out[member] = key
        return out

    def _judged_draft(self, text: str, branch: str | None, worktree_held: bool | None
                      ) -> tuple[checking.Outcome, DesiredState] | Diagnostic:
        """The check a configuration `text` in the working tree would give (ADR-26.2.25.2), and the state that judged
        it. With `worktree_held` None, `init`'s draft, which no default branch declares: the working tree judged with
        `text`, each Registry it declares judged as its initialisation (`Reach`'s `drafting`), its untracked candidates
        included; else, `setup declare`'s, the working tree with `text` in place of its configuration, judged as
        `check` judges it, a declaration with its own outcomes. The unfinished findings `check` allows in the working tree are among
        the outcome's errors. The first finding that stops the run, exit 2, or refuses the configuration, when it
        cannot judge."""
        source = text.encode("utf-8")
        if worktree_held is None:
            state = state_from({REGISTRIES_FILE: toml.loads(text)}, None, source, branch)
            tree = WorktreeTree(self.git, WORKTREE, head_commit(self.git), {REGISTRIES_FILE: source})
            reach = checking.Reach(self.git, self.index, WORKTREE, self._cache, self._ledgers_read, opened=tree,
                                   drafting=True)
            reach.__dict__["configured"] = (tree, state, [], True,
                                            checking.Declaration(tree.kind, tuple(sorted(state.registries))))
        else:
            reach = checking.Reach(self.git, self.index, WORKTREE, self._cache, self._ledgers_read,
                                   {REGISTRIES_FILE: source})
        outcome = checking.run(self.git, self.index, WORKTREE, False, self._cache, self._ledgers_read, reach=reach)
        stopped = [error for error in outcome.errors if CATALOG[error.code].exit == 2]
        judging = reach.configured[1] if not reach.shallow else None
        if stopped or judging is None:
            return (stopped or outcome.errors)[0]
        return replace(outcome, errors=[*outcome.errors, *outcome.unfinished]), judging

    def _held_by_records(self, state: DesiredState) -> tuple[dict[str, str], dict[str, str]]:
        """The keys and the prefixes a draft may not declare, each with why (ADR-26.2.23): each key a Ledger, or a copy of
        one (ADR-1.2), is kept under and each prefix it records, and each prefix a floor holds, as last fetched for `state`'s
        remote."""
        allocator = self.allocator(state)
        keys: dict[str, str] = {}
        prefixes: dict[str, str] = {}
        held = {**allocator.local_view(), **{key: copy.commit for key, copy in allocator.copies().items()}}
        for key, recorded in sorted(ledger.recorded_prefixes(self.git, held).items()):
            keys[key] = f"{key} recorded by the ledger {ledger.ledger_ref(key)}"
            for prefix in recorded:
                prefixes.setdefault(prefix, f"{prefix} recorded by the ledger {ledger.ledger_ref(key)}")
        for prefix in sorted(allocator.floors()):
            prefixes.setdefault(prefix, f"{prefix} recorded by the floor {ledger.floor_ref(prefix)}")
        return keys, prefixes

    def _draft_defaults(self) -> tuple[str, str]:
        """The project's name and the allocator's remote a draft proposes (ADR-26.2.3): the working tree's folder name,
        lowercased, each run of other characters than `a-z`, `0-9` and `-` made one `-`, `project` when that is no name;
        `origin` when the clone has it, else its first remote, else none (Local mode)."""
        remotes = self.git.remotes()
        name = _PROJECT_NAME.sub("-", self.worktree.name.lower()).strip("-")
        return (name if declaring.PROJECT_NAME.match(name) else "project",
                "origin" if "origin" in remotes else (remotes[0] if remotes else ""))

    def _derived_scope(self, remote: str) -> str | None:
        """The scope a draft proposes (ADR-33.2.1): derived from the URL of the allocator's `remote`
        (`declare.scope_of_url`), never from the folder; None in Local mode, or when the URL gives no scope."""
        if not remote:
            return None
        url = self.git.run("config", "--get", f"remote.{remote}.url")
        return declaring.scope_of_url(url.text.strip()) if url.returncode == 0 else None

    def _draft_header(self, name: str, remote: str, scope: str | None = None) -> tuple[str, str, str | None, str | None]:
        """The configuration's `schema` line and its `[project]` and `[allocator]` tables as the draft writes them
        (ADR-26.2.3), for the project `name`, its `scope` when it has one (ADR-33.2.1), and the allocator `remote`,
        none for Local mode, which names the default branch (`_local_branch`); then `[horizon] start`, the newest
        ever declared (ADR-6.2, RUL-159.3), when one was. Also the default branch, the branch checked out, None on a
        detached `HEAD`, and that start."""

        checked_out = self._checked_out()
        branch = recorded_head(self.git, remote) if remote else self._local_branch(checked_out)
        template = resources.files("tessr.config").joinpath("draft.toml").read_text("utf-8")
        if remote:
            template = template.replace(DRAFT_BRANCH_LINE, "")
        text = template.replace("__PROJECT__", name).replace("__BRANCH__", branch).replace("__REMOTE__", remote)
        if scope is not None:
            text = text.replace(f'name = "{name}"\n', f'name = "{name}"\nscope = "{scope}"\n', 1)
        horizon = horizons.newest_horizon(self.git, remote, self.git.resolve(source_ref(branch, remote)))
        if horizon is not None:
            text += f'\n[horizon]\nstart = "{horizon}"\n'
        return text, branch, checked_out, horizon

    def _tracked_paths(self, remote: str, branch: str) -> list[str]:
        """The paths `init` finds folders of documents among (ADR-26.2.21): the files of the default branch `branch`'s
        commit, as last fetched from `remote`; while that branch has no commit, what `git add` would add, the index and
        the untracked files git does not ignore, in one process."""
        commit = self.git.resolve(source_ref(branch, remote))
        listed = (self.git.check("ls-tree", "-r", "-z", "--name-only", commit) if commit is not None
                  else self.git.check("ls-files", "-z", "--cached", "--others", "--exclude-standard")).stdout
        return [record.decode("utf-8", "surrogateescape") for record in listed.split(b"\0") if record]

    def _validate_landed(self) -> dict[str, Any]:
        """The chain's validation (ADR-26.2.3): `tessr setup validate`'s, after a refusal, with the draft's `next`, of
        a default branch that holds no configuration file, or in Local mode no commit yet."""
        branch, remote = worktree_pointers(self.git)
        if remote == "":
            ref = source_ref(branch, remote)
            commit = self.git.resolve(ref)
        elif remote_empty(self.git, remote):
            branch = recorded_head(self.git, remote)
            ref, commit = source_ref(branch, remote), None
        else:
            ref, commit, branch, _ = locate_coordinate(self.git)
        spec = f"{commit}:{REGISTRIES_FILE}"
        if commit is None or self.git.read_paths([spec])[spec] is None:
            raise _Unlanded(fail(
                "E-CONFIG-SOURCE", ref, "the default branch holds no configuration, which every later step of "
                       "init reads", f"{REGISTRIES_FILE} committed on {branch}",
                       "no commit" if commit is None else f"commit {commit}, without it",
                       drafted_line(self.git, remote, branch)).diagnostics[0])
        return self.validate("default")

    def _checked_out(self) -> str | None:
        """The branch checked out, None on a detached `HEAD`."""
        return checked_out(self.git)

    def _local_branch(self, checked_out: str | None) -> str:
        """Local mode's default branch, which no remote names (ADR-1.2): the first branch the repository holds
        of the one git's `init.defaultBranch` names, `main` and `master`, the branch it integrates on; else the branch
        checked out, which in a repository with no commit is the branch `HEAD` names."""
        named = self.git.run("config", "--get", "init.defaultBranch")
        candidates = [*([named.text.strip()] if named.returncode == 0 and named.text.strip() else []), "main", "master"]
        held = self.git.refs(*(f"refs/heads/{branch}" for branch in candidates))
        found = next((branch for branch in candidates if f"refs/heads/{branch}" in held), None)
        if found is not None:
            return found
        if checked_out is None:
            raise fail("E-CONFIG-SOURCE", "HEAD", "the default branch cannot be determined",
                       "a checked-out branch", "a detached HEAD",
                       "check out the default branch, then init again: tessr init")
        return checked_out

    def _markdown_files(self, path: str) -> list[str]:
        if not clonefiles.is_folder(self.worktree / path):
            return []
        listed = WorktreeTree(self.git, WORKTREE, head_commit(self.git)).files(path)
        return sorted((name for name in listed if name.endswith(".md")),
                      key=lambda name: name.encode("utf-8", "surrogateescape"))

    def _held_names(self, registry: Registry, proposed: Registry, naming: detect.Proposal, files: list[str],
                    held: dict[int, str] | None, counter: int, commit: str | None) -> detect.HeldNames | None:
        """What the names of `files` hold and `proposed` does not read (`detect.held_names`), the greatest number known being
        that of the names, of the Ledger's `counter` or of the files that the history of the default branch's `commit`
        shows removed."""
        found = detect.held_names(registry, proposed, naming, files, held or {}, counter)
        if found is None or not found.asked or commit is None:
            return found
        gone = converge.stated_history(self.git, self.index, replace(proposed, candidates=CANDIDATES_NUMBERED), commit,
                                       registry.horizon)["removed"]
        return replace(found, last=max(found.last, *gone, 0))

    def _names_taken(self, answers: _Answers, registry: Registry, commit: str | None, held: dict[int, str] | None = None,
                     counter: int = 0, records: dict[int, str] | None = None, ended: str | None = None,
                     rerun: str = "") -> detect.Taken | None:
        """How the owner of `registry`, over its folder, says that the names give the numbers which its declaration does not
        read (ADR-26.2.21): asked once for the folder, the default no, and None for no, for a folder whose names do not
        settle it and for one that declares its answer. `ended`, the question at which a terminal's input ended, refuses
        `E-DECLARE-ASK`, its route `rerun`."""
        files = self._markdown_files(registry.path)
        naming, _, proposed = _naming(registry, files, held, records)
        found = self._held_names(registry, proposed, naming, files, held, counter, commit)
        if found is None or not found.asked:
            return None
        if ended is not None and found.question == f"{ended} [y/N]":
            raise fail("E-DECLARE-ASK", registry.path, "the input ended before every folder was answered, and nothing was "
                       "written", f"an answer to {ended.removesuffix('.')}", "the end of input", rerun)
        return found.taken if answered_yes(answers.ask(found.question, "n", yes_no)) else None

    def _left_unnumbered(self, registry: Registry, files: Collection[str], held: dict[int, str],
                         storages: Collection[str]) -> dict[str, Any] | None:
        """The `no entry:` line of `registry`, as proposed (`detect.no_entry`), `files` those that another line names. No file
        of `storages`, the other registries', nor of a folder below that holds a numbering of its own, is its own."""
        inner = [path for path in storages if registry.contains(path)]
        names = worktree_names(self.worktree, registry, inner)
        entered = {number for kind, number in names.values() if kind == READ} | held.keys()
        left = {name: number for name, (kind, number) in names.items() if kind == OUT and number not in entered
                and registry.repo_path(name) not in files}
        if left:
            below = self._numberings_below(registry.path, inner) if not registry.at_root else []
            left = {name: number for name, number in left.items()
                    if not any(registry.repo_path(name).startswith(folder + "/") for folder in below)}
        return detect.no_entry(registry, left, entered)

    def _propose(self, registry: Registry, texts: dict[str, str], held: dict[int, str] | None = None,
                 records: dict[int, str] | None = None, readings: _Readings | None = None,
                 taken: detect.Taken | None = None, storages: Collection[str] = (),
                 counter: int = 0, commit: str | None = None
                 ) -> tuple[dict[str, str], dict[str, Any], Registry, list[tuple[str, bytes]]]:
        """The full proposal for one registry (file_name, exclude, document form) and the edited
        configuration texts; the documents are read from the working tree, and a `"named"` storage's template is
        written even when it is the default, since it alone says which files are candidates (ADR-5.2). Also the
        registry as proposed (its template, excludes and document
        form) and its candidate documents under it, which the shape reads. Under `"named"`, the files the report
        judges are the template's; the others are listed apart, `not_candidates`. `held` and `records` are `_naming`'s;
        the report names each duplicate, `duplicates`, and the challenger not proposed, `not_proposed` (ADR-26.2.21).
        `taken`, how the owner said that the names give the numbers, is written; else `names` says what they hold
        (`_held_names`), and `no_entry`, the numbers of the files that are no candidate, but those of
        `storages`, the other registries'."""
        files = self._markdown_files(registry.path)
        naming, exclude, judged = _naming(registry, files, held, records, taken)
        companions = _entry_folders(judged, files, _plain_beside_records(judged, files)) if held is None else []
        if companions:
            registry = replace(registry, candidates=CANDIDATES_NAMED)
            texts = {**texts, REGISTRIES_FILE: detect.set_storage_key(texts[REGISTRIES_FILE], registry.key,
                                                                      detect.CANDIDATES_KEY, CANDIDATES_NAMED)}
            naming, exclude, judged = _naming(registry, files, held, records, taken)
        names = self._held_names(registry, judged, naming, files, held, counter, commit)
        said = {registry.repo_path(locator) for item in naming.duplicates for locator in item.locators} | (
            {registry.repo_path(locator) for locator, _ in names.files} if names is not None else set())
        unnumbered = self._left_unnumbered(judged, said, held or {}, storages)
        documents = [(path, clonefiles.content(self.worktree / path)) for path in files if judged.is_candidate(path)]
        form = detect.propose_form(judged, documents)
        judged, included, evidence, withheld = self._reserved_documents(judged, registry.exclude, files, form.form,
                                                                        readings)
        documents += [(path, clonefiles.content(self.worktree / path)) for path in included]
        registries = texts[REGISTRIES_FILE]
        if judged.include != registry.include:
            registries = detect.set_storage_key(registries, registry.key, detect.INCLUDE_KEY, list(judged.include))
        exclude = judged.exclude
        if judged.candidates != registry.candidates:
            registries = detect.set_storage_key(registries, registry.key, detect.CANDIDATES_KEY, judged.candidates)
        if naming.template != registry.template.source:
            registries = detect.set_storage_key(registries, registry.key, detect.FILE_NAME_KEY, naming.file_name)
        if judged.named and naming.file_name is None and detect.FILE_NAME_KEY not in toml.loads(registries)[
                "registries"][registry.key][detect.STORAGE_TABLE]:
            registries = detect.set_storage_key(registries, registry.key, detect.FILE_NAME_KEY, naming.template)
        if exclude != registry.exclude:
            registries = detect.set_storage_key(registries, registry.key, detect.EXCLUDE_KEY, list(exclude) or None)
        if form.form != registry.form:
            registries = detect.set_document_form(registries, registry.key, form.form)
        named = [path for path in files if not judged.named or judged.template_names(path)]
        unnamed = [path for path in files if judged.named and not judged.template_names(path)
                   and not judged.excluded(judged.locator(path)) and not judged.included(path)]
        plain = _plain_beside_records(judged, files)
        report = {"registry": registry.key, "path": registry.path, "declared": registry.template.source,
                  "template": naming.template, "file_name": naming.file_name, "files": naming.rows_json(judged, named),
                  **({"not_candidates": unnamed} if unnamed else {}), **({"not_numbered": plain} if plain else {}),
                  **({"entry_folders": companions} if companions else {}),
                  **({"names": names.to_json()} if names is not None else {}),
                  **({"no_entry": unnumbered} if unnumbered is not None else {}),
                  "exclude": list(exclude), "declared_exclude": list(registry.exclude),
                  **({"include": list(judged.include)} if judged.include else {}),
                  "evidence": [item.to_json() for item in evidence], "held": [item.to_json() for item in withheld],
                  "document": form.form.to_json() if form.form is not None else None,
                  "declared_document": registry.form.to_json() if registry.form is not None else None,
                  "rules": [coverage.to_json() for coverage in form.coverage], "dropped": form.dropped,
                  "held_rule": form.held.to_json() if form.held is not None else None,
                  "duplicates": [self._duplicate(registry, item, records) for item in naming.duplicates],
                  "not_proposed": None if naming.not_proposed is None else {
                      "template": naming.not_proposed.template, "numbered": naming.not_proposed.numbered,
                      "refused": naming.not_proposed.refused, "first_refused": naming.not_proposed.first_refused,
                      "duplicated": naming.not_proposed.duplicated}}
        proposed = replace(judged, form=form.form, shape=registry.shape)
        return {**texts, REGISTRIES_FILE: registries}, report, proposed, documents

    def _reserved_documents(self, registry: Registry, declared: tuple[str, ...], files: list[str],
                            form: DocumentForm | None, readings: _Readings | None
                            ) -> tuple[Registry, list[str], list[declaring.Evidence], list[declaring.Evidence]]:
        """The files of the four names (`NEVER_ENTRIES`) of `registry`'s folder its template does not number, that
        `include` brings in (ADR-26.2.26.4): each that holds at least one labelled node under the proposed `form`,
        reading with no form error, and that a link of another file of the Citation scope targets; the registry with
        them in `include` and out of the proposed `exclude`, those files, and the evidence line of each. A file with
        one of the two pieces of evidence stays out, with its `held:` line; one a declared `exclude` pattern covers is
        the owner's choice, and left as it is."""
        included: list[str] = []
        evidence: list[declaring.Evidence] = []
        withheld: list[declaring.Evidence] = []
        reserved = [path for path in files if path.rsplit("/", 1)[-1] in NEVER_ENTRIES
                    and not registry.is_file and not registry.named
                    and registry.read(registry.locator(path)).kind != NUMBERED
                    and not registry.included(path)
                    and wildmatch.first(declared, registry.locator(path)) is None]
        if not reserved:
            return registry, included, evidence, withheld
        readings = readings if readings is not None else _Readings(self, self._candidate_paths(), [])
        links = readings.corpus()[2]
        for path in reserved:
            table = node_table(clonefiles.content(self.worktree / path), registry.entry_id(1), form, registry.slugs)
            nodes = [node for node in table.nodes if node.label is not None] if not table.errors and form else []
            citing = [link for link in links if link.target == path and link.path != path]
            item = declaring.reserved_evidence(registry.key, registry.locator(path), path, nodes, citing)
            if nodes and citing:
                included.append(path)
                evidence.append(item)
            elif nodes or citing:
                withheld.append(item)
        if included:
            locators = {registry.locator(path) for path in included}
            registry = replace(registry, include=(*registry.include, *sorted(locators, key=lambda name: name.encode("utf-8"))),
                               exclude=tuple(pattern for pattern in registry.exclude
                                             if not any(wildmatch.matches(pattern, locator) for locator in locators)))
        return registry, included, evidence, withheld

    def _redirects(self, registry: Registry, item: detect.Duplicate) -> dict[str, str]:
        """Each file of the duplicate `item` of `registry` that is a redirect to another file of it, read in the working
        tree (ADR-26.2.21), to that file; paths from the repository root, in the order of the duplicate's."""
        paths = [registry.repo_path(locator) for locator in item.locators]
        found = {path: redirect(path, clonefiles.content(self.worktree / path), paths) for path in paths}
        return {path: to for path, to in found.items() if to is not None}

    def _duplicate(self, registry: Registry, item: detect.Duplicate, records: dict[int, str] | None) -> dict[str, Any]:
        """A report's item for the number two files or more of `registry` state (ADR-26.2.21): its id, its files, each
        redirect among them to the file it links (`redirects`), and, when its owner named the record, that file
        (`record`)."""
        redirects = self._redirects(registry, item)
        record = (records or {}).get(item.number)
        return {"id": registry.entry_id(item.number), "paths": [registry.repo_path(locator) for locator in item.locators],
                "redirects": [{"path": path, "to": to} for path, to in redirects.items()],
                **({"record": registry.repo_path(record)} if record is not None else {})}

    def _shape_entries(self, state: DesiredState, registry: Registry,
                       documents: list[tuple[str, bytes]]) -> list[detect.ShapeEntry]:
        """The entries `detect` reads for a shape: a directory registry's candidate documents, each named by
        the id its template gives it (else its path); a file registry's heading rows, as its declared row form reads
        them. A registry of table rows has none."""
        pattern = token_pattern(state.prefixes(), state.relaxed())

        def cited(path: str, data: bytes) -> tuple[tuple[int, int, int, str], ...]:
            return tuple((citation.line, citation.start, citation.end, citation.address)
                         for citation in scan_bytes(path, data, pattern))

        if not registry.is_file:
            out = []
            for path, data in documents:
                parsed = registry.read(registry.locator(path))
                entry_id = registry.entry_id(parsed.number) if parsed.kind == NUMBERED else path
                out.append(detect.ShapeEntry(entry_id, outline(data, registry.form), cited(path, data)))
            return out
        if registry.rows.on == rowform.TABLE:
            return []
        data = self._file_bytes(registry)
        out = []
        for row in self.index.rows(data, registry).rows if data is not None else []:
            piece = data[row.start:row.end]
            out.append(detect.ShapeEntry(row.key, outline(piece, registry.form, row=True), cited(registry.path, piece),
                                         row.line - 1))
        return out

    def _propose_shape(self, state: DesiredState, registry: Registry, documents: list[tuple[str, bytes]],
                       texts: dict[str, str], granted: dict[str, str]) -> tuple[dict[str, str], dict[str, Any] | None]:
        """The shape proposal or report for one registry, and the configuration texts with the proposed shape."""
        owners = checking.owner_keys(state)
        proposal = detect.propose_shape(registry, self._shape_entries(state, registry, documents), owners, granted,
                                        state.names.key if state.names is not None else None)
        if proposal is None:
            return texts, None
        if proposal.shape is not None:
            texts = {**texts, REGISTRIES_FILE: detect.set_shape(texts[REGISTRIES_FILE], registry.key, proposal.shape)}
        return texts, {**proposal.to_json(), "declared": registry.shape is not None}

    def _drafted(self, preset: str | None, decided: _Decided, plan: bool = False
                 ) -> tuple[str | None, list[dict[str, Any]]]:
        """The one writer of a draft (ADR-26.2.23): `decided`, its answers, rendered as the configuration's text, None
        when every answer declined, and the proposals its text names. Each folder declared, in answer order: a table
        appended at it, said so (`added`) only beside a `preset`'s registries, a preset's table moved there, its
        prefix and title as answered (`moved`), or a preset's table already there; a folder whose recognised key is
        held, reported with why. Detection runs on every folder declared, its markdown files read in the
        working tree; then every registry drafted gets `check_links = false` by the one rule (`_links_rule`), when a
        markdown file of it holds a link C5 would refuse (those links do not red the declaring commit, and
        `tessr status` names them), and each proposal carries the value its table declares. Then each numbered folder
        it does not recognise and does not declare is reported, with the `tessr setup declare` that declares it, or as
        a second numbering of a drafted prefix (`_reported`). With no registry declared: the default registry when
        answered so, nothing when an answer declined or a terminal gave the answers, the text as it stands under
        `plan`, else `E-INIT-EMPTY`, its `next` each reported folder's declaration (`_init_empty_next`). The excluded
        patterns end the text, in answer order; under `plan`, when it declares no registry, each folder reported with
        its declaration follows them, its question and its table commented (`_commented_declaration`, ADR-26.2.24.2):
        the plan is then the written form of the questions, never `E-INIT-EMPTY`, and a plan that declares a registry
        stays the bytes `--defaults` writes. Refuses, before anything is written, a folder holding a file the proposal refuses
        (E-FORM-NAME); a file it does not number is simply unregistered."""
        texts = {REGISTRIES_FILE: decided.header}
        proposals: list[dict[str, Any]] = []
        errors: list[Diagnostic] = []
        for item in decided.chosen:
            if item.how == TAKEN:
                proposals.append({"path": item.folder, "registry": item.key, "declared": False, "reason": item.reason,
                                  "file_name": None, "template": None,
                                  "files": [{"path": path, "outcome": NOT_NUMBERED, "id": None}
                                            for path in self._markdown_files(item.folder)]})
                continue
            text = texts[REGISTRIES_FILE]
            drafted: dict[str, str] = {}
            if item.how == ADDED:
                text = detect.append_registry(text, item.key, item.prefix, item.title, item.folder,
                                              CANDIDATES_NAMED if item.folder == ROOT or item.include else None)
                if item.include:
                    text = detect.set_storage_key(text, item.key, detect.INCLUDE_KEY, list(item.include))
                drafted = {"drafted": ADDED} if preset is not None else {}
            elif item.how == MOVED:
                held = toml.loads(text)["registries"][item.key]
                text = detect.set_storage_key(text, item.key, detect.PATH_KEY, item.folder)
                for name, value in (("prefix", item.prefix), ("title", item.title)):
                    if held[name] != value:
                        text = detect.set_registry_string(text, item.key, name, value)
                drafted = {"drafted": MOVED, "from": item.moved_from}
            texts = {**texts, REGISTRIES_FILE: text}
            declaration = toml.loads(text)
            decl = declaration["registries"][item.key]
            reg = make_registry(item.key, decl["prefix"], decl["title"], decl["counter_start"], item.folder, None,
                                declaration["project"].get("slugs", DEFAULT_POLICY),
                                candidates=decl[detect.STORAGE_TABLE].get(detect.CANDIDATES_KEY, CANDIDATES_ALL),
                                include=tuple(decl[detect.STORAGE_TABLE].get(detect.INCLUDE_KEY, ())))
            texts, report, proposed, _ = self._propose(
                reg, texts, None, dict(item.records), decided.readings, item.taken,
                [other.folder for other in decided.chosen if other.how != TAKEN and other.folder != item.folder], 0,
                decided.commit)
            errors.extend(converge.form_name_error(reg, row["path"], reg.read(reg.locator(row["path"])))
                          for row in report["files"] if row["outcome"] == REFUSED)
            off = [path for path, _ in adoption.stating_off_template(proposed, self._markdown_files(proposed.path))]
            proposals.append({**report, "declared": True, **drafted, **({"off_template": off, "prefix": reg.prefix} if off else {}),
                              "evidence": [*(found.to_json() for found in item.evidence), *report["evidence"]],
                              "held": [*(found.to_json() for found in item.held), *report["held"]]})
        if errors:
            raise _single(errors)
        drafted_keys = [item["registry"] for item in proposals if item["declared"]]
        texts = {**texts, REGISTRIES_FILE: self._links_rule(texts[REGISTRIES_FILE], drafted_keys,
                                                            decided.readings.parsed)}
        tables = toml.loads(texts[REGISTRIES_FILE]).get("registries", {})
        for item in proposals:
            if item["declared"]:
                item[CHECK_LINKS] = tables[item["registry"]].get(CHECK_LINKS, True)
        named = {item.folder for item in decided.chosen if item.how != TAKEN}
        proposals += _reported(tables, [found for found in decided.folders if found.path not in named],
                               decided.readings.titles, decided.excluded, decided.judged)
        proposals.extend(decided.roots)
        if not tables:
            if decided.fallback:
                folder, (key, prefix, title) = declaring.FALLBACK_FOLDER
                texts = {REGISTRIES_FILE: self._links_rule(detect.append_registry(texts[REGISTRIES_FILE], key, prefix,
                                                                                  title, folder), [key],
                                                           decided.readings.parsed)}
            elif decided.beside and plan:
                return None, proposals
            elif decided.beside:
                raise _Undrafted(fail(
                    "E-INIT-EMPTY", REGISTRIES_FILE, "init recognises none of your folders of documents, and creates "
                    "docs/adr beside them only on a yes", "a folder it recognises, or yes to docs/adr",
                    f"{quantity(len(decided.folders), 'folder of documents', 'folders of documents')}, none numbered "
                    "or recognised", _init_empty_next(proposals)).diagnostics[0], proposals)
            elif decided.declined or decided.asked:
                return None, proposals
            elif not plan and decided.roots and not decided.folders:
                numbered = sum(root["numbered"] for root in decided.roots)
                raise _Undrafted(fail(
                    "E-INIT-EMPTY", REGISTRIES_FILE, "your numbered documents are at the repository root, where init "
                    "drafts no registry for them, and declares none beside them", "a registry that holds them",
                    f"{quantity(numbered, 'numbered document', 'numbered documents')} at the repository root",
                    _init_empty_next(proposals)).diagnostics[0], proposals)
            elif not plan:
                raise _Undrafted(fail(
                    "E-INIT-EMPTY", REGISTRIES_FILE, "init recognises none of your folders of documents, and declares "
                    "no registry at a folder that does not exist beside them", "a folder it recognises",
                    f"{quantity(len(decided.folders), 'folder of documents', 'folders of documents')}, none "
                    "recognised", _init_empty_next(proposals)).diagnostics[0], proposals)
        if tables or decided.fallback:
            texts, proposals = self._empty_proposals(texts, proposals)
        text = detect.append_citation_excludes(texts[REGISTRIES_FILE], list(decided.excluded.values()))
        if not tables and not decided.fallback:
            text += "".join(self._commented_declaration(preset, decided, found, proposal)
                            for found in decided.folders for proposal in proposals
                            if proposal.get("reason") == NUMBERED_REASON and proposal["path"] == found.path)
            text += "".join(_commented_move(root) for root in decided.roots)
        return text, proposals

    def _commented_declaration(self, preset: str | None, decided: _Decided, found: declaring.Folder,
                               proposal: dict[str, Any]) -> str:
        """What `init --plan` writes for `found`, a numbered folder it does not recognise and reports with its
        declaration (ADR-26.2.24.2): an empty line, the question the terminal asks on it, then how to give each other
        answer; to declare it, the tables the terminal's `declare` gives, rendered by the one writer (`_drafted`) over
        the draft's head alone, each line commented, an empty line `#`. A folder whose key or prefix `_reported` left
        for the reader to choose has no table to uncomment: its declaration is named instead."""
        facts = declaring.folder_facts(found, None, None)
        lines = [f"# {found.path}: {facts}. Declare it, exclude it, or judge it as it stands? [{declaring.JUDGE}]"]
        key, prefix = proposal["registry"], found.prefix
        if key is None or prefix is None or "<" in proposal["command"]:
            lines.append(f"# To declare it, choose its key and prefix: {proposal['command']}")
            table = ""
        else:
            lines.append('# To declare it, delete the "# " that starts each line of the table below.')
            alone = replace(decided, chosen=[_Chosen(found.path, ADDED, key, prefix, declaring.derived_title(key))],
                            excluded={}, declined=False, fallback=False, asked=False)
            declared, _ = self._drafted(preset, alone)
            table = (declared or decided.header)[len(decided.header):].removeprefix("\n")
        lines.append(f'# To exclude it, add "{found.path}/**" to exclude under [citations] instead.')
        return "\n" + "".join(f"{visible(line)}\n" for line in lines) + "".join(
            f"# {line}" if line.strip() else "#\n" for line in table.splitlines(keepends=True))

    def _declares_something(self) -> None:
        """Refuse `E-INIT-EMPTY` a working tree's configuration that declares no registry and no global registry, as
        `init --plan`'s bytes saved with every table still commented declare (ADR-26.2.24.2); its `next` uncomments
        the tables. A file that does not parse is left to the validation that reads it."""
        try:
            parsed = toml.loads(ownfiles.text(self.worktree, REGISTRIES_FILE))
        except (UnicodeDecodeError, toml.TOMLDecodeError):
            return
        if parsed.get("registries") or parsed.get("global"):
            return
        raise fail("E-INIT-EMPTY", REGISTRIES_FILE, "the configuration declares no registry", "a registry declared",
                   "none", INIT_UNCOMMENT_NEXT)

    def _records(self, answers: _Answers, registry: Registry, recorded: tuple[str, ...] | list[str] = (),
                 taken: detect.Taken | None = None) -> tuple[tuple[int, str], ...]:
        """The file answered the record of each number two files of `registry`'s folder state (ADR-26.2.21): once per
        such number, in the order of the ids, `<folder>: <k> files state <id>. Which one is the record? [neither]`,
        each file on its own line below it, numbered from 1; the answer one of those numbers, or `neither`, the
        default, which leaves each file to the proposed `exclude`. Any other answer is asked again, its reason on its
        own line. A number one of the `recorded` files holds (`setup declare --record`, paths from the repository
        root) is answered by it, unasked; a file of `recorded` no such number holds, or a second one for a number, is
        refused `E-DECLARE-RECORD`."""
        naming = detect.propose(registry, self._markdown_files(registry.path), taken=taken)
        holders = {registry.repo_path(locator): (item.number, locator)
                   for item in naming.duplicates for locator in item.locators}
        chosen: dict[int, str] = {}
        for path in recorded:
            if path not in holders:
                stated = ", ".join(registry.entry_id(item.number) for item in naming.duplicates) or "none"
                raise fail("E-DECLARE-RECORD", path, f"{path} is no file of a number two files of {registry.path} "
                           f"state", f"a file of a duplicate: line ({stated})", path,
                           f"see the duplicates: {declaring.rerun(registry.path, None, registry.prefix, None)} --plan")
            number, locator = holders[path]
            if chosen.get(number, locator) != locator:
                raise fail("E-DECLARE-RECORD", path, f"--record names two files of {registry.entry_id(number)}",
                           "one record per number", f"{registry.repo_path(chosen[number])} and {path}",
                           "keep one --record for it")
            chosen[number] = locator
        out = []
        for item in naming.duplicates:
            if item.number in chosen:
                out.append((item.number, chosen[item.number]))
                continue
            redirects = self._redirects(registry, item)
            listed = tuple(f"  {at} {marked(registry.repo_path(locator), redirects)}"
                           for at, locator in enumerate(item.locators, 1))
            count = len(item.locators)

            def problem(value: str, count: int = count) -> str | None:
                if value.lower() == declaring.NEITHER or 1 <= (number_of(value) or 0) <= count:
                    return None
                return f"answer a number from 1 to {count}, or {declaring.NEITHER}"
            answer = answers.ask(f"{registry.path}: {count} files state {registry.entry_id(item.number)}. Which one "
                                 f"is the record? [{declaring.NEITHER}]", declaring.NEITHER, problem, listed=listed)
            if answer.lower() != declaring.NEITHER:
                out.append((item.number, item.locators[int(answer) - 1]))
        return tuple(out)

    def _empty_proposals(self, texts: dict[str, str], proposals: list[dict[str, Any]]
                         ) -> tuple[dict[str, str], list[dict[str, Any]]]:
        """`proposals` with one more for each registry the draft declares and no proposal names, in declaration order
        (ADR-26.2.14): a registry at a folder holding no markdown file, `"files": []`, so that the draft names every
        prefix its `next:` makes permanent."""
        declaration = toml.loads(texts[REGISTRIES_FILE])
        named = {item["registry"] for item in proposals if item["declared"]}
        for key, decl in declaration["registries"].items():
            if key in named:
                continue
            reg = make_registry(key, decl["prefix"], decl["title"], decl["counter_start"],
                                decl[detect.STORAGE_TABLE]["path"], None,
                                declaration["project"].get("slugs", DEFAULT_POLICY))
            texts, report, _, _ = self._propose(reg, texts)
            proposals.append({**report, "declared": True, "evidence": [], "held": []})
        return texts, proposals

    def _undeclared(self, selected: list[str], commit: str | None) -> list[str]:
        """The registries of `selected` the default branch's commit (`commit`, as last fetched, `None` when the branch
        has no commit) does not declare: those `detect` writes `check_links` for, by the one rule (`_links_rule`,
        UGD-2); a registry the branch declares is never given the key."""
        committed = checking.plain_config(self.git, commit)[REGISTRIES_FILE] if commit is not None else {}
        declared = committed.get("registries") if isinstance(committed.get("registries"), dict) else {}
        return [key for key in selected if key not in declared]

    def _form_next(self, proposed: Registry, committed: dict[str, Registry] | None) -> str | None:
        """The document form's next (AC-279, AC-280) when the default branch's configuration (`committed`,
        `_detection`) declares the `proposed` registry's key with a document form other than the proposed one: `tessr
        registry migrate <key> --plan` for a pair a migration rewrites, else the form change landed in its own commit
        and the citations corrected after it (UGD-7.1); None when the branch has no commit, its configuration is absent
        or holds a defect, or it does not declare the key: a registry it does not declare has no address to move."""
        from ..migrations import migrate as migration

        if committed is None or proposed.key not in committed or committed[proposed.key].form == proposed.form:
            return None
        if supported_pair(committed[proposed.key].form, proposed.form) is None:
            return migration.FORM_CHANGE_NEXT
        return f"tessr registry migrate {proposed.key} --plan"

    def detect(self, keys: list[str], plan_only: bool, shape: bool = False, answers: list[str] | None = None,
               ended: str | None = None) -> dict[str, Any]:
        """Propose each registry's file-name template, exclude patterns and document form, its entry
        shape, `check_links` by the one rule (`_links_rule`) for a registry the default branch does not
        declare (UGD-2); a file registry gets the shape alone, read through its declared rows.
        `plan_only` writes nothing, otherwise the diff is written to the working-tree configuration files, and nothing
        else is touched. A key that is not declared is refused `E-MINT-REGISTRY`,
        its `next` the declaration of the folder it names when it names a folder no registry's storage holds
        (ADR-26.2.19); a write that would make a change in flight one `check` refuses as mixed, `E-DETECT-MIXED`
        (`_unmixed`, ADR-26.2.21). A folder whose names hold numbers that its Registry does not read is asked about at a
        terminal, whose `answers` so far go with each request, as `setup declare`'s do, `ended` too (`_names_taken`): the
        question is then the answer, `ask`, and nothing is written."""
        state = validate_worktree(self.git)
        unknown = sorted(set(keys) - set(state.registries))
        if unknown:
            declared = ", ".join(state.registries)
            raise _single([Diagnostic("E-MINT-REGISTRY", key, "unknown registry", f"one of {declared}",
                                      f'"{key}"', declaring.declaring_next(key) if self._undeclared_folder(state, key)
                                      else "name a registry declared in .tessera/registries.toml")
                           for key in unknown])
        self._scope_read(state)
        selected = [key for key in state.registries if key in keys] if keys else list(state.registries)
        raw = ownfiles.held(self.worktree, REGISTRIES_FILE).decode("utf-8")
        ending = detect.line_ending(raw)
        before = detect.as_lf(raw, ending)
        commit = self.coordinate()
        given = _Answers(None if plan_only or answers is None else answers)
        view = self._view(state)
        try:
            taken = {key: self._names_taken(
                given, state.registries[key], commit,
                {row.number: row.locator for row in view[key].rows} if view.get(key) is not None else None,
                view[key].counter if view.get(key) is not None else 0, ended=ended,
                rerun=f"to answer at a terminal: {suggested('tessr setup detect', keys)}; to read what the names hold: "
                      f"{suggested('tessr setup detect', keys, '--plan')}")
                     for key in selected if not state.registries[key].is_file}
        except _Asking as asked:
            return {"ask": asked.to_json()}
        text, reports = self._detection(state, selected, before, commit, shape=shape, taken=taken)
        carried = self._debt_renames(state)
        for old, new in carried:
            text = detect.rewrite_patterns(text, "debt", old, new)
        dropped = self._debt_left_empty(text) if toml.loads(text).get("citations", {}).get("debt") else []
        text = detect.drop_citation_entries(text, "debt", set(dropped))
        deferred: list[dict[str, Any]] = []
        landing = None
        if text != before and not plan_only:
            self._unmixed(detect.with_ending(text, ending), keys)
            split = self._configuration_change(None)[1] is None and self._configuration_change(text)[0]
            if split:
                text, deferred = self._first_part(before, text, selected)
            self._write_configuration(raw, detect.with_ending(text, ending))
            landing = self._part_next(keys) if deferred else None
        diff = detect.unified_diff(REGISTRIES_FILE, before, text)
        configuration = {"source": WORKTREE, **({"declared_from": commit} if commit is not None else {})}
        return {"plan": plan_only, "diff": diff, "written": text != before and not plan_only,
                "registries": reports, "configuration": configuration, "deferred": deferred, "next": landing,
                "debt_renames": [{"from": old, "to": new} for old, new in carried], "debt_dropped": dropped}

    def _debt_left_empty(self, text: str, drafting: str | None = None) -> list[str]:
        """Each `citations.debt` path the configuration `text` leaves holding no finding the gate judges (ADR-8.2,
        ADR-26.2.21: `detect` and `setup declare` write no change the gate refuses), in the order the list writes
        them: each entry the working tree judged with `text` finds `E-DEBT-STALE` for a file present that holds none
        (`checking.NO_DEBT_FOUND`); and each entry naming a file present that `text`'s own `citations.exclude` or
        `citations.history` matches, `E-DEBT-STALE`'s two other reasons `tessr fix` removes. Those two are read from
        `text`'s lists, never from the check's: until `text` lands, the default branch's lists judge a finding already
        there (AC-393), and once they are `text`'s that file is never judged, so its entry is stale whatever it holds,
        while a pattern the default branch holds and `text` removes leaves the entry needed. A file gone is not one: it
        is carried over its exact rename (`_debt_renames`), or stays refused; nor is a folder, whose `next:` names its
        files. `drafting`, the default branch when it holds no configuration, `text` then
        judged as `init`'s draft is (`_judged_draft`). None when that check cannot judge."""
        judged = self._judged_draft(text, drafting, None if drafting is not None else True)
        if isinstance(judged, Diagnostic):
            return []
        outcome, _ = judged
        own = self._worktree_state(text)
        stale = {error.message.split(checking.STALE_LISTED, 1)[0] for error in outcome.errors
                 if error.code == "E-DEBT-STALE" and error.found == checking.NO_DEBT_FOUND}
        return [path for path in own.citation_debt
                if path in stale or clonefiles.is_file(self.worktree / path)
                and (own.citation_excluded(path) or own.in_history(path))]

    def _debt_renames(self, state: DesiredState) -> list[tuple[str, str]]:
        """Each `citations.debt` path the working tree no longer holds and holds unchanged at a new path, with that
        path (ADR-8.2, `checking.moved_whole`): `detect` carries the entry there in the same write, since a debt entry
        names one file byte for byte and a move would otherwise drop its findings out of the debt. A move that also
        edits carries nothing. In byte order of the old path."""
        moved = checking.moved_whole(self.git, list(state.citation_debt))
        return sorted(moved.items(),
                      key=lambda pair: pair[0].encode("utf-8", "surrogateescape"))

    def _first_part(self, before: str, text: str, keys: list[str]) -> tuple[str, list[dict[str, Any]]]:
        """A proposal mixed on its own, `text` against `before` for the registries `keys`, cut into the parts `check`
        judges apart (ADR-26.2.21), in order: the `exclude` patterns, alone, so that a file they leave out is no
        candidate any later part judges; the relocation (`file_name`); the form change (`document`); then the other
        keys. The text with the first part that changes anything written, and each key of the later parts, `{"key",
        "value", "shown"}`, in part order, the value as the proposal writes it (null: a key it removes) and as its
        line shows it, in JSON."""
        old, new = toml.loads(before)["registries"], toml.loads(text)["registries"]
        storage = detect.STORAGE_TABLE
        order = ((storage, detect.EXCLUDE_KEY), (storage, detect.FILE_NAME_KEY), ("document",))
        rest = len(order)

        def part(path: tuple[str, ...]) -> int:
            return order.index(path) if path in order else rest

        changes = []
        for key in keys:
            for path in [*((storage, name) for name in sorted({*old[key][storage], *new[key][storage]})),
                         *((name,) for name in sorted({*old[key], *new[key]} - {storage}))]:
                now = _toml_at(new[key], path)
                if _toml_at(old[key], path) != now:
                    changes.append((part(path), key, path, now))
        written = min(index for index, _, _, _ in changes)
        if written == rest:
            return text, []
        out = before
        for _, key, path, now in (change for change in changes if change[0] == written):
            out = (detect.set_document_form(out, key, self._worktree_state(text).registries[key].form)
                   if path == ("document",) else detect.set_storage_key(out, key, path[1], now))
        deferred = [{"key": ".".join(("registries", key, *path)), "value": now,
                     "shown": json.dumps(now, ensure_ascii=False, separators=(", ", ": "))}
                    for _, key, path, now in sorted((change for change in changes if change[0] > written),
                                                    key=lambda change: change[0])]
        return out, deferred

    def _configuration_change(self, text: str | None) -> tuple[bool, Any]:
        """Whether `check` refuses the working tree, its configuration file read as `text` (None: as it is), as a
        mixed configuration change, and the change in flight it judges by the tree's own configuration (None when
        none is)."""
        overlay = None if text is None else {REGISTRIES_FILE: text.encode("utf-8")}
        _, _, errors, _, change = checking.Reach(self.git, self.index, WORKTREE, self._cache, self._ledgers_read,
                                                 overlay, gate=False).configured
        return any(error.code in MIXED_CHANGES for error in errors), change

    def _unmixed(self, text: str, keys: list[str]) -> None:
        """Refuse `E-DETECT-MIXED`, before anything is written, a write of `text` that turns the working tree's change
        in flight into one `check` refuses as mixed while it is not one before (ADR-26.2.21). Its `next` names that
        change, then the same detect. A proposal that is mixed on its own, with no change in flight, is written:
        there is no change to land first."""
        mixed, change = self._configuration_change(None)
        if mixed or change is None or not self._configuration_change(text)[0]:
            return
        if isinstance(change, checking.Relocation):
            flight = f"the relocation of {', '.join(change.relocates)}"
        elif isinstance(change, checking.Declaration):
            parts = checking.declaration_parts(list(change.declares), list(change.edits), list(change.removes))
            flight = f"the declaration that {parts}"
        elif isinstance(change, checking.Reform):
            flight = f"the form change of {', '.join(change.reforms)}"
        else:
            flight = f"the schema bump to {change.tool_schema}"
        rerun = " ".join(["tessr setup detect", *(operand(key) for key in keys)])
        raise fail("E-DETECT-MIXED", REGISTRIES_FILE,
                   f"the proposal would add to {flight}, which then lands as a mixed change the gate refuses",
                   "a configuration change in flight that lands alone", f"{flight} and the proposal",
                   f"see {flight} in flight: git diff -- {REGISTRIES_FILE}; then land it, and detect again: {rerun}",
                   path=REGISTRIES_FILE)

    def _undeclared_folder(self, state: DesiredState, operand_path: str) -> bool:
        """Whether `operand_path`, relative to the repository root, is a folder of the working tree a registry may hold
        that no declared registry's storage holds, itself or a folder above it."""
        if declaring.undeclarable(operand_path) is not None or not clonefiles.is_folder(self.worktree / operand_path):
            return False
        return not any((operand_path or ROOT) == registry.path or operand_path.startswith(registry.path + "/")
                       for registry in state.registries.values())

    def _write_configuration(self, before: str, text: str) -> None:
        ownfiles.write(self.worktree, REGISTRIES_FILE, text.encode("utf-8"), before.encode("utf-8"))

    def _detection(self, state: DesiredState, selected: list[str], text: str, commit: str | None,
                   records: dict[str, dict[int, str]] | None = None, shape: bool = False,
                   taken: dict[str, detect.Taken | None] | None = None
                   ) -> tuple[str, list[dict[str, Any]]]:
        """`detect`'s proposal for the registries `selected` of `state`, read from the configuration `text` (its line
        ends LF): the text with each proposal written into it, and one report per registry. `commit` is the default
        branch's, as last fetched, None when it has none; its configuration is read as the Desired state's is, one of
        another schema than this build's declaring nothing. `records`, by key, the file a terminal answered is the
        record of each number two files state, and `taken`, by key, how one said that the names give the numbers
        (`_naming`). The Entry shape of a Registry that declares none is
        proposed only under `shape` (`tessr setup detect --shape`, ADR-26.2.24.12), and its report then holds no
        `shape`; a declared shape keeps its report of the entries each rule refuses."""
        records = records or {}
        texts = {REGISTRIES_FILE: text}
        view = self._view(state)
        granted = {state.registries[key].entry_id(number): day for key, head in view.items() if head is not None
                   for number, day in head.granted}
        spec = f"{commit}:{REGISTRIES_FILE}"
        committed = (declared_registries(self.git, {REGISTRIES_FILE: self.git.read_paths([spec])[spec]})
                     if commit is not None else None)
        reports = []
        for key in selected:
            registry = state.registries[key]
            shaping = shape or registry.shape is not None
            if registry.is_file:
                texts, found = self._propose_shape(state, registry, [], texts, granted) if shaping else (texts, None)
                reports.append({"registry": key, "path": registry.path, "kind": "file",
                                **({"shape": found} if shaping else {})})
                continue
            held = {row.number: row.locator for row in view[key].rows} if view.get(key) is not None else None
            head = view.get(key)
            texts, report, proposed, documents = self._propose(
                registry, texts, held, records.get(key), None, (taken or {}).get(key),
                [other.path for other in state.registries.values() if not other.is_file and other.key != key],
                head.counter if head is not None else 0, commit)
            texts, found = self._propose_shape(state, proposed, documents, texts, granted) if shaping else (texts, None)
            reports.append({**report, "kind": "directory", **({"shape": found} if shaping else {}),
                            "form_next": self._form_next(proposed, committed)})
        return self._links_rule(texts[REGISTRIES_FILE], self._undeclared(selected, commit)), reports

    def declare_registry(self, path: str, key: str | None, prefix: str | None, title: str | None,
                         plan_only: bool, outcomes: dict[str, list[str]] | None = None,
                         answers: list[str] | None = None, ended: str | None = None,
                         recorded: list[str] | None = None, reused: list[str] | None = None,
                         candidates: str | None = None) -> dict[str, Any]:
        """`tessr setup declare <path> [--key] [--prefix] [--title] [--plan] [--record]` (ADR-26.2.19): `init`'s draft for the
        folder `path`, relative to the repository root. It appends one directory registry at `path` to the working
        tree's configuration, then what `detect` proposes for it, in one write, and touches no other file. In a working
        tree holding no configuration, it writes the file as `init` drafts it: the `schema` line, the `[project]` and
        `[allocator]` tables, then the registry, `check_links = false` only when a document of the folder holds a link C5
        would refuse (`_links_rule`, ADR-26.2.21). The answer is `detect`'s for that key, its
        coverage read once the declaration is made, with the declaration and the `next` that commits, lands and adopts
        it (null under `plan_only`, which writes nothing). When it creates the file, it also writes the commit hooks,
        `hooks`, as `init`'s draft does before the landing (`hooks_install`, ADR-26.2.19).

        Refused, before anything is written: `E-DECLARE-PATH` for a path that is no folder a registry may hold;
        `E-DECLARE-KNOWN` for a folder already declared, its `next` the hand edit of the lists `--debt`, `--history`
        and `--exclude` answer when given (`_hand_edit`); `E-DECLARE-MIXED` when the working tree's configuration
        differs from the default branch's, as last fetched, by more than the registries it adds, its `next` naming the
        diff against that branch, and never while that branch holds no configuration, the working tree's file then
        being the whole draft (ADR-26.2.24.2); `E-DECLARE-PREFIX`
        for no prefix, or no key, to declare; `E-DECLARE-TAKEN` for a key or a prefix declared or recorded; and every
        defect of the configuration the write would give, as `tessr setup validate --worktree` refuses it. No `next`
        of these names a key or a prefix that is taken (`_Taken`).

        The debt the declaration brings (ADR-26.2.25.2 to .4, `_declared_debt`) is answered per unit by `outcomes`,
        the command line's `--debt`, `--fix`, `--history` and `--exclude`, then by `answers`, a terminal's, as `init`
        asks (`_Asking`, answered `{"ask"}`); under `plan_only` every unit left takes its default. With a unit left and
        no terminal (`answers` None), refused `E-DECLARE-ASK`, nothing written; `ended`, the question a terminal's
        input ended at, refuses it with the end of input's message, as `init` does (ADR-26.2.25.3). The entries the answers add to the
        three lists are written with the declaration, in one write: they are the declaration's own, so the configuration
        in flight they leave is no `E-DECLARE-MIXED` either. In that write, `debt_dropped`, each `citations.debt` entry
        the check of the configuration written, answers included, finds paid (`_debt_left_empty`, ADR-8.2: a
        declaration drops the entries it pays) leaves the list, so the commit its `next:` names passes.

        `recorded`, the command line's `--record`, each a file, relative to the repository root, that holds a number
        two files of the folder state (ADR-26.2.21): it answers that number's question, as a terminal would, so that
        file stays a candidate and the others go to `exclude`; refused `E-DECLARE-RECORD`, nothing written, for a file
        no such number holds, or two given for one number (`_records`). Under `plan_only`, a number no `--record`
        answers is named with the command that answers it (`record_next`).

        Before it asks or writes, it makes the history read of the Registry it declares (ADR-5.2, ADR-26.2.19,
        `_declared_history`): a number the read finds given to two documents and no `reused` names refuses, with every
        such number at once, under `plan_only` too. `reused`, the command line's `--reused`, each an id of the Registry
        whatever its padding, writes `[registries.<key>.reused]` with the declaration.

        `candidates`, the command line's `--candidates` (ADR-5.2, ADR-26.2.19): `"named"` writes `candidates = "named"`
        in the storage table, `"numbered"`, the `y` to the question on the numbers that the names hold (`_names_taken`),
        writes `candidates = "numbered"`, and `"all"`, its `n`, writes no line; any other value is `E-CLI-USAGE`. Without it, the draft writes
        `"named"` for the root, and for a folder that holds a numbering of its own below it (`_numberings_below`), which
        the report names, `named_since`; a folder whose hint names unnumbered files gets the command as typed with
        `--candidates named`, `candidates_next`."""
        if candidates not in (None, CANDIDATES_ALL, CANDIDATES_NAMED, CANDIDATES_NUMBERED):
            raise fail("E-CLI-USAGE", "tessr setup declare --candidates", "--candidates takes named, numbered or all",
                       f"{CANDIDATES_NAMED}, {CANDIDATES_NUMBERED} or {CANDIDATES_ALL}", sent(candidates),
                       f"{declaring.rerun(path or ROOT, key, prefix, title)} --candidates {CANDIDATES_NAMED}")
        try:
            return self._declare_registry(path, key, prefix, title, plan_only, outcomes or {}, answers, ended,
                                          recorded or [], reused or [], candidates)
        except _Asking as exc:
            return {"ask": exc.to_json()}

    def _declare_registry(self, path: str, key: str | None, prefix: str | None, title: str | None, plan_only: bool,
                          outcomes: dict[str, list[str]], answers: list[str] | None, ended: str | None,
                          recorded: list[str], reused: list[str], candidates: str | None) -> dict[str, Any]:
        self._declarable(path)
        single = path if path and clonefiles.is_file(self.worktree / path) else None
        if single is not None:
            path, _, document = single.rpartition("/")
            include: tuple[str, ...] = (document,)
            candidates = CANDIDATES_NAMED
        else:
            include = ()
        path = path or ROOT
        present = ownfiles.is_file(self.worktree, REGISTRIES_FILE)
        horizon = None
        if present:
            state = validate_worktree(self.git)
            _, commit, branch, remote = locate_coordinate(self.git)
            raw = ownfiles.held(self.worktree, REGISTRIES_FILE).decode("utf-8")
            ending = detect.line_ending(raw)
            before = base = detect.as_lf(raw, ending)
        else:
            name, remote = self._draft_defaults()
            base, branch, _, horizon = self._draft_header(name, remote)
            state = DesiredState(None, toml.loads(base)["project"]["name"], branch, remote, {})
            commit = self.git.resolve(source_ref(branch, remote))
            ending, before = "\n", ""
        spec = f"{commit}:{REGISTRIES_FILE}"
        held = commit is not None and self.git.read_paths([spec])[spec] is not None
        committed = checking.plain_config(self.git, commit) if held else {REGISTRIES_FILE: {}}
        landed = committed[REGISTRIES_FILE].get("registries")
        landed = landed if isinstance(landed, dict) else {}
        taken = self._taken(state, landed)
        added = sorted(key for key in state.registries if key not in landed)
        owner = next((name for name, registry in state.registries.items()
                      if not registry.is_file and registry.path == path), None)
        edit = self._hand_edit(outcomes)
        if owner is not None and owner in landed:
            raise self._known(path, owner, f"{edit}, and commit that change alone on the default branch"
                              if edit is not None else f"tessr status {operand(owner)}")
        changes = [change for change in checking.declaration_changes(committed, {REGISTRIES_FILE: toml.loads(base)},
                                                                     added)
                   if change not in checking.OUTCOME_LISTS] if present and held else []
        if changes:
            default = f"{remote}/{branch}" if remote else branch
            raise fail("E-DECLARE-MIXED", REGISTRIES_FILE,
                       f"the working tree's configuration also changes {', '.join(changes)}, and a declaration lands "
                       "alone", "a configuration that differs from the default branch's only by the registries it adds",
                       f"a change to {', '.join(changes)}",
                       f"see the configuration change in flight: git diff {operand(default)} -- {REGISTRIES_FILE}; then "
                       f"land it or undo it, and declare again: {declaring.rerun(path, key, prefix, title, key in taken.keys, prefix in taken.prefixes)}",
                       path=REGISTRIES_FILE)
        if owner is not None:
            landing = self._declaring_next(state, landed, remote, branch, single or path)
            raise self._known(path, owner, f"{edit}; {landing}" if edit is not None else landing)
        stated = declaring.root_prefix(self._candidate_paths()) if path == ROOT and single is None else None
        chosen, chosen_prefix, chosen_title = self._declaration(single or path, key, prefix, title, taken, stated)
        self._untaken(taken, chosen, chosen_prefix, single or path, title)
        numberings = self._numberings_below(path, [registry.path for registry in state.registries.values()
                                                   if not registry.is_file]) if path != ROOT else []
        since = numberings[0] if candidates is None and numberings else None
        named = candidates == CANDIDATES_NAMED or candidates is None and (path == ROOT or since is not None)
        text = detect.append_registry(base, chosen, chosen_prefix, chosen_title, path,
                                      CANDIDATES_NAMED if named else None)
        if include:
            text = detect.set_storage_key(text, chosen, detect.INCLUDE_KEY, list(include))
        declared = self._worktree_state(text)
        given = _Answers(None if plan_only or answers is None else answers)
        drafted = make_registry(chosen, chosen_prefix, chosen_title, 1, path, None, DEFAULT_POLICY,
                                candidates=CANDIDATES_NAMED if named else CANDIDATES_ALL, include=include)
        names = detect.NUMBERED_NAMES if candidates == CANDIDATES_NUMBERED else None
        records = {chosen: dict(self._records(given, drafted, recorded, names))}
        if candidates is None:
            as_typed = (f"{declaring.typed(declaring.rerun(single or path, key, prefix, title), outcomes, recorded)}"
                        + "".join(f" --reused {operand(given)}" for given in reused))
            names = self._names_taken(given, drafted, commit, records=records[chosen], ended=ended,
                                      rerun=f"to answer at a terminal: {as_typed}; to take the numbers: {as_typed} --candidates "
                                            f"{CANDIDATES_NUMBERED}; to take none: {as_typed} --candidates {CANDIDATES_ALL}")
        text, first = self._detection(declared, [chosen], text, commit, records, taken={chosen: names})
        proposed = self._worktree_state(text)
        _, reports = self._detection(proposed, [chosen], text, commit, records)
        rerun = declaring.rerun(single or path, key, prefix, title)
        command = declaring.typed(rerun, outcomes, recorded)
        given_reused = "".join(f" --reused {operand(given)}" for given in reused)
        typed_candidates = f" --candidates {candidates}" if candidates is not None else ""
        unanswered = f"{declaring.typed(rerun, {}, recorded)}{given_reused}{typed_candidates}"
        reports = [{**{name: value for name, value in _beside_numberings(report, numberings).items()
                       if name not in ("names", "no_entry")}, "duplicates": found["duplicates"],
                    **{name: found[name] for name in ("entry_folders", "names", "no_entry") if name in found},
                    **({"named_since": since} if since is not None else {}),
                    **({"candidates_next": f"{command}{given_reused} --candidates {CANDIDATES_NAMED}"}
                       if "not_numbered" in report else {})}
                   for report, found in zip(reports, first)]
        waived = self._declared_history(proposed.registries[chosen], commit, reused, command + typed_candidates)
        table = f"\n[registries.{chosen}.reused]\n" + "".join(f'{number} = "{deleted}"\n' for number, deleted in waived) \
            if waived else ""
        if table:
            self._worktree_state(text + table)
        text, debt, grown = self._declare_debt(text, table, chosen, path, unanswered,
                                                f"{command}{given_reused}{typed_candidates}", plan_only, outcomes,
                                                answers, held, branch, ended, given)
        dropped = self._debt_left_empty(text + table, branch if not held else None) \
            if toml.loads(text).get("citations", {}).get("debt") else []
        text = detect.drop_citation_entries(text, "debt", set(dropped)) + table
        if not plan_only:
            if present:
                self._write_configuration(raw, detect.with_ending(text, ending))
            else:
                self._allow_hooks()
                ownfiles.write(self.worktree, REGISTRIES_FILE, text.encode("utf-8"), None)
        hooks = self.hooks_install() if not (plan_only or present) else None
        return {"plan": plan_only, "diff": detect.unified_diff(REGISTRIES_FILE, before, text), "written": not plan_only,
                **({"hooks": hooks} if hooks is not None else {}),
                "registries": reports, "configuration": {"source": WORKTREE, "declared_from": commit},
                "horizon": horizon, "default_branch": branch,
                "declared": {"key": chosen, "prefix": chosen_prefix, "title": chosen_title, "path": path},
                "debt": debt, "grown": grown, "debt_dropped": dropped,
                **({"record_next": f"{unanswered} --record <path>"}
                   if plan_only and any(len(found["duplicates"]) > len(records[chosen]) for found in first) else {}),
                "next": None if plan_only else self._declaring_next(proposed, landed, remote, branch,
                                                                         single or path)}

    def _numberings_below(self, path: str, storages: Iterable[str]) -> list[str]:
        """The folders below `path` that hold a numbering of its own (ADR-26.2.19), in byte order: each of
        `storages`, the registries' that are declared, that lies there, and each folder `init`'s draft reads as one (ADR-26.2.14,
        ADR-26.2.21), the draft recognising it or two of its markdown files being numbered."""
        below = path + "/"
        folders = {storage for storage in storages if storage.startswith(below)}
        folders |= {found.path for found in declaring.discover(self._candidate_paths()) if found.path.startswith(below)
                    and (found.recognised is not None or found.numbered >= declaring.NUMBERED_LEAST)}
        return sorted(folders, key=lambda folder: folder.encode("utf-8", "surrogateescape"))

    def _declared_history(self, registry: Registry, commit: str | None, reused: list[str],
                          rerun: str) -> list[tuple[int, str]]:
        """`setup declare`'s history read of the Registry it declares (ADR-5.2, ADR-26.2.19), from the default branch's
        commit `commit` down to the horizon: each number of `reused` (ids of `registry` whatever their padding) with the
        commit that deleted its earlier document, the last deletion the read finds, ascending. Refused `E-CLI-USAGE`,
        before the read, for each `--reused` that is no id of the Registry, its `next:` the command as typed less each
        of them (ADR-26.2.19); `E-HISTORY-REUSED` for a number the read gives to one document, its `next:` the command
        as typed with `--reused` for exactly the numbers the read gives to two documents, ascending; and, when a number
        given to two documents is left that `reused` does not name, with every `E-HISTORY-NUMBER` and the `history:`
        line, each `next:` the command as typed with `--reused` for every such number, ascending."""
        parsed = [(given, registry.id_number(re.sub(r"-0+(?=[0-9])", "-", given))) for given in reused]
        foreign = [given for given, number in parsed if number is None]
        if foreign:
            kept = "".join(f" --reused {operand(given)}" for given, number in parsed if number is not None)
            raise _single([Diagnostic("E-CLI-USAGE", "tessr setup declare --reused",
                                      f"--reused takes an id of the registry {registry.key}", f"{registry.prefix}-<n>",
                                      sent(given), f"{rerun}{kept}") for given in foreign])
        numbers: dict[int, str] = {}
        for given, number in parsed:
            numbers.setdefault(number, given)
        if commit is None:
            conflicts: dict[int, tuple[str, str, str, str]] = {}
        else:
            conflicts = converge.stated_history(self.git, self.index, registry, commit, registry.horizon)["conflicts"]
        needed = "".join(f" --reused {registry.entry_id(number)}" for number in sorted(conflicts))
        refused = [Diagnostic("E-HISTORY-REUSED", given, f"the history read gives {number} to one document",
                              "a number E-HISTORY-NUMBER names", given, f"{rerun}{needed}")
                   for number, given in sorted(numbers.items()) if number not in conflicts]
        if refused:
            raise _single(refused)
        left = {number: found for number, found in conflicts.items() if number not in numbers}
        if left:
            named = " ".join(f"--reused {registry.entry_id(number)}" for number in sorted({*numbers, *left}))
            refusal = converge.history_refusal(self.git, registry, commit, left, registry.horizon)
            findings = [replace(diag, next=f"{rerun} {named}") for diag in refusal.diagnostics]
            raise TesseraError(findings if len(findings) > 1 else findings[0], refusal.extra)
        return [(number, conflicts[number][1]) for number in sorted(numbers)]

    def declare_global(self, path: str, key: str | None, prefix: str | None, title: str | None, column: str | None,
                       plan_only: bool, outcomes: dict[str, list[str]] | None = None) -> dict[str, Any]:
        """`tessr setup declare <file> --global [--key] [--prefix] [--title] [--column] [--plan]` (ADR-32.2.12): the
        global registry declared over the declaring file `path`, relative to the repository root. It appends the
        `[global]` and `[global.rows]` tables to the working tree's configuration, `key`, `prefix` and `title`
        defaulting to `GLOBAL_DEFAULTS`; the rows are a table's, named by the header cell `column`, else the first
        table's cell `Name`, else `Term`, their aliases in its cell `Aliases` when it holds one. A file that does not
        exist is created holding `NEW_DECLARING_TABLE`, whose cells are those. In a working tree holding no
        configuration, it writes the file as `init` drafts it, then the tables. The answer holds the configuration's
        diff, the file it creates and its bytes (null when it exists), and the `next` that commits and lands the
        configuration, then adopts the file's rows when it holds any (null under `plan_only`, which writes nothing).

        Refused, before anything is written: `E-CLI-USAGE` for a debt option, `outcomes` (ADR-26.2.25.3), which no
        unit of a Global registry's declaration needs; `E-CONFIG-SOURCE` when neither the default branch, as last
        fetched, nor the working tree holds a configuration, which declares a Registry before it declares names
        (ADR-32.2.12); `E-DECLARE-PATH` for a path no declaring file may take, or a file whose
        first table holds no declaring column (`--column` names one of any table); `E-DECLARE-TAKEN` for a global
        registry already declared, on the default branch or in the working tree, or a key or a prefix declared or
        recorded; `E-DECLARE-MIXED` when the working tree's configuration differs from the default branch's by more
        than the global registry it adds, a draft the default branch does not hold yet adding to it as a second
        declaration adds to a draft (ADR-26.2.23); and every defect of the configuration the write would give."""
        given = [f"--{answer} {operand(item)}" for answer, items in sorted((outcomes or {}).items()) for item in items]
        if given:
            raise fail("E-CLI-USAGE", "tessr setup declare", "--global declares the global registry, whose "
                       "declaration brings no finding a debt option classifies",
                       "--global without --debt, --fix, --history or --exclude", " ".join(given),
                       f"drop them: {declaring.global_command(path, key, prefix, title, column)}")
        why = declaring.undeclarable(path)
        full = self.worktree / path
        if why is None and clonefiles.is_folder(full):
            why = "a folder, not a file"
        if why is not None:
            raise fail("E-DECLARE-PATH", path or ".", f"the path cannot hold the global registry's names: it is {why}",
                       "a file of the working tree, neither under .git nor .tessera, or a path to create one at",
                       path or ".", "name the declaring file: tessr setup declare docs/lexicon.md --global")
        converge.allow_storage(self.git, None, key if key is not None else GLOBAL_DEFAULTS[0], path, True,
                               lambda true: declaring.global_command(true, key, prefix, title, column))
        data = clonefiles.held(full)
        present = ownfiles.is_file(self.worktree, REGISTRIES_FILE)
        if present:
            state = validate_worktree(self.git)
            _, commit, branch, remote = locate_coordinate(self.git)
            raw = ownfiles.held(self.worktree, REGISTRIES_FILE).decode("utf-8")
            ending = detect.line_ending(raw)
            before = base = detect.as_lf(raw, ending)
        else:
            name, remote = self._draft_defaults()
            branch = recorded_head(self.git, remote) if remote else self._local_branch(self._checked_out())
            commit = self.git.resolve(source_ref(branch, remote))
            if commit is None or not checking.plain_config(self.git, commit)[REGISTRIES_FILE]:
                raise fail("E-CONFIG-SOURCE", path, "a Global registry is declared into a configuration that declares "
                           "a Registry, and none exists here", f"{REGISTRIES_FILE} declaring a Registry, on the default "
                           "branch or in your working tree", "none", "declare a registry first: tessr setup declare <folder> "
                           "--prefix <PREFIX>; then the global registry: "
                           f"{declaring.global_command(path, key, prefix, title, column)}",
                           path=path)
            base, branch, _, _ = self._draft_header(name, remote)
            state = DesiredState(None, toml.loads(base)["project"]["name"], branch, remote, {})
            ending, before = "\n", ""
        committed = checking.plain_config(self.git, commit) if commit is not None else {REGISTRIES_FILE: {}}
        landed_global = committed[REGISTRIES_FILE].get("global")
        chosen = [given if given is not None else default for given, default in zip((key, prefix, title), GLOBAL_DEFAULTS)]
        if landed_global is not None or state.names is not None:
            where = "the default branch" if landed_global is not None else "the working tree"
            held = state.names.key if state.names is not None else landed_global.get("key", "global")
            raise fail("E-DECLARE-TAKEN", "global", f"{where} already declares the global registry {held}",
                       "a configuration that declares no global registry", f"[global] on {where}",
                       f"declare a name in it: tessr mint {operand(held)} <name>; to see it: tessr status")
        landed = committed[REGISTRIES_FILE].get("registries")
        landed = landed if isinstance(landed, dict) else {}
        taken = self._taken(state, landed)
        held = [*([("key", chosen[0], taken.keys[chosen[0]])] if chosen[0] in taken.keys else []),
                *([("prefix", chosen[1], taken.prefixes[chosen[1]])] if chosen[1] in taken.prefixes else [])]
        if held:
            raise _single([Diagnostic("E-DECLARE-TAKEN", "global", f"the {part} {value} is taken: {why}",
                                      f"a {part} no registry declares and no ledger records", f'"{value}"',
                                      f"choose another {part}, {FOR_GOOD[part]} once its ledger exists: "
                                      f"{declaring.global_command(path, key, prefix, title, column, (part,))}")
                           for part, value, (why, _) in held])
        changes = checking.declaration_changes(committed, {REGISTRIES_FILE: toml.loads(base)}, []) \
            if present and committed[REGISTRIES_FILE] else []
        if changes:
            default = f"{remote}/{branch}" if remote else branch
            raise fail("E-DECLARE-MIXED", REGISTRIES_FILE,
                       f"the working tree's configuration also changes {', '.join(changes)}, and a declaration lands "
                       "alone", "a configuration that differs from the default branch's only by what it declares",
                       f"a change to {', '.join(changes)}",
                       f"see the configuration change in flight: git diff {operand(default)} -- {REGISTRIES_FILE}; "
                       f"then land it or undo it, and declare again: {declaring.global_command(path, key, prefix, title, column)}",
                       path=REGISTRIES_FILE)
        named, aliases, rows = self._declaring_column(path, data, column)
        text = detect.append_global(base, *chosen, path, named, aliases)
        self._worktree_state(text)
        if not plan_only:
            if data is None:
                ownfiles.put(self.worktree, path, NEW_DECLARING_TABLE, None)
            if present:
                self._write_configuration(raw, detect.with_ending(text, ending))
            else:
                ownfiles.write(self.worktree, REGISTRIES_FILE, text.encode("utf-8"), None)
        then = INIT_TAIL if not self._hooked() else CONVERGE if rows and self._drafting() is None else ""
        index, tip = landings.changes(self.git), self.git.resolve(source_ref(branch, remote))
        landed_file = tip is not None and self.git.object_ids([f"{tip}:{path}"])[f"{tip}:{path}"] is not None
        brought = landings.Files((landings.literal(path),), frozenset({path})) \
            if data is None or (path in index.changed and not landed_file) else landings.Files()
        return {"plan": plan_only, "diff": detect.unified_diff(REGISTRIES_FILE, before, text), "written": not plan_only,
                "created": None if data is not None else path,
                "file": None if data is not None else NEW_DECLARING_TABLE.decode("utf-8"),
                "configuration": {"source": WORKTREE, "declared_from": commit},
                "declared": {"global": True, "key": chosen[0], "prefix": chosen[1], "title": chosen[2], "path": path,
                             "column": named, "aliases": aliases},
                "next": None if plan_only else self._landing_then(
                    "Declare the global registry", remote, branch, then, brought,
                    said=SET_UP if then == INIT_TAIL else "and bind its names", index=index)}

    @staticmethod
    def _declaring_column(path: str, data: bytes | None, column: str | None) -> tuple[str, str | None, int]:
        """The column whose cells name the global registry's rows in the declaring file `path` (ADR-32.2.12), the
        column of their aliases, None when the table holds none, and the table's body rows: in a file to create,
        those of `NEW_DECLARING_TABLE`; else the first table holding `column` when given, else the first table's cell
        `Name`, else its cell `Term`. Refused `E-DECLARE-PATH` when none is found."""
        if data is None:
            return DECLARING_COLUMNS[0], ALIASES_COLUMN, 0
        found = naming_rows.tables(data)
        wanted = (column,) if column is not None else DECLARING_COLUMNS
        candidates = found if column is not None else found[:1]
        for header, rows in candidates:
            named = next((cell for cell in wanted if cell in header), None)
            if named is not None:
                return named, ALIASES_COLUMN if ALIASES_COLUMN in header else None, rows
        held = "no table" if not found else "the header " + " | ".join(found[0][0])
        expected = (f"a table whose header holds the cell {column}" if column is not None
                    else "a first table whose header holds the cell Name or Term")
        raise fail("E-DECLARE-PATH", path, "the file holds no column that names the global registry's rows", expected,
                   held, f"if a table there names its rows in another column: "
                   f"{declaration(path, '--global', '--column <header>')}; if it holds none: add a table whose header row is | Name | Aliases | Meaning | "
                   f"to {file_in_next(path)}")

    def _declare_debt(self, text: str, table: str, key: str, path: str, rerun: str, typed: str, plan_only: bool,
                      outcomes: dict[str, list[str]], answers: list[str] | None, held: bool, branch: str,
                      ended: str | None, given: _Answers) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
        """`setup declare`'s debt (ADR-26.2.25.2 to .4): the findings of `key` in the check `text` would give with
        `table`, the `reused` table the declaration writes after it, so that what is judged is what is written
        (`_declared_debt`), the growth of each file already debt, and each other unit answered by `outcomes`, then by
        `answers`; `text` with the answers written (`detect.add_citation_entries`), `table` not appended: a
        `[citations]` table that text lacks is added at its end, and the `reused` table stays last. When that check
        cannot judge, the stop's cause (`wire.debt_unjudged`), `typed` the command as typed. Refuses `E-CLI-USAGE` an answer
        for a unit that needs none, or a pattern that leaves a file of a unit with findings unmatched, and
        `E-DECLARE-ASK` a unit left unanswered with no terminal, or, `ended` naming the question, with a terminal whose
        input ended there (ADR-26.2.25.3). `given`, the terminal's answers, of which the questions asked before
        (`_records`) took theirs. `rerun`, the command as typed less its debt answers, `--record`, `--reused` and
        `--candidates` kept (ADR-26.2.25.4): each route these refusals name keeps every option the owner typed."""
        found = self._declared_debt(text + table, key, branch if not held else None)
        if isinstance(found, Diagnostic):
            return text, wire.debt_unjudged(found, typed), []
        units, grown, unregistered = found
        shown = [_with_unregistered(unit, unregistered) for unit in units]
        by_name = {unit.unit: unit for unit in units}
        answered = owed.Answered()
        chosen: dict[str, str] = {}
        for option, answer in (("--debt", wire.DEBT_ANSWER), ("--fix", wire.FIX_ANSWER)):
            for name in outcomes.get(answer, []):
                if name not in by_name:
                    raise fail("E-CLI-USAGE", option, f"{name} is no folder whose outcome this declaration asks",
                               "a folder the plan asks about", f'"{name}"',
                               f"read the folders it asks about: {rerun} --plan")
                chosen[name] = answer
        for option, answer in (("--history", wire.HISTORY_ANSWER), ("--exclude", wire.EXCLUDE_ANSWER)):
            for pattern in outcomes.get(answer, []):
                why = wildmatch.check(pattern)
                whole = [] if why is not None else \
                    [unit for unit in units if any(wildmatch.matches(pattern, item) for item in unit.paths)]
                why = why or next((owed.pattern_problem(pattern, unit) for unit in whole
                                   if owed.pattern_problem(pattern, unit) is not None), None)
                if why is None and not whole:
                    why = next((owed.pattern_problem(pattern, unit) for unit in units
                                if pattern.startswith(unit.unit + "/")),
                               f"the pattern {pattern} answers no folder whose outcome this declaration asks")
                if why is not None:
                    raise fail("E-CLI-USAGE", option, why,
                               "a pattern that matches every file with findings of each folder it answers",
                               f'"{pattern}"', f"read the folders it asks about: {rerun} --plan")
                answered.take(whole[0], answer, pattern)
                for unit in whole:
                    chosen.setdefault(unit.unit, answer)
        left = [unit for unit in units if unit.unit not in chosen and not owed.covered(unit, answered.patterns())]
        if left and answers is None and not plan_only:
            defaults = " ".join(flagged("--debt", unit.unit) for unit in left)
            given = "".join(" " + flagged(f"--{answer}", name) for answer in ("debt", "fix")
                            for name in outcomes.get(answer, []))
            given += "".join(" " + flagged(f"--{answer}", pattern) for answer in ("history", "exclude")
                             for pattern in outcomes.get(answer, []))
            route = (f"to answer at a terminal: {rerun}{given}; to answer in writing, read the findings it brings: "
                     f"{rerun}{given} --plan, then answer each folder: {rerun}{given} {defaults}")
            if ended is not None:
                raise fail("E-DECLARE-ASK", path, "the input ended before every folder was answered, and nothing was "
                           "written", f"an answer to {ended}", "the end of input", route)
            raise fail("E-DECLARE-ASK", path,
                       f"declaring {key} gives findings in {quantity(len(left), 'folder', 'folders')} whose outcome its "
                       "owner decides, and no terminal is here to ask",
                       "a terminal, or an answer for each such folder", "neither", route)
        lines = [wire.debt_growth_line(item) for item in grown]
        stake = wire.debt_stake_line(f"declaring {key} gives", shown)
        first = True
        for unit, words in zip(units, shown):
            if unit.unit in chosen:
                if chosen[unit.unit] == wire.DEBT_ANSWER:
                    answered.take(unit, wire.DEBT_ANSWER, None)
                continue
            if owed.covered(unit, answered.patterns()):
                continue
            answer = given.ask(wire.debt_question(words), wire.DEBT_ANSWER, wire.debt_answer_problem,
                               (*lines, stake) if first else (), wire.debt_candidate_lines(words)).lower()
            first = False
            pattern = None
            if answer in (wire.HISTORY_ANSWER, wire.EXCLUDE_ANSWER):
                pattern = given.ask(wire.debt_pattern_prompt(words, answer), wire.debt_default_pattern(words),
                                    lambda value, unit=unit: owed.pattern_problem(value, unit))
            answered.take(unit, answer, pattern)
        return detect.add_citation_entries(text, answered.lists()), \
            {"computed": True, "reason": None, "units": shown}, grown

    def _declared_debt(self, text: str, key: str, drafting: str | None
                       ) -> tuple[list[owed.Unit], list[dict[str, Any]], dict[str, str]] | Diagnostic:
        """The check `text`, the working tree's configuration with the declaration of `key`, would give
        (ADR-26.2.25.2): the findings debt takes (C4 and C5, the Provisional id aside) that are `key`'s
        (`checking.registries_findings`), located in a file neither excluded nor history; those in a file the tree
        already holds as debt are its growth, one `{"path", "added", "before", "after"}` per file in path order,
        `before` the debt findings of the file that are not `key`'s; the others, grouped in units (`owed.units`).
        `drafting`, the default branch when it holds no configuration, the declaration then judged as `init`'s draft
        is (`_judged_draft`), and its units hold every such finding outside the debt, `key`'s or not, as `init`'s
        draft asks them: no configuration has judged any, so none was classified when it arose. Also each unregistered
        candidate of `key` (`_unregistered`). The first finding that stops the run when it cannot judge."""
        judged = self._judged_draft(text, drafting, None if drafting is not None else True)
        if isinstance(judged, Diagnostic):
            return judged
        outcome, state = judged
        own = state.carried if state.carried is not None else state
        ours = checking.registries_findings(state, [key], outcome.tokens)
        findings = [error for error in [*outcome.errors, *(outcome.debt or [])]
                    if error.path is not None and checking.debt_code(error)]
        listed = [error for error in findings if own.in_debt(error.path)]
        grown = []
        for path in sorted({error.path for error in listed if ours(error)},
                           key=lambda item: item.encode("utf-8", "surrogateescape")):
            added = sum(1 for error in listed if error.path == path and ours(error))
            before = sum(1 for error in listed if error.path == path and not ours(error))
            grown.append({"path": path, "added": added, "before": before, "after": before + added})
        return owed.units((error.path, error.code) for error in findings
                          if (drafting is not None or ours(error)) and not own.in_debt(error.path)), grown, \
            self._unregistered(outcome, state, [key])

    def _declarable(self, path: str) -> None:
        """Refuse `E-DECLARE-PATH` a path that is no folder of the working tree a registry may hold (ADR-26.2.19), the
        repository root being one (ADR-5.2)."""
        why = declaring.undeclarable(path)
        full = self.worktree / path
        if why is not None:
            message, found = f"the path cannot hold a registry: it is {why}", path or "."
        elif not clonefiles.exists(full):
            message, found = "the folder does not exist in the working tree", "nothing"
        elif clonefiles.regular(full) and path.endswith(".md") \
                and path.rsplit("/", 1)[-1] not in NEVER_ENTRIES:
            return
        elif not clonefiles.is_folder(full):
            message, found = "the path is a file, not a folder or a markdown document", "a file"
        else:
            return
        raise fail("E-DECLARE-PATH", path or ".", message, "a folder of the working tree, or one markdown document of "
                   "it, not under .git or .tessera", found,
                   "name the folder that holds the documents or the one markdown document: tessr setup declare <path>")

    def _candidate_paths(self) -> list[str]:
        """The files of the working tree `git add` would hold: the index and the untracked files git does not ignore,
        in one process."""
        listed = self.git.check("ls-files", "-z", "--cached", "--others", "--exclude-standard").stdout
        return [record.decode("utf-8", "surrogateescape") for record in listed.split(b"\0") if record]

    def _hand_edit(self, outcomes: dict[str, list[str]]) -> str | None:
        """The hand edit `E-DECLARE-KNOWN` names for a declaration run again with `--debt`, `--history` or `--exclude`
        (ADR-26.2.19): each list's operands in the order typed, the lists in the order `debt`, `history`, `exclude`, in
        `.tessera/registries.toml`; a folder given to `--debt` reads `each file of <folder> that holds a finding`, a
        file or a pattern its quoted value. None when none of the three is given: `--fix` writes nothing."""
        lists = []
        for answer in ("debt", "history", "exclude"):
            items = outcomes.get(answer, [])
            if items:
                words = [f"each file of {in_next(item, 'the folder that was typed')} that holds a finding" if answer == "debt" and clonefiles.is_folder(self.worktree / item)
                         else pattern_in_next(item, item.split("*"), '"<what was typed>"', quotes=True) for item in items]
                lists.append(f"{' and '.join(words)} to citations.{answer}")
        if not lists:
            return None
        listed = lists[0] if len(lists) == 1 else f"{', '.join(lists[:-1])}, and {lists[-1]},"
        return f"add {listed} in {REGISTRIES_FILE} by hand"

    @staticmethod
    def _known(path: str, owner: str, next_action: str) -> TesseraError:
        return fail("E-DECLARE-KNOWN", path, f"the folder is already declared, as the registry {owner}",
                    "a folder no registry's storage names", f"registries.{owner}", next_action)

    def _taken(self, state: DesiredState, landed: dict[str, Any]) -> _Taken:
        """The keys and the prefixes a declaration may not take (ADR-26.2.19, ADR-26.2.21): each that a registry or the
        global registry declares, in the working tree (`state`) or on the default branch (`landed`), or that a ledger
        records, as last fetched, with why; and the registries of the working tree that hold no entry, at a folder
        holding no markdown file, whose ledger records no row, which a move can put where the documents are."""
        refs = self.allocator(state).local_view()
        keys = {name: (f"the registry {name} declares it", name) for name in [*landed, *state.registries]}
        prefixes = {decl.get("prefix"): (f"the registry {name} declares it", name) for name, decl in landed.items()
                    if isinstance(decl, dict)}
        prefixes.update({registry.prefix: (f"the registry {name} declares it", name)
                         for name, registry in state.registries.items()})
        if state.names is not None:
            keys.setdefault(state.names.key, ("the global registry declares it", None))
            prefixes.setdefault(state.names.prefix, ("the global registry declares it", None))
        for name, recorded in sorted(ledger.recorded_prefixes(self.git, refs).items()):
            keys.setdefault(name, (f"the ledger {ledger.ledger_ref(name)} records it", name))
            for held in recorded:
                prefixes.setdefault(held, (f"the ledger {ledger.ledger_ref(name)} records it", name))
        view = self._view(state)
        empty = frozenset(name for name, registry in state.registries.items()
                          if not registry.is_file and not self._markdown_files(registry.path)
                          and (view.get(name) is None or not view[name].rows))
        return _Taken(keys, prefixes, empty)

    @staticmethod
    def _declaration(path: str, key: str | None, prefix: str | None, title: str | None,
                     taken: _Taken, stated: str | None = None) -> tuple[str, str, str]:
        """The key, prefix and title `path` is declared with (ADR-26.2.19): those given, else the draft's for a folder
        it recognises, else the key derived from the folder's name and the title from the key; for the repository
        root, which has no name to derive one from, the prefix given or `stated`, the one prefix its numbered names
        state, and the key and the title `init` drafts there for that prefix (`declaring.root_registry`). Refused
        `E-DECLARE-PREFIX` when no key derives, or when no prefix is given for a folder the draft does not recognise,
        its `next` naming the whole command, a key or a prefix `taken` left for the reader to choose, with the reason
        (ADR-26.2.21)."""
        if path == ROOT:
            prefix = prefix if prefix is not None else stated
            rooted = declaring.root_registry(prefix) if prefix is not None else None
            drafted = (key or rooted[0], prefix, rooted[1] if key in (None, rooted[0]) else declaring.derived_title(key)) \
                if rooted is not None else None
        else:
            drafted = declaring.recognised(path.removesuffix(".md"))
        chosen = key if key is not None else drafted[0] if drafted is not None else \
            declaring.derived_key(path.removesuffix(".md"))
        prefix = prefix if prefix is not None else drafted[1] if drafted is not None else None
        if chosen is None:
            raise fail("E-DECLARE-PREFIX", path, "tessr derives no registry key from this folder's name, and a key "
                       "stays taken once its ledger exists", "--key", "none", taken.choose(path, None, prefix, title))
        if prefix is None:
            raise fail("E-DECLARE-PREFIX", path, "tessr knows no prefix for this folder, and a prefix stays taken once "
                       "its ledger exists", "--prefix", "none",
                       taken.choose(path, chosen, declaring.suggested_prefix(chosen), title))
        named = title if title is not None else drafted[2] if drafted is not None else declaring.derived_title(chosen)
        return chosen, prefix, named

    @staticmethod
    def _untaken(taken: _Taken, key: str, prefix: str, path: str, title: str | None) -> None:
        """Refuse `E-DECLARE-TAKEN` a key or a prefix that is `taken` (ADR-26.2.19). Its `next` moves the registry that
        holds them to `path` when that registry holds no entry and holds every one of them (ADR-26.2.21); else it
        names the whole command, `title` among it when one was given, each part taken left for the reader to
        choose."""
        held = [*([("key", key, taken.keys[key])] if key in taken.keys else []),
                *([("prefix", prefix, taken.prefixes[prefix])] if prefix in taken.prefixes else [])]
        if not held:
            return
        holders = {holder for _, _, (_, holder) in held}
        move = next(iter(holders)) if len(holders) == 1 and holders <= taken.empty else None
        suggestion = declaring.command(path, None if key in taken.keys else key,
                                       None if prefix in taken.prefixes else prefix, title)
        raise _single([Diagnostic("E-DECLARE-TAKEN", f"registries.{key}", f"the {part} {value} is taken: {why}",
                                  f"a {part} no registry declares and no ledger records", f'"{value}"',
                                  f"tessr registry move {operand(move)} {flagged('--path', path)}" if move is not None
                                  else f"choose another {part}, {FOR_GOOD[part]} once its ledger exists: {suggestion}")
                       for part, value, (why, _) in held])

    def _drafting_state(self) -> DesiredState | None:
        """The state a provisional mint drafts against while the default branch holds no configuration (ADR-8.2): the
        working tree's own, which grants nothing and writes no Ledger; None when the working tree holds no
        configuration, or one validation refuses, so that the mint keeps the refusal of the default branch."""
        data = ownfiles.held(self.worktree, REGISTRIES_FILE)
        if data is None:
            return None
        try:
            return self._worktree_state(data.decode("utf-8"))
        except (TesseraError, UnicodeDecodeError):
            return None

    def _worktree_state(self, text: str) -> DesiredState:
        """The desired state the working tree would declare with `text` as its configuration, refused as `tessr setup
        validate --worktree` refuses it."""
        data = text.encode("utf-8")
        documents, diagnostics = validate_documents({REGISTRIES_FILE: data}, format_context(self.git))
        if diagnostics:
            raise TesseraError(diagnostics)
        return state_from(documents, None, data)

    def _started_first(self, act: str) -> str:
        """`act`, the adoption or the mint that ends the `next:` of a landed declaration, after the convergence, which asks
        for the Ledger's word (ADR-2.2); alone in a tree that drafts, where the convergence is refused and the
        validation starts it."""
        return act if self._drafting() is not None else f"{CONVERGE} && {act}"

    def _mint_again(self, request: MintRequest) -> str:
        """`request`, run again once the declaration of its Registry has landed (ADR-32.2.11): a provisional mint waits
        for no Ledger."""
        command = request.command(request.registry)
        return command if request.provisional else self._started_first(command)

    def _declaring_next(self, state: DesiredState, landed: dict[str, Any], remote: str, branch: str,
                        declared: str) -> str:
        """The `next` of a declaration (ADR-26.2.19), by the rule of `init`'s (ADR-26.2.12): the configuration's
        commit when `git add` has a change to stage, its landing on the default branch `branch` (its push from it, or
        its merge from another branch or a detached `HEAD`), then the convergence that starts the
        ledgers (ADR-2.2) and the adoption of the storage path of each registry the working tree declares and the default
        branch does not, in key order. While the default branch holds no configuration, the line is the first landing's, as every
        `next:` of that state names it (`declared_line`, ADR-26.2.3): its commit of `.tessera/registries.toml`, its
        landing, then `tessr init`, which names the adoption still to plan. Once one has landed, in a clone with no
        `pre-commit` hook that runs the gate (`_hooked`), the adoption's plan is followed by the clause `; then, once
        adopted: tessr init` (`INIT_TAIL`, ADR-26.2.21, ADR-26.2.24.7's rule 1): joined by ` && `, it would run before
        anything is granted. The commit
        holds, after the configuration, each document the declaration brings (`bringing`) that git shows untracked or
        changed, so that the documents the adoption numbers land with it (ADR-26.2.21); but the documents of a Registry
        that brings one with no number land first, in a commit of their
        own, since the commit hook refuses one commit that declares the registry and brings it that document (AC-135):
        on another branch, the declaration, of `declared`, waits for that landing."""
        found = bringing(self.git, [registry for key, registry in state.registries.items() if key not in landed],
                         remote, branch)
        again = suggested("tessr setup declare", [declared])
        if self._unlanded():
            return declared_line(self.git, remote, branch, found, again)
        documents, whole = found.opening(remote, branch, self._checked_out(), again)
        if whole:
            return found.after_the_operation(documents)
        adopt = suggested("tessr adopt", [state.registries[key].path for key in sorted(state.registries)
                                          if key not in landed], "--plan")
        return self._landing_then(
            "Declare Tessera registries", remote, branch, self._started_first(adopt), found.beside,
            said="and adopt its documents", adopted="" if self._hooked() else INIT_TAIL, index=found.index,
            lead=documents)

    def _restore_commit(self, state: DesiredState, restored: str) -> str:
        """The `next:` of a drafted `tessr ledger restore` (ADR-26.2.24.13): the commit of the Moves file, its message
        `Restore <restored>`, then, on the Default branch, its push, or, on another branch, its landing on the Default
        branch in words, as section 2.12's table writes the four shapes. A retirement travels with the change it
        belongs to; a restore is a change of its own."""
        index = landings.changes(self.git)
        commit = landings.commit(f"Restore {restored}", [movesfile.MOVES_FILE], index)
        branch, remote = state.default_branch, state.remote
        if self._checked_out() == branch:
            line = f"{commit} && git push {operand(remote)} {operand(branch)}" if remote else commit
        else:
            line = f"{commit}; {landings.land('that commit', remote, branch)}"
        return landings.after_operation(index, line)

    def _landing_then(self, message: str, remote: str, branch: str, then: str, files: landings.Files = landings.Files(),
                      said: str = landings.AGAIN, written: bool = False, adopted: str = "",
                      index: landings.Changes | None = None, lead: str = "",
                      held: landings.Files = landings.Files()) -> str:
        """The working tree's configuration landed on the default branch `branch`, then `then` (ADR-26.2.19's table),
        a command line; where the landing is a step in words, on another branch, the line is two clauses, the second
        opening with `then` and ending on `then` after `said` and `: ` (`landings.land`), or, with no `then`, ending on
        the landing's words and opening with none, since only a clause that ends on a command opens with `then`
        (ADR-26.2.24.7);
        `adopted`, a command that must follow the grant of the adoption plan `then` names, is a last clause of its
        own, `; then, once adopted: <adopted>`:
        its commit with `message` when `git add` has a change to stage, then its push from `branch`, or its merge from
        another branch or a detached `HEAD`. When that commit would leave an agent file naming another configuration
        (`_agents_chained`), the line starts with `tessr setup agents && `, and its `git add` adds each such file last,
        in the order `setup agents` prints them (ADR-26.2.21): one commit holds the
        configuration and the agent files that name it, the rest of the line unchanged. `files`, staged in that commit
        after the configuration: the documents a declaration brings (ADR-26.2.19), the declaring file of a
        global registry's among them, created or found untracked (ADR-32.2.12). `index`, what git reports of the working
        tree, read here when not given. `written`, whether the steps before the
        landing write the configuration, so that the commit is made whatever the working tree holds now. `held`, what
        those steps stage. `lead`, what the line says and runs before it all, but for a git operation under way
        (`landings.after_operation`)."""
        index = landings.changes(self.git) if index is None else index
        to_commit = written or bool(files.named) or REGISTRIES_FILE in index.changed
        stale = self._agents_chained(remote, branch) if to_commit else []
        brought = landings.Files((*files.named, *map(landings.literal, stale)), files.paths | set(stale), files.gone)
        commit = (f"{AGENTS_NEXT} && " if stale else "") + landings.commit(message, [REGISTRIES_FILE], index, brought, held) \
            if to_commit else ""
        once = f"; then, once adopted: {adopted}" if adopted else ""
        if self._checked_out() == branch:
            push = f"git push {operand(remote)} {operand(branch)}" if remote else ""
            line = lead + " && ".join(command for command in (commit, push, then) if command) + once
            return landings.after_operation(index, line) if commit else line
        landing = landings.land("that commit" if to_commit else f"the commit of {REGISTRIES_FILE}", remote, branch,
                                then, said)
        if not commit:
            return lead + landing + once
        return landings.after_operation(index, lead + (f"{commit}; then {landing}" if then else f"{commit}; {landing}") + once)

    def _agents_chained(self, remote: str, branch: str) -> list[str]:
        """The agent files a `declare` or `detect` write leaves stale (`_stale_agents`), which its `next` has `tessr
        setup agents` rewrite and its commit stage (ADR-26.2.21); none while the default branch `branch` holds no
        configuration, since `setup agents` refuses `E-CONFIG-SOURCE` there and a first declaration reaches it through
        `tessr init`."""
        commit = self.git.resolve(source_ref(branch, remote))
        spec = f"{commit}:{REGISTRIES_FILE}"
        if commit is None or self.git.read_paths([spec])[spec] is None:
            return []
        return self._stale_agents()

    def setup_horizon(self, revision: str, plan_only: bool) -> dict[str, Any]:
        """`tessr setup horizon <commit> [--plan]` (ADR-26.2.22, ADR-6.2): the move of the repository's horizon to the
        commit `revision` names, written as `[horizon] start = "<sha>"` in the working tree's configuration, with what
        the move frees (`horizon.freed`) and the `next` that commits and lands it alone. Refused before any write, as
        the gate would refuse it: `E-CHECK-START` for a commit that is no first-parent commit of the default branch or
        does not descend from the current start, or that `horizon.start_refusal` refuses, one whose tree this build does
        not judge among them, `E-HORIZON-MIXED` for a working tree whose configuration holds another change. While the
        default branch holds no configuration, as after a clear (ADR-13.2), the working tree's
        draft is the first configuration: the move is written into it and lands with it, so no other change of it is
        refused. `plan_only` prints the same and writes nothing."""
        try:
            state = self.desired()
            first = False
        except DesiredAbsent as exc:
            state = replace(validate_worktree(self.git), coordinate=exc.commit, default_branch=exc.branch)
            first = True
        commit = self.git.revision(revision)
        if commit is None:
            raise fail("E-CLI-USAGE", "<commit>", "the horizon names no commit of this clone", "a revision git resolves",
                       quoted(revision), "name a first-parent commit of the default branch: git log --first-parent "
                       f"--format=%H {operand(state.default_ref)}")
        raw = ownfiles.held(self.worktree, REGISTRIES_FILE).decode("utf-8")
        ending = detect.line_ending(raw)
        text = detect.as_lf(raw, ending)
        desired = checking.plain_config(self.git, state.coordinate)[REGISTRIES_FILE]
        try:
            judged = toml.loads(text)
        except toml.TOMLDecodeError:
            judged = None
        changes = [] if first else horizons.other_changes(desired, judged) if judged is not None else ["the whole file"]
        if changes:
            raise fail("E-HORIZON-MIXED", REGISTRIES_FILE,
                       f"the working tree's configuration also changes {', '.join(changes)}, and a move of the "
                       "horizon lands alone", "a configuration that differs from the default branch's by nothing else",
                       f"a change to {', '.join(changes)}",
                       f"see the configuration change in flight: git diff -- {REGISTRIES_FILE}; then land it or undo it, "
                       f"and move the horizon: tessr setup horizon {operand(revision)}", path=REGISTRIES_FILE)
        allocator = self.allocator(state)
        view = allocator.view_refs()
        heads = self._heads(state, allocator.local_view(view))
        start = horizons.current(self.git, state, allocator.local_view(view), view)
        if state.coordinate is None or not first_parent_of(self.git, commit, state.coordinate):
            raise TesseraError(horizons.unlisted_error(commit, state))
        if start is not None and commit != start and not self.git.is_ancestor(start, commit):
            raise TesseraError(horizons.back_error(commit, start, None, state))
        refused = horizons.start_refusal(
            self.git, self.index, state, heads, judged, commit,
            lambda at: checking.lineage_at(self.git, self.index, at, self._cache, self._ledgers_read), start) \
            if not first and commit != start else []
        if refused:
            raise TesseraError(refused if len(refused) > 1 else refused[0])
        floors = horizons.floors_in_view(self.git, state, view)
        frees = [item.to_json(commit) for item in horizons.freed(self.git, self.index, state, heads, floors.held, start,
                                                                 commit)]
        if not plan_only:
            self._write_configuration(raw, detect.with_ending(horizons.with_start(text, commit), ending))
        _, _, branch, remote = locate_coordinate(self.git)
        message = horizons.COMMIT_MESSAGE.format(short=commit[:12])
        return {"plan": plan_only, "start": commit, "from": start, "frees": frees, "written": not plan_only,
                "next": None if plan_only else self._landing_then(message, remote, branch, ""),
                **ledger.floor_notices(floors)}

    def _part_next(self, keys: list[str]) -> str:
        """The `next` of a proposal written part by part (ADR-26.2.21): the written part landed, then the same
        `tessr setup detect`, which writes the next part."""
        _, _, branch, remote = locate_coordinate(self.git)
        rerun = " ".join(["tessr setup detect", *(operand(key) for key in keys)])
        return self._landing_then(f"Land a part of {rerun}", remote, branch, rerun)

    # -- the red button ----------------------------------------------------------------------------------------

    def resetter(self, state: DesiredState) -> resetting.Reset:
        from ..recovery import reset as resetting

        allocator = self.allocator(state)

        def standing() -> dict[str, ledger.LedgerHead | None]:
            """Every head, a lost Ledger's as it stands, since the reset is what repairs it (ADR-2.2, rule 1)."""
            return self._heads(state, {**allocator.fetched_view(), **allocator.local_view(allocator.trusted().refs)})
        return resetting.Reset(self.git, self.runtime, state, self.index, standing, self._known_heads())

    def reset(self, body: dict[str, Any], plan_only: bool) -> dict[str, Any]:
        """`tessr ledger reset <registry> [--plan]`: the plan, which writes nothing, or the confirmed apply, each judging
        the documents by the default branch as the remote holds it now (`_default_now`); the Global registry's key joins its
        histories by their names (ADR-34.2.4). The git floor is checked before any other git call (UGD-18)."""
        from ..recovery import reset as resetting

        identity.check_git_version(self.git, resetting.GIT_NEEDS)
        request = resetting.Request(str(body.get("registry", "")), _reset_includes(body.get("include")),
                                    _reset_floor(body.get("floor")), _reset_unknown(body.get("unknown")))
        _, _, branch, remote = locate_coordinate(self.git)
        read = self._default_now(remote, branch, f"tessr ledger reset {operand(request.registry)} --plan")
        with gitio.overlaid(read):
            state = self.desired()
            registry = state.names if state.names is not None and request.registry == state.names.key else \
                self._registry(state, request.registry,
                               lambda: f"tessr ledger reset {operand(request.registry)}{' --plan' if plan_only else ''}")
            resetter = self.resetter(state)
            if plan_only:
                return {**resetter.plan(request, registry).json, "configuration": self._configuration(state)}
            self._shared("tessr ledger reset")
            confirm, digest = body.get("confirm"), body.get("digest")
            landed = resetter.apply(request, registry, None if confirm is None else str(confirm),
                                    None if digest is None else str(digest))
        self._take(read)
        return landed

    def purger(self, state: DesiredState) -> purging.Purge:
        from ..recovery import purge as purging

        return purging.Purge(self.git, self.runtime, state)

    def purge(self, body: dict[str, Any], plan_only: bool) -> dict[str, Any]:
        """`tessr ledger purge <registry> [--plan]`: the plan, which writes nothing, or the confirmed apply, each
        judging what is declared by the default branch as the remote holds it now (`_default_now`). The git floor is
        checked before any other git call, as for `reset` (UGD-18)."""
        from ..recovery import purge as purging

        identity.check_git_version(self.git, purging.GIT_NEEDS)
        request = purging.request_of(body)
        _, _, branch, remote = locate_coordinate(self.git)
        again = f"tessr ledger purge {operand(request.registry)} --plan"
        read = self._default_now(remote, branch, again)
        with gitio.overlaid(read):
            state = self.desired()
            purger = self.purger(state)
            if plan_only:
                return {**purger.plan(request).json, "configuration": self._configuration(state)}
            self._shared("tessr ledger purge")
            confirm, digest = body.get("confirm"), body.get("digest")
            landed = purger.apply(request, None if confirm is None else str(confirm),
                                  None if digest is None else str(digest))
        self._take(read)
        return landed

    def _default_now(self, remote: str, branch: str, again: str) -> dict[str, str | None]:
        """The default branch `branch` of `remote` as the remote holds it now, for a red button, which deletes a Ledger once
        its Registry is no longer declared, or releases a number once its document no longer states it (ADR-13.2): listed by `git ls-remote`, its objects brought by a fetch
        that moves no ref and writes no `FETCH_HEAD`, and answered by the name of its remote-tracking ref, for
        `gitio.overlaid`. The clone's own view may be older than a landing that declares the Registry again or moves its files, and
        nothing is deleted or released on its word: a remote that does not answer is refused `E-ALLOC-REMOTE`, its `next:` naming `again`,
        and a branch it no longer holds `E-CONFIG-SOURCE`. Nothing in Local mode, whose default branch is the clone's
        own."""
        self.runtime.high_water()  # refused in Local mode too, as `_default_tip` refuses it
        if remote == "":
            return {}
        name = f"refs/heads/{branch}"
        what = "reading the default branch failed"
        tip = self._default_tip(remote, branch, again)
        if not self.git.has_commit(tip):
            brought = self.git.run("fetch", "--no-auto-maintenance", "--no-write-fetch-head", "--refmap=", remote, name)
            if brought.returncode != 0:
                raise _unreached(remote, what, brought, again)
            if not self.git.has_commit(tip):
                raise fail("E-ALLOC-REMOTE", name, "the default branch moved while the plan read it", tip,
                           "another commit after the fetch", f"plan it again: {again}")
        return {_tracking(remote, branch): tip}

    def _default_tip(self, remote: str, branch: str, again: str) -> str:
        """The commit `branch` stands at on `remote`, whose HEAD must name it, both asked in one `git ls-remote`, before
        a purge, a clear or a reset reads anything else (ADR-13.2): where the HEAD names another branch than the clone
        records, or none that the remote holds, the answer of `branch` says nothing of the registries that are declared,
        and the button is refused `E-CONFIG-SOURCE` (`Allocator.refuse_other_default`); a remote that does not answer,
        `E-ALLOC-REMOTE`, its `next:` naming `again`. A High-water file that does not read is refused before the remote
        is asked (AC-451), as `_read_remote` refuses it. The apply asks again, but no lease of its push can hold a HEAD: one
        that is changed between that answer and the push is not seen."""
        self.runtime.high_water()
        name = f"refs/heads/{branch}"
        listed = self.git.run("ls-remote", "--symref", remote, "HEAD", name)
        if listed.returncode != 0:
            raise _unreached(remote, "reading the default branch failed", listed, again)
        repoint = fetch_and_record_next(self.git, remote)
        Allocator.refuse_other_default(listed.lines, remote, branch, repoint)
        tip = next((oid for oid, _, found in (line.partition("\t") for line in listed.lines)
                    if found == name), None)
        if tip is None:
            raise fail("E-CONFIG-SOURCE", head_ref(remote), f"the clone's record of the remote's HEAD names {branch}, a "
                       "branch the remote no longer holds", f"{name} on {operand(remote)}", "no ref", repoint)
        return tip

    def clear(self, body: dict[str, Any], plan_only: bool) -> dict[str, Any]:
        """`tessr setup clear [--plan]` (ADR-13, ADR-26.2.22): the plan, which writes nothing, or the confirmed apply,
        in two runs (ADR-13.2). While the Default branch declares a Registry, its configuration, located by the working
        tree's, makes the first run, the tree part; once a commit of it removed the configuration, the configuration
        that commit removed (`clear.cleared_state`) makes the second, the ledgers and the clone's part; with neither,
        only the clone's part is read. Which run it is follows from the default branch as the remote holds it now
        (`_default_now`), never from the clone's last fetch: a configuration that landed again since declares its
        ledgers live."""
        from ..recovery import clear as clearing

        identity.check_git_version(self.git, clearing.GIT_NEEDS)
        read: dict[str, str | None] = {}
        while True:
            with gitio.overlaid(read):
                state, removed = self._clears()
                unread = [(remote, branch) for remote, branch in clearing.rests_on(self.git, state)
                          if _tracking(remote, branch) not in read]
            if not unread:
                break
            for remote, branch in unread:
                read.update(self._default_now(remote, branch, "tessr setup clear --plan"))
        with gitio.overlaid(read):
            clearer = clearing.Clear(self.git, self.index, self.worktree, self.runtime.dir, state, removed,
                                     self.runtime.high_water())
            typed = " ".join(["tessr setup clear", *(["--plan"] if plan_only else []), *(
                f"--{name} {operand(str(body[name]))}" for name in ("confirm", "digest") if body.get(name) is not None)])

            def refuse(plan: clearing.Plan) -> TesseraError | None:
                """The first run's refusal over a git operation under way, or an uncommitted change of a file it writes and stages."""
                if plan.phase != clearing.TREE or not plan.tracked:
                    return None
                return self._refuse_operation(typed, plan_only) or self._refuse_dirty(
                    [edit.path for edit in plan.tracked], MOVE_DIRTY + typed, plan_only)

            if plan_only:
                plan = clearer.plan()
                return _with_refusal(plan.json, refuse(plan))
            self._shared("tessr setup clear")
            confirm, digest = body.get("confirm"), body.get("digest")
            applied = clearer.apply(None if confirm is None else str(confirm), None if digest is None else str(digest), refuse)
        if not applied["nothing"]:
            self._take(read)
        return applied

    def _take(self, read: dict[str, str | None]) -> None:
        """The clone's view of each default branch moved to what an apply that landed read (`_default_now`), as a fetch
        moves it: what the apply prints names that commit, and a later command locates it by this view."""
        lines = [f"update {name} {tip}\n" for name, tip in read.items() if tip is not None]
        if lines:
            self.git.check("update-ref", "--stdin", input_bytes="".join(lines).encode("utf-8"))

    def _clears(self) -> tuple[DesiredState | None, str | None]:
        """The configuration a clear reads, and the commit that removed it from the default branch: None and None for
        a clone whose default branch locates none, the commit None while the default branch still holds it."""
        from ..recovery import clear as clearing

        held = ownfiles.is_file(self.worktree, REGISTRIES_FILE)
        pointers = None if held else clearing.declaring(self.git)
        if held or pointers is not None:
            try:
                return self.desired(pointers), None
            except DesiredAbsent:
                pass
        return clearing.cleared_state(self.git) or (None, None)

    def restore(self, body: dict[str, Any], plan_only: bool) -> dict[str, Any]:
        """`tessr ledger restore <id> | --name "<name>" [--plan]` (ADR-34.2.3): an ending returned to the same
        holder by one Ledger commit, a red button (ADR-13.2): `plan_only` writes nothing and answers the plan and its
        digest; the apply writes only with the Registry's key typed (`confirm`) and that digest (`E-RESTORE-CONFIRM`,
        refused before anything is read), and refuses a plan that changed since (`E-RESTORE-MOVED`). In remote mode
        both read the remote in place of a fetch first (`_read_remote`), so a refused apply moves no ref; an apply whose
        digest holds then fetches what `tessr system fetch` fetches, as `retire` does, and computes its plan again on
        the Default branch's tree just fetched. The MCP door is read-only, so it never reaches this verb.

        **Drafted by default** (ADR-34.2.9): with neither `--plan` nor `--now`, the plan is computed as `--plan`
        computes it, printed, and its line appended to the working tree's Moves file, `restore<TAB><id><TAB>
        <generation>` or `restore-name<TAB><name><TAB><generation>`, with no key typed: the reviewed commit that lands
        the line is its confirmation, and `tessr sync` records it. The plan, and the draft, read the Ledger with the
        working tree's drafted acts applied; the apply, `--now`, reads it as recorded, once the convergence recorded
        what the Default branch's tree drafts."""
        entry_id, name = body.get("id"), body.get("name")
        if (entry_id is None) == (name is None):
            raise fail("E-CLI-USAGE", "tessr ledger restore", "a restore names one entry by its id, or one name",
                       '<id>, or --name "<name>"', "both" if entry_id is not None else "neither",
                       'to return an entry: tessr ledger restore <id> --plan; to return a name: tessr ledger restore '
                       '--name "<name>" --plan')
        command = (f"tessr ledger restore {operand(str(entry_id))}" if entry_id is not None
                   else f"tessr ledger restore --name {quoted(str(name))}")
        entry_id, name = (str(entry_id) if entry_id is not None else None, str(name) if name is not None else None)
        now = body.get("now") is True and not plan_only
        if now:
            self._shared("--now", command)
        state = self.desired()
        registry, number = self._restored_entry(state, entry_id)
        confirm, digest = body.get("confirm"), body.get("digest")
        if now:
            _restore_confirmed(registry.key, command, None if confirm is None else str(confirm),
                               None if digest is None else str(digest))
        if state.local_mode:
            if not now:
                return self._restore(state, command, entry_id, name, digest, plan_only, now)
            planned = self._restore(state, command, entry_id, name, digest, True, False)
        else:
            _, read = self._read_remote(state, f"{command} --plan")
            with gitio.overlaid(read):
                if not now:
                    return self._restore(self.desired(), command, entry_id, name, digest, plan_only, now)
                planned = self._restore(self.desired(), command, entry_id, name, digest, True, False)
        if digest != planned["digest"]:
            raise _restore_moved(registry.key, digest, planned["digest"], command)
        if not state.local_mode:
            self._fetch_all(state, f"{command} --plan")
        return self._restore(self.desired(), command, entry_id, name, digest, False, now, planned)

    def _restored_entry(self, state: DesiredState, entry_id: str | None) -> tuple[Registry | GlobalRegistry, int | None]:
        """What a restore names (ADR-34.2.3): the Registry of the entry `entry_id` and its number, or the Global
        registry for a name, refused `E-MINT-REGISTRY` where the project declares none."""
        if entry_id is not None:
            return self._retired_entry(state, entry_id)
        if state.names is None:
            raise fail("E-MINT-REGISTRY", "--name", "this project declares no global registry, so it binds no name",
                       "a [global] table on the default branch", "no [global] table", GLOBAL_DECLARE_NEXT)
        return state.names, None

    def _restore(self, state: DesiredState, command: str, entry_id: str | None, name: str | None,
                 digest: str | None, plan_only: bool, now: bool, planned: dict[str, Any] | None = None
                 ) -> dict[str, Any]:
        """`restore`'s plan or apply on `state`, read after the fetch, or the plan's read of the remote, in remote mode
        (ADR-34.2.3), once an apply's key and digest were typed (`_restore_confirmed`). Its refusals, in this order,
        each before anything is written: `E-RESTORE-STATE` (`restoring.of_entry`, `restoring.of_name`);
        `E-RESTORE-UNBOUND` for a numbered Entry the Default branch's tree binds at none of its paths once returned;
        `E-RESTORE-TREE` for a name, or a global entry, the working tree does not declare; then `E-RESTORE-MOVED`. A
        plan and a draft read the head with the working tree's drafted acts applied; an apply refuses
        `E-RESTORE-STATE` while those acts change the Registry's head, since it writes the Ledger as recorded."""
        from ..recovery import reset as resetting, restore as restoring

        registry, number = self._restored_entry(state, entry_id)
        key = registry.key
        allocator = self.allocator(state)
        if not now:
            fetched = allocator.fetched_view()
        else:
            _, fetched = self._converge(state, apply=True, named=frozenset({key}), fetched=not state.local_mode)
        named = registry is state.names
        overlay = self._worktree_overlay(state, fetched)
        head = self._act_heads(state, fetched)[key] if now else overlay.heads[key]
        if now:
            recorded_head = head
            number_of = (recorded_head.binding(name).number if name is not None and recorded_head is not None
                         and recorded_head.binding(name) is not None else number)
            touching = [line.text.replace("\t", " ") for line, applied, _, _ in overlay.applied if applied == key and (
                line.key in (name, registry.entry_id(number_of) if number_of is not None else None)
                or (named and recorded_head is not None and (bound := recorded_head.binding(line.key)) is not None
                    and bound.number == number_of))]
            if touching:
                raise fail("E-RESTORE-STATE", movesfile.MOVES_FILE, "your working tree drafts an act on what this "
                           "restore returns, which its Ledger does not record, and --now writes the Ledger as "
                           "recorded", "a working tree that drafts no act on it, or the restore drafted",
                           ", ".join(touching), f"to draft the restore beside them: {command}; to restore it at once, "
                           f"land those lines, then record them and plan it again: tessr sync && {command} --plan")
        recorded = self._act_heads(state, fetched)[key]
        scope, subject = ("name", name) if name is not None else ("entry", str(number))
        drafted_last = drafted.generation(head, scope, subject) > drafted.generation(recorded, scope, subject)
        found = (restoring.of_name(self.git, registry, head, name, drafted_last) if name is not None
                 else restoring.of_entry(self.git, registry, head, number, key if named else None, drafted_last))
        default = naming_rows.default_declared(self.git, state, registry) if named else frozenset()
        if named:
            names, coordinate, reading = self._restored_names(state, found, default)
        else:
            self._unbound_refusal(state, found, command)
            names, coordinate, reading = [], "", None
        plan = self._restore_plan(found, names)
        plan["digest"] = resetting.digest_of(plan)
        if plan_only or not now:
            configuration = (checking.selected_configuration(self.git, state, reading.form) if reading is not None
                             else self._configuration(state))
            if not plan_only:
                act = (movesfile.RESTORE, found.entry_id) if name is None else (movesfile.RESTORE_NAME, name)
                drafted_line = self._draft_acts(state, fetched, [(*act, "", "")])
                return {**plan, "configuration": configuration, "drafted": drafted_line,
                        "next": [self._restore_commit(state, found.entry_id if name is None else f'"{name}"')]}
            return {**plan, "configuration": configuration,
                    "next": [command if self._drafting() is not None else
                             f"to draft it: {command}; to restore it at once: {command} --now --confirm {key} "
                             f"--digest {plan['digest']}"]}
        if planned is None or _unheaded(plan) != _unheaded(planned):
            raise _restore_moved(key, digest, plan["digest"], command)
        author = self._signer() if found.signed else ledger.IDENTITY
        message = found.headline() + "\n" + (
            "\n" + _record_lines("restore", [item for item, _ in names], coordinate) if names else "")

        def compute(current: ledger.LedgerHead) -> tuple[ledger.BuiltCommit, str]:
            if current.commit != found.head.commit:
                raise fail("E-RESTORE-MOVED", ledger.ledger_ref(key), "the ledger moved since the plan was confirmed",
                           f"the head {found.head.commit[:12]}", f"the head {current.commit[:12]}",
                           f"plan it again, read it, and confirm the new digest: {command} --plan")
            built = allocator.child(current, current.counter, found.rows(), found.op(), message,
                                    superseded=found.superseded(), names=found.bindings(default), author=author)
            return built, built.commit

        commit, _ = allocator.write({key: compute}, fetched)[key]
        return {"plan": False, "registry": key, "id": found.entry_id, "name": name, "ledger": commit,
                "entry": found.entry, "names": [restored for restored, _ in found.names], "digest": plan["digest"]}

    def _unbound_refusal(self, state: DesiredState, found: Any, command: str) -> None:
        """`E-RESTORE-UNBOUND` (ADR-34.2.3): the Default branch's tree, just fetched, judged against the Ledger as the
        restore would leave it, holds the numbered Entry's document neither at its recorded locator nor at a path it
        followed from there. Its `next:` is the commit that puts the file back at its recorded path, from the parent of
        the commit of the Default branch that last changed that path, in words where work stands there (`landings.free`),
        then the restore's plan again; once that commit lands, the restore passes."""
        registry, number = found.registry, found.number
        restored = replace(found.head, rows=tuple(found.rows()), superseded=found.superseded())
        if self._default_binding(state, registry, restored, number) is not None:
            return
        row = found.head.row(number)
        path = registry.repo_path(row.locator) if registry.kind == "directory" else row.locator.split("#", 1)[0]
        last = (self.git.run("rev-list", "-1", state.coordinate, "--", landings.literal(path)) if state.coordinate is not None
                else None)
        landing = landings.land("that commit", state.remote, state.default_branch, f"{command} --plan",
                                "and restore again", fetches=True)
        free = landings.free(self.git, path)
        if registry.kind == "directory" and free and last is not None and last.text.strip():
            index = landings.changes(self.git)
            commit = landings.commit(f"Put back {found.entry_id} at {path}", [], index,
                                     held=landings.Files((landings.literal(path),), frozenset({path})))
            put = f"git checkout {last.text.strip()[:12]}^ -- {operand(landings.literal(path))} && {commit}"
            remedy = (f"put its file back at its recorded path, land it and restore again: {put} && git push "
                      f"{operand(state.remote)} {operand(state.default_branch)} && {command} --plan"
                      if self._checked_out() == state.default_branch and state.remote else
                      f"put its file back at its recorded path: {put}; then {landing}")
            remedy = landings.after_operation(index, remedy)
        else:
            keeping = "" if free or registry.kind != "directory" else ", keeping the work that stands there"
            remedy = f"commit {found.entry_id}'s document at {file_in_next(path)}{keeping}, {landing}"
        raise fail("E-RESTORE-UNBOUND", found.entry_id, f"{state.default_ref} holds no document of {found.entry_id} at "
                   f"{path} or at a path it followed, so the restored entry would bind nothing",
                   f"its document at {path} on {state.default_branch}", "no such file", remedy)

    def _restored_names(self, state: DesiredState, found: Any, default: frozenset[str]
                        ) -> tuple[list[tuple[naming.Preview, list[dict[str, Any]]]], str, WorktreeReading]:
        """Each name a restore returns, read in the working tree under the configuration `check --tree worktree`
        selects (ADR-34.2.3): `E-RESTORE-TREE` when that tree declares none of them, at `<key>#<name>`, its `next:` to put
        the declaring row back, then the plan again; else each name's preview in the tree as the restore leaves it, and
        for each of its citations what it was before: the retired name itself, the citation a shorter name made there
        (rule N7), or plain words; with the working tree's coordinate and the reading."""
        reading = self._worktree_reading()
        before = naming_rows.judge_names(self.git, reading.judging, found.head, reading.tree, self.index)
        returned = [name for name, _ in found.names]
        if not set(returned) & set(before.declared()):
            first = returned[0]
            where = before.seen.get(first, found.registry.files[0])
            asked = (f"tessr ledger restore --name {quoted(found.asked)}" if found.asked is not None
                     else f"tessr ledger restore {found.entry_id}")
            raise fail("E-RESTORE-TREE", f"{found.registry.key}#{first}", f'your working tree declares no row of '
                       f'"{first}", so the restored name would cite nowhere', f'a row declaring "{first}"',
                       "no such row", f'put back the row that declares {name_in_next(first)} in {place_in_next(where)}, then plan the restore '
                       f"again: {asked} --plan")
        after_head = replace(found.head, rows=tuple(found.rows()), superseded=found.superseded(),
                             names=found.bindings(default))
        after = naming_rows.judge_names(self.git, reading.judging, after_head, reading.tree, self.index)
        before_set, after_set = naming.name_set(reading.judging, before), naming.name_set(reading.judging, after)
        held, left = self._name_tables(reading.judging, reading.tree, [after_set, before_set])
        previews = naming.preview(self.git, held, returned)
        out = []
        for item in previews:
            cited = item.name in before_set.names
            was = dict(naming.fallbacks(item.name, held.names, left.names))
            out.append((item, [{"name": item.name, "address": citation.address} if cited
                               else ({"name": was[citation][0].name, "address": was[citation][0].address}
                                     if was.get(citation) else None)
                               for citation, _ in item.citations]))
        return out, coordinate_text(checking.stamp(self.git, reading.tree, reading.judging)), reading

    @staticmethod
    def _restore_plan(found: Any, names: list[tuple[naming.Preview, list[dict[str, Any]]]]) -> dict[str, Any]:
        """A restore's plan, the part its digest covers (ADR-34.2.3): the Entry and its state, each name returned with
        its state and its citations in the working tree, each line with what it was before (`was`, null for plain
        words), the act it undoes, the successors it removes, and the Ledger head it was computed against."""
        states = dict(found.names)
        listed = []
        for item, was in names:
            preview = item.to_json()
            for line, before in zip(preview["lines"], was, strict=True):
                line["was"] = before
            listed.append({**preview, "state": states[item.name], "becomes": ledger.ACTIVE})
        act = found.undoes
        return {"plan": True, "registry": found.registry.key, "id": found.entry_id, "name": found.asked,
                "entry": {"state": found.entry_from, "becomes": ledger.ACTIVE} if found.entry else None,
                "names": naming.texts_once(listed),
                "undoes": None if act is None else {"ledger": act.commit, "headline": act.headline,
                                                    "signer": act.signer, "day": act.day},
                "removes": {"successor": found.successor, "name_successor": found.name_successor},
                "head": found.head.commit}

    def init_agents(self, plan: bool = False, edit: list[str] = (), leave: list[str] = ()) -> dict[str, Any]:
        """`tessr setup agents [--plan] [--edit <path>]… [--leave <path>]…` (ADR-26.2.12,
        ADR-26.2.24.4): the generated files, rendered from the configuration the commit will hold, the working tree's
        (ADR-26.2.21), refused as `tessr setup validate --worktree` refuses it before any file is written; then the
        configuration file, written when the `[mcp]` answer, judged against the default branch's file, is `written`;
        that answer; the default branch it names; and the `next` that commits every file it manages that `HEAD` does
        not hold as the working tree does and lands that commit, or lands the commit that holds them when the default
        branch does not, null when the default branch holds them all (`_agents_next`), whichever run wrote them.

        A file the project holds that the run would edit (`agents.questions`) takes an answer: `edit` writes it,
        `leave` keeps it byte-unchanged, `left`. The configuration is never asked about. An answer for a file that
        needs none, the configuration among them, or two answers for one file, is refused `E-CLI-USAGE`; a file with
        no answer refuses `E-AGENTS-ASK`, nothing written. Under `plan` nothing is written and nothing refused for a
        missing answer: the answer lists each file and whether a write would change it, and `questions`, each file
        that needs an answer with the diff and the question."""
        from ..registries import agents

        rendered = validate_worktree(self.git)
        state = self.desired()
        asked = agents.questions(self.worktree, rendered)
        self._agents_answers(asked, edit, leave)
        if plan:
            mcp = agents.mcp_answer(ownfiles.held(self.worktree, REGISTRIES_FILE), state.source)
            files = [*agents.planned(self.worktree, rendered),
                     {"path": REGISTRIES_FILE, "changed": mcp == agents.MCP_WRITTEN}]
            return {"plan": True, "files": files, "questions": [item.to_json() for item in asked],
                    "load": agents.load_commands(rendered), "mcp": mcp, "default_branch": state.default_branch,
                    "next": None}
        unanswered = [item.path for item in asked if item.path not in (*edit, *leave)]
        if unanswered:
            raise agents_ask_refusal(unanswered[0])
        files = agents.write(self.worktree, rendered, frozenset(leave))
        mcp = agents.open_door(self.worktree, state.source)
        files.append({"path": REGISTRIES_FILE, "changed": mcp == agents.MCP_WRITTEN})
        return {"files": files, "load": agents.load_commands(rendered), "mcp": mcp,
                "default_branch": state.default_branch,
                "next": self._agents_next([str(item["path"]) for item in files if not item.get("left")], state)}

    def _agents_answers(self, asked: list[Any], edit: list[str], leave: list[str]) -> None:
        """Refuse `E-CLI-USAGE` an answer of `setup agents` for a file that needs none, so that an answer never reads
        as consent to something else, and a file answered twice (ADR-26.2.24.4). An answer for the link to the other file
        that the command manages is taken and changes nothing: the link is left alone."""
        from ..registries import agents

        needed = [item.path for item in asked]
        asked_nothing = agents.linked(self.worktree)
        for option, paths in (("--edit", edit), ("--leave", leave)):
            for path in paths:
                if path not in needed and path not in asked_nothing:
                    raise fail("E-CLI-USAGE", f"{option} {path}", "setup agents asks about no such file: it asks only "
                               "before it adds its block to a file the project holds, never about the configuration",
                               "one of " + (", ".join(needed) if needed else "no file"), path,
                               "read which files it asks about, then answer only those: tessr setup agents --plan")
                if path in edit and path in leave:
                    raise fail("E-CLI-USAGE", f"{option} {path}", "a file takes one answer",
                               "--edit or --leave", "both", "give it one answer, --edit or --leave; to read what each would add: "
                               "tessr setup agents --plan")

    def _stale_agents(self, state: DesiredState | None = None) -> list[str]:
        """The files `tessr setup agents` wrote that name another configuration than the working tree's (ADR-26.2.21,
        `agents.stale`): `notice[agents]`'s files, and what makes `tessr registry move` end with `next: tessr setup
        agents`. A working tree whose configuration file holds the bytes of the Desired state `state` read is rendered
        from that state, already validated, so a `status` with no change in flight starts no further git process
        (AC-309). A working tree whose configuration does not validate has no rendering to compare with: `setup
        agents` refuses it as `tessr setup validate --worktree` does, and `check` names its defects, so it names none."""
        from ..registries import agents

        if state is not None and state.source is not None and ownfiles.held(self.worktree, REGISTRIES_FILE) == state.source:
            return agents.stale(self.worktree, state)
        try:
            rendered = validate_worktree(self.git)
        except TesseraError:
            return []
        return agents.stale(self.worktree, rendered)

    def _agents_notices(self, state: DesiredState) -> list[dict[str, Any]]:
        """`notice[agents]` (ADR-26.2.21): one, naming each file `_stale_agents` names, with `tessr setup agents` as its
        `next`, which rewrites them from the same rendering and so clears it; none when no file is stale."""
        stale = self._stale_agents(state)
        return [{"kind": "agents", "files": stale, "next": AGENTS_NEXT}] if stale else []

    def _mcp_appended(self, merging: bool) -> bool:
        """Whether the working tree's configuration file is `HEAD`'s, or the index's while `merging`, with the `[mcp]` table `setup agents` appends, and
        nothing else: a change of the user's own, in flight, is theirs to commit, never named by its `next`."""
        from ..registries import agents

        if merging:
            staged = self.git.check("ls-files", "-s", "--", REGISTRIES_FILE).text.split()
            spec = staged[1] if staged else None
        else:
            head = self.git.resolve("HEAD")
            spec = f"{head}:{REGISTRIES_FILE}" if head is not None else None
        committed = self.git.read_paths([spec])[spec] if spec is not None else None
        current = ownfiles.held(self.worktree, REGISTRIES_FILE)
        if committed is None or current is None:
            return False
        written = self.git.committed_bytes({REGISTRIES_FILE: current}, {})[REGISTRIES_FILE][1]
        return written == committed + agents.MCP_TABLE.encode("utf-8")

    def _agents_next(self, paths: list[str], state: DesiredState) -> str | None:
        """The `next` of `setup agents` (ADR-26.2.12), in the shapes of the draft's (ADR-26.2.3), from the state of the
        files it manages, `paths` in the order printed, never from what this run wrote: the commit of each one git
        reports untracked, staged or changed (the configuration file only when its change is the `[mcp]` table alone,
        `_mcp_appended`), then its landing (`_named_next`); their `git add` alone beside another change of the
        configuration, whose own commit takes them (ADR-26.2.24.2). What the index holds is a git operation's
        while one is under way. When `HEAD` holds them all as the working tree does, the
        landing alone while the default branch, as last fetched, holds them otherwise; else None."""
        index = landings.changes(self.git)
        dirty = self._unstaged(set(paths)) if index.operation else self._dirty(paths)
        in_flight = REGISTRIES_FILE in dirty and not self._mcp_appended(bool(index.operation))
        pending = [path for path in paths if path in dirty and not (in_flight and path == REGISTRIES_FILE)]
        if pending and in_flight:
            return landings.stage(pending)
        if pending:
            return self._named_next(state, pending, AGENTS_COMMIT, landed=False, holding="them")
        landed = self.git.run("diff", "--quiet", state.default_ref, "HEAD", "--", *paths)
        if landed.returncode not in (0, 1):
            raise fail("E-GIT", "git diff", "comparing the default branch's files with HEAD's failed",
                       "exit status 0 or 1", f"exit status {landed.returncode}: {landed.text.strip()}",
                       f"check that {in_next(state.default_ref, 'the default branch')} and HEAD exist in this clone")
        return self._named_next(state, [], AGENTS_COMMIT, landed=landed.returncode == 0, holding="them")

    def _named_next(self, state: DesiredState, pending: list[str], message: str, landed: bool,
                    holding: str, then: str = "", why: str = "", held: landings.Files = landings.Files()) -> str | None:
        """A `next` naming the commit a setup step's files need, in the shapes of the draft's (ADR-26.2.3), shared by
        `setup agents` and `setup converge`: with `pending` files, their commit under `message`, then, on the default
        branch, its push when there is a remote; on another branch or a detached `HEAD`, its landing on the default
        branch. With none, while the default branch does not hold what `HEAD` does (not `landed`), the push or the
        landing of the commit that holds `holding`; else None. `held`, what the command staged itself, which that
        commit holds too (`landings.commit`). `then`, what follows the landing on the default branch, ends
        the landing's clause; `why`, a clause of words after the commit's, saying why it is due."""
        branch, remote = state.default_branch, state.remote
        on_default = self._checked_out() == branch
        if pending or held.paths:
            index = landings.changes(self.git)
            folders = ["" if registry.at_root else registry.path for registry in state.registries.values()
                       if not registry.is_file]
            commit = landings.commit(message, [], index, landings.naming(pending, folders, index), held)
            if on_default:
                line = commit + (f" && git push {operand(remote)} {operand(branch)}" if remote else "") \
                    + (f"; {why}" if why else "")
            else:
                line = f"{commit}; {why + '; ' if why else ''}{landings.land('that commit', remote, branch)}{then}"
            return landings.after_operation(index, line)
        if landed:
            return None
        if on_default:
            return f"git push {operand(remote)} {operand(branch)}" if remote else None
        return landings.land(f"the commit that holds {holding}", remote, branch)
