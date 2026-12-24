#!/usr/bin/env python3
"""A generated search over what a team does with tessr: several clones, git history, and faults.

    python3 tools/measure/team_search.py --seed 1 --minutes 60 --log DIR     search for an hour
    python3 tools/measure/team_search.py --replay 1:17 --no-shrink           one case again
    python3 tools/measure/team_search.py --replay DIR/1-17.small.json        its shrunk steps again

Each case is drawn from the printed seed `<seed>:<case>` alone and runs in a throwaway folder, on Linux, with this
tree's `src` or the one `--src` names. A case starts from one of 8 ready teams of 2 or 3 clones and a bare remote. After
each command the bookkeeping of `team_oracle.py`, which calls no function of tessr, asserts: 1 no number is given twice
and none reported is lost; 2 no line a user wrote is lost or moved; 3 every citation still means what its writer meant,
or `check` refuses it; 4 after a fault work goes on within 5 `next:` lines; 5 one tree has one verdict, in every clone,
warm or cold, staged or committed; 6 no traceback, no E-ENGINE-INTERNAL, no command above 30 s. A failure is shrunk and
its steps are printed; `--log` keeps its transcript. The last lines count the steps that happened, the faults that hit,
and each excuse used, with the record or the known defect it stands on. The full-disk fault needs the right to mount;
without it a shim stands in. The search is no part of the test suite.

`--plant` proves that each assertion can fail. The option after each name keeps the proof short:

    1 --plant twice --seed 7                       2 --plant lost-line --seed 9 --only mint_draft,sync,shift_fix,cite
    3 --plant silent-citation --seed 8 --faults 0 --only section_insert=20,commit=20,cite=20,check=15,land
    4 --plant stuck --seed 8 --faults 0.7 --only mint=10,sync,check,commit,cite,adopt
    5 --plant warm --seed 8 --length 4 6 --faults 0 --only compare=6,section_insert=10,cite=10
    6 --plant crash --seed 7

A seed names one case only while the generator stands: a change to `team_steps.py` draws other cases. The replays above
are for the commit that printed them.

What it does not see:
- Defect 8 of EPIC.md never came up in 122 blocks of twin lines. A twin line that goes wrong, by naming another
  section, is excused and not reported; one that names no section at all is reported.
- `.tessera/registries.toml` is not compared: a line that a command loses there is not seen.
- An id swapped for another in plain prose is not seen: assertion 2 reads the lines with their ids aside.

When a defect is repaired, take its excuse out, or its return stays silent: at most it is counted in the last
lines. Each excuse, and where it stands:
- defect 7, a relink not committed: `Oracle.citations` in team_oracle.py, `Team.commit_judged` in team_steps.py
- defect 8, twin lines: `Oracle.citations` and `Oracle.rewritten` in team_oracle.py
- EPIC question 6, a draft's address: `Oracle.citations` and `Oracle.rewritten` in team_oracle.py
- a full disk answers E-ENGINE-INTERNAL: `Oracle.sound` in team_oracle.py
- D1 to D6 of kleio/search-main, `--changed` passes what `check` refuses: `Team.commit_judged` in team_steps.py
- a short write leaves a cut file, which ends the case: `Team.run` in team_steps.py
- `relink_next`, a `next:` line that relinks a number to another document: `Team.choices` in team_steps.py
- a purge not fetched, whose `next:` line does not say to fetch: `Team.goes_on` in team_steps.py
- a reset, a clear, a purge or a registry move after a purge is not run: `Team.do_clear`, `Team.steps` in team_steps.py
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
import traceback
from collections import Counter
from pathlib import Path

from team_oracle import Broken, Known
from team_steps import WEIGHTS, Team, draw_case, setting_case

ENGINE = '''
if "tessr.engine.engine" in _a:
    import json as _json, os as _os
'''
PLANTS = {
    # 1: the read-back is ignored, so a push that lost counts as won
    "twice": '''
    from tessr.registries.allocator import Allocator, WON
    Allocator._verdicts = lambda self, writes, heads, written: {k: WON for k in writes}
''',
    # 2: a write of a document of more than two lines loses its last one
    "lost-line": '''
    from tessr.engine import service as _sv
    def _dropping(write):
        def writes(path, data, *a, **k):
            lines = data.split(b"\\n")
            if str(path).endswith(".md") and sum(map(bool, lines)) > 2:
                del lines[max(at for at, line in enumerate(lines) if line)]
            return write(path, b"\\n".join(lines), *a, **k)
        return writes
    _sv.write_atomic, _sv._write_new = _dropping(_sv.write_atomic), _dropping(_sv._write_new)
''',
    # 3: the check forgets a citation whose section moved
    "silent-citation": '''
    from tessr.engine import service as _sv
    _dumps = _json.dumps
    def _quiet(value, *a, **k):
        if isinstance(value, dict) and "arms_run" in value and value.get("errors"):
            value = {**value, "errors": [e for e in value["errors"]
                                         if (e if isinstance(e, dict) else e.to_json())["code"]
                                         not in ("E-CITE-STALE", "E-CITE-IDENTITY")]}
        return _dumps(value, *a, **k)
    _json.dumps = _quiet
''',
    # 4: an engine that starts after one was killed refuses every mint, and its next: line goes round
    "stuck": '''
    import atexit as _atexit
    _mark = _os.path.join(_a[_a.index("--repo") + 1], ".git/planted")
    if _os.path.exists(_mark):
        from tessr.engine import service as _sv
        from tessr.foundation.errors import fail
        def _refuse(self, requests):
            return [fail("E-ALLOC-CONTENTION", "engine.json", "planted", "none", "one", "tessr status")] * len(requests)
        _sv.Service.mint = _refuse
    open(_mark, "w").close()
    _atexit.register(lambda: _os.path.exists(_mark) and _os.unlink(_mark))
''',
    # 5: a warm engine leaves a finding out
    "warm": '''
    _seen, _dumps = set(), _json.dumps
    def _warm(value, *a, **k):
        if isinstance(value, dict) and "arms_run" in value:
            if _seen and value.get("errors"): value = {**value, "errors": value["errors"][1:]}
            _seen.add(1)
        return _dumps(value, *a, **k)
    _json.dumps = _warm
''',
    # 6: a crash where a document has a third section
    "crash": '''
    from tessr.documents import markdown as _md
    from tessr.engine import service as _sv
    _sy = _sv.Service.sync
    def _crash(self, *a, **k):
        raise RuntimeError("planted")
    _sv.Service.sync = _crash
''',
}


def signature(broken: Broken) -> tuple[int, str]:
    return broken.rule, broken.kind


READY: dict[int, Team] = {}


def ready(number: int, scratch: Path, src: Path | None) -> Team:
    """The team of a setting, built once for this process by the build under test, with no plant."""
    if number not in READY:
        team = Team(setting_case(number), scratch / f"setting-{number}", src=src)
        team.prepare()
        READY[number] = team
    return READY[number]


def play(case: dict, scratch: Path, plant: str = "", src: Path | None = None, keep: bool = False):
    """(what broke or None, the team as it ended, the traceback of the search's own failure or '')."""
    team, broken, failed = None, None, ""
    root = scratch / f"case-{case['seed'].replace(':', '-')}"
    try:
        team = Team(case, root, ENGINE + PLANTS[plant] if plant else "", src, ready(case["setting"], scratch, src))
        team.play()
    except Broken as said:
        broken = said
    except Known as said:
        team.notes[f"ended at a known defect: {said}"] += 1
    except Exception:
        failed = traceback.format_exc()
    finally:
        if team:
            team.world.close(keep)
    return broken, team, failed


def shrink(case: dict, wanted: tuple[int, str], scratch: Path, plant: str, src: Path | None, seconds: float) -> dict:
    """The fewest steps found, within `seconds`, that still break the same assertion in the same way."""
    end = time.monotonic() + seconds

    def breaks(steps: list[dict]) -> bool:
        broken, _, _ = play({**case, "steps": steps}, scratch, plant, src)
        return broken is not None and signature(broken) == wanted

    steps, size = case["steps"], max(1, len(case["steps"]) // 2)
    while size and time.monotonic() < end:
        at, cut = 0, False
        while at < len(steps) and time.monotonic() < end:
            fewer = steps[:at] + steps[at + size:]
            if fewer and breaks(fewer):
                steps, cut = fewer, True
            else:
                at += size
        if size == 1 and not cut:
            break
        size = max(1, size // 2) if not cut or size > 1 else 1
    for at, step in enumerate(steps):
        if step.get("fault") and time.monotonic() < end:
            fewer = [*steps[:at], {name: held for name, held in step.items() if name != "fault"}, *steps[at + 1:]]
            if breaks(fewer):
                steps = fewer
    return {**case, "steps": steps}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--first", type=int, default=0, help="the first case")
    parser.add_argument("--cases", type=int, default=1_000_000)
    parser.add_argument("--minutes", type=float, default=0.0, help="begin no case after this many minutes")
    parser.add_argument("--length", type=int, nargs=2, default=(14, 26), help="fewest and most steps of a case; about 1 case in 7 is three times as long")
    parser.add_argument("--faults", type=float, default=0.3, help="the share of tessr steps a fault falls on")
    parser.add_argument("--only", default="", help="comma-separated steps to draw from; each may end in =<weight>")
    parser.add_argument("--replay", help="<seed>:<case>, or a file of steps that --steps wrote")
    parser.add_argument("--no-shrink", action="store_true")
    parser.add_argument("--shrink-seconds", type=float, default=900.0)
    parser.add_argument("--plant", choices=sorted(PLANTS), default="")
    parser.add_argument("--src", type=Path, help="another tree's src to test")
    parser.add_argument("--scratch", type=Path, default=Path(tempfile.gettempdir()) / "tessera-team-search",
                        help="where the throwaway folders go")
    parser.add_argument("--log", type=Path, help="a folder for one transcript and one file of steps per failure")
    parser.add_argument("--keep", action="store_true", help="leave the last case's folder")
    asked = parser.parse_args()
    weights = dict(WEIGHTS)
    if asked.only:
        named = [part.partition("=") for part in asked.only.split(",")]
        weights = {name: float(weight or WEIGHTS[name]) for name, _, weight in named}
    if asked.replay and Path(asked.replay).is_file():
        cases = [json.loads(Path(asked.replay).read_text())]
    else:
        seed, _, one = (asked.replay or f"{asked.seed}:").partition(":")
        numbers = [int(one)] if one else range(asked.first, asked.first + asked.cases)
        cases = (draw_case(f"{seed}:{number}", tuple(asked.length), asked.faults, weights) for number in numbers)
    end = time.monotonic() + asked.minutes * 60 if asked.minutes else float("inf")
    done, hits, planned, notes, counts, limits = (Counter() for _ in range(6))
    ran = failures = own = 0
    began = time.monotonic()
    groups = asked.log / "groups.json" if asked.log else None
    seen: Counter = Counter(json.loads(groups.read_text()) if groups and groups.exists() else {})
    for case in cases:
        if time.monotonic() > end:
            break
        t = time.monotonic()
        broken, team, failed = play(case, asked.scratch, asked.plant, asked.src, asked.keep)
        ran += 1
        if team:
            for total, part in ((done, team.done), (hits, team.hits), (planned, team.planned), (notes, team.notes),
                                (counts, team.oracle.counts), (limits, team.oracle.limits)):
                total.update(part)
        said = {"case": case["seed"], "steps": len(case["steps"]), "done": team.at if team else 0,
                "commands": team.oracle.counts["commands"] if team else 0, "seconds": round(time.monotonic() - t, 1),
                "in tessr": round(team.world.spent, 1) if team else 0}
        if failed:
            own += 1
            said["search failed"] = failed.strip().splitlines()[-3:]
        if broken:
            failures += 1
            said |= {"rule": broken.rule, "kind": broken.kind, "detail": broken.detail[:1500]}
        print(json.dumps(said, ensure_ascii=False), flush=True)
        if asked.log and (failed or broken):
            asked.log.mkdir(parents=True, exist_ok=True)
            name = asked.log / case["seed"].replace(":", "-")
            Path(f"{name}.txt").write_text("\n".join(team.world.log if team else []) + "\n" + (failed or str(broken)),
                                           errors="replace")
        if broken and not asked.no_shrink:
            group = "{} {}".format(*signature(broken))
            seen[group] += 1
            if asked.log:
                (asked.log / "groups.json").write_text(json.dumps(seen, indent=1))
            if seen[group] > 2:
                continue
            small = shrink({**case, "steps": case["steps"][:team.at + 1]}, signature(broken), asked.scratch,
                           asked.plant, asked.src, asked.shrink_seconds)
            again, team, _ = play(small, asked.scratch, asked.plant, asked.src)
            print(f"shrunk to {len(small['steps'])} steps, which {'break it again' if again else 'did NOT break it'}: "
                  f"{again}\n" + "\n".join(f"  {step}" for step in small["steps"]), flush=True)
            script = "\n".join(team.world.log if team else [])
            if asked.log:
                Path(f"{name}.small.json").write_text(json.dumps(small, indent=1))
                Path(f"{name}.small.txt").write_text(f"{script}\n{again}", errors="replace")
            else:
                print(script)
    print(f"ran {ran} cases in {(time.monotonic() - began) / 60:.1f} min: {failures} broken, {own} failures of the "
          f"search itself")
    for title, table in (("steps", done), ("faults planned", planned), ("faults that hit", hits), ("judged", counts),
                         ("wrong citations a record allows", limits), ("notes", notes)):
        print(f"{title}: " + (", ".join(f"{name} {count}" for name, count in table.most_common()) or "none"))
    return 1 if failures or own else 0


if __name__ == "__main__":
    sys.exit(main())
