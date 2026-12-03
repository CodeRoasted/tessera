"""Gate G5: the cost of extracting the citation table of UG-8.1.

Run against a clone at a fixed commit: `python3 tools/measure/citation_table.py <clone> <prefix>… [--exclude <pattern>…]`.
Rows (milliseconds, cold page cache then warm, as defined below):

- F0: the full table at HEAD with an empty derived index (every tracked text file read and scanned);
- F1: the full table at HEAD with a warm derived index (the listing and one cached record per file);
- I1, I10, I100: the derived index warm at HEAD~n, then the table at HEAD (only the blobs the range
  changed are scanned again): what a tip that moved by n first-parent commits costs;
- R: building the reverse map (address -> citers) of the HEAD table and looking one address up.

Cold: every file under `.git` and the derived index evicted from the page cache with
`posix_fadvise(POSIX_FADV_DONTNEED)`, the eviction checked with `mincore` (resident fraction printed).
Warm: the median of 5 runs after one discarded. Prints one JSON object."""

from __future__ import annotations

import argparse
import ctypes
import json
import mmap
import os
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from tessr.config import wildmatch
from tessr.citations.citations import citation_table
from tessr.foundation.gitio import Git
from tessr.registries.index import DerivedIndex
from tessr.registries.trees import CommitTree

WARM_RUNS = 5
COLD_RUNS = 3
_LIBC = ctypes.CDLL(None, use_errno=True)
_PAGE = mmap.PAGESIZE


def _files(root: Path) -> list[Path]:
    return [Path(base) / name for base, _, names in os.walk(root) for name in names
            if not (Path(base) / name).is_symlink()]


def evict(roots: list[Path]) -> None:
    for root in roots:
        for path in _files(root):
            try:
                fd = os.open(path, os.O_RDONLY)
            except OSError:
                continue
            try:
                os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
            finally:
                os.close(fd)


def resident(roots: list[Path]) -> float:
    """The fraction of the pages of every file under `roots` resident in the page cache (`mincore`)."""
    total = held = 0
    for root in roots:
        for path in _files(root):
            size = path.stat().st_size
            if size == 0:
                continue
            with open(path, "rb") as handle:
                mapped = mmap.mmap(handle.fileno(), size, flags=mmap.MAP_PRIVATE,
                                   prot=mmap.PROT_READ | mmap.PROT_WRITE)
                pages = (size + _PAGE - 1) // _PAGE
                vector = (ctypes.c_ubyte * pages)()
                anchor = ctypes.c_char.from_buffer(mapped)
                if _LIBC.mincore(ctypes.c_void_p(ctypes.addressof(anchor)), ctypes.c_size_t(size), vector) == 0:
                    held += sum(byte & 1 for byte in vector)
                total += pages
                del anchor
                mapped.close()
    return held / total if total else 0.0


def timed(action) -> float:
    started = time.perf_counter()
    action()
    return (time.perf_counter() - started) * 1000


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("clone")
    parser.add_argument("prefixes", nargs="+")
    parser.add_argument("--exclude", nargs="*", default=[])
    args = parser.parse_args()
    git = Git(Path(args.clone).resolve()).history()
    git_dir = git.git_dir()
    head = git.resolve("HEAD")

    def excluded(path: str) -> bool:
        return any(wildmatch.matches(pattern, path) for pattern in args.exclude)

    scratch = Path(tempfile.mkdtemp(prefix="g5-index-"))

    def table_at(commit: str, index_dir: Path):
        return citation_table(git, CommitTree(git, "g5", commit), args.prefixes, excluded, DerivedIndex(index_dir))

    def fresh_index() -> Path:
        shutil.rmtree(scratch, ignore_errors=True)
        scratch.mkdir()
        return scratch

    def measure(prepare, action) -> dict:
        cold, residency = [], []
        for _ in range(COLD_RUNS):
            prepare()
            evict([git_dir, scratch])
            residency.append(resident([git_dir, scratch]))
            cold.append(timed(action))
        warm = []
        for run in range(WARM_RUNS + 1):
            prepare()
            elapsed = timed(action)
            if run:
                warm.append(elapsed)
        return {"cold_ms": round(statistics.median(cold), 1), "warm_ms": round(statistics.median(warm), 1),
                "resident_before_cold": round(max(residency), 4)}

    rows: dict[str, dict] = {}
    rows["F0"] = measure(fresh_index, lambda: table_at(head, scratch))
    table = table_at(head, scratch)
    rows["F0"].update({"files": len(table.blobs), "excluded": len(table.excluded), "citations": len(table.citations)})
    rows["F1"] = measure(lambda: None, lambda: table_at(head, scratch))
    for depth in (1, 10, 100):
        base = git.resolve(f"HEAD~{depth}")
        if base is None:
            rows[f"I{depth}"] = {"skipped": f"the history has fewer than {depth} first-parent commits"}
            continue
        changed = git.check("diff", "--name-only", "--no-renames", base, head).text.split()

        def prepare(base=base) -> None:
            fresh_index()
            table_at(base, scratch)

        rows[f"I{depth}"] = measure(prepare, lambda: table_at(head, scratch))
        rows[f"I{depth}"]["changed_files"] = len(changed)
    target = table.citations[0].address if table.citations else f"{args.prefixes[0]}-1"
    rows["R"] = measure(lambda: None, lambda: table.citers().get(target))
    shutil.rmtree(scratch, ignore_errors=True)
    print(json.dumps({"clone": str(git.worktree), "head": head, "prefixes": args.prefixes, "exclude": args.exclude,
                      "rows": rows}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
