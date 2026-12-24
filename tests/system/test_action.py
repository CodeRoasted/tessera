"""The CI entry point: the steps of `action.yml`, run by `ci/action.sh` under bash (Git Bash on Windows, with
`RUNNER_OS=Windows`) against local clones that stand in for a runner's checkout: the local halves of AC-113 to
AC-117 and AC-192's Action arms. Their live halves need a GitHub-hosted runner (the merge commit of a pull request, a
Windows runner) and are not run by this suite. Beside it, Tessera's own workflows: every `uses:` pinned, every checkout
leaving no credential on disk, and AC-402's release train gate, `ci/release_version.py`, run against local repositories
as the default branch's job runs it."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from support.bump import bump_remote, fresh_clone
from support.check import NEXT_FETCH
from support.identity import DEC_DOC, PLAN, SPEC_DOC
from support.landedrepo import CONFIG
from support.linked import TARGETS
from support.linked import stranger as branch_of_a_stranger
from support.world import (FORMS_REGISTRIES, REPO, SRC, SYMLINKS, TESSR_SHIM, command_shim, git_shell,
                           path_first, remove_tree, run_bounded, venv_executable, write_lf)
from tessr.foundation.gitio import END_OF_OPTIONS
from tessr.registries.ledger import fetch_argv

ACTION = REPO / "ci/action.sh"
ALLOC = "refs/tessera/alloc/"
RUNNER_OS = "Windows" if os.name == "nt" else "Linux"
INTERPRETER = "python" if os.name == "nt" else "python3"
FIRST_LEDGERS = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.notes]
prefix = "NOT"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def remote_with_ledgers(world, remote_name: str = "origin") -> Path:
    """A bare remote whose default branch declares `allocator.remote = <remote_name>` and whose ledgers hold every
    document adopted, pushed from a developer clone that names the remote `remote_name`."""
    remote = world.seeded_remote(FORMS_REGISTRIES,
                                 {"docs/dec/DEC-3.md": DEC_DOC, "docs/spec/SPEC-1.md": SPEC_DOC, "docs/plan.md": PLAN},
                                 remote_name)
    developer = world.root / "developer"
    world.git(world.root, "clone", "-q", "-o", remote_name, remote.as_uri(), str(developer))
    adopted = world.tessr(developer, "adopt", "docs/dec", "docs/spec")
    assert adopted.code == 0, adopted.err
    world.tessr(developer, "system", "engine", "stop")
    return remote


def feature_declaring_itself(world, remote_name: str = "origin") -> None:
    """The remote's branch `feature`, pushed from `remote_with_ledgers`'s developer clone, whose configuration declares
    `default_branch = "feature"`: a pull request's head that names its own branch the default, a key remote mode
    refuses (AC-115, AC-123, AC-304)."""
    developer = world.root / "developer"
    world.git(developer, "switch", "-q", "-c", "feature")
    configuration = developer / ".tessera/registries.toml"
    text = configuration.read_text("utf-8")
    assert text.count("[project]\n") == 1 and "default_branch" not in text, text
    write_lf(configuration, text.replace("[project]\n", '[project]\ndefault_branch = "feature"\n'))
    world.commit_all(developer, "the feature branch names itself the default")
    world.git(developer, "push", "-q", remote_name, "feature")
    world.git(developer, "switch", "-q", "main")


def init_checkout(world, remote: Path, name: str, ref: str = "origin/main") -> Path:
    """A checkout made by `git init`, `git remote add origin` and `git fetch`, which records no
    `refs/remotes/origin/HEAD`, `ref` checked out detached, as a runner's pull request is."""
    path = world.repo(name)
    world.git(path, "remote", "add", "origin", remote.as_uri())
    world.git(path, "fetch", "-q", "origin")
    world.git(path, "remote", "set-head", "origin", "--delete", check=False)
    assert world.git(path, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/HEAD", check=False) == ""
    world.git(path, "switch", "-q", "--detach", ref)
    return path


def runner_checkout(world, remote: Path, name: str = "runner", depth: int | None = None) -> Path:
    """What actions/checkout leaves: a clone naming its remote `origin`, without the ledger refs."""
    path = world.root / name
    argv = ["clone", "-q", *(["--depth", str(depth)] if depth else []), remote.as_uri(), str(path)]
    world.git(world.root, *argv)
    assert world.git(path, "for-each-ref", "refs/tessera") == "", "a default clone brings no ledger ref"
    return path


def tessr_shim(world) -> Path:
    """`tessr` on PATH as the source tree's build, standing in for the venv the install phase fills."""
    shim = world.root / "shim"
    if not shim.exists():
        command_shim(shim, "tessr", TESSR_SHIM)
    return shim


def traced_fetches(trace: Path) -> list[list[str]]:
    """The arguments from `fetch` on of every `git fetch` that `GIT_TRACE` wrote to `trace`, as git received them: git
    traces each command it runs, its arguments quoted as a shell reads them, so no shim need stand in for git (a script
    cannot on Windows, where a process is started by finding `git.exe`)."""
    marker = "trace: built-in: git "
    commands = [shlex.split(line.split(marker, 1)[1]) for line in trace.read_text("utf-8").splitlines() if marker in line]
    return [argv[argv.index("fetch"):] for argv in commands if argv and argv[0] == "fetch"]


def phase(world, clone: Path, name: str, remote: str = "origin", tree: str = "HEAD",
          searched_first: Path | None = None, on_findings: str = "fail") -> subprocess.CompletedProcess:
    """One phase of the Action; a phase after `install` finds the virtual environment in place, a bare one standing in
    for the installed one when the test did not run `install` (the phases read the configuration and print findings
    with its interpreter; `tessr` itself is found on PATH)."""
    runner_temp = world.root / "runner-temp"
    runner_temp.mkdir(exist_ok=True)
    venv = runner_temp / "tessera-action-venv"
    if name not in ("inputs", "install") and not venv.exists():
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True, timeout=300)
    first = searched_first if searched_first is not None else tessr_shim(world)
    env = {**world.env, "PATH": path_first(first, world.env["PATH"]), "RUNNER_OS": RUNNER_OS,
           "RUNNER_TEMP": str(runner_temp), "GITHUB_PATH": str(runner_temp / "github_path"),
           "TESSERA_ACTION_PATH": str(REPO), "TESSERA_REMOTE": remote, "TESSERA_TREE": tree,
           "TESSERA_ON_FINDINGS": on_findings}
    return subprocess.run([git_shell("bash"), str(ACTION), name], cwd=clone, env=env, capture_output=True,
                          encoding="utf-8", timeout=600)


def job(world, clone: Path, remote: str = "origin", tree: str = "HEAD", ledgers: bool = True,
        on_findings: str = "fail") -> subprocess.CompletedProcess:
    """The Action's phases but install, in order, each failing the job on a non-zero exit; `stop` runs always."""
    names = ["inputs", "remote", *(["ledgers"] if ledgers else []), "judge"]
    result = None
    for name in names:
        result = phase(world, clone, name, remote, tree, on_findings=on_findings)
        if result.returncode != 0:
            break
    stopped = phase(world, clone, "stop", remote, tree)
    assert stopped.returncode == 0, stopped.stderr
    return result


def remote_refs(world, remote: Path) -> str:
    return world.git(remote, "for-each-ref", "--format=%(refname) %(objectname)")


def codes(text: str) -> list[str]:
    return [line.split("]", 1)[0].split("[", 1)[1] for line in text.splitlines() if line.startswith("tessr: error[")]


@pytest.mark.reads_repository
def test_ac113_the_exit_code_is_checks(world):
    remote = remote_with_ledgers(world)
    clean = runner_checkout(world, remote, "clean")
    passed = job(world, clean)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert passed.stdout.splitlines()[-1] == "tessr check --tree HEAD exited 0", passed.stdout
    dangling = runner_checkout(world, remote, "dangling")
    write_lf(dangling / "docs/plan.md", PLAN + "Also DEC-77.\n")
    world.commit_all(dangling, "a dangling citation, committed with no hook")
    failed = job(world, dangling)
    assert failed.returncode == 1, failed.stdout + failed.stderr
    assert codes(failed.stderr) == ["E-CITE-UNKNOWN"], failed.stderr
    assert failed.stdout.splitlines()[-1] == "tessr check --tree HEAD exited 1", failed.stdout


@pytest.mark.reads_repository
@SYMLINKS
@pytest.mark.parametrize("tree", ["HEAD", "worktree"])
@pytest.mark.parametrize("kind", TARGETS)
def test_the_judge_step_prints_nothing_of_a_file_that_a_link_of_the_branch_leads_to(world, kind, tree):
    # refs: AC-draft-32c1f8-12
    """The configuration a pull request turned into a link to a file of the runner, or to the checkout's own git
    configuration, where a token can stand: the job fails, and its log holds no text of the target, plain or in an
    annotation."""
    clone = branch_of_a_stranger(world)
    clone.link(CONFIG, clone.target(kind))
    clone.commit()
    judged = phase(world, clone.path, "judge", tree=tree)
    clone.said.append(f"the judge step: {judged.stdout}{judged.stderr}")
    assert judged.returncode != 0, clone.said
    assert (clone.holding(), clone.reads()) == ([], []), clone.said


@pytest.mark.reads_repository
def test_the_judge_step_annotates_each_finding_and_keeps_the_exit_code(world):
    """The judge step's annotations: beside check's own output, each finding is a workflow command naming its
    file, line, column and code, in check's order; a format only, so the exit code and the last line are check's. A
    clean default-branch commit, which `check` names as `baseline_candidate`, is offered as the identity baseline by
    one notice; a commit with findings is not."""
    remote = remote_with_ledgers(world)
    checkout = runner_checkout(world, remote, "clean")
    clean = job(world, checkout)
    tip = world.git(checkout, "rev-parse", "HEAD")
    assert clean.returncode == 0 and [line for line in clean.stdout.splitlines() if line.startswith("::")] == [
        f'::notice title=identity baseline::{tip} can be the identity baseline: [identity] baseline = "{tip}"'], \
        clean.stdout
    dangling = runner_checkout(world, remote, "dangling")
    write_lf(dangling / "docs/plan.md", PLAN + "Also DEC-77, then DEC-78.\n")
    world.commit_all(dangling, "two dangling citations, committed with no hook")
    failed = job(world, dangling)
    assert failed.returncode == 1, failed.stdout + failed.stderr
    assert codes(failed.stderr) == ["E-CITE-UNKNOWN", "E-CITE-UNKNOWN"], failed.stderr
    line = len(PLAN.splitlines()) + 1
    annotations = [text for text in failed.stdout.splitlines() if text.startswith("::")]
    assert annotations == [
        f"::error file=docs/plan.md,line={line},col=6,title=E-CITE-UNKNOWN::DEC-77 was never allocated, though the ledgers were just fetched",
        f"::error file=docs/plan.md,line={line},col=19,title=E-CITE-UNKNOWN::DEC-78 was never allocated, though the ledgers were just fetched",
    ], failed.stdout
    assert failed.stdout.splitlines()[-1] == "tessr check --tree HEAD exited 1", failed.stdout


REPORTED = "tessera: 1 finding reported, not failing (on-findings: report)"


def dangling_checkout(world, remote: Path, name: str = "dangling") -> Path:
    clone = runner_checkout(world, remote, name)
    write_lf(clone / "docs/plan.md", PLAN + "Also DEC-77.\n")
    world.commit_all(clone, "a dangling citation, committed with no hook")
    return clone


@pytest.mark.reads_repository
def test_ac123_on_findings_fail_is_the_default(world):
    text = (REPO / "action.yml").read_text("utf-8")
    declared = text.split("  on-findings:", 1)[1].split("runs:", 1)[0]
    assert "default: fail" in declared and "required: false" in declared, declared
    remote = remote_with_ledgers(world)
    failed = job(world, dangling_checkout(world, remote))
    assert (failed.returncode, codes(failed.stderr)) == (1, ["E-CITE-UNKNOWN"]), failed.stdout + failed.stderr
    assert REPORTED not in failed.stdout, failed.stdout


@pytest.mark.reads_repository
def test_ac123_report_prints_the_findings_and_passes(world):
    remote = remote_with_ledgers(world)
    reported = job(world, dangling_checkout(world, remote), on_findings="report")
    assert reported.returncode == 0, reported.stdout + reported.stderr
    assert codes(reported.stderr) == ["E-CITE-UNKNOWN"], reported.stderr
    lines = reported.stdout.splitlines()
    assert lines[-2:] == ["tessr check --tree HEAD exited 1", REPORTED], reported.stdout
    assert [line for line in lines if line.startswith("::error ")] != [], "the finding is annotated under report too"
    clean = job(world, runner_checkout(world, remote, "clean"), on_findings="report")
    assert clean.returncode == 0 and clean.stdout.splitlines()[-1] == "tessr check --tree HEAD exited 0", clean.stdout


@pytest.mark.reads_repository
def test_ac123_report_never_passes_a_run_that_cannot_judge(world):
    remote = remote_with_ledgers(world)
    shallow = job(world, runner_checkout(world, remote, "shallow", depth=1), on_findings="report")
    assert (shallow.returncode, codes(shallow.stderr)) == (2, ["E-CHECK-SHALLOW"]), shallow.stdout + shallow.stderr
    assert "reported, not failing" not in shallow.stdout, shallow.stdout
    unfetched = job(world, runner_checkout(world, remote, "unfetched"), ledgers=False, on_findings="report")
    assert unfetched.returncode == 2, unfetched.stdout + unfetched.stderr


@pytest.mark.reads_repository
def test_ac123_report_fails_a_configuration_check_cannot_read(world):
    """With `on-findings: report`, a pull request whose `.tessera/registries.toml` does not parse fails
    (`E-CONFIG-SYNTAX`), and so does one that names a `project.default_branch`, which remote mode refuses
    (`E-CONFIG-SCHEMA`); neither prints the reported line."""
    remote = remote_with_ledgers(world)
    feature_declaring_itself(world)
    unparsed = runner_checkout(world, remote, "unparsed")
    configuration = unparsed / ".tessera/registries.toml"
    write_lf(configuration, configuration.read_text("utf-8").replace('prefix = "DEC"', 'prefix = "DEC'))
    world.commit_all(unparsed, "an unparseable configuration, committed with no hook")
    elsewhere = runner_checkout(world, remote, "elsewhere")
    world.git(elsewhere, "switch", "-q", "feature")
    for clone, code in ((unparsed, "E-CONFIG-SYNTAX"), (elsewhere, "E-CONFIG-SCHEMA")):
        result = job(world, clone, on_findings="report")
        assert result.returncode != 0, (code, result.stdout + result.stderr)
        assert codes(result.stderr) == [code], (code, result.stderr)
        assert "reported, not failing" not in result.stdout, (code, result.stdout)


@pytest.mark.reads_repository
def test_ac123_another_value_fails_before_installing(world):
    remote = remote_with_ledgers(world)
    clone = runner_checkout(world, remote)
    for value in ("other", "", "Report", "fail "):
        refused = phase(world, clone, "inputs", on_findings=value)
        assert refused.returncode == 1, (value, refused.stdout + refused.stderr)
        assert refused.stdout == f"tessr: on-findings is fail or report; found {value!r}.\n", refused.stdout
    text = (REPO / "action.yml").read_text("utf-8")
    assert text.index("- name: inputs") < text.index("- name: install"), "the input is judged before installing"
    assert "TESSERA_ON_FINDINGS: ${{ inputs.on-findings }}" in text.split("- name: inputs", 1)[1].split("- name:", 1)[0]
    assert not (world.root / "runner-temp/tessera-action-venv").exists(), "nothing was installed"


IGNORE_ENTRY = """schema = 1

[[ignore]]
code = "E-CITE-UNKNOWN"
path = "docs/plan.md"
address = "DEC-77"
reason = "A quotation of another project's numbering."
"""


@pytest.mark.reads_repository
def test_ac123_an_ignored_finding_passes_under_fail_and_a_stale_entry_fails(world):
    remote = remote_with_ledgers(world)
    developer = world.root / "developer"
    write_lf(developer / ".tessera/ignore.toml", IGNORE_ENTRY)
    world.git(developer, "add", ".tessera/ignore.toml")
    world.git(developer, "commit", "-q", "-m", "ignore DEC-77 in the plan")
    world.git(developer, "push", "-q", "origin", "main")
    ignored = job(world, dangling_checkout(world, remote))
    assert ignored.returncode == 0, ignored.stdout + ignored.stderr
    assert any(line.startswith("ignored[E-CITE-UNKNOWN]: docs/plan.md:") for line in ignored.stdout.splitlines()), \
        ignored.stdout
    assert [line for line in ignored.stdout.splitlines() if line.startswith("::error ")] == [], \
        "an ignored finding is not annotated"
    stale = job(world, runner_checkout(world, remote, "stale"))
    assert (stale.returncode, codes(stale.stderr)) == (1, ["E-IGNORE-STALE"]), stale.stdout + stale.stderr
    reported = job(world, runner_checkout(world, remote, "stale-reported"), on_findings="report")
    assert reported.returncode == 0 and reported.stdout.splitlines()[-1] == REPORTED, reported.stdout


@pytest.mark.reads_repository
def test_ac114_a_shallow_checkout_fails_exit_2(world):
    remote = remote_with_ledgers(world)
    shallow = runner_checkout(world, remote, "shallow", depth=1)
    result = job(world, shallow)
    assert result.returncode == 2, result.stdout + result.stderr
    assert codes(result.stderr) == ["E-CHECK-SHALLOW"], result.stderr
    assert result.stdout.splitlines()[-1] == "tessr check --tree HEAD exited 2", result.stdout


@pytest.mark.reads_repository
def test_ac114_a_shallow_checkout_fails_even_when_no_citation_needs_history(world):
    remote = world.seeded_remote(FORMS_REGISTRIES)
    developer = world.clone(remote, "developer")
    assert world.tessr(developer, "setup", "converge").code == 0
    world.tessr(developer, "system", "engine", "stop")
    full = job(world, runner_checkout(world, remote, "full"))
    assert full.returncode == 0, ("a tree citing nothing passes with full history", full.stdout + full.stderr)
    shallow = job(world, runner_checkout(world, remote, "shallow", depth=1))
    assert (shallow.returncode, codes(shallow.stderr)) == (2, ["E-CHECK-SHALLOW"]), shallow.stdout + shallow.stderr


@pytest.mark.reads_repository
def test_ac115_ledgers_fetched_and_the_remote_untouched(world):
    remote = remote_with_ledgers(world)
    before = remote_refs(world, remote)
    declared = sorted(ref[len(ALLOC):] for ref in world.git(remote, "for-each-ref", "--format=%(refname)",
                                                             ALLOC).splitlines())
    assert declared == ["dec", "spec"], declared
    clone = runner_checkout(world, remote)
    result = job(world, clone)
    assert result.returncode == 0, result.stdout + result.stderr
    fetched = world.git(clone, "for-each-ref", "--format=%(refname)", "refs/tessera/fetched/origin/").splitlines()
    assert fetched == [f"refs/tessera/fetched/origin/{key}" for key in declared], fetched
    assert remote_refs(world, remote) == before, "the Action never pushes"


@pytest.mark.reads_repository
def test_ac537_a_schema_bump_in_flight_passes_the_actions_sequence(world):
    """AC-537: the steps `remote`, `ledgers` and `judge`, in that order, in a fresh clone of a configuration-only bump
    holding no ref under `refs/tessera/`, each exit 0 with the build of the bump's schema (`support.bump`)."""
    remote, _ = bump_remote(world)
    clone = fresh_clone(world, remote, "runner")
    ran = {}
    for name in ("remote", "ledgers", "judge"):
        ran[name] = phase(world, clone, name)
        if ran[name].returncode != 0:
            break
    assert phase(world, clone, "stop").returncode == 0
    assert {name: result.returncode for name, result in ran.items()} == {"remote": 0, "ledgers": 0, "judge": 0}, \
        "\n".join(f"step {name}, exit {result.returncode}:\n{result.stdout}{result.stderr}" for name, result in ran.items())


@pytest.mark.reads_repository
def test_ac216_the_judge_step_prints_no_view_notice_and_keeps_its_exit_code(world):
    """AC-216's last clause, on a runner whose view stands behind C (a checkout reused, its ledger step not run), the
    premise shown by `status` in that clone: the job judges HEAD, exits 0 and prints no view notice; HEAD, a clean
    commit of the default branch, is offered as the identity baseline, its one notice."""
    remote = remote_with_ledgers(world)
    runner = runner_checkout(world, remote)
    assert phase(world, runner, "ledgers").returncode == 0
    developer = world.root / "developer"
    assert world.tessr(developer, "mint", "dec", "Fourth").code == 0
    world.commit_all(developer, "DEC-4")
    world.git(developer, "push", "-q", "origin", "main")
    world.git(runner, "fetch", "-q", "origin")
    told = world.tessr(runner, "status", "--json").json()["notices"]
    assert [notice["address"] for notice in told] == ["DEC-4"], told
    judged = job(world, runner, ledgers=False)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    head = world.git(runner, "rev-parse", "HEAD")
    baseline = f'::notice title=identity baseline::{head} can be the identity baseline: [identity] baseline = "{head}"'
    assert [line for line in (judged.stdout + judged.stderr).splitlines() if "notice" in line] == [baseline], \
        judged.stdout + judged.stderr


MISSING = ("::warning title=missing ledger::{key}: this job found no ledger of {key}, though {landed} landed at {commit} "
           "after its declaration: it judged the files alone, where a retired entry reads as bound; see tessr explain "
           "E-ALLOC-ABSENT")


def landed_since(world, lose: tuple[str, ...]) -> tuple[Path, dict[str, tuple[str, str]]]:
    """An upstream with two registries, a number of each landed after their declaration, its ledgers `lose` deleted; and
    the number and the commit, at 12 digits, by key."""
    remote = world.seeded_remote(FIRST_LEDGERS, {"docs/adr/DOC-1.md": "# DOC-1 \u2014 One\n"})
    author = world.clone(remote, "author")
    landed = {}
    for key, title in (("adr", "Two"), ("notes", "First")):
        minted = world.tessr(author, "mint", key, title, "--json")
        assert minted.code == 0, minted.out + minted.err
        commit = world.commit_all(author, title)
        landed[key] = (minted.json()["id"], commit[:12])
    world.git(author, "push", "-q", "origin", "main")
    for key in lose:
        world.git(remote, "update-ref", "-d", ALLOC + key)
    return remote, landed


def warned(result: subprocess.CompletedProcess) -> list[str]:
    return [line for line in (result.stdout + result.stderr).splitlines() if line.startswith("::warning")]


@pytest.mark.reads_repository
@pytest.mark.parametrize("on_findings", ["fail", "report"])
@pytest.mark.parametrize("where", ["a-fork", "one-deleted"])
def test_a_job_with_a_ledger_missing_passes_with_one_warning_for_each(world, where, on_findings):
    # refs: AC-460
    remote, landed = landed_since(world, ("adr",) if where == "one-deleted" else ())
    if where == "a-fork":
        fork = world.root / "fork.git"
        world.git(world.root, "clone", "-q", "--bare", str(remote), str(fork))
        remote = fork
    done = job(world, runner_checkout(world, remote), on_findings=on_findings)
    assert done.returncode == 0, done.stdout + done.stderr
    keys = ("adr",) if where == "one-deleted" else ("adr", "notes")
    assert warned(done) == [MISSING.format(key=key, landed=landed[key][0], commit=landed[key][1]) for key in keys]


@pytest.mark.reads_repository
def test_a_job_with_a_ledger_missing_still_fails_on_a_number_it_cannot_judge(world):
    # refs: AC-460
    remote, _ = landed_since(world, ("adr",))
    clone = runner_checkout(world, remote)
    write_lf(clone / "NOTES.md", "See DOC-7.\n")
    world.commit_all(clone, "a citation above every landed number")
    for on_findings in ("fail", "report"):
        done = job(world, clone, on_findings=on_findings)
        assert done.returncode == 2 and "error[E-CHECK-LEDGER]" in done.stderr, done.stdout + done.stderr


@pytest.mark.reads_repository
@pytest.mark.parametrize("state", ["the-first-ledger-waits", "every-ledger-held"])
def test_a_job_warns_of_no_ledger_where_none_is_missing(world, state):
    # refs: AC-460, AC-134
    if state == "every-ledger-held":
        remote, _ = landed_since(world, ())
    else:  # a repository of one Registry: nothing but the job's own fetch shows that no Ledger is there
        remote = world.seeded_remote(FIRST_LEDGERS[:FIRST_LEDGERS.index("[registries.notes]")],
                                     {"docs/adr/DOC-1.md": "# DOC-1 \u2014 One\n"}, started=False)
    done = job(world, runner_checkout(world, remote))
    assert done.returncode == 0 and warned(done) == [], done.stdout + done.stderr


@pytest.mark.reads_repository
def test_a_warning_of_a_missing_ledger_is_escaped_as_an_error_is(world):
    # refs: AC-460
    report = {"errors": [], "missing": [{"registry": "a%b", "landed": "DOC-2\r\n::error::x", "commit": "c" * 40}]}
    done = run_bounded([sys.executable, str(REPO / "ci/annotate.py")], input=json.dumps(report).encode("utf-8"),
                       capture_output=True)
    assert done.stdout.decode("utf-8").splitlines() == [MISSING.format(key="a%25b", landed="DOC-2%0D%0A::error::x", commit="c" * 12)]


@pytest.mark.reads_repository
def test_ac115_without_the_ledger_step_the_job_cannot_judge(world):
    remote = remote_with_ledgers(world)
    clone = runner_checkout(world, remote)
    result = job(world, clone, ledgers=False)
    assert result.returncode == 2, result.stdout + result.stderr
    assert codes(result.stderr) == ["E-CHECK-LEDGER", "E-CHECK-LEDGER"], result.stderr


@pytest.mark.reads_repository
def test_ac115_another_remote_name_judges_as_origin(world):
    remote = remote_with_ledgers(world, "team")
    before = remote_refs(world, remote)
    clone = runner_checkout(world, remote)
    result = job(world, clone, remote="team")
    assert result.returncode == 0, result.stdout + result.stderr
    assert world.git(clone, "remote") == "origin\nteam"
    assert world.git(clone, "rev-parse", "refs/remotes/team/main") == world.git(clone, "rev-parse", "origin/main")
    fetched = world.git(clone, "for-each-ref", "--format=%(refname)", "refs/tessera/fetched/team/").splitlines()
    assert fetched == ["refs/tessera/fetched/team/dec", "refs/tessera/fetched/team/spec"], fetched
    assert remote_refs(world, remote) == before, "the Action never pushes"
    dangling = runner_checkout(world, remote, "dangling")
    write_lf(dangling / "docs/plan.md", PLAN + "Also DEC-77.\n")
    world.commit_all(dangling, "a dangling citation")
    failed = job(world, dangling, remote="team")
    assert (failed.returncode, codes(failed.stderr)) == (1, ["E-CITE-UNKNOWN"]), failed.stderr


# -- AC-134: the ledger step fetches the floors -----------------------------------------------------------------

@pytest.mark.reads_repository
@pytest.mark.parametrize("name", ["origin", "team"])
def test_ac115_a_checkout_made_by_git_init_judges_as_a_clone(world, name):
    """In a checkout made by `git init`, `git remote add origin` and `git fetch`, which records no
    `refs/remotes/origin/HEAD`, the job judges as in a clone, with `remote` left to `origin` and with `remote: team`;
    the remote's refs are unchanged."""
    remote = remote_with_ledgers(world, name)
    before = remote_refs(world, remote)
    checkout = init_checkout(world, remote, "runner")
    result = job(world, checkout, remote=name)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines()[-1] == "tessr check --tree HEAD exited 0", result.stdout
    fetched = world.git(checkout, "for-each-ref", "--format=%(refname)", f"refs/tessera/fetched/{name}/").splitlines()
    assert fetched == [f"refs/tessera/fetched/{name}/dec", f"refs/tessera/fetched/{name}/spec"], fetched
    assert remote_refs(world, remote) == before, "the Action never pushes"


@pytest.mark.reads_repository
def test_ac115_a_pull_request_naming_a_default_branch_fails(world):
    """In a checkout made by `git init`, a pull request whose `.tessera/registries.toml` names a
    `project.default_branch`, which remote mode refuses, fails with `E-CONFIG-SCHEMA`."""
    remote = remote_with_ledgers(world)
    feature_declaring_itself(world)
    checkout = init_checkout(world, remote, "runner", ref="origin/feature")
    result = job(world, checkout)
    assert result.returncode != 0, result.stdout + result.stderr
    assert codes(result.stderr) == ["E-CONFIG-SCHEMA"], result.stderr


PULL = "refs/remotes/pull/1/merge"


def pull_request_checkout(world, remote: Path, name: str) -> Path:
    """What a pull request's checkout at depth 1 holds: made by `git init`, `git remote add origin` and `git fetch
    --depth 1 origin +refs/pull/1/merge:refs/remotes/pull/1/merge`, no other ref, that merge ref checked out. The remote
    holds `refs/pull/1/merge`, a merge of `main` with a commit adding one file, pushed by `remote_with_ledgers`'s
    developer clone."""
    developer = world.root / "developer"
    world.git(developer, "switch", "-q", "-c", "topic")
    write_lf(developer / "notes.md", "# Notes\n")
    world.commit_all(developer, "a pull request's change")
    world.git(developer, "switch", "-q", "--detach", "main")
    world.git(developer, "merge", "-q", "--no-ff", "-m", "Merge pull request 1", "topic")
    remote_name = world.git(developer, "remote")
    world.git(developer, "push", "-q", remote_name, "HEAD:refs/pull/1/merge")
    world.git(developer, "switch", "-q", "main")
    path = world.repo(name)
    world.git(path, "remote", "add", "origin", remote.as_uri())
    world.git(path, "fetch", "-q", "--depth", "1", "origin", f"+refs/pull/1/merge:{PULL}")
    world.git(path, "switch", "-q", "--detach", PULL)
    assert world.git(path, "for-each-ref", "--format=%(refname)") == PULL, "the checkout holds another ref"
    return path


@pytest.mark.reads_repository
@pytest.mark.parametrize("name", ["origin", "team"])
def test_ac115_a_depth_1_pull_request_checkout_reaches_tessr_check(world, name):
    """In a pull request's checkout at depth 1 holding only `refs/remotes/pull/1/merge`, with `remote` left to `origin`
    and with `remote: team`, the Remote and Ledger steps exit 0 and `tessr check` runs, exiting 2 with `E-CHECK-SHALLOW`
    as it does in a clone of depth 1 (AC-114), never a configuration error."""
    remote = remote_with_ledgers(world, name)
    checkout = pull_request_checkout(world, remote, "runner")
    for step in ("inputs", "remote", "ledgers"):
        ran = phase(world, checkout, step, name)
        assert ran.returncode == 0, (step, ran.stdout + ran.stderr)
    judged = phase(world, checkout, "judge", name)
    assert judged.stdout.splitlines()[-1] == "tessr check --tree HEAD exited 2", judged.stdout + judged.stderr
    assert codes(judged.stderr) == ["E-CHECK-SHALLOW"], judged.stderr
    shallow = job(world, runner_checkout(world, remote, "shallow-clone", depth=1), remote=name)
    assert (shallow.returncode, codes(shallow.stderr)) == (2, ["E-CHECK-SHALLOW"]), "as in a clone of depth 1"
    assert phase(world, checkout, "stop", name).returncode == 0


def detached(world, remote: Path) -> None:
    world.git(remote, "update-ref", "--no-deref", "HEAD", world.git(remote, "rev-parse", "refs/heads/main"))


def absent(world, remote: Path) -> None:
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/none")


@pytest.mark.reads_repository
@pytest.mark.parametrize("name", ["origin", "team"])
@pytest.mark.parametrize("head", [detached, absent], ids=["detached", "absent-branch"])
def test_ac115_a_remote_whose_head_names_no_branch_fails_the_remote_step(world, head, name):
    """With a bare remote whose HEAD is detached, and with one whose HEAD names a branch it does not hold, the Remote
    step exits non-zero, its output naming the remote, and `tessr check` does not run, with `origin` and with
    `remote: team`."""
    remote = remote_with_ledgers(world, name)
    checkout = runner_checkout(world, remote)
    head(world, remote)
    failed = job(world, checkout, remote=name)
    told = failed.stdout + failed.stderr
    assert failed.returncode != 0, told
    assert re.search(rf"\bremote {name}\b|\bremote {name}'s\b", told), f"the output names no remote {name}: {told}"
    assert "tessr check --tree" not in told and codes(failed.stderr) == [], f"tessr check ran: {told}"


@pytest.mark.reads_repository
def test_ac134_the_ledger_step_fetches_the_floors_with_the_ledgers(world):
    remote = remote_with_ledgers(world)
    developer = world.root / "developer"
    blob = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=developer, env=world.env, check=True,
                       input=b"OLD\n", capture_output=True).stdout.decode().strip()
    counter = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=developer, env=world.env, check=True,
                          input=b"4\n", capture_output=True).stdout.decode().strip()
    tree = run_bounded(["git", "mktree"], cwd=developer, env=world.env, check=True, capture_output=True,
                       input=f"100644 blob {counter}\tcounter\n100644 blob {blob}\tprefix\n".encode()
                       ).stdout.decode().strip()
    floor = run_bounded(["git", "commit-tree", tree, "-m", "Floor OLD at 4\n"], cwd=developer, env=world.env,
                        check=True, capture_output=True).stdout.decode().strip()
    world.git(developer, "push", "-q", "origin", f"{floor}:refs/tessera/floor/OLD")
    clone = runner_checkout(world, remote)
    result = job(world, clone)
    assert result.returncode == 0, result.stdout + result.stderr
    assert world.git(clone, "rev-parse", "refs/tessera/fetched-floor/origin/OLD") == floor
    script = (REPO / "ci/action.sh").read_text("utf-8")
    step = script.split("ledgers() {", 1)[1].split("\n}", 1)[0]
    assert step.strip() == "tessr system fetch", f"the ledgers step runs tessr system fetch, which fetches and never writes (AC-291): {step}"
    judged = script.split("judge() {", 1)[1].split("\n}", 1)[0]
    checks = [line.strip() for line in judged.splitlines() if "tessr check --tree" in line and "echo" not in line]
    assert len(checks) == 2 and all('--tree "$TESSERA_TREE" --fetched' in line for line in checks), \
        f"the judge step's checks state the fetch the ledgers step made: {checks}"
    unfetched = job(world, runner_checkout(world, remote, "unfetched"), ledgers=False)
    nexts = [line for line in unfetched.stderr.splitlines() if line.startswith("  next:")]
    assert nexts == [f"  next: {NEXT_FETCH}"] * 2, unfetched.stderr

@pytest.mark.reads_repository
@pytest.mark.parametrize("name", ["origin", "team"])
def test_ac134_the_ledger_step_runs_tessr_fetch_and_its_one_git_fetch_is_the_plans(world, name):
    """The ledgers step runs `tessr system fetch` (ADR-2.2), whose one `git fetch` is, argument for argument as git
    receives it, the command `tessr system fetch --plan` prints: `--prune`, `--no-auto-maintenance`, `--end-of-options`, the remote, the default
    branch and the alloc, reset and floor refspecs, in that order (ADR-29.2.4); a reset witness on the remote lands in
    `refs/tessera/fetched-reset/<remote>/`, and the judge step then passes."""
    remote = remote_with_ledgers(world, name)
    developer = world.root / "developer"
    head = world.git(developer, "rev-parse", "HEAD")
    world.git(developer, "push", "-q", name, f"{head}:refs/tessera/reset/witness")
    clone = runner_checkout(world, remote)
    for step in ("inputs", "remote"):
        ran = phase(world, clone, step, remote=name)
        assert ran.returncode == 0, f"{step}: {ran.stdout}{ran.stderr}"
    planned = world.tessr(clone, "system", "fetch", "--plan", "--json")
    assert planned.code == 0, planned.out
    assert world.tessr(clone, "system", "engine", "stop").code == 0
    trace = world.root / "git-trace.txt"
    world.env, untraced = {**world.env, "GIT_TRACE": str(trace)}, world.env
    try:
        fetched = phase(world, clone, "ledgers", remote=name)
    finally:
        world.env = untraced
    assert fetched.returncode == 0, fetched.stdout + fetched.stderr
    fetches = traced_fetches(trace)
    expected = shlex.split(planned.json()["command"])[1:]
    assert fetches == [expected], f"tessr system fetch ran {fetches}, not the fetch its plan prints, {expected}"
    command, prune, no_upkeep, *rest = fetch_argv(name, "main")
    assert [command, prune, no_upkeep] == ["fetch", "--prune", "--no-auto-maintenance"]
    assert expected == [command, prune, no_upkeep, END_OF_OPTIONS, *rest], expected
    assert world.git(clone, "rev-parse", f"refs/tessera/fetched-reset/{name}/witness") == head
    judged = phase(world, clone, "judge", remote=name)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert phase(world, clone, "stop", remote=name).returncode == 0


@pytest.mark.reads_repository
def test_ac116_the_installed_build_is_the_actions_and_the_engine_stops(world):
    remote = remote_with_ledgers(world)
    clone = runner_checkout(world, remote)
    env_without_source = {key: value for key, value in world.env.items() if key != "PYTHONPATH"}
    world.env = env_without_source
    installed = phase(world, clone, "install", searched_first=Path(sys.executable).parent)
    assert installed.returncode == 0, installed.stdout + installed.stderr
    venv_bin = (world.root / "runner-temp/github_path").read_text("utf-8").strip()
    scripts = venv_executable(world.root / "runner-temp/tessera-action-venv", "python").parent
    assert venv_bin == str(scripts), f"GITHUB_PATH holds {venv_bin!r}, expected the venv's scripts {str(scripts)!r}"
    expected = run_bounded([sys.executable, "-c", "from tessr.foundation.wire import build_digest; print(build_digest())"],
                           env={**os.environ, "PYTHONPATH": str(SRC)}, capture_output=True, encoding="utf-8", check=True)
    version = tomllib.loads((REPO / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    assert installed.stdout.splitlines()[-1] == f"tessr {version}, build {expected.stdout.strip()}", installed.stdout
    probe = "import tessr; print(tessr.product_version())"
    reported = run_bounded([str(scripts / Path(sys.executable).name), "-c", probe], cwd=world.root,
                           env=env_without_source, capture_output=True, encoding="utf-8", check=True)
    assert reported.stdout == f"{version}\n", \
        f"the installed engine names {reported.stdout!r}, the install step {version!r}: one version names the build"
    sys.path.insert(0, str(SRC))
    from tessr.foundation.runtime import Runtime
    endpoint = Runtime(clone / ".git").endpoint_path
    for planted, expected_exit in ((None, 0), ("Also DEC-77.\n", 1)):
        if planted is not None:
            write_lf(clone / "docs/plan.md", PLAN + planted)
            world.commit_all(clone, "a dangling citation")
        for name in ("remote", "ledgers"):
            assert phase(world, clone, name, searched_first=Path(venv_bin)).returncode == 0
        judged = phase(world, clone, "judge", searched_first=Path(venv_bin))
        assert judged.returncode == expected_exit, judged.stdout + judged.stderr
        assert endpoint.exists(), "check ran through the engine"
        stopped = phase(world, clone, "stop", searched_first=Path(venv_bin))
        assert stopped.returncode == 0 and stopped.stdout == "engine stopped\n", stopped.stdout + stopped.stderr
        assert not endpoint.exists(), "the engine is stopped whether the check passed or failed"


ENGINE_KEEPS_ITS_LOCK = """import sys
from tessr.foundation.errors import Diagnostic
from pathlib import Path
from tessr.foundation.runtime import lock_holder_step
from tessr.foundation.wire import canonical_json
if [word for word in sys.argv[1:] if word != "--json"] != ["system", "engine", "stop"]:
    print("this tessr runs only system engine stop; it was run with", sys.argv[1:], file=sys.stderr)
    sys.exit(3)
diagnostic = Diagnostic("E-ENGINE-STOP", ".git/tessera/engine.lock", "the engine did not stop when asked",
                        "the engine's lock released", "the stop answered, then the engine still holds its lock 15 "
                        "seconds later", lock_holder_step(Path(".git/tessera/engine.lock")))
if "--json" in sys.argv[1:]:
    print(canonical_json({"error": diagnostic.to_json(), "exit": 2}).decode("utf-8"))
else:
    print(diagnostic.render("tessr system engine"), file=sys.stderr)
sys.exit(2)
"""
"""`tessr system engine stop` as it fails when the engine keeps its lock 15 s after the stop's answer
(`E-ENGINE-STOP`): the CLI's own failure, printed as the CLI prints a refusal, to standard error, or with `--json` to
standard output, exit 2. That the CLI fails so is proven against an engine that keeps its lock
(`tests/doors/test_client_waits.py`); here the step's handling of that failure is the subject, and a real engine that
keeps its lock would cost the step's 15 s wait."""


STOP_CRASHES = """import sys
print("Traceback (most recent call last):", file=sys.stderr)
print("RuntimeError: 100% broken", file=sys.stderr)
sys.exit(1)
"""
"""`tessr system engine stop` failing in a way no code names: an unhandled error, two lines on standard error, exit 1, its
output holding a `%` the workflow command escapes."""

STOP_FAILURES = {
    "engine-keeps-its-lock": (ENGINE_KEEPS_ITS_LOCK, 2, "E-ENGINE-STOP"),
    "unhandled-error": (STOP_CRASHES, 1, "RuntimeError: 100%25 broken"),
}
"""Each failure of `tessr system engine stop` the stop step meets: the shim, its exit code, and what the warning must name."""


@pytest.mark.reads_repository
@pytest.mark.parametrize("failure", sorted(STOP_FAILURES))
def test_the_stop_step_reports_any_failure_of_engine_stop_as_a_warning_and_succeeds(world, failure):
    """The stop step never fails a user's job, whatever `tessr system engine stop`'s failure; it prints the failure
    as one workflow warning naming the exit code and the output, `%`, CR and LF escaped, and succeeds, the job's verdict
    staying the judge step's."""
    source, code, named = STOP_FAILURES[failure]
    clone = world.repo("runner")
    shim = world.root / "stop-shim"
    command_shim(shim, "tessr", source)
    stopped = phase(world, clone, "stop", searched_first=shim)
    warnings = [line for line in stopped.stdout.splitlines() if line.startswith("::warning")]
    assert stopped.returncode == 0, (f"the stop step exited {stopped.returncode} when tessr system engine stop failed:\n"
                                     f"{stopped.stdout}{stopped.stderr}")
    assert len(warnings) == 1, f"one ::warning workflow command, its output escaped:\n{stopped.stdout}{stopped.stderr}"
    assert f"tessr system engine stop exited {code}" in warnings[0] and named in warnings[0], (
        f"the warning does not name exit {code} and {named!r}: {warnings[0]!r}")


@pytest.mark.reads_repository
def test_ac117_an_older_python_fails_naming_its_version(world):
    remote = remote_with_ledgers(world)
    clone = runner_checkout(world, remote)
    old = world.root / "old-python"
    command_shim(old, INTERPRETER, 'import sys\nif "print" in " ".join(sys.argv[2:3]):\n    print("3.10.12")\n'
                                   'else:\n    sys.exit(1)\n')
    result = phase(world, clone, "install", searched_first=old)
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout == "tessr: needs Python 3.12 or later; found Python 3.10.12.\n", result.stdout
    assert not (world.root / "runner-temp/tessera-action-venv").exists(), "it fails before installing"


@pytest.mark.reads_repository
def test_ac192_an_interpreter_that_runs_no_python_fails_install_naming_it(world):
    """A Microsoft Store alias named `python` prints where to get Python and exits 9009 without running any; bash
    reads an exit status modulo 256, 49."""
    clone = runner_checkout(world, remote_with_ledgers(world))
    alias = world.root / "store-alias"
    command_shim(alias, INTERPRETER, 'import sys\nprint("Python was not found", file=sys.stderr)\nsys.exit(9009)\n')
    result = phase(world, clone, "install", searched_first=alias)
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout == (f"tessr: needs Python 3.12 or later; {INTERPRETER} exited {9009 % 256} without printing a "
                             "Python version.\n"), result.stdout
    assert not (world.root / "runner-temp/tessera-action-venv").exists(), "it fails before installing"


@pytest.mark.reads_repository
def test_ac192_the_action_refuses_no_platform():
    text = (REPO / "action.yml").read_text("utf-8")
    steps = [line.strip()[len("- name: "):] for line in text.splitlines() if line.strip().startswith("- name: ")]
    assert steps == ["inputs", "install", "remote", "ledgers", "judge", "stop"], steps
    assert "runner.os" not in text and "Windows" not in text, "action.yml still names a platform"
    assert all(line.strip() == "shell: bash" for line in text.splitlines() if line.strip().startswith("shell:")), text
    stop = text.split("- name: stop", 1)[1]
    assert "if: always() && steps.install.outcome == 'success'" in stop, stop


@pytest.mark.reads_repository
def test_every_uses_is_pinned_to_a_commit_sha():
    for path in [REPO / "action.yml", *sorted((REPO / ".github/workflows").glob("*.yml"))]:
        for number, line in enumerate(path.read_text("utf-8").splitlines(), 1):
            stripped = line.strip().removeprefix("- ")
            if not stripped.startswith("uses:"):
                continue
            target = stripped[len("uses:"):].split("#", 1)[0].strip()
            if target == "./":
                continue
            ref = target.rpartition("@")[2]
            assert len(ref) == 40 and all(char in "0123456789abcdef" for char in ref), f"{path.name}:{number}: {target}"
    workflow = (REPO / ".github/workflows/tessera.yml").read_text("utf-8")
    assert "permissions:\n  contents: read\n" in workflow and "fetch-depth: 0" in workflow and "uses: ./" in workflow


# -- AC-402: the release train's gate on the default branch (ADR-32.2.6), ci/release_version.py -----------------------

RELEASE_GATE = REPO / "ci/release_version.py"


def state_version(world, repo: Path, version: str) -> str:
    write_lf(repo / "pyproject.toml", f'[project]\nname = "fixture"\nversion = "{version}"\n')
    return world.commit_all(repo, f"state {version}")


def release_gate(world, repo: Path) -> subprocess.CompletedProcess:
    return run_bounded([sys.executable, str(RELEASE_GATE)], cwd=repo, env=world.env, capture_output=True,
                       encoding="utf-8")


@pytest.mark.reads_repository
def test_ac402_a_release_version_passes_only_at_the_commit_its_tag_marks_and_a_local_version_passes(world):
    repo = world.repo("released")
    tagged = state_version(world, repo, "0.2.0")
    world.git(repo, "tag", "-a", "-m", "release 0.2.0", "v0.2.0")
    passed = release_gate(world, repo)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert passed.stdout == "release version: 0.2.0 is the release tag v0.2.0 marks, this commit; passes\n"

    write_lf(repo / "later.txt", "a later change\n")
    later = world.commit_all(repo, "a later commit that still states 0.2.0")
    refused = release_gate(world, repo)
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert refused.stdout == (f"release version: pyproject.toml states 0.2.0, released as tag v0.2.0 at {tagged[:12]}, "
                              f"and this commit {later[:12]} is another; state 0.2.0+unreleased in [project] "
                              "version\n"), refused.stdout

    state_version(world, repo, "0.2.0+unreleased")
    local = release_gate(world, repo)
    assert local.returncode == 0, local.stdout + local.stderr
    assert local.stdout == "release version: 0.2.0+unreleased is a local version; passes\n"

    for version in ("0.3.0.dev0", "0.3.0"):
        untagged = state_version(world, repo, version)
        result = release_gate(world, repo)
        assert result.returncode == 1, result.stdout + result.stderr
        assert result.stdout == (f"release version: pyproject.toml states {version}, and no tag v{version} marks this "
                                 f"commit {untagged[:12]}; state 0.2.0+unreleased in [project] version\n"), result.stdout


@pytest.mark.reads_repository
def test_ac402_a_release_version_on_a_history_with_no_release_tag_names_the_first_development_version(world):
    repo = world.repo("unreleased")
    write_lf(repo / "README", "a commit before any version\n")
    world.commit_all(repo, "nothing stated yet")
    world.git(repo, "tag", "not-a-release")
    commit = state_version(world, repo, "0.1.0.dev1")
    result = release_gate(world, repo)
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout == (f"release version: pyproject.toml states 0.1.0.dev1, and no tag v0.1.0.dev1 marks this "
                             f"commit {commit[:12]}; state 0.1.0.dev0+unreleased in [project] version\n"), result.stdout


@pytest.mark.reads_repository
def test_ac402_a_tag_that_is_no_release_tag_names_no_version_to_state(world):
    """Only a release tag, v and a digit, is the last release a refusal names: a nearer `vendor-x` is passed over."""
    repo = world.repo("vendored")
    state_version(world, repo, "0.1.0.dev1")
    world.git(repo, "tag", "-a", "-m", "release 0.1.0.dev1", "v0.1.0.dev1")
    state_version(world, repo, "0.1.0.dev1+unreleased")
    world.git(repo, "tag", "vendor-x")
    commit = state_version(world, repo, "0.2.0")
    result = release_gate(world, repo)
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout == (f"release version: pyproject.toml states 0.2.0, and no tag v0.2.0 marks this commit "
                             f"{commit[:12]}; state 0.1.0.dev1+unreleased in [project] version\n"), result.stdout


@pytest.mark.reads_repository
def test_ac402_a_development_release_is_a_release_its_tag_marks(world):
    repo = world.repo("development")
    state_version(world, repo, "0.1.0.dev0+unreleased")
    released_at = state_version(world, repo, "0.1.0.dev1")
    world.git(repo, "tag", "-a", "-m", "release 0.1.0.dev1", "v0.1.0.dev1")
    passed = release_gate(world, repo)
    assert (passed.returncode, passed.stdout) == \
        (0, "release version: 0.1.0.dev1 is the release tag v0.1.0.dev1 marks, this commit; passes\n"), \
        passed.stdout + passed.stderr
    write_lf(repo / "later.txt", "a later change\n")
    later = world.commit_all(repo, "a later commit that still states 0.1.0.dev1")
    refused = release_gate(world, repo)
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert refused.stdout == (f"release version: pyproject.toml states 0.1.0.dev1, released as tag v0.1.0.dev1 at "
                              f"{released_at[:12]}, and this commit {later[:12]} is another; state "
                              "0.1.0.dev1+unreleased in [project] version\n"), refused.stdout


@pytest.mark.reads_repository
@pytest.mark.parametrize("version, local", [("0.2.0+desk", True), ("0.2.0.dev1+unreleased", True), ("0.2.0rc1", False),
                                            ("0.2.0.dev3", False), ("1!2.0", False)])
def test_ac402_a_local_version_passes_and_any_other_is_a_release(world, version, local):
    repo = world.repo("versions")
    state_version(world, repo, version)
    if not local:
        world.git(repo, "tag", f"v{version}")
    write_lf(repo / "later.txt", "a later change\n")
    world.commit_all(repo, "later")
    result = release_gate(world, repo)
    if local:
        assert (result.returncode, result.stdout) == (0, f"release version: {version} is a local version; passes\n")
    else:
        assert result.returncode == 1 and f"tag v{version} at " in result.stdout and \
            f"state {version}+unreleased in" in result.stdout, result.stdout + result.stderr


@pytest.mark.reads_repository
def test_ac402_a_shallow_checkout_cannot_be_judged(world):
    source = world.repo("source")
    state_version(world, source, "0.2.0")
    world.git(source, "tag", "v0.2.0")
    write_lf(source / "later.txt", "a later change\n")
    world.commit_all(source, "later")
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", "--no-tags", source.as_uri(), str(shallow))
    result = release_gate(world, shallow)
    assert result.returncode == 2, result.stdout + result.stderr
    assert result.stdout == ("release version: the checkout is shallow, so it may lack the release tags; check out with "
                             "fetch-depth: 0\n"), result.stdout


# -- AC-588: the release workflow's check of a release commit, ci/release_version.py --release v<V> -------------------

CLOUD_MANIFEST = ".claude/plugins/tessera-cloud/.claude-plugin/plugin.json"


PROJECT_SERVERS = ".mcp.json"


def door(pinned: str) -> dict:
    """The `tessera` server run by uvx from `tessr==<pinned>`, as the cloud plugin and `.mcp.json` declare it."""
    return {"command": "uvx", "args": ["--from", f"tessr=={pinned}", "tessr", "system", "mcp", "--client", "claude-code"]}


def release_commit(world, repo: Path, version: str, pinned: str | None = None, project: str | None = None) -> str:
    """A commit stating `version`, its cloud plugin's `version` and `--from tessr==<pinned>` both `pinned`, by default
    `version` with no local segment, and `.mcp.json`'s `tessera` server pinning `project`, by default `pinned`."""
    pinned = version.partition("+")[0] if pinned is None else pinned
    project = pinned if project is None else project
    write_lf(repo / "pyproject.toml", f'[project]\nname = "fixture"\nversion = "{version}"\n')
    manifest = {"name": "tessera", "version": pinned, "mcpServers": {"tessera": door(pinned)}}
    (repo / CLOUD_MANIFEST).parent.mkdir(parents=True, exist_ok=True)
    write_lf(repo / CLOUD_MANIFEST, json.dumps(manifest, indent=2) + "\n")
    write_lf(repo / PROJECT_SERVERS, json.dumps({"mcpServers": {"tessera": door(project)}}, indent=2) + "\n")
    return world.commit_all(repo, f"state {version}")


def release_check(world, repo: Path, *argv: str) -> subprocess.CompletedProcess:
    return run_bounded([sys.executable, str(RELEASE_GATE), *argv], cwd=repo, env=world.env, capture_output=True,
                       encoding="utf-8")


@pytest.mark.reads_repository
def test_ac588_the_release_check_passes_the_commit_its_tag_marks_that_states_its_version_and_pins_it(world):
    repo = world.repo("release")
    release_commit(world, repo, "0.1.0.dev0+unreleased", "0.1.0.dev0")
    release_commit(world, repo, "0.1.0.dev1")
    world.git(repo, "tag", "-a", "-m", "release 0.1.0.dev1", "v0.1.0.dev1")
    result = release_check(world, repo, "--release", "v0.1.0.dev1")
    assert (result.returncode, result.stdout) == \
        (0, "release version: v0.1.0.dev1 marks this commit, which states 0.1.0.dev1, and the cloud plugin and "
            ".mcp.json pin tessr==0.1.0.dev1; passes\n"), result.stdout + result.stderr


@pytest.mark.reads_repository
def test_ac588_the_release_check_refuses_another_version_a_local_one_a_tag_elsewhere_or_none_and_a_stale_pin(world):
    stated = world.repo("stated")
    release_commit(world, stated, "0.1.0.dev1")
    world.git(stated, "tag", "v0.1.0.dev2")
    refused = release_check(world, stated, "--release", "v0.1.0.dev2")
    assert (refused.returncode, refused.stdout) == \
        (1, "release version: refused: this commit states 0.1.0.dev1, and the tag v0.1.0.dev2 names 0.1.0.dev2; "
            "nothing is published\n"), refused.stdout + refused.stderr

    local = world.repo("local")
    release_commit(world, local, "0.1.0.dev1+unreleased")
    world.git(local, "tag", "v0.1.0.dev1+unreleased")
    refused = release_check(world, local, "--release", "v0.1.0.dev1+unreleased")
    assert (refused.returncode, refused.stdout) == \
        (1, "release version: refused: 0.1.0.dev1+unreleased has a local segment, which PyPI refuses; nothing is "
            "published\n"), refused.stdout + refused.stderr

    parent = world.repo("parent")
    tagged = release_commit(world, parent, "0.1.0.dev1")
    world.git(parent, "tag", "v0.1.0.dev1")
    write_lf(parent / "later.txt", "a later change\n")
    child = world.commit_all(parent, "a child that still states 0.1.0.dev1")
    refused = release_check(world, parent, "--release", "v0.1.0.dev1")
    assert (refused.returncode, refused.stdout) == \
        (1, f"release version: refused: the tag v0.1.0.dev1 marks {tagged[:12]}, not this commit {child[:12]}; "
            "nothing is published\n"), refused.stdout + refused.stderr

    untagged = world.repo("untagged")
    commit = release_commit(world, untagged, "0.1.0.dev1")
    refused = release_check(world, untagged, "--release", "v0.1.0.dev1")
    assert (refused.returncode, refused.stdout) == \
        (1, f"release version: refused: no tag v0.1.0.dev1 marks this commit {commit[:12]}; nothing is published\n"), \
        refused.stdout + refused.stderr

    stale = world.repo("stale")
    release_commit(world, stale, "0.1.0.dev1", "0.1.0.dev0")
    world.git(stale, "tag", "v0.1.0.dev1")
    refused = release_check(world, stale, "--release", "v0.1.0.dev1")
    assert (refused.returncode, refused.stdout) == \
        (1, f"release version: refused: the cloud plugin's {CLOUD_MANIFEST} states version 0.1.0.dev0 and starts its "
            "server with --from tessr==0.1.0.dev0; a release of 0.1.0.dev1 states version 0.1.0.dev1 and starts it "
            "with --from tessr==0.1.0.dev1; nothing is published\n"), refused.stdout + refused.stderr


@pytest.mark.reads_repository
def test_the_release_check_refuses_a_project_server_file_that_runs_another_server_than_the_cloud_plugin(world):
    """ADR-12.2: the project's `.mcp.json` declares the `tessera` server the cloud plugin runs, moved by the same
    release commit; one left at the previous release refuses the release, naming both servers."""
    stale = world.repo("project-stale")
    release_commit(world, stale, "0.1.0.dev1", project="0.1.0.dev0")
    world.git(stale, "tag", "v0.1.0.dev1")
    refused = release_check(world, stale, "--release", "v0.1.0.dev1")
    assert (refused.returncode, refused.stdout) == \
        (1, f"release version: refused: {PROJECT_SERVERS} runs its tessera server as "
            f"{json.dumps(door('0.1.0.dev0'), sort_keys=True)}, and the cloud plugin as "
            f"{json.dumps(door('0.1.0.dev1'), sort_keys=True)}; a release states the same server in both; nothing is "
            "published\n"), refused.stdout + refused.stderr


@pytest.mark.reads_repository
@pytest.mark.parametrize("argv", [["--release"], ["--release", "0.1.0.dev1"], ["v0.1.0.dev1"],
                                  ["--release", "vendor-x"]])
def test_ac588_the_release_check_cannot_judge_an_argument_that_names_no_tag(world, argv):
    repo = world.repo("argued")
    release_commit(world, repo, "0.1.0.dev1")
    world.git(repo, "tag", "v0.1.0.dev1")
    result = release_check(world, repo, *argv)
    assert (result.returncode, result.stdout) == \
        (2, "release version: usage: python3 ci/release_version.py [--release v<version>]\n"), \
        result.stdout + result.stderr


@pytest.mark.reads_repository
def test_every_checkout_leaves_no_credential_and_the_default_branch_runs_the_release_gate():
    for path in sorted((REPO / ".github/workflows").glob("*.yml")):
        lines = path.read_text("utf-8").splitlines()
        for number, line in enumerate(lines):
            if "uses: actions/checkout@" not in line:
                continue
            indent = len(line) - len(line.lstrip(" -"))
            block = []
            for following in lines[number + 1:]:
                if following.strip() and len(following) - len(following.lstrip(" ")) < indent or \
                        following.lstrip().startswith("- "):
                    break
                block.append(following.strip())
            assert "persist-credentials: false" in block, f"{path.name}:{number + 1}: {block}"
    workflow = (REPO / ".github/workflows/tessera.yml").read_text("utf-8")
    assert "run: python3 ci/release_version.py" in workflow, workflow


@pytest.mark.reads_repository
def test_the_first_answer_measurement_runs_only_when_dispatched_and_reads_contents_alone():
    """The workflow measuring the first answer on Windows and macOS (`measure-first-answer.yml`): only a dispatch
    starts it, its token holds no permission but the job's `contents: read`, and it runs the instrument on both."""
    import yaml

    workflow = yaml.safe_load((REPO / ".github/workflows/measure-first-answer.yml").read_text("utf-8"))
    triggers = workflow[True]
    assert triggers == {"workflow_dispatch": None}, f"the measurement starts on more than a dispatch: {triggers}"
    assert workflow["permissions"] == {}, workflow["permissions"]
    jobs = workflow["jobs"]
    assert [job["permissions"] for job in jobs.values()] == [{"contents": "read"}], jobs
    measure = jobs["measure"]
    assert measure["strategy"]["matrix"]["os"] == ["windows-2025", "macos-26"], measure["strategy"]
    runs = [step["run"] for step in measure["steps"] if "run" in step]
    assert any("python tools/measure/first_answer.py --runs 5" in run for run in runs), runs


# -- The owner's approval validates (CONTRIBUTING.md): the review bell, the validator and the check `verdict` ----------

VALIDATOR_WORKFLOWS = {name: REPO / f".github/workflows/{name}.yml" for name in ("review", "validator", "verdict")}


def validator_module():
    """`ci/validator.py`, loaded under a name of its own, so no other test sees it imported."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("ci_validator_under_test", REPO / "ci/validator.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def workflow(name: str) -> dict:
    import yaml
    loaded = yaml.safe_load(VALIDATOR_WORKFLOWS[name].read_text("utf-8"))
    # YAML 1.1 reads the key `on` as the boolean true.
    loaded["on"] = loaded.pop(True)
    return loaded


@pytest.mark.reads_repository
def test_the_bell_runs_the_pull_requests_definition_so_it_holds_no_permission_and_names_no_secret():
    bell = workflow("review")
    assert set(bell["on"]) == {"pull_request_review"} and bell["permissions"] == {}, bell
    assert "secrets." not in VALIDATOR_WORKFLOWS["review"].read_text("utf-8")
    for job in bell["jobs"].values():
        assert "permissions" not in job and "environment" not in job, job
        assert all("uses" not in step for step in job["steps"]), job


DEFAULT_BRANCH_ONLY = "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)"


def publish_names_its_key_alone(text: str) -> None:
    """kb-publish.yml, which signs the knowledge base's file on each push to main: it runs on that push and on a
    dispatch alone, each job enters the environment `kb-publish`, which only the Default branch may enter, and runs on
    the Default branch alone; the one secret it names is that environment's signing key, in the `env` of the step
    `sign`, and no `run:` holds an expression. The engine the export started is stopped in the export step, so no
    process of `tessr` runs while the key is on disk."""
    import yaml
    loaded = yaml.safe_load(text)
    on = loaded[True]
    assert set(on) <= {"push", "workflow_dispatch"} and on["push"] == {"branches": ["main"]}, on
    assert text.count("secrets.") == 1, "kb-publish.yml names more than its signing key"
    for name, job in loaded["jobs"].items():
        assert job["environment"] == "kb-publish" and job["if"] == DEFAULT_BRANCH_ONLY, (name, job)
        steps = {step.get("name"): step for step in job["steps"]}
        assert steps["sign"]["env"] == {"KB_SIGNING_KEY": "${{ secrets.TESSERA_KB_SIGNING_KEY }}"}, steps["sign"]
        assert steps["export"]["run"].rstrip().endswith("tessr system engine stop"), steps["export"]
        named = [step.get("name") for step in job["steps"]]
        assert named.index("export") < named.index("sign"), named
        for step in job["steps"]:
            assert "${{" not in step.get("run", ""), step


@pytest.mark.reads_repository
def test_only_the_default_branchs_definitions_name_a_secret_and_each_in_the_environment_validation():
    """A secret of the repository's scope reaches every workflow a pull request defines; the App's key is an
    environment secret, named only by the jobs of the two workflows that run the Default branch's definition. The
    one job that runs `tessr` on a pull request's tree before any approval, verdict.yml's `drafts`, enters no
    environment and names no secret: a step that ran code there could read every secret its job was given. The
    knowledge base's signing key is the secret of the environment `kb-publish` (`publish_names_its_key_alone`)."""
    for path in sorted((REPO / ".github/workflows").glob("*.yml")):
        text = path.read_text("utf-8")
        if path.stem == "kb-publish":
            publish_names_its_key_alone(text)
            continue
        if path.stem not in ("validator", "verdict"):
            assert "secrets." not in text, f"{path.name} names a secret"
            continue
        loaded = workflow(path.stem)
        assert set(loaded["on"]) <= {"workflow_run", "workflow_dispatch"}, loaded["on"]
        for name, job in loaded["jobs"].items():
            if (path.stem, name) == ("verdict", "drafts"):
                assert "environment" not in job and "secrets." not in json.dumps(job), job
                assert set(job["permissions"].values()) == {"read"}, job["permissions"]
            else:
                assert job["environment"] == "validation", (path.name, name)
                assert "python3 -I ci/validator.py drafts" not in json.dumps(job), (path.name, name)
            assert "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)" in job["if"]
            for step in job["steps"]:
                assert "ref" not in step.get("with", {}), (path.name, step)
                if "run" in step:
                    assert "${{" not in step["run"] and "python3 -I ci/validator.py " in step["run"], step


@pytest.mark.reads_repository
def test_verdict_runs_when_any_workflow_that_can_define_a_required_check_completes():
    """`verdict` judges the jobs of a pull request's runs of the event `pull_request`, and any job of such a workflow
    is a check the ruleset may require; it runs on `workflow_run` alone, so a workflow its trigger list misses can
    complete last and leave `verdict` waiting for the required jobs, as `windows` did once it was required. The list
    is exactly the workflows of the event `pull_request` and the review bell's: a new leg is refused until it is
    named, and a name no workflow carries is refused as a typo, since GitHub ignores it silently."""
    import yaml
    module = validator_module()
    events: dict[str, set[str]] = {}
    jobs: dict[str, list[str]] = {}
    for path in sorted((REPO / ".github/workflows").glob("*.y*ml")):
        text = path.read_text("utf-8")
        loaded = yaml.safe_load(text)
        on = loaded.get(True, loaded.get("on"))
        assert isinstance(loaded.get("name"), str), f"{path.name} has no name a workflow_run trigger could name"
        assert loaded["name"] not in events, f"two workflows are named {loaded['name']}"
        events[loaded["name"]] = {on} if isinstance(on, str) else set(on)
        jobs[loaded["name"]] = module.job_names(text)
    triggers = workflow("verdict")["on"]["workflow_run"]["workflows"]
    expected = sorted(name for name, on in events.items() if on & {"pull_request", "pull_request_review"})
    assert sorted(triggers) == expected, f"verdict.yml's workflow_run triggers {sorted(triggers)}, not {expected}"
    for check in ("tessera", "linux", "identity"):
        assert any(check in jobs[name] for name in triggers), f"no workflow verdict runs after defines {check}"


@pytest.mark.reads_repository
def test_the_validator_runs_a_pinned_build_and_the_app_slug_is_one_name():
    module = validator_module()
    pinned = workflow("validator")["jobs"]["validate"]["env"]["TESSR_COMMIT"]
    assert re.fullmatch(r"[0-9a-f]{40}", pinned), pinned
    assert workflow("verdict")["jobs"]["drafts"]["env"]["TESSR_COMMIT"] == pinned, "the drafts' plan and the validation" \
        " run one build"
    identity = (REPO / ".github/workflows/identity.yml").read_text("utf-8")
    assert f"APP_SLUG: {module.APP_SLUG}\n" in identity
    assert "\nimport tessr" not in (REPO / "ci/validator.py").read_text("utf-8")


@pytest.mark.reads_repository
def test_the_owners_file_reads_as_the_host_reads_it_and_refuses_a_rule_it_cannot_read():
    module = validator_module()
    rules = module.owners_rules((REPO / ".github/CODEOWNERS").read_text("utf-8"))
    assert module.owners_of("docs/adr/ADR-001-x.md", rules) == ("coderoast-dev",)
    assert module.owners_of(".github/workflows/verdict.yml", rules) == ("coderoast-dev",)
    assert module.owners_of("action.yml", rules) == ("coderoast-dev",)
    assert module.owners_of("src/tessr/doors/cli.py", rules) == ("coderoast-dev",)
    assert module.owners_of("docs/adrx/a.md", rules) == ("coderoast-dev",)
    assert rules[0] == ("*", ("coderoast-dev",)), "the owners' file's first rule owns every path"
    last = module.owners_rules("/docs/ @a\n/docs/x.md @B # a comment\n/docs/y.md\n")
    assert [module.owners_of(path, last) for path in ("docs/a.md", "docs/x.md", "docs/y.md")] == [("a",), ("b",), ()]
    assert module.owners_of("docs/adrx/a.md", module.owners_rules("/docs/adr/ @a\n")) == ()
    every = module.owners_rules("* @a\n/docs/ @b\n/docs/y.md\n")
    assert [module.owners_of(path, every) for path in ("src/x.py", "docs/a.md", "docs/y.md")] == [("a",), ("b",), ()]
    for line in ("*.md @a", "** @a", "/* @a", "docs/ @a", "/docs/*.md @a", "/docs/ @org/team", "/docs/ a@b.c", "/ @a"):
        with pytest.raises(module.Refusal):
            module.owners_rules(line + "\n")


@pytest.mark.reads_repository
def test_every_registrys_storage_is_owned_as_its_configuration_is():
    """The owners' file is derived from `.tessera/registries.toml`: each registry's storage, and each file of the
    names, has the owner of the configuration by a line of its own, read as the validator reads the file. The
    catch-all `*` is set aside, so a registry the file forgets fails here even while `*` would own it."""
    module = validator_module()
    rules = [rule for rule in module.owners_rules((REPO / ".github/CODEOWNERS").read_text("utf-8")) if rule[0] != "*"]
    configuration = tomllib.loads((REPO / ".tessera/registries.toml").read_text("utf-8"))
    owner = module.owners_of(".tessera/registries.toml", rules)
    assert owner, "the owners' file gives .tessera/registries.toml no owner"
    probes = {}
    for key, registry in configuration["registries"].items():
        storage = registry["storage"]
        assert storage["kind"] in ("file", "directory"), (key, storage["kind"])
        probes[key] = storage["path"] if storage["kind"] == "file" else f"{storage['path']}/entry.md"
    for number, path in enumerate(configuration["global"]["files"]):
        probes[f"{configuration['global']['key']}[{number}]"] = path
    unowned = {key: (path, module.owners_of(path, rules)) for key, path in probes.items()
               if module.owners_of(path, rules) != owner}
    assert not unowned, f"registries whose storage the owners' file does not give {owner}: {unowned}"


@pytest.mark.reads_repository
def test_an_approval_stands_until_its_author_requests_changes_or_it_is_dismissed():
    module = validator_module()

    def review(identifier, login, state, commit="a" * 40):
        return {"id": identifier, "user": {"login": login}, "state": state, "commit_id": commit}

    assert module.standing_approvals([review(1, "Owner", "APPROVED"), review(2, "owner", "COMMENTED", "b" * 40)]) == \
        {"owner": ("a" * 40, 1)}
    assert module.standing_approvals([review(1, "owner", "APPROVED"), review(2, "owner", "CHANGES_REQUESTED")]) == {}
    assert module.standing_approvals([review(1, "owner", "DISMISSED")]) == {}
    assert module.standing_approvals([review(1, "owner", "CHANGES_REQUESTED"), review(2, "owner", "APPROVED",
                                                                                     "c" * 40)]) == {"owner": ("c" * 40, 2)}


@pytest.mark.reads_repository
def test_an_approval_covers_its_commit_the_apps_attested_validation_on_it_and_a_clean_update_from_main(tmp_path):
    module = validator_module()
    repo = str(tmp_path)

    def run(*args):
        return module.git(repo, *args).stdout.strip()

    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    run_bounded(["git", "init", "-q", "-b", "main", repo], check=True)

    def commit(path, text, message):
        write_lf(tmp_path / path, text)
        module.git(repo, "add", path)
        module.git(repo, "commit", "-q", "-m", message, env=env)
        return run("rev-parse", "HEAD")

    commit("base.txt", "base\n", "base")
    run("switch", "-q", "-c", "work")
    approved = commit("docs.md", "draft\n", "the approved head")
    validation = commit("docs.md", "granted\n", "Validate the draft")
    run("switch", "-q", "main")
    on_main = commit("other.txt", "main moved\n", "main moves")
    run("switch", "-q", "work")
    module.git(repo, "merge", "-q", "--no-edit", "main", env=env)
    update = run("rev-parse", "HEAD")
    later = commit("docs.md", "an agent's later change\n", "after the approval")
    run("switch", "-q", "-c", "forged", update)
    write_lf(tmp_path / "planted.txt", "not in either parent\n")
    module.git(repo, "add", "planted.txt")
    module.git(repo, "commit", "-q", "--amend", "--no-edit", env=env)
    forged_merge = run("rev-parse", "HEAD")
    attested = {validation: approved}
    graph = module.Graph(repo, "main", attested.get)
    assert module.covered(approved, approved, graph)
    assert module.covered(validation, approved, graph)
    assert module.covered(update, approved, graph)
    assert not module.covered(later, approved, graph), "a push after the approval"
    assert not module.covered(forged_merge, approved, graph), "a merge whose tree is not git's clean merge"
    assert not module.covered(validation, approved, module.Graph(repo, "main", {}.get)), "a validation unattested"
    assert not module.covered(on_main, approved, graph)
    assert module.uncovered({"docs.md": ("owner",)}, {"owner": (approved, 7)}, update, graph) == []
    assert module.uncovered({"docs.md": ("owner",)}, {"owner": (approved, 7)}, later, graph) == ["docs.md"]
    assert module.uncovered({"docs.md": ("owner",)}, {"someone": (later, 8)}, later, graph) == ["docs.md"]


REQUIRED_NOW = [(".github/workflows/tessera.yml", "tessera", 15368), (".github/workflows/tests.yml", "linux", 15368),
                (".github/workflows/identity.yml", "identity", 15368)]


def actions_app(run):
    return 15368


@pytest.mark.reads_repository
def test_the_required_jobs_count_only_as_workflow_runs_of_this_pull_request_from_their_own_files():
    """A status or a check run that a branch's workflow posts is no workflow run of the event `pull_request`, and a run
    of a pull request into another base, or of another workflow file, is not this pull request's."""
    module = validator_module()
    head = "h" * 40
    pull = {"number": 5, "base": {"ref": "main", "repo": {"full_name": "o/r"}},
            "head": {"ref": "work", "repo": {"full_name": "o/r"}}}

    def run(identifier, path, status="completed", number=5, base="main", event="pull_request"):
        return {"id": identifier, "event": event, "head_sha": head, "path": path, "status": status,
                "pull_requests": [{"number": number, "base": {"ref": base}}]}

    jobs = {1: [{"name": "tessera", "status": "completed", "conclusion": "success"}], 2: [{"name": "linux", "status": "completed", "conclusion": "success"},
                                                                    {"name": "windows", "status": "completed", "conclusion": "failure"}],
            3: [{"name": "identity", "status": "completed", "conclusion": "success"}], 4: [{"name": "tessera", "status": "completed", "conclusion": "failure"}]}
    green = [run(1, ".github/workflows/tessera.yml"), run(2, ".github/workflows/tests.yml"),
             run(3, ".github/workflows/identity.yml")]
    assert module.judge_jobs(green, lambda found: jobs[found["id"]], pull, head, REQUIRED_NOW, actions_app) == ([], [])
    waiting, failed = module.judge_jobs(green + [run(4, ".github/workflows/tessera.yml")],
                                        lambda found: jobs[found["id"]], pull, head, REQUIRED_NOW, actions_app)
    assert waiting == [] and failed == ["tessera: run 4 concluded failure"], failed
    for stranger in (run(1, ".github/workflows/forged.yml"), run(1, ".github/workflows/tessera.yml", number=6),
                     run(1, ".github/workflows/tessera.yml", base="evil"),
                     run(1, ".github/workflows/tessera.yml", event="push")):
        waiting, failed = module.judge_jobs([stranger] + green[1:], lambda found: jobs[found["id"]], pull, head, REQUIRED_NOW, actions_app)
        assert waiting == ["tessera: no run of .github/workflows/tessera.yml for this head yet"] and failed == []
    waiting, _ = module.judge_jobs([run(1, ".github/workflows/tessera.yml", status="queued")] + green[1:],
                                   lambda found: [] if found["id"] == 1 else jobs[found["id"]], pull, head,
                                   REQUIRED_NOW, actions_app)
    assert waiting == ["tessera: run 1 is queued, and job tessera not started"], waiting
    # The Windows leg, or any job no check requires, still running in the run that holds `linux` holds nothing.
    jobs[2] = [{"name": "linux", "status": "completed", "conclusion": "success"},
               {"name": "windows part 9", "status": "in_progress", "conclusion": None}]
    running = [run(1, ".github/workflows/tessera.yml"), run(2, ".github/workflows/tests.yml", status="in_progress"),
               run(3, ".github/workflows/identity.yml")]
    assert module.judge_jobs(running, lambda found: jobs[found["id"]], pull, head, REQUIRED_NOW, actions_app) == ([], [])
    jobs[2] = [{"name": "linux", "status": "in_progress", "conclusion": None}]
    assert module.judge_jobs(running, lambda found: jobs[found["id"]], pull, head, REQUIRED_NOW, actions_app) == (
        ["linux: job linux of run 2 is in_progress"], [])
    jobs[2] = [{"name": "linux", "status": "completed", "conclusion": "skipped"}]
    assert module.judge_jobs(running, lambda found: jobs[found["id"]], pull, head, REQUIRED_NOW, actions_app) == (
        [], ["linux: run 2 concluded skipped"])
    jobs[2] = [{"name": "part 1", "status": "completed", "conclusion": "success"}]
    assert module.judge_jobs(green, lambda found: jobs[found["id"]], pull, head, REQUIRED_NOW, actions_app) == (
        [], ["linux: run 2 of .github/workflows/tests.yml has no job linux"])
    assert module.judge_jobs(running, lambda found: jobs[found["id"]], pull, head, REQUIRED_NOW, actions_app) == (
        ["linux: run 2 is in_progress, and job linux not started"], [])
    # A run of another integration than the one the rule names is not the job the rule requires.
    jobs[2] = [{"name": "linux", "status": "completed", "conclusion": "success"}]
    assert module.judge_jobs(green, lambda found: jobs[found["id"]], pull, head, REQUIRED_NOW, lambda found: 99) == (
        [], [f"{job}: run {number} is not of the integration 15368 its rule names"
             for number, (_, job, _) in enumerate(REQUIRED_NOW, 1)])
    fork = {"number": 9, "base": {"ref": "main", "repo": {"full_name": "o/r"}},
            "head": {"ref": "work", "repo": {"full_name": "f/r"}}}
    assert module.of_this_pull_request({"pull_requests": [], "head_branch": "work",
                                        "head_repository": {"full_name": "f/r"}}, fork)
    assert not module.of_this_pull_request({"pull_requests": [], "head_branch": "work",
                                            "head_repository": {"full_name": "o/r"}}, pull)
    assert module.skips_ci("Fix\n\n[skip ci]") and module.skips_ci("x\n\nskip-checks: true") and \
        not module.skips_ci("skip the CI flakes")


# -- What a head drafts (ci/validator.py): the App's `drafts`, its comment, the tests' short cut and `verdict` ----------

def the_tests_workflow(name: str = "tests") -> dict:
    import yaml
    loaded = yaml.safe_load((REPO / f".github/workflows/{name}.yml").read_text("utf-8"))
    loaded["on"] = loaded.pop(True)
    return loaded


@pytest.mark.reads_repository
def test_the_tests_skip_on_the_apps_word_read_by_the_default_branchs_reader_and_never_skip_a_verdict_job_otherwise():
    """Every Linux part waits for `drafting` and runs only on its `false`; `linux` runs unless it says `true`, so a
    `drafting` job that failed leaves it to fail on parts that never ran, never skipped. The Windows and macOS legs
    run on no pull request and no push, every 6 hours and on dispatch (the Founder's decision of 2026-12-08: their
    parts held the runners every pull request waited for), so they have no reader to ask, since `drafting` answers a
    pull request alone; their schedules are off the hour and 20 min apart, and no run of theirs is ever cancelled."""
    linux = the_tests_workflow()["jobs"]
    assert set(linux) == {"drafting", "part", "linux", "unicode-15"}, sorted(linux)
    crons = []
    for leg in ("windows", "macos"):
        loaded = the_tests_workflow(f"tests-{leg}")
        jobs = loaded["jobs"]
        assert set(jobs) == {f"{leg}-part", leg}, sorted(jobs)
        assert set(loaded["on"]) == {"schedule", "workflow_dispatch"}, (leg, loaded["on"])
        assert loaded["concurrency"]["cancel-in-progress"] is False, (leg, loaded["concurrency"])
        assert jobs[leg]["needs"] == [f"{leg}-part"] and jobs[leg]["if"] == "${{ always() }}", (leg, jobs[leg])
        assert "needs" not in jobs[f"{leg}-part"] and "if" not in jobs[f"{leg}-part"], (leg, jobs[f"{leg}-part"])
        [cron] = [entry["cron"] for entry in loaded["on"]["schedule"]]
        crons.append(cron)
    assert crons == ["17 0,6,12,18 * * *", "37 0,6,12,18 * * *"], crons
    reader = linux["drafting"]
    checkout = reader["steps"][0]
    assert checkout["with"]["ref"] == "${{ github.event.repository.default_branch }}", checkout
    assert reader["steps"][1]["run"].startswith("python3 -I ci/validator.py drafting || {\n"), reader["steps"][1]
    assert 'echo "drafting=false" >> "$GITHUB_OUTPUT"' in reader["steps"][1]["run"], "a reader that fails runs every test"
    assert "drafting=true" not in reader["steps"][1]["run"], "only the reader says a head drafts"
    assert reader["permissions"] == {"checks": "read", "contents": "read"}, reader["permissions"]
    for name in ("part", "unicode-15"):
        assert "drafting" in linux[name]["needs"] and linux[name]["if"].startswith(
            "${{ needs.drafting.outputs.drafting == 'false' && ("), (name, linux[name]["if"])
    assert "drafting" in linux["linux"]["needs"] and linux["linux"]["if"].startswith(
        "${{ always() && needs.drafting.outputs.drafting != 'true' && ("), linux["linux"]["if"]


def a_drafts_check(identifier, conclusion, count="0", slug=None, status="completed"):
    return {"id": identifier, "status": status, "conclusion": conclusion, "external_id": count,
            "app": {"slug": slug or validator_module().APP_SLUG}}


class FakeApi:
    """The host's answers a test gives, and the writes the code makes. `validations` maps a commit to the check runs
    `validation` on it."""

    def __init__(self, module, check_runs=(), comments=(), validations=None):
        self.module = module
        self.check_runs = list(check_runs)
        self.comments = [dict(comment) for comment in comments]
        self.validations = dict(validations or {})
        self.writes: list[tuple[str, str, dict]] = []
        self.repository = "o/r"

    def repo(self, path):
        return f"repos/o/r/{path}"

    def pages(self, path, key=None):
        if "/check-runs?" in path:
            if "check_name=validation" in path:
                return list(self.validations.get(path.split("/commits/")[1].split("/")[0], ()))
            assert "check_name=drafts" in path, path
            return list(self.check_runs)
        assert path.endswith("/comments"), path
        return [dict(comment) for comment in self.comments]

    def call(self, method, path, body=None):
        self.writes.append((method, path, body))
        return (201 if method == "POST" else 200), {}


@pytest.mark.reads_repository
def test_only_the_apps_completed_drafts_check_says_a_head_drafts_and_only_neutral_counts():
    module = validator_module()
    assert module.drafted_count(module.drafts_check(FakeApi(module, [a_drafts_check(1, "neutral", "2")]), "h")) == 2
    newest = [a_drafts_check(1, "neutral", "2"), a_drafts_check(3, "success")]
    assert module.drafted_count(module.drafts_check(FakeApi(module, newest), "h")) == 0
    forged = [a_drafts_check(1, "neutral", "2", slug="github-actions"), a_drafts_check(2, "neutral", "3", status="queued")]
    assert module.drafts_check(FakeApi(module, forged), "h") is None
    assert module.drafted_count(None) == 0 and module.drafted_count(a_drafts_check(1, "failure", "4")) == 0
    assert module.drafted_count(a_drafts_check(1, "neutral", "x")) == 0


@pytest.mark.reads_repository
def test_a_plan_names_its_grants_and_endings_and_a_plan_of_another_shape_or_head_is_not_read():
    module = validator_module()
    answer = {"sync": {"grants": [{"draft": "ZZ-draft-0a0a0a-1", "id": "ZZ-4", "path": "docs/a.md"},
                                  {"adopt": "docs/x.md", "id": "ZZ-9", "path": "docs/x.md"}],
                       "endings": [{"act": "retire", "key": "ZZ-3", "successor": "ZZ-4"}]}}
    assert module.drafted(answer) == ["ZZ-draft-0a0a0a-1 \u2192 ZZ-4", "adopt docs/x.md \u2192 ZZ-9",
                                      "retire ZZ-3, superseded by ZZ-4"]
    assert module.drafted({"sync": {"grants": []}}) == []
    head = "a" * 40
    good = {"head": head, "state": "drafts", "lines": ["ZZ-draft-0a0a0a-1 \u2192 ZZ-4"], "endings": ["retire ZZ-3"],
            "text": ""}
    assert module.sound_plan(good, head) == good
    assert module.sound_plan({**good, "state": "none", "lines": []}, head) == {**good, "state": "none", "lines": []}
    for bad in ({**good, "head": "b" * 40}, {**good, "state": "granted"}, {**good, "lines": "ZZ-1"},
                {**good, "lines": []}, {**good, "state": "none"}, {**good, "text": None}, None, [],
                {key: value for key, value in good.items() if key != "endings"}, {**good, "endings": "retire ZZ-3"},
                {**good, "state": "refused", "lines": []}):
        assert module.sound_plan(bad, head) is None, bad


# The shape of the plan `tessr draft stop --plan --json` printed on CodeRoasted/tessera#122 at its validation commit
# 098b37b, its ids made up: the grants written, one retirement drafted in `.tessera/moves`, which no validation
# writes (ADR-34.2.11.7).
RETIRE_ENDING = {"line": "retire\tZZ-532\t0\t\tWithdrawn", "act": "retire", "key": "ZZ-532", "successor": "",
                 "reason": "Withdrawn", "title": "A configuration of schema 14 is refused once"}


def drafts_of(module, monkeypatch, tmp_path, answer, head):
    """What `read_drafts` says `head` drafts when the pinned build's plan there is `answer`, with no clone and no
    build: every step that reaches git, the host or `tessr` answers as the runner would."""
    monkeypatch.setenv("WORK", str(tmp_path))
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setattr(module.subprocess, "run", lambda *args, **options: subprocess.CompletedProcess(args, 0))
    monkeypatch.setattr(module, "fetch_pull", lambda git_dir, number: None)
    monkeypatch.setattr(module, "git", lambda git_dir, *args, **options: subprocess.CompletedProcess(args, 0, "", ""))
    monkeypatch.setattr(module, "tessr", lambda arguments, cwd, extra=None: subprocess.CompletedProcess(
        arguments, 0, "", ""))
    monkeypatch.setattr(module, "stop_engine", lambda work: None)
    monkeypatch.setattr(module, "plan_json", lambda work: (answer, "d1g3st"))
    return module.read_drafts(str(tmp_path), 122, {"head": {"sha": head, "ref": "contract/self-bump"}})


@pytest.mark.reads_repository
def test_a_drafted_ending_lands_with_the_branch_and_never_holds_its_validated_head(tmp_path, monkeypatch):
    """CodeRoasted/tessera#122 drafted three numbers and `retire ZZ-532`. The App's validation granted the numbers and,
    as ADR-34.2.11.7 says, wrote no ending: the retirement lands with the branch and the first validation after the
    landing records it. Counted as a drafted act, the ending kept the validated head drafting for ever: `drafts`
    neutral, the tests skipped, `verdict` "approved, waiting for the validation: 1 draft". A head's drafted acts are
    its grants alone; its endings are named to the owner, and hold nothing."""
    module = validator_module()
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_RUN_ID", "4242")
    validated = "098b37b7" + "0" * 32
    plan = drafts_of(module, monkeypatch, tmp_path, {"sync": {"grants": [], "endings": [RETIRE_ENDING]}}, validated)
    assert plan == {"head": validated, "state": "none", "lines": [], "endings": ["retire ZZ-532"], "text": ""}, plan
    assert module.sound_plan(json.loads(json.dumps(plan)), validated) == plan, "the plan crosses the job output whole"
    host = FakeApi(module)
    module.say_drafts(host, plan)
    module.say_comment(host, 122, plan)
    (check, comment) = host.writes
    assert check[2]["conclusion"] == "success" and check[2]["external_id"] == "0", check
    assert check[2]["output"]["summary"] == "- `retire ZZ-532`, lands with the branch", check
    assert module.drafted_count(a_drafts_check(1, check[2]["conclusion"], check[2]["external_id"])) == 0, \
        "`drafting` reads no drafted act, so the tests run, and `verdict` judges `tessera` and `linux` on this head"
    assert comment[2]["body"] == (
        f"{module.MARK}\nThis pull request drafts no act at `098b37b70000`: the tests run in full.\n\nIt also drafts 1"
        " ending, which no validation writes: `retire ZZ-532`. Approving the head lets it land with the branch, and"
        " the first validation after the landing records it in the Ledger."), comment
    approved = "5e095b3e" + "0" * 32
    grants = [{"draft": "ZZ-draft-0a0a0a-3", "id": "ZZ-533", "path": "docs/a.md"},
              {"adopt": "docs/x.md", "id": "ZZ-534", "path": "docs/x.md"}]
    before = drafts_of(module, monkeypatch, tmp_path, {"sync": {"grants": grants, "endings": [RETIRE_ENDING]}},
                       approved)
    assert (before["state"], before["lines"], before["endings"]) == (
        "drafts", ["ZZ-draft-0a0a0a-3 \u2192 ZZ-533", "adopt docs/x.md \u2192 ZZ-534"], ["retire ZZ-532"]), before
    drafting = FakeApi(module)
    module.say_drafts(drafting, before)
    ((_, _, posted),) = drafting.writes
    assert (posted["conclusion"], posted["external_id"]) == ("neutral", "2"), "the grants alone wait for the validation"
    assert posted["output"]["summary"].endswith("\n- `retire ZZ-532`, lands with the branch"), posted


@pytest.mark.reads_repository
def test_the_validation_that_records_a_landed_ending_says_so_in_its_commit_and_its_attestation(tmp_path, monkeypatch):
    """After the landing, the Default branch's Moves file holds the retirement, and the next validation of any pull
    request records it in the Ledger (`tessr draft stop --plan` lists it under `acts`). The App's write to the Ledger
    is named where its other writes are: the commit message and the summary of its `validation`, whose grants read
    back unchanged."""
    module = validator_module()
    answer = {"sync": {"grants": [], "acts": [{"registry": "acceptance", "line": RETIRE_ENDING["line"]}]}}
    assert module.recorded(answer) == ["retire ZZ-532 in acceptance"]
    assert module.plan_of("h", answer)["state"] == "none", "a landed act to record holds no head"
    approved = "b" * 40
    chosen = {"outcome": "apply", "number": 7, "ref": "work", "head": approved, "approved": approved, "login": "owner",
              "review": 9, "node": "N", "digest": "d", "grants": [], "recorded": module.recorded(answer)}
    write_lf(tmp_path / "validation.json", json.dumps(chosen))
    for name, value in {"RUNNER_TEMP": str(tmp_path), "WORK": str(tmp_path / "work"), "APP_TOKEN": "a",
                        "GITHUB_REPOSITORY": "o/r"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    posted, made = [], []

    class App:
        repository = "o/r"

        def __init__(self, token, repository):
            pass

        def repo(self, path):
            return f"repos/o/r/{path}"

        def get(self, path):
            return {"head": {"sha": approved}} if path.endswith("pulls/7") else {"tree": {"sha": "t" * 40}}

        def graphql(self, query, variables):
            made.append(variables["input"]["message"]["body"])
            return {"createCommitOnBranch": {"commit": {"oid": "c" * 40}}}

    monkeypatch.setattr(module, "Api", App)
    monkeypatch.setattr(module, "tessr", lambda arguments, cwd, extra=None: subprocess.CompletedProcess(
        arguments, 0, "", ""))
    monkeypatch.setattr(module, "file_changes", lambda work, commit: {"additions": [{"path": ".tessera/moves"}],
                                                                      "deletions": []})
    monkeypatch.setattr(module, "git", lambda git_dir, *args, **options: subprocess.CompletedProcess(args, 0,
                                                                                                    "t" * 40 + "\n", ""))
    monkeypatch.setattr(module, "post_check", lambda api, name, head, status, conclusion, title, text, external_id="":
                        posted.append(text))
    monkeypatch.setattr(module, "arm", lambda app, chosen, validated: 0)
    assert module.apply() == 0
    assert made == [f"Validated-by: owner, review 9, on {approved}\nRecorded: retire ZZ-532 in acceptance\n"], made
    (text,) = posted
    assert text.endswith("\n- recorded `retire ZZ-532 in acceptance`"), text
    assert module.recorded_grants({"output": {"summary": text}}) == [], "a recorded act is no grant"


def the_apps_comment(module, identifier, body):
    return {"id": identifier, "user": {"login": f"{module.APP_SLUG}[bot]"}, "body": body}


PLANTED = {"id": 1, "user": {"login": "someone"}, "body": "<!-- tessera: what this pull request drafts -->\nplanted"}


@pytest.mark.reads_repository
def test_the_apps_one_comment_says_what_a_drafting_head_drafts_and_is_edited_in_place(monkeypatch):
    module = validator_module()
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("GITHUB_RUN_ID", "4242")
    head = "c0ffee" + "0" * 34
    plan = {"head": head, "state": "drafts", "lines": ["ZZ-draft-0a0a0a-1 → ZZ-4"], "endings": [], "text": ""}
    body = module.drafts_comment(plan)
    assert body == (module.MARK + "\nThis pull request drafts 1 act. Approving it validates it: "
                    "`ZZ-draft-0a0a0a-1 → ZZ-4`. Until then, checks that refuse provisional ids are expected to"
                    " fail, and the tests run after the validation.\n\nAt `c0ffee000000`. The numbers are the plan's as"
                    " the Ledger stands now: if another pull request takes them first, the validation grants the next"
                    " free ones."), body
    first = FakeApi(module)
    module.say_drafts(first, plan)
    module.say_comment(first, 7, plan)
    (check, comment) = first.writes
    assert check[1] == "repos/o/r/check-runs" and check[2]["conclusion"] == "neutral" and check[2]["external_id"] == "1"
    assert check[2]["details_url"] == "https://github.com/o/r/actions/runs/4242", "the run that posted it, not the homepage"
    assert check[2]["output"]["title"] == "1 drafted act: approving the head validates it", check
    assert comment == ("POST", "repos/o/r/issues/7/comments", {"body": body}), "a drafting head starts the comment"
    standing = the_apps_comment(module, 5, body)
    again = FakeApi(module, comments=[PLANTED, standing])
    module.say_comment(again, 7, plan)
    assert again.writes == [], "the same words are not written again"
    redrafted = {**plan, "head": "e" * 40}
    moved = FakeApi(module, comments=[PLANTED, standing])
    module.say_comment(moved, 7, redrafted)
    assert moved.writes == [("PATCH", "repos/o/r/issues/comments/5", {"body": module.drafts_comment(redrafted)})], \
        "one comment, the App's own, edited in place: the planted one is never touched"


@pytest.mark.reads_repository
def test_the_apps_one_comment_says_what_the_apps_validation_granted_read_from_its_check_run(tmp_path, monkeypatch):
    """After the validation the head drafts nothing, and the comment says what each validation on its first-parent
    line granted, as the summary `apply` wrote on the App's own check run `validation` records it. A check run of that
    name anyone else posts, or one naming another commit than the parent, grants nothing; a later clean update of the
    branch keeps the grants and names its own head."""
    module = validator_module()
    repo = str(tmp_path)
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    run_bounded(["git", "init", "-q", "-b", "main", repo], check=True)

    def commit(path, text, message):
        write_lf(tmp_path / path, text)
        module.git(repo, "add", path)
        module.git(repo, "commit", "-q", "-m", message, env=env)
        return module.git(repo, "rev-parse", "HEAD").stdout.strip()

    commit("base.txt", "base\n", "base")
    module.git(repo, "switch", "-q", "-c", "work")
    approved = commit("docs.md", "ZZ-draft-0a0a0a-1 ZZ-draft-0a0a0a-2\n", "the approved head")
    validation = commit("docs.md", "ZZ-512 ZZ-513\n", "Validate the draft")
    forged = commit("docs.md", "ZZ-514\n", "Validate the draft")
    module.git(repo, "switch", "-q", "main")
    commit("other.txt", "main moved\n", "main moves")
    module.git(repo, "update-ref", "refs/validator/main", "main")
    module.git(repo, "switch", "-q", "work")
    module.git(repo, "reset", "-q", "--hard", validation)
    module.git(repo, "merge", "-q", "--no-edit", "main", env=env)
    update = module.git(repo, "rev-parse", "HEAD").stdout.strip()
    monkeypatch.setattr(module, "fetch_pull", lambda git_dir, number: None)
    chosen = {"login": "owner", "approved": approved, "review": 9,
              "grants": ["ZZ-draft-0a0a0a-1 -> ZZ-512", "adopt docs/x.md -> ZZ-513"], "recorded": []}
    attested = {"id": 2, "conclusion": "success", "external_id": approved, "app": {"slug": module.APP_SLUG},
                "output": {"summary": module.attestation_summary(chosen, "f" * 40)}}
    host = FakeApi(module, validations={
        validation: [{**attested, "id": 1, "app": {"slug": "github-actions"}}, attested],
        forged: [{**attested, "external_id": approved}]})
    found = module.validations(host, repo, 7, validation)
    assert found == [(validation, ["ZZ-draft-0a0a0a-1 → ZZ-512", "adopt docs/x.md → ZZ-513"])], found
    assert module.validations(host, repo, 7, forged) == found, "an attestation of another commit than the parent"
    assert module.validations(FakeApi(module, validations={validation: [{**attested, "app": {"slug": "x"}}]}),
                              repo, 7, validation) == [], "a check run the App did not post"
    short = validation[:12]
    none = {"head": validation, "state": "none", "lines": [], "endings": [], "text": ""}
    assert module.drafts_comment(none, found) == (
        f"{module.MARK}\nThis pull request was validated at `{short}`: `ZZ-draft-0a0a0a-1 → ZZ-512`,"
        " `adopt docs/x.md → ZZ-513`; the tests run in full.")
    later = module.validations(host, repo, 7, update)
    assert later == found, "a clean update of the branch keeps the validation on its first-parent line"
    assert module.drafts_comment({**none, "head": update}, later).endswith(
        f"; the tests run in full at `{update[:12]}`, which drafts no act.")
    twice = [(approved, []), *found]
    assert module.drafts_comment(none, twice) == (
        f"{module.MARK}\nThis pull request was validated at `{approved[:12]}`: no number granted; then at `{short}`:"
        " `ZZ-draft-0a0a0a-1 → ZZ-512`, `adopt docs/x.md → ZZ-513`; the tests run in full.")
    drafting = module.drafts_comment({"head": approved, "state": "drafts", "lines": ["ZZ-draft-0a0a0a-1 → ZZ-4"],
                                      "endings": [],
                                      "text": ""})
    edited = FakeApi(module, comments=[PLANTED, the_apps_comment(module, 5, drafting)])
    module.say_comment(edited, 7, none, found)
    assert edited.writes == [("PATCH", "repos/o/r/issues/comments/5", {"body": module.drafts_comment(none, found)})]
    module.git(repo, "switch", "-q", "-c", "again", validation)
    redrafted = commit("docs.md", "ZZ-512 ZZ-513 ZZ-draft-0a0a0a-3\n", "a draft after the validation")
    second = commit("docs.md", "ZZ-512 ZZ-513 ZZ-514\n", "Validate the draft")
    host.validations[second] = [{**attested, "external_id": redrafted, "output": {"summary": module.attestation_summary(
        {**chosen, "approved": redrafted, "grants": ["ZZ-draft-0a0a0a-3 -> ZZ-514"]}, "e" * 40)}}]
    assert module.validations(host, repo, 7, second) == [*found, (second, ["ZZ-draft-0a0a0a-3 \u2192 ZZ-514"])], \
        "each validation of the pull request, oldest first"
    answer = {"sync": {"grants": [{"draft": "ZZ-draft-0a0a0a-1", "id": "ZZ-512", "path": "docs/a.md"},
                                  {"adopt": "docs/x.md", "id": "ZZ-513", "path": "docs/x.md"}]}}
    assert module.grants(answer, "->") == chosen["grants"], "what `apply` records is what the comment reads back"


@pytest.mark.reads_repository
def test_a_validation_records_the_grants_of_the_plan_it_applied_when_the_ledger_moved(tmp_path, monkeypatch):
    """Another pull request took the planned numbers first: `apply` plans again and applies that plan, and the commit
    message and the App's `validation`, which the comment reads, name the numbers it granted, not the first plan's."""
    module = validator_module()
    approved = "b" * 40
    chosen = {"outcome": "apply", "number": 7, "ref": "work", "head": approved, "approved": approved, "login": "owner",
              "review": 9, "node": "N", "digest": "first", "grants": ["ZZ-draft-0a0a0a-1 -> ZZ-512"]}
    write_lf(tmp_path / "validation.json", json.dumps(chosen))
    for name, value in {"RUNNER_TEMP": str(tmp_path), "WORK": str(tmp_path / "work"), "APP_TOKEN": "a",
                        "GITHUB_REPOSITORY": "o/r"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    stops = []

    def tessr(arguments, cwd, extra=None):
        if arguments[:2] == ["draft", "stop"]:
            stops.append(arguments[-1])
            moved = len(stops) == 1
            return subprocess.CompletedProcess(arguments, 1 if moved else 0, "error[E-SYNC-MOVED]" if moved else "", "")
        assert arguments == ["check"], arguments
        return subprocess.CompletedProcess(arguments, 0, "", "")

    moved = {"sync": {"grants": [{"draft": "ZZ-draft-0a0a0a-1", "id": "ZZ-513", "path": "docs/a.md"}]}}
    posted, made = [], []

    class App:
        repository = "o/r"

        def __init__(self, token, repository):
            pass

        def repo(self, path):
            return f"repos/o/r/{path}"

        def get(self, path):
            return {"head": {"sha": approved}} if path.endswith("pulls/7") else {"tree": {"sha": "t" * 40}}

        def graphql(self, query, variables):
            made.append(variables["input"]["message"]["body"])
            return {"createCommitOnBranch": {"commit": {"oid": "c" * 40}}}

    monkeypatch.setattr(module, "Api", App)
    monkeypatch.setattr(module, "tessr", tessr)
    monkeypatch.setattr(module, "plan_json", lambda work, extra=None: (moved, "second"))
    monkeypatch.setattr(module, "file_changes", lambda work, commit: {"additions": [{"path": "docs/a.md"}],
                                                                      "deletions": []})
    monkeypatch.setattr(module, "git", lambda git_dir, *args, **options: subprocess.CompletedProcess(args, 0,
                                                                                                    "t" * 40 + "\n", ""))
    monkeypatch.setattr(module, "post_check", lambda api, name, head, status, conclusion, title, text, external_id="":
                        posted.append((name, head, text)))
    monkeypatch.setattr(module, "arm", lambda app, chosen, validated: 0)
    assert module.apply() == 0
    assert stops == ["first", "second"]
    assert made == [f"Validated-by: owner, review 9, on {approved}\nGranted: ZZ-draft-0a0a0a-1 -> ZZ-513\n"]
    ((name, head, text),) = posted
    assert (name, head) == ("validation", "c" * 40)
    assert module.recorded_grants({"output": {"summary": text}}) == ["ZZ-draft-0a0a0a-1 → ZZ-513"]


def authorised(module, monkeypatch, paths, base="main", approved_at="2026-12-07T12:00:00Z", events=()):
    """What `authorise` returns for pull request 7 into `base`, its head approved by its one owner at `approved_at`,
    when it changes `paths` and the host lists `events` on it."""
    head = "a" * 40

    class Host:
        def get(self, path):
            assert path == "repos/o/r/pulls/7", path
            return {"state": "open", "base": {"ref": base}, "head": {"sha": head, "ref": "work", "repo":
                    {"full_name": "o/r"}}, "node_id": "N"}

        def pages(self, path, key=None):
            if path == "repos/o/r/issues/7/events":
                return list(events)
            assert path == "repos/o/r/pulls/7/reviews", path
            return [{"state": "APPROVED", "user": {"login": "Owner"}, "commit_id": head, "id": 9,
                     "submitted_at": approved_at}]

        def repo(self, path):
            return f"repos/o/r/{path}"

    class Line:
        def __init__(self, *args):
            pass

        def parents(self, commit):
            return ["m" * 40]

    for name, value in {"GITHUB_REPOSITORY": "o/r", "DEFAULT_BRANCH": "main"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(module, "fetch_pull", lambda git_dir, number: None)
    monkeypatch.setattr(module, "Graph", Line)
    monkeypatch.setattr(module, "read_owners", lambda git_dir, commit: [(f"/{top}/", ("owner",))
                                                                    for top in ("docs", ".github", "ci")])
    monkeypatch.setattr(module, "changed_paths", lambda git_dir, commit: list(paths))
    return module.authorise(Host(), "trusted", 7)


GATE_PLANS = {
    "none": {"sync": {"digest": "d", "grants": [], "endings": []}},
    "drafts": {"sync": {"digest": "d", "grants": [{"draft": "ZZ-draft-0a0a0a-1", "id": "ZZ-513", "path": "docs/a.md"}],
                        "endings": [{"act": "retire", "key": "ZZ-4"}]}},
}


@pytest.mark.reads_repository
@pytest.mark.parametrize("state", sorted(GATE_PLANS))
@pytest.mark.parametrize("stage", ["validate", "arm"])
def test_a_change_to_the_gate_that_drafts_nothing_posts_nothing_and_one_that_drafts_is_refused_with_its_route(
        tmp_path, monkeypatch, state, stage):
    """The App never validates a pull request that changes the gate. Drafting nothing, it has nothing to validate:
    `plan` hands nothing to `apply`, so no check `validation`, failed or not, is posted, and `verdict` alone decides.
    Drafting acts, it is refused on its head, the check naming the route that works: the gate lands on its own first,
    never a desk validation, whose commit the identity check refuses on an agent's branch. A head that looks like
    a validation to arm is planned all the same: the App arms no merge of a change to the gate."""
    module = validator_module()
    assert authorised(module, monkeypatch, ["docs/a.md"])["gate"] == ""
    chosen = authorised(module, monkeypatch, ["docs/a.md", ".github/workflows/verdict.yml", "ci/validator.py"])
    assert (chosen["gate"], chosen["stage"]) == (".github/workflows/verdict.yml", "validate")
    for name, value in {"READ_TOKEN": "r", "TRUSTED": str(tmp_path), "DISPATCHED": "7", "WORK": str(tmp_path / "work"),
                        "RUNNER_TEMP": str(tmp_path), "GITHUB_OUTPUT": str(tmp_path / "output"), "APP_TOKEN": "a",
                        "GITHUB_SERVER_URL": "https://github.com"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(module, "authorise", lambda api, trusted, number: dict(chosen, stage=stage))
    monkeypatch.setattr(module, "fetch_build", lambda trusted: None)
    monkeypatch.setattr(module, "subprocess", type("Clone", (), {"run": staticmethod(lambda *args, **options: None)}))
    monkeypatch.setattr(module, "git", lambda git_dir, *args, **options: None)
    monkeypatch.setattr(module, "stop_engine", lambda work: None)
    monkeypatch.setattr(module, "tessr", lambda arguments, cwd, extra=None:
                        subprocess.CompletedProcess(arguments, 0, "", ""))
    monkeypatch.setattr(module, "plan_json", lambda work: (GATE_PLANS[state], "d"))
    posted = []
    monkeypatch.setattr(module, "post_check", lambda api, name, head, status, conclusion, title, text, external_id="":
                        posted.append((name, head, conclusion, text)))
    assert module.plan() == 0
    if state == "none":
        assert not (tmp_path / "output").exists() and not module.state_path().exists()
        assert posted == []
        return
    assert (tmp_path / "output").read_text("utf-8") == "next=app\n"
    assert module.apply() == 1
    ((name, head, conclusion, text),) = posted
    assert (name, head, conclusion) == ("validation", "a" * 40, "failure")
    assert text == ("```\n#7 changes the gate (.github/workflows/verdict.yml) and drafts 2 acts: the App never validates"
                    " a change to the files that decide what its key may do. Split it: land the gate change in a pull"
                    " request of its own, which drafts nothing, then update this branch from main so that it changes"
                    " nothing under .github/, ci/ or action.yml, and approve its new head: the App validates it.\n```")
    assert "desk" not in text and "draft stop" not in text


class ArmingHost:
    """The host as `arm` reads it: the pull request's head at each read, in turn, the last repeated, and the arms it
    refuses for their head before it takes one. `armed` lists each arm and merge it took."""

    def __init__(self, module, heads, mismatches=0, clean=False):
        self.module, self.heads, self.mismatches, self.clean = module, list(heads), mismatches, clean
        self.reads, self.armed = 0, []
        self.repository = "o/r"

    def repo(self, path):
        return f"repos/o/r/{path}"

    def get(self, path):
        assert path == "repos/o/r/pulls/7", path
        head = self.heads[min(self.reads, len(self.heads) - 1)]
        self.reads += 1
        return {"head": {"sha": head}}

    def graphql(self, query, variables):
        if query == self.module.ARMED:
            return {"node": {"autoMergeRequest": None}}
        if query == self.module.ARM and self.mismatches:
            self.mismatches -= 1
            raise self.module.GraphqlError("Failed to add PR #7: expected head oid does not match the current head oid")
        if query == self.module.ARM and self.clean:
            raise self.module.GraphqlError("Pull request is in clean status")
        self.armed.append(("arm" if query == self.module.ARM else "merge", variables["head"]))
        return {}


def arming(module, monkeypatch, host, validated):
    """`arm` of pull request 7 at `validated`, approved at `APPROVED`, its waits counted rather than slept."""
    slept = []

    class Clock:
        """Time as `arm` reads it: each sleep moves it on by the seconds slept, and nothing else does."""
        now = 0

        @staticmethod
        def monotonic():
            return Clock.now

        @staticmethod
        def sleep(seconds):
            slept.append(seconds)
            Clock.now += seconds

    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(module, "time", Clock)
    status = module.arm(host, {"number": 7, "node": "N", "approved": APPROVED}, validated)
    return status, slept


APPROVED, VALIDATED = "a" * 40, "c" * 40


@pytest.mark.reads_repository
def test_the_merge_is_armed_once_the_host_reads_the_validation_commit_as_the_head(monkeypatch):
    """tessera-private#34 (validator run 48513290288): the arm sent right after `createCommitOnBranch` was refused,
    "expected head oid does not match", since the host still read the approved commit as the head, and the merge was
    left to the owner. `arm` now reads the head back until it is the validation commit, and tries again an arm the
    host refused for its head."""
    module = validator_module()
    host = ArmingHost(module, [APPROVED, APPROVED, VALIDATED], mismatches=1)
    status, slept = arming(module, monkeypatch, host, VALIDATED)
    assert status == 0 and host.armed == [("arm", VALIDATED)]
    assert slept == [module.ARM_POLL] * 3


@pytest.mark.reads_repository
def test_a_head_mergeable_already_is_merged_at_the_commit_the_host_reads(monkeypatch):
    module = validator_module()
    host = ArmingHost(module, [VALIDATED], clean=True)
    assert arming(module, monkeypatch, host, VALIDATED) == (0, [])
    assert host.armed == [("merge", VALIDATED)]


@pytest.mark.reads_repository
def test_no_merge_is_armed_on_a_head_pushed_after_the_validation_or_one_the_host_never_shows(monkeypatch):
    """A head that is neither the commit armed nor the approved one came after the validation, so no approval covers
    it; a host that never shows the commit within `ARM_WAIT` leaves the arm to a run of the validator again."""
    module = validator_module()
    pushed = ArmingHost(module, [APPROVED, "d" * 40])
    assert arming(module, monkeypatch, pushed, VALIDATED) == (1, [module.ARM_POLL])
    assert pushed.armed == []
    behind = ArmingHost(module, [APPROVED])
    status, slept = arming(module, monkeypatch, behind, VALIDATED)
    assert status == 1 and behind.armed == [] and len(slept) == module.ARM_WAIT // module.ARM_POLL


class RulesOfMain:
    """The host's rules of `main`, requiring `contexts`."""

    def __init__(self, contexts, status=200):
        self.contexts, self.status = contexts, status

    def repo(self, path):
        return f"repos/o/r/{path}"

    def call(self, method, path, body=None):
        assert (method, path) == ("GET", "repos/o/r/rules/branches/main?per_page=100"), (method, path)
        return self.status, [{"type": "required_status_checks", "parameters": {"required_status_checks": [
            {"context": context, "integration_id": 1} for context in self.contexts]}}]


@pytest.mark.reads_repository
def test_a_head_that_drafts_nothing_may_be_armed_only_when_verdict_and_every_required_job_are_known(monkeypatch):
    """Approving a head that drafts nothing means merging it once green: the App arms it only when the rules of the
    Default branch require `verdict`, which judges the approval, and every other required check is a job a pull
    request runs; a rule it cannot read arms nothing."""
    module = validator_module()
    monkeypatch.setenv("DEFAULT_BRANCH", "main")
    monkeypatch.setattr(module, "required_jobs", lambda api, git_dir, branch, commit: [])
    assert module.unarmable(RulesOfMain(["verdict", "linux"]), "trusted") == ""
    assert "do not require verdict" in module.unarmable(RulesOfMain(["linux"]), "trusted")
    assert "cannot be read (HTTP 404)" in module.unarmable(RulesOfMain(["verdict"], status=404), "trusted")

    def missing(api, git_dir, branch, commit):
        raise module.Refusal("the required check windows is a job of tests-windows.yml, which no pull request runs")
    monkeypatch.setattr(module, "required_jobs", missing)
    assert "no pull request runs" in module.unarmable(RulesOfMain(["verdict", "windows"]), "trusted")


@pytest.mark.reads_repository
@pytest.mark.parametrize("unarmed", ["", "the rules of main do not require verdict"])
def test_an_approved_head_that_drafts_nothing_is_armed_at_the_approved_commit(tmp_path, monkeypatch, unarmed):
    """The Founder's decision of 2026-12-10: approving a pull request that mints nothing means merging it once green.
    `plan` reads that the head drafts nothing and whether it may be armed, and `apply`, which validates nothing,
    arms the merge at the approved commit, or says why not; it posts no check `validation` either way."""
    module = validator_module()
    chosen = authorised(module, monkeypatch, ["docs/a.md"])
    for name, value in {"READ_TOKEN": "r", "TRUSTED": str(tmp_path), "DISPATCHED": "7", "WORK": str(tmp_path / "work"),
                        "RUNNER_TEMP": str(tmp_path), "GITHUB_OUTPUT": str(tmp_path / "output"), "APP_TOKEN": "a",
                        "GITHUB_SERVER_URL": "https://github.com"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(module, "authorise", lambda api, trusted, number: chosen)
    monkeypatch.setattr(module, "fetch_build", lambda trusted: None)
    monkeypatch.setattr(module, "subprocess", type("Clone", (), {"run": staticmethod(lambda *args, **options: None)}))
    monkeypatch.setattr(module, "git", lambda git_dir, *args, **options: None)
    monkeypatch.setattr(module, "stop_engine", lambda work: None)
    monkeypatch.setattr(module, "tessr", lambda arguments, cwd, extra=None:
                        subprocess.CompletedProcess(arguments, 0, "", ""))
    monkeypatch.setattr(module, "plan_json", lambda work: (GATE_PLANS["none"], "d"))
    monkeypatch.setattr(module, "unarmable", lambda api, trusted: unarmed)
    monkeypatch.setattr(module, "file_changes", lambda work, approved: {"additions": [], "deletions": []})
    posted, armed = [], []
    monkeypatch.setattr(module, "post_check", lambda *args, **options: posted.append(args))
    monkeypatch.setattr(module, "arm", lambda app, chosen, validated: armed.append(validated) or 0)
    assert module.plan() == 0
    assert module.apply() == 0
    assert armed == ([] if unarmed else [chosen["approved"]]) and posted == []


BASE_CHANGED = "2026-12-07T11:36:31Z"


def a_retargeted_host(module, tmp_path, monkeypatch, reviews, runs_at):
    """A pull request #5 into `main` whose base changed at `BASE_CHANGED`, its required jobs green in runs created at
    `runs_at`, and the host's answers about it."""
    repo = str(tmp_path)
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    run_bounded(["git", "init", "-q", "-b", "main", repo], check=True)
    write_lf(tmp_path / "base.txt", "base\n")
    module.git(repo, "add", "base.txt")
    module.git(repo, "commit", "-q", "-m", "base", env=env)
    module.git(repo, "switch", "-q", "-c", "work")
    write_lf(tmp_path / "docs.md", "owned\n")
    module.git(repo, "add", "docs.md")
    module.git(repo, "commit", "-q", "-m", "an owned change", env=env)
    head = module.git(repo, "rev-parse", "HEAD").stdout.strip()
    module.git(repo, "update-ref", "refs/validator/main", "main")
    monkeypatch.setattr(module, "fetch_pull", lambda git_dir, number: None)
    monkeypatch.setattr(module, "read_owners", lambda git_dir, commit: [("/docs.md", ("owner",))])
    monkeypatch.setattr(module, "required_jobs", lambda api, git_dir, branch, commit: REQUIRED_NOW)
    monkeypatch.setenv("DEFAULT_BRANCH", "main")
    pull = {"number": 5, "head": {"sha": head, "ref": "work", "repo": {"full_name": "o/r", "owner": {"login": "o"}}},
            "base": {"ref": "main", "repo": {"full_name": "o/r"}}}
    paths = {1: ".github/workflows/tessera.yml", 2: ".github/workflows/tests.yml", 3: ".github/workflows/identity.yml"}
    names = {1: ["tessera"], 2: ["linux", "windows"], 3: ["identity"]}

    class Host:
        def repo(self, path):
            return f"repos/o/r/{path}"

        def get(self, path):
            if path == "repos/o/r/pulls/5":
                return pull
            assert path.startswith("repos/o/r/check-suites/"), path
            return {"app": {"id": 15368}}

        def pages(self, path, key=None):
            if path.startswith("repos/o/r/pulls?"):
                return [pull]
            if path == "repos/o/r/issues/5/events":
                return [{"event": "review_requested", "created_at": "2026-12-07T10:44:40Z"},
                        {"event": "base_ref_changed", "created_at": BASE_CHANGED}]
            if "/reviews" in path:
                return [dict(review, commit_id=head) for review in reviews]
            if path.startswith("repos/o/r/actions/runs?"):
                # The host names the present base in every run, whatever base it ran against.
                return [{"id": number, "event": "pull_request", "head_sha": head, "status": "completed",
                         "check_suite_id": number, "created_at": runs_at, "path": path_of,
                         "pull_requests": [{"number": 5, "base": {"ref": "main"}}]} for number, path_of in paths.items()]
            assert "/jobs?" in path, path
            return [{"name": name, "status": "completed", "conclusion": "success"}
                    for name in names[int(path.split("/runs/")[1].split("/")[0])]]

    return Host(), repo, pull


@pytest.mark.reads_repository
def test_a_stacked_pull_request_waits_for_its_base_and_drafts_and_validates_nothing(tmp_path, monkeypatch):
    """While its base is another branch, `verdict` is in progress, never a failure that asks for a fix and never a
    success the ruleset would read as passing once the base changes; `drafts` reads no plan of it, and an approval of
    it is no validation, said in plain words."""
    module = validator_module()
    monkeypatch.setenv("DEFAULT_BRANCH", "main")

    class Silent:
        def repo(self, path):
            return f"repos/o/r/{path}"

        def get(self, path):
            raise AssertionError(path)

        pages = get

    pull = {"number": 63, "head": {"sha": "d" * 40, "ref": "fix/draft-shapes", "repo": {"full_name": "o/r"}},
            "base": {"ref": "fix/drafted-entry-registry", "repo": {"full_name": "o/r"}}}
    status, conclusion, title, lines = module.judge(Silent(), str(tmp_path), pull, 3)
    assert (status, conclusion) == ("in_progress", None)
    assert title == "waiting for its base, fix/drafted-entry-registry, to land on main"
    assert lines == ["stacked: judged once its base is main; when the base's pull request lands, change this one's base"
                     " to main, and update its branch if main moved",
                     "review: an approval given now validates nothing; approve the head once the base is main"]
    with pytest.raises(module.Refusal) as refused:
        authorised(module, monkeypatch, ["docs/a.md"], base="fix/drafted-entry-registry")
    assert refused.value.state == "nothing"
    assert str(refused.value) == ("#7 is stacked on fix/drafted-entry-registry: approving it validates nothing until"
                                  " its base is main; approve its head then")

    class Stacked(Silent):
        def get(self, path):
            assert path == "repos/o/r/pulls/63", path
            return dict(pull, state="open")

    for name, value in {"READ_TOKEN": "r", "GITHUB_REPOSITORY": "o/r", "TRUSTED": str(tmp_path),
                        "GITHUB_OUTPUT": str(tmp_path / "output")}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(module, "Api", lambda token, repository: Stacked())
    monkeypatch.setattr(module, "pulls_of_event", lambda api: [63])
    assert module.drafts() == 0
    assert (tmp_path / "output").read_text("utf-8") == "plans={}\n"


@pytest.mark.reads_repository
def test_after_its_base_changes_nothing_made_for_the_old_base_counts(tmp_path, monkeypatch):
    """The host names a run's present base, not the one it ran against, so a run created before the base last
    changed is not read: the required jobs wait for a run on the new base. An approval submitted before then
    covers nothing and validates nothing; one submitted after does both."""
    module = validator_module()
    before, after = "2026-12-07T10:50:00Z", "2026-12-07T11:40:00Z"
    owner = {"id": 9, "user": {"login": "owner"}, "state": "APPROVED"}
    host, repo, pull = a_retargeted_host(module, tmp_path, monkeypatch, [dict(owner, submitted_at=before)], before)
    status, conclusion, title, lines = module.judge(host, repo, pull, 0)
    assert (status, conclusion, title) == ("in_progress", None, "waiting for the required jobs")
    assert ("waiting: tessera: no run of .github/workflows/tessera.yml for this head since its base became main at"
            f" {BASE_CHANGED}: push a commit, or close and reopen the pull request") in lines
    assert f"review: owner approved before the base became main at {BASE_CHANGED}, which covers nothing: approve" \
           f" {pull['head']['sha'][:12]} again" in lines
    host, repo, pull = a_retargeted_host(module, tmp_path / "later", monkeypatch, [dict(owner, submitted_at=before)],
                                         after)
    assert module.judge(host, repo, pull, 0)[:3] == ("in_progress", None, "waiting for the owner's review")
    host, repo, pull = a_retargeted_host(module, tmp_path / "again", monkeypatch, [dict(owner, submitted_at=after)],
                                         after)
    assert module.judge(host, repo, pull, 0)[:3] == ("completed", "success", "judged, and covered by the owner's approval")
    base_changed = [{"event": "base_ref_changed", "created_at": BASE_CHANGED}]
    with pytest.raises(module.Refusal) as refused:
        authorised(module, monkeypatch, ["docs/a.md"], approved_at=before, events=base_changed)
    assert refused.value.state == "nothing" and "no owner's standing approval" in str(refused.value)
    assert authorised(module, monkeypatch, ["docs/a.md"], approved_at=after, events=base_changed)["approved"] == "a" * 40


@pytest.mark.reads_repository
def test_when_no_run_came_since_its_base_changed_the_app_reopens_the_pull_request_once(tmp_path, monkeypatch):
    """No workflow that defines a required job starts on `edited`, so a base change alone brings no run on the new
    base (#95, 2026-12-08): `verdict` closes and reopens the pull request as the App, which starts them. It never
    does it twice, never when a run came since, never on a head whose message skips CI, and a reopening that fails
    fails the verdict with its route. A pull request whose auto-merge is on is left open, since closing it turns that
    off, and waits for a push."""
    module = validator_module()
    before, after = "2026-12-07T10:50:00Z", "2026-12-07T11:40:00Z"
    owner = {"id": 9, "user": {"login": "owner"}, "state": "APPROVED", "submitted_at": after}

    def judged(name, runs_at, events=(), answer=None, auto_merge=None):
        host, repo, pull = a_retargeted_host(module, tmp_path / name, monkeypatch, [owner], runs_at)
        pull["auto_merge"] = auto_merge
        pages = host.pages

        def with_events(path, key=None):
            found = pages(path, key)
            return found + list(events) if path == "repos/o/r/issues/5/events" else found

        host.pages = with_events
        calls = []

        def reopen():
            calls.append(pull["number"])
            return answer

        return module.judge(host, repo, pull, 0, None, reopen), calls

    (status, conclusion, title, lines), calls = judged("first", before)
    assert calls == [5]
    assert (status, conclusion, title) == ("in_progress", None, "waiting for the required jobs")
    assert lines[0] == (f"rerun: no run since the base became main at {BASE_CHANGED}; the App closed and reopened the"
                        " pull request, which starts every required job on main")
    assert ("waiting: tessera: no run of .github/workflows/tessera.yml for this head since its base became main at"
            f" {BASE_CHANGED}: the App closed and reopened the pull request, so they run on main") in lines

    reopened = [{"event": "closed", "created_at": "2026-12-07T11:37:00Z"},
                {"event": "reopened", "created_at": "2026-12-07T11:37:01Z"}]
    (status, conclusion, title, lines), calls = judged("again", before, reopened)
    assert calls == [] and (status, title) == ("in_progress", "waiting for the required jobs")
    assert not any(line.startswith("rerun:") for line in lines)
    assert ("waiting: linux: no run of .github/workflows/tests.yml for this head since its base became main at"
            f" {BASE_CHANGED}: the pull request was reopened at 2026-12-07T11:37:01Z, and its runs on main are to"
            " come") in lines

    earlier = [{"event": "reopened", "created_at": "2026-12-07T09:00:00Z"}]
    assert judged("earlier", before, earlier)[1] == [5]
    verdict, calls = judged("ran", after)
    assert calls == [] and verdict[:3] == ("completed", "success", "judged, and covered by the owner's approval")
    with monkeypatch.context() as skipping:
        skipping.setattr(module, "skips_ci", lambda message: True)
        (status, conclusion, title, lines), calls = judged("skipped", before)
    assert calls == [] and (status, conclusion) == ("completed", "failure")

    (status, conclusion, title, lines), calls = judged("automatic", before, auto_merge={"merge_method": "merge"})
    assert calls == [] and (status, title) == ("in_progress", "waiting for the required jobs")
    assert ("waiting: identity: no run of .github/workflows/identity.yml for this head since its base became main at"
            f" {BASE_CHANGED}: push a commit: closing the pull request would turn its auto-merge off") in lines

    (status, conclusion, title, lines), calls = judged("refused", before, answer="setting it open: HTTP 403: {}")
    assert calls == [5] and (status, conclusion) == ("completed", "failure")
    assert ("failed: closing and reopening the pull request as the App, so the required jobs run on main, failed:"
            " setting it open: HTTP 403: {}: reopen it if it is closed, or push a commit") in lines


@pytest.mark.reads_repository
def test_verdict_reopens_a_pull_request_by_closing_then_opening_it_as_the_app_and_names_the_step_that_failed(
        monkeypatch):
    """The App's reopening is two writes of the pull request's state, closed then open, and the first refused one
    stops it and is named."""
    module = validator_module()
    answers = {}

    class Poster(FakeApi):
        def call(self, method, path, body=None):
            self.writes.append((method, path, body))
            return answers.get(body["state"], 200), {"message": "no"} if body["state"] in answers else {}

    poster = Poster(module)
    captured = {}

    def judge(api, git_dir, pull, drafts, dismiss, reopen):
        captured["reopen"] = reopen
        raise module.Refusal("stop")

    for name, value in {"READ_TOKEN": "r", "APP_TOKEN": "a", "GITHUB_REPOSITORY": "o/r", "TRUSTED": "."}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(module, "Api", lambda token, repository: poster)
    monkeypatch.setattr(module, "pulls_of_event", lambda api: [5])
    monkeypatch.setattr(module, "judge", judge)
    monkeypatch.setattr(module, "drafts_check", lambda api, head: None)
    monkeypatch.setattr(module, "post_check", lambda *args, **kwargs: None)
    monkeypatch.setattr(module, "summary", lambda text: None)
    poster.get = lambda path: {"number": 5, "state": "open", "head": {"sha": "h" * 40}}
    assert module.verdict() == 0
    assert captured["reopen"]() is None
    assert poster.writes == [("PATCH", "repos/o/r/pulls/5", {"state": "closed"}),
                             ("PATCH", "repos/o/r/pulls/5", {"state": "open"})]
    poster.writes.clear()
    answers["closed"] = 403
    assert captured["reopen"]() == "setting it closed: HTTP 403: {'message': 'no'}"
    assert poster.writes == [("PATCH", "repos/o/r/pulls/5", {"state": "closed"})]


@pytest.mark.reads_repository
def test_verdict_refreshes_the_comment_on_a_validated_head_read_already_and_leaves_a_code_only_one_alone(
        tmp_path, monkeypatch):
    """`verdict` runs after each workflow of a head, and the App attests its validation commit after the push that
    starts them: a run on a head whose `drafts` was read already still writes what the validation granted. A head
    that drafts nothing and was never validated, a code-only pull request, gets no comment."""
    module = validator_module()
    head = "a" * 40
    event = tmp_path / "event.json"
    write_lf(event, json.dumps({"workflow_run": {"pull_requests": [{"number": 7}]}}))
    for name, value in {"GITHUB_REPOSITORY": "o/r", "READ_TOKEN": "r", "APP_TOKEN": "a", "TRUSTED": str(tmp_path),
                        "GITHUB_EVENT_PATH": str(event), "PLANS": "{}"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    pull = {"number": 7, "state": "open", "head": {"sha": head}}
    written: list = []

    class Host(FakeApi):
        def __init__(self, token, repository):
            super().__init__(module, check_runs=[a_drafts_check(3, "success")])

        def get(self, path):
            assert path == "repos/o/r/pulls/7", path
            return pull

        def call(self, method, path, body=None):
            written.append((method, path, body))
            return (201 if method == "POST" else 200), {}

    monkeypatch.setattr(module, "Api", Host)
    monkeypatch.setattr(module, "judge", lambda api, git_dir, pull, drafts, dismiss, reopen: ("completed", "success", "ok", []))
    monkeypatch.setattr(module, "run_url", lambda: "https://github.com/o/r/actions/runs/1")
    granted = [(head, ["ZZ-draft-0a0a0a-1 → ZZ-512"])]
    monkeypatch.setattr(module, "validations", lambda api, git_dir, number, commit: granted if commit == head else [])
    assert module.verdict() == 0
    none = {"head": head, "state": "none", "lines": [], "endings": [], "text": ""}
    assert [write[:2] for write in written] == [("POST", "repos/o/r/check-runs"), ("POST", "repos/o/r/issues/7/comments")]
    assert written[1][2] == {"body": module.drafts_comment(none, granted)}
    assert written[1][2]["body"].endswith("validated at `aaaaaaaaaaaa`: `ZZ-draft-0a0a0a-1 → ZZ-512`; the tests"
                                          " run in full.")
    written.clear()
    granted = []
    assert module.verdict() == 0
    assert [write[:2] for write in written] == [("POST", "repos/o/r/check-runs")], "a code-only head: no comment"
    code_only = FakeApi(module, comments=[PLANTED])
    module.say_comment(code_only, 7, none)
    assert code_only.writes == [], "no comment is started for a head that drafts nothing and was never validated"
    for quiet in (none, {**none, "state": "refused", "text": "tessr system fetch: HTTP 502"}):
        once = FakeApi(module, comments=[PLANTED, the_apps_comment(module, 5, module.MARK + "\nearlier")])
        module.say_comment(once, 7, quiet)
        assert once.writes == [("PATCH", "repos/o/r/issues/comments/5", {"body": module.drafts_comment(quiet)})]
    assert module.drafts_comment(none) == (module.MARK + "\nThis pull request drafts no act at `aaaaaaaaaaaa`: the"
                                           " tests run in full.")


@pytest.mark.reads_repository
def test_verdict_holds_back_a_drafting_head_and_reads_a_skipped_linux_as_failed_on_any_other(tmp_path, monkeypatch):
    """The short cut cannot pass for a head that drafts nothing: there `linux` skipped is a failure. On a head that
    drafts acts, `verdict` is in progress at best, whatever `tessera` and `linux` say."""
    module = validator_module()
    repo = str(tmp_path)
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    run_bounded(["git", "init", "-q", "-b", "main", repo], check=True)
    write_lf(tmp_path / "base.txt", "base\n")
    module.git(repo, "add", "base.txt")
    module.git(repo, "commit", "-q", "-m", "base", env=env)
    module.git(repo, "switch", "-q", "-c", "work")
    write_lf(tmp_path / "docs.md", "ZZ-draft-0a0a0a-1\n")
    module.git(repo, "add", "docs.md")
    module.git(repo, "commit", "-q", "-m", "a draft", env=env)
    head = module.git(repo, "rev-parse", "HEAD").stdout.strip()
    module.git(repo, "update-ref", "refs/validator/main", "main")
    monkeypatch.setattr(module, "fetch_pull", lambda git_dir, number: None)
    monkeypatch.setattr(module, "read_owners", lambda git_dir, commit: [("/docs.md", ("owner",))])
    monkeypatch.setattr(module, "required_jobs", lambda api, git_dir, branch, commit: REQUIRED_NOW)
    monkeypatch.setenv("DEFAULT_BRANCH", "main")
    pull = {"number": 5, "head": {"sha": head, "ref": "work", "repo": {"full_name": "o/r", "owner": {"login": "o"}}},
            "base": {"ref": "main", "repo": {"full_name": "o/r"}}}
    jobs = {1: [{"name": "tessera", "status": "completed", "conclusion": "failure"}],
            2: [{"name": "linux", "status": "completed", "conclusion": "skipped"}, {"name": "drafting", "status": "completed", "conclusion": "success"}],
            3: [{"name": "identity", "status": "completed", "conclusion": "success"}]}

    class Host:
        def __init__(self, reviews, identity="success"):
            self.reviews = reviews
            jobs[3] = [{"name": "identity", "status": "completed", "conclusion": identity}]

        def repo(self, path):
            return f"repos/o/r/{path}"

        def get(self, path):
            assert path.startswith("repos/o/r/check-suites/"), path
            return {"app": {"id": 15368}}

        def pages(self, path, key=None):
            if path.startswith("repos/o/r/pulls?"):
                return [pull]
            if "/reviews" in path:
                return self.reviews
            if path.endswith("/events"):
                return []
            if path.startswith("repos/o/r/actions/runs?"):
                return [{"id": number, "event": "pull_request", "head_sha": head, "status": "completed",
                         "check_suite_id": number,
                         "path": workflow_path, "pull_requests": [{"number": 5, "base": {"ref": "main"}}]}
                        for number, workflow_path in ((1, ".github/workflows/tessera.yml"),
                                                      (2, ".github/workflows/tests.yml"),
                                                      (3, ".github/workflows/identity.yml"))]
            assert "/jobs?" in path, path
            return jobs[int(path.split("/runs/")[1].split("/")[0])]

    approved = [{"id": 9, "user": {"login": "owner"}, "state": "APPROVED", "commit_id": head}]
    assert module.judge(Host([]), repo, pull, 1)[:3] == ("in_progress", None, "waiting for the owner's approval: 1 draft")
    assert module.judge(Host(approved), repo, pull, 2)[:3] == ("in_progress", None,
                                                              "approved, waiting for the validation: 2 drafts")
    assert module.judge(Host(approved, identity="failure"), repo, pull, 1)[:2] == ("completed", "failure")
    status, conclusion, _, lines = module.judge(Host(approved), repo, pull, 0)
    assert (status, conclusion) == ("completed", "failure"), lines
    assert "failed: linux: run 2 concluded skipped" in lines and "failed: tessera: run 1 concluded failure" in lines
    jobs[1] = [{"name": "tessera", "status": "completed", "conclusion": "success"}]
    jobs[2] = [{"name": "linux", "status": "completed", "conclusion": "success"}]
    assert module.judge(Host(approved), repo, pull, 0)[:3] == ("completed", "success",
                                                              "judged, and covered by the owner's approval")


@pytest.mark.reads_repository
def test_the_tests_run_every_test_unless_the_app_says_the_head_drafts_acts(tmp_path, monkeypatch):
    module = validator_module()
    out = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("READ_TOKEN", "t")
    monkeypatch.setenv("HEAD_SHA", "h" * 40)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)

    def answer(event, checks):
        write_lf(out, "")
        monkeypatch.setenv("GITHUB_EVENT_NAME", event)
        monkeypatch.setattr(module, "drafts_check", lambda api, head: checks.pop(0) if checks else None)
        assert module.drafting() == 0
        return out.read_text("utf-8")

    monkeypatch.setattr(module, "DRAFTS_WAIT", 60)
    assert answer("push", [a_drafts_check(1, "neutral", "1")]) == "drafting=false\n", "a push tests every head"
    assert answer("pull_request", [None, None, a_drafts_check(1, "neutral", "3")]) == "drafting=true\n"
    assert answer("pull_request", [a_drafts_check(1, "success")]) == "drafting=false\n"
    assert answer("pull_request", [a_drafts_check(1, "failure")]) == "drafting=false\n"
    monkeypatch.setattr(module, "DRAFTS_WAIT", 0)
    assert answer("pull_request", []) == "drafting=false\n", "no answer runs every test"

    def broken(api, head):
        raise RuntimeError("GET: HTTP 502")

    write_lf(out, "")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setattr(module, "drafts_check", broken)
    assert module.drafting() == 0 and out.read_text("utf-8") == "drafting=false\n"


@pytest.mark.reads_repository
def test_verdict_dismisses_an_approval_a_later_push_left_behind_and_never_on_a_validation_or_a_clean_update(
        tmp_path, monkeypatch):
    module = validator_module()
    repo = str(tmp_path)
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    run_bounded(["git", "init", "-q", "-b", "main", repo], check=True)

    def commit(path, text, message):
        write_lf(tmp_path / path, text)
        module.git(repo, "add", path)
        module.git(repo, "commit", "-q", "-m", message, env=env)
        return module.git(repo, "rev-parse", "HEAD").stdout.strip()

    commit("base.txt", "base\n", "base")
    module.git(repo, "switch", "-q", "-c", "work")
    approved = commit("docs.md", "approved\n", "the approved head")
    validation = commit("docs.md", "granted\n", "Validate the draft")
    module.git(repo, "switch", "-q", "main")
    commit("other.txt", "main moved\n", "main moves")
    module.git(repo, "switch", "-q", "work")
    module.git(repo, "merge", "-q", "--no-edit", "main", env=env)
    update = module.git(repo, "rev-parse", "HEAD").stdout.strip()
    later = commit("docs.md", "an agent's later change\n", "after the approval")
    module.git(repo, "update-ref", "refs/validator/main", "main")
    monkeypatch.setattr(module, "fetch_pull", lambda git_dir, number: None)
    monkeypatch.setattr(module, "read_owners", lambda git_dir, commit: [("/docs.md", ("owner",))])
    monkeypatch.setattr(module, "attested_parent", lambda api, commit: approved if commit == validation else None)
    monkeypatch.setattr(module, "required_jobs", lambda api, git_dir, branch, commit: REQUIRED_NOW)
    monkeypatch.setenv("DEFAULT_BRANCH", "main")

    class Host:
        def __init__(self, head, moved_to=None):
            self.pull = {"number": 5, "head": {"sha": head, "ref": "work", "repo": {"full_name": "o/r",
                                                                                     "owner": {"login": "o"}}},
                         "base": {"ref": "main", "repo": {"full_name": "o/r"}}}
            self.now = moved_to or head

        def repo(self, path):
            return f"repos/o/r/{path}"

        def get(self, path):
            assert path == "repos/o/r/pulls/5", path
            return {**self.pull, "head": {**self.pull["head"], "sha": self.now}}

        def pages(self, path, key=None):
            if path.startswith("repos/o/r/pulls?"):
                return [self.pull]
            if "/reviews" in path:
                return [{"id": 9, "user": {"login": "owner"}, "state": "APPROVED", "commit_id": approved}]
            return []

    def judged(head, moved_to=None):
        dismissed = []
        host = Host(head, moved_to)
        result = module.judge(host, repo, host.pull, 0, lambda review, message: dismissed.append((review, message)))
        return dismissed, result

    for covered_head in (approved, validation, update):
        assert judged(covered_head)[0] == [], covered_head
    dismissed, (status, conclusion, title, lines) = judged(later)
    assert dismissed == [(9, f"dismissed: {later[:7]} came after this approval")], dismissed
    assert status == "in_progress" and title == "waiting for the required jobs", (status, title, lines)
    assert f"review: dismissed owner's approval, which {later[:12]} came after" in lines, lines
    assert judged(later, moved_to="f" * 40)[0] == [], "a head that moved since is judged by its own run"
    monkeypatch.setattr(module, "attested_parent", lambda api, commit: None)
    assert judged(validation)[0] == [], "a validation not attested yet dismisses nothing"
    module.git(repo, "switch", "-q", "-c", "forged", approved)
    forged = commit("docs.md", "not the validation\n", "Validate the draft")
    assert module.attesting(forged, {"owner": (approved, 9)}, module.Graph(repo, "main", {}.get))
    assert judged(forged)[0] == [], "it waits for the next run, which a push on top of it starts"
    assert not module.attesting(later, {"owner": (approved, 9)}, module.Graph(repo, "main", {}.get))


class Rules:
    """The host's answer to `GET rules/branches/main`."""

    def __init__(self, status, answer):
        self.status, self.answer, self.asked = status, answer, []

    def repo(self, path):
        return f"repos/o/r/{path}"

    def call(self, method, path, body=None):
        self.asked.append((method, path))
        return self.status, self.answer


def required_rule(*contexts):
    checks = [{"context": context, "integration_id": 6076469 if context == "verdict" else 15368} for context in contexts]
    return [{"type": "deletion"}, {"type": "required_status_checks",
                                   "parameters": {"required_status_checks": checks, "strict_required_status_checks_policy": True}}]


@pytest.mark.reads_repository
def test_verdict_judges_the_checks_the_rules_require_now_and_fails_closed_when_it_cannot_read_them():
    """The rules are read at each run, each check as the job of the one workflow file of the Default branch that
    defines it. A rule that requires `windows`, whose workflow no pull request runs since 2026-12-08, is refused with
    the rule to change, never waited for: a pull request would otherwise wait for a job that never comes."""
    module = validator_module()
    without = Rules(200, required_rule("tessera", "linux", "identity", "verdict"))
    assert module.required_checks(without, "main") == [("identity", 15368), ("linux", 15368), ("tessera", 15368)]
    assert without.asked == [("GET", "repos/o/r/rules/branches/main?per_page=100")]
    tree = str(REPO)
    assert module.required_jobs(without, tree, "main", "HEAD") == [
        (".github/workflows/identity.yml", "identity", 15368), (".github/workflows/tests.yml", "linux", 15368),
        (".github/workflows/tessera.yml", "tessera", 15368)]
    for leg, path in (("windows", "tests-windows.yml"), ("macos", "tests-macos.yml")):
        with_leg = Rules(200, required_rule("tessera", "linux", "identity", leg, "verdict"))
        with pytest.raises(module.Refusal, match=f"the required check {leg} is a job of .github/workflows/{path}, which no"
                                                 f" pull request runs: remove {leg} from the required checks of main"):
            module.required_jobs(with_leg, tree, "main", "HEAD")
    for unreadable in (Rules(404, {"message": "Not Found"}), Rules(500, None), Rules(200, {"rules": []}),
                       Rules(200, [{"type": "deletion"}]), Rules(200, [{"type": "required_status_checks"}])):
        with pytest.raises(module.Refusal):
            module.required_checks(unreadable, "main")
    for ambiguous in ("bell", "no-such-job"):
        with pytest.raises(module.Refusal, match=f"the required check {ambiguous} is a job of"):
            module.required_jobs(Rules(200, required_rule(ambiguous, "verdict")), tree, "main", "HEAD")
    import yaml
    for path in sorted((REPO / ".github/workflows").glob("*.yml")):
        loaded = yaml.safe_load(path.read_text("utf-8"))
        on = loaded.get(True, loaded.get("on"))
        assert module.triggers(path.read_text("utf-8")) == ({on} if isinstance(on, str) else set(on)), path.name
    assert module.triggers("on: push\njobs: {}\n") == {"push"}
    assert module.triggers("on: [push, pull_request]  # both\njobs: {}\n") == {"push", "pull_request"}
    assert module.triggers("on:\n  # a note\n  pull_request:\n    types: [opened]\n  push:\njobs:\n  pull_request:\n") == {
        "pull_request", "push"}
    assert module.job_names("on: push\njobs:\n  a:\n    runs-on: x\n  b:\n    name: B\n    steps: []\n"
                            "  c:\n    name: part ${{ matrix.part }}\n") == ["a", "B"]


# -- the validation against the Default branch it lands on --------------------------------------------------------------

RACED_REGISTRIES = """
[project]
name = "raced"

[registries.tasks]
prefix = "ITEM"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
"""
RACED_TASK = "## ITEM-2 — Second\n\nDo the second thing.\n\n"
RACED_TASKS = "# Tasks\n\n## ITEM-1 — First\n\nDo it.\n\n" + RACED_TASK + "## ITEM-3 — Third\n\nAnd this.\n"
DECISIONS = "refs/tessera/alloc/decisions"


def drafting_pull_request(world) -> tuple[Path, Path, Path]:
    """CodeRoasted/tessera-private#39's shape: a remote whose `main` drafts every act (`policy.draft = "all"`) and
    holds the temporary registry `tasks`, ITEM-1 to ITEM-3, and `decisions`, DEC-1; the branch `work`, pushed, cut
    from it and minting one decision, drafted; and clone `main`, on `main`, from which the Default branch moves."""
    from tessr.config.config import SCHEMA_VERSION
    from support.restore import land

    remote = world.seeded_remote(f"schema = {SCHEMA_VERSION}\n" + RACED_REGISTRIES,
                                 {"docs/tasks.md": RACED_TASKS, "docs/decisions/DEC-1.md": "# DEC-1 — One\n\nBody.\n"})
    author = world.clone(remote, "author")
    assert world.tessr(author, "setup", "converge").code == 0
    configuration = author / ".tessera/registries.toml"
    write_lf(configuration, configuration.read_text("utf-8") + '\n[policy]\ndraft = "all"\n')
    land(world, author, "Draft every act")
    world.git(author, "switch", "-q", "-c", "work")
    minted = world.tessr(author, "mint", "decisions", "Two")
    assert minted.code == 0 and "DEC-draft-" in minted.out, minted.out + minted.err
    world.commit_all(author, "A decision, drafted")
    world.git(author, "push", "-q", "origin", "work")
    main = world.clone(remote, "main")
    return remote, author, main


def close_the_task(world, main: Path) -> None:
    """The Default branch removes ITEM-2's row, the task done, as tessera-private#36 removed a task's row."""
    from support.restore import land

    world.git(main, "pull", "-q", "origin", "main")
    write_lf(main / "docs/tasks.md", RACED_TASKS.replace(RACED_TASK, ""))
    land(world, main, "ITEM-2 is done")


class ValidatingApp:
    """The host as `apply` reads and writes it with the App's token: the pull request at `head`, the commit the
    validation makes, and the App's `validation` check runs, recorded."""

    repository = "o/r"
    head = ""
    commits: list[dict] = []
    checks: list[tuple[str, str, str]] = []

    def __init__(self, token, repository):
        pass

    def repo(self, path):
        return f"repos/o/r/{path}"

    def get(self, path):
        if path.endswith("pulls/7"):
            return {"head": {"sha": ValidatingApp.head}}
        return {"tree": {"sha": ValidatingApp.commits[-1]["tree"]}}

    def graphql(self, query, variables):
        made = variables["input"]
        ValidatingApp.commits.append({"body": made["message"]["body"], "tree": ValidatingApp.tree,
                                      "changes": made["fileChanges"]})
        return {"createCommitOnBranch": {"commit": {"oid": "c" * 40}}}


def validator_on(world, monkeypatch, tmp_path, remote: Path, name: str) -> tuple[object, Path]:
    """`ci/validator.py` as the workflow runs it, its `tessr` this repository's build, and the clone `plan` makes of
    the branch `work` at its head, with the refs `tessr system fetch` brings: the module and the clone."""
    world.sandbox_this_process(monkeypatch)
    module = validator_module()
    for variable, value in {"RUNNER_TEMP": str(tmp_path), "WORK": str(world.root / name), "APP_TOKEN": "a",
                            "GITHUB_REPOSITORY": "o/r", "TESSR_BUILD": str(REPO)}.items():
        monkeypatch.setenv(variable, value)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    work = world.clone(remote, name)
    world.git(work, "switch", "-q", "work")
    fetched = module.tessr(["system", "fetch"], str(work))
    assert fetched.returncode == 0, fetched.stdout + fetched.stderr
    ValidatingApp.commits, ValidatingApp.checks = [], []
    ValidatingApp.head = world.git(work, "rev-parse", "HEAD")
    monkeypatch.setattr(module, "Api", ValidatingApp)
    monkeypatch.setattr(module, "post_check", lambda api, check, head, status, conclusion, title, text, external_id="":
                        ValidatingApp.checks.append((conclusion, title, text)))
    monkeypatch.setattr(module, "arm", lambda app, chosen, validated: 0)
    return module, work


def applying(module, work: Path, plan: tuple[dict, str], tmp_path: Path) -> int:
    """`apply` of the plan `plan` computed in `work`, at the branch's head, approved."""
    answer, digest = plan
    head = ValidatingApp.head
    write_lf(tmp_path / "validation.json", json.dumps({
        "outcome": "apply", "number": 7, "ref": "work", "head": head, "approved": head, "login": "owner",
        "review": 9, "node": "N", "digest": digest, "grants": module.grants(answer, "->"),
        "recorded": module.recorded(answer)}))
    ValidatingApp.tree = ""
    real_write_tree = module.git

    def git(git_dir, *args, **options):
        done = real_write_tree(git_dir, *args, **options)
        if args == ("write-tree",):
            ValidatingApp.tree = done.stdout.strip()
        return done

    module.git = git
    try:
        return module.apply()
    finally:
        module.git = real_write_tree


def planned(module, work: Path) -> tuple[dict, str]:
    try:
        return module.plan_json(str(work))
    finally:
        module.stop_engine(str(work))


@pytest.mark.reads_repository
def test_a_validation_grants_nothing_when_the_default_branch_moved_under_its_plan_to_fail_its_tree(
        world, monkeypatch, tmp_path):
    """tessera-private#39 (validator run 48535088457): the Default branch removed a row the branch still holds between
    the plan and its apply. The validation reads the moved Default branch, judges the tree against it, and is refused
    before it grants: no Ledger moves, nothing is committed, and the refusal names the finding and the way out."""
    remote, _, main = drafting_pull_request(world)
    module, work = validator_on(world, monkeypatch, tmp_path, remote, "work-clone")
    plan = planned(module, work)
    assert [line.split(" -> ")[1] for line in module.grants(plan[0], "->")] == ["DEC-2"]
    close_the_task(world, main)
    ledger = world.git(remote, "rev-parse", DECISIONS)
    assert applying(module, work, plan, tmp_path) == 1
    assert world.git(remote, "rev-parse", DECISIONS) == ledger, "the refused validation granted nothing"
    assert ValidatingApp.commits == []
    ((conclusion, title, text),) = ValidatingApp.checks
    assert (conclusion, title) == ("failure", "not validated")
    assert "E-DRAFT-FINDINGS" in text and "E-ENTRY-UNREGISTERED: docs/tasks.md:" in text, text
    assert module.WAY_OUT in text and "its numbers are granted" not in text, text


@pytest.mark.reads_repository
def test_a_plan_read_after_the_default_branch_moved_judges_the_tree_against_it(world, monkeypatch, tmp_path):
    """The same race, the Default branch moving between the clone's fetch and the plan: the plan reads the remote's
    Default branch, so its findings are judged there too, and it is refused rather than offered with a digest its apply
    would grant against a tree that fails."""
    remote, _, main = drafting_pull_request(world)
    module, work = validator_on(world, monkeypatch, tmp_path, remote, "work-clone")
    close_the_task(world, main)
    with pytest.raises(module.Refusal) as refused:
        planned(module, work)
    assert "E-DRAFT-FINDINGS" in str(refused.value) and "E-ENTRY-UNREGISTERED" in str(refused.value), refused.value


@pytest.mark.reads_repository
def test_a_draft_granted_by_a_validation_that_never_committed_is_finished_by_the_next_on_the_updated_branch(
        world, monkeypatch, tmp_path):
    """The state run 48535088457 left: the Ledger grants the branch's draft, no commit carries it, and the branch
    still holds the row the Default branch removed. A validation of that head is refused for that row alone, never for
    its own grant; once the branch is updated from the Default branch (the host's merge, which runs no hook), the
    validation of the new head grants nothing new, renames the draft under the number already granted, and commits a
    tree tessr check passes."""
    remote, author, main = drafting_pull_request(world)
    earlier = world.clone(remote, "earlier-run")
    world.git(earlier, "switch", "-q", "work")
    assert world.tessr(earlier, "system", "fetch").code == 0
    granted = world.tessr(earlier, "draft", "stop")
    assert granted.code == 0 and "DEC-2" in granted.out, granted.out + granted.err
    ledger = world.git(remote, "rev-parse", DECISIONS)
    close_the_task(world, main)

    module, work = validator_on(world, monkeypatch, tmp_path, remote, "stale-head")
    with pytest.raises(module.Refusal) as refused:
        planned(module, work)
    text = str(refused.value)
    assert "found 1 finding" in text and "E-ENTRY-UNREGISTERED: docs/tasks.md:" in text, text
    assert module.WAY_OUT in text

    world.git(author, "pull", "-q", "--no-rebase", "--no-edit", "origin", "main")
    world.git(author, "push", "-q", "origin", "work")
    module, work = validator_on(world, monkeypatch, tmp_path, remote, "updated-head")
    plan = planned(module, work)
    assert [line.split(" -> ")[1] for line in module.grants(plan[0], "->")] == ["DEC-2"]
    assert applying(module, work, plan, tmp_path) == 0
    assert world.git(remote, "rev-parse", DECISIONS) == ledger, "the number granted earlier is the one written"
    ((commit,),) = [ValidatingApp.commits]
    assert [line for line in commit["body"].splitlines() if line.startswith("Granted: ")] == [
        f"Granted: {module.grants(plan[0], '->')[0]}"], commit["body"]
    assert "docs/decisions/DEC-2.md" in [item["path"] for item in commit["changes"]["additions"]]
    ((conclusion, _, _),) = ValidatingApp.checks
    assert conclusion == "success"


GRANTED_DRAFT_NEXT = ("a validation granted this draft and its commit never landed; the next validation renames it "
                      "under its number (an agent shows its plan to its human): tessr draft stop --plan")


@pytest.mark.reads_repository
def test_at_the_desk_a_draft_a_validation_granted_without_its_commit_names_the_validation_as_its_way_out(world):
    """The desk of tessera-private#39: merging the Default branch into the drafting branch is refused, the draft's
    declaration `E-CITE-STALE`, its number granted by a validation whose commit never landed. In a tree that drafts,
    `tessr sync` renames nothing, so the `next:` names the validation, whose plan the staged merge passes."""
    remote, author, main = drafting_pull_request(world)
    earlier = world.clone(remote, "earlier-run")
    world.git(earlier, "switch", "-q", "work")
    assert world.tessr(earlier, "system", "fetch").code == 0
    assert world.tessr(earlier, "draft", "stop").code == 0
    close_the_task(world, main)
    assert world.tessr(author, "system", "fetch").code == 0
    world.git(author, "merge", "-q", "--no-commit", "--no-ff", "origin/main")
    staged = world.tessr(author, "check", "--tree", "staged", "--json").json()
    ((error,),) = [[error for error in staged["errors"] if error["code"] == "E-CITE-STALE"]]
    assert error["message"].endswith("this draft still carries it") and error["next"] == GRANTED_DRAFT_NEXT, error
    assert [error["code"] for error in staged["errors"]] == ["E-CITE-STALE"], staged["errors"]
    plan = world.tessr(author, "draft", "stop", "--plan", "--json")
    assert plan.code == 0, plan.err
    assert [grant["id"] for grant in plan.json()["sync"]["grants"]] == ["DEC-2"]


# -- The release workflow (ADR-32.2.6): the names PyPI's trusted publisher is registered under --------------------------

@pytest.mark.reads_repository
def test_the_release_workflow_runs_on_a_v_tag_alone_and_only_its_publish_job_holds_the_environment_pypi():
    """PyPI's trusted publisher for tessr names the file `.github/workflows/release.yml` and the environment `pypi`:
    renaming either makes PyPI refuse every upload, and any other job given that environment could publish. So the
    workflow starts on a pushed release tag, v and a digit (`v[0-9]*`), and nothing else, writes nothing by default, and each job holds the
    permissions it uses: an OIDC token for the attestation and for the upload alone, the right to write contents for
    the GitHub release alone. The upload takes no stored credential, and every job after `check` waits for it."""
    loaded = the_tests_workflow("release")
    assert loaded["on"] == {"push": {"tags": ["v[0-9]*"]}}, loaded["on"]
    assert loaded["permissions"] == {} and loaded["concurrency"]["cancel-in-progress"] is False, loaded
    jobs = loaded["jobs"]
    assert {name: job.get("needs", []) for name, job in jobs.items()} == {
        "check": [], "build": ["check"], "attest": ["build"], "publish": ["check", "build", "attest"],
        "verify": ["check", "build", "publish"], "release": ["check", "build", "verify"]}, jobs
    assert {name: job["permissions"] for name, job in jobs.items()} == {
        "check": {"checks": "read", "contents": "read", "pull-requests": "read"}, "build": {"contents": "read"},
        "attest": {"attestations": "write", "id-token": "write"}, "publish": {"id-token": "write"}, "verify": {},
        "release": {"contents": "write"}}, jobs
    assert {name: job.get("environment") for name, job in jobs.items() if "environment" in job} == {
        "publish": {"name": "pypi", "url": "https://pypi.org/project/tessr/${{ needs.check.outputs.version }}/"}}
    [upload] = [step for step in jobs["publish"]["steps"] if step.get("uses", "").startswith("pypa/gh-action-pypi-publish@")]
    assert upload["with"] == {"packages-dir": "dist/"}, upload
    assert jobs["publish"]["steps"][-1] is upload, "the upload is the publish job's last step"
    check = [step["run"] for step in jobs["check"]["steps"] if "run" in step]
    assert check[-1].startswith('python3 ci/release_version.py --release "$TAG"\n'), check
    text = (REPO / ".github/workflows/release.yml").read_text("utf-8")
    assert "secrets." not in text and "password" not in text, "the upload holds no stored credential"


# -- ci/engine_logs.py: a failed test part's engine logs, gathered, bounded and read for a credential ---------------

ENGINE_LOGS = REPO / "ci/engine_logs.py"
TEST_WORKFLOWS = {"tests": "engine-logs-part", "tests-windows": "engine-logs-windows-part",
                  "tests-macos": "engine-logs-macos-part"}


def gather_logs(root: Path, out: Path, **environment: str) -> subprocess.CompletedProcess:
    env = {name: value for name, value in os.environ.items() if name != "JOB_TOKEN"}
    return run_bounded([sys.executable, str(ENGINE_LOGS), str(out), "--root", str(root)], capture_output=True,
                       encoding="utf-8", env={**env, **environment})


def planted_log(root: Path, test: str, name: str, data: bytes) -> Path:
    path = root / "pytest-0" / "popen-gw0" / test / "repo" / ".git" / "tessera" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


@pytest.mark.reads_repository
def test_a_failed_parts_engine_logs_are_gathered_flat_and_each_cut_to_its_end(tmp_path):
    """Every engine's and door's log in a `tessera` folder is gathered, cut to its last mebibyte, under a short name
    with no `.git` folder, and listed with its path, size and the bytes kept; a log outside such a folder is not."""
    root = tmp_path / "pytest-of-runner"
    long = b"".join(b"line %07d\n" % n for n in range(160_000))
    planted_log(root, "test_a0", "engine.log", long)
    planted_log(root, "test_b0", "mcp.log", b"served\n")
    (root / "pytest-0" / "other.log").write_bytes(b"not an engine's\n")
    (root / "pytest-0" / "engine.log").write_bytes(b"in no tessera folder\n")
    run = gather_logs(root, tmp_path / "out")
    assert run.returncode == 0, (run.stdout, run.stderr)
    kept = sorted(path.name for path in (tmp_path / "out").iterdir())
    assert kept == ["0001-test_b0-repo-mcp.log", "0002-test_a0-repo-engine.log", "index.tsv"] or \
        kept == ["0001-test_a0-repo-engine.log", "0002-test_b0-repo-mcp.log", "index.tsv"], kept
    engine = next((tmp_path / "out").glob("*-test_a0-repo-engine.log")).read_bytes()
    assert len(engine) == 1 << 20 and long.endswith(engine), len(engine)
    index = (tmp_path / "out" / "index.tsv").read_text("utf-8").splitlines()
    assert index[0] == "number\tpath\tbytes\tkept" and len(index) == 3, index
    assert f"pytest-0/popen-gw0/test_a0/repo/.git/tessera/engine.log\t{len(long)}\t{1 << 20}" in "\n".join(index)


@pytest.mark.reads_repository
def test_engine_logs_holding_a_credential_are_not_kept_and_its_value_is_never_printed(tmp_path):
    """A credential in any gathered log, whether a known shape or the job's own token, fails the gathering: nothing is
    kept, and the refusal names the file and the kind of credential, never the value. The planted logs are removed at
    the end: under pytest's own directory, which a failed part's gathering reads, they would refuse its upload."""
    root = tmp_path / "pytest-of-runner"
    try:
        job_token = "stand" + "in" + "jobtoken" + "0123456789"
        planted_log(root, "test_a0", "engine.log", b"fetch with " + job_token.encode() + b"\n")
        run = gather_logs(root, tmp_path / "out", JOB_TOKEN=job_token)
        assert run.returncode == 1, (run.stdout, run.stderr)
        assert list((tmp_path / "out").iterdir()) == []
        assert "0001-test_a0-repo-engine.log: the job's token" in run.stdout and job_token not in run.stdout + run.stderr
        shaped = "x-access-" + "token:" + "abcdefgh12345678"
        planted_log(root, "test_a0", "engine.log", b"remote " + shaped.encode() + b"@github.com\n")
        run = gather_logs(root, tmp_path / "out2")
        assert run.returncode == 1 and "an access-token credential" in run.stdout and shaped not in run.stdout, \
            run.stdout
    finally:
        remove_tree(root)


@pytest.mark.reads_repository
def test_every_test_part_uploads_its_engine_logs_on_failure_or_cancellation_and_only_once_read():
    """Each test workflow's part, Linux, Windows and macOS, gathers its engine logs right after pytest when the part
    has failed or was cancelled, which is how a part ends at its time limit, and uploads them only if the
    gathering found no credential, kept for 7 days."""
    import yaml
    for name, artifact in TEST_WORKFLOWS.items():
        jobs = yaml.safe_load((REPO / f".github/workflows/{name}.yml").read_text("utf-8"))["jobs"]
        steps = next(job["steps"] for job in jobs.values() if any(step.get("name") == "pytest" for step in job["steps"]))
        at = [step.get("name") for step in steps].index("pytest")
        gather, upload = steps[at + 1], steps[at + 2]
        assert gather["if"] == "failure() || cancelled()", gather
        assert gather["run"] == 'python ci/engine_logs.py "$RUNNER_TEMP/engine-logs"'
        assert gather["env"] == {"JOB_TOKEN": "${{ github.token }}"}, gather
        assert upload["if"] == f"(failure() || cancelled()) && steps.{gather['id']}.outcome == 'success'", upload
        assert upload["uses"].startswith("actions/upload-artifact@"), upload
        assert upload["with"] == {"name": f"{artifact}-${{{{ matrix.part }}}}", "path": "${{ runner.temp }}/engine-logs",
                                  "if-no-files-found": "ignore", "retention-days": 7}, upload
