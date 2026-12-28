"""`tessr kb export <view>` (ADR-30.2.8): the policy read, the graph read at one tree, the view cut, then the file
written beside its manifest and its record printed; or, with `--plan`, nothing written and the plan printed
(ADR-30.2.5): the shown nodes per Registry, then every Citation that leaves the view, grouped by the Registry of its
target or by its scope, the groups in descending order of their count, ties by name."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
import sys
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .refusal import refused
from .archive import members, shown, zipped
from .container import MANIFEST, required
from .policy import Selection, View, load
from .residue import CONFIGURATION, HISTORY, NAME, TEXT, Residue
from .view import NO_TARGET, Cut, Leaving, cut
from ..foundation import clonefiles, opened, ownfiles, walk
from ..foundation.errors import command, json_escaped, key_in_next, literal, operand, place_in_next, toml_in_next, visible
from ..foundation.runtime import current_folder, is_terminal, write_atomic
from ..foundation.wire import POLICY_FILE, REGISTRIES_FILE, answered_yes

COMMIT = re.compile(r"[0-9a-f]{40}")
INTERRUPTED = 130
"""The exit status after an interrupt at the question, as at every one of `tessr`."""


def stamp(graph: dict[str, Any], view: View, result: Cut) -> dict[str, Any]:
    """The manifest's stamp: the commit and its own date, the coordinate the graph was read at, the versions, the
    repository's scope, declared URL and fingerprint, the foreign scopes a kept Citation names, how many
    tracked files the Citation scope leaves out while the view withholds nothing (`None` otherwise, as a counter is), and the view's name
    and policies. Never the view's `include` or `exclude`, nor a digest of the policy file: either names what the view
    withholds; and no time of the export. The exporter is this build of `tessr`, so its version is the engine's."""
    return {"commit": graph["coordinate"].get("commit"), "committed": graph["committed"],
            "configuration": graph["configuration"], "ledger_digest": result.ledger_digest,
            "tessera_version": graph["engine_version"], "exporter_version": graph["engine_version"],
            "scope": graph["scope"], "project": graph["project"], "slugs": graph["slugs"], "scopes": result.scopes,
            "identity": {"repository": view.repository, "fingerprint": graph["identity"]},
            "excluded_files": None if result.withholds else graph["excluded_files"],
            "view": {"name": view.name, "dangling": view.dangling, "history": view.history, "open": list(view.open),
                     "withholds": result.withholds}}


def groups(leaving: list[Leaving]) -> list[dict[str, Any]]:
    """The citations leaving the view, one group per Registry of their target or per foreign scope, by descending
    count, ties by name; in each, its targets by descending count, ties in the graph's order, each with its citers."""
    grouped: dict[tuple[bool, str], list[Leaving]] = {}
    for item in leaving:
        grouped.setdefault((item.scope, item.group), []).append(item)
    answer = []
    for (scope, name), items in sorted(grouped.items(), key=lambda pair: (-len(pair[1]), pair[0][1], pair[0][0])):
        targets: dict[str, list[Leaving]] = {}
        for item in items:
            targets.setdefault(item.target if item.target is not None else item.span, []).append(item)
        answer.append({
            "group": name, "scope": scope, "count": len(items), "entries": len({item.root for item in items}),
            "targets": [{"target": target, "count": len(cited), "citers": [
                {"source": item.source, "path": item.path, "line": item.line, "kind": item.kind, "span": item.span}
                for item in cited]} for target, cited in sorted(targets.items(), key=lambda pair: -len(pair[1]))]})
    return answer


def plan(view: View, graph: dict[str, Any], result: Cut) -> dict[str, Any]:
    return {"view": view.name, "commit": graph["coordinate"].get("commit"),
            "shown": [{"registry": key, "entries": counted["entries"], "sections": counted["sections"]}
                      for key, counted in sorted(result.shown.items(), key=lambda pair: pair[0].encode("utf-8"))],
            "leaving": len(result.leaving), "groups": groups(result.leaving),
            "open": dict(sorted(result.open.items())), "residue": [asdict(place) for place in result.residue],
            "unrefused": result.unrefused}


WAYS_OUT = {
    TEXT: "rewrite the line",
    HISTORY: "leave it out with history = false, or exclude the Entry",
    NAME: "rename it, or exclude the Entry",
    CONFIGURATION: "rewrite it and land it, a Registry's path by tessr registry move, or leave the Registry out; in the "
                   "policy file, rewrite the view",
}
"""What to do about each kind of place (ADR-30.2.5)."""
WORDS_MAY_STAY = '; dangling = "remove" lets an address, a name and a title stay, never a path'


def residue_text(places: list[dict[str, Any]], dangling: str) -> str:
    """The places in their groups, each group under its way out: a place's root, its file and line or its field, and
    the withheld thing."""
    out = []
    for group, listed in itertools.groupby(places, key=lambda place: place["group"]):
        out.append(f"{WAYS_OUT[group]}{WORDS_MAY_STAY if group == TEXT and dangling == 'redact' else ''}:\n")
        for place in listed:
            where = f"{place['path']}:{place['line']}  " if place["line"] is not None else \
                f"{place['path']}  holds " if place["field"] == "path" else f"{place['field']}  "
            out.append(f"  {place['root'] + '  ' if place['root'] else ''}{visible(where)}{visible(place['literal'])}\n")
    return "".join(out)


MAY_SHOW = "withheld titles, addresses and files the text may still show:"
JOINED = "with a letter joined to it"
PART = " (part of a title)"
A_FILE = "the name of a withheld file"
NOTICE = ('No policy hides what a shown text says of a withheld entry in words of its own, and unless dangling is "redact" '
          "its title, written as words, may stay.",
          "A published file cannot be called back: read it before you send it.")
"""What who publishes is told before a file is written (ADR-30.2.8)."""


def unrefused_text(items: list[dict[str, Any]], graph: dict[str, Any]) -> str:
    whole = {node["address"]: node["title"] or node.get("last_title") for node in graph["nodes"]} if items else {}
    out = []
    for item in items:
        named, what = (visible(item["file"]), A_FILE) if item["file"] is not None else \
            (item["address"], JOINED if item["title"] is None else
                               visible(item["title"]) + ("" if item["title"] == whole[item["address"]] else PART))
        out.append(f"  {named}  {what}  {plural(item['lines'], 'line')}\n")
    return "".join([f"{MAY_SHOW}\n", *out]) if out else ""


def again(view: View, args: argparse.Namespace, tree: str | None = None) -> str:
    """The plan of the export as it was asked, of `tree` where the way out needs another one."""
    named = [] if args.policy == POLICY_FILE else [f"--policy {operand(args.policy)}"]
    named += [] if tree in (None, "default") else [f"--tree {operand(tree)}"]
    return command("tessr kb export", [view.name], *named, "--plan")


def way_out(place: Residue, view: View, args: argparse.Namespace, graph: dict[str, Any]) -> str:
    """The `next:` of a place (ADR-30.2.5): the edit to make, then the command that lists what is left."""
    table, policy = f"[views.{key_in_next(view.name)}]", operand(args.policy)
    exclude = f"to exclude under {table} in {policy}, then run: "
    if place.group == TEXT:
        return f"rewrite {place_in_next(f'{place.path}:{place.line}')}, then run: {again(view, args, 'worktree')}"
    if place.group == HISTORY:
        return f"write history = false under {table} in {policy}, then run: {again(view, args, args.tree)}"
    if place.group == NAME:
        return f"add {toml_in_next(excluded(place, graph), 'its name')} {exclude}{again(view, args, args.tree)}"
    if place.field is not None and place.field.startswith("views."):
        return f"rename {table} in {policy}, then plan the view by its new name" if place.field == f"views.{view.name}" \
            else f"rewrite {table} in {policy}, then run: {again(view, args)}"
    land = f"on the default branch, then run: {again(view, args)}"
    if place.field is None:
        return f"rewrite {place_in_next(f'{place.path}:{place.line}')} and land it {land}"
    declared, _, last = place.field.rpartition(".")
    if place.field == "global.key":
        declared, last = "registries", next(kind["registry"] for kind in graph["kinds"] if kind.get("global"))
    if declared == "registries":
        return f"add {toml_in_next(last, 'its key')} {exclude}{again(view, args)}"
    if declared.startswith("registries.") and declared.endswith(".storage"):
        return f"move the files of {key_in_next(declared.split('.')[1])} to another folder and land the move {land}"
    return f"rewrite {'.'.join(map(key_in_next, declared.split('.')))} in {REGISTRIES_FILE} and land it {land}"


def excluded(place: Residue, graph: dict[str, Any]) -> str:
    """What a view writes to leave out the shown thing whose name a place stands in: the Entry, by its name where it is a
    Global one; the Registry, for the path of a file that holds several entries."""
    node = next(node for node in graph["nodes"] if node["address"] == place.root)
    if place.field == "path" and sum(other["parent"] is None and other["path"] == node["path"] for other in graph["nodes"]) > 1:
        return node["registry"]
    return next((item["names"][0] for item in graph["names"] if item["address"] == place.root and item["names"]), place.root)


def plural(count: int, word: str, words: str | None = None) -> str:
    return f"{count} {word if count == 1 else words or word + 's'}"


def grouped_text(listed: list[dict[str, Any]]) -> str:
    out = []
    for group in listed:
        what = "" if group["group"] == NO_TARGET and not group["scope"] else \
            " (scope)" if group["scope"] else " (registry)"
        out.append(f"{group['group']}{what}: {plural(group['count'], 'citation')} from "
                   f"{plural(group['entries'], 'shown entry', 'shown entries')}\n")
        for target in group["targets"]:
            out.append(f"  {target['target']}  {target['count']}\n")
            for citer in target["citers"]:
                where = f"{citer['path']}:{citer['line']}" if citer["path"] else "(no file)"
                said = "successor" if citer["kind"] == "superseded_by" else citer["kind"]
                out.append(f"    {citer['source']}  {where}  {said} {citer['span']}\n")
    return "".join(out)


def plan_text(answer: dict[str, Any], dangling: str, graph: dict[str, Any]) -> str:
    out = [f"view {visible(answer['view'])} at {answer['commit']}\n", "shown:\n"]
    out += [f"  {item['registry']}  {plural(item['entries'], 'entry', 'entries')}, "
            f"{plural(item['sections'], 'section')}\n" for item in answer["shown"]] or ["  nothing\n"]
    out.append(f"leaving the view: {plural(answer['leaving'], 'citation')}"
               f"{', in ' + plural(len(answer['groups']), 'group') if answer['groups'] else ''}\n")
    out.append(grouped_text(answer["groups"]))
    out += [f"open: {scope} {count}\n" for scope, count in answer["open"].items()]
    if answer["residue"]:
        out.append(f"residue: {plural(len(answer['residue']), 'place')} where what the view withholds stands in the "
                   "file\n")
        out.append(residue_text(answer["residue"], dangling))
    out.append(unrefused_text(answer["unrefused"], graph))
    return "".join(out)


def record_text(record: dict[str, Any], manifest: str) -> str:
    view = record["view"]
    opened = ", ".join(view["open"]) or "none"
    counts = record["counts"]
    return (f"wrote {record['file']}, and its manifest {manifest}\n  sha256    {record['sha256']}\n  identity  {record['identity']}\n"
            f"  commit    {record['commit']}, committed {record['committed']}\n"
            f"  view      {visible(view['name'])}: dangling {view['dangling']}, history "
            f"{str(view['history']).lower()}, open {opened}, withholds {str(view['withholds']).lower()}\n"
            f"  policy    sha256 {record['policy_sha256']}\n"
            f"  counts    {plural(counts['nodes'], 'node')}, {plural(counts['citations'], 'citation')}, "
            f"{counts['text_bytes']} bytes of text\n")


def write(path: Path, data: bytes) -> Path:
    """`data` written whole at `path`, by a rename of a file beside it: no reader ever sees half a file. Refused
    `E-CLI-USAGE`, naming the path and why, when no file can be made there or the disk does not take it whole. In the
    working tree that the command runs in, through no link that leads out of it (`ownfiles`); where the account no longer
    reaches the current folder, only the way to the file's own folder is looked at (`_trees`). Answers `path`, or where it is
    written in that tree."""
    here = current_folder()
    try:
        trees = _trees(here, path)
        name = ownfiles.given(Path(trees[-1]), here / path) if trees else None
        if name is None:
            write_atomic(path, data, mode=0o600)
            return path
        tree = Path(trees[-1])
        ownfiles.put(tree, name, data, clonefiles.held(tree / name) if opened.is_root() else None, 0o600, make=False)
        return tree / name if path.is_absolute() else Path(os.path.relpath(tree / name, here))
    except OSError as cause:
        raise refused("E-CLI-USAGE", str(path), "the file cannot be written there", "a path in a folder that exists "
                      "and may be written", cause.strerror or type(cause).__name__, "name another path with --out") \
            from None


def _trees(here: Path, path: Path) -> tuple[str, ...]:
    """The working trees that the current folder `here` is in; none where the account no longer reaches it from the root,
    a folder above it closed since: `path`, as it was typed, then leads through no link, or is refused as the system does."""
    try:
        return walk.walk(here).at.trees
    except PermissionError:
        if walk.walk(path.parent).links:
            raise
        return ()


def sidecar(out: Path) -> Path:
    """Where the file's `manifest.json` is written beside it, for its publisher to sign (ADR-30.2.8): `<out>` with
    `.manifest.json` in place of `.zip`, or after its name when it has no `.zip`."""
    name = out.name[:-len(".zip")] if out.name.endswith(".zip") else out.name
    return out.with_name(name + ".manifest.json")


def export(args: argparse.Namespace, read: Callable[[str], dict[str, Any]],
           policy_bytes: Callable[[Path], bytes] = Path.read_bytes, typed: Callable[[], str | None] = str) -> int:
    """The export, the graph at `args.tree` read by `read`, the policy file by `policy_bytes`, which raises `OSError`
    where it reads none, and a person's answer by `typed`, None once interrupted; its exit status. Refused in ADR-30.2.8's order: the policy,
    then, past `--plan`, which reads every tree, a tree that names no commit, a commit `check` refuses, a repository
    with no fingerprint, an open scope never fetched, a Citation leaving a `block` view, and a residue."""
    policy_path = Path(args.policy)
    try:
        policy = policy_bytes(policy_path)
    except OSError as cause:
        raise refused("E-KB-POLICY", args.policy, "the policy file cannot be read", "a readable view policy file",
                      cause.strerror or type(cause).__name__,
                      "write the view policy file, or name it with --policy") from None
    view = load(policy, args.policy, args.view)
    graph = read(args.tree)
    commit = graph["coordinate"].get("commit")
    result = cut(graph, Selection.of(view, graph))
    the_stamp = stamp(graph, view, result)
    if args.plan:
        answer = shown(plan(view, graph, result))
        sys.stdout.write(json_escaped(json.dumps(answer, sort_keys=True, ensure_ascii=False)) + "\n" if args.json
                         else plan_text(answer, view.dangling, graph))
        return 0
    if graph["coordinate"].get("tree") != "commit" or not isinstance(commit, str) or not COMMIT.fullmatch(commit):
        raise refused("E-KB-TREE", args.tree, "a knowledge base file is exported at a commit", "a tree that names a "
                      "commit", graph["coordinate"].get("tree") or "no tree", "export --tree default, HEAD or a commit")
    findings, foreign = graph["verdict"]["findings"], graph["verdict"]["foreign"]
    if graph["verdict"]["exit"] != 0 and not (view.foreign_broken == "mark" and findings == foreign > 0):
        raise refused("E-KB-CHECK", commit, f"tessr check refuses this commit with {plural(findings, 'finding')}, so "
                      "no file is written", "no finding", plural(findings, "finding"), f"tessr check --tree {commit}")
    files = members(the_stamp, required(result.nodes, result.citations), result.registries, result.nodes,
                    result.citations, result.text)
    if graph["identity"] is None:
        raise refused("E-KB-IDENTITY", commit, "the repository has no fingerprint, so its file could not name it",
                      "a fingerprint", "none", "tessr system identity")
    for scope in view.open:
        if scope in graph["scopes"] and graph["scopes"][scope]["tip"] is None:
            raise refused("E-KB-SCOPE", f"view {view.name}: open {literal(scope)}", "the scope was never fetched, so its "
                          "open citations could never bind", "a fetched tip", "none", "tessr system fetch")
    if view.dangling == "block" and result.leaving:
        listed = groups(result.leaving)
        raise refused("E-KB-DANGLING", f"view {view.name}", f"{plural(len(result.leaving), 'citation')} leave the "
                      "view and its policy is block", "no citation leaving the view",
                      plural(len(result.leaving), "citation"),
                      "include their targets or choose another dangling policy; to list them: "
                      f"{again(view, args, args.tree)}", {"groups": listed}, grouped_text(listed))
    if result.residue:
        places = [asdict(place) for place in result.residue]
        raise refused("E-KB-RESIDUE", f"view {view.name}", "what the view withholds stands in the file where no cut "
                      "reaches it", "no residue", plural(len(places), "place"),
                      way_out(result.residue[0], view, args, graph), {"residue": places},
                      residue_text(places, view.dangling))
    if result.withholds and not args.json:
        asking = is_terminal(sys.stdin) and is_terminal(sys.stdout)
        told = sys.stdout if asking else sys.stderr
        told.write(f"tessr: notice[export]: {NOTICE[0]}\n  {NOTICE[1]}\n{unrefused_text(result.unrefused, graph)}")
        if asking and result.unrefused:
            try:
                print("write the file? [y/N] ", end="", flush=True)
                answer = typed()
            except KeyboardInterrupt:
                print()
                answer = None
            if answer is None:
                return INTERRUPTED
            if not answered_yes(answer):
                raise refused("E-KB-CONFIRM", f"view {view.name}", "nobody said yes to the file, so none is written",
                              "y or yes", literal(answer), again(view, args, args.tree))
    data = zipped(files)
    out = Path(args.out or f"{view.name}.kb.zip")
    out = write(out, data)
    write(sidecar(out), files[MANIFEST])
    record = shown({"file": str(out), "sha256": hashlib.sha256(data).hexdigest(),
                    "identity": hashlib.sha256(files[MANIFEST]).hexdigest(), "commit": commit,
                    "committed": graph["committed"], "configuration": graph["configuration"],
                    "ledger_digest": the_stamp["ledger_digest"], "tessera_version": graph["engine_version"],
                    "view": the_stamp["view"], "policy_sha256": hashlib.sha256(policy).hexdigest(),
                    "counts": json.loads(files[MANIFEST])["counts"],
                    **({"notice": " ".join(NOTICE), "unrefused": result.unrefused} if result.withholds else {})})
    sys.stdout.write(json_escaped(json.dumps(record, sort_keys=True, ensure_ascii=False)) + "\n" if args.json
                     else record_text(record, shown(str(sidecar(out)))))
    return 0
