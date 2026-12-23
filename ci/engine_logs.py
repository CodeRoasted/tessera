"""The logs of the engines a failed or cancelled test part started, gathered for its upload.

    python3 ci/engine_logs.py <out> [--root DIR]...

A test part's engines each write `engine.log` in their runtime folder, `.git/tessera/` of a clone, beside the logs of
the doors they served, `mcp.log` and `lsp.log`. pytest keeps its temporary directories after the run, so the logs of a
failed test are still on the runner when the part ends. The test workflows run this when a part fails or is cancelled,
as at its time limit, and upload `<out>`, so that a failure which cannot be reproduced, such as an engine that never
answered, is read from the engine's own account of it.

It gathers every such log under each `--root`, by default each `pytest-of-*` directory of the temporary directory:

- each cut to its last `MAX_FILE_BYTES`, newest first, until `MAX_TOTAL_BYTES` or `MAX_FILES` is reached;
- written flat to `<out>` as `<n>-<name>`, never under a `.git` folder (which the upload leaves out as hidden) or a
  path long enough to pass Windows' 260 characters;
- listed in `<out>/index.tsv`: the number, the path under its root, its size and the bytes kept.

The pytest step gives git the job's token through its environment, and every engine a test starts inherits it. So
before anything leaves the runner, what was gathered is read for a credential (`CREDENTIALS`, and the token itself and
the basic credential made from it when `JOB_TOKEN` holds it). If one is found, `<out>` is emptied and the step fails,
naming the file and the kind of credential, never its value, so the upload does not run.

Exit 0: `<out>` holds what was found, possibly nothing. Exit 1: a credential was found and nothing is kept. Exit 2: bad
usage."""

from __future__ import annotations

import argparse
import base64
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

LOG_NAMES = frozenset({"engine.log", "mcp.log", "lsp.log"})
"""The logs an engine's runtime folder holds: its own and its doors'."""
MAX_FILE_BYTES = 1 << 20
"""The last bytes of one log that are kept: an engine's account of its end is at the end."""
MAX_TOTAL_BYTES = 64 << 20
"""The bytes kept in all, the newest logs first."""
MAX_FILES = 2000
"""The logs kept in all, the newest first."""
CREDENTIALS = {
    "a GitHub token": re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    "a basic or bearer authorization": re.compile(rb"(?i)authorization:\s*(?:basic|bearer)\s+[A-Za-z0-9+/=._-]{8,}"),
    "an access-token credential": re.compile(rb"x-access-token:[^\s@]{8,}"),
    "an Anthropic API key": re.compile(rb"sk-ant-[A-Za-z0-9_-]{8,}"),
    "a private key": re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
"""The shapes of a credential that must never be uploaded, by the name the refusal prints."""
PRUNED = frozenset({"objects", "node_modules"})
"""Folders the search never enters: git's objects and a package's dependencies hold no runtime folder."""
JOB_TOKEN_ENV = "JOB_TOKEN"
"""The environment variable that holds the job's token, if the step is given it."""


def default_roots() -> list[Path]:
    return sorted(Path(tempfile.gettempdir()).glob("pytest-of-*"))


def found_logs(roots: list[Path]) -> list[tuple[Path, Path]]:
    """Every log under `roots` that sits in a `tessera` folder, with its root, newest first."""
    logs = []
    for root in roots:
        for directory, folders, files in os.walk(root):
            folders[:] = [folder for folder in folders if folder not in PRUNED]
            if Path(directory).name != "tessera":
                continue
            for name in files:
                if name in LOG_NAMES:
                    logs.append((root, Path(directory) / name))
    return sorted(logs, key=lambda pair: pair[1].stat().st_mtime, reverse=True)


def kept_name(number: int, path: Path, root: Path) -> str:
    """`<n>-<test>-<clone>-<log>`: the test's folder under pytest's run and worker folders, the folder that holds the
    runtime folder, and the log's name, short and with no folder of its own."""
    folders = [part for part in path.relative_to(root).parts[:-1]
               if part not in (".git", "tessera") and not re.fullmatch(r"pytest-\d+|popen-gw\d+", part)]
    named = "-".join(dict.fromkeys([folders[0], folders[-1]])) if folders else "root"
    return f"{number:04d}-{re.sub(r'[^A-Za-z0-9_.-]', '_', named)[:80]}-{path.name}"


def credentials(environment: dict[str, str]) -> dict[str, re.Pattern[bytes]]:
    """`CREDENTIALS`, and the job's token as itself and as the basic credential a step builds from it."""
    shapes = dict(CREDENTIALS)
    token = environment.get(JOB_TOKEN_ENV, "")
    if token:
        basic = base64.b64encode(f"x-access-token:{token}".encode("utf-8"))
        shapes["the job's token"] = re.compile(re.escape(token.encode("utf-8")))
        shapes["the job's token as a basic credential"] = re.compile(re.escape(basic))
    return shapes


def gathered(out: Path, roots: list[Path], environment: dict[str, str]) -> tuple[int, list[str]]:
    """The number of logs written to `out`, and each credential found in them as `<file>: <kind>`. When one is found,
    `out` holds nothing."""
    out.mkdir(parents=True, exist_ok=True)
    rows, total, kept = [], 0, []
    for root, path in found_logs(roots):
        if len(kept) >= MAX_FILES or total >= MAX_TOTAL_BYTES:
            break
        size = path.stat().st_size
        keep = min(size, MAX_FILE_BYTES, MAX_TOTAL_BYTES - total)
        with open(path, "rb") as log:
            log.seek(size - keep)
            data = log.read(keep)
        name = kept_name(len(kept) + 1, path, root)
        (out / name).write_bytes(data)
        kept.append(name)
        total += len(data)
        rows.append(f"{len(kept)}\t{path.relative_to(root).as_posix()}\t{size}\t{len(data)}")
    (out / "index.tsv").write_bytes(("number\tpath\tbytes\tkept\n" + "".join(row + "\n" for row in rows)).encode("utf-8"))
    shapes = credentials(environment)
    hits = [f"{name}: {kind}" for name in ["index.tsv", *kept]
            for kind, shape in shapes.items() if shape.search((out / name).read_bytes())]
    if hits:
        shutil.rmtree(out)
        out.mkdir()
    return len(kept), hits


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="ci/engine_logs.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--root", type=Path, action="append", help="a directory to search, instead of pytest's")
    options = parser.parse_args(argv)
    roots = options.root or default_roots()
    count, hits = gathered(options.out, roots, dict(os.environ))
    if hits:
        for hit in hits:
            print(f"::error title=engine logs::{hit}: a credential, so no log is uploaded")
        return 1
    print(f"engine logs: {count} gathered from {', '.join(str(root) for root in roots) or 'no pytest directory'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
