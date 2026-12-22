#!/usr/bin/env python3
"""Whether the oracle goes red: the baseline build with one fault planted in it, judged by the oracle, fault by fault.

    python3 tools/measure/judge/plants.py [--only NAME] [--sets rows,decisions] [--lab DIR] [--jobs 4]

A fault is a wrong answer or a stale one: a cache of answers whose key leaves out one thing the answer depends on.
`unplanted`, the same build with a comment planted, must stay green, or no red below it counts, and a planted build that crashes stops the run. One line a fault:
`caught` or `MISSED`, with the answers that differ. Exit 0 when every fault is caught and `unplanted` is green."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from side import BASELINE, ROOT, lab

SERVICE, FIND, PASSAGES, BRIEF = ("src/tessr/engine/service.py", "src/tessr/citations/find.py",
                                  "src/tessr/documents/passages.py", "src/tessr/citations/brief.py")
CACHED = '''


def _planted(kept):
    import copy as _copy, hashlib as _hashlib, os as _os, pickle as _pickle, subprocess as _subprocess
    from pathlib import Path as _Path

    def _asked(root, *argv):
        done = _subprocess.run(["git", "-C", str(root), *argv], capture_output=True)
        return done.stdout

    def _files(root, *facts):
        out = []
        for name in _asked(root, "ls-files", "-z", "-co", "--exclude-standard").split(b"\\0"):
            path = _os.path.join(_os.fsencode(str(root)), name)
            try:
                told = _os.stat(path)
            except OSError:
                continue
            if name and _os.path.isfile(path):
                held = {"size": told.st_size, "mtime": told.st_mtime_ns,
                        "bytes": _hashlib.sha256(open(path, "rb").read()).hexdigest() if "bytes" in facts else None}
                out.append((name, *(held[fact] for fact in facts)))
        return repr(sorted(out)).encode()

    def _key(service, name, args, options):
        root = service.git.worktree
        parts = {"head": lambda: _asked(root, "rev-parse", "HEAD"), "refs": lambda: _asked(root, "for-each-ref"),
                 "index": lambda: _asked(root, "ls-files", "-s"), "names": lambda: _files(root),
                 "stat": lambda: _files(root, "size", "mtime"), "bytes": lambda: _files(root, "bytes")}
        return repr((name, args, sorted(options.items(), key=str), [parts[part]() for part in kept["key"]]))

    memory = {}
    for name in kept["verbs"]:
        def wrapped(service, *args, _real=getattr(Service, name), _name=name, **options):
            told = {word: value for word, value in options.items() if not callable(value)}
            key = _key(service, _name, [value for value in args if not callable(value)], told)
            file = _Path(_os.environ["HOME"], "planted-" + _hashlib.sha256(key.encode()).hexdigest())
            if kept.get("disk") and file.exists():
                return _pickle.loads(file.read_bytes())
            if key not in memory:
                memory[key] = _real(service, *args, **options)
                if kept.get("disk"):
                    file.write_bytes(_pickle.dumps(memory[key]))
            return _copy.deepcopy(memory[key])
        setattr(Service, name, wrapped)


_planted(%r)
'''


def cached(verbs: str, key: str, disk: bool = False) -> tuple[str, str | None, str]:
    return SERVICE, None, CACHED % {"verbs": verbs.split(), "key": key.split(), "disk": disk}


FAULTS: dict[str, tuple[str, str | None, str]] = {
    "unplanted": (SERVICE, None, "\n# nothing planted\n"),
    "wrong-order-of-equal-scores": (PASSAGES, "return Fraction(shared * shared, mean + self.mass(features))",
                                    "return Fraction(shared * shared // (mean + self.mass(features)))"),
    "wrong-mean-mass-by-one": (PASSAGES, "// self.count\n", "// self.count + 1\n"),
    "wrong-float-score": (PASSAGES, "return Fraction(shared * shared, mean + self.mass(features))",
                          "return Fraction(round(shared * shared / (mean + self.mass(features)), 2))"),
    "wrong-short-terms-dropped": (PASSAGES, "TERM_BYTES = 3", "TERM_BYTES = 4"),
    "wrong-case-folded-beyond-ascii": (PASSAGES, "_TERM.findall(raw.lower())",
                                       '_TERM.findall(raw.decode("utf-8", "replace").lower().encode())'),
    "wrong-cut-of-a-long-hit": (FIND, "HIT_BYTES = 1500", "HIT_BYTES = 1490"),
    "wrong-one-passage-more-an-entry": (FIND, "ENTRY_PASSAGES = 3", "ENTRY_PASSAGES = 4"),
    "stale-answer-kept-for-the-engine-s-life": cached("find brief", ""),
    "stale-find-alone-keyed-by-head-and-refs": cached("find", "head refs"),
    "stale-brief-alone-keyed-by-head-and-refs": cached("brief", "head refs"),
    "stale-keyed-by-the-index-and-refs": cached("find brief", "head refs index"),
    "stale-keyed-by-names-of-files": cached("find brief", "head refs index names"),
    "stale-keyed-by-size-and-mtime": cached("find brief", "head refs index stat"),
    "stale-without-the-refs": cached("find brief", "head index bytes"),
    "stale-without-the-index": cached("find brief", "head refs bytes"),
    "stale-on-disk-across-engines": cached("find brief", "head refs index stat", disk=True),
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only")
    parser.add_argument("--sets", default="rows,decisions")
    parser.add_argument("--lab", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    where = lab(args.lab)
    good = True
    with tempfile.TemporaryDirectory(dir=where) as scratch:
        source = Path(scratch, "source")
        for name in ("cases", "answers"):
            (source / name).mkdir(parents=True)
            for chosen in args.sets.split(","):
                for file in (HERE / name).glob(f"{chosen}.*"):
                    shutil.copy(file, source / name)
        shutil.copytree(HERE / "fixtures", source / "fixtures")
        archive = subprocess.run(["git", "-C", str(ROOT), "archive", BASELINE], capture_output=True, check=True).stdout
        for fault, (path, old, new) in FAULTS.items():
            if args.only is not None and args.only not in fault:
                continue
            tree = Path(scratch, "tree")
            shutil.rmtree(tree, ignore_errors=True)
            tree.mkdir()
            subprocess.run(["tar", "-x", "-C", str(tree)], input=archive, check=True)
            text = (tree / path).read_text("utf-8")
            if old is not None and text.count(old) != 1:
                sys.exit(f"{fault}: its place stands {text.count(old)} times in {path}")
            (tree / path).write_text(text + new if old is None else text.replace(old, new), "utf-8")
            shutil.rmtree(where / "differ", ignore_errors=True)
            ran = subprocess.run([sys.executable, str(HERE / "oracle.py"), "--source", str(source), "--candidate",
                                  str(tree), "--lab", str(where), "--jobs", str(args.jobs)], capture_output=True,
                                 text=True)
            verdict = re.search(r"^(HOLDS|DIFFERS): .*", ran.stdout, re.M)
            crashed = sum(b"E-ENGINE-INTERNAL" in file.read_bytes() for file in (where / "differ").rglob("candidate/*"))
            if crashed:
                sys.exit(f"{fault}: the planted build crashes in {crashed} answers, so its red says nothing")
            expected = 0 if fault == "unplanted" else 1
            fine = ran.returncode == expected and verdict is not None
            good &= fine
            word = ("green" if fine else "RED") if fault == "unplanted" else "caught" if fine else "MISSED"
            print(f"{word:7} {fault}: exit {ran.returncode}, {verdict[0] if verdict else ran.stderr.strip()[-500:]}",
                  flush=True)
            if fault == "unplanted" and not fine:
                break
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
