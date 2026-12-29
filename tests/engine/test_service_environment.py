"""One engine asked by two callers whose environments differ (ADR-3.2.2): each command's answer is its own, the one a
fresh engine gives in its caller's environment, whichever command started the engine and whatever it served before.

Each test is one row of the criterion's table. `support.environment` holds the clone and the way a row is judged: the
commands asked without the change, with it and without it again in one engine that the other environment started, then
the other way round. The clone holds an untracked document that `check` refuses, so a caller who inherits another's
environment sees a gate pass that must refuse."""

from __future__ import annotations

import os
import shutil
import sys
from functools import partial
from pathlib import Path

import pytest

from support.environment import (ACCENTED, ACCENTS, DOCUMENT, EDITOR, READS, asked, base, disagreements,
                                 engine_pid, environment_repo, first_brief, ignoring, ignoring_config, judged_row,
                                 judged_same, made, own, owned_by, real_git, run, script, started, stopped, told)
from support.lsp import Session
from support.scopes import CITING, scopes_fixture, spelled
from support.view import ok
from support.world import SRC, index_root, path_first, run_bounded, write_lf

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the row's programs are POSIX shell scripts")
IGNORED = ("check", "find", "brief", "resolve", "hint", EDITOR)
"""The commands whose own answer changes with the document hidden."""
REWRITTEN = ("check", "check --tree staged", "status")
"""Those whose own answer changes with the Default branch's configuration."""


def test_each_command_has_two_own_answers_in_one_row_at_least():
    # refs: AC-draft-6aa761-1
    """A green control of the table itself: `owned_by` holds each row to the commands it names here."""
    assert {*IGNORED, *REWRITTEN} == set(READS)


def configured_by(world, way: str) -> dict[str, str]:
    """The variables that bring git a configuration hiding the document, `way` the variable that names it."""
    folder = world.root / "with"
    if way == "HOME":
        ignoring_config(world, folder, ".gitconfig")
        return {"HOME": str(folder)}
    if way == "XDG_CONFIG_HOME":
        ignoring_config(world, folder / "git", "config")
        return {"XDG_CONFIG_HOME": str(folder)}
    if way in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
        return {way: str(ignoring_config(world, folder, "configuration"))}
    assert way == "GIT_CONFIG_COUNT", way
    return {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.excludesFile", "GIT_CONFIG_VALUE_0": str(ignoring(world))}


Row = tuple[Path, dict[str, str], dict[str, str], tuple[str, ...]]
"""A row of the table made in a world: the clone, the environment without the change, the one with it, and the commands
that have two own answers."""


def configured_row(world, way: str) -> Row:
    clone, without = environment_repo(world), base(world)
    return clone, without, {**without, **configured_by(world, way)}, IGNORED


def test_a_check_refuses_what_an_engine_started_elsewhere_hides(world):
    # refs: AC-draft-6aa761-1
    """The gate alone, in its shortest form: the engine is started by a caller whose git ignores the document, and
    `tessr check` of a caller whose git does not must refuse it."""
    clone, without = environment_repo(world), base(world)
    started(world, clone, {**without, **configured_by(world, "HOME")})
    said = asked(world, clone, without, "check")
    assert said.code == 1 and b"E-CITE-UNKNOWN" in said.err, f"the gate passed what it must refuse: {said}"


def test_the_hook_of_a_commit_made_with_a_setting_starts_an_engine_that_keeps_none_of_it(world):
    # refs: AC-draft-6aa761-1
    """`git -c core.excludesFile=<file> commit` hands its hook the setting in `GIT_CONFIG_PARAMETERS`, and the hook
    starts the engine."""
    clone, without = environment_repo(world), base(world)
    ok(world.tessr(clone, "setup", "hooks"), "the commit hook")
    owned = {command: own(world, clone, without, command) for command in READS}
    stopped(world, clone)
    committed = run_bounded(["git", "-c", f"core.excludesFile={ignoring(world)}", "commit", "-q", "--allow-empty", "-m",
                             "nothing"], cwd=clone, env=without, capture_output=True, encoding="utf-8")
    assert committed.returncode == 0, committed.stdout + committed.stderr
    world.git(clone, "reset", "-q", "--soft", "HEAD~1")
    pid = engine_pid(clone)
    wrong = [f"--- {command}:\n{said}... where its own answer is:\n{owned[command]}" for command in READS
             if (said := asked(world, clone, without, command)) != owned[command]]
    assert engine_pid(clone) == pid, "one engine answers every environment (its pid changed)"
    told(wrong)


def another_git(world) -> Row:
    clone, without = environment_repo(world), base(world)
    other = script(world.root / "other-git/git",
                   f'exec "{real_git(world)}" -c "core.excludesFile={ignoring(world)}" "$@"\n').parent
    return clone, without, {**without, "PATH": path_first(other, without["PATH"])}, IGNORED


def locale_of(world, name: str) -> dict[str, str]:
    """The variables of a caller whose locale is `name`, with Python's own UTF-8 mode off, as a machine whose locale is
    not UTF-8 may run it. A Latin-1 locale is built in the test's directory, since no machine need hold one."""
    if name == "ASCII":
        return {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
    if shutil.which("localedef") is None:
        pytest.skip("no localedef on PATH to build a Latin-1 locale with")
    built = made(world.root / "locales") / "en_US.ISO-8859-1"
    done = run_bounded(["localedef", "-i", "en_US", "-f", "ISO-8859-1", str(built)], capture_output=True)
    if not built.is_dir():
        pytest.skip(f"localedef built no Latin-1 locale: {done.stderr.decode('utf-8', 'replace')}")
    return {"LC_ALL": built.name, "LOCPATH": str(built.parent), "PYTHONUTF8": "0"}


ACCENTED_CLONE = "clone-é"


def names_are_not_utf_8(environment: dict[str, str]) -> None:
    """The premise of a locale's row: a Python started there with no option reads names in another encoding. On macOS none
    does: Python takes every name there for UTF-8, whatever the locale."""
    if sys.platform == "darwin":
        pytest.skip("Python reads the names of files as UTF-8 on macOS in every locale")
    said = run_bounded([sys.executable, "-c", "import sys; print(sys.getfilesystemencoding())"], env=environment,
                       capture_output=True, encoding="ascii")
    assert said.returncode == 0 and said.stdout.strip() not in ("utf-8", ""), said


@pytest.mark.parametrize("name", ["Latin-1", "ASCII"])
def test_a_locale_that_is_not_utf_8_changes_no_answer(world, name):
    # refs: AC-draft-6aa761-1
    """An accent stands in the document's name, in the clone's path, in a word given to `find` and in a title given to
    `mint --plan`. Each answer is the one of a caller whose locale is UTF-8, never one that the locale also gives."""
    clone, without = environment_repo(world, ACCENTED, ACCENTED_CLONE), base(world)
    change = {**without, **locale_of(world, name)}
    names_are_not_utf_8(change)
    judged_same(world, clone, without, change)


@pytest.mark.parametrize("name", ["Latin-1", "ASCII"])
def test_no_locale_hides_a_document_from_the_gate(world, name):
    # refs: AC-draft-6aa761-1
    """A fresh engine started in a locale that is not UTF-8 refuses the document too, in a clone whose path is plain:
    the gate alone, in its shortest form."""
    clone = environment_repo(world, ACCENTED)
    said = own(world, clone, {**base(world), **locale_of(world, name)}, "check")
    assert said.code == 1 and b"E-CITE-UNKNOWN" in said.err, f"the gate passed what it must refuse: {said}"


def filtered(world, clone: Path, command: str) -> None:
    """Every Markdown file of `clone` read through the clean filter `command`, declared in the clone's own files."""
    write_lf(clone / ".git/info/attributes", "*.md filter=told\n")
    world.git(clone, "config", "filter.told.clean", command)


def filter_by_a_variable(world) -> Row:
    """With the variable, the filter gives git a text that cites a number that was granted."""
    clone, without = environment_repo(world), base(world)
    filtered(world, clone, str(script(world.root / "filter", 'exec sed "s/DEC-999/${CITED_NUMBER:-DEC-999}/"\n')))
    return clone, without, {**without, "CITED_NUMBER": "DEC-1"}, ("check",)


def filter_by_path(world) -> Row:
    clone, without = environment_repo(world), base(world)
    filtered(world, clone, "told-filter")
    holds = script(world.root / "holds/told-filter", "exec sed s/DEC-999/DEC-1/\n").parent
    return clone, without, {**without, "PATH": path_first(holds, without["PATH"])}, ("check",)


def monitor_by_path(world) -> Row:
    """The monitor, which only one `PATH` holds, says that nothing changed, so git there trusts its index and keeps an
    edit of the committed document unseen."""
    clone, without = environment_repo(world), base(world)
    holds = script(world.root / "holds/told-monitor", "printf 'token\\0'\n").parent
    change = {**without, "PATH": path_first(holds, without["PATH"])}
    world.git(clone, "config", "core.fsmonitor", "told-monitor")
    world.git(clone, "config", "core.untrackedCache", "false")
    marked = run_bounded(["git", "update-index", "--fsmonitor"], cwd=clone, env=change, capture_output=True)
    assert marked.returncode == 0, marked.stderr
    run_bounded(["git", "status"], cwd=clone, env=change, capture_output=True)
    (clone / DOCUMENT).unlink()
    write_lf(clone / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nThe zebra follows DEC-999.\n")
    return clone, without, change, ("check",)


def test_a_temporary_folder_that_does_not_exist_changes_no_answer(world):
    # refs: AC-draft-6aa761-1
    """No refusal either: scratch files then go in the system's folder."""
    clone, without = environment_repo(world, ACCENTED, ACCENTED_CLONE), base(world)
    judged_same(world, clone, without, {**without, "TMPDIR": str(world.root / "never-made")})


def test_a_temporary_folder_removed_once_the_engine_runs_changes_no_answer(world):
    # refs: AC-draft-6aa761-1
    """The engine is started by the caller whose folder is then removed: that caller, and another, are answered as
    before."""
    clone, without = environment_repo(world, ACCENTED, ACCENTED_CLONE), base(world)
    owned = {command: own(world, clone, without, command) for command in ACCENTS}
    stopped(world, clone)
    door = first_brief(world, clone, without)
    gone = made(world.root / "gone")
    change = {**without, "TMPDIR": str(gone)}
    pid = started(world, clone, change)
    shutil.rmtree(gone)
    wrong = [f"--- {command}, asked {name}:\n{said}... where its answer without the change is:\n{owned[command]}"
             for name, environment in (("with the folder removed", change), ("without the change", without))
             for command in ACCENTS if (said := asked(world, clone, environment, command)) != owned[command]]
    assert first_brief(world, clone, change) == door
    assert engine_pid(clone) == pid
    told(wrong)


def url_rewritten(world) -> Row:
    """The clone records no `HEAD` for its remote, so the remote is asked for its Default branch. The other remote
    names a branch, which the clone holds, whose configuration leaves the document out of the citation scope."""
    clone, without = environment_repo(world), base(world)
    remote = Path(world.git(clone, "remote", "get-url", "origin"))
    world.git(clone, "switch", "-q", "-c", "other")
    write_lf(clone / ".tessera/registries.toml", (clone / ".tessera/registries.toml").read_text("utf-8")
             + f'\n[citations]\nexclude = ["{DOCUMENT}"]\n')
    world.git(clone, "commit", "-q", "-m", "other", "--", ".tessera")
    world.git(clone, "push", "-q", "origin", "other")
    world.git(clone, "switch", "-q", "main")
    elsewhere = world.root / "elsewhere.git"
    shutil.copytree(remote, elsewhere)
    world.git(elsewhere, "symbolic-ref", "HEAD", "refs/heads/other")
    world.git(clone, "remote", "set-head", "origin", "--delete")
    change = {**without, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{elsewhere.as_posix()}.insteadOf",
              "GIT_CONFIG_VALUE_0": remote.as_posix()}
    return clone, without, change, REWRITTEN


def test_the_definition_of_a_foreign_address_is_below_its_own_caller_s_home(world):
    # refs: AC-draft-6aa761-1
    """`tessera.scope.<scope>.clone` starts with `~`, and two homes each hold a clone of the Scope."""
    scopes = scopes_fixture(world)
    without = base(world)
    homes = [made(world.root / name) for name in ("home-a", "home-b")]
    for home in homes:
        shutil.copyfile(world.root / "home/.gitconfig", home / ".gitconfig")
        world.git(world.root, "clone", "-q", str(scopes.pub_remote), str(home / "pub"))
    world.git(scopes.priv, "config", "tessera.scope.pub.clone", "~/pub")
    ok(world.tessr(scopes.priv, "system", "fetch"), "the Scope fetched")
    line = (scopes.priv / CITING).read_text("utf-8").splitlines()[2]

    def definition(home: Path):
        session = Session(world, scopes.priv, env={**without, "HOME": str(home)})
        try:
            session.open(CITING)
            return session.request("textDocument/definition",
                                   session.at(CITING, 2, line.index(spelled("pub::@-1")) + 6))
        finally:
            session.close()

    for first, second in (homes, homes[::-1]):
        stopped(world, scopes.priv)
        owned = definition(first)
        assert str(first) in str(owned), f"the premise: a definition below its own home: {owned}"
        there = definition(second)
        assert str(second) in str(there), f"a definition in {second} asked of an engine started in {first}: {there}"


def over_ssh(world, clone: Path) -> tuple[dict[str, str], dict[str, str], Path]:
    """`clone`'s remote made one that only `GIT_SSH_COMMAND` reaches: the environment without it, whose `ssh` refuses;
    the one with it, whose `ssh` runs the command git gives it here; and the file each adds a line to, `refused` or
    `reached`, when git starts it."""
    remote = world.git(clone, "remote", "get-url", "origin")
    calls = world.root / "ssh-calls"
    refuses = script(world.root / "ssh-refuses", f'echo refused >> "{calls}"\necho "no key" >&2\nexit 255\n')
    reaches = script(world.root / "ssh-reaches",
                     f'echo reached >> "{calls}"\nfor last; do :; done\nexec sh -c "$last"\n')
    world.git(clone, "remote", "set-url", "origin", f"ssh://remote.invalid{Path(remote).as_posix()}")
    without = {**base(world), "GIT_SSH": str(refuses), "GIT_SSH_VARIANT": "simple"}
    return without, {**without, "GIT_SSH_COMMAND": str(reaches)}, calls


def another_lands(world, clone: Path) -> str:
    """A number that another clone minted, its Entry landed and pulled into `clone`, whose view of the Ledger still
    knows nothing of it."""
    other = world.clone(world.root / "remote.git", "another")
    ok(world.tessr(other, "setup", "converge"), "converge in the other clone")
    number = ok(world.tessr(other, "mint", "dec", "Third", "--json"), "the other clone's mint").json()["id"]
    world.commit_all(other, "the third decision")
    world.git(other, "push", "-q", "origin", "main")
    world.git(clone, "pull", "-q", "origin", "main")
    return number


@pytest.mark.parametrize("first", ["without", "with"])
def test_a_remote_that_one_caller_reaches_answers_that_caller(world, first):
    # refs: AC-draft-6aa761-1
    """A staged Citation of a number that another clone minted: known once fetched, which one environment can do.
    The Ledger a caller fetched is the clone's, so each answer is asked with the view and its High-water marks put back
    as they stood."""
    clone = environment_repo(world)
    (clone / DOCUMENT).unlink()
    number = another_lands(world, clone)
    without, reaching, _ = over_ssh(world, clone)
    write_lf(clone / "docs/notes.md", f"# Notes\n\nSee {number}.\n")
    world.git(clone, "add", "docs")
    stopped(world, clone)
    refs = world.git(clone, "for-each-ref", "--format=update %(refname) %(objectname)", "refs/tessera/")
    marks = clone / ".git/tessera/high-water.json"
    marked = marks.read_bytes()

    def put_back() -> None:
        stopped(world, clone)
        marks.write_bytes(marked)
        done = run_bounded(["git", "update-ref", "--stdin"], cwd=clone, env=world.env, capture_output=True,
                           input=(refs + "\n").encode())
        assert done.returncode == 0, done.stderr

    command = "check --tree staged"
    owned = {}
    for name, environment in (("without", without), ("with", reaching)):
        owned[name] = own(world, clone, environment, command)
        put_back()
    assert (owned["without"].code, owned["with"].code) == (1, 0), f"the premise:\n{owned['without']}{owned['with']}"
    environments = {"without": without, "with": reaching}
    second = {"without": "with", "with": "without"}[first]
    pid = started(world, clone, environments[first])
    said = asked(world, clone, environments[second], command)
    assert engine_pid(clone) == pid
    assert said == owned[second], f"asked {second} the variable of an engine started {first} it: {said}\n... where its " \
                                  f"own answer is:\n{owned[second]}"


@pytest.mark.parametrize("first", ["without", "with"])
def test_an_object_a_partial_clone_lacks_is_fetched_by_the_caller_that_can(world, first):
    # refs: AC-draft-6aa761-1
    """Each answer in a partial clone made anew, since a fetched object stays: the older text of `DEC-1`, which the
    clone lacks, is read by `find --tree HEAD~1`."""
    seed = environment_repo(world)
    write_lf(seed / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nThe first decision, amended.\n")
    world.git(seed, "commit", "-q", "-m", "amended", "--", "docs/dec/DEC-1.md")
    world.git(seed, "push", "-q", "origin", "main")
    remote = world.root / "remote.git"
    world.git(remote, "config", "uploadpack.allowFilter", "true")
    world.git(remote, "config", "uploadpack.allowAnySHA1InWant", "true")
    made_so_far = []

    def partial_clone() -> tuple[Path, dict[str, dict[str, str]]]:
        path = world.root / f"partial-{len(made_so_far)}"
        made_so_far.append(path)
        world.git(world.root, "clone", "-q", "--filter=blob:none", remote.as_uri(), str(path))
        world.clones.append(path)
        ok(world.tessr(path, "system", "fetch"), "the ledgers of the partial clone")
        without, reaching, _ = over_ssh_of(world, path, remote)
        return path, {"without": without, "with": reaching}

    argv = ("find", "dec", "decision", "--tree", "HEAD~1")
    owned = {}
    for name in ("without", "with"):
        path, environments = partial_clone()
        stopped(world, path)
        owned[name] = run(world, path, environments[name], *argv)
    assert owned["without"].code != 0 and owned["with"].code == 0, f"the premise:\n{owned['without']}{owned['with']}"
    second = {"without": "with", "with": "without"}[first]
    path, environments = partial_clone()
    pid = started(world, path, environments[first])
    said = run(world, path, environments[second], *argv)
    assert engine_pid(path) == pid
    assert (said.code, said.out) == (owned[second].code, owned[second].out), \
        f"asked {second} the variable of an engine started {first} it: {said}\n... where its own answer is:\n" \
        f"{owned[second]}"


def over_ssh_of(world, clone: Path, remote: Path) -> tuple[dict[str, str], dict[str, str], Path]:
    world.git(clone, "remote", "set-url", "origin", str(remote))
    return over_ssh(world, clone)


def copied(world, named: str) -> Row:
    """The copy lacks the document and changes one title. `GIT_DIR` ties it to the clone from inside it, and
    `GIT_WORK_TREE` from the clone's own folder."""
    if os.geteuid() == 0:
        pytest.skip("root is refused a GIT_DIR that is not the one of its working tree (test_engine_accounts_served)")
    clone, without = environment_repo(world), base(world)
    copy = world.root / "copy"
    shutil.copytree(clone, copy, ignore=shutil.ignore_patterns(".git", Path(DOCUMENT).name))
    write_lf(copy / "docs/dec/DEC-1.md", "# DEC-1 — Renamed\n\nThe first decision.\n")
    change = ({**without, "GIT_DIR": str(clone / ".git"), "PWD": str(copy)} if named == "GIT_DIR" else
              {**without, "GIT_WORK_TREE": str(copy)})
    served = own(world, clone, change, "check")
    assert served.code == 0, f"the copy holds no document to refuse, and its caller is served: {served}"
    return clone, without, change, IGNORED


ROWS = {
    **{way: partial(configured_row, way=way) for way in ("HOME", "XDG_CONFIG_HOME", "GIT_CONFIG_GLOBAL",
                                                         "GIT_CONFIG_SYSTEM", "GIT_CONFIG_COUNT")},
    "another git on PATH": another_git, "a filter reads a variable": filter_by_a_variable,
    "a filter on one PATH": filter_by_path, "core.fsmonitor on one PATH": monitor_by_path,
    "url.insteadOf": url_rewritten, "GIT_DIR of a copy": partial(copied, named="GIT_DIR"),
    "GIT_WORK_TREE of a copy": partial(copied, named="GIT_WORK_TREE"),
}
"""The rows of the table whose commands need nothing remade between them."""


@pytest.mark.parametrize("name", ROWS)
def test_a_change_serves_its_own_caller_alone(world, name):
    # refs: AC-draft-6aa761-1
    clone, without, change, differ = ROWS[name](world)
    judged_row(world, clone, without, change, differ=differ)


def records(world, clone: Path, environment: dict[str, str]) -> dict[str, bytes]:
    """The Derived index that `READS` fill from none in `environment`, by the path of each record."""
    stopped(world, clone)
    for command in READS:
        asked(world, clone, environment, command)
    assert world.tessr(clone, "system", "engine", "stop").code == 0
    root = index_root(clone)
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}


@pytest.mark.parametrize("name", ROWS)
def test_what_the_derived_index_holds_depends_on_content_alone(world, name):
    # refs: AC-draft-6aa761-1
    """The same commands fill an empty index with the change, then an empty one without it: a record that both hold is
    the same bytes. No list says which kinds are declared: each kind the commands write is judged."""
    clone, without, change, _ = ROWS[name](world)
    first, second = records(world, clone, change), records(world, clone, without)
    common = {path for path in {*first, *second} if path in first and path in second and path.endswith(".json")}
    assert common, f"no record in common: {sorted(first)} {sorted(second)}"
    changed = sorted(path for path in common if first[path] != second[path])
    assert not changed, f"one key, two contents: {changed}"


def test_one_engine_serves_each_door_and_each_terminal(world):
    # refs: AC-draft-6aa761-1
    """A green control: a clone with a clean filter, and a terminal, another, one below the clone, an editor, an MCP door
    and an agent's shell, each with a variable of its own. A difference of environment stops and starts no engine."""
    clone, here = environment_repo(world), base(world)
    filtered(world, clone, "cat")
    pid = started(world, clone, here)
    for name, change in (("terminal", {}), ("another", {}), ("below", {"PWD": str(clone / "docs")}), ("agent", {})):
        said = asked(world, clone, {**here, **change, "SESSION_NAME": name}, "check")
        assert said.code == 1 and engine_pid(clone) == pid, f"{name}: {said}"
    assert asked(world, clone, {**here, "SESSION_NAME": "editor"}, EDITOR).code == 0
    assert first_brief(world, clone, {**here, "SESSION_NAME": "door"}).get("isError") is not True
    assert asked(world, clone, {**here, "SESSION_NAME": "prompt"}, "hint").code == 0
    assert engine_pid(clone) == pid, "one engine answers every environment (its pid changed)"


def test_two_folders_of_one_working_tree_are_answered_alike(world):
    # refs: AC-draft-6aa761-1
    """A green control: a `cd` below the clone changes no answer and starts no second engine."""
    clone, without = environment_repo(world), base(world)
    owned = owned_by(world, clone, without, without, READS, ())
    told(disagreements(world, clone, {**without, "PWD": str(clone / "docs")}, without, owned,
                       ("in a folder below", "at the root")))


INSTALLED = "import sys\nfrom tessr.doors.cli import main\nsys.exit(main())\n"


@pytest.mark.parametrize("name", ["the caller's locale", "Latin-1", "ASCII"])
def test_a_module_in_the_folder_of_a_command_is_never_imported(world, name):
    # refs: AC-draft-6aa761-1
    """A green control on a tool that never starts itself again. `tessr` runs as pip installs it, a script by its path,
    whose first import folder is its own. A `json.py` in the working tree tells when Python runs it."""
    clone = environment_repo(world)
    told = world.root / "imported"
    write_lf(clone / "json.py", f"open({str(told)!r}, 'a').write('imported')\nraise ImportError('the checkout\\'s')\n")
    entry = made(world.root / "installed") / "tessr"
    write_lf(entry, INSTALLED)
    env = {**base(world), "PYTHONPATH": str(SRC)}  # without the suite's `sitecustomize`, which imports `json` first
    env |= {} if name == "the caller's locale" else locale_of(world, name)
    for argv in (("check",), ("find", "dec", "zebra"), ("status",)):
        done = run_bounded([sys.executable, str(entry), *argv], cwd=clone, env=env, capture_output=True)
        assert done.returncode in (0, 1) and not told.exists(), f"{argv}: {done.returncode} {done.stdout} {done.stderr}"
    planted = run_bounded([sys.executable, "-c", "import json"], cwd=clone, env=env, capture_output=True)
    assert planted.returncode and told.exists(), "the premise: a Python that looks there first imports it"
