"""`tessr kb export <view>` (ADR-30.2.8): the policy read, the graph read at one tree, the view cut, then the file
written beside its manifest and its record printed; or, with `--plan`, nothing written and the plan printed
(ADR-30.2.5): the shown nodes per Registry, then every Citation that leaves the view, grouped by the Registry of its
target or by its scope, the groups in descending order of their count, ties by name."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .refusal import refused
from .archive import members, zipped
from .container import MANIFEST, TEXT, required
from .policy import Selection, View, load
from .view import NO_TARGET, Cut, Leaving, Residue, cut, named
from ..foundation import ownfiles, walk
from ..foundation.errors import literal
from ..foundation.runtime import write_atomic

COMMIT = re.compile(r"[0-9a-f]{40}")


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
            "open": dict(sorted(result.open.items())), "residue": [asdict(place) for place in result.residue]}


def residue_text(places: list[Residue]) -> str:
    """Each place, its root (or member) and where it stands: the file and line, or the member's line."""
    return "".join(f"  {place.root}  {place.path + ':' if place.path else 'line '}{place.line}  {place.literal}\n"
                   for place in places)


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


def plan_text(answer: dict[str, Any]) -> str:
    out = [f"view {answer['view']} at {answer['commit']}\n", "shown:\n"]
    out += [f"  {item['registry']}  {plural(item['entries'], 'entry', 'entries')}, "
            f"{plural(item['sections'], 'section')}\n" for item in answer["shown"]] or ["  nothing\n"]
    out.append(f"leaving the view: {plural(answer['leaving'], 'citation')}"
               f"{', in ' + plural(len(answer['groups']), 'group') if answer['groups'] else ''}\n")
    out.append(grouped_text(answer["groups"]))
    out += [f"open: {scope} {count}\n" for scope, count in answer["open"].items()]
    if answer["residue"]:
        out.append(f"residue: {plural(len(answer['residue']), 'place')} where what the view withholds stands in shown "
                   "text\n")
        out.append(residue_text([Residue(**place) for place in answer["residue"]]))
    return "".join(out)


def record_text(record: dict[str, Any], manifest: Path) -> str:
    view = record["view"]
    opened = ", ".join(view["open"]) or "none"
    counts = record["counts"]
    return (f"wrote {record['file']}, and its manifest {manifest}\n  sha256    {record['sha256']}\n  identity  {record['identity']}\n"
            f"  commit    {record['commit']}, committed {record['committed']}\n"
            f"  view      {view['name']}: dangling {view['dangling']}, history "
            f"{str(view['history']).lower()}, open {opened}, withholds {str(view['withholds']).lower()}\n"
            f"  policy    sha256 {record['policy_sha256']}\n"
            f"  counts    {plural(counts['nodes'], 'node')}, {plural(counts['citations'], 'citation')}, "
            f"{counts['text_bytes']} bytes of text\n")


def write(path: Path, data: bytes) -> Path:
    """`data` written whole at `path`, by a rename of a file beside it: no reader ever sees half a file. Refused
    `E-CLI-USAGE`, naming the path and why, when no file can be made there or the disk does not take it whole. In the
    working tree that the command runs in, through no link that leads out of it (`ownfiles`). Answers `path`, or where it
    is written when a link leads there."""
    here = Path.cwd()
    try:
        trees = walk.walk(here).at.trees
        name = ownfiles.given(Path(trees[-1]), here / path) if trees else None
        if name is None:
            write_atomic(path, data, mode=0o600)
            return path
        tree = Path(trees[-1])
        ownfiles.put(tree, name, data, 0o600, make=False)
        true = tree / name
        return path if os.path.normpath(here / path) == str(true) else \
            true if path.is_absolute() else Path(os.path.relpath(true, here))
    except OSError as cause:
        raise refused("E-CLI-USAGE", str(path), "the file cannot be written there", "a path in a folder that exists "
                      "and may be written", cause.strerror or type(cause).__name__, "name another path with --out") \
            from None


def sidecar(out: Path) -> Path:
    """Where the file's `manifest.json` is written beside it, for its publisher to sign (ADR-30.2.8): `<out>` with
    `.manifest.json` in place of `.zip`, or after its name when it has no `.zip`."""
    name = out.name[:-len(".zip")] if out.name.endswith(".zip") else out.name
    return out.with_name(name + ".manifest.json")


def export(args: argparse.Namespace, read: Callable[[str], dict[str, Any]],
           policy_bytes: Callable[[Path], bytes] = Path.read_bytes) -> int:
    """The export, the graph at `args.tree` read by `read` and the policy file by `policy_bytes`, which raises `OSError`
    where it reads none; its exit status. Refused in ADR-30.2.8's order: the policy,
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
    files = members(the_stamp, required(result.nodes, result.citations), result.registries, result.nodes,
                    result.citations, result.text)
    result.residue += [Residue(name, None, data[:start].count(b"\n") + 1, token)
                       for name, data in files.items() if name != TEXT for start, _, token in named(data, result.tokens)]
    if args.plan:
        answer = plan(view, graph, result)
        sys.stdout.write(json.dumps(answer, sort_keys=True, ensure_ascii=False) + "\n" if args.json
                         else plan_text(answer))
        return 0
    if graph["coordinate"].get("tree") != "commit" or not isinstance(commit, str) or not COMMIT.fullmatch(commit):
        raise refused("E-KB-TREE", args.tree, "a knowledge base file is exported at a commit", "a tree that names a "
                      "commit", graph["coordinate"].get("tree") or "no tree", "export --tree default, HEAD or a commit")
    findings, foreign = graph["verdict"]["findings"], graph["verdict"]["foreign"]
    if graph["verdict"]["exit"] != 0 and not (view.foreign_broken == "mark" and findings == foreign > 0):
        raise refused("E-KB-CHECK", commit, f"tessr check refuses this commit with {plural(findings, 'finding')}, so "
                      "no file is written", "no finding", plural(findings, "finding"), f"tessr check --tree {commit}")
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
                      f"tessr kb export {view.name} --plan", {"groups": listed}, grouped_text(listed))
    if result.residue:
        raise refused("E-KB-RESIDUE", f"view {view.name}", "what the view withholds stands in shown text where no "
                      "cut reaches it", "no residue", plural(len(result.residue), "place"),
                      "rewrite those lines, or widen the view", {"residue": [asdict(place) for place in result.residue]},
                      residue_text(result.residue))
    data = zipped(files)
    out = Path(args.out or f"{view.name}.kb.zip")
    out = write(out, data)
    write(sidecar(out), files[MANIFEST])
    record = {"file": str(out), "sha256": hashlib.sha256(data).hexdigest(),
              "identity": hashlib.sha256(files[MANIFEST]).hexdigest(), "commit": commit,
              "committed": graph["committed"], "configuration": graph["configuration"],
              "ledger_digest": the_stamp["ledger_digest"], "tessera_version": graph["engine_version"],
              "view": the_stamp["view"], "policy_sha256": hashlib.sha256(policy).hexdigest(),
              "counts": json.loads(files[MANIFEST])["counts"]}
    sys.stdout.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n" if args.json
                     else record_text(record, sidecar(out)))
    return 0
