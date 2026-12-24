"""Reads the campaign's rows: its progress, the table by file, the survivors by function, and what the killers prove.

usage: python3 tools/mutation/whole_report.py --mutants mutants.jsonl --results results.jsonl [--watch]
              [--tree COPY] [--file FILE] [--table | --survivors | --kills | --timeouts | --banned | --unsound | --against]
              [--keep FOLDER | --restore FOLDER]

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

A race can hide a kill. A test that is red on a mutant only on some runs may have been green when it counted. The second
pass runs the telling tests twice more before it writes `survived`; the first pass ran each once, and so did a mutant of
the second whose last missing test was red in a group and green alone, the likeliest race. A survivor proves that the
mutant, alone, was green under each test that the map gives for its line, and no more: it may be equivalent too.

`--against` compares with the verdicts of earlier campaigns (`replay` in whole_draw.py); a `timeout` is counted apart,
neither a kill nor a survivor.

`--keep tools/mutation` writes the compact form that the repository holds, under 2 MB. Each file is gzip written in
base64, since no file of `tools/` may hold the CR byte that compressed bytes hold by chance (AC-186);
`base64 -d FILE.gz.b64 | gunzip` reads one:
- `whole-results.tsv.gz.b64`: a row for each mutant that has a verdict, its strings escaped as in JSON; `start` and `end`
  are its bytes in the file at the campaign's commit; `ran` and `beside` the tests it met alone and in a group, as
  numbers and spans of numbers in `whole-tests.json.gz.b64`;
- `whole-tests.json.gz.b64`: the campaign's `commit`, the names of the map's `tests` in their order, those `banned` and
  why, and those `trusted` (whole_run.py);
- `whole-ids.txt.gz.b64`: the id of every mutant drawn, in their order; `whole-settled.jsonl.gz.b64`: what the draw leaves out;
- `whole-unreached.txt.gz.b64`: the statements that no test reaches (whole_map.py).

To go on with the campaign on another machine:
1. two worktrees of the commit, detached (a copy for each worker), and a `slot` on the PATH (whole_run.py);
2. the draw: `base64 -d whole-settled.jsonl.gz.b64 | gunzip > whole-settled.jsonl`, then `whole_draw.py --tree COPY --settled whole-settled.jsonl --lean
   doors/,config/,kb/ --out mutants.jsonl`. It draws 36,220 mutants, then leaves 2,181 out, one mutant a statement being
   kept in those three domains, the least dangerous ones, so that the first pass ends in its hours: 34,039. Their ids
   must be those of `whole-ids.txt.gz.b64`;
3. the map, about 5 hours of 4 processors: the suite under whole_lines.py, whose opening says how, then `whole_map.py share`
   and `whole_map.py build`;
4. `whole_report.py --mutants mutants.jsonl --results results.jsonl --restore tools/mutation` writes the rows again and,
   beside them, the names of the tests they number, so that they hold with a map made elsewhere;
5. `whole_run.py` with these files: it goes on with what has no row, then with the second pass.

`--kills` prints a JSON object, one criterion a line: {"criterion", "test", "file", "line", "old", "new", "said", "id"}:
one mutant that turned red a test which cites the criterion, on its `# refs:` line or by the `test_ac<n>_` of its name.
It proves that this test can fail, not that the mutant breaks the criterion's own promise. A killer whose test asserts
is preferred to one that crashed. `--kills` ends with the count on the standard error.
"""

from __future__ import annotations

import argparse
import base64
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


COLUMNS = ("id", "file", "line", "function", "kind", "start", "end", "new", "verdict", "pass", "met", "company", "reach",
           "by", "when", "ran", "beside")
COMMIT = "1c8aa0b80384634030efd7f29163f3983e4181d1"
"""The tree that the campaign of 2026-12-23 mutated and mapped."""


def spans(numbers: set[int]) -> str:
    """`3,7-9` for 3, 7, 8 and 9."""
    found: list[list[int]] = []
    for number in sorted(numbers):
        if found and found[-1][1] == number - 1:
            found[-1][1] = number
        else:
            found.append([number, number])
    return ",".join(str(first) if first == last else f"{first}-{last}" for first, last in found)


def numbers(text: str) -> list[int]:
    found = []
    for part in text.split(",") if text else ():
        first, _, last = part.partition("-")
        found += range(int(first), int(last or first) + 1)
    return found


def keep(mutants: list[dict], rows: list[dict], last: dict[str, dict], results: Path, folder: Path) -> int:
    """The compact form for the repository: what is needed to read a verdict, or to go on elsewhere."""
    maps = {path.stem: json.loads(path.read_text("utf-8")) for path in Path(f"{results}.maps").glob("*.json")}
    stamp = next((row["map"] for row in reversed(rows) if row.get("map") in maps), "")
    at = {test: number for number, test in enumerate(maps.get(stamp, ()))}
    met = {name: collections.defaultdict(set) for name in ("ran", "beside")}
    for row in rows:
        for name in met if not ("together" in row and row.get("pass") == 2) else ():
            met[name][row.get("id")] |= {at[maps[row["map"]][number]] for number in row.get(name, ())
                                         if row.get("map") in maps and maps[row["map"]][number] in at}
    lines = ["\t".join(COLUMNS)]
    for m in mutants:
        row = last.get(m["id"])
        if row is None or row["verdict"] in ("implied", "unmapped") or row["verdict"] == "unreached" and row["map"] != stamp:
            continue
        merged = m | {key: row.get(key, "") for key in COLUMNS[8:15]}
        merged |= {"ran": spans(met["ran"][m["id"]]), "beside": spans(met["beside"][m["id"]] - met["ran"][m["id"]])}
        lines.append("\t".join(json.dumps(merged[key], ensure_ascii=False)[1:-1] if isinstance(merged[key], str)
                               else str(merged[key]) for key in COLUMNS))
    tests = {"commit": COMMIT, "map": stamp, "tests": maps.get(stamp, []),
             "banned": {row["banned"]: row.get("said", "") for row in rows if "banned" in row},
             "trusted": [[row["trusted"], row["in"]] for row in rows if "trusted" in row]}
    texts = {"whole-results.tsv.gz.b64": "\n".join(lines) + "\n", "whole-tests.json.gz.b64": json.dumps(tests, indent=0),
             "whole-ids.txt.gz.b64": "".join(f"{m['id']}\n" for m in mutants)}
    for name, source in (("whole-settled.jsonl.gz.b64", "settled.jsonl"), ("whole-unreached.txt.gz.b64", "whole_unreached.txt")):
        if (results.parent / source).exists():
            texts[name] = (results.parent / source).read_text("utf-8")
    packed = {name: base64.encodebytes(gzip.compress(text.encode("utf-8"), 9, mtime=0)) for name, text in texts.items()}
    size = sum(map(len, packed.values()))
    if size > 2_000_000:
        print(f"{size} bytes in all, over 2 MB: nothing written", file=sys.stderr)
        return 1
    for name, data in packed.items():
        (folder / name).write_bytes(data)
    print(f"{len(lines) - 1} verdicts, {size} bytes in {folder}")
    return 0


def unpacked(path: Path) -> bytes:
    return gzip.decompress(base64.decodebytes(path.read_bytes()))


def restore(folder: Path, results: Path) -> int:
    """The rows again, from the compact form; never over a file that stands."""
    tests = json.loads(unpacked(folder / "whole-tests.json.gz.b64"))
    lines = unpacked(folder / "whole-results.tsv.gz.b64").decode("utf-8").splitlines()
    clock = {"at": time.strftime("%d %H:%M:%S", time.gmtime())}
    found = [{"banned": test, "said": why} | clock for test, why in tests["banned"].items()]
    found += [{"trusted": test, "in": place} | clock for test, place in tests["trusted"]]
    for line in lines[1:]:
        cells = dict(zip(COLUMNS, line.split("\t")))
        row = {key: json.loads(f'"{cells[key]}"') for key in ("id", "file", "function", "kind", "new", "verdict", "by", "when")}
        row |= {key: int(cells[key]) for key in ("line", "pass", "met", "company", "reach") if cells[key]}
        row |= {key: numbers(cells[key]) for key in ("ran", "beside")}
        found.append({key: value for key, value in row.items() if value != "" and key != "new"} | {"map": tests["map"]} | clock)
    with results.open("x", encoding="utf-8") as out:
        out.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in found)
    names = Path(f"{results}.maps")
    names.mkdir(exist_ok=True)
    (names / f"{tests['map']}.json").write_text(json.dumps(tests["tests"]), "utf-8")
    print(f"{len(lines) - 1} verdicts in {results}, of the tree {tests['commit']}")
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
    parser.add_argument("--restore", type=Path, metavar="FOLDER", help="write the results again from the compact form")
    args = parser.parse_args()
    if args.restore:
        return restore(args.restore, args.results)
    mutants = [json.loads(line) for line in args.mutants.read_text("utf-8").splitlines()]
    rows = rows_of(args.results)
    known = {m["id"] for m in mutants}
    last = {row["id"]: row for row in rows if row.get("id") in known}
    if args.file:
        mutants = [m for m in mutants if m["file"] == args.file]
    if args.keep:
        return keep(mutants, rows, last, args.results, args.keep)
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
