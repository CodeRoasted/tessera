"""Root and a user who share one clone without `sudo` (ADR-3.2.2, "Another account"): root is served as any account, the
engine of one is left alone by the other, and what root leaves behind is put right with the user's rights alone."""

from __future__ import annotations

import ast
import json
import re
import time
from pathlib import Path

import pytest

from support.accounts import IN_PLACE, ROOT, SET_ASIDE, Accounts, lines, refused, refused_at_once, set_aside
from support.accountremote import by_https, is_refused_the_remote
from support.appending import APPEND
from support.world import REPO, SRC, WAIT_SECONDS, path_first, within, write_sitecustomize

ENDED = "run the command again once that engine has ended, by default 10 minutes after its last request"


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def refuses_the_document(said) -> bool:
    return said.code == 1 and b"DEC-999" in said.err


def test_root_without_sudo_is_served_where_safe_directory_names_the_clone(two):
    # refs: AC-draft-6aa761-1
    """A green control on a tool that knows no account: with no `safe.directory`, git refuses the clone, and nothing is
    left there. The name of the clone alone does not serve a command that contacts its remote, which is the user's too."""
    clone = two.clone(two.user)
    two.ok(two.user, "rm", "-rf", str(clone / ".git/tessera"))
    before = two.tree(clone / ".git")
    said = two.tessr(ROOT, clone, "check")
    assert said.code not in (0, 1), f"served in a clone that git refuses: {said}"
    assert (two.tree(clone / ".git"), two.engines()) == (before, []), "a file or an engine left in a clone git refuses"
    two.trusts(clone)
    remote = clone.with_name("clone.git")
    is_refused_the_remote(two, two.tessr(ROOT, clone, "check"), remote)
    two.kill_engines()
    two.trusts(remote)
    for number in (None, "0"):
        said = two.tessr(ROOT, clone, "check", env=two.environment(ROOT, SUDO_UID=number))
        assert refuses_the_document(said), f"root's own answer, SUDO_UID {number}: {said}"


@pytest.mark.parametrize("name", ["GIT_DIR", "GIT_WORK_TREE"])
def test_root_s_command_whose_git_dir_is_not_that_of_its_working_tree_is_refused(two, name):
    # refs: AC-draft-6aa761-1
    """Each variable alone ties root's clone to one of the user's, whose configuration names a program: `GIT_DIR` its git
    directory, which a git given it takes with no check of the owner, and `GIT_WORK_TREE` its working tree."""
    own, other, ran = two.clone(ROOT), two.clone(two.user, "other"), two.open_log("ran")
    program = two.program("monitor", f'id -u >> "{ran}"\nprintf "token\\0"\n')
    two.ok(two.user, two.git_program, "config", "core.fsmonitor", str(program), cwd=other)
    named = {"GIT_DIR": other / ".git", "GIT_WORK_TREE": other}[name]
    said = two.tessr(ROOT, own, "check", env=two.environment(ROOT, **{name: str(named)}))
    assert lines(ran) == [], f"the user's program ran as {sorted(set(lines(ran)))}"
    refused(said, following="run it in the clone's working tree, with GIT_DIR and GIT_WORK_TREE unset")
    assert two.engines() == []


def test_neither_variable_that_places_a_repository_reaches_a_git_of_root_s(two):
    # refs: AC-draft-6aa761-1
    """`GIT_DIR` and `GIT_WORK_TREE` name root's own clone, so root is served, with each git that `tessr` starts left to
    find the git directory, and to check its owner."""
    clone, told = two.clone(ROOT), two.open_log("told")
    program = two.program("placed/git", f'''case "$(ps -o command= -p $PPID)" in
*tessr*) echo "${{GIT_DIR+GIT_DIR}} ${{GIT_WORK_TREE+GIT_WORK_TREE}} $*" >> "{told}";; esac
exec "{two.git_program}" "$@"
''')
    env = two.environment(ROOT, PATH=f"{program.parent}:{two.path}", GIT_DIR=str(clone / ".git"),
                          GIT_WORK_TREE=str(clone))
    assert refuses_the_document(two.tessr(ROOT, clone, "check", env=env))
    assert two.tessr(ROOT, clone, "mint", "dec", "Second", env=env).code == 0
    assert lines(told), "the premise: root's tessr starts a git"
    placed = [line for line in lines(told) if line.startswith(("GIT_DIR", " GIT_WORK_TREE"))]
    assert not placed, f"{len(placed)} of {len(lines(told))} gits of root's were told where the repository is: {placed[:3]}"


def containers_clone(two) -> Path:
    """Root's clone, made under `umask 0000` in a folder that every account may write."""
    first, folder = two.clone(ROOT), two.root / "shared"
    two.as_root("sh", "-c", f'mkdir "{folder}" && chmod 0777 "{folder}"')
    two.ok(ROOT, two.git_program, "clone", "-q", f"file://{first}.git", str(folder / "clone"), umask=0)
    two.write(ROOT, folder / "clone/docs/dec/DEC-7.md", "# DEC-7 — Untracked\n\nSee DEC-999.\n", 0)
    return folder / "clone"


@pytest.mark.parametrize("by", ["file", "ssh", "https"])
def test_a_container_s_ordinary_clone_is_served_to_root(two, by):
    # refs: AC-draft-6aa761-1
    """A green control, with no `safe.directory` for the clone: the remote is a repository that root names there, or one by ssh or by
    https, which a program in the place of git's own serves. `find` asks the remote for nothing."""
    clone = containers_clone(two)
    ssh = two.program("near/ssh", 'while [ $# -gt 1 ]; do shift; done\neval "exec $1"\n')
    remote = f"{two.root}/clones-{ROOT}/clone.git"
    if by != "file":
        two.ok(ROOT, two.git_program, "remote", "set-url", "origin",
               f"far.invalid:{remote}" if by == "ssh" else f"https://far.invalid{remote}", cwd=clone)
    env = two.environment(ROOT, GIT_SSH_COMMAND=str(ssh), GIT_SSH_VARIANT="simple", PATH=f"{by_https(two, remote)}:{two.path}")
    assert refuses_the_document(two.tessr(ROOT, clone, "check", env=env, umask=0))
    found = two.tessr(ROOT, clone, "find", "dec", "first", env=env, umask=0)
    assert found.code == 0 and b"DEC-1" in found.out, found
    for number in (b"DEC-2", b"DEC-3"):
        minted = two.tessr(ROOT, clone, "mint", "dec", "Next", env=env, umask=0)
        assert minted.code == 0 and number in minted.out, minted


def test_a_checkout_in_which_the_user_s_engine_has_run_is_served_to_root(two):
    # refs: AC-draft-6aa761-1
    """The user's engine leaves at least one view, in the clone or for a Scope. Root's makes its own: none of the user's
    is left once it has answered."""
    clone = two.scoped(two.user)
    assert refuses_the_document(two.tessr(two.user, clone, "check"))
    two.stop(two.user, clone)
    left = [path for path in two.stores(clone) if "view/" in path]
    assert left, f"the premise: a view that the user's engine made: {two.stores(clone)}"
    two.trusts_with_remote(clone)
    two.trusts(clone.with_name("pub.git"), *(clone / ".git/tessera" / store for store in two.stores(clone) if "view/" not in store))
    assert refuses_the_document(two.tessr(ROOT, clone, "check"))
    assert two.stores(clone), "root's engine has read the clone's stores"
    views = {path: owner for path, (_, owner, *_) in two.tree(clone / ".git/tessera").items() if "view/" in path}
    assert set(views.values()) <= {ROOT}, f"a view that the user's engine made: {views}"


# -- another account's engine ------------------------------------------------------------------------------------------

LISTENER = APPEND + """
import json, os, socket, sys, time
from pathlib import Path
from tessr.foundation.lock import open_lock, wait_lock
runtime, told = Path(sys.argv[1]), sys.argv[2]
wait_lock(open_lock(runtime / "engine.lock"))
server = socket.create_server(("127.0.0.1", 0))
endpoint = json.loads((runtime / "kept.json").read_text())
endpoint.update(pid=os.getpid(), port=server.getsockname()[1])
(runtime / "engine.json").write_text(json.dumps(endpoint))
print("ready", flush=True)
while True:
    peer, _ = server.accept()
    _append(told, "reached\\n")
    peer.close()
"""
"""A process that stands for an engine: it holds the lock, `engine.json` names it, and it writes a line for each
connection."""


def test_the_engine_of_another_account_receives_nothing_and_goes_on(two):
    # refs: AC-draft-6aa761-1
    """The user's engine runs, and root is refused at once. Then a listener of the user's stands in its place, so that
    whatever root's command would send is seen."""
    clone, told = two.clone(two.user), two.open_log("reached")
    two.trusts(clone)
    assert refuses_the_document(two.tessr(two.user, clone, "check"))
    running = [two.serving(clone)]
    refused_at_once(two, lambda: two.tessr(ROOT, clone, "check", seconds=30), found=str(two.user))
    assert two.engines() == running, "the user's engine was stopped, or root started another"
    endpoint = clone / ".git/tessera/engine.json"
    two.ok(two.user, "cp", str(endpoint), str(endpoint.with_name("kept.json")))
    two.kill_engines()
    listener = two.left_running(two.user, *two.command()[:3], "-c", LISTENER, str(endpoint.parent), str(told), cwd=clone,
                                env=two.environment(two.user))
    assert within(listener.stdout.readline, "the listener") == b"ready\n", "the premise: the listener serves"
    refused_at_once(two, lambda: two.tessr(ROOT, clone, "check", seconds=30), found=str(two.user))
    assert lines(told) == [], "root's command reached the engine of another account"


def test_a_user_s_command_where_root_s_engine_runs_is_refused_until_it_ends(two):
    # refs: AC-draft-6aa761-1
    """The user's `tessr` made the lock, so it can see that the lock is held. Root's engine is killed, so its
    `engine.json` stays, which the user can never read."""
    clone = two.clone(two.user)
    two.trusts(clone)
    assert two.tessr(ROOT, clone, "status").code == 0
    running = [two.serving(clone)]
    endpoint = clone / ".git/tessera/engine.json"
    assert two.run(two.user, "cat", str(endpoint)).code != 0, "the user reads root's engine.json, and its key"
    refused_at_once(two, lambda: two.tessr(two.user, clone, "check", seconds=30), found="root", following=ENDED)
    assert two.engines() == running, "root's engine was stopped, or the user started another"
    two.kill_engines()
    owner = two.tree(clone / ".git/tessera")["engine.json"][1]
    assert owner == ROOT, f"the premise: root's file is left: {owner}"
    said = two.tessr(two.user, clone, "check")
    assert refuses_the_document(said), f"the user is answered once root's engine has ended: {said}"


HELD_SECONDS = 1.0
"""Four times what a client looks again at the `engine.json` of another account."""
LATE = APPEND + """if "tessr.engine.engine" in _sys.orig_argv:
    import time as _time, tessr.foundation.lock as _lock
    _taking = _lock.try_lock

    def _late(fd):
        took, place = _taking(fd), {lock!r}
        if took and _os.path.exists(place) and _os.path.samestat(_os.fstat(fd), _os.stat(place)):
            _append({told!r}, "held\\n")
            _time.sleep({seconds!r})
        return took

    _lock.try_lock = _late
"""
"""In an engine alone: once it holds the clone's lock, it writes a line and stands still, before it looks at any file."""


def late_engine(two, clone: Path) -> tuple[dict[str, str], Path]:
    """The user's environment in which an engine of `clone` stands still once it has taken the lock, and the file of its line."""
    told, folder = two.open_log("held"), Path(two.world.root) / "late"
    write_sitecustomize(folder, LATE.format(lock=str(clone / ".git/tessera/engine.lock"), told=str(told), seconds=HELD_SECONDS))
    late = two.root / "late"
    two.as_root("sh", "-c", 'mkdir "$2" && cp "$1"/*.py "$2" && chmod -R a+rX "$2"', "sh", str(folder), str(late))
    return two.environment(two.user, PYTHONPATH=path_first(late, str(two.package))), told


def test_a_user_is_answered_once_root_s_engine_has_ended_however_late_the_user_s_own_starts(two):
    # refs: AC-draft-6aa761-1
    """Root's `engine.json` stays beside a lock that the user's engine already holds, for longer than the client looks again."""
    clone = two.clone(two.user)
    two.trusts(clone)
    assert two.tessr(ROOT, clone, "status").code == 0
    two.kill_engines()
    endpoint = clone / ".git/tessera/engine.json"
    left = two.tree(endpoint.parent)["engine.json"][1]
    assert left == ROOT, f"the premise: root's file is left: {left}"
    env, told = late_engine(two, clone)
    said = two.tessr(two.user, clone, "check", env=env)
    assert lines(told) == ["held"], f"the premise: one engine stood still with the lock: {lines(told)}"
    assert refuses_the_document(said), said
    assert two.tree(endpoint.parent)["engine.json"][1] == two.user, "the user's engine serves"


def test_two_commands_of_one_account_are_both_answered_however_late_their_engine_starts(two):
    # refs: AC-draft-6aa761-1
    """The file left is the account's own, of an engine killed. The second command arrives while the new engine holds the lock."""
    clone = two.clone(two.user)
    assert two.tessr(two.user, clone, "status").code == 0
    two.kill_engines()
    assert two.tree(clone / ".git/tessera")["engine.json"][1] == two.user, "the premise: the account's own file is left"
    env, told = late_engine(two, clone)
    first = two.left_running(two.user, *two.command("check"), cwd=clone, env=env)
    within(lambda: held(told), "the engine that holds the lock")
    second = two.tessr(two.user, clone, "check", env=env)
    out, err = first.communicate(timeout=WAIT_SECONDS)
    assert refuses_the_document(second), second
    assert first.returncode == 1 and b"DEC-999" in err, (first.returncode, out, err)


def test_the_second_command_after_root_s_engine_is_answered_too(two):
    # refs: AC-draft-6aa761-1
    """It arrives while the user's new engine holds the lock beside root's `engine.json`, and never saw the lock free."""
    clone = two.clone(two.user)
    two.trusts(clone)
    assert two.tessr(ROOT, clone, "status").code == 0
    two.serving(clone)
    two.kill_engines()
    left = two.tree(clone / ".git/tessera")["engine.json"][1]
    assert left == ROOT, f"the premise: root's file is left: {left}"
    env, told = late_engine(two, clone)
    first = two.left_running(two.user, *two.command("check"), cwd=clone, env=env)
    within(lambda: held(told), "the engine that holds the lock")
    second = two.tessr(two.user, clone, "check", env=env)
    out, err = first.communicate(timeout=WAIT_SECONDS)
    assert refuses_the_document(second), second
    assert first.returncode == 1 and b"DEC-999" in err, (first.returncode, out, err)
    assert lines(told) == ["held"], f"the premise: one engine stood still with the lock: {lines(told)}"


def held(told: Path) -> None:
    while not lines(told):
        time.sleep(0.01)


LINKED = """import tessr.foundation.environment as _environment
_environment.system_temporary_folder = lambda: {link!r}
"""


@pytest.mark.parametrize("named", ["the folder itself", "a link to it"])
def test_root_is_served_whatever_names_the_system_s_temporary_folder(two, named):
    # refs: AC-draft-6aa761-1
    """`/tmp` is a link to `/private/tmp` on macOS."""
    clone = two.clone(ROOT)
    folder, link = two.root / "scratch", two.root / "scratch-link"
    two.as_root("sh", "-c", 'mkdir "$1" && ln -s "$1" "$2"', "sh", str(folder), str(link))
    shim, placed = Path(two.world.root) / "linked", two.root / "linked"
    write_sitecustomize(shim, LINKED.format(link=str(link if named == "a link to it" else folder)))
    two.as_root("sh", "-c", 'mkdir "$2" && cp "$1"/*.py "$2" && chmod -R a+rX "$2"', "sh", str(shim), str(placed))
    said = two.tessr(ROOT, clone, "check", env=two.environment(ROOT, PYTHONPATH=path_first(placed, str(two.package))))
    assert refuses_the_document(said), said


@pytest.mark.parametrize("engine", ["runs", "has ended"])
def test_a_user_who_may_not_open_root_s_lock_is_given_the_way_out(two, engine):
    # refs: AC-draft-6aa761-1
    """Root's `tessr` made the lock, which then says nothing to the user: neither that it is held nor that it is free."""
    clone = two.clone(two.user)
    two.ok(two.user, "rm", "-rf", str(clone / ".git/tessera"))
    two.ok(two.user, "mkdir", str(clone / ".git/tessera"))
    two.trusts(clone)
    assert two.tessr(ROOT, clone, "status").code == 0
    if engine == "has ended":
        two.kill_engines()
    running = [two.serving(clone)] if engine == "runs" else []
    following = refused_at_once(two, lambda: two.tessr(two.user, clone, "check", seconds=30), found="root")
    assert SET_ASIDE.fullmatch(following), f"`next` is the user's own way out: {following!r}"
    assert two.engines() == running, "the user's command stopped root's engine, or started another"


# -- the way out -------------------------------------------------------------------------------------------------------

def test_the_locks_that_root_s_fetch_makes_stop_no_mint_of_the_user_s(two):
    # refs: AC-draft-6aa761-1
    """The user's `tessera/` is whole but for its locks, as a build that had fewer of them leaves it. Root's fetch moves a
    High-water mark there, and makes the locks it needs. The user's mint passes once each line of `next` is run as printed."""
    clone = two.clone(two.user)
    other, runtime = clone.with_name("other"), clone / ".git/tessera"
    two.ok(two.user, two.git_program, "clone", "-q", f"file://{clone}.git", str(other))
    landed = two.tessr(two.user, other, "mint", "dec", "Landed")
    assert landed.code == 0 and b"DEC-2" in landed.out, landed
    two.stop(two.user, other)
    two.ok(two.user, "find", str(runtime), "-name", "*.lock", "-delete")
    marks = two.ok(two.user, "cat", str(runtime / "high-water.json"))
    two.trusts_with_remote(clone)
    fetched = two.tessr(ROOT, clone, "system", "fetch")
    assert fetched.code == 0, fetched
    two.kill_engines()
    assert two.ok(two.user, "cat", str(runtime / "high-water.json")) != marks, "the premise: root's fetch moves the mark"
    for _ in range(4):
        said = two.tessr(two.user, clone, "mint", "dec", "The user's", seconds=30)
        if said.code == 0:
            break
        following = re.search(r"^  next: (.*)$", said.err.decode("utf-8", "replace"), re.M)
        told = following and (SET_ASIDE.fullmatch(following[1]) or IN_PLACE.fullmatch(following[1]))
        assert told, f"`next` is one of the user's own ways out: {said}"
        two.ok(two.user, "sh", "-c", told[2] if told.re is SET_ASIDE else told[1], cwd=clone)
    assert said.code == 0 and b"DEC-3" in said.out, f"the user's mint, once each line is run: {said}"


@pytest.mark.parametrize("left", ["the folder", "the log"])
def test_what_root_left_is_put_right_with_the_user_s_rights_alone(two, left):
    # refs: AC-draft-6aa761-1
    """The clone's path holds a space and a quote. Where root left a log alone, the user's closed MCP door is still
    closed after it, and a Ledger behind its High-water mark is still refused."""
    clone = two.clone(two.user, "it's a clone")
    runtime = clone / ".git/tessera"
    two.trusts(clone)
    if left == "the folder":
        two.ok(two.user, "rm", "-rf", str(runtime))
    else:
        assert two.tessr(two.user, clone, "system", "mcp", "close").code == 0
        two.stop(two.user, clone)
        two.ok(two.user, "rm", str(runtime / "engine.log"))
    assert two.tessr(ROOT, clone, "status").code == 0
    two.kill_engines()
    place = "." if left == "the folder" else "engine.log"
    owner = two.tree(clone / ".git")["tessera"][1] if left == "the folder" else two.tree(runtime)[place][1]
    assert owner == ROOT, f"the premise: root made {left}"
    set_aside(two, clone)
    if left == "the folder":
        assert refuses_the_document(two.tessr(two.user, clone, "check"))
        return
    door = two.tessr(two.user, clone, "system", "engine", "status")
    assert json.loads((runtime / "doors.json").read_text("utf-8"))["mcp"] == "closed", door
    refs = two.ok(two.user, two.git_program, "for-each-ref", "--format=%(refname)", "refs/tessera/fetched/", cwd=clone)
    fetched = next(ref for ref in refs.splitlines() if ref.endswith("/dec"))
    remote = two.root / f"clones-{two.user}/it's a clone.git"
    ledger = next(ref for ref in two.ok(two.user, two.git_program, "for-each-ref", "--format=%(refname)",
                                        "refs/tessera/", cwd=remote).splitlines() if ref.endswith("/dec"))
    for where, ref in ((remote, ledger), (clone, fetched)):
        first = two.ok(two.user, two.git_program, "rev-list", "--max-parents=0", ref, cwd=where)
        two.ok(two.user, two.git_program, "update-ref", ref, first, cwd=where)
    said = two.tessr(two.user, clone, "check")
    assert said.code != 0 and b"E-ALLOC-REGRESSION" in said.err, f"a Ledger behind its mark is refused: {said}"


# -- nobody is asked to act as root ------------------------------------------------------------------------------------

def test_a_user_s_command_in_a_clone_of_root_s_is_sent_to_a_clone_of_its_own(two):
    # refs: AC-draft-6aa761-1
    clone = two.clone(ROOT)
    two.ok(two.user, two.git_program, "config", "--global", "--add", "safe.directory", str(clone))
    said = two.tessr(two.user, clone, "check", seconds=30)
    refused(said, found="root", following="work in a clone of your own")


ASKS = re.compile(r"(?:^|&& |\|\| |[;|(]\s*|: )sudo\s+\S|\bchown\b")
"""A command that starts with `sudo`, alone or after another, and any `chown`."""


@pytest.mark.reads_repository
def test_no_next_and_no_command_of_the_guides_acts_as_root():
    # refs: AC-draft-6aa761-1
    """Every text of the code, since a `next` is put together from several, and every command line of the guides."""
    assert ASKS.search("stop it, then: sudo chown -R you .git/tessera") and not ASKS.search("run it without sudo")
    asked = []
    for path in sorted((SRC / "tessr").rglob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        documented = {id(node.body[0].value) for node in ast.walk(tree)
                      if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                      and node.body and isinstance(node.body[0], ast.Expr)}
        asked += [f"{path.name}:{node.lineno}: {node.value}" for node in ast.walk(tree)
                  if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in documented
                  and (ASKS.search(node.value) or re.search(r"as root\b", node.value))]
    for folder in ("docs/user-guide", "docs/user-guide-depth", "docs/kb-guide"):
        for path in sorted((REPO / folder).glob("*.md")):
            fenced = False
            for number, line in enumerate(path.read_text("utf-8").splitlines(), start=1):
                if line.lstrip().startswith("```"):
                    fenced = not fenced
                elif fenced and ASKS.search(line.lstrip().removeprefix("$ ")):
                    asked.append(f"{path.name}:{number}: {line}")
    assert not asked, "someone is asked to act as root:\n" + "\n".join(asked)
