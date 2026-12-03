#!/usr/bin/env python3
"""Gate G9's recording harness: one headless Claude Code session on Tessera's own repository, through the door, with
the door's call log on. It records; `door_rate_limit_score.py` scores.

Usage: python3 tools/measure/door_rate_limit_record.py <scratch-dir> --task <file> --log <path> [--commit REV] [--model M]
       [--max-turns N] [--allow TOOL]... [--claude PATH]

The commit (default: the default branch's tip) becomes the default branch of a bare remote under <scratch-dir>
(created, must not exist), with this clone's ledgers as last fetched as its `refs/tessera/alloc/*`; a clone of that
remote, its ledgers fetched, is where the session runs, so nothing the session does reaches this repository or its
real remote. `tessr` on the session's PATH is a shim running the clone's own `src/`, so the door measured is the
commit's. The door runs with no rate limit and `TESSR_MCP_CALL_LOG` set; the session is
`claude -p --plugin-dir .claude/plugins/tessera --no-session-persistence`, its prompt read from the task file. The
task file is read, never copied: no prompt text is written anywhere by this script, and the session's transcript is
discarded. Written: the call log at --log (created, must not exist: one session per log), and beside it `<log>.meta.json` holding the commit, the
times, the Claude Code version, the task file's SHA-256 and the session's turn count and exit, never its text.
Claude Code runs with the user's real HOME, because its login is an OAuth credential that rotates on refresh, so a
copy in a scratch HOME could sign the real one out; `--no-session-persistence` keeps the session out of
`~/.claude/projects` as far as Claude Code allows: at 2.1.310 it still creates a directory there named after the
clone's path, holding an empty `memory/` and the tool results it spilled to files (repository text, never the
prompt). That directory is removed after the session when it did not exist before it, which the fresh scratch path
makes the case unless an earlier session used the same path; one that existed before is kept and reported.

Linux only: it puts a /bin/sh shim of tessr first on PATH; on another OS it prints that reason and exits 0 without measuring."""

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_BRANCH = "main"
PLUGIN_DIR = ".claude/plugins/tessera"
DOOR_TOOLS = "mcp__plugin_tessera_tessera"
ALLOWED_TOOLS = [DOOR_TOOLS, "Read", "Grep", "Glob", "Bash(git log:*)", "Bash(git show:*)", "Bash(git diff:*)",
                 "Bash(tessr:*)"]
CALL_LOG_ENV = "TESSR_MCP_CALL_LOG"
NESTING_ENV = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_CHILD_SESSION",
               "CLAUDE_CODE_SESSION_ATTENDED", "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN",
               "CLAUDE_CODE_EXECPATH", "CLAUDE_PID", "CLAUDE_JOB_DIR", "CLAUDE_EFFORT")
SESSION_TIMEOUT_SECONDS = 3600


def run(*command, cwd=None, env=None):
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"{' '.join(map(str, command))} failed ({result.returncode}): {result.stderr.strip()}")
    return result.stdout.strip()


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def prepare(repo, scratch, commit):
    """The bare remote and the session's clone; returns the clone."""
    remote, clone = scratch / "remote.git", scratch / "clone"
    run("git", "init", "-q", "--bare", "--initial-branch", DEFAULT_BRANCH, str(remote))
    run("git", "-C", str(remote), "fetch", "-q", str(repo), f"{commit}:refs/heads/{DEFAULT_BRANCH}",
        "refs/tessera/fetched/origin/*:refs/tessera/alloc/*")
    run("git", "clone", "-q", str(remote), str(clone))
    run("git", "-C", str(clone), "config", "user.name", "G9 recording")
    run("git", "-C", str(clone), "config", "user.email", "g9@tessera.invalid")
    run("git", "-C", str(clone), "fetch", "-q", "origin", "refs/tessera/alloc/*:refs/tessera/fetched/origin/*")
    return clone


def shim(scratch, clone):
    """A `tessr` on PATH that runs the clone's own source with this interpreter."""
    directory = scratch / "bin"
    directory.mkdir()
    path = directory / "tessr"
    path.write_text(f"#!/bin/sh\nPYTHONPATH={clone / 'src'} exec {sys.executable} -m tessr \"$@\"\n", "utf-8")
    path.chmod(0o755)
    return directory


def stop_engine(clone):
    """Shut the clone's engine down, as response_sizes.py does, rather than leave it to its idle timeout."""
    probe = ("import sys; from pathlib import Path; from tessr.doors.client import Client; "
             "Client(Path(sys.argv[1])).request('POST', '/v1/shutdown', None, start=False)")
    subprocess.run([sys.executable, "-c", probe, str(clone)], env={**os.environ, "PYTHONPATH": str(clone / "src")},
                   capture_output=True)


def project_dir(clone):
    """The directory Claude Code keeps for the clone's path under `~/.claude/projects`."""
    return Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(clone))


def main():
    if sys.platform != "linux":
        print("door_rate_limit_record.py: Linux only (it puts a /bin/sh shim of tessr first on PATH); skipped", file=sys.stderr)
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--task", type=Path, required=True, help="the session's prompt, a file outside the repository")
    parser.add_argument("--log", type=Path, required=True, help="the call log to write, which must not exist")
    parser.add_argument("--commit", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--max-turns", type=int, default=None)
    parser.add_argument("--allow", action="append", default=None,
                        help="a tool the session may use without asking, repeated; default: the door and read tools")
    parser.add_argument("--claude", default=shutil.which("claude"))
    args = parser.parse_args()
    allowed = args.allow or ALLOWED_TOOLS
    if args.claude is None:
        sys.exit("no claude on PATH; pass --claude")

    repo = Path(run("git", "rev-parse", "--show-toplevel", cwd=Path.cwd()))
    commit = run("git", "-C", str(repo), "rev-parse", "--verify", f"{args.commit or DEFAULT_BRANCH}^{{commit}}")
    task = args.task.read_bytes()
    log = args.log.resolve()
    if log.exists():
        sys.exit(f"{log} exists: one session per log")
    args.scratch.mkdir(parents=True)
    scratch = args.scratch.resolve()
    clone = prepare(repo, scratch, commit)
    env = {key: value for key, value in os.environ.items() if key not in NESTING_ENV}
    env["PATH"] = f"{shim(scratch, clone)}{os.pathsep}{env['PATH']}"
    env.pop(CALL_LOG_ENV, None)
    check = subprocess.run(["tessr", "check", "--tree", "HEAD"], cwd=clone, env=env, capture_output=True, text=True)
    if check.returncode != 0:
        sys.exit(f"tessr check --tree HEAD in the session's clone exited {check.returncode}:\n{check.stdout[-2000:]}")
    env[CALL_LOG_ENV] = str(log)
    command = [args.claude, "-p", "--plugin-dir", PLUGIN_DIR, "--no-session-persistence", "--output-format", "json",
               "--allowed-tools", ",".join(allowed)]
    if args.model is not None:
        command += ["--model", args.model]
    if args.max_turns is not None:
        command += ["--max-turns", str(args.max_turns)]
    version = run(args.claude, "--version", env=env)
    claude_dir = project_dir(clone)
    claude_dir_before = claude_dir.exists()
    started = utc_now()
    session = subprocess.run(command, cwd=clone, env=env, input=task, capture_output=True,
                             timeout=SESSION_TIMEOUT_SECONDS)
    ended = utc_now()
    try:
        outcome = json.loads(session.stdout)
    except json.JSONDecodeError:
        outcome = {}
    stop_engine(clone)
    if claude_dir.is_dir() and not claude_dir_before:
        shutil.rmtree(claude_dir)
    meta = {"gate": "G9", "commit": commit, "started_at": started, "ended_at": ended, "claude_version": version,
            "model": args.model, "task_sha256": hashlib.sha256(task).hexdigest(), "claude_exit": session.returncode,
            "num_turns": outcome.get("num_turns"), "duration_ms": outcome.get("duration_ms"),
            "is_error": outcome.get("is_error"), "subtype": outcome.get("subtype"),
            "allowed_tools": allowed, "claude_project_dir_kept": str(claude_dir) if claude_dir.exists() else None}
    log.with_name(log.name + ".meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", "utf-8")
    print(json.dumps(meta, indent=2, sort_keys=True))
    if session.returncode != 0:
        sys.exit(f"claude exited {session.returncode}: {session.stderr.decode('utf-8', 'replace')[-2000:]}")


if __name__ == "__main__":
    main()
