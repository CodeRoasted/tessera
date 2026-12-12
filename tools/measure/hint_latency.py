"""AC-205: the prompt hint's hook process, timed whole, on one repository (ADR-22, UG-6.3).

    python3 tools/measure/hint_latency.py <repository> <prompts.json> [--src <tessr/src>] [--edit <path>]
        [--hook-command <command>] [--clone <path>] > <record.json>

`<prompts.json>` is a list of `{"prompt", "bytes"}`. Each sample spawns `<command> hint --hook claude-code` in
`<repository>` with the hook's JSON on standard input (`UserPromptSubmit`, the prompt as Claude Code sends it), and
times it from spawn to exit. `<command>` is split as a shell would split it and run without a shell, as Claude Code
runs a plugin hook's `command` and `args`: `tessr`, found on `PATH`, is the plugin's own hook. The default is this
interpreter with `-m tessr`. Two rows, one sample per prompt in the file's order:

- `engine`: an engine running; it is started (`tessr status`) and warmed by one discarded hook run first;
- `no_engine`: before each sample no engine runs (stopped, its lock released); the door requests a start and prints
  nothing; that engine is waited for and stopped after the sample, outside the timing.

`--edit <path>` (ADR-22.2.1's gate) replaces the `no_engine` row by three others, `<path>` relative to `<repository>`.
A *probe* is one `tessr system hint - --json` of a prompt, untimed, reading whether the answer is `partial`:

- `first_build`: the engine stopped, the derived index deleted, the engine started (`tessr status`); then one sample
  per prompt, each followed by a probe, until a probe reads a complete answer (at most one pass of the prompts).
  `complete_ms` is the time from the start to that probe's return; the samples before it were sent during the build;
- `warm_start`: the engine stopped with its index kept, started again, and probed until complete: `complete_ms`, and
  whether the first probe was already complete;
- `engine`: every second sample, the second, fourth and so on, sent after one edit of `<path>`, a line no earlier
  sample wrote appended to it, so each judges a tree no table was built for;
- `large_edit_build`: `LARGE_EDIT_BYTES` of new text appended to `<path>` at once, past the prompt's tokenising bound,
  then samples and probes as in `first_build`.

`<path>`'s bytes are restored after the rows. `words_records` counts the files and bytes of the index's token-set
records once the first build is complete.

`--clone <path>` (AC-205's folder above its clone, ADR-37): `<repository>` is a folder that is no Tessera clone and
`<path>`, relative to it, the one Tessera clone below it, which the hook reads. Every sample runs in the folder, as
Claude Code starts a hook in the session's folder; the engine is the clone's, started, stopped and waited for there.
The record adds the clone's path and the entries the folder holds at its first two levels. It takes no `--edit`.

`--src` is the package the hook imports (`PYTHONPATH`; default this repository's `src`). The record names the hook's
command line. Every sample records its
milliseconds, its exit code, its standard output's and standard error's byte counts and the one-minute load average
read just before it; each row its median and nearest-rank 95th percentile. The record also names the tool commit
(and whether `src/` differs from it), the measured package's build digest (UG-21.1), the repository's `HEAD`, the
interpreter, git, the CPUs the process may use (`cpus_usable`, its affinity mask, as `nproc` counts) and the
logical CPUs of the machine (`cpus_logical`).

Linux only: it records the load average from /proc/loadavg and takes the engine lock with fcntl; on another OS it prints that reason and exits 0 without measuring."""

from __future__ import annotations

import argparse
import json
import math
import os
import shlex
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WAIT_SECONDS = 30.0
POLL_SECONDS = 0.05
LARGE_EDIT_BYTES = 300 * 1024


def environment(src: Path) -> dict[str, str]:
    return {**os.environ, "PYTHONPATH": str(src)}


def tessr(repo: Path, src: Path, *argv: str, stdin: bytes = b"") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "tessr", *argv], cwd=repo, env=environment(src), input=stdin,
                          capture_output=True)


def git_dir(repo: Path) -> Path:
    return Path(subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=repo, capture_output=True, text=True,
                               check=True).stdout.strip())


def lock_held(repo: Path) -> bool:
    import fcntl
    lock = git_dir(repo) / "tessera" / "engine.lock"
    if not lock.exists():
        return False
    fd = os.open(lock, os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(fd)
    return False


def wait_for(condition, what: str) -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while not condition():
        if time.monotonic() > deadline:
            raise SystemExit(f"hint_latency: {what} not reached within {WAIT_SECONDS:.0f} s")
        time.sleep(POLL_SECONDS)


def stop(repo: Path, src: Path) -> None:
    tessr(repo, src, "system", "engine", "stop")
    wait_for(lambda: not lock_held(repo), "engine lock released")


def hook_input(repo: Path, prompt: str) -> bytes:
    return json.dumps({"session_id": "hint-latency", "transcript_path": "", "cwd": str(repo),
                       "permission_mode": "default", "hook_event_name": "UserPromptSubmit",
                       "prompt": prompt}).encode("utf-8")


HOOK = [sys.executable, "-m", "tessr"]


def sample(repo: Path, src: Path, prompt: str, edited: bool = False) -> dict:
    load = os.getloadavg()[0]
    data = hook_input(repo, prompt)
    start = time.perf_counter()
    proc = subprocess.run([*HOOK, "system", "hint", "--hook", "claude-code"], cwd=repo, env=environment(src), input=data,
                          capture_output=True)
    elapsed = round((time.perf_counter() - start) * 1000.0, 1)
    return {"ms": elapsed, "exit": proc.returncode, "stdout_bytes": len(proc.stdout), "stderr_bytes": len(proc.stderr),
            "load_1min": round(load, 2), "edited": edited}


def summary(samples: list[dict]) -> dict:
    values = sorted(item["ms"] for item in samples)
    rank = math.ceil(0.95 * len(values))
    return {"samples": samples, "median_ms": round(statistics.median(values), 1), "p95_ms": values[rank - 1]}


def folder_entries(folder: Path) -> int:
    """The entries a folder holds at its first level and in each of its directories, dot-names and clones included:
    no fewer than the search below the folder reads (ADR-37.2.2)."""
    listed = list(folder.iterdir())
    return len(listed) + sum(len(list(entry.iterdir())) for entry in listed
                             if entry.is_dir() and not entry.is_symlink())


def complete(repo: Path, src: Path, prompt: str) -> bool:
    """A probe: whether the engine's answer to `prompt` is complete, not `partial`."""
    proc = tessr(repo, src, "system", "hint", "-", "--json", stdin=prompt.encode("utf-8"))
    if proc.returncode != 0:
        raise SystemExit(f"hint_latency: tessr system hint --json exited {proc.returncode}: {proc.stderr.decode()}")
    return not json.loads(proc.stdout)["partial"]


def until_complete(repo: Path, src: Path, prompts: list[str], started: float) -> dict:
    samples = []
    for prompt in prompts:
        item = sample(repo, src, prompt)
        item["complete_after"] = complete(repo, src, prompt)
        samples.append(item)
        if item["complete_after"]:
            break
    return {"samples": samples, "complete_ms": round((time.perf_counter() - started) * 1000.0, 1),
            "complete": samples[-1]["complete_after"], "max_ms": max(item["ms"] for item in samples)}


def edited_row(repo: Path, src: Path, prompts: list[str], path: Path) -> list[dict]:
    out = []
    for number, prompt in enumerate(prompts):
        edited = number % 2 == 1
        if edited:
            path.write_bytes(path.read_bytes() + f"\nhint latency edit {number}\n".encode("utf-8"))
        out.append(sample(repo, src, prompt, edited))
    return out


def build_rows(repo: Path, src: Path, prompts: list[str], path: Path) -> dict:
    original = path.read_bytes()
    index = git_dir(repo) / "tessera" / "index"
    try:
        stop(repo, src)
        shutil.rmtree(index, ignore_errors=True)
        started = time.perf_counter()
        tessr(repo, src, "status")
        first = until_complete(repo, src, prompts, started)
        records = [item for item in (index / "words").rglob("*") if item.is_file()]
        words = {"files": len(records), "bytes": sum(item.stat().st_size for item in records)}
        stop(repo, src)
        started = time.perf_counter()
        tessr(repo, src, "status")
        first_probe = complete(repo, src, prompts[0])
        if not first_probe:
            wait_for(lambda: complete(repo, src, prompts[0]), "a complete answer after a warm start")
        warm = {"complete_ms": round((time.perf_counter() - started) * 1000.0, 1), "first_probe_complete": first_probe}
        engine = edited_row(repo, src, prompts, path)
        filler = "".join(f"word{number} " for number in range(LARGE_EDIT_BYTES // 8))[:LARGE_EDIT_BYTES]
        path.write_bytes(path.read_bytes() + ("\n" + filler + "\n").encode("utf-8"))
        large = until_complete(repo, src, prompts, time.perf_counter())
    finally:
        path.write_bytes(original)
    return {"edit": str(path.relative_to(repo)), "first_build": first, "words_records": words, "warm_start": warm,
            "engine": summary(engine), "large_edit_build": large}


def git_line(*argv: str, cwd: Path) -> str:
    return subprocess.run(["git", *argv], cwd=cwd, capture_output=True, text=True).stdout.strip()


def main() -> int:
    if sys.platform != "linux":
        print("hint_latency.py: Linux only (it records the load average from /proc/loadavg and takes the engine lock with fcntl); skipped", file=sys.stderr)
        return 0
    parser = argparse.ArgumentParser(prog="hint_latency")
    parser.add_argument("repository", type=Path)
    parser.add_argument("prompts", type=Path)
    parser.add_argument("--src", type=Path, default=ROOT / "src")
    parser.add_argument("--edit", type=Path, default=None)
    parser.add_argument("--hook-command", default=None)
    parser.add_argument("--clone", type=Path, default=None)
    args = parser.parse_args()
    if args.clone is not None and args.edit is not None:
        parser.error("--clone takes no --edit: the edited rows judge the clone's own tree")
    if args.hook_command is not None:
        HOOK[:] = shlex.split(args.hook_command)
    repo, src = args.repository.resolve(), args.src.resolve()
    engine = repo if args.clone is None else (repo / args.clone).resolve()
    prompts = [item["prompt"] for item in json.loads(args.prompts.read_text("utf-8"))]
    stop(engine, src)
    started = tessr(engine, src, "status")
    if started.returncode != 0:
        raise SystemExit(f"hint_latency: tessr status exited {started.returncode}: {started.stderr.decode()}")
    warm = sample(repo, src, prompts[0])
    if args.edit is None:
        rows = {"engine": summary([sample(repo, src, prompt) for prompt in prompts])}
        cold = []
        for prompt in prompts:
            stop(engine, src)
            cold.append(sample(repo, src, prompt))
            wait_for(lambda: lock_held(engine), "engine started by the door")
            time.sleep(0.5)
        rows["no_engine"] = summary(cold)
    else:
        rows = build_rows(repo, src, prompts, repo / args.edit)
    stop(engine, src)
    digest = subprocess.run([sys.executable, "-c", "from tessr.foundation.wire import build_digest; print(build_digest())"],
                            env=environment(src), capture_output=True, text=True, check=True).stdout.strip()
    record = {
        "tool_commit": git_line("rev-parse", "HEAD", cwd=src.parent),
        "tool_dirty": bool(git_line("status", "--porcelain", "--", "src", cwd=src.parent)),
        "build_digest": digest,
        "repository_head": git_line("rev-parse", "HEAD", cwd=engine),
        **({} if args.clone is None else {"folder": str(repo), "clone": args.clone.as_posix(),
                                          "folder_entries": folder_entries(repo)}),
        "python": sys.version.split()[0], "git": git_line("--version", cwd=engine),
        "cpus_usable": len(os.sched_getaffinity(0)), "cpus_logical": os.cpu_count(),
        "prompts": str(args.prompts), "hook_command": shlex.join([*HOOK, "system", "hint", "--hook", "claude-code"]),
        "warm_up": warm, **rows,
    }
    print(json.dumps(record, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
