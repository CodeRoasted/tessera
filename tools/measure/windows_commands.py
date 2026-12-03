"""AC-188: the commands run on Windows and write true bytes, one run in a fresh repository (RUL-116).

    <venv python> tools/measure/windows_commands.py <scratch directory> > <record.json>

Run with the interpreter of a virtual environment holding tessr installed by pip: the `tessr` console script beside it
is the one every step runs, the commit hook's included, and the package the run imports. In a new repository below `<scratch directory>`, made with
the machine's own git configuration (on Windows the installer's `core.autocrlf=true`), it runs `tessr --help`, `init
--defaults` (with no terminal, `init` asks for it), `converge`, `mint adr "Use → Postgres 中"`, `hooks install` twice, a
commit through the hook, `check --tree worktree`, `status --json` and `list adr --json` piped to files (both UTF-8 JSON;
`status` names no entry, so the title is read in `list`'s), and `engine stop`; reads the entry, the hook, `engine.json`
and every derived-index record for CR bytes; writes `b"one\\ntwo\\r\\nthree\\n"` with `write_atomic`; starts a second
engine while one serves; kills the serving engine (`taskkill /PID <pid> /F` on Windows, SIGKILL elsewhere) and reads the
lock and the next command's engine; and asks the LSP door for a hover on a citation in a document opened as
`file:///c%3A/<path>` and as `file:///C:/<path>` (on Windows; the plain `as_uri()` elsewhere). The record holds every
check with its outcome, and the coordinate: the tool's commit, the machine, the OS build, Python and git."""

from __future__ import annotations

import json
import os
import platform
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TITLE = "Use → Postgres 中"
MIXED = b"one\ntwo\r\nthree\n"
WAIT_SECONDS = 15.0
POLL_SECONDS = 0.05
IDENTITY = {"GIT_AUTHOR_NAME": "AC-188", "GIT_AUTHOR_EMAIL": "ac188@example.invalid",
            "GIT_COMMITTER_NAME": "AC-188", "GIT_COMMITTER_EMAIL": "ac188@example.invalid"}


class Aborted(Exception):
    """A git step of the run's own setup failed: the run stops, and its record says where."""


class Run:
    def __init__(self, scratch: Path):
        self.repo = Path(tempfile.mkdtemp(prefix="ac188-", dir=scratch))
        scripts = Path(sys.executable).parent
        self.tessr_exe = str(scripts / ("tessr.exe" if os.name == "nt" else "tessr"))
        self.env = {**os.environ, **IDENTITY, "PATH": str(scripts) + os.pathsep + os.environ["PATH"]}
        self.env.pop("PYTHONPATH", None)
        self.checks: list[dict] = []

    def check(self, name: str, passed: bool, detail: str = "") -> None:
        self.checks.append({"check": name, "passed": bool(passed), "detail": detail})

    def run(self, *argv: str, stdout=subprocess.PIPE) -> subprocess.CompletedProcess:
        return subprocess.run(list(argv), cwd=self.repo, env=self.env, stdout=stdout, stderr=subprocess.PIPE,
                              stdin=subprocess.DEVNULL, timeout=120)

    def tessr(self, name: str, *argv: str) -> subprocess.CompletedProcess:
        result = self.run(self.tessr_exe, *argv)
        self.check(name, result.returncode == 0,
                   f"exit {result.returncode}; stderr {result.stderr.decode('utf-8', 'replace')[-400:]!r}")
        return result

    def git(self, *argv: str) -> subprocess.CompletedProcess:
        result = self.run("git", *argv)
        if result.returncode != 0:
            raise Aborted(f"git {' '.join(argv)}: exit {result.returncode}: {result.stderr.decode('utf-8', 'replace')}")
        return result

    def endpoint(self) -> dict | None:
        path = self.repo / ".git/tessera/engine.json"
        try:
            return json.loads(path.read_bytes())
        except (FileNotFoundError, ValueError):
            return None


def lock_held(repo: Path) -> bool:
    from tessr.foundation.lock import held
    return held(repo / ".git/tessera/engine.lock")


def kill(pid: int) -> subprocess.CompletedProcess | None:
    if os.name == "nt":
        return subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=60)
    os.kill(pid, signal.SIGKILL)
    return None


def frame(message: dict) -> bytes:
    body = json.dumps({"jsonrpc": "2.0", **message}).encode("utf-8")
    return b"Content-Length: %d\r\n\r\n" % len(body) + body


def read_message(stream) -> dict:
    header = b""
    while not header.endswith(b"\r\n\r\n"):
        char = stream.read(1)
        if not char:
            raise EOFError("tessr system lsp closed its output")
        header += char
    length = int(header.split(b"Content-Length: ")[1].split(b"\r\n")[0])
    return json.loads(stream.read(length))


def hover(run: Run, uri: str, line: int, character: int) -> dict | None:
    """One `tessr system lsp` session: initialize at the repository, open the document at `uri`, hover, shut down."""
    proc = subprocess.Popen([run.tessr_exe, "system", "lsp"], cwd=run.repo, env=run.env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        def call(ident: int, method: str, params) -> dict:
            proc.stdin.write(frame({"id": ident, "method": method, "params": params}))
            proc.stdin.flush()
            while True:
                message = read_message(proc.stdout)
                if message.get("id") == ident:
                    return message
        call(1, "initialize", {"processId": None, "rootUri": run.repo.as_uri(), "capabilities": {}})
        proc.stdin.write(frame({"method": "initialized", "params": {}}))
        text = (run.repo / "docs/plan.md").read_text("utf-8")
        proc.stdin.write(frame({"method": "textDocument/didOpen", "params": {"textDocument": {
            "uri": uri, "languageId": "markdown", "version": 1, "text": text}}}))
        answer = call(2, "textDocument/hover", {"textDocument": {"uri": uri},
                                                "position": {"line": line, "character": character}})
        call(3, "shutdown", None)
        proc.stdin.write(frame({"method": "exit", "params": {}}))
        proc.stdin.flush()
        proc.wait(timeout=60)
        return answer.get("result")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=60)


def uris(path: Path) -> dict[str, str]:
    plain = path.as_uri()
    if os.name != "nt":
        return {"as_uri": plain}
    drive, rest = plain[len("file:///"):].split(":", 1)
    return {"vscode": f"file:///{drive.lower()}%3A{rest}", "literal": f"file:///{drive.upper()}:{rest}"}


def wait_for(predicate) -> bool:
    deadline = time.monotonic() + WAIT_SECONDS
    while not predicate():
        if time.monotonic() > deadline:
            return False
        time.sleep(POLL_SECONDS)
    return True


def main() -> int:
    run = Run(Path(sys.argv[1]).resolve())
    try:
        steps(run)
        aborted = None
    except Aborted as exc:
        aborted = str(exc)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "src", "tools"], cwd=ROOT, capture_output=True,
                           text=True).stdout.strip()
    git_version = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
    autocrlf = subprocess.run(["git", "config", "--get", "core.autocrlf"], cwd=run.repo, capture_output=True,
                              text=True).stdout.strip()
    record = {"tool_commit": head, "tool_dirty": bool(dirty), "machine": platform.node(),
              "os": f"{platform.system()} {platform.release()} build {platform.version()}",
              "python": platform.python_version(), "git": git_version, "core.autocrlf": autocrlf or "unset",
              "aborted": aborted, "passed": sum(1 for check in run.checks if check["passed"]),
              "failed": sum(1 for check in run.checks if not check["passed"]), "checks": run.checks}
    sys.stdout.buffer.write((json.dumps(record, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return 0 if record["failed"] == 0 and aborted is None else 1


def steps(run: Run) -> None:
    run.tessr("tessr --help", "--help")
    run.git("init", "-q", "-b", "main")
    run.git("commit", "-q", "--allow-empty", "-m", "start")
    run.tessr("tessr init --defaults", "init", "--defaults")
    run.git("add", ".tessera")
    run.git("commit", "-q", "-m", "Declare Tessera registries")
    run.tessr("tessr setup converge", "setup", "converge")
    minted = run.tessr(f"tessr mint adr {TITLE!r}", "mint", "adr", TITLE, "--json")
    if minted.returncode != 0:
        raise Aborted("the mint failed, so nothing after it can run")
    entry, entry_id = json.loads(minted.stdout)["path"], json.loads(minted.stdout)["id"]
    run.tessr("tessr setup hooks (first)", "setup", "hooks", "--json")
    second = run.tessr("tessr setup hooks (second)", "setup", "hooks", "--json")
    hooks = json.loads(second.stdout).get("hooks", []) if second.returncode == 0 else []
    run.check("the second install replaces its own hooks", bool(hooks)
              and all(hook.get("changed") is False for hook in hooks), second.stdout.decode("utf-8", "replace"))
    (run.repo / "docs/plan.md").write_bytes(f"# Plan\n\nThe plan follows {entry_id}.\n".encode("utf-8"))
    run.git("add", entry, "docs/plan.md")
    committed = run.run("git", "commit", "-q", "-m", "First decision and the plan")
    run.check("a commit through the hook", committed.returncode == 0,
              f"exit {committed.returncode}; {committed.stderr.decode('utf-8', 'replace')[-400:]!r}")
    run.tessr("tessr check --tree worktree", "check", "--tree", "worktree")
    for name, argv in (("status", ("status", "--json")), ("status-adr", ("status", "adr", "--json"))):
        piped = run.repo.parent / f"{run.repo.name}-{name}.json"
        with open(piped, "wb") as handle:
            result = run.run(run.tessr_exe, *argv, stdout=handle)
        run.check(f"tessr {' '.join(argv)} piped to a file", result.returncode == 0, f"exit {result.returncode}")
        data = piped.read_bytes()
        try:
            text = data.decode("utf-8")
            json.loads(text)
            valid = True
        except (UnicodeDecodeError, ValueError):
            text, valid = "", False
        run.check(f"the piped {name} --json is UTF-8 JSON", valid, f"{len(data)} bytes")
        if name == "status-adr":
            run.check("the piped status adr --json holds the title", TITLE in text, "")
        piped.unlink()
    serving = run.endpoint()
    hook = run.repo / ".git/hooks/pre-commit"
    records = [path for path in (run.repo / ".git/tessera/index").rglob("*") if path.is_file()]
    for label, paths in (("the entry", [run.repo / entry]), ("the hook", [hook]),
                         ("engine.json", [run.repo / ".git/tessera/engine.json"]),
                         (f"{len(records)} derived-index records", records)):
        with_cr = [str(path) for path in paths if b"\r" in path.read_bytes()]
        run.check(f"{label} holds no CR byte", bool(paths) and not with_cr, ", ".join(with_cr[:5]))
    from tessr.foundation.runtime import write_atomic
    probe = run.repo.parent / f"{run.repo.name}-write-atomic"
    write_atomic(probe, MIXED)
    run.check("write_atomic stores exactly its bytes", probe.read_bytes() == MIXED, repr(probe.read_bytes()))
    probe.unlink()
    for name, uri in uris(run.repo / "docs/plan.md").items():
        answer = hover(run, uri, 2, 20)
        run.check(f"the LSP door answers hover at {name} {uri}", answer is not None
                  and answer["contents"]["value"].startswith(f"**{entry_id}**"), json.dumps(answer)[:300])
    serving = run.endpoint()
    second_engine = run.run(sys.executable, "-m", "tessr.engine.engine", "--repo", str(run.repo))
    run.check("a second engine exits without serving", second_engine.returncode == 1
              and run.endpoint() == serving, second_engine.stderr.decode("utf-8", "replace").strip())
    killed = kill(serving["pid"]) if serving else None
    released = wait_for(lambda: not lock_held(run.repo))
    run.check("the engine killed with taskkill /F (SIGKILL off Windows) releases the lock", released,
              "" if killed is None else f"taskkill exit {killed.returncode}")
    after = run.tessr("the next command after the kill", "status", "--json")
    restarted = run.endpoint()
    run.check("the next command starts a new engine", after.returncode == 0 and restarted is not None
              and serving is not None and restarted["pid"] != serving["pid"],
              f"pids {serving and serving['pid']} then {restarted and restarted['pid']}")
    run.tessr("tessr system engine stop", "system", "engine", "stop")


if __name__ == "__main__":
    sys.exit(main())
