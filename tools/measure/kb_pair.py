"""AC-576 steps 1 and 2 over two published files: the pair is the run's only when the citing file's fetch of the cited
repository recorded exactly the cited file's commit, and its merge binds every Citation between them `verified`.

usage: python3 tools/measure/kb_pair.py FOLDER --cited FILE --citing FILE --release VERSION --out MERGED

Run with the interpreter of the `tessr` measured, its package importable (`PYTHONPATH=<tree>/src` for a source tree):
the merge is `python -m tessr kb merge` in a process of its own. FOLDER is the knowledge folder `tessr kb merge`
reads: the two files, each beside its signature, and the trust file. `--cited` and `--citing` name the two files in
it: in AC-576, the public repository's file and the private repository's, which opens the scope of the public one.

`tessr kb merge` binds a Citation to a part at another commit than the one its export verified it at,
`verified-identical` or `foreign-changed` (ADR-38), and exits 0. AC-576 needs the commit itself: the private
repository's fetch of the scope `tessera` at the public commit `P`, and every binding `verified`. So this refuses,
before the merge, a pair whose citing file records the cited repository, found by its fingerprint, at another tip than
the cited file's commit, or records no fetch of it; a file another `tessr` than VERSION exported; a view that withholds
(AC-576, step 1). Then it merges, and refuses a merge that does not exit 0, or whose record counts any binding but
`verified`, or a number of them other than the lines of the citing file's `citations.jsonl` of the cited scope with
the verdict `verified` (step 2).

The last line is `merged MERGED, sha256 <digest>, <n> bindings verified`, exit 0; or `refused: <why>`, exit 1, and
MERGED is not left behind."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

MERGE_SECONDS = 600


def member(file: Path, name: str) -> bytes:
    with zipfile.ZipFile(file) as archive:
        return archive.read(name)


def stamp(file: Path) -> dict[str, Any]:
    return json.loads(member(file, "manifest.json"))["stamp"]


def pair_refusal(cited: dict[str, Any], citing: dict[str, Any], release: str) -> str | None:
    """Why the two files' stamps are not one run's pair, or None: the citing file's fetch of the cited repository,
    found by the cited file's fingerprint, at the cited file's commit; both exported by `release`; neither view
    withholding."""
    fingerprint = cited["identity"]["fingerprint"]
    fetched = [(scope, entry) for scope, entry in sorted(citing["scopes"].items())
               if entry.get("identity") == fingerprint]
    if not fetched:
        return (f"the citing file ({citing['scope']} at {citing['commit']}) records no fetch of the cited repository, "
                f"fingerprint {fingerprint}")
    scope, entry = fetched[0]
    if entry["tip"] != cited["commit"]:
        return (f"the citing file's fetch of {scope} recorded {entry['tip']}, not the cited file's commit "
                f"{cited['commit']}")
    for role, made in (("cited", cited), ("citing", citing)):
        if made["exporter_version"] != release:
            return f"the {role} file was exported by tessr {made['exporter_version']}, not {release}"
        if made["view"]["withholds"] is not False:
            return f"the {role} file's view {made['view']['name']} withholds"
    return None


def expected_bindings(citing_file: Path, scope: str) -> int:
    """The lines of the citing file's `citations.jsonl` of `scope` whose verdict is `verified`."""
    lines = member(citing_file, "citations.jsonl").decode("utf-8").splitlines()
    return sum(1 for line in lines if line and (row := json.loads(line)).get("scope") == scope
               and row.get("verdict") == "verified")


def bindings_refusal(bindings: dict[str, int], expected: int) -> str | None:
    """Why the merge's binding counts are not step 2's, or None: every binding `verified`, `expected` of them."""
    counted = json.dumps(bindings, sort_keys=True)
    if bindings.get("verified", 0) != expected or sum(bindings.values()) != expected:
        return f"the merge bound {counted}, where step 2 expects {expected} verified and no other verdict"
    return None


def refuse(out: Path, why: str) -> None:
    out.unlink(missing_ok=True)
    print(f"refused: {why}")
    sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--cited", required=True, help="the cited repository's file, in the folder")
    parser.add_argument("--citing", required=True, help="the citing repository's file, in the folder")
    parser.add_argument("--release", required=True, help="the tessr version that must have exported both")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    folder, out = args.folder.resolve(), args.out.resolve()
    cited_file, citing_file = folder / args.cited, folder / args.citing
    cited, citing = stamp(cited_file), stamp(citing_file)
    print(f"cited {cited['scope']} at {cited['commit']}; citing {citing['scope']} at {citing['commit']}")
    why = pair_refusal(cited, citing, args.release)
    if why is not None:
        refuse(out, why)
    scope = next(name for name, entry in sorted(citing["scopes"].items())
                 if entry.get("identity") == cited["identity"]["fingerprint"])
    expected = expected_bindings(citing_file, scope)
    done = subprocess.run([sys.executable, "-m", "tessr", "kb", "merge", str(folder), "--out", str(out), "--json"],
                          capture_output=True, encoding="utf-8", timeout=MERGE_SECONDS)
    if done.returncode != 0:
        refuse(out, f"tessr kb merge exited {done.returncode}: {(done.stdout or done.stderr).strip()}")
    record = json.loads(done.stdout)
    why = bindings_refusal(record["bindings"], expected)
    if why is not None:
        refuse(out, why)
    print(f"merged {out}, sha256 {record['sha256']}, {expected} bindings verified")


if __name__ == "__main__":
    main()
