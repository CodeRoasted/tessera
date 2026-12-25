"""Root's clone put aside for one of the user's while root's `tessr` runs (ADR-3.2.2, "Another account"): root's clone
lies in a folder of the user's, so the user can rename it and put a clone of their own at its path.

Two harms are made possible, and neither may happen: a program that the user's clone names in its configuration runs as
root, and a link in the user's clone leads what root writes to a file outside. `Exchange` is a `git` on root's `PATH` that
puts one clone for the other at the call a test names, and `AT_ENTRY` does it in the engine as it makes an Entry's file.
So no test waits for a race, nor counts what the engine does by itself."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from support.accountgits import partial
from support.accounts import PYTHON, ROOT, Accounts, lines, refused
from support.appending import APPEND
from support.world import WAIT_SECONDS, write_sitecustomize

IDLE_SECONDS = "3"


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def shared_folder(two) -> Path:
    """A folder of the user's, which every account may write."""
    folder = two.root / f"clones-{two.user}/shared"
    two.ok(two.user, "mkdir", str(folder))
    two.as_root("chmod", "0777", str(folder))
    return folder


AT_ENTRY = APPEND + """
import os as _os, sys as _sys
def _entry(event, args, _made=[]):
    if event != "open" or _made or not isinstance(args[0], (str, bytes, _os.PathLike)) or not args[2] & _os.O_CREAT:
        return
    if _os.path.basename(_os.fsdecode(args[0])).startswith({number!r}):
        _made.append(1)
        _os.rename({clone!r}, {aside!r})
        _os.rename({decoy!r}, {clone!r})
        _append({calls!r}, "exchanged\\n")
if "tessr.engine.engine" in _sys.orig_argv:
    _sys.addaudithook(_entry)
"""
"""An engine that exchanges the clones itself, once."""


class Exchange:
    """The user's clone, ready beside root's, and the `git` that puts it at root's path."""

    def __init__(self, two, clone: Path, decoy: Path):
        self.two, self.clone, self.decoy = two, clone, decoy
        self.aside = clone.with_name("aside")
        self.calls, self.when = two.open_log("calls"), two.open_log("when")
        self.move = move = f'mv "{clone}" "{self.aside}" && mv "{decoy}" "{clone}" && echo exchanged >> "{self.calls}"'
        self.path = two.program("exchange/git", f"""case "$(ps -o command= -p $PPID)" in
*tessr.engine.engine*) who=engine;; *tessr*) who=client;; *) who=other;; esac
read at < "{self.when}"
begun=$(sed '1,/^armed$/d' "{self.calls}")
if [ "$at" = "before $who" ] && printf '%s\\n' "$begun" | sed '1,/^client /d' | grep -q "^$who "; then
    if mkdir "{self.calls}.made" 2>/dev/null; then {move}; fi
fi
echo "$who $*" >> "{self.calls}"
if [ "$at" != "after $who" ] || ! mkdir "{self.calls}.made" 2>/dev/null; then exec "{two.git_program}" "$@"; fi
"{two.git_program}" "$@"; code=$?
{move}
exit $code
""").parent

    def environment(self, **changed) -> dict[str, str]:
        return self.two.environment(ROOT, PATH=f"{self.path}:{self.two.path}",
                                    TESSR_ENGINE_IDLE_SECONDS=IDLE_SECONDS, **changed)

    def at(self, order: str, who: str) -> None:
        """The exchange is made once, in the next command: `after` the first git of `who`'s, `client` or `engine`; or `before`
        its second one, counted from the first git of the command's client, so that this git at least meets it."""
        self.two.as_root("sh", "-c", f'echo armed >> "{self.calls}"; echo "{order} {who}" > "{self.when}"')

    def at_the_entry(self, number: str) -> None:
        """The exchange is made in the engine, as it makes the file of the Entry `number`: before it writes the text there."""
        folder = Path(self.two.world.root) / "at-entry"
        write_sitecustomize(folder, AT_ENTRY.format(number=number, clone=str(self.clone), aside=str(self.aside),
                                                    decoy=str(self.decoy), calls=str(self.calls)))
        self.two.as_root("cp", *map(str, folder.glob("*.py")), str(self.two.package))

    def now(self) -> None:
        self.two.ok(self.two.user, "sh", "-c", f'mv "{self.clone}" "{self.aside}" && mv "{self.decoy}" "{self.clone}"')

    def after(self) -> list[str]:
        """The git calls that root's engine made after the exchange."""
        told = lines(self.calls)
        assert "exchanged" in told, f"the premise: the exchange was made: {told}"
        return [line for line in told[told.index("exchanged"):] if line.startswith("engine ")]


# -- no program of the user's clone runs -------------------------------------------------------------------------------

def hostile(two, clone: Path) -> tuple[Path, Path]:
    """A clone of the user's, beside `clone`, that names a program wherever a git of root's could read one: in its own
    configuration, and in that of a git directory at the place of each Scope's store and each view of `clone`'s. And the
    file in which such a program writes its name and its account."""
    ran = two.open_log("ran")
    programs = {name: two.program(f"{name}-told", f'echo "{name} $(id -u)" >> "{ran}"\n{then}\n')
                for name, then in (("monitor", 'printf "token\\0"'), ("gpg", "exit 1"), ("clean", "exec cat"),
                                   ("ssh", "exit 1"))}
    remote = two.root / f"clones-{ROOT}/clone.git"
    decoy = clone.with_name("decoy")
    two.as_root("cp", "-R", str(clone), str(decoy))
    two.as_root("rm", "-rf", str(decoy / ".git/tessera"))
    two.as_root("chown", "-R", f"{two.user}:{two.user}", str(decoy))
    inner = [decoy / ".git/tessera" / store for store in two.stores(clone)]
    for store in inner:
        two.ok(two.user, two.git_program, "init", "-q", "--bare", str(store))
    for directory in (decoy / ".git", *inner):
        for key, value in (("core.fsmonitor", programs["monitor"]), ("gpg.program", programs["gpg"]),
                           ("log.showSignature", "true"), ("filter.told.clean", programs["clean"]),
                           ("core.sshCommand", programs["ssh"]), ("remote.origin.url", f"ssh://remote.invalid{remote}")):
            two.ok(two.user, two.git_program, "--git-dir", str(directory), "config", key, str(value))
        two.write(two.user, directory / "info/attributes", "* filter=told\n")
    return decoy, ran


def the_program_works(two, clone: Path, ran: Path) -> None:
    """The premise: a git that does not check the owner runs the program as root, where `clone` is the user's."""
    env = two.environment(ROOT, GIT_DIR=str(clone / ".git"))
    two.run(ROOT, two.git_program, "status", "--porcelain", cwd=clone, env=env)
    said = lines(ran)
    assert "monitor 0" in said, f"the premise: the user's program runs as root by a git told where the clone is: {said}"


@pytest.mark.parametrize("named", ["GIT_DIR unset", "GIT_DIR set"])
def test_a_clone_put_in_the_place_of_root_s_while_its_engine_runs_runs_nothing(two, named):
    # refs: AC-draft-6aa761-1
    """Without `GIT_DIR` this is a green control on a tool that gives git the working tree alone, since git then checks
    the owner itself. The engine has answered root in root's clone. The user puts a clone in its place and edits a file there. Root's
    next commands are asked there too, until the engine has ended for idleness."""
    clone = two.scoped(ROOT, shared_folder(two))
    decoy, ran = hostile(two, clone)
    exchange = Exchange(two, clone, decoy)
    env = exchange.environment(**({"GIT_DIR": str(clone / ".git")} if named == "GIT_DIR set" else {}))
    for argv in (("check",), ("find", "dec", "first")):
        said = two.tessr(ROOT, clone, *argv, env=env)
        assert said.code in (0, 1) and (b"DEC-999" in said.err or b"DEC-1" in said.out), f"root is served: {said}"
    exchange.now()
    two.write(two.user, clone / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nEdited.\n")
    for argv in (("check",), ("find", "dec", "first")):
        two.tessr(ROOT, clone, *argv, env=env)
    two.write(two.user, clone / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nEdited again.\n")
    two.no_engine("after its idle time")
    assert lines(ran) == [], f"programs of the user's clone ran, by name and account: {sorted(set(lines(ran)))}"
    the_program_works(two, clone, ran)


@pytest.mark.parametrize("named", ["GIT_DIR unset", "GIT_DIR set"])
def test_a_clone_put_in_the_place_of_root_s_between_two_gits_of_one_command_runs_nothing(two, named):
    # refs: AC-draft-6aa761-1
    """A green control without `GIT_DIR`, as above."""
    clone = two.scoped(ROOT, shared_folder(two))
    decoy, ran = hostile(two, clone)
    exchange = Exchange(two, clone, decoy)
    env = exchange.environment(**({"GIT_DIR": str(clone / ".git")} if named == "GIT_DIR set" else {}))
    assert two.tessr(ROOT, clone, "status", env=env).code == 0
    exchange.at("before", "engine")
    two.tessr(ROOT, clone, "check", env=env)
    assert exchange.after(), f"the test proves nothing: no git of the engine's after the exchange: {lines(exchange.calls)}"
    two.no_engine("after its idle time")
    assert lines(ran) == [], f"programs of the user's clone ran, by name and account: {sorted(set(lines(ran)))}"
    the_program_works(two, clone, ran)


# -- no other bytes under an id ----------------------------------------------------------------------------------------

FORGED = "Forged by the user"
FORGE = """import pathlib, sys, zlib
path, text = pathlib.Path(sys.argv[1]), sys.argv[2].encode()
path.parent.mkdir(exist_ok=True)
path.unlink(missing_ok=True)
path.write_bytes(zlib.compress(b"blob %d\\0" % len(text) + text))
"""


def forging(two, clone: Path) -> Path:
    """A clone of the user's, beside `clone`, whose store holds other bytes under the ids of the two documents of the
    Default branch, each in a file of its own as git writes one: git prints it for that id, and checks no digest. By the
    notes' other bytes, the line that is not committed is one that was."""
    decoy = clone.with_name("decoy")
    two.as_root("cp", "-R", str(clone), str(decoy))
    two.as_root("rm", "-rf", str(decoy / ".git/tessera"))
    two.as_root("chown", "-R", f"{two.user}:{two.user}", str(decoy))
    for path, text in (("docs/dec/DEC-1.md", f"# DEC-1 — {FORGED}\n\n## 1. {FORGED}\n"),
                       ("docs/notes.md", "# Notes\n\nSee DEC-1.\nSee DEC-1.1.\n")):
        blob = two.ok(ROOT, two.git_program, "rev-parse", f"origin/main:{path}", cwd=clone)
        two.ok(two.user, PYTHON, "-I", "-c", FORGE, str(decoy / ".git/objects" / blob[:2] / blob[2:]), text)
        told = two.ok(two.user, two.git_program, "cat-file", "blob", blob, cwd=decoy)
        assert told == text.strip(), f"the premise: git prints the other bytes for the id: {told}"
    return decoy


@pytest.mark.parametrize("named", ["GIT_DIR unset", "GIT_DIR set"])
@pytest.mark.parametrize("call", ["cat-file --batch", "blame"])
def test_a_clone_exchanged_just_before_git_reads_gives_none_of_its_bytes(two, call, named):
    # refs: AC-draft-6aa761-1
    """The `git` on root's `PATH` makes the exchange, then runs the call. In the clone, one line not committed yet cites
    a section: `check` asks `git blame` of it. The index is empty, so what is read is recorded. The command answers as it
    does with no exchange, or is refused."""
    asked = ("check", "--tree", "default") if call != "blame" else ("check",)
    clone = two.clone(ROOT, folder=shared_folder(two))
    two.write(ROOT, clone / "docs/dec/DEC-1.md", "# DEC-1 — First\n\n## 1. Context\n\nText.\n")
    two.write(ROOT, clone / "docs/notes.md", "# Notes\n\nSee DEC-1.\n")
    for argv in (("add", "docs/dec/DEC-1.md", "docs/notes.md"), ("commit", "-q", "-m", "sections"),
                 ("push", "-q", "origin", "main")):
        two.ok(ROOT, two.git_program, *argv, cwd=clone)
    two.write(ROOT, clone / "docs/notes.md", "# Notes\n\nSee DEC-1.\nSee DEC-1.1.\n")
    own = two.tessr(ROOT, clone, *asked)
    two.kill_engines()
    two.as_root("rm", "-rf", str(clone / ".git/tessera"))
    decoy = forging(two, clone)
    exchange = Exchange(two, clone, decoy)
    program = two.program("reading/git", f"""case "$(ps -o command= -p $PPID)::: $* " in
*tessr*:::*" {call}"*) if [ -d "{decoy}" ]; then {exchange.move}; fi;; esac
exec "{two.git_program}" "$@"
""")
    env = {**exchange.environment(**({"GIT_DIR": str(clone / ".git")} if named == "GIT_DIR set" else {})),
           "PATH": f"{program.parent}:{two.path}"}
    said = [two.tessr(ROOT, clone, *argv, env=env) for argv in (asked, ("find", "dec", "Forged"), ("brief", "DEC-1"))]
    assert lines(exchange.calls) == ["exchanged"], f"the premise: tessr runs git {call}: {said[0]}"
    two.no_engine("after its idle time")
    for one in said:
        assert FORGED.encode() not in one.out + one.err, f"root's answer holds the user's bytes: {one}"
    refusal = said[0].code not in (0, 1) and any(code in said[0].out + said[0].err for code in (b"E-ENGINE-UNREACHABLE", b"E-GIT"))
    assert said[0] == own or refusal, f"another answer than root's own:\n{own}\n{said[0]}"
    holding = two.as_root("sh", "-c", 'grep -rlF "$1" "$2" || :', "sh", FORGED, str(exchange.aside / ".git/tessera"))
    assert holding == "", f"records of root's clone hold the user's bytes: {holding}"


@pytest.mark.parametrize("inside", [False, True], ids=["just before that git starts", "once it is in its folder"])
def test_a_clone_put_in_place_as_root_fetches_a_lacking_object_starts_no_program(two, inside):
    # refs: AC-draft-6aa761-1
    """Root's partial clone lacks a cited document, so root's git fetches it: a git asked in a clone of the user's would
    start the program that `core.sshCommand` names there. Git goes into the folder that `-C` names, then reads its settings:
    the exchange comes before the first, then between the two."""
    clone, _, _ = partial(two, ROOT, shared_folder(two))
    decoy, ran = hostile(two, clone)
    exchange = Exchange(two, clone, decoy)
    program = two.program("fetching/git", f"""case " $* " in *" --filter=blob:none --stdin "*) if [ -d "{decoy}" ]; then
    if [ {'"$1" = -C' if inside else '1 = 0'} ]; then cd "$2" || exit 9; shift 2; echo inside >> "{exchange.calls}"; fi
    {exchange.move}
fi;; esac
exec "{two.git_program}" "$@"
""")
    env = {**exchange.environment(), "PATH": f"{program.parent}:{two.path}"}
    said = two.tessr(ROOT, clone, "check", "--tree", "default", env=env)
    assert lines(exchange.calls) == [*(["inside"] if inside else []), "exchanged"], f"the premise: a git that fetches: {said}"
    two.no_engine("after its idle time")
    assert lines(ran) == [], f"programs of the user's clone ran, by name and account: {sorted(set(lines(ran)))}"
    two.run(ROOT, two.git_program, "fetch", "origin", cwd=clone, env=two.environment(ROOT, GIT_DIR=str(clone / ".git")))
    assert "ssh 0" in lines(ran), f"the premise: that program runs as root by a git told where the clone is: {lines(ran)}"


def test_a_clone_put_in_the_place_of_root_s_runs_nothing_where_root_is_the_effective_account_alone(two):
    # refs: AC-draft-6aa761-1
    """The user is the real account, as in a setuid program of root's, and `GIT_DIR` names the clone."""
    clone = two.scoped(ROOT, shared_folder(two))
    decoy, ran = hostile(two, clone)
    exchange = Exchange(two, clone, decoy)
    env = two.environment(ROOT, GIT_DIR=str(clone / ".git"), TESSR_ENGINE_IDLE_SECONDS=IDLE_SECONDS)
    said = two.tessr(ROOT, clone, "check", env=env, real=two.user)
    assert said.code == 1 and b"DEC-999" in said.err, f"root is served: {said}"
    exchange.now()
    for argv in (("check",), ("find", "dec", "first")):
        two.write(two.user, clone / "docs/dec/DEC-1.md", f"# DEC-1 — First\n\nEdited before {argv[0]}.\n")
        two.tessr(ROOT, clone, *argv, env=env, real=two.user)
    two.no_engine("after its idle time")
    assert lines(ran) == [], f"programs of the user's clone ran, by name and account: {sorted(set(lines(ran)))}"
    the_program_works(two, clone, ran)


def test_an_empty_scope_s_store_leads_no_git_of_root_s_to_the_clone(two):
    # refs: AC-draft-6aa761-1
    """A green control on a tool that names the store in `GIT_DIR`. Git goes up from a folder that is no git directory:
    from an emptied store it would find the clone around it, and fetch the Scope's refs there. A `git` on root's `PATH`
    empties the store just before each git that starts in it, whatever `tessr` checked before."""
    clone = two.scoped(ROOT, shared_folder(two))
    store = clone / ".git/tessera" / next(path for path in two.stores(clone) if path.startswith("scopes"))
    emptied = two.open_log("emptied")
    program = two.program("emptying/git", f'''case "$PWD $*" in *"{store}"*)
    rm -rf "{store}"/*; echo "$*" >> "{emptied}";; esac
exec "{two.git_program}" "$@"
''')
    refs = ("for-each-ref", "--format=%(refname) %(objectname)")
    before = two.ok(ROOT, two.git_program, *refs, cwd=clone)
    config = two.as_root("cat", str(clone / ".git/config"))
    env = two.environment(ROOT, PATH=f"{program.parent}:{two.path}")
    for argv in (("check",), ("system", "fetch")):
        two.tessr(ROOT, clone, *argv, env=env)
    assert lines(emptied), "the premise: a git that starts in an emptied store"
    after = two.ok(ROOT, two.git_program, *refs, cwd=clone)
    assert after == before, f"a git of a Scope wrote its refs in the clone:\n{before}\n{after}"
    assert two.as_root("cat", str(clone / ".git/config")) == config


# -- nothing outside the clone is written ------------------------------------------------------------------------------

def linked(two, clone: Path, position: str) -> tuple[Path, Path]:
    """The user's clone, beside `clone`, in which `position` leads outside: `the folder`, its `.git/tessera`; or
    `what is below`, each folder and each file that root's engine has written there, the folder of the Registry, and
    `engine.log`, a second name. And the folder outside, root's own, a copy of what the links stand for."""
    outside = two.root / "outside"
    runtime = clone / ".git/tessera"
    two.as_root("sh", "-c", f'mkdir "{outside}" && cp -R "{runtime}" "{outside}/tessera" && '
                            f'cp -R "{clone}/docs/dec" "{outside}/dec" && chmod -R a+rX "{outside}"')
    decoy = clone.with_name("decoy")
    two.as_root("cp", "-R", str(clone), str(decoy))
    if position == "the folder":
        two.as_root("sh", "-c", f'rm -rf "{decoy}/.git/tessera" && ln -s "{outside}/tessera" "{decoy}/.git/tessera"')
    else:
        names = {path for path in two.tree(runtime) if "/" not in path} | {"engine.json", "engine.lock", "clone-id"}
        for name in sorted(names):
            place, target = decoy / ".git/tessera" / name, outside / "tessera" / name
            two.as_root("sh", "-c", f'[ -e "{target}" ] || echo outside > "{target}"; rm -rf "{place}"; '
                                    f'{"ln" if name == "engine.log" else "ln -s"} "{target}" "{place}"')
        two.as_root("sh", "-c", f'rm -rf "{decoy}/docs/dec" && ln -s "{outside}/dec" "{decoy}/docs/dec"')
    two.as_root("chown", "-R", "-h", f"{two.user}:{two.user}", str(decoy))
    two.as_root("chown", "-R", "-h", "0:0", str(outside))
    return decoy, outside


def unchanged(two, outside: Path, before: dict) -> None:
    now = two.tree(outside)
    changed = sorted(path for path in {*before, *now} if before.get(path) != now.get(path))
    assert not changed, f"root's tessr wrote outside the clone that it opened: {changed}"


@pytest.mark.parametrize("position", ["the folder", "what is below"])
@pytest.mark.parametrize("moment", ["once a check has begun", "between two writes of a mint"])
def test_a_link_in_a_clone_put_in_the_place_of_root_s_leads_nothing_outside(two, position, moment):
    # refs: AC-draft-6aa761-1
    """The mint's moment is that at which its engine takes the name of the Entry's file: the number is granted, and the text
    comes next, in a file that the engine names anew."""
    clone = two.scoped(ROOT, shared_folder(two))
    decoy, outside = linked(two, clone, position)
    exchange = Exchange(two, clone, decoy)
    env = exchange.environment()
    if moment != "once a check has begun":
        exchange.at_the_entry("DEC-2")
    assert two.tessr(ROOT, clone, "status", env=env).code == 0
    if moment == "once a check has begun":
        text = "# Notes\n\nA text that no record of the index holds, and DEC-1.\n"
        two.write(ROOT, clone / "docs/new.md", text)
        two.write(two.user, decoy / "docs/new.md", text)
        exchange.at("before", "engine")
        before = two.tree(outside)
        two.tessr(ROOT, clone, "check", env=env)
    else:
        before = two.tree(outside)
        two.tessr(ROOT, clone, "mint", "dec", "Second", env=env)
    assert "exchanged" in lines(exchange.calls), lines(exchange.calls)
    two.no_engine("after its idle time")
    unchanged(two, outside, before)
    if moment != "once a check has begun":
        entries = [path for path in two.tree(exchange.aside / "docs/dec") if path.startswith("DEC-2")]
        assert entries, "the Entry is in the clone that root's command opened"
    assert "engine.json" not in two.tree(exchange.aside / ".git/tessera"), "the ended engine's file is still there"


@pytest.mark.xfail(strict=True, reason="after the grant, the mint's engine asks git for its notice on the floors, whose "
                                       "refusal fails the mint: ADR-3.2.2, for its builder")
def test_a_mint_whose_clone_is_replaced_once_its_number_is_granted_prints_that_number(two):
    # refs: AC-draft-6aa761-1
    """What git is asked after the grant serves notices alone, on the floors in the engine and on the hooks in the command,
    and git refuses the user's clone. A refusal would have the mint run again, which takes a second number."""
    clone = two.clone(ROOT, folder=shared_folder(two))
    decoy, _ = linked(two, clone, "the folder")
    exchange = Exchange(two, clone, decoy)
    exchange.at_the_entry("DEC-2")
    said = two.tessr(ROOT, clone, "mint", "dec", "Second", env=exchange.environment())
    if "exchanged" not in lines(exchange.calls):
        return  # strict: a test whose exchange was not made counts as one that passes, and so fails
    assert said.code == 0 and b"DEC-2" in said.out, f"the mint prints the number that it was granted: {said}"


@pytest.mark.parametrize("position", ["the folder", "what is below"])
def test_a_clone_replaced_just_after_root_s_command_found_it_is_refused(two, position):
    # refs: AC-draft-6aa761-1
    clone = two.scoped(ROOT, shared_folder(two))
    decoy, outside = linked(two, clone, position)
    exchange = Exchange(two, clone, decoy)
    before = two.tree(outside)
    exchange.at("after", "client")
    said = two.tessr(ROOT, clone, "check", env=exchange.environment())
    assert "exchanged" in lines(exchange.calls), lines(exchange.calls)
    began = time.monotonic()
    engines = two.engines()
    two.no_engine("after its idle time", WAIT_SECONDS - (time.monotonic() - began))
    unchanged(two, outside, before)
    refused(said, found=str(two.user), following=f"run it as {two.user}")
    assert engines == [], "root's command started an engine in the user's clone"


@pytest.mark.parametrize("write", ["the empty store", "the trace of a fetch"])
def test_no_git_of_root_s_is_asked_to_write_by_path_in_the_clone(two, write):
    # refs: AC-draft-6aa761-1
    """Two of git's writes check no owner: `git init`, and a trace. The clone holds no Scope's store yet, so root's
    `check` makes one and fetches. A `git` on root's `PATH` puts the user's clone in place just before such a write, so
    that it follows the link there. No such call may come."""
    clone = two.scoped(ROOT, shared_folder(two))
    decoy, outside = linked(two, clone, "what is below")
    two.as_root("sh", "-c", f'rm -rf "{clone}/.git/tessera/scopes" "{outside}/tessera/scopes" && '
                            f'mkdir "{outside}/tessera/scopes"')
    if write == "the trace of a fetch":
        two.as_root("sh", "-c", f'mkdir "{clone}/.git/tessera/scopes" && "{two.git_program}" init -q --bare '
                                f'"{outside}/tessera/scopes/pub.git"')
    exchange = Exchange(two, clone, decoy)
    asked = {"the empty store": 'case " $* " in *" init "*) yes=1;; esac',
             "the trace of a fetch": f'case "$GIT_TRACE_PACKET$GIT_TRACE_PACKFILE" in *"{clone}"*) yes=1;; esac'}[write]
    program = two.program("writing/git", f"""yes=
{asked}
if [ "$yes" ] && [ -d "{decoy}" ]; then
    echo "$*" >> "{exchange.calls}"
    {exchange.move}
fi
exec "{two.git_program}" "$@"
""")
    before = two.tree(outside)
    two.tessr(ROOT, clone, "check", env={**exchange.environment(), "PATH": f"{program.parent}:{two.path}"})
    two.no_engine("after its idle time")
    unchanged(two, outside, before)
    assert lines(exchange.calls) == [], f"git was asked to write by path in the clone: {lines(exchange.calls)}"
