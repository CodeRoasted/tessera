"""`tessr kb merge [<folder>] [--out <file>]` (ADR-38): the files of a knowledge folder merged, under its trust file, into
one file that keeps every part's members unchanged and signed, tells parts apart by scope, and binds each verified
foreign Citation by identity and commit, never by a guess. It reads files alone: no repository, no git, no network.

- **Parts.** Every `*.kb.zip` of the folder, in the order of their names' bytes, is read whole (`container.read_any`):
  one repository's file is one part, its signature beside it; a merged file is its parts, each with the signature it
  holds, its inner merge's `home` and scopes not inherited (ADR-38.2.1). Each part is verified by a key the trust file
  pins, or read unsigned when the trust file marks its file `trusted = true`, then held to `not_before`.
- **Scopes.** A part's scope is the one it was exported as, or the trust file's rename: `[files."<name>"] scope` for one
  repository's file, `[files."<name>".parts.<scope>] scope` for a part of a merged file, keyed by the scope it holds
  there. Two parts of one scope, two parts of one identity not both marked `same_repository = true`, a rename naming
  no part, a `home` naming no part's scope, and a scope an open foreign Citation writes that names another part than its
  target are refused `E-KB-MERGE` (ADR-38.2.2).
- **Bindings.** Each foreign Citation a part's export verified binds to the part whose fingerprint its stamp names for
  the Citation's scope, and gets one verdict of a closed set (`verdict`, ADR-38.2.3), the cited node's digest computed
  from the target's served lines by the one rule (`cited.cited_digest`).
- **The file.** `merge.json`, `README.md`, `bindings.jsonl`, then each part's five members and its signature under
  `parts/<scope>/`, the parts in the order of their scopes' bytes, every byte a function of the parts' members and
  signatures, the trust file's renames, keys and `home`, and the merger's version (ADR-38.2.1). On any refusal nothing
  is written.
- **Serving.** The engine's import runs this same merge, `served`, and writes no file: it leaves out what the merge
  refuses, a whole file or a part refused alone by its signature or `not_before`, merges the rest again, and serves
  what holds (ADR-38.2.4).
"""

from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .archive import canonical, lines, zipped
from .cited import cited_digest
from .container import (BINDINGS, DEFAULT_MAX_LOAD_BYTES, FORMAT, MEMBERS, MERGE, README, SIGNATURE, Held, Merged,
                        Piece, part_names, read_any, unread, utf8, writable)
from . import kbfolder as folders
from .kbfolder import TRUST_FILE
from .readme import row
from .records import proved
from .export import write
from .refusal import refused
from .trust import Trust, load, vouched
from .. import product_version
from ..foundation.errors import (TesseraError, command as suggested, file_in_next, in_next, json_escaped, key_in_next, operand,
                                 shown_answer, toml_in_next, visible)
from ..foundation.walk import TEXT, TRUST_BYTES, Folder, inside, read

OUT = "merged.kb.zip"
LINKED = "link"
VERIFIED, IDENTICAL, CHANGED, UNVERIFIED, ABSENT = (
    "verified", "verified-identical", "foreign-changed", "unverified", "absent")
VERDICTS = (VERIFIED, IDENTICAL, CHANGED, UNVERIFIED, ABSENT)
"""A foreign Citation's verdicts at a merge (ADR-38.2.3), in the record's order."""
NOT_COMPARABLE, NO_PART, AMBIGUOUS = "not-comparable", "no-part", "ambiguous"


@dataclass(frozen=True)
class Placed:
    """One part as the merge places it: where it was read (`where`, its file, and for a part of a merged file the
    scope it held there), its proved members, the scope it was exported as and the one it holds in the merged file,
    its publisher and the pinned key's fingerprint (None for a part read unsigned), and `same_repository`."""

    file: str
    where: str
    piece: Piece
    exported_as: str
    scope: str
    publisher: str
    key: str | None
    same_repository: bool

    @property
    def stamp(self) -> dict[str, Any]:
        return self.piece.manifest["stamp"]

    @property
    def fingerprint(self) -> str | None:
        return self.stamp["identity"]["fingerprint"]

    @property
    def repository(self) -> str | None:
        return self.stamp["identity"]["repository"]


@dataclass(frozen=True)
class Built:
    """A merged file's members in order, its parts and its bindings: what `tessr kb merge` writes, zipped (`zipped`),
    and what the engine's import serves, which zips nothing (ADR-38.2.5: its `sha256` names a file it read). One part
    of no scope, which no merged file holds, has no member."""

    members: dict[str, bytes]
    parts: list[Placed]
    bindings: list[dict[str, Any]]

    @property
    def identity(self) -> str:
        """The merge's content identity, or the file's own where its one part has no scope (ADR-38.2.2)."""
        if not self.members:
            return self.parts[0].piece.identity
        return hashlib.sha256(self.members[MERGE]).hexdigest()


class MergeRefused(TesseraError):
    """`E-KB-MERGE`, its location the files it names, and those files (`files`): what the engine's import leaves out
    before it merges the rest again (ADR-38.2.1)."""

    def __init__(self, files: list[str], message: str, expected: str, found: str, next: str):
        super().__init__(refused("E-KB-MERGE", ", ".join(files), message, expected, found, next).diagnostics[0])
        self.files = tuple(files)


def _merge_refused(files: list[str], message: str, expected: str, found: str, next: str) -> MergeRefused:
    return MergeRefused(files, message, expected, found, next)


@dataclass(frozen=True)
class Left:
    """What the engine's import left out (ADR-38.2.1, ADR-30.2.7): a file, or one part of a merged file by the scope it
    holds there (`part`), and the refusal that left it out."""

    file: str
    part: str | None
    error: TesseraError

    @property
    def code(self) -> str:
        return self.error.diagnostics[0].code

    def item(self) -> dict[str, str]:
        """Its item of `knowledge_base.refused`: the file, the part when one part of a merged file was left out, and
        the code."""
        return {"file": self.file, **({"part": self.part} if self.part is not None else {}), "code": self.code}


# -- the parts -----------------------------------------------------------------------------------------------------


def _pieces(trust: Trust, name: str, held: Held | Merged, signature: bytes | None) -> list[tuple[Piece, str | None,
                                                                                                   bool, str]]:
    """The parts of the file `name`: each proved piece with its rename, its `same_repository` and where it stands.
    A rename keyed to a part the file does not hold, and a single part's settings written on a merged file, are
    refused `E-KB-MERGE`."""
    rules = trust.files.get(name)
    if isinstance(held, Held):
        piece = Piece(None, held.manifest, held.manifest_bytes, held.members, held.identity, signature)
        if rules is not None and rules.parts:
            exported = held.manifest["stamp"]["scope"]
            raise _merge_refused([name], "the trust file renames parts of a file that holds one repository's part",
                                 f"[files.\"{name}\"] scope, to rename its part {exported}",
                                 "[files.\"" + name + "\".parts." + ", ".join(sorted(rules.parts)) + "]",
                                 f"rename its part with [files.{toml_in_next(name, 'its name')}] scope")
        return [(piece, rules.scope if rules else None, bool(rules and rules.same_repository), name)]
    held_scopes = [piece.scope for piece in held.parts]
    if rules is not None and (rules.scope is not None or rules.same_repository):
        raise _merge_refused([name], "the trust file sets one part's scope or same_repository on a merged file",
                             f"[files.\"{name}\".parts.<scope>], one of {', '.join(held_scopes)}",
                             f"[files.\"{name}\"] " + ("scope" if rules.scope is not None else "same_repository"),
                             f"set it under [files.{toml_in_next(name, 'its name')}.parts.<scope>] for the part it is meant for")
    unknown = sorted(set(rules.parts) - set(held_scopes)) if rules is not None else []
    if unknown:
        raise _merge_refused([name], "the trust file renames a part the merged file does not hold",
                             "a part among " + ", ".join(held_scopes), "parts." + ", parts.".join(unknown),
                             f"name a part {file_in_next(name)} holds, by the scope it holds there")
    out = []
    for piece in held.parts:
        rule = rules.parts.get(piece.scope) if rules is not None else None
        out.append((piece, rule.scope if rule else None, bool(rule and rule.same_repository),
                    f"{name}, part {piece.scope}"))
    return out


def placed(trust: Trust, inputs: list[tuple[str, bytes, bytes | None]], bound: int,
           left: list[Left] | None = None) -> list[Placed]:
    """Every part of `inputs`, each a file's name, its bytes and the signature beside it, read whole, verified, held to
    `not_before` and given its scope. With `left` None, refused, naming the file, at the first part that is not, as
    `tessr kb merge` refuses; else each file that cannot be read whole, and each part that is not verified or is
    older than `not_before`, is added to `left` and left out, as the engine's import leaves it out."""
    out: list[Placed] = []
    for name, data, signature in inputs:
        try:
            held = read_any(data, name, bound)
            for part in held.parts if isinstance(held, Merged) else [held]:
                proved(part, name)
            pieces = _pieces(trust, name, held, signature)
        except TesseraError as refusal:
            if left is None:
                raise
            left.append(Left(name, None, refusal))
            continue
        for piece, rename, same, where in pieces:
            try:
                team, key = vouched(trust, piece, name, isinstance(held, Merged), where)
            except TesseraError as refusal:
                if left is None:
                    raise
                left.append(Left(name, piece.scope, refusal))
                continue
            out.append(Placed(name, where, piece, piece.manifest["stamp"]["scope"],
                              rename or piece.manifest["stamp"]["scope"], team, key, same))
    return out


def _by_bytes(text: str) -> bytes:
    return text.encode("utf-8")


def rename_key(part: Placed) -> str:
    """The trust file's table that renames `part` (ADR-38.2.2): its file's, or its file's part by the scope it holds
    there."""
    parts = "" if part.piece.scope is None else f".parts.{key_in_next(part.piece.scope)}"
    return f"[files.{toml_in_next(part.file, 'its name')}{parts}]"


def checked(trust: Trust, parts: list[Placed]) -> list[Placed]:
    """`parts` in the order of their scopes' bytes, refused `E-KB-MERGE` for two parts of one scope, two parts of one
    identity not both marked `same_repository = true`, a part of no scope beside another, which no scope could tell
    apart, and a `home` naming no part's scope (ADR-38.2.2). One part of no scope passes: the import serves it as its
    file alone, and `merge` refuses it."""
    unnamed = [part for part in parts if part.scope is None]
    if unnamed and len(parts) > 1:
        raise _unscoped(unnamed[0])
    for at, one in enumerate(parts):
        for two in parts[at + 1:]:
            same_url = one.repository is not None and one.repository == two.repository
            same = one.fingerprint == two.fingerprint or same_url
            if one.scope == two.scope:
                raise _merge_refused(sorted({one.file, two.file}, key=_by_bytes),
                                     f"two parts hold the scope {one.scope}" + (", and are of one identity" if same
                                                                                 else ""),
                                     "each scope once", f"{one.where} and {two.where}",
                                     f"rename one in the trust file: {rename_key(two)} scope")
            if same and not (one.same_repository and two.same_repository):
                why = f"the repository {one.repository}" if same_url else f"the fingerprint {one.fingerprint}"
                raise _merge_refused(sorted({one.file, two.file}, key=_by_bytes),
                                     f"two parts are of one identity, {why}: two views of one repository, or two "
                                     "exports of it", "parts of distinct identities, or both marked same_repository",
                                     f"{one.where} and {two.where}", "keep both on purpose with same_repository = true "
                                     "on each in the trust file, or merge one of them")
    ordered = sorted(parts, key=lambda part: _by_bytes(part.scope or ""))
    if trust.home is not None and trust.home not in {part.scope for part in parts}:
        named = [part.scope for part in ordered if part.scope is not None]
        raise _merge_refused(sorted({part.file for part in parts}, key=_by_bytes), "the trust file's home names no "
                             "part's scope", "a scope among " + ", ".join(named) if named else "a part's scope",
                             f"home {trust.home}", "set home to a part's scope, or remove it")
    return ordered


# -- the bindings --------------------------------------------------------------------------------------------------


class Lines:
    """A part's node lines by Address, and the node a brief of each gives (`node_of` in the engine's import): what the
    cited digest reads of the target side."""

    def __init__(self, piece: Piece):
        self.piece = piece
        self.nodes: dict[str, dict[str, Any]] = {}
        self.roots: dict[str, str] = {}
        for raw in piece.members["nodes.jsonl"].splitlines():
            if raw:
                line = json.loads(raw)
                self.nodes[line["address"]] = line
                self.roots[line["address"]] = line["address"] if line["parent"] is None \
                    else self.roots[line["parent"]]
        self.global_keys = {row["registry"] for row in piece.manifest["registries"] if row.get("global")}

    def digest(self, address: str) -> str:
        """The cited digest of the node at `address` as this part serves it: its state, its root's successor chain and
        `text_from`, its served text (a section's inside its root's) and, for a Global entry, its names."""
        line = self.nodes[address]
        root = self.nodes[self.roots[address]]
        text = None
        if root.get("text_at") is not None:
            served = self.piece.members["text.md"][root["text_at"]:root["text_at"] + root["text_bytes"]]
            if line["parent"] is not None:
                served = served[line["within"][0]:line["within"][1]]
            text = served.decode("utf-8")
        node = {"state": line["state"], "text": text if text is not None else ""}
        for key in ("superseded_by", "text_from"):
            if key in root:
                node[key] = root[key]
        names = list(line.get("names") or []) if line["registry"] in self.global_keys else []
        return cited_digest(names, node)


def _citations(piece: Piece) -> list[dict[str, Any]]:
    return [json.loads(raw) for raw in piece.members["citations.jsonl"].splitlines() if raw]


def _open(part: Placed, citation: dict[str, Any]) -> bool:
    """Whether a citation line is an open foreign Citation of its part: of a scope its view opens (ADR-30.2.5), which
    is a foreign scope the configuration declares, never the part's own (`policy.check`)."""
    return citation["kind"] != LINKED and citation.get("scope") is not None \
        and citation["scope"] in part.stamp["view"]["open"] and citation["scope"] in part.stamp["scopes"]


def bindings(parts: list[Placed]) -> tuple[list[dict[str, Any]], list[str]]:
    """Each verified foreign Citation's line of `bindings.jsonl`, with the Address its text writes (for `README.md`),
    in part order then citation order; refused `E-KB-MERGE` for a scope an open foreign Citation writes naming another
    part than its target, and for two files that disagree about one commit (ADR-38.2.2, 2.3)."""
    by_scope = {part.scope: part for part in parts}
    read = {part.scope: Lines(part.piece) for part in parts}
    out, spans = [], []
    for part in parts:
        for citation in _citations(part.piece):
            if not _open(part, citation):
                continue
            written = citation["scope"]
            coordinate = part.stamp["scopes"][written]
            wanted = coordinate["identity"]
            targets = [other for other in parts if other is not part and wanted is not None
                       and other.fingerprint == wanted]
            named = by_scope.get(written)
            if named is not None and wanted is None:
                raise _merge_refused(sorted({part.file, named.file}, key=_by_bytes),
                                     f"{part.where}: the citation {citation['span']} in {citation['root']} writes the "
                                     f"scope {written}, whose repository had no fingerprint when {part.where} was "
                                     f"exported, so the citation has no target, and {written} names the part of "
                                     f"{named.where}", f"the fingerprint of scope {written} in {part.where}'s stamp",
                                     "none", f"create the fingerprint in the repository of {file_in_next(named.where)}: tessr "
                                     f"system identity; then, in the repository of {file_in_next(part.where)}, fetch it: tessr "
                                     f"system fetch; then export that part again: tessr kb export "
                                     f"{operand(part.stamp['view']['name'])} --policy <its policy file>")
            if named is not None and named not in targets:
                said = in_next(written, "the scope named above")
                raise _merge_refused(sorted({part.file, named.file}, key=_by_bytes),
                                     f"{part.where}: the citation {citation['span']} in {citation['root']} writes the "
                                     f"scope {written}, which names the part of {named.where}, not its target",
                                     f"the part of fingerprint {wanted}", f"{named.where}, fingerprint "
                                     f"{named.fingerprint}", f"rename the part of {file_in_next(named.where)} in the trust file, so "
                                     f"{said} names no other part than {said}'s target")
            if citation["verdict"] != VERIFIED:
                continue
            cited_commit = coordinate["tip"]
            if len(targets) > 1:
                at_commit = [other for other in targets if other.stamp["commit"] == cited_commit]
                targets = at_commit if len(at_commit) == 1 else targets
            line = {"part": part.scope, "root": citation["root"], "within": citation["within"], "scope": written,
                    "verdict": UNVERIFIED, "reason": None, "target": None, "to": None, "cited_commit": cited_commit,
                    "target_commit": None}
            if not targets:
                line["reason"] = NO_PART
            elif len(targets) > 1:
                line["reason"] = AMBIGUOUS
            else:
                line.update(_judged(part, citation, targets[0], read[targets[0].scope], cited_commit))
            out.append(line)
            spans.append(citation["span"])
    return out, spans


def _judged(part: Placed, citation: dict[str, Any], target: Placed, lines: Lines, cited_commit: str
            ) -> dict[str, Any]:
    """The verdict of a verified foreign Citation bound to `target` (ADR-38.2.3): at the cited commit the commit binds
    and the digest is compared whenever the node is whole, a difference refusing the merge; at another commit two equal
    digests of a whole node bind, two different ones say it changed, and a node not whole proves nothing."""
    commit = target.stamp["commit"]
    answer: dict[str, Any] = {"target_commit": commit}
    node = lines.nodes.get(citation["to"])
    if node is None:
        return {**answer, "verdict": ABSENT}
    bound = {**answer, "target": target.scope, "to": citation["to"]}
    if not node.get("whole"):
        if commit == cited_commit:
            return {**bound, "verdict": VERIFIED}
        return {**answer, "verdict": UNVERIFIED, "reason": NOT_COMPARABLE}
    digest = lines.digest(citation["to"])
    if commit == cited_commit:
        if digest != citation["cited"]:
            raise _merge_refused(sorted({part.file, target.file}, key=_by_bytes),
                                 f"{part.where} and {target.where} disagree about the commit {commit}: the digest of "
                                 f"{citation['to']} {part.where} cites differs from the one {target.where} serves",
                                 f"the digest {citation['cited']}", f"the digest {digest}",
                                 "export both files again from their repositories, and merge them again")
        return {**bound, "verdict": VERIFIED}
    if digest == citation["cited"]:
        return {**bound, "verdict": IDENTICAL}
    return {**answer, "verdict": CHANGED}


# -- the merged file -----------------------------------------------------------------------------------------------

WHAT = """\
This file is a merged Tessera knowledge base: the knowledge base files of several repositories, each kept whole as its
own part, its bytes unchanged and its publisher's signature beside them. Each part is one view of one repository's
numbered documents at one commit, under `parts/<scope>/`, and its own `README.md` there is its reading instructions and
its index.
"""
ACROSS = """\
`<scope>::<address>` names a node of the part of that scope. A bare address in a part's text is that part's own. A bare
address in a question, when several parts declare its prefix, is answered with its scoped candidates, one per part, never
by choosing one.
"""
HOME = """\
This file names a home scope, `{home}`: a bare address in a question whose prefix that part declares is that part's,
and only that part's.
"""
FOREIGN = """\
Each part's citations of another repository that its export verified are judged again here, against the part of that
repository, which is told apart by its identity, never by its scope's name. Each has one verdict:

- `verified`: the part holds the cited node at the commit it was cited at. Answer with its target.
- `verified-identical`: the part is of another commit and holds the cited node with the same text, state, successor and
  names. Answer with its target, naming both commits.
- `foreign-changed`: the part is of another commit, and what was cited changed since. Say so, naming both commits; it
  has no target.
- `unverified`: not judged. `not-comparable`, the part's view cut or rewrote the cited node; `no-part`, no part is of
  that repository; `ambiguous`, several parts are, and not one alone is at the cited commit. It has no target.
- `absent`: not in this knowledge base: its part's view does not show it, or its repository does not hold it at the
  part's commit. It has no target.
"""
INSIDE = """\
Inside each part, the rules of its own `README.md` hold.
"""


def readme(parts: list[Placed], home: str | None, lines: list[dict[str, Any]], spans: list[str]) -> bytes:
    """The merged file's `README.md` (ADR-38.2.7): its parts, how an Address reads across them, its bindings, then the
    rule that each part's own instructions hold inside it."""
    out = ["# A merged Tessera knowledge base\n\n", WHAT, "\n",
           row("Scope", "Project", "Commit", "Date", "View", "Withholds", "Key", "Index"),
           "|---|---|---|---|---|---|---|---|\n"]
    for part in parts:
        stamp = part.stamp
        out.append(row(part.scope, stamp["project"], stamp["commit"], stamp["committed"], stamp["view"]["name"],
                       "yes" if stamp["view"]["withholds"] else "no", part.key or "unsigned, trusted",
                       f"parts/{part.scope}/README.md"))
    out += ["\n## Reading across parts\n\n", ACROSS]
    if home is not None:
        out += ["\n", HOME.format(home=home)]
    out += ["\n## Foreign citations\n\n", FOREIGN]
    if lines:
        out += ["\n", row("Part", "Root", "Cites", "Verdict", "Cited at", "Part at"), "|---|---|---|---|---|---|\n"]
        out += [row(line["part"], line["root"], span, line["verdict"] + (f" ({line['reason']})" if line["reason"]
                                                                          else ""),
                    line["cited_commit"], line["target_commit"]) for line, span in zip(lines, spans)]
    out += ["\n## Inside a part\n\n", INSIDE]
    return "".join(out).encode("utf-8")


def built(trust: Trust, parts: list[Placed]) -> Built:
    """The merged file of `parts`, ordered and checked (`checked`), its bindings judged."""
    lines_, spans = bindings(parts)
    held: dict[str, bytes] = {README: readme(parts, trust.home, lines_, spans), BINDINGS: lines(lines_)}
    for part in parts:
        names = part_names(part.scope, part.piece.signature is not None)
        for name, member in zip(names, (*MEMBERS, SIGNATURE)):
            held[name] = part.piece.members[member] if member != SIGNATURE else part.piece.signature
    record = {"format": FORMAT, "merge": {
        "merger_version": product_version(), "home": trust.home,
        "parts": [{"scope": part.scope, "exported_as": part.exported_as, "identity": part.piece.identity,
                   "key": part.key, "commit": part.stamp["commit"], "committed": part.stamp["committed"],
                   "repository": part.repository, "fingerprint": part.fingerprint,
                   "view": part.stamp["view"]["name"], "withholds": part.stamp["view"]["withholds"]}
                  for part in parts]},
        "members": [{"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                    for name, data in held.items()]}
    members = {MERGE: canonical(record), **held}
    return Built(members, parts, lines_)


def merge(trust: Trust, inputs: list[tuple[str, bytes, bytes | None]]) -> Built:
    """The merge of `inputs`, each a file's name, its bytes and the signature beside it, under `trust`: the one code
    `tessr kb merge` and the engine's import run (ADR-38.2.1). Refused at the first input, part or Citation that
    cannot be merged, its location naming the files it refuses."""
    bound = trust.max_load_bytes if trust.max_load_bytes is not None else DEFAULT_MAX_LOAD_BYTES
    parts = checked(trust, placed(trust, inputs, bound))
    if parts[0].scope is None:
        raise _unscoped(parts[0])
    return built(trust, parts)


def _unscoped(part: Placed) -> MergeRefused:
    """`E-KB-MERGE` for a part of no scope, which a merged file has no `parts/<scope>/` to place under, and which no
    answer could tell from another part's (ADR-38.2.2)."""
    return _merge_refused([part.file], "a part holds no scope, its repository declaring none, so a merged file has no "
                          "place for it and no answer could tell its addresses from another part's",
                          "a scope on every part of a merged file", part.where,
                          f"name its scope in the trust file: {rename_key(part)} scope")


def served(trust: Trust, inputs: list[tuple[str, bytes, bytes | None]]) -> tuple[Built | None, list[Left]]:
    """The engine's import of `inputs` (ADR-38.2.1): the same merge as `merge`, which leaves out what it refuses rather
    than refusing as a whole. A file or a part that cannot be read, verified or dated is left out; then, of several
    parts left, each one of no scope, so that no file's name decides which is served; then the merge of what is left,
    and on each `E-KB-MERGE` the files it names are left out and the rest merged again, until a merge
    holds or no part is left (None); one part of no scope, served as its file alone, gets no merged members. What was
    left out, in the order of the files' names' bytes, each with its refusal."""
    bound = trust.max_load_bytes if trust.max_load_bytes is not None else DEFAULT_MAX_LOAD_BYTES
    left: list[Left] = []
    parts = placed(trust, inputs, bound, left)
    if len(parts) > 1:
        left += [Left(part.file, None, _unscoped(part)) for part in parts if part.scope is None]
        parts = [part for part in parts if part.scope is not None]
    done = None
    while parts and done is None:
        try:
            ordered = checked(trust, parts)
            done = built(trust, ordered) if ordered[0].scope is not None else Built({}, ordered, [])
        except MergeRefused as refusal:
            named = set(refusal.files)
            left += [Left(name, None, refusal) for name in sorted({part.file for part in parts if part.file in named},
                                                                   key=_by_bytes)]
            parts = [part for part in parts if part.file not in named]
    left.sort(key=lambda item: (_by_bytes(item.file), _by_bytes(item.part or "")))
    return done, left


# -- the command ---------------------------------------------------------------------------------------------------


def _inside(path: Path, folder: Path) -> bool:
    resolved, root = os.path.realpath(path), os.path.realpath(folder)
    return os.path.commonpath([resolved, root]) == root


def record_of(out: str, done: Built, data: bytes) -> dict[str, Any]:
    counts = {verdict: 0 for verdict in VERDICTS}
    for line in done.bindings:
        counts[line["verdict"]] += 1
    return {"file": out, "sha256": hashlib.sha256(data).hexdigest(), "identity": done.identity,
            "parts": [{"scope": part.scope, "identity": part.piece.identity, "commit": part.stamp["commit"],
                       "committed": part.stamp["committed"]} for part in done.parts],
            "bindings": counts}


def record_text(record: dict[str, Any]) -> str:
    text = [f"merged {record['file']}\n", f"  sha256     {record['sha256']}\n",
            f"  identity   {record['identity']}\n"]
    for part in record["parts"]:
        text.append(f"  part       {part['scope']}: commit {part['commit']}, committed {part['committed']}\n")
    counted = ", ".join(f"{count} {verdict}" for verdict, count in record["bindings"].items() if count)
    text.append(f"  bindings   {counted or 'none'}\n")
    return "".join(text)


ITS_OWN = frozenset({errno.EACCES, errno.EPERM, errno.ENOENT, errno.ENOTDIR, errno.EISDIR, errno.ELOOP, errno.ENAMETOOLONG,
                     errno.EINVAL})
"""The refusals of the system that are one file's: its rights, its name, what stands there. Any other, a disk that fails or
no descriptor left, is met at any file, and an answer without the file would hide it."""


def inputs_of(folder: Path, held: Folder, left: list[Left] | None = None) -> list[tuple[str, bytes, bytes | None]]:
    """Every `*.kb.zip` of `held`, the open folder `folder`, in the order of their names' bytes, each with its bytes and the
    signature beside it, None when there is none. One that cannot be read is refused, or added to `left`, as in `placed`."""
    out = []
    for name in folders.names(held):
        try:
            found = _input(folder, held, name)
        except TesseraError as refusal:
            cause = refusal.__cause__
            if left is None or isinstance(cause, OSError) and cause.errno not in ITS_OWN:
                raise
            left.append(Left(writable(name), None, refusal))
            continue
        if found is not None:
            out.append(found)
    return out


def _input(folder: Path, held: Folder, name: str) -> tuple[str, bytes, bytes | None] | None:
    try:
        data = folders.file(held, name)
    except OSError as cause:
        raise unread(str(folder / name), cause) from cause
    if data is None:
        return None
    utf8(name)
    return name, data, folders.signature(held, name)


def command(args: argparse.Namespace, folder: Path, held: Folder) -> int:
    """`tessr kb merge`, the folder found or named (`folder`), open (`held`); its exit status. Refused in this order: an
    `--out` inside
    the folder, a trust file that cannot be read or is refused, then the merge's refusals; on any, nothing is written."""
    out = Path(args.out or OUT)
    if _inside(out, folder):
        raise refused("E-CLI-USAGE", out.as_posix(), "the merged file would be written inside the knowledge folder, where "
                      "the next merge and the engine would read it as an input", "a path outside "
                      f"{folder.as_posix()}", out.as_posix(),
                      "write it outside the folder: " + suggested(
                          "tessr kb merge", [folder.as_posix()], "--out <a path outside it>"))
    trust_path = folder / TRUST_FILE
    try:
        trust_bytes = read(inside(held, TRUST_FILE, TEXT), TRUST_BYTES)
    except FileNotFoundError:
        raise refused("E-KB-TRUST", trust_path.as_posix(), "the knowledge folder holds no trust file, so no key is "
                      "pinned and no file is trusted", "a trust.toml", "no file",
                      "place the deployment's trust file there") from None
    except OSError as cause:
        raise refused("E-KB-TRUST", trust_path.as_posix(), "the trust file cannot be read", "a readable trust.toml",
                      cause.strerror or type(cause).__name__, "make the trust file readable") from None
    trust = load(trust_bytes, trust_path.as_posix())
    inputs = inputs_of(folder, held)
    if not inputs:
        raise refused("E-KB-EMPTY", folder.as_posix(), "the knowledge folder holds no knowledge base file to merge",
                      "one *.kb.zip file or more", "no *.kb.zip file", "place the files and their .sig in the folder")
    done = merge(trust, inputs)
    data = zipped(done.members)
    out = write(out, data)
    record = record_of(str(out), done, data)
    sys.stdout.write(json_escaped(json.dumps(record, sort_keys=True, ensure_ascii=False)) + "\n" if args.json
                     else visible(record_text(shown_answer(record)), lines=True))
    return 0

