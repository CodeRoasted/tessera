"""Two accounts of one machine and the clones each owns (ADR-3.2.2, "Another account"): root, and a user that no name
and no file of the system knows, a number alone. A process started under that number is of another account for the
kernel, for git and for `tessr`, so a test makes no account, and writes nothing outside the folder it makes.

A test needs root for that. It has it in two places, and skips with the reason in any other, so that no test acts with
the rights of a desk's own root:

- on GitHub's hosted runners, thrown away after each job, where `sudo -n` gives it. There, a runner without it fails
  the test, on Linux and on macOS: a skip in both places would prove nothing;
- on a Linux desk, in the user namespace of `support/namespace.py`, whose root has no right on the machine's files.

Everything lies in one folder of the system's temporary folder, since the suite's own is closed to other accounts. Its
end kills each process that runs there, then deletes it, as root."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from support.environment import REGISTRIES, Said, real_git, script
from support.world import UPKEEP_ENDS, WAIT_SECONDS, configured, package_copy, path_first, run_bounded, write_lf

ROOT = 0
PYTHON = os.path.realpath(sys._base_executable)
"""The interpreter of every process here: this one's own can be a virtual environment's, closed to another account, and
`tessr` depends on no package."""
RELEASED_GITS = "TESSERA_TESTS_RELEASED_GITS"
"""The variable that names a folder of old gits: in `<version>/`, the content of Ubuntu's package of that version."""
UNREACHABLE = "E-ENGINE-UNREACHABLE"
AT_ONCE_SECONDS = 1.0
CITED = "pub::" + "DEC-1"
"""What `Accounts.scoped` cites, in two parts: this repository reads its tests' text whole, and declares no such Scope."""
LAUNCH = """import json, os, sys
with open(sys.argv[1], encoding="utf-8", errors="surrogateescape") as file:
    spec = json.load(file)
os.umask(spec["umask"])
if os.geteuid() != spec["uid"] or os.getgid() != spec["uid"]:
    os.setgroups([])
    os.setgid(spec["uid"])
    os.setuid(spec["uid"])
if spec["real"] is not None:
    os.setreuid(spec["real"], spec["uid"])  # the saved account becomes the effective one; macOS has no setresuid
os.chdir(spec["cwd"])
os.execvpe(spec["argv"][0], spec["argv"], spec["env"])
"""
"""A program that becomes the account, in the environment and the folder that a file names, then runs its command: the
same whether this process is root or asks `sudo`, whose own variables end there."""
SWEEP = """import os, signal, subprocess, sys, time
root, me = sys.argv[1], {os.getpid(), os.getppid()}
for _ in range(200):
    lines = subprocess.run(["ps", "-axww", "-o", "pid=,command="], capture_output=True, text=True, errors="replace").stdout
    found = [int(line.split()[0]) for line in lines.splitlines() if root in line and "SWEEP" not in line]
    for pid in (left := [pid for pid in found if pid not in me]):
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if not left:
        break
    time.sleep(0.02)
"""


def on_github() -> bool:
    return os.environ.get("GITHUB_ACTIONS") == "true"


def in_the_namespace() -> bool:
    """This process is root of a namespace that maps other accounts too, in which `/` is read-only."""
    if sys.platform != "linux" or os.geteuid() != ROOT or not os.statvfs("/").f_flag & os.ST_RDONLY:
        return False
    maps = [[int(word) for word in line.split()] for line in Path("/proc/self/uid_map").read_text("ascii").splitlines()]
    return maps[0][1] != ROOT and sum(length for _, _, length in maps) > nameless()


def without_privilege() -> str | None:
    """Why this process cannot act as two accounts; None where it can. It asks `sudo` on GitHub alone."""
    if in_the_namespace():
        return None
    if not on_github():
        return ("this test acts as root and as another account: run it on GitHub, or by "
                "`python3 tests/support/namespace.py python3 -m pytest <file>`")
    if os.geteuid() == ROOT:
        return None
    if shutil.which("sudo") is None or run_bounded(["sudo", "-n", "true"], capture_output=True).returncode:
        return "this runner gives no root: `sudo -n true` fails"
    return None


def nameless() -> int:
    """An account number that no name has."""
    import pwd  # here: Windows has none, and it collects this file before it skips

    for number in range(61_300, 61_400):
        try:
            pwd.getpwuid(number)
        except KeyError:
            return number
    raise AssertionError("every number from 61300 to 61399 is a named account")


IDENTITY = "[user]\n\tname = Test\n\temail = test@example.invalid\n"
"""Who commits. Without it git makes an address of the machine's name, and refuses one that has no domain."""


class Accounts:
    """Root and the user, with a home, a scratch folder and a `git` configuration each, one build of `tessr` that both
    may read, and the folder that holds them all."""

    def __init__(self, world):
        if sys.platform not in ("linux", "darwin"):
            pytest.skip(f"the clauses on another account are judged on Linux and macOS, not on {sys.platform}")
        reason = without_privilege()
        if reason is not None:
            (pytest.fail if on_github() else pytest.skip)(reason)
        self.world, self.user = world, nameless()
        self.root = Path(os.path.realpath(tempfile.mkdtemp(prefix="tessr-accounts-",
                                                           dir="/tmp" if sys.platform == "darwin" else None)))
        """On macOS, `TMPDIR` lies in a folder that its own account alone may enter."""
        self.root.chmod(0o755)
        self.git_program = real_git(world)
        self.package = package_copy(self.root / "package")
        shims = script(self.root / "shims/tessr", f'exec "{PYTHON}" -m tessr "$@"\n').parent
        self.path = path_first(shims, world.env["PATH"])
        self.runs, self.disks = 0, []
        for uid in (ROOT, self.user):
            for name in ("home", "tmp", "clones"):
                (self.root / f"{name}-{uid}").mkdir()
            write_lf(self.root / f"home-{uid}/.gitconfig", IDENTITY +
                     "[init]\n\tdefaultBranch = main\n[protocol \"file\"]\n\tallow = always\n" + UPKEEP_ENDS)
        write_lf(self.root / ".gitconfig", IDENTITY + UPKEEP_ENDS)  # the test's own steps have their home here (`as_root`)
        self.as_root("chown", "-R", "0:0", str(self.root))
        for name in ("home", "tmp", "clones"):
            self.as_root("chown", "-R", f"{self.user}:{self.user}", str(self.root / f"{name}-{self.user}"))
        self.as_root("chmod", "-R", "a+rX", str(self.root))

    # -- processes ---------------------------------------------------------------------------------------------------

    def environment(self, uid: int, **changed: str | None) -> dict[str, str]:
        """The whole environment of a command of `uid`'s, `changed` laid over it, None taking a name away. Its engine
        ends by itself soon enough for a test that waits for it, and late enough for one that does not."""
        out = {"PATH": self.path, "HOME": str(self.root / f"home-{uid}"), "TMPDIR": str(self.root / f"tmp-{uid}"),
               "PYTHONPATH": str(self.package), "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C.UTF-8",
               "GIT_CONFIG_NOSYSTEM": "1", "TESSR_ENGINE_IDLE_SECONDS": "600"}
        out |= changed
        return {name: value for name, value in out.items() if value is not None}

    def launched(self, uid: int, argv: tuple[str, ...], cwd: Path | None, env: dict[str, str] | None,
                 umask: int, real: int | None = None) -> list[str]:
        self.runs += 1
        folder = Path(self.world.root) / "launches"
        folder.mkdir(exist_ok=True)
        spec = folder / f"{self.runs}.json"
        write_lf(spec, json.dumps({"uid": uid, "umask": umask, "real": real, "cwd": str(cwd or self.root), "argv": list(argv),
                                   "env": self.environment(uid) if env is None else env}))
        become = [] if os.geteuid() == ROOT else ["sudo", "-n"]
        return [*become, PYTHON, "-I", "-c", LAUNCH, str(spec)]

    def run(self, uid: int, *argv: str, cwd: Path | None = None, env: dict[str, str] | None = None,
            umask: int = 0o022, stdin: bytes = b"", seconds: float = 2 * WAIT_SECONDS, real: int | None = None) -> Said:
        """`argv` run by `uid`, its effective account; `real` is its real one, where another account started it."""
        proc = subprocess.Popen(self.launched(uid, argv, cwd, env, umask, real), stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            out, err = proc.communicate(stdin, timeout=seconds)
        except subprocess.TimeoutExpired:
            self.script_as_root(SWEEP, str(self.root))
            out, err = proc.communicate(timeout=WAIT_SECONDS)
            told = Said(proc.returncode, out, err)
            raise AssertionError(f"{' '.join(argv)} as {uid} has not ended within {seconds:g} s; until it was killed: {told}") from None
        return Said(proc.returncode, out, err)

    def left_running(self, uid: int, *argv: str, cwd: Path, env: dict[str, str]) -> subprocess.Popen:
        proc = subprocess.Popen(self.launched(uid, argv, cwd, env, 0o022), stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.world.doors.append(proc)
        return proc

    def ok(self, uid: int, *argv: str, **options) -> str:
        said = self.run(uid, *argv, **options)
        assert said.code == 0, f"{' '.join(argv)} as {uid}: {said}"
        return said.out.decode("utf-8", "replace").strip()

    def as_root(self, *argv: str, cwd: Path | None = None) -> str:
        """A step of the test itself, in which no `tessr` runs."""
        env = {"PATH": self.world.env["PATH"], "HOME": str(self.root)}
        return self.ok(ROOT, *argv, cwd=cwd, env=env)

    def tessr(self, uid: int, clone: Path, *argv: str, **options) -> Said:
        return self.run(uid, *self.command(*argv), cwd=clone, **options)

    def command(self, *argv: str) -> tuple[str, ...]:
        """`tessr <argv>`, its interpreter given an option that names this folder, by which `end` finds it."""
        return PYTHON, "-X", f"accounts={self.root}", "-m", "tessr", *argv

    def posted(self, uid: int, clone: Path, method: str, path: str, environment: dict[str, str]) -> str:
        """The text of the engine's answer to one request of `uid`'s, which proves the key, of a command of
        `environment`: sent past the client, which can refuse first."""
        said = self.run(uid, PYTHON, "-c", POSTED, method, path, json.dumps({"environment": environment,
                                                                            "worktree": str(clone)}), cwd=clone)
        assert said.code == 0, said
        return said.out.decode("utf-8", "replace")

    def script_as_root(self, source: str, *argv: str) -> str:
        return self.as_root(PYTHON, "-I", "-c", source, *argv)

    def end(self) -> None:
        """Every process whose command names the folder killed, each disk of the test's taken away, then the folder
        deleted."""
        self.script_as_root(SWEEP, str(self.root))
        for disk in self.disks:
            self.as_root("umount", "-l", str(disk), cwd=Path("/"))
        self.as_root("rm", "-rf", "--one-file-system" if sys.platform == "linux" else "--", str(self.root),
                     cwd=Path("/"))

    # -- clones ------------------------------------------------------------------------------------------------------

    def clone(self, uid: int, name: str = "clone", folder: Path | None = None, umask: int = 0o022,
              registries: str = REGISTRIES) -> Path:
        """A clone of `uid`'s in `folder`, its own by default, of a bare remote of `uid`'s: `DEC-1` minted, landed, and
        an untracked document that `check` refuses for a citation of `DEC-999`. No engine runs in it, and `DEC-2` is the
        next number. Its remote is a `file://` one: by a plain path, git links the clone's objects to the remote's, and
        a change of owner in one would be one in the other. Root names its own in its `safe.directory`, without which root is
        refused a remote on this machine (ADR-3.2.2, "Nor for a remote")."""
        folder = folder or self.root / f"clones-{uid}"
        home = self.root / f"clones-{uid}"
        remote, seed, clone = home / f"{name}.git", home / f"{name}-seed", folder / name

        def git(cwd: Path, *argv: str) -> None:
            self.ok(uid, self.git_program, *argv, cwd=cwd, umask=umask)

        git(home, "init", "-q", "--bare", str(remote))
        git(home, "init", "-q", str(seed))
        self.write(uid, seed / ".tessera/registries.toml", configured(registries, "origin"))
        git(seed, "add", "-A")
        git(seed, "commit", "-q", "-m", "configuration")
        git(seed, "push", "-q", str(remote), "main")
        git(home, "clone", "-q", f"file://{remote}", str(clone))
        if uid == ROOT:
            self.trusts(remote)
        keys = [part for key in re.findall(r"^\[registries\.(\w+)\]$", registries, re.M) for part in ("--new-ledger", key)]
        begun = self.tessr(uid, clone, "setup", "converge", *keys, umask=umask)
        assert begun.code == 0, f"the clone's first Ledger: {begun}"
        said = self.tessr(uid, clone, "mint", "dec", "First", umask=umask)
        assert said.code == 0, f"the clone's first mint: {said}"
        git(clone, "add", "-A")
        git(clone, "commit", "-q", "-m", "first")
        git(clone, "push", "-q", "origin", "main")
        self.stop(uid, clone)
        self.write(uid, clone / "docs/dec/DEC-7.md", "# DEC-7 — Untracked\n\nSee DEC-999.\n", umask)
        return clone

    def write(self, uid: int, path: Path, text: str, umask: int = 0o022) -> None:
        """`text` at `path`, written as `uid`, its folders made."""
        self.ok(uid, PYTHON, "-I", "-c", "import pathlib, sys\npath = pathlib.Path(sys.argv[1])\n"
                "path.parent.mkdir(parents=True, exist_ok=True)\npath.write_text(sys.argv[2], 'utf-8')\n",
                str(path), text, env=self.environment(uid), umask=umask)

    def trusts(self, *folders: Path) -> None:
        """Root's `safe.directory` naming `folders`."""
        for folder in folders:
            self.ok(ROOT, self.git_program, "config", "--global", "--add", "safe.directory", str(folder))

    def trusts_no_longer(self, folder: Path) -> None:
        self.ok(ROOT, self.git_program, "config", "--global", "--unset-all", "safe.directory", f"^{re.escape(str(folder))}$")

    def trusts_with_remote(self, clone: Path) -> None:
        """Root's `safe.directory` naming `clone` and the repository that its `origin` is: a command that contacts it asks
        for both (ADR-3.2.2, "Nor for a remote")."""
        url = self.ok(ROOT, self.git_program, "config", "--file", str(clone / ".git/config"), "remote.origin.url")
        self.trusts(clone, Path(url.removeprefix("file://")))

    def stop(self, uid: int, clone: Path) -> None:
        """The clone's engine stopped, and one whose start was in flight ended: it would serve on in its place."""
        said = self.tessr(uid, clone, "system", "engine", "stop")
        assert said.code == 0, f"tessr system engine stop as {uid}: {said}"
        self.kill_engines()

    def engines(self) -> list[int]:
        """The pid of each engine that runs in this folder's build, by its command line and its environment's build."""
        lines = run_bounded(["ps", "-axww", "-o", "pid=,command="], capture_output=True, encoding="utf-8",
                            errors="replace").stdout.splitlines()
        return [int(line.split()[0]) for line in lines if "tessr.engine.engine" in line and str(self.root) in line]

    def serving(self, clone: Path) -> int:
        """The pid of the engine that serves `clone`, once it is the only one that runs: a client that waits long starts
        another, which finds the lock held and ends by itself."""
        until = time.monotonic() + WAIT_SECONDS
        while True:
            said = self.run(ROOT, "cat", str(clone / ".git/tessera/engine.json"))
            pid = json.loads(said.out)["pid"] if said.code == 0 else None
            if (found := self.engines()) == [pid]:
                return pid
            assert time.monotonic() < until, f"engines {found} run, and {pid} serves"
            time.sleep(0.05)

    def kill_engines(self) -> None:
        for pid in self.engines():
            self.as_root("sh", "-c", 'kill -9 "$1" 2>/dev/null || :', "sh", str(pid))  # it may have ended by itself
        self.no_engine("once killed")

    def no_engine(self, when: str, seconds: float = WAIT_SECONDS) -> None:
        until = time.monotonic() + seconds
        while self.engines():
            assert time.monotonic() < until, f"an engine still runs {when}: {self.engines()}"
            time.sleep(0.02)

    def tree(self, folder: Path) -> dict[str, tuple]:
        """Each path below `folder`: its kind and mode, owner, size, time of change and, for a link, what it names."""
        return json.loads(self.script_as_root(TREE, str(folder)))

    def scoped(self, uid: int, folder: Path | None = None) -> Path:
        """`clone`, which cites an Entry of a Scope, `pub`, another remote of `uid`'s; the Scope's store is fetched."""
        pub = self.clone(uid, "pub")
        clone = self.clone(uid, "clone", folder)
        remote = pub.parent / "pub.git"
        text = (clone / ".tessera/registries.toml").read_text("utf-8")
        self.write(uid, clone / ".tessera/registries.toml", text + f'\n[scopes.pub]\nurl = "{remote.as_posix()}"\n')
        self.write(uid, clone / "docs/notes.md", f"# Notes\n\nSee {CITED}.\n")
        for argv in (("add", ".tessera", "docs/notes.md"), ("commit", "-q", "-m", "scope"), ("push", "-q", "origin", "main")):
            self.ok(uid, self.git_program, *argv, cwd=clone)
        said = self.tessr(uid, clone, "system", "fetch")
        assert said.code == 0, f"the Scope's first fetch: {said}"
        self.stop(uid, clone)
        assert self.stores(clone), "the premise: a Scope's store"
        return clone

    def stores(self, clone: Path) -> list[str]:
        """Each git directory below the clone's own: a Scope's store, and an object view, which has no store of its own
        (ADR-29.2.5)."""
        below = self.tree(clone / ".git/tessera")
        found = {path.rpartition("/")[0] for path in below if path.endswith("/HEAD")}
        return sorted(folder for folder in found if f"{folder}/objects" in below or folder.split("/")[-2:-1] == ["view"])

    # -- programs ----------------------------------------------------------------------------------------------------

    def open_log(self, name: str) -> Path:
        """A file that every account may write."""
        path = self.root / f"open-{name}"
        self.as_root("sh", "-c", f'mkdir -p "{path}" && chmod 0777 "{path}" && : > "{path}/log" && '
                                 f'chmod 0666 "{path}/log"')
        return path / "log"

    def small_disk(self, megabytes: int) -> Path:
        """A disk of its own, in memory, that the user may write."""
        if sys.platform != "linux":
            pytest.skip("the test's own disk is a tmpfs, which Linux alone has")
        folder = self.root / f"disk-{len(self.disks)}"
        self.as_root("mkdir", str(folder))
        self.as_root("mount", "-t", "tmpfs", "-o", f"size={megabytes}m,uid={self.user},gid={self.user},mode=0755", "tmpfs", str(folder))
        self.disks.append(folder)
        return folder

    def released_git(self, version: str, folder: str = "") -> Path | None:
        """The `git` released as `version`, from the `folder`, its name where not given, in the one that `RELEASED_GITS` names;
        None where there is none. The packages are unpacked, not installed, so it is told where its own programs are."""
        kept = os.environ.get(RELEASED_GITS)
        if not kept or sys.platform != "linux":
            return None
        made, target = Path(kept) / (folder or version) / "usr", self.root / "gits" / (folder or version)
        if folder and not made.exists():
            return None
        self.as_root("mkdir", "-p", str(target))
        self.as_root("cp", "-R", "-P", str(made / "bin"), str(made / "lib"), str(target))
        program = self.program(f"git-{folder or version}/git", f'GIT_EXEC_PATH="{target}/lib/git-core" exec "{target}/bin/git" "$@"\n')
        said = self.ok(self.user, str(program), "--version")
        assert said == f"git version {version}", f"the premise: the released git: {said}"
        return program

    def program(self, name: str, text: str) -> Path:
        """A shell script that every account may run."""
        made = script(Path(self.world.root) / "programs" / name, text)
        text = made.read_text("utf-8").replace("#!/bin/sh\n", "#!/bin/sh -p\n", 1)  # it stays its caller's effective account
        write_lf(made, text)
        target = self.root / "programs" / name.replace("/", "-") / Path(name).name
        self.as_root("mkdir", "-p", str(target.parent))
        self.as_root("cp", str(made), str(target))
        self.as_root("chmod", "-R", "a+rX", str(self.root / "programs"))
        self.as_root("chmod", "a+x", str(target))
        return target


TREE = """import json, os, sys
out = {}
for folder, folders, files in os.walk(sys.argv[1]):
    for name in [*folders, *files]:
        path = os.path.join(folder, name)
        try:
            stat = os.lstat(path)
        except FileNotFoundError:
            continue
        file = not os.path.isdir(path) or os.path.islink(path)
        out[os.path.relpath(path, sys.argv[1])] = (stat.st_mode, stat.st_uid, stat.st_size if file else 0,
            stat.st_mtime_ns if file else 0, os.readlink(path) if os.path.islink(path) else None)
print(json.dumps(out))
"""


POSTED = """import http.client, json, secrets, sys
from pathlib import Path
from tessr import API_VERSION
from tessr.foundation import wire
method, path, body = sys.argv[1:]
runtime = Path(".git/tessera")
endpoint = json.loads((runtime / "engine.json").read_text())
clone = (runtime / "clone-id").read_text().splitlines()[0]
named, nonce = wire.git_dir_header(Path(".git").resolve().as_posix()), secrets.token_hex(wire.NONCE_BYTES)
proof = wire.client_proof(endpoint["key"], nonce, clone, named, method, path)
conn = http.client.HTTPConnection("127.0.0.1", endpoint["port"], timeout=60)
conn.request(method, path, body.encode(), {"Authorization": f"{wire.PROOF_SCHEME} {proof}", wire.NONCE_HEADER: nonce,
             wire.GIT_DIR_HEADER: named, wire.BUILD_HEADER: endpoint["build"], "X-Tessera-API": str(API_VERSION)})
print(conn.getresponse().read().decode())
"""


def lines(path: Path) -> list[str]:
    return path.read_text("utf-8", "replace").splitlines()


def refused_at_once(two: Accounts, ask, found: str | tuple[str, ...] = "", following: str = "", tries: int = 3) -> str:
    """What `ask` gives is the refusal (`refused`), and it waited for nothing: it takes less than the criterion's second more
    than a `tessr --version` run just before it, which asks neither git nor an engine. So the time that a slow machine
    needs to start a `tessr` is in both, and what waits, waits 2 s at least. The first of `tries` that does is enough, since
    a loaded machine makes one late, and a wait makes all of them late. Its `next`."""
    took = []
    for _ in range(tries):
        began = time.monotonic()
        two.ok(ROOT, *two.command("--version"))
        between = time.monotonic()
        said = ask()
        took.append((round(between - began, 2), round(time.monotonic() - between, 2)))
        following_said = refused(said, found, following)
        if took[-1][1] < took[-1][0] + AT_ONCE_SECONDS:
            return following_said
    raise AssertionError(f"refused, but later than {AT_ONCE_SECONDS:g} s after a `tessr --version` would end: {took} s\n{said}")


SUDO_NEXT = "run it from your own account's shell, without sudo; if this is a shell that sudo opened, leave it first"
"""The `next` of a command that `sudo` runs."""


def as_owner(uid: int, owned: str = "clone") -> str:
    """The `next` of root's command in the clone, or the knowledge folder, of `uid`, an account with no name here."""
    return (f"run it as the account that owns the {owned} (user id {uid}); in a container or a CI job, start the job as "
            "that user")


def refused(said: Said, found: str | tuple[str, ...] = "", following: str = "", code: str = UNREACHABLE) -> str:
    """`said` is the refusal `code`, its `found` holding each of `found` and its `next` being `following`, where they
    are given. Its `next`."""
    text = (said.out + said.err).decode("utf-8", "replace")
    assert said.code != 0 and code in text, f"not refused {code}: {said}"
    said_found = re.search(r", found (.*)$", text, re.M)
    said_next = re.search(r"^\s*next: (.*)$", text, re.M)
    for name in (found,) if isinstance(found, str) else found:
        assert said_found is not None and name in said_found[1], f"`found` does not name {name}: {said}"
    if following:
        assert said_next is not None and said_next[1] == following, f"`next` is not {following!r}: {said}"
    return said_next[1] if said_next is not None else ""


SET_ASIDE = re.compile(r"once no tessr engine of (\S+) runs, by default 10 minutes after its last request, put a copy of your "
                       r"own in its place, then run the command again: "
                       r"(\( cd .+ && mkdir tessera\.(\d+)\.new && (?:cp -RP .+ tessera\.\3\.new && )?mv tessera "
                       r"tessera\.\3 && mv tessera\.\3\.new tessera \))")
"""The user's way out of what root left under `$GIT_DIR/tessera/`."""
IN_PLACE = re.compile(r"while no other git or tessr runs in this clone, put a copy of your own in their place, then run the "
                      r'command again: (\( cd .+ && for p in .+; do \[ ! -e "\$p\.(\d+)\.new" \] && '
                      r'cp -RP "\$p" "\$p\.\2\.new" && mv "\$p" "\$p\.\2" && mv "\$p\.\2\.new" "\$p" \|\| exit 1; done \))')
"""The user's way out of what root's git left elsewhere in the git directory."""
ASIDE = re.compile(r"once no tessr engine runs in this clone, by default 10 minutes after its last request: move (.*) "
                   r"out of the way, then run the command again")
"""What to do with a log or a lock that is no regular file."""


def set_aside(two: Accounts, clone: Path, *argv: str) -> None:
    """The user's command names what is in its way within a second, and what its `next` says is run as printed."""
    following = refused_at_once(two, lambda: two.tessr(two.user, clone, *(argv or ("check",)), seconds=30), found="root")
    told = SET_ASIDE.fullmatch(following)
    assert told is not None and told[1] == "root", f"`next` is the user's own way out: {following!r}"
    moved = two.run(two.user, "sh", "-c", told[2], cwd=clone)
    assert moved.code == 0, f"the line copies what the user may read, and exits 0: {moved}"
