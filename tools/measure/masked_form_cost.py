#!/usr/bin/env python3
"""The measure-first count of the move walk's masked form (UG-9.2): what it would parse over a clone's first-parent
history, before that form exists, run against the package named by `--src`.

    python3 tools/measure/masked_form_cost.py <clone> --src <tessr/src> --out <json> [--repeat 5]

Two counts. **check**: one cold `check --tree default`, the clone's derived index deleted first, each call of
`history.apply_step` observed, never changed: the walk runs only for a row absent from its recorded locator, so this
is what the masked form would cost that check. **bound**: an upper bound over the whole first-parent history of each
directory registry's storage path as `HEAD` declares it (the walk's own `log_steps`), every deleted candidate path
ending in `.md` taken as a row the step moves, whether or not a ledger row tracks it.

A step **would parse** for a row when the row's path ends in `.md`, the step adds at least one candidate, and no
candidate equals the row's blob under the canonical form (raw ids first, then canonical ids, as the walk compares
them): the masked form is then read for the row's blob and every candidate's. A blob is **parsed** once per walk
(masked ids are memoised by blob id) when it is valid UTF-8, holds no NUL and holds `](` or `]:`; any other blob is
its own masked form, or has none, without a parse. Recorded per count: the steps walked, the steps that read blobs,
the steps that would parse and the rows they would parse for, the distinct blobs asked for and those parsed, the
bytes parsed, and the wall time of `markdown.written_links` over the parsed blobs' canonical bytes (read with the
table extension), timed apart from the walk, `--repeat` times, its minimum and median."""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import sys
import time
from pathlib import Path


class Counter:
    """One count's steps and the blobs its parsing steps ask for."""

    def __init__(self):
        self.counts = {"steps": 0, "steps_reading_blobs": 0, "steps_parsing": 0, "rows_parsing": 0}
        self.asked: set[str] = set()

    def step(self, moving: list[tuple[str, str]], added: dict[str, str], candidates: list[str], canonical) -> None:
        """`moving`: (path before the step, blob) of each row the step moves."""
        self.counts["steps"] += 1
        if not any(added[path] != blob for _, blob in moving for path in candidates):
            return
        self.counts["steps_reading_blobs"] += 1
        ids = canonical.ids(sorted({*(blob for _, blob in moving), *(added[path] for path in candidates)}))
        parsing = [blob for path, blob in moving if path.endswith(".md") and candidates
                   and not any(ids[added[candidate]] == ids[blob] for candidate in candidates)]
        if parsing:
            self.counts["steps_parsing"] += 1
            self.counts["rows_parsing"] += len(parsing)
            self.asked.update(parsing)
            self.asked.update(added[path] for path in candidates)

    def result(self, git, repeat: int) -> dict:
        from tessr.documents.markdown import canonical_body, parse, written_links

        found = git.read_objects(sorted(self.asked))
        parsed: list[bytes] = []
        for blob in sorted(self.asked):
            data = canonical_body(found[blob][1])
            if b"\0" in data or (b"](" not in data and b"]:" not in data):
                continue
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            parsed.append(data)
        timings = []
        for _ in range(repeat):
            started = time.perf_counter()
            for data in parsed:
                written_links(parse(data, tables=True))
            timings.append((time.perf_counter() - started) * 1000)
        return {**self.counts, "blobs_asked": len(self.asked), "blobs_parsed": len(parsed),
                "bytes_parsed": sum(len(data) for data in parsed),
                "written_links_ms_min": round(min(timings), 3) if timings else None,
                "written_links_ms_median": round(statistics.median(timings), 3) if timings else None}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clone", type=Path)
    parser.add_argument("--src", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repeat", type=int, default=5)
    args = parser.parse_args()
    sys.path.insert(0, str(args.src.resolve()))
    from tessr.engine.service import Service
    from tessr.registries import history

    checked = Counter()
    real_step = history.apply_step

    def observed(tracks, step, is_candidate, canonical):
        locators = set(tracks)
        candidates = [path for path in step.added if is_candidate(path) and path not in locators]
        moving = [(track.current, step.deleted[track.current]) for locator, track in tracks.items()
                  if locator not in step.added and track.current is not None and track.current in step.deleted]
        checked.step(moving, step.added, candidates, canonical)
        real_step(tracks, step, is_candidate, canonical)

    clone = args.clone.resolve()
    shutil.rmtree(clone / ".git" / "tessera" / "index", ignore_errors=True)
    service = Service(clone)
    history.apply_step = observed
    try:
        started = time.perf_counter()
        outcome = service.check("default", False, None)
        check_ms = (time.perf_counter() - started) * 1000
    finally:
        history.apply_step = real_step
    head = service.git.resolve("HEAD")
    bound = Counter()
    canonical = history.CanonicalIds(service.git)
    for registry in service.desired().registries.values():
        if registry.is_file:
            continue
        for _, _, step in history.log_steps(service.git, head, (registry.path,)):
            candidates = [path for path in step.added if registry.is_candidate(path)]
            moving = [(path, blob) for path, blob in step.deleted.items()
                      if registry.is_candidate(path) and path not in step.added]
            bound.step(moving, step.added, candidates, canonical)
    result = {"clone": str(args.clone), "head": head, "repeat": args.repeat, "check_ms": round(check_ms),
              "check_errors": len(outcome.get("errors", [])), "check": checked.result(service.git, args.repeat),
              "bound": bound.result(service.git, args.repeat)}
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", "utf-8")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
