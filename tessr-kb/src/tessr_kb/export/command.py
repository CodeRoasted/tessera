"""`tessr-kb export <view>` (ADR-30.2.8): the policy read, the graph read at one tree, the view cut, then the file
written and its record printed; or, with `--plan`, nothing written and the plan printed (ADR-30.2.5): the shown nodes
per Registry, then every Citation that leaves the view, grouped by the Registry of its target or by its scope, the
groups in descending order of their count, ties by name."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .. import __version__
from ..errors import Refusal
from ..container import required
from . import tessera
from .archive import members, zipped
from .policy import Selection, View, load
from .view import NO_TARGET, Cut, Leaving, Residue, cut

COMMIT = re.compile(r"[0-9a-f]{40}")


def stamp(graph: dict[str, Any], view: View, result: Cut) -> dict[str, Any]:
    """The manifest's stamp: the commit and its own date, the coordinate the graph was read at, the versions, the
    repository's scope and fingerprint, the foreign scopes a kept Citation names, and the view's name and policies.
    Never the view's `include` or `exclude`, nor a digest of the policy file: either names what the view
    withholds; and no time of the export."""
    return {"commit": graph["coordinate"]["commit"], "committed": graph["committed"],
            "configuration": graph["configuration"], "ledger_digest": result.ledger_digest,
            "tessera_version": graph["engine_version"], "exporter_version": __version__, "scope": graph["scope"],
            "project": graph["project"], "slugs": graph["slugs"], "scopes": result.scopes,
            "identity": {"fingerprint": graph["identity"]},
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
    return "".join(f"  {place.root}  {place.path}:{place.line}  {place.literal}\n" for place in places)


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
        out.append(f"residue: {plural(len(answer['residue']), 'withheld file name')} in shown text\n")
        out.append(residue_text([Residue(**place) for place in answer["residue"]]))
    return "".join(out)


def record_text(record: dict[str, Any]) -> str:
    view = record["view"]
    opened = ", ".join(view["open"]) or "none"
    counts = record["counts"]
    return (f"wrote {record['file']}\n  sha256    {record['sha256']}\n  identity  {record['identity']}\n"
            f"  commit    {record['commit']}, committed {record['committed']}\n"
            f"  view      {view['name']}: dangling {view['dangling']}, history "
            f"{str(view['history']).lower()}, open {opened}, withholds {str(view['withholds']).lower()}\n"
            f"  policy    sha256 {record['policy_sha256']}\n"
            f"  counts    {plural(counts['nodes'], 'node')}, {plural(counts['citations'], 'citation')}, "
            f"{counts['text_bytes']} bytes of text\n")


def write(path: Path, data: bytes) -> None:
    """`data` written whole at `path`, by a rename of a file beside it: no reader ever sees half a file."""
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(data)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def export(args: argparse.Namespace) -> int:
    policy_path = Path(args.policy)
    try:
        policy = policy_path.read_bytes()
    except OSError as cause:
        raise Refusal("E-KB-POLICY", args.policy, f"the policy file cannot be read: {cause.strerror}",
                      next="write the view policy file, or name it with --policy") from None
    view = load(policy, args.policy, args.view)
    try:
        graph = tessera.graph(args.tree)
    except tessera.Relayed as relayed:
        if args.json:
            sys.stdout.write(relayed.stdout)
            sys.stderr.write(relayed.stderr)
        else:
            sys.stderr.write(relayed.text())
        return relayed.exit
    commit = graph["coordinate"].get("commit")
    result = cut(graph, Selection.of(view, graph))
    if args.plan:
        answer = plan(view, graph, result)
        sys.stdout.write(json.dumps(answer, sort_keys=True, ensure_ascii=False) + "\n" if args.json
                         else plan_text(answer))
        return 0
    if graph["coordinate"].get("tree") != "commit" or not isinstance(commit, str) or not COMMIT.fullmatch(commit):
        raise Refusal("E-KB-TREE", args.tree, "a knowledge base file is exported at a commit", "a tree that names "
                      "a commit", json.dumps(graph["coordinate"]), "export --tree default, HEAD or a commit")
    if graph["verdict"]["exit"] != 0:
        raise Refusal("E-KB-CHECK", commit, f"tessr check refuses this commit with "
                      f"{plural(graph['verdict']['findings'], 'finding')}, so no file is written",
                      next=f"tessr check --tree {commit}")
    if graph["identity"] is None:
        raise Refusal("E-KB-IDENTITY", commit, "the repository has no fingerprint", next="tessr system identity")
    for scope in view.open:
        if graph["scopes"][scope]["tip"] is None:
            raise Refusal("E-KB-SCOPE", f"view {view.name}: open {scope!r}", "the scope was never fetched, so its "
                          "open citations could never bind", next="tessr system fetch")
    if view.dangling == "block" and result.leaving:
        listed = groups(result.leaving)
        raise Refusal("E-KB-DANGLING", f"view {view.name}",
                      f"{plural(len(result.leaving), 'citation')} leave the view and its policy is block",
                      next=f"run tessr-kb export {view.name} --plan, then include their targets or choose another "
                      "dangling policy", detail=grouped_text(listed), data={"groups": listed})
    if result.residue:
        raise Refusal("E-KB-RESIDUE", f"view {view.name}", f"a withheld file's name stands in shown text, outside "
                      f"every Citation, {plural(len(result.residue), 'time')}",
                      next="rewrite those lines, or widen the view", detail=residue_text(result.residue),
                      data={"residue": [asdict(place) for place in result.residue]})
    files = members(stamp(graph, view, result), required(result.nodes, result.citations), result.registries, result.nodes,
                    result.citations, result.text)
    data = zipped(files)
    out = Path(args.out or f"{view.name}.kb.zip")
    write(out, data)
    record = {"file": str(out), "sha256": hashlib.sha256(data).hexdigest(),
              "identity": hashlib.sha256(files["manifest.json"]).hexdigest(), "commit": commit,
              "configuration": graph["configuration"], "ledger_digest": graph["ledger_digest"],
              "tessera_version": graph["engine_version"], "exporter_version": __version__,
              "committed": graph["committed"],
              "view": stamp(graph, view, result)["view"], "policy_sha256": hashlib.sha256(policy).hexdigest(),
              "counts": json.loads(files["manifest.json"])["counts"]}
    sys.stdout.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n" if args.json
                     else record_text(record))
    return 0
