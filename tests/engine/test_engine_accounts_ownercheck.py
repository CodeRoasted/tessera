"""Root is refused where the `git` of its `PATH` does not check who owns a clone (ADR-3.2.2, "Root is refused where its git
does not check who owns a clone"): by each command and each door, before anything is read or written, whatever root sets.

A git that opens every clone is 2.34.1 as it was released, where the machine has it, or the newest one, told to trust every
folder and to say another version."""

from __future__ import annotations

import json
import shlex
import time
from pathlib import Path

import pytest

from support.accounts import ROOT, Accounts, lines, refused
from support.world import write_sitecustomize

OPENED, UNTRIED = ("this git does not check who owns a clone, so somebody else's program could run with root's rights",
                   "tessr cannot tell whether this git checks who owns a clone, and without that check somebody else's program "
                   "could run with root's rights")
EXPECTED = "a git that refuses a clone of another account, as 2.34.4, 2.35.4, 2.36.2, 2.37.1 and later do"
NEXT = ("if git can be updated here: update it, then run the command again; if another account owns the clone: run the command "
        "as that account")
TRIAL_SECONDS = 10.0
COMMANDS = {"check": ("check",), "find": ("find", "dec", "first"), "status": ("status",), "mint": ("mint", "dec", "Next"),
            "fetch": ("system", "fetch"), "hooks": ("setup", "hooks"), "stop": ("system", "engine", "stop")}


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


class Git:
    """A `git` that says `version`, and opens `opens`: `every` clone, `none` that git's own check refuses, or one half of
    them, as a git that looks at the working tree's owner alone (`a git directory`), or at the git directory's (`a tree`).
    `first`, shell lines, run before it. Each of its calls is a line of `log`: the folder that it was told, the folder it
    started in, and its words."""

    def __init__(self, two: Accounts, name: str, version: str = "git version 2.34.1", opens: str = "every", first: str = ""):
        self.two, self.log = two, two.open_log(f"git-{name}")
        trusts = {"every": "true", "none": "false", "a git directory": '[ -O "$told" ]', "a tree": '[ -O "$told/.git" ]'}[opens]
        self.program = two.program(f"{name}/git", f"""told=$PWD; before=
for word; do if [ "$before" = -C ]; then told=$word; fi; before=$word; done
echo "$told $PWD $*" >> "{self.log}"
{first}
case " $* " in *" --version "*) echo "{version}"; exit 0;; esac
if {trusts}; then exec "{two.git_program}" -c safe.directory='*' "$@"; fi
exec "{two.git_program}" "$@"
""")

    @property
    def path(self) -> str:
        return first(self.two, self.program)

    def told(self) -> list[str]:
        """The folder that each call was told."""
        return [line.split(" ", 1)[0] for line in lines(self.log)]


def first(two: Accounts, program: Path) -> str:
    return f"{program.parent}:{two.path}"


def released(two: Accounts) -> Path:
    """2.34.1 as it was released, or its stand-in."""
    return two.released_git("2.34.1") or Git(two, "released").program


def patched(two: Accounts) -> Path:
    """Ubuntu's 2.34.1, or a git that says so and checks the owner."""
    return two.released_git("2.34.1", "2.34.1-ubuntu") or Git(two, "patched", opens="none").program


def left_by_a_trial(two: Accounts) -> list[str]:
    """What a trial leaves in the system's temporary folder, where root's lies whatever `TMPDIR` says. A trial of another process
    has the seconds that it may take to end."""
    until = time.monotonic() + TRIAL_SECONDS
    while left := two.script_as_root("import glob\nprint(*glob.glob('/tmp/tessr-*/git-dir/.git/HEAD'))").split():
        if time.monotonic() > until:
            return left
        time.sleep(0.05)
    return left


def serves(two: Accounts, clone: Path, path: str, **env) -> None:
    said = two.tessr(ROOT, clone, "check", env=two.environment(ROOT, PATH=path, **env))
    assert said.code == 1 and b"DEC-999" in said.err, f"root's own answer: {said}"


def is_refused(said, program: Path | str, found: str = "git 2.34.1, which opened another account's clone", message: str = OPENED) -> None:
    refused(said, found=found, following=NEXT, code="error[E-GIT-VERSION]")
    text = " ".join((said.out + said.err).decode("utf-8", "replace").split())
    assert said.code == 2 and f"error[E-GIT-VERSION]: {program}: {message}; expected {EXPECTED}, found {found}" in text, said


# -- what is refused -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("trusts", ["the clone", "every clone"])
@pytest.mark.parametrize("whose", ["root's", "the user's"])
def test_no_command_of_root_s_runs_with_a_git_that_checks_no_owner(two, whose, trusts):
    # refs: AC-draft-6aa761-1
    """`git` before it on `PATH` records where each call was told to go."""
    clone, program = two.clone(ROOT if whose == "root's" else two.user), released(two)
    if trusts == "the clone":
        two.trusts(clone)
    else:
        two.ok(ROOT, two.git_program, "config", "--global", "safe.directory", "*")
    log = two.open_log("calls")
    recorder = two.program("recorder/git", f'echo "$PWD $*" >> "{log}"\nexec "{program}" "$@"\n')
    env, before = two.environment(ROOT, PATH=first(two, recorder)), two.tree(clone)
    for name, argv in COMMANDS.items():
        said = two.tessr(ROOT, clone, *argv, env=env)
        is_refused(said, recorder)
        assert (two.tree(clone), two.engines()) == (before, []), f"{name}: a file changed, or an engine: {said}"
    calls = lines(log)
    assert calls and not [call for call in calls if str(clone) in call], f"a git was started in the clone: {calls}"
    assert left_by_a_trial(two) == [], "the trial left a file"
    for argv in (("--version",), ("--help",), ("explain", "E-GIT-VERSION")):
        said = two.tessr(ROOT, clone, *argv, env=env)
        assert said.code == 0 and said.out, f"what starts no git answers: {argv}: {said}"
    if whose == "the user's":
        said = two.tessr(two.user, clone, "check", env=two.environment(two.user, PATH=env["PATH"]))
        assert said.code == 1 and b"DEC-999" in said.err, f"the user is served with that git: {said}"


def message(body: dict) -> bytes:
    data = json.dumps({"jsonrpc": "2.0", **body}).encode()
    return f"Content-Length: {len(data)}\r\n\r\n".encode() + data


def test_no_door_of_root_s_opens_with_a_git_that_checks_no_owner(two):
    # refs: AC-draft-6aa761-1
    """The MCP door, the language server, the prompt hint and its fetch at the start of a session, and the completion."""
    clone, program = two.clone(ROOT), released(two)
    env = two.environment(ROOT, PATH=first(two, program))
    asked = {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "claude-code", "version": "1"}}
    call = {"name": "brief", "arguments": {"address": "DEC-1"}}
    mcp = b"".join(json.dumps({"jsonrpc": "2.0", **body}).encode() + b"\n" for body in (
        {"id": 1, "method": "initialize", "params": asked}, {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/call", "params": call}))
    uri = (clone / "docs/dec/DEC-7.md").as_uri()
    lsp = message({"id": 1, "method": "initialize", "params": {"processId": None, "rootUri": clone.as_uri(), "capabilities": {}}}) \
        + message({"method": "initialized", "params": {}}) \
        + message({"id": 2, "method": "textDocument/hover", "params": {"textDocument": {"uri": uri}, "position": {"line": 2, "character": 6}}}) \
        + message({"id": 3, "method": "shutdown"}) + message({"method": "exit"})
    hint = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "what does DEC-1 say?"}).encode()
    for name, argv, stdin in (("mcp", ("system", "mcp", "--client", "claude-code"), mcp), ("lsp", ("system", "lsp"), lsp),
                              ("hint", ("system", "hint", "--hook", "claude-code"), hint),
                              ("session", ("system", "hint", "--hook", "claude-code", "--session"), hint),
                              ("completion", ("system", "complete", "--", "brief", "DEC"), b"")):
        before = two.tree(clone)
        served = two.tessr(ROOT, clone, *argv, stdin=stdin)
        assert name == "completion" or two.engines() or two.tree(clone) != before, f"the premise: {name} serves root: {served}"
        two.kill_engines()
        two.as_root("rm", "-rf", str(clone / ".git/tessera"))
        before = two.tree(clone)
        said = two.tessr(ROOT, clone, *argv, env=env, stdin=stdin)
        assert (two.tree(clone), two.engines()) == (before, []), f"{name}: a file changed, or an engine: {said}"
        if name == "mcp":
            assert b"DEC-1" in served.out and said.code != 0, f"{served}\n{said}"
            told = json.loads(said.out)["error"]["data"]["error"]
            assert (told["code"], told["location"], told["message"], told["next"]) == ("E-GIT-VERSION", str(program), OPENED, NEXT), said


def beside(two: Accounts, program: Path) -> Path:
    """The folder of git's own programs, with `program` as its `git`: git puts that folder first on the `PATH` of a hook."""
    folder = two.root / "exec-path"
    two.as_root("sh", "-c", 'mkdir "$3" && ln -s "$("$1" --exec-path)"/* "$3" && rm -f "$3/git" && cp "$2" "$3/git" && chmod -R a+rX "$3"',
                "sh", str(two.git_program), str(program), str(folder))
    return folder


def test_the_hook_of_root_s_commit_is_refused_with_a_git_that_checks_no_owner(two):
    # refs: AC-draft-6aa761-1
    clone, program = two.clone(ROOT), released(two)
    said = two.tessr(ROOT, clone, "setup", "hooks")
    assert said.code == 0, said
    two.kill_engines()
    two.ok(ROOT, "rm", str(clone / "docs/dec/DEC-7.md"))
    two.write(ROOT, clone / "docs/notes.md", "# Notes\n\nNo citation.\n")
    two.ok(ROOT, two.git_program, "add", "-A", cwd=clone)
    head = two.ok(ROOT, two.git_program, "rev-parse", "HEAD", cwd=clone)
    said = two.run(ROOT, str(program), "commit", "-m", "refused", cwd=clone,
                   env=two.environment(ROOT, PATH=first(two, program), GIT_EXEC_PATH=str(beside(two, program))))
    assert said.code != 0 and b"error[E-GIT-VERSION]" in said.err and NEXT.encode() in said.err, said
    assert (two.ok(ROOT, two.git_program, "rev-parse", "HEAD", cwd=clone), two.engines()) == (head, []), said
    said = two.run(ROOT, two.git_program, "commit", "-m", "taken", cwd=clone)
    assert said.code == 0, f"the premise: the hook lets that commit pass with the newest git: {said}"


ROUNDS = {"safe.directory in the environment": {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "safe.directory", "GIT_CONFIG_VALUE_0": "*"},
          "git -c": {"GIT_CONFIG_PARAMETERS": "'safe.directory'='*'"}, "sudo by root": {"SUDO_UID": "0"},
          "a language": {"LC_ALL": "de_DE.UTF-8", "LANGUAGE": "de"}, "an owner that git is told to assume": {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"},
          "a folder of its own": {"TMPDIR": "/"}, "git's own directory": {"GIT_DIR": "the clone's"},
          "tessr's own variables": {"TESSR_MINT_RETRY_SECONDS": "1", "TESSR_RECORD_CACHE_BYTES": "1000000", "PYTHONOPTIMIZE": "2"}}


@pytest.mark.parametrize("way", ROUNDS)
def test_no_variable_goes_round_the_refusal(two, way):
    # refs: AC-draft-6aa761-1
    clone, program = two.clone(ROOT), released(two)
    env = {name: str(clone / ".git") if value == "the clone's" else value for name, value in ROUNDS[way].items()}
    for argv in (("check",), ("mint", "dec", "Next")):
        is_refused(two.tessr(ROOT, clone, *argv, env=two.environment(ROOT, PATH=first(two, program), **env)), program)
    assert two.engines() == []


# -- by the version, or by a trial ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("version", ["2.34.4", "2.35.4", "2.36.2", "2.37.1", "2.43.0", "2.37.1.windows.1", "3.0.0"])
def test_a_version_that_has_the_check_is_served_with_no_trial(two, version):
    # refs: AC-draft-6aa761-1
    """The git that says so would fail the trial."""
    clone = two.clone(ROOT)
    serves(two, clone, Git(two, "newer", f"git version {version}").path)


def test_the_patched_git_of_a_distributor_is_served(two):
    # refs: AC-draft-6aa761-1
    clone, program = two.clone(ROOT), patched(two)
    two.ok(ROOT, two.git_program, "config", "--global", "safe.directory", "*")
    serves(two, clone, first(two, program))
    assert left_by_a_trial(two) == [], "the trial left a file"


@pytest.mark.parametrize("opens", ["a tree", "a git directory", "every"])
@pytest.mark.parametrize("version", ["2.34.3", "2.35.3", "2.36.1", "2.37.0", "2.33.9", "2.34.1.windows.9"])
def test_a_git_with_half_the_check_is_refused(two, version, opens):
    # refs: AC-draft-6aa761-1
    clone, git = two.clone(ROOT), Git(two, "half", f"git version {version}", opens)
    said = two.tessr(ROOT, clone, "check", env=two.environment(ROOT, PATH=git.path))
    is_refused(said, git.program, f"git {version}, which opened another account's clone")


@pytest.mark.parametrize(("version", "named"), [("", "git of an unknown version"), ("no word of it", "git of an unknown version"),
                                                ("git version next", "git next"), ("git version v2.43.0", "git v2.43.0")])
@pytest.mark.parametrize("opens", ["every", "none"])
def test_a_git_that_gives_no_version_is_tried(two, version, named, opens):
    # refs: AC-draft-6aa761-1
    """What it gives can also be no number: it proves nothing either."""
    clone, git = two.clone(ROOT), Git(two, "nameless", version, opens)
    if opens == "none":
        serves(two, clone, git.path)
        return
    said = two.tessr(ROOT, clone, "check", env=two.environment(ROOT, PATH=git.path))
    is_refused(said, git.program, f"{named}, which opened another account's clone")


TRANSLATED = """if [ "${LC_ALL:-$LANG}" != C ] || [ -n "$LANGUAGE" ]; then
case "$told: $* " in */clones-*) ;; *" rev-parse "*) echo "Schwerwiegend: Zweifelhafte Besitzrechte im Repository" >&2; exit 128;; esac; fi"""
"""Said of the trial's clones alone, which lie in no folder of the test's."""


@pytest.mark.parametrize("way", ["a language", "git's own directory", "safe.directory in the environment", "git -c"])
def test_root_is_served_with_a_git_that_has_the_check_whatever_the_command_s_variables(two, way):
    # refs: AC-draft-6aa761-1
    """The trial reads git's own words, and tries clones of its own: neither is this command's language or clone."""
    clone, git = two.clone(ROOT), Git(two, "translated", opens="none", first=TRANSLATED)
    env = {name: str(clone / ".git") if value == "the clone's" else value for name, value in ROUNDS[way].items()}
    said = two.tessr(ROOT, clone, "check", env=two.environment(ROOT, PATH=git.path, **env))
    assert said.code == 1 and b"DEC-999" in said.err, f"its own answer: {said}"


UNCLEAR = {"fails with another text": 'case " $* " in *" rev-parse "*) echo "fatal: no memory" >&2; exit 128;; esac',
           "ends otherwise": 'case " $* " in *" rev-parse "*) echo "safe.directory" >&2; exit 1;; esac',
           "never ends": 'case " $* " in *" rev-parse "*) exec sleep 97.31;; esac',
           "never ends, waiting for a program of its own": 'case " $* " in *" rev-parse "*) sleep 97.33; exit 0;; esac',
           "never tells its version": 'case " $* " in *" --version "*) exec sleep 97.32;; esac'}
FORBIDDEN = """import os, sys
def refuse(event, args):
    if event == "os.chown" and any("tessr" in word for word in sys.orig_argv):
        raise PermissionError(1, "Operation not permitted")
sys.addaudithook(refuse)
"""


@pytest.mark.parametrize("why", [*UNCLEAR, "root may give no folder away"])
def test_root_is_refused_where_the_trial_tells_nothing(two, why):
    # refs: AC-draft-6aa761-1
    clone, git = two.clone(ROOT), Git(two, "unclear", opens="none", first=UNCLEAR.get(why, ""))
    if why not in UNCLEAR:
        folder = Path(two.world.root) / "forbidden"
        write_sitecustomize(folder, FORBIDDEN)
        two.as_root("cp", *map(str, folder.glob("*.py")), str(two.package))
    env, before = two.environment(ROOT, PATH=git.path), two.tree(clone)
    began = time.monotonic()
    said = two.tessr(ROOT, clone, "check", env=env)
    took = time.monotonic() - began
    is_refused(said, git.program, "git of an unknown version, which could not be tried: " if "version" in why
               else "git 2.34.1, which could not be tried: ", UNTRIED)
    assert took < TRIAL_SECONDS, f"refused, and after {took:.1f} s: {said}"
    assert (two.tree(clone), left_by_a_trial(two), two.engines()) == (before, [], []), said
    if "never" not in why:
        return
    left = two.as_root("sh", "-c", 'ps -A -o command= | grep -cxF "$1" || :', "sh",
                       f"sleep {'97.32' if 'version' in why else '97.33' if 'waiting' in why else '97.31'}")
    assert left == "0", f"a process of that git goes on: {left}"


# -- a git that changes ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("change", ["the program", "the git behind a wrapper", "the git behind a wrapper, of the same version"])
def test_an_engine_that_serves_refuses_once_the_git_of_a_request_checks_no_owner(two, change):
    # refs: AC-draft-6aa761-1
    """The request goes past the client, which would refuse first. The wrapper is the same file before and after."""
    clone, target = two.clone(ROOT), two.root / "target"
    before, after = patched(two) if "same version" in change else two.git_program, released(two)
    two.write(ROOT, target, shlex.quote(str(before)))
    text = f'eval "exec $(cat "{target}") \\"\\$@\\""\n'
    program = two.program("wrapper/git", text if "wrapper" in change else f'exec "{before}" "$@"\n')
    env = two.environment(ROOT, PATH=first(two, program))
    serves(two, clone, env["PATH"])
    engine = two.serving(clone)
    asked = ("GET", "/v1/status")
    told = two.posted(ROOT, clone, *asked, env)
    assert "E-GIT-VERSION" not in told and '"registries"' in told, f"the premise: the engine serves: {told}"
    if "wrapper" in change:
        two.write(ROOT, target, shlex.quote(str(after)))
    else:
        two.as_root("sh", "-c", 'printf "%s\\n" "#!/bin/sh -p" "$1" > "$2.new" && chmod 0755 "$2.new" && mv "$2.new" "$2"', "sh",
                    f'exec "{after}" "$@"', str(program))
    told = two.posted(ROOT, clone, *asked, env)
    assert two.serving(clone) == engine, "the premise: the same engine answers"
    assert "E-GIT-VERSION" in told and OPENED in told and '"registries"' not in told, told
    is_refused(two.tessr(ROOT, clone, "check", env=env), program)


def test_an_engine_refuses_the_request_whose_path_holds_a_git_that_checks_no_owner(two):
    # refs: AC-draft-6aa761-1
    clone, program = two.clone(ROOT), released(two)
    serves(two, clone, two.path)
    told = two.posted(ROOT, clone, "GET", "/v1/status", two.environment(ROOT, PATH=first(two, program)))
    assert "E-GIT-VERSION" in told and OPENED in told, told
    assert '"registries"' in two.posted(ROOT, clone, "GET", "/v1/status", two.environment(ROOT)), "the next request is served"


def test_a_wrapper_that_picks_its_git_by_folder_gives_root_the_one_that_was_tried(two):
    # refs: AC-draft-6aa761-1
    """As a version manager does, by a file of the folder that it starts in. The clone holds that file."""
    clone, old = two.clone(ROOT), Git(two, "old")
    two.write(ROOT, clone / ".pick", "2.34.1\n")
    two.write(ROOT, clone / ".git/.pick", "2.34.1\n")
    program = two.program("picks/git", f'if [ -e .pick ]; then exec "{old.program}" "$@"; fi\nexec "{two.git_program}" "$@"\n')
    for argv in (("check",), ("status",), ("mint", "dec", "Next"), ("system", "fetch"), ("brief", "DEC-1")):
        said = two.tessr(ROOT, clone, *argv, env=two.environment(ROOT, PATH=first(two, program)))
        assert b"E-GIT-VERSION" not in said.err and said.code == (argv == ("check",)), f"root is served: {said}"
    assert lines(old.log) == [], "root's git is one that nobody tried"
    two.run(ROOT, str(program), "status", cwd=clone)
    assert lines(old.log), "the premise: that wrapper picks the old git in the clone"


@pytest.mark.parametrize("whose", ["root's", "the user's"])
def test_each_git_of_root_s_starts_in_the_root_of_the_disk(two, whose):
    # refs: AC-draft-6aa761-1
    clone, git = two.scoped(ROOT if whose == "root's" else two.user), Git(two, "newest", "git version 2.56.1", "none")
    two.trusts(clone, *(clone / ".git/tessera" / store for store in two.stores(clone)), clone.with_name("clone.git"), clone.with_name("pub.git"))
    for argv in (("check",), ("status",), ("mint", "dec", "Next"), ("system", "fetch"), ("sync",), ("find", "dec", "first")):
        two.tessr(ROOT, clone, *argv, env=two.environment(ROOT, PATH=git.path))
    calls = lines(git.log)
    assert any(call.startswith(str(clone)) for call in calls), f"the premise: gits of the clone: {calls[:5]}"
    astray = [call for call in calls if call.split(" ")[1] != "/"]
    assert not astray, f"{len(astray)} of {len(calls)} start elsewhere: {astray[:5]}"


def test_each_git_of_root_s_hooks_starts_in_the_root_of_the_disk(two):
    # refs: AC-draft-6aa761-1
    """Git runs the four hooks: a call counts where a `python` made it, since git starts gits of its own there."""
    clone, seen, git = two.clone(ROOT), two.open_log("of-hooks"), two.git_program
    record = f'case "$(ps -o comm= -p $PPID)" in *[Pp]ython*) echo "$PWD $*" >> "{seen}";; esac'
    program = Git(two, "hooked", "git version 2.56.1", "none", record).program
    env = two.environment(ROOT, PATH=first(two, program), GIT_EXEC_PATH=str(beside(two, program)), GIT_EDITOR="true")
    two.ok(ROOT, "rm", str(clone / "docs/dec/DEC-7.md"))
    two.write(ROOT, clone / "docs/notes.md", "# Notes\n\nSee DEC-1.\n")
    assert two.tessr(ROOT, clone, "setup", "hooks").code == 0
    for words in (("add", "-A"), ("commit", "-q", "--no-verify", "-m", "notes"), ("checkout", "-q", "-b", "side"),
                  ("commit", "-q", "--no-verify", "--allow-empty", "-m", "one"), ("commit", "-q", "--no-verify", "--allow-empty", "-m", "two"),
                  ("reset", "-q", "HEAD~1")):
        two.ok(ROOT, git, *words, cwd=clone)

    def hooked(name: str, *argv: str) -> None:
        two.as_root("truncate", "-s", "0", str(seen))
        said = two.run(ROOT, *argv, cwd=clone, env=env)
        assert said.code == 0, f"{name}: {said}"
        calls = lines(seen)
        assert calls, f"{name}: the premise: its hook starts a git"
        astray = [call for call in calls if not call.startswith("/ ")]
        assert not astray, f"{name}: {len(astray)} of {len(calls)} start elsewhere: {astray[:5]}"

    two.write(ROOT, clone / "docs/side.md", "# Side\n\nSee DEC-1.\n")
    two.ok(ROOT, git, "add", "-A", cwd=clone)
    hooked("pre-commit, after a reset", git, "commit", "-q", "-m", "side")
    two.write(ROOT, clone / "docs/side.md", "# Side\n\nSee DEC-1 again.\n")
    hooked("post-rewrite, after an amend", git, "commit", "-q", "-a", "--amend", "--no-edit")
    two.ok(ROOT, git, "checkout", "-q", "main", cwd=clone)
    hooked("post-merge, after a squash", git, "merge", "-q", "--squash", "side")
    two.ok(ROOT, git, "reset", "-q", "--hard", cwd=clone)
    two.ok(ROOT, git, "commit", "-q", "--no-verify", "--allow-empty", "-m", "main", cwd=clone)
    hooked("pre-merge-commit, then post-merge", git, "merge", "-q", "--no-ff", "--no-edit", "side")
    hooked("setup clear --plan", *two.command("setup", "clear", "--plan"))
