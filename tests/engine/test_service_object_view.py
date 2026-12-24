"""The git commands an engine starts to read objects answer alike whatever the clone, the user or the environment sets
(ADR-29.2.5): each is recorded as an engine starts it, then run again."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from support.catfile import commit_of, log_this_process
from support.objectview import Call, Recorded, recorded, unguarded
from support.world import SRC, World, run_bounded, write_lf

from tessr.foundation.errors import TesseraError
from tessr.foundation.gitio import Git

FILLED = {"<url>": "https://example.invalid", "<name>": "origin", "<driver>": "x", "*": "x"}
"""What stands for a placeholder of a setting's name; any other one is `x`."""
VARIABLES = """
GIT_ADVICE GIT_ALLOW_PROTOCOL GIT_ASKPASS GIT_ATTR_SOURCE GIT_AUTHOR_DATE GIT_AUTHOR_EMAIL GIT_AUTHOR_NAME
GIT_CEILING_DIRECTORIES GIT_COMMITTER_DATE GIT_COMMITTER_EMAIL GIT_COMMITTER_NAME GIT_COMMIT_GRAPH_PARANOIA
GIT_COMMON_DIR GIT_CONFIG GIT_CONFIG_COUNT GIT_CONFIG_GLOBAL GIT_CONFIG_NOSYSTEM GIT_CONFIG_PARAMETERS GIT_CONFIG_SYSTEM
GIT_DEFAULT_HASH GIT_DEFAULT_REF_FORMAT GIT_DIFF_OPTS GIT_DIFF_PATH_COUNTER GIT_DIFF_PATH_TOTAL GIT_DIR
GIT_DISCOVERY_ACROSS_FILESYSTEM GIT_EDITOR GIT_EXEC_PATH GIT_EXTERNAL_DIFF GIT_EXTERNAL_DIFF_TRUST_EXIT_CODE GIT_FLUSH
GIT_GLOB_PATHSPECS GIT_ICASE_PATHSPECS GIT_INDEX_FILE GIT_INDEX_VERSION GIT_LITERAL_PATHSPECS GIT_MERGE_VERBOSITY
GIT_NAMESPACE GIT_NOGLOB_PATHSPECS GIT_NO_LAZY_FETCH GIT_NO_REPLACE_OBJECTS GIT_OPTIONAL_LOCKS GIT_PAGER
GIT_PRINT_SHA1_ELLIPSIS GIT_PROGRESS_DELAY GIT_PROTOCOL GIT_PROTOCOL_FROM_USER GIT_REDIRECT_STDERR GIT_REDIRECT_STDIN
GIT_REDIRECT_STDOUT GIT_REFERENCE_BACKEND GIT_REFLOG_ACTION GIT_REF_PARANOIA GIT_REPLACE_REF_BASE GIT_SEQUENCE_EDITOR
GIT_SHALLOW_FILE GIT_SSH GIT_SSH_COMMAND GIT_SSH_VARIANT GIT_SSL_NO_VERIFY GIT_TERMINAL_PROMPT GIT_WORK_TREE
""".split()
"""Every `GIT_` variable that the manual of git 2.56.1 names, those that say where objects are and `GIT_TRACE*` left out,
and two that its source reads."""
ASK = """
import json, sys
from pathlib import Path
from tessr.foundation.gitio import Git

out = []
for call in json.load(sys.stdin):
    done = Git(Path(call["where"])).run(*call["args"], input_bytes=bytes.fromhex(call["input"]) or None)
    out.append([done.returncode, done.stdout.hex()])
json.dump(out, sys.stdout)
"""
"""Each command asked of Tessera's own git door, in a process whose environment is the test's to choose."""


@pytest.fixture(scope="module")
def seen(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Recorded]:
    world = World(tmp_path_factory.mktemp("objectview"))
    try:
        yield recorded(world)
    finally:
        world.stop_all()


@pytest.fixture
def plain(seen: Recorded) -> list[tuple[int, bytes]]:
    """What each recorded object command answers with nothing set."""
    return [call.run(seen.made.world) for call in seen.object_calls]


def moved(calls: list[Call], before: list[tuple[int, bytes]], after: list[tuple[int, bytes]]) -> list[str]:
    assert len(calls) == len(before) == len(after)
    return [call.shown() for call, one, other in zip(calls, before, after, strict=True) if one != other]


def existing(world: World) -> dict[str, Path]:
    """Files a setting can name: an order for diffs, attributes, a list of revisions, a mailmap."""
    order, attributes, listed = world.root / "order", world.root / "attributes", world.root / "listed"
    write_lf(order, "docs/spec/*\ndocs/side.md\n*\n")
    write_lf(attributes, "* text eol=crlf ident diff=x working-tree-encoding=UTF-16\n")
    write_lf(listed, "")
    return {"diff.orderFile": order, "core.attributesFile": attributes, "blame.ignoreRevsFile": listed}


def biting(seen: Recorded) -> dict[str, str]:
    """The settings that change what the recorded commands print in the clone."""
    return {"log.follow": "true", "log.showRoot": "false", "log.showSignature": "true",
            "i18n.commitEncoding": "ISO-8859-1", "diff.orderFile": str(existing(seen.made.world)["diff.orderFile"]),
            "diff.ignoreSubmodules": "all", "submodule.part.ignore": "all"}


def names_of_settings() -> list[str]:
    listed = run_bounded(["git", "help", "--config"], capture_output=True, encoding="utf-8", check=True).stdout.split("\n")
    names = [line.strip() for line in listed if "." in line and " " not in line.strip()]
    assert len(names) > 500, names
    filled = []
    for name in names:
        for placeholder, word in FILLED.items():
            name = name.replace(placeholder, word)
        while "<" in name:
            name = f"{name[:name.index('<')]}x{name[name.index('>') + 1:]}"
        filled.append(name)
    return [*filled, "submodule.part.ignore", "diff.x.textconv", "log.follow"]


def configuration(settings: dict[str, str]) -> str:
    """`settings` as a git configuration file writes them."""
    lines = []
    for name, value in settings.items():
        section, _, rest = name.partition(".")
        subsection, _, key = rest.rpartition(".")
        quoted = value.replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'[{section} "{subsection}"]' if subsection else f"[{section}]")
        lines.append(f'\t{key} = "{quoted}"')
    return "\n".join(lines) + "\n"


def test_each_object_command_answers_alike_under_every_setting_git_lists(seen, plain):
    # refs: AC-draft-81b0f7-1
    """Each setting that git lists is given each value in the files of the clone, the Scope's store, the user and the
    system: a recorded command prints the same bytes and exits alike. In the clone, seven of those settings change what
    the same commands print, so they are ones that bite; `log.diffMerges` is not, since each `git log` that prints a
    diff names its own form."""
    made, world, calls = seen.made, seen.made.world, seen.object_calls
    in_clone = [call.in_clone(world, seen.repository(call)) for call in calls]
    for name, value in biting(seen).items():
        made.git("config", name, value)
        assert moved(calls, in_clone, [call.in_clone(world, seen.repository(call)) for call in calls]), \
            f"{name}={value} changes nothing the engine's commands print in the clone: the fixture no longer shows it"
        made.git("config", "--unset", name)
    files = existing(world)
    home = Path(world.env["HOME"])
    user, system = world.root / "user-config", world.root / "system-config"
    written = [made.repo / ".git/config", made.store / "config", user, home / ".gitconfig", home / ".config/git/config",
               system]
    kept = {path: path.read_bytes() if path.exists() else None for path in written}
    found = {}
    try:
        for value in ("true", "false", "1", "word", str(files["diff.orderFile"]), "held"):
            settings = {name: str(files.get(name, value)) for name in names_of_settings()}
            if value == "held":
                settings |= {"diff.algorithm": "histogram", "log.date": "iso", "color.ui": "always", "core.abbrev": "7",
                             "format.pretty": "fuller", "diff.renames": "copies", "diff.noprefix": "true",
                             "log.diffMerges": "off"} | biting(seen)
            for path in written:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((kept[path] or b"") + configuration(settings).encode())
            more = {"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config")}
            if names := moved(calls, plain, [call.run(world, more) for call in calls]):
                found[value] = names
    finally:
        for path, data in kept.items():
            path.unlink() if data is None else path.write_bytes(data)
    assert found == {}, json.dumps(found, indent=1)


def asked(seen: Recorded, more: dict[str, str]) -> list[tuple[int, bytes]]:
    """Each recorded object command asked of Tessera's git door by a process whose environment holds `more`."""
    world = seen.made.world
    calls = [{"where": str(seen.repository(call)), "args": [*call.settings, *call.words], "input": call.input.hex()}
             for call in seen.object_calls]
    lent = {call.env["GIT_ALTERNATE_OBJECT_DIRECTORIES"] for call in seen.object_calls
            if "GIT_ALTERNATE_OBJECT_DIRECTORIES" in call.env}
    lent |= {call.env["GIT_OBJECT_DIRECTORY"] for call in seen.object_calls if "GIT_OBJECT_DIRECTORY" in call.env}
    env = {**world.env, "PYTHONPATH": str(SRC), "GIT_ALTERNATE_OBJECT_DIRECTORIES": os.pathsep.join(sorted(lent)), **more}
    done = run_bounded([sys.executable, "-c", ASK], env=env, cwd=seen.made.repo, input=json.dumps(calls).encode(),
                       capture_output=True)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    return [(code, bytes.fromhex(out)) for code, out in json.loads(done.stdout)]


def test_each_object_command_answers_alike_under_every_variable_and_every_setting_of_the_environment(seen):
    # refs: AC-draft-81b0f7-1
    """Each variable that git's manual names is in the environment of the process that starts git, those that would
    move the clone itself with the clone's own directories, as a hook's environment has them; then the settings that bite,
    written in the environment."""
    made, world, calls = seen.made, seen.made.world, seen.object_calls
    hostile = world.root / "hostile-config"
    write_lf(hostile, configuration(biting(seen)))
    write_lf(world.root / "a-cut", made.git("rev-parse", "newer") + "\n")
    clone = {"GIT_DIR": made.repo / ".git", "GIT_WORK_TREE": made.repo, "GIT_COMMON_DIR": made.repo / ".git",
             "GIT_INDEX_FILE": made.repo / ".git/index", "GIT_EXEC_PATH": made.git("--exec-path"),
             "GIT_CONFIG": hostile, "GIT_CONFIG_GLOBAL": hostile, "GIT_CONFIG_SYSTEM": hostile, "GIT_CONFIG_NOSYSTEM": "0",
             "GIT_CONFIG_PARAMETERS": "'log.showsignature=true' 'log.follow=true'", "GIT_ATTR_SOURCE": "HEAD",
             "GIT_CEILING_DIRECTORIES": world.root, "GIT_SHALLOW_FILE": world.root / "a-cut", "GIT_DIFF_OPTS": "-u0",
             "GIT_EXTERNAL_DIFF": "false", "GIT_NAMESPACE": "elsewhere", "GIT_REPLACE_REF_BASE": "refs/heads/",
             "GIT_DEFAULT_HASH": "sha256", "GIT_DEFAULT_REF_FORMAT": "files", "GIT_REFERENCE_BACKEND": "files",
             "GIT_NO_REPLACE_OBJECTS": "0", "GIT_AUTHOR_DATE": "2001-02-03T04:05:06", "GIT_CONFIG_COUNT": "0"}
    alone = {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_REFERENCE_BACKEND", "GIT_CONFIG_COUNT", "GIT_SHALLOW_FILE",
             "GIT_NOGLOB_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_LITERAL_PATHSPECS", "GIT_ICASE_PATHSPECS"}
    outputs = {f"GIT_REDIRECT_{name}" for name in ("STDIN", "STDOUT", "STDERR")}  # read by Git for Windows alone
    values = {name: str(clone.get(name, "1")) for name in VARIABLES if name not in outputs}
    pairs = list(biting(seen).items())
    groups = [{name: value for name, value in values.items() if name not in alone},
              {"GIT_DIR": values["GIT_DIR"], "GIT_WORK_TREE": values["GIT_WORK_TREE"], "GIT_COMMON_DIR": values["GIT_COMMON_DIR"]},
              *({name: values[name]} for name in sorted(alone - {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"})),
              {"GIT_CONFIG_COUNT": str(len(pairs)), **{f"GIT_CONFIG_KEY_{at}": name for at, (name, _) in enumerate(pairs)},
               **{f"GIT_CONFIG_VALUE_{at}": value for at, (_, value) in enumerate(pairs)}}]
    before = asked(seen, {})
    assert [code for code, _ in before] == [0] * len(calls), before
    found = {" ".join(group)[:90]: names for group in groups if (names := moved(calls, before, asked(seen, group)))}
    assert found == {}, json.dumps(found, indent=1)
    trace = world.root / "trace"
    asked(seen, {"GIT_TRACE": str(trace)})
    traced = trace.read_text("utf-8", "replace")
    assert sum(traced.count(f"built-in: git {name} ") for name in {call.command for call in calls}) >= len(calls), traced


def test_no_name_resolves_where_an_object_command_runs(seen):
    # refs: AC-draft-81b0f7-1
    """`HEAD`, a branch and a tag each fail there, and the commit they name is found by its id."""
    made = seen.made
    made.git("tag", "-f", "a-tag", "newer")
    places = {(call.options, tuple(sorted(call.env.items())), call.cwd): call for call in seen.object_calls
              if seen.repository(call) == made.repo and call.command == "rev-list"}
    assert places
    newer = made.git("rev-parse", "newer")
    for call in places.values():
        def exits(name: str, call: Call = call) -> int:
            return Call((*call.options, "rev-list", "-n", "1", name), call.cwd, call.env, b"").run(made.world)[0]

        answers = {name: exits(name) for name in ("HEAD", "main", "newer", "a-tag", "refs/heads/newer", "refs/tags/a-tag")}
        assert exits(newer) == 0 and 0 not in answers.values(), answers


STRACE = shutil.which("strace")


def _traces() -> bool:
    if STRACE is None:
        return False
    try:
        return subprocess.run([STRACE, "-e", "trace=%file", "true"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


@pytest.mark.skipif(not _traces(), reason="strace, of Linux alone, is absent or may not trace here")
def test_no_object_command_looks_for_a_file_of_the_clone_the_store_or_the_user(seen):
    # refs: AC-draft-81b0f7-1
    """Traced with `strace`, a recorded command names no file of the clone's git directory, of its working tree, of the
    Scope's store, of the user's configuration or of the system's: the objects, and the two folders of views, the clone's and
    the Scope's, aside, with the directories above each."""
    made, world = seen.made, seen.made.world
    home, looked = Path(world.env["HOME"]), {}
    read_here = (str(made.repo), str(home), str(world.env["GIT_CONFIG_GLOBAL"]), "/etc/gitconfig", "/etc/gitattributes")
    aside = (str(made.repo / ".git/objects"), str(made.store / "objects"), *(f"{git_dir}/tessera/view/" for git_dir in (made.repo / ".git", made.store)))
    log = world.root / "strace"
    for call in seen.object_calls:
        call.run(world, {"HOME": str(home)}, (STRACE, "-f", "-e", "trace=%file", "-s", "4096", "-o", str(log)))
        named = {part for line in log.read_text("utf-8", "replace").splitlines() if "execve(" not in line
                 for part in line.split('"')[1::2]}
        at = Path(call.cwd, call.options[call.options.index("-C") + 1] if "-C" in call.options else "")
        paths = {os.path.normpath(at / name) for name in named}
        other = sorted(path for path in paths if path.startswith(read_here) and not path.startswith(aside)
                       and not any(directory.startswith(f"{path}/") for directory in aside))
        if other:
            looked[call.shown()] = other
    assert looked == {}, json.dumps(looked, indent=1)


# -- the rules every git command keeps ---------------------------------------------------------------------------


def test_every_other_git_command_of_an_engine_reads_no_replace_ref_and_no_commit_graph(seen):
    # refs: AC-draft-81b0f7-1
    """Of every git command recorded, those that read the index, the working tree, a ref or a remote leave the clone's
    replace refs and its commit-graph out by their environment, since they run in the clone."""
    others = [call for call in seen.calls if call.command and not call.reads_objects]
    assert {"for-each-ref", "ls-files", "diff-index", "rev-parse"} <= {call.command for call in others}
    bare = {call.command: lacks for call in others if (lacks := unguarded(call.env))}
    assert bare == {}, f"started in the clone without: {bare}"
    submodules = sorted({call.shown() for call in others
                         if call.command == "diff-index" and "--ignore-submodules=none" not in call.words})
    assert submodules == [], submodules


def test_an_object_command_asked_of_the_git_door_sees_no_replace_ref(seen):
    # refs: AC-draft-81b0f7-1
    """Whoever asks the one function that starts git, with no option of his own, reads the objects as they are: each of
    the eight object commands, a replace ref standing over the commit, over its tree and over a blob."""
    made, world = seen.made, seen.made.world
    tip, before = made.git("rev-parse", "newer"), made.git("rev-parse", "newer~1")
    blob, other = made.git("rev-parse", "newer:docs/bad.md"), made.git("rev-parse", "newer:docs/names.md")
    asks = [["blame", "--porcelain", tip, "--", "docs/bad.md"], ["cat-file", "blob", blob], ["cat-file", "-p", tip],
            ["diff-tree", "-r", tip], ["log", "--format=%H %T", "-n", "3", tip], ["ls-tree", "-r", tip],
            ["merge-base", "--all", tip, made.git("rev-parse", "older")], ["rev-list", "--parents", "-n", "2", tip],
            ["show", "-s", "--format=%H %T %P", tip]]
    calls = [{"where": str(made.repo), "args": args, "input": ""} for args in asks]

    def answers() -> list:
        done = run_bounded([sys.executable, "-c", ASK], env={**world.env, "PYTHONPATH": str(SRC)}, cwd=made.repo,
                           input=json.dumps(calls).encode(), capture_output=True)
        assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
        return json.loads(done.stdout)

    def plain_git() -> list:
        done = [run_bounded(["git", *args], env=world.env, cwd=made.repo, capture_output=True) for args in asks]
        return [(one.returncode, one.stdout) for one in done]

    expected, as_git = answers(), plain_git()
    assert [code for code, _ in expected] == [0] * len(asks), expected
    root = made.git("commit-tree", f"{before}^{{tree}}", "-m", "another")
    replaced = {tip: root, blob: other}
    for old, new in replaced.items():
        made.git("replace", old, new)
    try:
        misled = [args[0] for args, one, two in zip(asks, as_git, plain_git(), strict=True) if one != two]
        found = answers()
    finally:
        for old in replaced:
            made.git("replace", "-d", old)
    assert set(misled) == {args[0] for args in asks}, f"the replace refs mislead git in {misled} alone"
    assert [args[0] for args, one, two in zip(asks, expected, found, strict=True) if one != two] == []


def test_a_git_command_no_table_names_starts_no_process(world, monkeypatch):
    # refs: AC-draft-81b0f7-1
    """`git shortlog` is asked of the git door, then `git blame`: the first is refused before a process starts, the
    second starts one."""
    repo, root = commit_of(world, {b"a": b"one\n"})
    log = log_this_process(world, monkeypatch, world.root / "log")
    git = Git(repo)
    log.clear()
    with pytest.raises(TesseraError) as refused:
        git.run("shortlog", root)
    assert "E-ENGINE-INTERNAL" in str(refused.value) and "shortlog" in str(refused.value), refused.value
    assert log.calls(os.getpid()) == []
    assert git.run("blame", root, "--", "a").returncode == 0
    assert [call["argv"] for call in log.calls(os.getpid()) if "blame" in call["argv"]]
