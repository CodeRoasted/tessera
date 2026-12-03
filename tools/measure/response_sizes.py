#!/usr/bin/env python3
"""Gate G8: the unbounded response sizes of `brief`, `citers` and `check --tree default` on this repository.

Usage: python3 tools/measure/response_sizes.py <scratch-dir> [--commit REV] [--bound BYTES] [--json <path>]

The commit (default: the default branch's tip) is checked out, detached and clean, as a linked worktree under
<scratch-dir> (created, must not exist), and that checkout's own engine answers every request, so the engine
measured is the commit's. Every number 1..counter (the ledger as last fetched) of every declared registry
is briefed and its citers listed; `check --tree default` runs once. A refused number is recorded as its
registry and number, never as an id: an id that was never allocated is a citation `check` refuses. A size is the byte length of the engine's response body, which is the
canonical JSON of the payload (sorted keys, no spaces, UTF-8). The linked worktree is removed at the end.
"""

import argparse
import datetime
import json
import math
import os
import subprocess
import sys
from pathlib import Path

BOUND = 65536


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def nearest_rank(values, fraction):
    return values[max(math.ceil(fraction * len(values)) - 1, 0)]


def distribution(sizes, bound):
    ordered = sorted(sizes)
    over = sum(1 for size in ordered if size > bound)
    return {"count": len(ordered), "min": ordered[0], "median": nearest_rank(ordered, 0.5),
            "p95": nearest_rank(ordered, 0.95), "max": ordered[-1], "over_bound": over,
            "fraction_over_bound": over / len(ordered)}


def bounded_fields(payload):
    """The brief's bounded fields of UG-6.4, in fill order, as they stand in the unbounded response."""
    coverage = payload.get("coverage") or {}
    node = payload.get("node") or {}
    return {"cites": payload.get("cites"), "cited_by": payload.get("cited_by"),
            "coverage.equal_titles": coverage.get("equal_titles"), "node.text": node.get("text"),
            "coverage.mentions": coverage.get("mentions")}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--commit", default=None)
    parser.add_argument("--bound", type=int, default=BOUND)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args()

    repo = Path(git(Path.cwd(), "rev-parse", "--show-toplevel"))
    default_branch = "main"
    commit = git(repo, "rev-parse", "--verify", f"{args.commit or default_branch}^{{commit}}")
    args.scratch.mkdir(parents=True)
    checkout = args.scratch / "checkout"
    git(repo, "worktree", "add", "--detach", str(checkout), commit)
    try:
        report = measure(repo, checkout, commit, default_branch, args.bound)
    finally:
        git(repo, "worktree", "remove", "--force", str(checkout))
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.json is not None:
        args.json.write_text(text + "\n", "utf-8")
    print(text)


def measure(repo, checkout, commit, default_branch, bound):
    os.environ["PYTHONPATH"] = str(checkout / "src")
    sys.path.insert(0, str(checkout / "src"))
    from tessr.registries import ledger
    from tessr.doors.client import Client
    from tessr.foundation.gitio import Git
    from tessr.foundation.wire import canonical_json

    client = Client(checkout)

    def ask(path, body):
        status, payload = client.request("POST" if body is not None else "GET", path, body)
        return status, payload, len(canonical_json(payload))

    try:
        dirty = git(checkout, "status", "--porcelain", "--untracked-files=all")
        if dirty:
            sys.exit(f"the checkout of {commit} is not clean:\n{dirty}")
        status, registries, _ = ask("/v1/status", None)
        if status != 200:
            sys.exit(f"status failed: {registries}")
        briefs, citers, refused, coordinates = [], [], [], set()
        counters = {}
        for registry in registries["registries"]:
            ref = f"refs/tessera/fetched/{registries['remote']}/{registry['registry']}"
            head = ledger.read_head(Git(checkout), git(checkout, "rev-parse", "--verify", ref))
            if head is None:
                sys.exit(f"{ref} is not a ledger commit")
            counters[registry["registry"]] = head.counter
            for number in range(1, head.counter + 1):
                address = f"{registry['prefix']}-{number}"
                code, payload, size = ask("/v1/brief", {"term": address, "tree": "worktree"})
                if code != 200:
                    refused.append({"registry": registry["registry"], "number": number, "endpoint": "brief",
                                    "code": payload["error"]["code"]})
                    continue
                coordinates.add(canonical_json(payload["coordinate"]).decode("utf-8"))
                state = payload["node"]["state"] if isinstance(payload.get("node"), dict) else None
                fields = {name: len(canonical_json(value)) for name, value in bounded_fields(payload).items()}
                briefs.append({"address": address, "registry": registry["registry"], "state": state, "bytes": size,
                               "fields": fields})
                code, payload, size = ask("/v1/citers", {"address": address, "units": "utf-16"})
                if code != 200:
                    refused.append({"registry": registry["registry"], "number": number, "endpoint": "citers",
                                    "code": payload["error"]["code"]})
                    continue
                citers.append({"address": address, "citers": len(payload["citers"]), "bytes": size})
        code, payload, check_size = ask("/v1/check", {"tree": "default", "changed": False})
        check = {"exit": payload.get("exit"), "errors": len(payload.get("errors", [])), "bytes": check_size,
                 "coordinate": payload.get("coordinate"), "http": code}
    finally:
        client.request("POST", "/v1/shutdown", None, start=False)
    tip = git(repo, "rev-parse", "--verify", f"{default_branch}^{{commit}}")
    largest = [item for item in sorted(briefs, key=lambda item: -item["bytes"]) if item["bytes"] > bound]
    return {
        "gate": "G8", "commit": commit, "default_branch_tip_after": tip,
        "measured_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "brief_coordinates": sorted(coordinates), "ledger_counters": counters, "bound_bytes": bound,
        "brief": distribution([item["bytes"] for item in briefs], bound),
        "brief_by_registry": {key: distribution([item["bytes"] for item in briefs if item["registry"] == key], bound)
                              for key in sorted({item["registry"] for item in briefs})},
        "brief_over_bound": largest,
        "citers": distribution([item["bytes"] for item in citers], bound),
        "citers_largest": sorted(citers, key=lambda item: -item["bytes"])[:3],
        "check_default": check, "refused": refused,
    }


if __name__ == "__main__":
    main()
