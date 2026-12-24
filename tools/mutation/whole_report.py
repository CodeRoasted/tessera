"""Reads the campaign's rows: its progress, the table by file, the survivors by function, and what the killers prove.

usage: python3 tools/mutation/whole_report.py --mutants mutants.jsonl --results results.jsonl [--watch]
              [--tree COPY] [--file FILE] [--table | --survivors | --kills | --timeouts | --banned | --unsound | --against]

With no view named it prints the counts and the table. `--watch` prints one line: how many mutants are done, the rate of
the last hour, and the hours left of the first pass at that rate.

The table by file: `drawn` (fallbacks included), `killed`, `survived, all` (every reaching test met by the mutant alone),
`together` (every reaching test met, some only in a group, where another mutant can stop this one's line from running: a
kill may hide there, so it is not a survivor), `survived, part` (some reaching test not met: the budget of its pass
ended, or the test was dropped), `timed out` (a test passed its limit: often a loop, sometimes a machine under load), `unreached` (no passing test of the parallel suite runs the line), `not mapped yet` (whole_run.py), `later` (put off to the second pass), `implied` (a fallback
that had no need to run), `unsound`, `left` (not run yet).

`--survivors` groups them by function, with the source line, the edit, and the share of the reaching tests met: a
survivor of `3/800` says little, one of `800/800` says that no test of the map sees the fault; `+40` after it counts the
tests met only in a group. A `negate`
that survives beside its line's other mutants says more than they do: nothing that a test asserts reads that decision.

What "met" and "reach" leave out: a test that skips counts as met; the tests marked `slow` and the 11 that failed when
the coverage was measured are not in the map, so a survivor may be one that they kill, and an `unreached` one that they
reach.

`--against` compares with the verdicts of earlier campaigns (`replay` in whole_draw.py); a `timeout` is counted apart,
neither a kill nor a survivor.

`--keep tools/mutation` writes the compact form that the repository holds, under 2 MB: `whole-results.tsv.gz`, a row for
each mutant that was judged (its strings escaped as in JSON, `start` and `end` its bytes in the file at the campaign's
commit), and `whole-unreached.txt.gz`, the statements that no test reaches (whole_map.py).

`--kills` prints a JSON object, one criterion a line: {"criterion", "test", "file", "line", "old", "new", "said", "id"}:
one mutant that turned red a test which cites the criterion, on its `# refs:` line or by the `test_ac<n>_` of its name.
It proves that this test can fail, not that the mutant breaks the criterion's own promise. A killer whose test asserts
is preferred to one that crashed. `--kills` ends with the count on the standard error.
"""

from __future__ import annotations

import argparse
import ast
import collections
import gzip
import json
import re
import sys
import time
from pathlib import Path

SURVIVED = ("survived", "together", "budget")


def rows_of(path: Path) -> list[dict]:
    found = []
    for line in path.read_bytes().splitlines() if path.exists() else ():
        try:
            found.append(json.loads(line))
        except ValueError:
            continue  # the line a kill cut short
        if found[-1].get("pass") == 2 and "together" in found[-1]:  # whole_run.py: a group's green, credited to each
            found[-1]["verdict"] = "budget"
    return found


def moment(row: dict) -> float:
    """The row's time in seconds; days of a month, so that a campaign over a month's end counts wrongly for a day."""
    day, _, clock = row["at"].partition(" ")
    hours, minutes, seconds = map(int, clock.split(":"))
    return ((int(day) * 24 + hours) * 60 + minutes) * 60 + seconds


def watch(mutants: list[dict], rows: list[dict], last: dict[str, dict]) -> None:
    primary = [m for m in mutants if not m["after"]]
    done = sum(m["id"] in last for m in primary)
    now = moment({"at": time.strftime("%d %H:%M:%S", time.gmtime())})
    recent = {row["id"] for row in rows if "id" in row and row.get("pass", 1) == 1 and now - moment(row) < 3600}
    first = min((moment(row) for row in rows), default=now)
    names = {m["id"] for m in primary}
    rate = len(recent & names) / max(1 / 60, min(3600, now - first) / 3600)
    counts = collections.Counter(row["verdict"] for row in last.values())
    second = sum(1 for row in last.values() if row.get("pass") == 2)
    print(f"{done} of {len(primary)} drawn mutants done ({100 * done / max(1, len(primary)):.1f} %), {len(last)} with "
          f"fallbacks; {rate:.0f} an hour over the last hour; {(len(primary) - done) / max(rate, 0.1):.1f} h left of the "
          f"first pass; {second} settled by the second; last row {rows[-1]['at'] if rows else 'none'}")
    print("  " + ", ".join(f"{verdict} {count}" for verdict, count in counts.most_common()))


def table(mutants: list[dict], last: dict[str, dict]) -> None:
    by = collections.defaultdict(collections.Counter)
    order = []
    for m in mutants:
        if m["file"] not in by:
            order.append(m["file"])
        for name in (m["file"], "All"):
            by[name]["drawn"] += 1
            by[name][last[m["id"]]["verdict"] if m["id"] in last else "left"] += 1
    print("| File | drawn | killed | survived, all | together | survived, part | timed out | unreached | not mapped yet | later | implied | unsound | left |")
    print("|---|" + "--:|" * 12)
    for name in [*order, "All"]:
        row = by[name]
        cells = [row[key] for key in ("drawn", "killed", "survived", "together", "budget", "timeout", "unreached", "unmapped", "later",
                                      "implied", "unsound", "left")]
        print(f"| `{name}` | " + " | ".join(map(str, cells)) + " |")


def survivors(mutants: list[dict], last: dict[str, dict], tree: Path, verdicts=SURVIVED) -> None:
    texts: dict[str, list[str]] = {}
    by = collections.defaultdict(list)
    for m in mutants:
        if last.get(m["id"], {}).get("verdict") in verdicts:
            by[m["file"], m["function"]].append(m)
    for (name, function), group in by.items():
        if name not in texts:
            texts[name] = (tree / "src/tessr" / name).read_text("utf-8").splitlines()
        print(f"\n{name} {function or '<module>'}")
        for m in sorted(group, key=lambda m: m["line"]):
            row = last[m["id"]]
            old, new = " ".join(m["old"].split())[:90], " ".join(m["new"].split())[:90]
            beside = f"+{row['company']}" if row.get("company") else ""
            met = f"{row['verdict']} {row.get('met', 0)}{beside}/{row.get('reach', 0)}" if "by" not in row else row["by"]
            print(f"  {m['line']}: {texts[name][m['line'] - 1].strip()[:110]}")
            print(f"      {m['id']} {m['kind']}{' (fallback)' if m['after'] else ''}, {met}: {old} -> {new}")


def cited(tree: Path, test: str) -> set[int]:
    """The criteria that the test names, on its `# refs:` line or in its name."""
    path, _, name = test.partition("::")
    name = name.rpartition("::")[2].partition("[")[0]
    found = {int(n) for n in re.findall(r"ac(\d+)[a-z]?_", re.match(r"test_((?:ac\d+[a-z]?_)*)", name)[1])} \
        if name.startswith("test_") else set()
    text = cited.texts.setdefault(path, (tree / path).read_text("utf-8")) if (tree / path).is_file() else ""
    if path not in cited.trees and text:
        cited.trees[path] = {node.name: node for node in ast.walk(ast.parse(text)) if isinstance(node, ast.FunctionDef)}
    node = cited.trees.get(path, {}).get(name)
    if node is not None:
        for line in text.splitlines()[node.lineno - 1:node.body[0].lineno]:
            if re.match(r"\s+# refs:", line):
                found |= {int(n) for n in re.findall(r"AC-(\d+)", line)}
    return found


cited.texts, cited.trees = {}, {}


def kills(mutants: list[dict], last: dict[str, dict], tree: Path) -> None:
    best: dict[int, tuple] = {}
    for m in mutants:
        row = last.get(m["id"], {})
        if row.get("verdict") != "killed" or not row.get("by"):
            continue
        said = row.get("said", "")
        crash = not said.startswith(("assert", "AssertionError")) or "INTERNAL" in said or "Traceback" in said
        for criterion in cited(tree, row["by"]):
            rank = crash, row.get("when") != "call", bool(m["after"]), len(m["old"])
            if criterion not in best or rank < best[criterion][0]:
                best[criterion] = rank, m, row
    for criterion, (_, m, row) in sorted(best.items()):
        print(json.dumps({"criterion": f"AC-{criterion}", "test": row["by"], "file": f"src/tessr/{m['file']}",
                          "line": m["line"], "old": m["old"], "new": m["new"], "said": row.get("said", ""),
                          "id": m["id"]}, ensure_ascii=False))
    print(f"{len(best)} criteria have a test seen red by a mutant", file=sys.stderr)


def against(mutants: list[dict], last: dict[str, dict]) -> None:
    """Replayed mutants: what the earlier campaign said, and what this one says."""
    counts = collections.Counter()
    for m in mutants:
        row = last.get(m["id"], {"verdict": "not run"})
        now = {"budget": "survived", "together": "survived"}.get(row["verdict"], row["verdict"])
        counts[m["known"], row["verdict"]] += 1
        if now != {"equivalent": "survived"}.get(m["known"], m["known"]):
            print(f"{m['id']} {m['from']} {m['file']}:{m['line']} {m['kind']}: known {m['known']} ({m['said'][:80]}), now "
                  f"{row['verdict']}, {row.get('met')}/{row.get('reach')} {row.get('by', '')} {row.get('said', '')[:120]}")
    for (known, now), count in sorted(counts.items()):
        print(f"known {known}, now {now}: {count}")


def keep(mutants: list[dict], last: dict[str, dict], unreached: Path, folder: Path) -> int:
    """The compact form for the repository: what is needed to read a verdict or to run the mutant again."""
    columns = ("id", "file", "line", "function", "kind", "start", "end", "new", "verdict", "met", "company", "reach", "by")
    rows = ["\t".join(columns)]
    for m in mutants:
        row = last.get(m["id"])
        if row is None or row["verdict"] in ("implied", "unmapped"):
            continue
        merged = m | {key: row.get(key, "") for key in columns[8:]}
        rows.append("\t".join(json.dumps(merged[key], ensure_ascii=False)[1:-1] if isinstance(merged[key], str)
                              else str(merged[key]) for key in columns))
    size = 0
    for name, text in (("whole-results.tsv.gz", "\n".join(rows) + "\n"),
                       ("whole-unreached.txt.gz", unreached.read_text("utf-8"))):
        data = gzip.compress(text.encode("utf-8"), 9, mtime=0)
        size += len(data)
        if size > 2_000_000:
            print(f"{name}: {size} bytes in all, over 2 MB: not written", file=sys.stderr)
            return 1
        (folder / name).write_bytes(data)
    print(f"{len(rows) - 1} verdicts, {size} bytes in {folder}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mutants", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--tree", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--file", help="this file of src/tessr alone")
    for view in ("watch", "table", "survivors", "kills", "timeouts", "banned", "unsound", "against"):
        parser.add_argument(f"--{view}", action="store_true")
    parser.add_argument("--keep", type=Path, metavar="FOLDER", help="write the compact form there")
    args = parser.parse_args()
    mutants = [json.loads(line) for line in args.mutants.read_text("utf-8").splitlines()]
    rows = rows_of(args.results)
    known = {m["id"] for m in mutants}
    last = {row["id"]: row for row in rows if row.get("id") in known}
    if args.file:
        mutants = [m for m in mutants if m["file"] == args.file]
    if args.keep:
        return keep(mutants, last, args.results.parent / "whole_unreached.txt", args.keep)
    if args.against:
        against(mutants, last)
    elif args.watch:
        watch(mutants, rows, last)
    elif args.survivors:
        survivors(mutants, last, args.tree)
    elif args.timeouts:
        survivors(mutants, last, args.tree, ("timeout",))
    elif args.unsound:
        for row in last.values():
            if row["verdict"] == "unsound":
                print(f"{row['id']} {row['file']}:{row['line']} {row['kind']}: {row.get('said', '')}")
    elif args.banned:
        for row in rows:
            if "banned" in row or "note" in row:
                print(json.dumps(row, ensure_ascii=False))
    elif args.kills:
        kills(mutants, last, args.tree)
    else:
        if not args.table:
            watch(mutants, rows, last)
        table(mutants, last)
    return 0


if __name__ == "__main__":
    sys.exit(main())
