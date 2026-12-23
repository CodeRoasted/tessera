"""What root's `tessr` leaves on the disk, and where (ADR-3.2.2, "Another account"): no other account opens its
`engine.json`, a lock or a log, since whoever reads that key runs programs as root; the rest is readable; and nothing is
put in a folder of the user's that `TMPDIR` or `HOME` names."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

from support import kbimport
from support.accounts import PYTHON, ROOT, Accounts, refused, set_aside
from support.kbrepos import Sandbox, scoped_fixture

UMASKS = [0, 0o022, 0o077]
OPENED = """import json, os, sys
out = []
for folder, _, files in os.walk(sys.argv[1]):
    for name in files:
        path = os.path.join(folder, name)
        for how, flag in (("read", os.O_RDONLY), ("written", os.O_WRONLY)):
            try:
                os.close(os.open(path, flag | os.O_NONBLOCK))
            except OSError:
                continue
            out.append([path, how])
print(json.dumps(out))
"""


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def refuses_the_document(said) -> bool:
    return said.code == 1 and b"DEC-999" in said.err


def is_secret(path: str) -> bool:
    return Path(path).name == "engine.json" or path.endswith((".lock", ".log"))


def secrets(two, clone: Path) -> dict[str, tuple[int, int]]:
    """Mode and owner of `engine.json`, each lock and each log of the clone, what was set aside included."""
    return {path: (mode & 0o7777, owner) for path, (mode, owner, *_) in two.tree(clone / ".git").items()
            if path.startswith("tessera") and is_secret(path)}


def opened_by_the_user(two, clone: Path, of_root: set[str]) -> list[list[str]]:
    """Of the files at `of_root`, those that the user can open, and how."""
    said = json.loads(two.ok(two.user, PYTHON, "-I", "-c", OPENED, str(clone / ".git")))
    return [[path, how] for path, how in said if str(Path(path).relative_to(clone / ".git")) in of_root]


def door(two, clone: Path, umask: int) -> None:
    call = {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                                                        "clientInfo": {"name": "claude-code", "version": "1"}}}
    brief = {"id": 2, "method": "tools/call", "params": {"name": "brief", "arguments": {"address": "DEC-1"}}}
    stdin = b"".join(json.dumps({"jsonrpc": "2.0", **one}).encode() + b"\n"
                     for one in (call, {"method": "notifications/initialized", "params": {}}, brief))
    said = two.tessr(ROOT, clone, "system", "mcp", "--client", "claude-code", stdin=stdin, umask=umask)
    assert b"First" in said.out, f"root's MCP door answers: {said}"


@pytest.mark.parametrize("umask", UMASKS, ids=lambda umask: f"umask {umask:03o}")
@pytest.mark.parametrize("whose", ["root's clone", "the user's clone"])
def test_no_other_account_opens_root_s_key_its_locks_or_its_logs(two, whose, umask):
    # refs: AC-draft-6aa761-1
    clone = two.clone(ROOT if whose == "root's clone" else two.user)
    if whose == "the user's clone":
        two.trusts(clone)
    two.as_root("rm", "-rf", str(clone / ".git/tessera"))
    assert refuses_the_document(two.tessr(ROOT, clone, "check", umask=umask))
    door(two, clone, umask)
    left = secrets(two, clone)
    names = {Path(path).name for path in left}
    assert {"engine.json", "engine.lock", "engine.log", "mcp.log"} <= names, f"the premise: root's files: {left}"
    wrong = {path: f"{mode:04o} of {owner}" for path, (mode, owner) in left.items() if (mode, owner) != (0o600, ROOT)}
    assert not wrong, f"root's key, locks and logs are root's and of mode 0600: {wrong}"
    assert opened_by_the_user(two, clone, set(left)) == [], "opened while root's engine runs"
    two.kill_engines()
    assert opened_by_the_user(two, clone, set(left)) == [], "opened once root's engine has ended"
    if whose == "the user's clone":
        set_aside(two, clone)
        of_root = {path for path, (_, owner) in secrets(two, clone).items() if owner == ROOT}
        assert of_root, "the premise: root's files, set aside"
        assert opened_by_the_user(two, clone, of_root) == [], "opened once the user did what `next` says"


@pytest.mark.parametrize("umask", [0o027, 0o077], ids=lambda umask: f"umask {umask:03o}")
def test_the_user_reads_the_pack_and_the_ledger_that_root_brought(two, umask):
    # refs: AC-draft-6aa761-1
    """The user's clone is a partial one, on a commit behind the remote's branch, and lacks a document of that branch
    that cites a number never allocated. Root's `check` of the branch fetches it, and root's `mint` writes a Ledger."""
    first = two.clone(two.user)
    remote, clone = first.parent / "clone.git", first.parent / "partial"
    git = two.git_program
    two.ok(two.user, git, "config", "uploadpack.allowFilter", "true", cwd=remote)
    two.ok(two.user, git, "config", "uploadpack.allowAnySHA1InWant", "true", cwd=remote)
    two.ok(two.user, git, "clone", "-q", "--filter=blob:none", f"file://{remote}", str(clone))
    two.write(two.user, first / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nThe remote's, which cites DEC-999.\n")
    for argv in (("add", "docs/dec/DEC-1.md"), ("commit", "-q", "-m", "edited"), ("push", "-q", "origin", "main")):
        two.ok(two.user, git, *argv, cwd=first)
    two.ok(two.user, git, "fetch", "-q", cwd=clone)
    lacking = two.environment(ROOT, GIT_NO_LAZY_FETCH="1", GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="safe.directory",
                              GIT_CONFIG_VALUE_0="*")
    blob = two.ok(two.user, git, "rev-parse", "origin/main:docs/dec/DEC-1.md", cwd=clone)
    assert two.run(ROOT, git, "cat-file", "-e", blob, cwd=clone, env=lacking).code, "the premise: the clone lacks it"
    two.trusts(clone, remote)
    said = two.tessr(ROOT, clone, "check", "--tree", "default", umask=umask)
    assert refuses_the_document(said), said
    minted = two.tessr(ROOT, clone, "mint", "dec", "Root's", umask=umask)
    assert minted.code == 0, minted
    two.kill_engines()
    assert two.run(ROOT, git, "cat-file", "-e", blob, cwd=clone, env=lacking).code == 0, "the premise: root brought it"
    listing = ("for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera")
    ledger = two.ok(ROOT, git, *listing, cwd=clone)
    assert ledger, "the premise: root's refs"
    two.as_root("rm", "-rf", str(clone / ".git/tessera"))  # what lies there has its own way out, and its own tests
    unread = {path: f"{mode & 0o7777:04o}" for path, (mode, owner, *_) in two.tree(clone / ".git").items()
              if owner == ROOT and not mode & 0o004}
    assert not unread, f"files of root's that the user cannot read: {unread}"
    listed = two.ok(two.user, git, *listing, cwd=clone)
    assert listed == ledger, f"git lists the Ledger to the user:\n{ledger}\n{listed}"
    said = two.tessr(two.user, clone, "check", "--tree", "default")
    assert refuses_the_document(said), f"the user's own answer: {said}"


def test_a_tmpdir_of_the_user_s_receives_nothing_of_root_s(two):
    # refs: AC-draft-6aa761-1
    """A folder's time of change moves with each name made or taken away in it, so a file that is gone again shows."""
    clone, folder = two.scoped(ROOT), two.root / f"tmp-{two.user}"
    two.as_root("rm", "-rf", str(clone / ".git/tessera"))
    changed = ("stat", "-c", "%y") if sys.platform == "linux" else ("stat", "-f", "%Fm")
    env = two.environment(ROOT, TMPDIR=str(folder))
    wrong = []
    for argv, codes in ((("check",), (1,)), (("mint", "dec", "Second"), (0,)), (("system", "fetch"), (0,))):
        before = two.as_root(*changed, str(folder))
        said = two.tessr(ROOT, clone, *argv, env=env)
        two.stop(ROOT, clone)
        assert said.code in codes, said
        if two.as_root(*changed, str(folder)) != before:
            wrong.append(" ".join(argv))
    assert not wrong, f"root's tessr made a file in the user's folder: {wrong}"
    assert two.tree(folder) == {}


@pytest.mark.parametrize("cache", ["holds a link", "does not exist"])
def test_a_knowledge_folder_s_cache_is_root_s_own(two, tmp_path, cache):
    # refs: AC-draft-6aa761-1
    """`HOME` is the user's, as after `su -m`: there the user can put a link at the name of a file that root's engine
    writes. The knowledge folder itself is one that everyone may read."""
    box = Sandbox(tmp_path / "box")
    try:
        file = kbimport.exported(box, scoped_fixture(box), tmp_path / "out")
        made = kbimport.folder(tmp_path / "reader/kb", [file], kbimport.trust(trusted=(file.name,)))
    finally:
        box.stop()
    folder, home, outside = two.root / "reader/kb", two.root / f"home-{two.user}", two.root / "outside"
    two.as_root("cp", "-R", str(made.parent), str(folder.parent))
    two.as_root("sh", "-c", f'chown -R 0:0 "{folder.parent}" && chmod -R a+rX "{folder.parent}" && mkdir "{outside}" && '
                            f'echo outside > "{outside}/file"')
    named = {"HOME": str(home), "TESSR_KB_DIR": str(folder), "XDG_CACHE_HOME": None}
    if cache == "holds a link":
        said = two.tessr(two.user, folder.parent, "find", "adr", "engine", env=two.environment(two.user, **named))
        assert said.code == 0, f"the premise: the knowledge folder answers the user: {said}"
        two.kill_engines()
        logs = [path for path in two.tree(home / ".cache") if path.endswith("/engine.log")]
        assert len(logs) == 1, f"the premise: the user's engine names its folder: {logs}"
        two.ok(two.user, "ln", "-sf", str(outside / "file"), str(home / ".cache" / logs[0]))
    before = (two.tree(home), two.tree(outside))
    env = two.environment(ROOT, **named)
    said = two.tessr(ROOT, folder.parent, "find", "adr", "engine", env=env)
    engines = two.engines()
    two.kill_engines()
    after = (two.tree(home), two.tree(outside))
    changed = [path for was, now in zip(before, after) for path in {*was, *now} if was.get(path) != now.get(path)]
    assert not changed, f"root's tessr wrote in the user's folder, or outside: {sorted(changed)[:5]}"
    refused(said, found=str(two.user), following="set XDG_CACHE_HOME to a folder of root's, then run the command again")
    assert engines == [], "root's command started an engine"
    under_sudo = two.tessr(ROOT, folder.parent, "find", "adr", "engine", env={**env, "SUDO_UID": str(two.user)})
    refused(under_sudo, following="run it without sudo")
    own = two.root / "cache-of-root"
    two.as_root("mkdir", str(own))
    said = two.tessr(ROOT, folder.parent, "find", "adr", "engine", env={**env, "XDG_CACHE_HOME": str(own)})
    assert said.code == 0 and re.search(rb"ADR-\d", said.out), f"answered once `next` is done: {said}"
