"""What the client and the engine share on the wire, kept apart from the engine so that a CLI call
imports neither the engine nor the service (each call is a fresh process)."""

from __future__ import annotations

import errno
import hashlib
import hmac
import json
import os
import re
import shlex
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote_to_bytes

from .. import Uninstalled, quantity, stated_version, version_witness
from .errors import Diagnostic, TesseraError, command, fail, in_next, json_escaped, operand

REGISTRIES_FILE = ".tessera/registries.toml"
POLICY_FILE = "views.toml"
"""The view policy file that `tessr kb export` reads when the command names none (ADR-30.2.4)."""
"""The configuration's file, which the engine reads and a door names: the configuration line of a working tree
whose copy differs from the default branch's says where it is read (ADR-26.2.20)."""
STOPPING_MESSAGE = "the engine is stopping"
BUILD_HEADER = "X-Tessera-Build"
DOOR_HEADER = "X-Tessera-Door"
CLIENT_HEADER = "X-Tessera-Client"
MCP_DOOR = "mcp"
HINT_DOOR = "hint"
OPEN = "open"
CLOSED = "closed"
UNANSWERED = "unanswered"
BRIEF_LISTS = ("coverage.case_variants", "coverage.equal_titles", "cites", "cited_by", "outside_policy",
               "across.citers", "across.bindings")
"""The lists of the long brief a `/v1/brief` request's `list` names, to read that one list from an `offset` (ADR-10.2):
its two coverage lists, which no other endpoint returns, its three neighbour lists, the citers within
and outside the node's cite-from policy apart, each citer carrying the Address it cites, and the two lists of `across`
that other parts of a merged knowledge base add (ADR-38.2.5), empty where no other part is served."""
NEIGHBOUR_LISTS = ("cites", "cited_by", "outside_policy")
"""The neighbour lists of `BRIEF_LISTS`: those the command line pages too, `tessr brief <address> --list`."""
NAMED_CLONES = 10
"""The most clones a refusal and the session's note name; the rest are counted, `(+<k> more)`."""
SEARCH_ENTRIES = 10_000
"""The most directory entries the search for the Tessera clones below a folder reads (ADR-37.2.2): a count, so that a
warm disk and a cold one give one answer."""
SEARCHED = f"{SEARCH_ENTRIES:_}".replace("_", " ")
"""`SEARCH_ENTRIES` as a message writes it, `10 000`."""
CLONE_HEADER = "X-Tessera-Clone"
"""The clone's path from the folder its door started in, sent with every request when that folder is no Tessera clone
and the clone lies below it (ADR-37.2.3): its UTF-8, percent-encoded as `X-Tessera-Git-Dir` is, so the value is ASCII.
The engine writes every path of its answer from it, and names the clone in a field `clone`."""
NONCE_HEADER = "X-Tessera-Nonce"
GIT_DIR_HEADER = "X-Tessera-Git-Dir"
"""The client's `$GIT_DIR`, as it spells it, percent-encoded (ADR-3.2): the directory the engine judges by
device and inode before it admits the request, and the `<git dir>` both proofs carry as sent."""
PROOF_HEADER = "X-Tessera-Proof"
PROOF_SCHEME = "Tessera"
"""The client authenticates its engine: the client's proof goes as `Authorization: Tessera <proof>` with its
nonce as `X-Tessera-Nonce`; the engine's proof comes back as `X-Tessera-Proof` on every answer to a request that proof
admitted."""
NONCE_BYTES = 16
KEY_BYTES = 32
_HEX_DIGITS = frozenset("0123456789abcdef")


_SPAN_GAPS = re.compile(r"[ \t\r\n]+")


def shown_span(span: str) -> str:
    """A name citation's span as every text rendering shows it (ADR-23.2.1): each run of spaces, tabs and line endings
    written as one space. The JSON answers keep the span exactly as written; the name grammar admits no `"` or `\\`,
    so nothing is escaped."""
    return _SPAN_GAPS.sub(" ", span)


def is_hex(value: Any, length: int) -> bool:
    """Whether `value` is a string of exactly `length` lowercase hexadecimal characters: a nonce (32), a key or a proof
    (64)."""
    return isinstance(value, str) and len(value) == length and set(value) <= _HEX_DIGITS


def git_dir_header(git_dir: str) -> str:
    """`X-Tessera-Git-Dir`'s value for `git_dir`: its bytes, on POSIX as the file system holds them, on Windows
    its UTF-8, percent-encoded (RFC 3986), every byte but an unreserved character and `/`, so the value is ASCII."""
    raw = git_dir.encode("utf-8") if os.name == "nt" else os.fsencode(git_dir)
    return quote(raw, safe="/")


def clone_value(clone: str) -> str:
    """`X-Tessera-Clone`'s value for `clone`, a path written with `/` between its parts."""
    return quote(clone.encode("utf-8", "surrogateescape"), safe="/")


def named_clone(value: str) -> str:
    """The clone's path an `X-Tessera-Clone` value names."""
    return unquote_to_bytes(value).decode("utf-8", "surrogateescape")


def named_git_dir(value: str) -> str | bytes:
    """The directory an `X-Tessera-Git-Dir` value names, decoded whatever the client's encoder chose: bytes on POSIX,
    as `os.stat` takes them; on Windows the UTF-8 they spell."""
    raw = unquote_to_bytes(value)
    return raw.decode("utf-8", "surrogateescape") if os.name == "nt" else raw


def client_proof(key: str, nonce: str, clone_id: str, git_dir: str, method: str, path: str) -> str:
    """The client's proof of the key (ADR-3.2): the HMAC-SHA256, under the key's 32 bytes, of `tessera client`
    LF `<nonce>` LF `<clone id>` LF `<git dir>` LF `<method>` LF `<path>` as UTF-8, `clone_id` the client's clone id,
    `git_dir` the `X-Tessera-Git-Dir` value as sent, `path` the request target as sent; 64 lowercase hexadecimal
    characters."""
    message = f"tessera client\n{nonce}\n{clone_id}\n{git_dir}\n{method}\n{path}".encode("utf-8", "surrogateescape")
    return hmac.new(bytes.fromhex(key), message, hashlib.sha256).hexdigest()


def engine_proof(key: str, nonce: str, clone_id: str, git_dir: str) -> str:
    """The engine's proof of the key (ADR-3.2): the HMAC-SHA256 under the key of `tessera engine` LF `<nonce>`
    LF `<clone id>` LF `<git dir>`, `clone_id` the engine's own, recorded at its start, and `git_dir` the request's
    `X-Tessera-Git-Dir` value as sent."""
    message = f"tessera engine\n{nonce}\n{clone_id}\n{git_dir}".encode("utf-8", "surrogateescape")
    return hmac.new(bytes.fromhex(key), message, hashlib.sha256).hexdigest()


def same_proof(found: str | None, expected: str) -> bool:
    """Whether a proof received equals the one computed, compared in constant time; a missing one never does."""
    return found is not None and hmac.compare_digest(found.encode("utf-8", "surrogateescape"), expected.encode("ascii"))


READ = "read"
PLAN = "plan"
EFFECT = "effect"
"""The three classes of an endpoint: a read whatever its body; a plan row, a read when its body carries
`"plan": true` and no `"staged_if_policy": true`, a side effect otherwise; a side effect whatever its body."""


@dataclass(frozen=True)
class Endpoint:
    """One row of the endpoint table: a method, a path, its class, and the doors that may call it."""

    method: str
    path: str
    cls: str
    doors: frozenset[str] = frozenset()


def _table(rows: tuple[Endpoint, ...]) -> tuple[Endpoint, ...]:
    """The endpoint table as declared, refused when it is built if a method and path is declared twice, a class is not
    one of the three, or a door names a row that is not a read: a door's gate reads the method and path, never the
    body, so only a read whatever its body may be a door's."""
    seen: set[tuple[str, str]] = set()
    for row in rows:
        if (row.method, row.path) in seen:
            raise ValueError(f"the endpoint table declares {row.method} {row.path} twice")
        seen.add((row.method, row.path))
        if row.cls not in (READ, PLAN, EFFECT):
            raise ValueError(f"the endpoint table declares {row.method} {row.path} of class {row.cls!r}, not one of "
                             f"{READ}, {PLAN} or {EFFECT}")
        if row.doors and row.cls != READ:
            raise ValueError(f"the endpoint table opens {row.method} {row.path}, a {row.cls} row, to the door "
                             f"{', '.join(sorted(row.doors))}; a door calls read rows alone")
    return rows


_MCP = frozenset({MCP_DOOR})
_HINT = frozenset({HINT_DOOR})
FIND_KINDS = ("entry", "heading", "item")
"""The kinds of part `tessr find --kind` takes (ADR-36.2.2): the Entry's own, a heading's and a list item's."""
FIND_ORDERS = ("rank", "address")
"""The orders `tessr find --order` takes (ADR-36.2.7)."""
FIND_LEDGER_NAMES = ("state", "superseded-by")
"""The two names a predicate of `tessr find` reads from the Ledger, in every Registry (ADR-36.2.3)."""

ENDPOINTS = _table((
    Endpoint("GET", "/v1/status", READ, _MCP),
    Endpoint("GET", "/v1/kinds", READ, _MCP),
    Endpoint("POST", "/v1/list", READ, _MCP),
    Endpoint("POST", "/v1/find", READ, _MCP),
    Endpoint("POST", "/v1/registry", READ),
    Endpoint("POST", "/v1/validate", READ, _MCP),
    Endpoint("POST", "/v1/resolve", READ, _MCP),
    Endpoint("POST", "/v1/cites", READ, _MCP),
    Endpoint("POST", "/v1/citers", READ, _MCP),
    Endpoint("POST", "/v1/brief", READ, _MCP),
    Endpoint("POST", "/v1/check", READ, _MCP),
    Endpoint("POST", "/v1/rewritten", READ),
    Endpoint("POST", "/v1/graph", READ),
    Endpoint("POST", "/v1/hint", READ, _MCP | _HINT),
    Endpoint("POST", "/v1/session", READ, _HINT),
    Endpoint("POST", "/v1/locate", READ),
    Endpoint("POST", "/v1/complete", READ),
    Endpoint("POST", "/v1/citations", READ),
    Endpoint("POST", "/v1/text-links", READ),
    Endpoint("POST", "/v1/rename", READ),
    Endpoint("GET", "/v1/door", READ, _MCP),
    Endpoint("POST", "/v1/door/admit", READ, _MCP),
    Endpoint("GET", "/v1/engine", READ),
    Endpoint("POST", "/v1/kb/import", READ, _MCP),
    Endpoint("POST", "/v1/adopt", PLAN),
    Endpoint("POST", "/v1/migrate", PLAN),
    Endpoint("POST", "/v1/move", PLAN),
    Endpoint("POST", "/v1/renumber", PLAN),
    Endpoint("POST", "/v1/readdress", PLAN),
    Endpoint("POST", "/v1/confirm", PLAN),
    Endpoint("POST", "/v1/fix", PLAN),
    Endpoint("POST", "/v1/reset", PLAN),
    Endpoint("POST", "/v1/restore", PLAN),
    Endpoint("POST", "/v1/clear", PLAN),
    Endpoint("POST", "/v1/detect", PLAN),
    Endpoint("POST", "/v1/declare", PLAN),
    Endpoint("POST", "/v1/horizon", PLAN),
    Endpoint("POST", "/v1/mint", PLAN),
    Endpoint("POST", "/v1/retire", PLAN),
    Endpoint("POST", "/v1/fetch", PLAN),
    Endpoint("POST", "/v1/sync", EFFECT),
    Endpoint("POST", "/v1/init", EFFECT),
    Endpoint("POST", "/v1/converge", EFFECT),
    Endpoint("POST", "/v1/relink", EFFECT),
    Endpoint("POST", "/v1/identity", EFFECT),
    Endpoint("POST", "/v1/index", EFFECT),
    Endpoint("POST", "/v1/hooks", EFFECT),
    Endpoint("POST", "/v1/draft", EFFECT),
    Endpoint("POST", "/v1/draft/stop", EFFECT),
    Endpoint("POST", "/v1/door", EFFECT),
    Endpoint("POST", "/v1/shutdown", EFFECT),
))
"""Every endpoint the engine serves, once, in a fixed order that every list read from it keeps."""
OF_NO_ENVIRONMENT = frozenset({("POST", "/v1/shutdown"), ("GET", "/v1/engine"), ("GET", "/v1/door"),
                               ("POST", "/v1/door")})
"""The requests of a clone's engine that run no git, and so bring no `environment` (UGD-21.4.3)."""
_ROWS = {(row.method, row.path): row for row in ENDPOINTS}
KEPT_STATE_READS = frozenset({("POST", "/v1/find"), ("POST", "/v1/brief"), ("POST", "/v1/hint")})
"""The three reads that the kept state is for (ADR-15.2). Over the working tree, each is a question."""
LEDGER_WRITES = frozenset({"/v1/mint", "/v1/adopt", "/v1/retire", "/v1/relink", "/v1/sync", "/v1/draft/stop", "/v1/init",
                           "/v1/converge", "/v1/reset", "/v1/restore"})
"""The paths of the side effects that write a Ledger. `tessr status` reads each Ledger as last fetched, so what one of
these wrote on the remote may show there only after a fetch. `/v1/clear` is none: it keeps every Ledger."""
NATIVE_PARTS = ("command", "search", "hint")
"""The routines a native part may do (ADR-3.2.1), in the order the engine's status names them."""


def row_of(method: str, path: str) -> Endpoint | None:
    """The row of `method` `path`, None when the table declares none."""
    return _ROWS.get((method, path))


def door_rows(door: str) -> tuple[Endpoint, ...]:
    """The rows a door may call, in the table's order."""
    return tuple(row for row in ENDPOINTS if door in row.doors)


def is_read(method: str, path: str, body: dict[str, Any] | None) -> bool:
    """Whether a request is a read, read from the endpoint table: it decides what a client sends again after
    its answer is lost and how the engine runs the request. A read row is a read whatever its body; a plan row only when
    its body carries `"plan": true` and no `"staged_if_policy": true`, with which the engine runs the plan on its serial
    queue; an effect row, and a method and path the table does not declare, never. The engine refuses a body whose
    `plan` or `staged_if_policy` is not a boolean before it classes it, so only `true` counts here."""
    row = _ROWS.get((method, path))
    if row is None or row.cls == EFFECT:
        return False
    if row.cls == READ:
        return True
    return isinstance(body, dict) and body.get("plan") is True and body.get("staged_if_policy", False) is not True


REDIRECT_MARK = " (a redirect to {})"
"""What follows a file of a duplicate that is a redirect to another file of it, that file's path from the repository
root (ADR-26.2.21): on the `duplicate:` line of a coverage, and on its numbered line under the question `init` and
`setup declare` ask."""


def marked(path: str, redirects: dict[str, str]) -> str:
    """`path`, followed by its redirect mark when `redirects` (each marked file to the file it links) holds it."""
    return path + (REDIRECT_MARK.format(redirects[path]) if path in redirects else "")


VALIDATION_NEXT = "once its owner has reviewed the draft: tessr draft stop --digest {}"
"""The last line of the validation's plan, its digest formatted in (ADR-34.2.9): the one `next:` that names the
validation, which its owner reads; an agent's instructions name it as the `next:` it never follows (ADR-34.2.11.6)."""
DRAFT_PLAN_NEXT = ("when the work is done, review the draft's plan (an agent shows it to its human): tessr draft stop "
                   "--plan; nothing is granted until the draft is validated")
"""The `next:` of the commit hook's notice on a tree that drafts every act (ADR-34.2.11.6): the plan, which writes
nothing, for the human to review."""
AGENTS_NEXT = "tessr setup agents"
"""The command `tessr init` names last when the files it writes are absent or differ from this build's (ADR-26.2.3), and
`notice[agents]` and `tessr registry move` name when a file it wrote names another configuration, and the landing line of
`setup declare` and `setup detect` starts with it (ADR-26.2.21)."""
HOOK_CHECKS = {"pre-commit": "commits are", "pre-merge-commit": "merges are", "post-merge": "merge commits are",
               "post-rewrite": "rebases are"}
"""What each hook Tessera writes checks, as the notice at one it did not write says it (ADR-26.2.18), in the order
`tessr setup hooks` reads, writes and prints them."""


POST_REWRITE = "post-rewrite"
"""The hook git runs once a rebase or an amend is made (ADR-26.2.18), the one it gives a word: `rebase` or `amend`."""


def hook_command(hook: str) -> str:
    """The command that is the whole behaviour of the hook `hook` (ADR-26.2.18), less the word git gives it: git tells a
    hook nothing about which hook it is, so each names itself by its command."""
    return f"tessr system {hook}"


def hook_run(hook: str) -> str:
    """The command as the hook runs it, `$1` after it where git gives the hook a word."""
    return hook_command(hook) + (" $1" if hook == POST_REWRITE else "")


def hook_exec(hook: str) -> str:
    """The last line of the hook Tessera writes at `hook`: its command in the place of the shell, git's word quoted."""
    return f"exec {hook_command(hook)}" + (' "$1"' if hook == POST_REWRITE else "")


MADE_FIRST = ("post-merge", POST_REWRITE)
"""The hooks git runs once the work is made, whose exit it ignores (ADR-26.2.18)."""


def hook_stop_line(hook: str) -> str:
    """The line that runs `hook`'s command and leaves with its code when it refuses."""
    return f"{hook_run(hook)} || exit $?"


def hook_line(hook: str) -> str:
    """The line that runs `hook`'s command in a hook Tessera did not write (ADR-26.2.18). In one of `MADE_FIRST` it lets
    the rest of that hook run, and leaves it the list git gives on the standard input."""
    if hook not in MADE_FIRST:
        return hook_stop_line(hook)
    return hook_run(hook) + (" </dev/null" if hook == POST_REWRITE else "") + " || true"


def hook_gate_lines(hook: str) -> tuple[str, ...]:
    """The lines known to run `hook`'s command with its verdict (ADR-26.2.18), compared word by word, `"$1"` read as
    `$1`: `exec`, which replaces the shell and which the hooks Tessera writes hold (`hook_exec`);
    `hook_stop_line`; and `hook_line`."""
    return f"exec {hook_run(hook)}", hook_stop_line(hook), hook_line(hook)


def hook_gate_next(hook: str) -> str:
    """The `next:` of the notice at a `hook` Tessera did not write and does not recognise as running its command
    (ADR-26.2.18): the line that runs it, in that hook or in the hook manager's configuration."""
    return (f"make this line the first command of that hook, or add it to the configuration of the tool that runs it: "
            f'"{hook_line(hook)}"')


def hook_lost_next(hook: str) -> str:
    """The `next:` of the notice at a line of `hook` that runs a hook's command in another form, whose verdict may not
    reach the hook's exit (ADR-26.2.18, ADR-26.2.24.7): a line to write is a value, between double quotes, and no
    command; run as one, it would end the reader's shell when the check refuses."""
    return f'make it the first command of that hook, after its #! line: "{hook_line(hook)}"'


def hook_stops_next(hook: str) -> str:
    """The `next:` of the notice at a line that ends `hook` at a finding, with commands below it (ADR-26.2.18)."""
    return f'write that line: "{hook_line(hook)}"'


INSTALL_LINE = "uv tool install tessr"
"""The command that installs `tessr`, as the first hour's chapter of the guide gives it: the `next:` of a
hook that finds no `tessr` (`hook_guard`), checked against that chapter's block (ADR-26.2.18)."""
INSTALL_LINES_WRITTEN = ("uv tool install git+https://github.com/CodeRoasted/tessera",)
"""Every install line an earlier build wrote into a hook's guard (ADR-26.2.18): a hook holds its guard as bytes, so
`setup clear` and the check of a hook Tessera did not write recognise the guard of each (`hook_guards`)."""


def hook_guards(hook: str) -> tuple[str, ...]:
    """Every guard a build wrote at `hook`: the current one (`INSTALL_LINE`), then each of `INSTALL_LINES_WRITTEN`."""
    return tuple(hook_guard(hook, line) for line in (INSTALL_LINE, *INSTALL_LINES_WRITTEN))


def hook_guard(hook: str, line: str) -> str:
    """The line a hook Tessera writes at `hook` runs before its gate line (ADR-26.2.18, AC-463): where the PATH git
    gives the hook holds no `tessr`, the commit, or for `pre-merge-commit` the merge, is refused with
    `E-HOOK-TESSR` and the install as its `next:`, printed by `printf '%s\\n'`, which prints each line as written, each
    quoted for the shell (`shlex.quote`); with `tessr` on the PATH it does nothing. The `post-merge` hook runs once the
    merge commit exists, and the `post-rewrite` hook once the rebase or the amend is made, so neither can refuse, and its
    line says what is not checked. `line` is the
    install it names: `INSTALL_LINE` for the hook this build writes, one of `INSTALL_LINES_WRITTEN` for one an earlier
    build wrote."""
    said = {"pre-commit": "the commit is not checked and is refused",
            "pre-merge-commit": "the merge is not checked and is refused",
            "post-merge": "the merge it made is not checked",
            POST_REWRITE: "what a rebase or an amend moved is not checked"}[hook]
    refusal = (f"tessr: error[E-HOOK-TESSR]: {hook}: this hook runs tessr, which is not on the PATH git gave it, so "
               f"{said}; expected tessr on PATH, or no Tessera hook in this clone, found the hook and no tessr.")
    lines = " ".join(shlex.quote(printed) for printed in (refusal, f"  next: {line}"))
    return f"command -v tessr >/dev/null 2>&1 || {{ printf '%s\\n' {lines} >&2; exit 1; }}"


HOOK_CRLF_NEXT = "convert that hook's line endings to LF, then: tessr setup hooks"
"""The `next:` of the hook notice at a hook holding a carriage return, which git cannot run as written (ADR-26.2.18)."""
LEDGER_PREFIX = "refs/tessera/alloc/"
"""Where a repository keeps its Ledgers, one ref for each Registry."""
FETCHED_PREFIX = "refs/tessera/fetched/"
FETCHED_RESET_PREFIX = "refs/tessera/fetched-reset/"
FETCHED_FLOOR_PREFIX = "refs/tessera/fetched-floor/"
FETCHED_CLEARED_PREFIX = "refs/tessera/fetched-cleared/"
VIEW_PREFIXES = (FETCHED_PREFIX, FETCHED_RESET_PREFIX, FETCHED_FLOOR_PREFIX, FETCHED_CLEARED_PREFIX)
"""Where a clone holds its view of a remote (ADR-2.2): the ledgers, the reset refs, the floors and the clear's witness,
each under `<prefix><remote>`; a `fetch` value whose destination starts with one is a line of Tessera's
(`registries.fetchlines`)."""


FETCHED_IDENTITY_PREFIX = "refs/tessera/fetched-identity/"
"""Where a clone holds its view of a remote's fingerprint (ADR-30.2.1), `<prefix><remote>`: no part of the Ledger view,
so no line of git's fetch configuration brings it; `tessr system fetch` and `tessr system identity` do."""


def refspec_destination(value: str) -> str:
    """The destination of a refspec: what follows its first `:`, empty for one with none."""
    _, colon, after = value.removeprefix("+").partition(":")
    return after if colon else ""


def names_view_of(value: str, remote: str) -> bool:
    """Whether the destination of the refspec `value` is in `remote`'s own view (`VIEW_PREFIXES`)."""
    to = refspec_destination(value)
    if to.startswith(FETCHED_CLEARED_PREFIX):
        return to in (f"{FETCHED_CLEARED_PREFIX}{remote}", f"{FETCHED_CLEARED_PREFIX}{remote}*")
    return any(to.startswith(f"{prefix}{remote}/") for prefix in VIEW_PREFIXES[:3])


def fetch_lines_text(answer: dict[str, Any], plan_only: bool, every: bool) -> list[str]:
    """The lines a command prints of its repair of the lines of Tessera's in git's fetch configuration (ADR-2.2), from
    its JSON (`fetchlines.Repair.to_json`): for each remote a line of another remote's view was taken from, in the order
    git lists them, `removed remote.<name>.fetch: <n> lines that fetched into another remote's ledger view`; then, for
    the remote it writes, `wrote remote.<R>.fetch: <n> lines, so git fetch and git pull bring the ledgers`. A line of
    the remote's own view that was edited is replaced, and the `wrote` line counts it. `would remove` and `would write`
    under a plan. With `every` (`tessr setup hooks`), the remote's line is also printed when nothing is written:
    `unchanged remote.<R>.fetch`, or, when the key holds no value, the `kept` line."""
    remote = answer["remote"]
    counts: dict[str, int] = {}
    for line in answer["removed"]:
        if line["remote"] != remote or not names_view_of(line["value"], remote):
            counts[line["remote"]] = counts.get(line["remote"], 0) + 1
    out = [f"{'would remove' if plan_only else 'removed'} remote.{name}.fetch: {quantity(count, 'line', 'lines')} "
           "that fetched into another remote's ledger view" for name, count in counts.items()]
    name = f"remote.{remote}.fetch"
    written = len(answer["wrote"])
    if written:
        out.append(f"{'would write' if plan_only else 'wrote'} {name}: {quantity(written, 'line', 'lines')}, so git "
                   "fetch and git pull bring the ledgers")
    elif every and answer["kept"]:
        out.append(f"kept {name}: it holds no value, and a first one would stop git fetch from fetching {remote}'s "
                   "branches")
    elif every:
        out.append(f"unchanged {name}")
    return out


def level_next(behind: dict[str, str], local_mode: bool) -> str:
    """The `next:` that ends the reading of a Ledger at its mark (ADR-2.2), `behind` its item of the answer's
    `"behind"`: the fetch, or in Local mode, which fetches nothing, the update of its ref that puts the mark back."""
    return f"git update-ref {LEDGER_PREFIX}{behind['registry']} {behind['mark']} {behind['view']}" if local_mode else FETCH_NEXT


DECLARATION_VERBS = ("declares", "redeclares", "edits", "removes")
"""The words of a declaration, which `--json` lists together, the empty ones included (AC-141)."""
CONFIGURATION_VERBS = (*DECLARATION_VERBS, "relocates", "reforms", "changes")
"""The words of the stamp on what a judged tree's configuration changes, in its order (UGD-7.1.12)."""
IGNORE_LIST_KEY, DIRECTIVE_KEY = "ignore", "tessr:ignore"
"""The keys of `configuration.loosens` that are no configuration key: their part names its file in its own words."""


def loosened_part(part: dict[str, Any]) -> str:
    """One part of `configuration.loosens` as `notice[config]` prints it (UGD-7.1.11)."""
    said = part["key"] + ("" if part["change"].startswith(":") else " ") + part["change"]
    return said if part["files"] is None or part["key"] in (IGNORE_LIST_KEY, DIRECTIVE_KEY) \
        else f"{said} ({quantity(len(part['files']), 'file', 'files')})"


def names_left_out(payload: dict[str, Any]) -> dict[str, Any] | None:
    """What an answer says of the names that the Ledger does not hold (ADR-23.2.6), None where it says nothing. The
    `unregistered` of `check` is a list, of files with no number (ADR-8.2)."""
    left = payload.get("unregistered")
    return left if isinstance(left, dict) else None


def count_next(landed: bool, fetchable: bool) -> str:
    """The `next:` beside a name's number that only counts the rows (ADR-23.2.6): `landed`, whether the default branch
    declares the Global registry; `fetchable`, whether a fetch could bring its Ledger."""
    return (f"if the declaration has landed: {FETCH_NEXT}; if not, land it" if not landed else
            FETCH_NEXT if fetchable else "tessr explain E-ALLOC-ABSENT")


FETCH_NEXT = "tessr system fetch"
"""The refresh every `next:` names (ADR-26.2.24.3, RUL-167.8): `tessr system fetch`, which fetches and never grants,
never a bare `tessr sync`, which would grant a draft as a side effect of following unrelated advice, nor `tessr sync
--plan`, which reads the remote and moves no ref; the engine writes it into findings and the client into the sync
notice."""
SCOPE_TOO_LONG = "the fetch takes longer than a check waits"
"""The failure of a lazy fetch of a foreign scope stopped at its total bound (ADR-33.2.3), recorded as any failure is,
so its back-off applies; `check` says it with its own notice, the fetch to run."""


def init_ask_next(preset: str | None) -> str:
    """The `next:` of `E-INIT-ASK` (ADR-26.2.23, ADR-26.2.24.2): the named choice of the two routes with no terminal,
    every default taken when the repository's owner chose them, or the proposal written and answered in the file, each
    command repeating `--preset <name>` when it was given, so a script or an agent with no terminal reads its way
    through. A choice holds two clauses (ADR-26.2.24.7): the terminal, which a reader at one needs no line to find, is
    the one left out."""
    command = "tessr init" + (f" --preset {preset}" if preset is not None else "")
    return (f"to take every default, when the repository's owner chose them: {command} --defaults; to answer in "
            f"writing, print the proposal for the repository's owner and save the answers as .tessera/registries.toml: "
            f"{command} --plan")


def init_ask_refusal(preset: str | None, ended_at: str | None = None) -> TesseraError:
    """`E-INIT-ASK` (ADR-26.2.23, RUL-165.1, ADR-26.2.24.2): no draft and nobody to ask its decisions, refused by the
    engine; or, `ended_at` naming the question it was asked, the input of a terminal ended before the last answer,
    refused by the client. Nothing is written."""
    if ended_at is not None:
        return fail("E-INIT-ASK", REGISTRIES_FILE, "the input ended before every question was answered, and nothing "
                    "was written", f"an answer to {ended_at}", "the end of input", init_ask_next(preset))
    return fail("E-INIT-ASK", REGISTRIES_FILE, "the draft holds decisions its owner makes, and no terminal "
                "is here to ask them", "a terminal, or the answers written", "neither", init_ask_next(preset))


YES, NO = ("y", "yes"), ("n", "no")
"""The words a yes-or-no question takes, in any case (ADR-26.2.23): `init`'s and `setup agents`' (ADR-26.2.24.4)."""


def yes_no(value: str) -> str | None:
    """Why `value` answers no yes-or-no question (ADR-26.2.23): none of `y`, `yes`, `n`, `no`, in any case."""
    return None if value.lower() in YES + NO else f"{value} is none of y, n"


def answered_yes(value: str) -> bool:
    return value.lower() in YES


AGENTS_COMMAND = "tessr setup agents"


def agents_ask_refusal(at: str, ended: bool = False) -> TesseraError:
    """`E-AGENTS-ASK` (ADR-26.2.24.4) at `at`, the first file asked with no answer: `setup agents` would edit a file the
    project holds, and nobody answered for it, with no terminal, or, `ended`, an input that ended at its question. Its
    `next` names the terminal, then the plan, which lists every file to answer with `--edit` or `--leave`: a command
    stands alone or after its clause's last `: ` (ADR-26.2.24.7's rule 2)."""
    route = (f"to answer at a terminal: {AGENTS_COMMAND}; to answer in writing, read what it would add, then answer "
             f"each file with --edit or --leave: {AGENTS_COMMAND} --plan")
    if ended:
        return fail("E-AGENTS-ASK", at, "the input ended before every file was answered, and nothing was written",
                    f"an answer for {at}", "the end of input", route)
    return fail("E-AGENTS-ASK", at, "setup agents would add Tessera's block to a file this project holds, and no terminal "
                "is here to ask", "a terminal, or an answer for each such file", "neither", route)


DRAFTED_PLAN = "drafted: written to .tessera/moves, granted at tessr draft stop"
"""The line an act's plan prints on a tree that drafts every act (ADR-34.2.9), before its one `next:`: the act it
plans is drafted, never granted now, and the number it shows is the one the validation would grant today."""
DRAFTED_MINT_PLAN = "drafted: written under a provisional id, granted at tessr draft stop"
"""`DRAFTED_PLAN` for a mint, which writes its Entry under a Provisional id and no line of `.tessera/moves`."""
ABOVE_VIEW_PLAN_AFTER = "still above after the fetch, tessr adopt claims it"
"""What the text of an adoption plan holding an assignment above the ledger view says, on the line before its
`next:`, the fetch alone: a number still above after the fetch is claimed by `tessr adopt`."""


NAME_NOTICE = "{path} starts with a number but {template} does not name it{held}; if it is a record"
"""The name notice's head after `notice[name]: ` (ADR-5.2): a file of a `"named"` storage whose name starts with a
number its template does not name, printed by `check`, the commit hook and `tessr status`, never a finding; `held` is
empty where the number is free, else `name_holder`'s words."""


def name_holder(holder: dict[str, str | None] | None) -> str:
    """The words the name notice adds when the number a name states is held (ADR-5.2): `, and <id> is <path>, so
    adopting it takes another number`, the holder's state in place of a path it does not have; empty for None."""
    if holder is None:
        return ""
    return f", and {holder['id']} is {holder['path'] or holder['state']}, so adopting it takes another number"


def above_view(counter: int) -> str:
    """The words for a number above the counter of this clone's ledger view: the view notice of `tessr
    status` and the annotation of `adopt --plan`, which the client prints, and the `found` of `check`, which the
    engine writes, say it in these words (AC-219)."""
    return f"above this clone's ledger view at counter {counter}; it may have been granted"


def moved_file(entry_id: str, recorded: str, retired: bool) -> str:
    """The words for a candidate git proves to be an exact move of the file of an entry that does not follow it (ADR-5.2): the `found` of
    `check`'s finding (AC-29) and the reason the hook withholds it (AC-30) say it in these words."""
    return f"the file of {entry_id}, {'retired, ' if retired else ''}moved from {recorded}"


def unread_line(lead: str, folder: str, template: str, held: list[tuple[str, int]]) -> str:
    """The one line on the files `held` of `folder`, each with the number that its name holds and that `template` does not
    read (ADR-5.2): `lead`, their count, and the first three of them."""
    one = len(held) == 1
    shown = ", ".join(f"{path} holds {number}" for path, number in held[:3])
    return (f"{lead} {len(held)} {'file' if one else 'files'} of {folder} whose {'name holds' if one else 'names hold'} a "
            f"number that {template} does not read: {shown}{', …' if len(held) > 3 else ''}")


def withheld_reason(item: dict[str, Any]) -> str:
    """Why an adoption withheld a candidate (AC-30, ADR-5.2), from its `withheld` item: the pending entry its name or
    first line states (`"pending": [<id>]`), the entry whose place it takes, the pending entry whose earlier file it is, the unbound entries its
    registry holds, the entry whose file it is, moved, or can be while that entry's own file holds another text, the
    `storage` table the commit changes, or the history the clone lacks to tell. The files whose names hold a number that no
    declaration reads are said on one line for a folder (`unread_line`).
    Every reason is written in the one form, `withheld<TAB><path><TAB>(<reason>)` (ADR-26.2.24.11)."""
    if "storage" in item:
        return f"the commit changes {item['storage']}; adopt it once the change lands"
    if "pending" in item and isinstance(item["pending"], list):
        return f"the file states {', '.join(item['pending'])}, pending"
    if "pending" in item:
        return f"the earlier file of {item['pending']}, pending"
    if "place" in item:
        return f"another document at the place of {item['place']}"
    if "behind" in item:
        return f"{item['behind']} changed it since this branch forked"
    if "text" in item:
        return f"it may be {item['text']}, whose file {item['file']} holds another text"
    if "unbound" in item:
        return f"{item['registry']} holds unbound {', '.join(item['unbound'])}"
    if "retired" in item or "moved" in item:
        return moved_file(item.get("retired") or item["moved"], item["from"], "retired" in item)
    why = "this clone is shallow" if item["unproven"] == "shallow" else "this repository holds info/grafts"
    return f"git cannot prove which entry it is: {why}"


PACKAGE = Path(__file__).resolve().parents[1]
"""The directory of the imported `tessr` package, whose files make its build."""


@dataclass(frozen=True)
class Build:
    """A build of the package (ADR-3.2): the version its package states, and its digest (`package_digest`); the
    version None, and `digest` saying why, for a package that is gone (`disk_build`)."""
    version: str | None
    digest: str

    def named(self) -> str:
        """The build as a person reads it, `tessr <version>, build <digest>`, or why the package is gone."""
        return self.digest if self.version is None else f"tessr {self.version}, build {self.digest}"


PACKAGE_GONE = "none, the package gone"


@lru_cache(maxsize=1)
def own_build() -> Build:
    """The build of this process (amended): its package's version and digest, read together once, at the first call
    (`build_digest`)."""
    version = stated_version()
    return Build(version, _digest_of(version))


def build_digest() -> str:
    """The build of this process (amended): its package's digest (`package_digest`), computed once, at the
    first call. A client and an engine of different builds never serve each other. A door that lives beyond one
    request calls it when it starts (a stale client), so that its build names the code it imported."""
    return own_build().digest


def disk_build() -> Build | None:
    """The build of the package on disk now, by the build digest's own definition (ADR-3.3.15), as a stale client and
    an outdated engine read it: a package that states no version, or whose directory or a file of it is absent, as
    midway through a reinstall that removed the old files and has not written the new ones, is gone, its digest
    `none, the package gone: <why>`; a read that fails otherwise (no descriptor left, an I/O error) proves nothing,
    None."""
    try:
        version = stated_version()
        return Build(version, _digest_of(version))
    except Uninstalled as gone:
        return Build(None, f"{PACKAGE_GONE}: {gone}")
    except OSError as unread:
        if unread.errno in (errno.ENOENT, errno.ENOTDIR):
            return Build(None, f"{PACKAGE_GONE}: {unread}")
        return None


def package_files(root: str) -> list[tuple[bytes, str]]:
    """Every regular file below the directory `root`, outside `__pycache__/` and not a symbolic link, a directory that
    is a symbolic link entered by no path: its path relative to `root` as UTF-8 bytes, components joined by `/`, and
    its path to read, sorted by those bytes (ADR-3.2, the walk)."""
    found = []
    pending = [(root, b"")]
    while pending:
        directory, prefix = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                if entry.name == "__pycache__":
                    continue
                relative = prefix + entry.name.encode("utf-8", "surrogateescape")
                if entry.is_dir(follow_symlinks=False):
                    pending.append((entry.path, relative + b"/"))
                elif entry.is_file(follow_symlinks=False):
                    found.append((relative, entry.path))
    found.sort()
    return found


def package_digest() -> str:
    """The digest of the `tessr` package on disk now: the SHA-256 of `<version> NUL`, the version its metadata states
    now (ADR-3.2, which lives outside the package directory, so a version bumped alone is a new build), then of
    `<relative path> NUL <byte length> NUL <bytes>` for every regular file of the package directory, every domain
    included (ADR-19), outside `__pycache__/` and not a symbolic link, sorted by relative POSIX path as UTF-8 bytes
    (`package_files`), each file read once. A copy with no version raises `Uninstalled`."""
    return _digest_of(stated_version())


def _digest_of(version: str) -> str:
    """`package_digest` of the package directory's files on disk now, the package stating `version`."""
    digest = hashlib.sha256(version.encode("utf-8") + b"\0")
    for relative, path in package_files(os.fspath(PACKAGE)):
        with open(path, "rb") as file:
            data = file.read()
        digest.update(relative + b"\0" + str(len(data)).encode("ascii") + b"\0")
        digest.update(data)
    return digest.hexdigest()


def package_witness() -> tuple[object, ...] | None:
    """What `package_digest` reads, as `os.stat` sees it, without reading a byte (ADR-3.3.15): every file the digest walks
    (`package_files`), by its relative path, with its size, modification and change times, device and file id; then
    what the version is read from (`version_witness`). A file written, renamed, added or removed makes another witness;
    one touched or rewritten with its own bytes does too, and only the digest tells it changed nothing. None when the
    package directory cannot be walked or a file it lists is gone before its stat."""
    try:
        files = tuple((relative, os.stat(path)) for relative, path in package_files(os.fspath(PACKAGE)))
    except OSError:
        return None
    return (tuple((relative, found.st_size, found.st_mtime_ns, found.st_ctime_ns, found.st_dev, found.st_ino)
                  for relative, found in files), version_witness())


def canonical_json(value: Any) -> bytes:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return json_escaped(text).encode("utf-8")


def ledger_digest(heads: dict[str, str | None]) -> str:
    """The digest of the Ledger heads an answer read (ADR-26.2.8): the first 12 hex digits of the SHA-256 of one line
    `<key>\\t<head>` per Ledger the configuration declares, in key order by UTF-8 bytes, an absent head empty. The
    engine computes it for `brief`, `resolve` and `status <registry>`, the CLI door for `check` from the heads its
    answer carries (ADR-26.2.20): one digest, whichever reads the heads."""
    lines = "".join(f"{key}\t{heads[key] or ''}\n" for key in sorted(heads, key=lambda key: key.encode("utf-8", "surrogateescape")))
    return hashlib.sha256(lines.encode("utf-8", "surrogateescape")).hexdigest()[:12]


def coordinate_text(coordinate: dict[str, Any]) -> str:
    """A coordinate stamp as its line writes it after `coordinate: `, and as a declaration's ledger commit
    records the working tree it previewed."""
    if coordinate["tree"] == "commit":
        return (f"commit {coordinate['commit']}{was_text(coordinate)}" if coordinate["commit"] is not None
                else "none (the default branch's configuration did not load)")
    text = (f"{coordinate['tree']} at {coordinate['head']}, "
            f"{quantity(coordinate['differ'], 'path differs', 'paths differ')}")
    return text + (f" (digest {coordinate['digest']})" if coordinate["digest"] else "") + was_text(coordinate)


def was_text(coordinate: dict[str, Any]) -> str:
    """What ends a stamp's tree part when the request named the old tips of a rewritten work (`--was`, ADR-8.2)."""
    return "".join(f", was {commit[:12]}" for commit in coordinate.get("was", ()))


def copy_kept(of: str, copy: str, declared: bool, standing: bool) -> str:
    """What the owner of the numbers of `copy`, a copy of the Ledger of `of` that this Ledger does not contain, does to keep
    them (ADR-1.2). `declared`, whether the Default branch declares `of`; `standing`, whether its Ledger stands."""
    floor = "" if standing else " --floor <a number above the last one given>"
    kept = (f"tessr ledger reset {operand(of)} --include {operand(copy)}{floor} --plan" if declared
            else f"declare {in_next(of, 'the registry named above')} again and land it")
    return f"if those numbers are this repository's: {kept}"


HORIZON_LIMIT = "an old id outside the repository now points at a different document"
"""The stated limit a notice of freed ids ends with (ADR-6.2)."""


def horizon_text(item: dict[str, Any]) -> str:
    """A `notice[horizon]` line after its `tessr: notice[horizon]: ` (ADR-6.2)."""
    at = item["start"][:12]
    numbers = item["numbers"]
    if item["prefix"] is None:
        return (f"{item['label']}: the horizon {at} frees the numbers {item['deleted']} deleted files stated "
                f"({numbers[0]} to {numbers[-1]}), for a registry declared there from now on")
    prefix = item["prefix"]
    span = f"{prefix}-{numbers[0]} to {prefix}-{numbers[-1]}"
    if item["kept_rows"]:
        return (f"{item['label']}: the horizon {at} frees {span}, the numbers at or below the floor ref of {prefix} at "
                f"{item['floor']} that no row holds, which adoption no longer refuses; its rows keep every grant; "
                f"{HORIZON_LIMIT}")
    behind = (f"the floor ref of {prefix} at {item['floor']}, and {item['deleted']} deleted files," if item["floor"] is not None
              else f"{item['deleted']} deleted files")
    return f"{item['label']}: the horizon {at} frees {span} ({behind} lie behind it); {HORIZON_LIMIT}"


INIT_COMMAND = "tessr init"
"""`init` as the debt record's `wrapped_next` names it, before `--plan --json` (ADR-26.2.25.2)."""


def wrapped_finding(finding: Diagnostic | dict[str, Any]) -> str:
    """A finding a stop wraps, as the stop's `found` and the debt line write it (ADR-26.2.25.2): `<code> at
    <location>: <message> (found <found>)`; from the finding or its wire form."""
    shown = finding.to_json() if isinstance(finding, Diagnostic) else finding
    return f"{shown['code']} at {shown['location']}: {shown['message']} (found {shown['found']})"


def debt_unjudged(stop: Diagnostic, command: str) -> dict[str, Any]:
    """The debt record of a run whose check cannot judge (ADR-26.2.25.2): `computed` false, the stop as data,
    `stop` and each finding it wraps, `wrapped`, in the wire form of a finding, in its order, and, when it wraps two
    or more, `wrapped_next`, `command` (the run's command as typed, without `--plan`) with `--plan --json`, which
    lists them all; `reason`, every wrapped finding in full (`debt_unjudged_text`)."""
    record: dict[str, Any] = {"computed": False, "units": [], "stop": stop.to_json(),
                              "wrapped": [finding.to_json() for finding in stop.wrapped]}
    if len(stop.wrapped) > 1:
        record["wrapped_next"] = f"{command} --plan --json"
    return {**record, "reason": debt_unjudged_text(record, whole=True)}


def debt_unjudged_text(debt: dict[str, Any], whole: bool = False) -> str:
    """The cause a debt record that was not computed names, rendered from its `stop`, `wrapped` and `wrapped_next`
    (ADR-26.2.25.2): `<code>: <message>; found <found>` for a stop that wraps no finding; else `<wrapped>, so <code>:
    <message>`, the wrapped findings joined by `; `, or, unless `whole` (the record's `reason`), when it wraps several,
    the first one and a count, `<first>, and <n> more, so <code>: <message>; read them all: <wrapped_next>`."""
    stop, wrapped = debt["stop"], debt["wrapped"]
    cause = f"{stop['code']}: {stop['message']}"
    if not wrapped:
        return f"{cause}; found {stop['found']}"
    if whole or len(wrapped) == 1:
        return f"{'; '.join(wrapped_finding(finding) for finding in wrapped)}, so {cause}"
    return (f"{wrapped_finding(wrapped[0])}, and {len(wrapped) - 1} more, so {cause}; read them all: "
            f"{debt['wrapped_next']}")


def debt_unjudged_line(debt: dict[str, Any]) -> str:
    """The text line of a debt record that was not computed (`debt_unjudged_text`)."""
    return f"debt: not computed: {debt_unjudged_text(debt)}"


DEBT_WRONG = ("E-CITE-IDENTITY", "E-CITE-RELEASED", "E-CITE-REMOVED", "E-CITE-DROPPED")
"""The wrong citations, which the debt lines name first whatever their count: each names a text that changed or went, and
among many dead links a count would hide them (ADR-26.2.25.3)."""
DEBT_FOLDERS = 3
"""The folders that the debt lines name, those that hold the most findings; the others are one count (ADR-26.2.25.3)."""
DEBT_UNREAD = 5
"""The most files not read whole that the debt lines name (ADR-26.2.25.3)."""


def debt_kept_lines(debt: dict[str, Any], plan: bool) -> list[str]:
    """What a run prints of the debt record `debt` that it computed (ADR-26.2.25.3): what is kept, the files to mend, and
    each file that debt does not cover; under `plan`, none of what to do next."""
    return [*_debt_counted(debt["units"], plan), *_debt_to_mend(debt["unread"], plan), *_debt_candidates(debt)]


def _debt_counted(units: list[dict[str, Any]], plan: bool) -> list[str]:
    if not units:
        return []
    codes: Counter[str] = Counter()
    for unit in units:
        codes.update(unit["codes"])
    others = sorted(codes.keys() - set(DEBT_WRONG), key=lambda code: (-codes[code], code))
    by_code = ", ".join(f"{code} {codes[code]}" for code in (*DEBT_WRONG, *others) if code in codes)
    ranked = sorted(units, key=lambda unit: (-unit["findings"], unit["unit"].encode("utf-8", "surrogateescape")))
    by_folder = [f"{'root files' if unit['unit'] == '.' else unit['unit']} {unit['findings']}"
                 for unit in ranked[:DEBT_FOLDERS]]
    rest = ranked[DEBT_FOLDERS:]
    if rest:
        by_folder.append(f"and {quantity(len(rest), 'more folder', 'more folders')} "
                         f"{sum(unit['findings'] for unit in rest)}")
    lines = [f"debt: {quantity(codes.total(), 'finding', 'findings')} in "
             f"{quantity(sum(unit['files'] for unit in units), 'file', 'files')}, {'would be ' if plan else ''}kept as debt: "
             "counted, never blocking", f"  by code: {by_code}", f"  by folder: {', '.join(by_folder)}"]
    return lines if plan else [
        *lines, "  to pay it: tessr check --debt lists each finding with what to do",
        "  to leave a folder out, or to keep it as history (read, never judged): add a pattern to citations.exclude or "
        f"citations.history in {REGISTRIES_FILE}"]


def _debt_to_mend(unread: list[dict[str, str]], plan: bool) -> list[str]:
    if not unread:
        return []
    named = [f"{item['path']} ({item['code']})" for item in unread[:DEBT_UNREAD]]
    if len(unread) > DEBT_UNREAD:
        named.append(f"and {len(unread) - DEBT_UNREAD} more")
    line = (f"to mend: {quantity(len(unread), 'file', 'files')} that tessr check cannot read whole, and refuses: "
            f"{', '.join(named)}")
    return [line] if plan else [line, "  before you commit the configuration: mend each as tessr check says, commit it, then "
                                      "run tessr fix; the findings it then holds are debt"]


def _debt_candidates(debt: dict[str, Any]) -> list[str]:
    """The line of each file kept as debt that has no number in a Registry the run declares, since debt never covers that
    (ADR-26.2.24.7)."""
    return [f"{item['path']} has no number in {item['registry']}, and debt does not cover that; if it is a record of "
            f"{item['registry']}, once this has landed: {command('tessr adopt', [item['path']], '--plan')}; if it is not: {words}"
            for item, words in zip(debt.get("unregistered", ()), debt.get("exclusions", ()))]


def debt_growth_line(item: dict[str, Any]) -> str:
    """What `setup declare` prints per debt file the declaration grows, in the commit notice's form (ADR-8.2)."""
    return (f"adds {quantity(item['added'], 'finding', 'findings')} to the debt of {item['path']} "
            f"({item['before']} → {item['after']})")


def fix_path_refusal(worktree: Path, path: str) -> TesseraError | None:
    """`E-CLI-USAGE` of a `tessr fix` path operand (ADR-26.2.25.7), a repository path, `""` or `.` for the root, that
    names no file or folder of the working tree at `worktree`, lies outside it or under `.git`; None for one that
    names one. The door refuses it before an engine starts, the engine for any other caller."""
    from . import clonefiles  # this command's alone

    parts = [] if path in ("", ".") else path.split("/")
    full = worktree.joinpath(*parts)
    if ".." not in parts and parts[:1] != [".git"] and (clonefiles.is_file(full) or clonefiles.is_folder(full)):
        return None
    shown = path or "."
    return fail("E-CLI-USAGE", shown, f"{shown} names no file or folder of the working tree",
                "a file or a folder of the working tree", operand(shown),
                "name a file or a folder of the working tree: tessr fix <path>")
