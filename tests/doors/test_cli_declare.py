"""AC-318: `tessr setup declare <path>` declares a Registry over a folder of existing documents, and its `next:` line
commits, lands and adopts them (ADR-26.2.19).

Each fixture is set up as a user's repository is: a default branch `main` whose configuration declares `adr` at
`docs/adr`, its Ledger created by `tessr setup converge` and the commit hook installed by `tessr setup hooks`, so a
`next:` line run here meets the hook a user meets. The `next:` lines are run whole, by `sh -c`, with a `tessr` on
`PATH` that runs this checkout's package (`shim`)."""

from __future__ import annotations

import difflib
import re
import sys
import tomllib
from pathlib import Path

import pytest

from support.check import shim
from support.routes import run_route
from support.world import run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
COMMIT = 'git add .tessera/registries.toml && git commit -m "Declare Tessera registries"'
PUSH = "git push origin main"
ADR_TABLE = """\
[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1
check_links = false

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{n:04}-{title}.md"
"""
SPECS = {"docs/specs/wire-format.md": "# Wire format\n", "docs/specs/auth-handshake.md": "# Auth handshake\n"}
SPECS_TABLE = """
[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
"""
"""What AC-318 says the declaration of `docs/specs` appends: one empty line, then the two tables; no `check_links`
line, since neither document holds a link C5 would refuse (ADR-26.2.21)."""
DEAD_LINK = "\nSee [the old format](old-format.md).\n"
"""A link to a file no tree holds: C5 would refuse it."""
PREFIX_REFUSAL = ("tessr: error[E-DECLARE-PREFIX]: docs/specs: tessr knows no prefix for this folder, and a prefix "
                  "stays taken once its ledger exists; expected --prefix, found none.\n"
                  "  next: choose the key and the prefix, the key permanent and the prefix taken for good once the ledger exists: tessr setup declare "
                  "docs/specs --key specs --prefix SPECS\n")
LAZY_NEXT = ("declare the registry first, its key permanent and its prefix taken for good once its ledger exists: tessr "
             "setup declare docs/specs --key specs --prefix SPECS")


def configuration(remote: bool) -> str:
    """The default branch's configuration: `adr` alone, as `tessr init` drafts it over `docs/adr`."""
    pointers = '\n[allocator]\nremote = "origin"\n' if remote else '\n[allocator]\nremote = ""\n'
    branch = "" if remote else 'default_branch = "main"\n'
    return f'schema = 15\n\n[project]\nname = "acme"\n{branch}{pointers}\n{ADR_TABLE}'


def project(world, tmp_path: Path, remote: bool = True, files: dict[str, str] | None = None,
            decision: bool = True) -> Path:
    """A repository checked out on `main`, set up: its configuration declaring `adr` committed (and pushed to a bare
    `origin` whose HEAD names `main`, with `remote`), the Ledger of `adr` created and the commit hook installed, the
    working tree clean; `files` (by default the two specifications) committed beside one decision record, which the
    Ledger's creation adopts, unless not `decision`: `docs/adr` then holds no file and the Ledger no row."""
    seed = world.repo("acme-seed" if remote else "acme")
    decisions = {"docs/adr/0001-use-postgres.md": "# Use Postgres\n"} if decision else {}
    for rel, text in {**decisions, **(SPECS if files is None else files)}.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    (seed / ".tessera").mkdir()
    write_lf(seed / CONFIG, configuration(remote))
    world.commit_all(seed, "configuration and documents")
    repo = seed
    if remote:
        bare = world.bare("acme.git")
        world.git(seed, "remote", "add", "origin", str(bare))
        world.git(seed, "push", "-q", "origin", "main")
        world.record_default(seed, bare)
        repo = world.clone(bare, "acme")
    for step in (("setup", "converge"), ("setup", "hooks")):
        done = world.tessr(repo, *step, env=shim(tmp_path))
        assert done.code == 0, shown(done)
    clean(world, repo)
    return repo


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def clean(world, repo: Path) -> None:
    status = world.git(repo, "status", "--porcelain", "--untracked-files=all")
    assert status == "", f"the working tree is not clean:\n{status}"


def tree_state(world, repo: Path) -> tuple[dict[str, bytes], str, str]:
    """Every file of the working tree but `.git/`, the index's listing and every ref."""
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return files, world.git(repo, "ls-files", "-s"), world.git(repo, "for-each-ref")


def declare(world, repo: Path, tmp_path: Path, *argv: str):
    return world.tessr(repo, "setup", "declare", *argv, env=shim(tmp_path))


def run_next(world, repo: Path, tmp_path: Path, line: str) -> str:
    """`line` run as its reader runs it (`run_route`), each command line pasted whole in `repo`, an adoption's plan
    followed by its apply; its standard output and error."""
    ran = run_route(line, lambda command: run_bounded(["sh", "-c", command], cwd=repo,
                                                       env={**world.env, **shim(tmp_path)}, capture_output=True,
                                                       encoding="utf-8"))
    assert ran.returncode == 0, f"{line}: exit {ran.returncode}\nstdout:\n{ran.stdout}\nstderr:\n{ran.stderr}"
    return ran.stdout + ran.stderr


def refused(result, code: str) -> str:
    """The `next:` of a refusal whose first line carries `code`, exit 1."""
    assert result.code == 1 and result.out == "" and result.err.startswith(f"tessr: error[{code}]: "), shown(result)
    lines = result.err.splitlines()
    assert lines[-1].startswith("  next: "), shown(result)
    return lines[-1].removeprefix("  next: ")


def last_line(result) -> str:
    return result.out.splitlines()[-1]


def numbers(world, repo: Path, key: str) -> list[str]:
    """The numbers the Ledger of `key` holds on `origin`: the convergence adopts the numbered files, `tessr adopt` the
    rest."""
    remote = Path(world.git(repo, "remote", "get-url", "origin"))
    held = world.git(remote, "cat-file", "-p", f"refs/tessera/alloc/{key}:entries")
    return [line.split("\t")[0] for line in held.splitlines()]



# -- the prefix is the user's to choose -------------------------------------------------------------------------

def test_ac318_a_folder_tessr_does_not_recognise_is_refused_without_a_prefix_its_next_naming_the_whole_command(
        world, tmp_path):
    repo = project(world, tmp_path)
    before = tree_state(world, repo)
    result = declare(world, repo, tmp_path, "docs/specs")
    assert (result.code, result.out, result.err) == (1, "", PREFIX_REFUSAL), shown(result)
    assert tree_state(world, repo) == before, "a refused declaration wrote"


def test_ac318_a_key_that_derives_to_nothing_is_refused_naming_key_and_prefix_to_choose(world, tmp_path):
    repo = project(world, tmp_path, files={"docs/2024/notes.md": "# Notes\n"})
    before = tree_state(world, repo)
    result = declare(world, repo, tmp_path, "docs/2024", "--prefix", "NOTE")
    assert refused(result, "E-DECLARE-PREFIX") == ("choose the key and the prefix, the key permanent and the prefix taken for good once the ledger "
                                                   "exists: tessr setup declare docs/2024 --key <key> --prefix NOTE"), \
        shown(result)
    assert tree_state(world, repo) == before, "a refused declaration wrote"
    named = declare(world, repo, tmp_path, "docs/2024", "--key", "notes-2024", "--prefix", "NOTE")
    assert named.code == 0 and named.out.splitlines()[0] == ('declared notes-2024 at docs/2024: prefix NOTE, title '
                                                             '"Notes 2024"'), shown(named)


# -- the declaration, its text and its next: line -----------------------------------------------------------------

def test_ac318_the_declaration_appends_one_registry_prints_its_lines_and_its_next_line_lands_and_adopts(
        world, tmp_path):
    repo = project(world, tmp_path)
    files, index, refs = tree_state(world, repo)
    before = files[CONFIG].decode("utf-8")
    result = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC", "--title", "Specifications", "--verbose")
    assert result.code == 0 and result.err == "", shown(result)
    after = (repo / CONFIG).read_text("utf-8")
    assert after == before + SPECS_TABLE, after
    files_after, index_after, refs_after = tree_state(world, repo)
    assert {path: data for path, data in files_after.items() if path != CONFIG} == \
        {path: data for path, data in files.items() if path != CONFIG}, "a file other than the configuration changed"
    assert (index_after, refs_after) == (index, refs), "the declaration staged, committed or moved a ref"
    default = world.git(repo, "rev-parse", "refs/remotes/origin/main")
    diff = "".join(difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                        f"a/{CONFIG}", f"b/{CONFIG}"))
    next_line = f"{COMMIT} && {PUSH} && tessr setup converge && tessr adopt docs/specs --plan"
    assert result.out == "\n".join([
        'declared specs at docs/specs: prefix SPEC, title "Specifications"',
        diff.rstrip("\n"),
        "wrote the working-tree configuration (not committed)",
        "specs: file_name {PREFIX}-{n}.md (unchanged)",
        "  docs/specs/auth-handshake.md\tnot numbered (unregistered until adopted)",
        "  docs/specs/wire-format.md\tnot numbered (unregistered until adopted)",
        "  document form: the default (no document table)",
        f"configuration: working tree (detect proposes against it); declared set from default branch at {default[:12]}",
        f"next: {next_line}"]) + "\n", shown(result)
    answer = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC", "--title", "Specifications", "--json")
    assert refused_json(answer) == "E-DECLARE-KNOWN", shown(answer)
    ran = run_next(world, repo, tmp_path, next_line)
    assert "adopted SPEC-1\t" in ran and "adopted SPEC-2\t" in ran, ran
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
    clean(world, repo)
    assert world.git(repo, "rev-parse", "HEAD") == world.git(repo, "rev-parse", "refs/remotes/origin/main")


def refused_json(result) -> str:
    assert result.code == 1, shown(result)
    return result.error()["code"]


def test_ac318_json_answers_detects_object_with_the_declaration_and_the_next(world, tmp_path):
    repo = project(world, tmp_path)
    answer = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC", "--json")
    assert answer.code == 0, shown(answer)
    payload = answer.json()
    assert payload["declared"] == {"key": "specs", "prefix": "SPEC", "title": "Specs", "path": "docs/specs"}, payload
    assert payload["next"] == f"{COMMIT} && {PUSH} && tessr setup converge && tessr adopt docs/specs --plan", payload
    assert [report["registry"] for report in payload["registries"]] == ["specs"], payload
    assert payload["written"] is True and payload["plan"] is False, payload
    assert payload["diff"].startswith(f"--- a/{CONFIG}\n+++ b/{CONFIG}\n"), payload


def test_ac318_in_local_mode_the_next_line_commits_then_adopts_and_runs_whole(world, tmp_path):
    repo = project(world, tmp_path, remote=False)
    result = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC")
    assert result.code == 0, shown(result)
    assert last_line(result) == f"next: {COMMIT} && tessr setup converge && tessr adopt docs/specs --plan", shown(result)
    ran = run_next(world, repo, tmp_path, last_line(result).removeprefix("next: "))
    assert "adopted SPEC-1\t" in ran and "adopted SPEC-2\t" in ran, ran
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
    clean(world, repo)


@pytest.mark.parametrize("remote", [True, False], ids=["with a remote", "in Local mode"])
def test_ac318_on_another_branch_the_next_names_the_landing_on_the_default_branch_before_the_adoption(
        world, tmp_path, remote):
    repo = project(world, tmp_path, remote=remote)
    world.git(repo, "switch", "-q", "-c", "topic")
    result = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC")
    assert result.code == 0, shown(result)
    how = "merge or pull request" if remote else "merge or cherry-pick"
    assert last_line(result) == (f"next: {COMMIT}; then land that commit on main ({how}), and adopt its documents: tessr setup converge && tessr adopt "
                                 "docs/specs --plan"), shown(result)
    run_next(world, repo, tmp_path, COMMIT)
    again = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC")
    assert refused(again, "E-DECLARE-KNOWN") == (f"land the commit of {CONFIG} on main ({how}), and adopt its documents: tessr setup converge && tessr adopt "
                                                 "docs/specs --plan"), shown(again)


def test_ac318_plan_prints_would_declare_the_diff_and_the_coverage_with_no_next_and_writes_nothing(world, tmp_path):
    repo = project(world, tmp_path)
    before = tree_state(world, repo)
    plan = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC", "--title", "Specifications", "--plan")
    assert plan.code == 0, shown(plan)
    lines = plan.out.splitlines()
    assert lines[0] == 'would declare specs at docs/specs: prefix SPEC, title "Specifications"', shown(plan)
    assert lines[1:3] == [f"--- a/{CONFIG}", f"+++ b/{CONFIG}"], shown(plan)
    assert "wrote the working-tree configuration (not committed)" not in lines, shown(plan)
    assert "specs: file_name {PREFIX}-{n}.md (unchanged)" in lines, shown(plan)
    assert lines[-1].startswith("configuration: working tree"), shown(plan)
    assert not any(line.startswith("next:") for line in lines), shown(plan)
    assert tree_state(world, repo) == before, "--plan wrote"
    answer = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC", "--plan", "--json").json()
    assert (answer["plan"], answer["written"], answer["next"]) == (True, False, None), answer


def test_ac318_a_folder_the_draft_recognises_takes_its_key_prefix_and_title_with_no_option(world, tmp_path):
    repo = project(world, tmp_path, files={"docs/rulings/first.md": "# First\n"})
    result = declare(world, repo, tmp_path, "docs/rulings")
    assert result.code == 0, shown(result)
    assert result.out.splitlines()[0] == 'declared rulings at docs/rulings: prefix RUL, title "Rulings"', shown(result)
    assert '\n[registries.rulings]\nprefix = "RUL"\ntitle = "Rulings"\n' in (repo / CONFIG).read_text("utf-8")


def test_ac318_detection_proposes_the_template_and_the_next_adopts_numbered_files_under_their_numbers(world, tmp_path):
    repo = project(world, tmp_path, files={"docs/rfcs/0001-one.md": "# One\n", "docs/rfcs/0003-three.md": "# Three\n",
                                           "docs/rfcs/loose.md": "# Loose\n"})
    result = declare(world, repo, tmp_path, "docs/rfcs", "--prefix", "RFC")
    assert result.code == 0, shown(result)
    text = (repo / CONFIG).read_text("utf-8")
    assert '[registries.rfcs.storage]\nkind = "directory"\npath = "docs/rfcs"\nfile_name = "{n:04}-{title}.md"\n' \
        in text, text
    assert "rfcs: file_name {n:04}-{title}.md (unchanged)" in result.out.splitlines(), shown(result)
    ran = run_next(world, repo, tmp_path, last_line(result).removeprefix("next: "))
    assert numbers(world, repo, "rfcs") == ["1", "3", "4"], ran
    assert "docs/rfcs/loose.md" in next(line for line in ran.splitlines() if line.startswith("adopted RFC-4")), ran


def test_ac318_with_a_rename_proposed_the_next_runs_each_rename_line_first_and_the_commit_hook_passes(world, tmp_path):
    repo = project(world, tmp_path, files={"docs/specs/0001-wire-format.md": "# Wire format\n",
                                           "docs/specs/0002-auth-handshake.md": "# Auth handshake\n",
                                           "docs/specs/SPEC-4-retry-budget.md": "# Retry budget\n"})
    result = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC")
    assert result.code == 0, shown(result)
    renames = [line.removeprefix("  rename: ") for line in result.out.splitlines() if line.startswith("  rename: ")]
    assert renames == ["git mv -- docs/specs/SPEC-4-retry-budget.md docs/specs/0004-retry-budget.md"], shown(result)
    lead = "next: run each rename: line above; then: "
    assert last_line(result) == f"{lead}{COMMIT} && {PUSH} && tessr setup converge && tessr adopt docs/specs --plan", shown(result)
    ran = run_next(world, repo, tmp_path, " && ".join([*renames, last_line(result).removeprefix(lead)]))
    assert numbers(world, repo, "specs") == ["1", "2", "4"], ran
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
    clean(world, repo)


# -- run again ----------------------------------------------------------------------------------------------------

def test_ac318_run_again_it_is_refused_known_with_the_landing_then_the_push_then_status(world, tmp_path):
    repo = project(world, tmp_path)
    first = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC")
    assert first.code == 0, shown(first)
    landing = last_line(first).removeprefix("next: ")
    before = tree_state(world, repo)
    again = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC")
    assert refused(again, "E-DECLARE-KNOWN") == landing, shown(again)
    assert again.err.startswith("tessr: error[E-DECLARE-KNOWN]: docs/specs: "), shown(again)
    assert tree_state(world, repo) == before, "a refused declaration wrote"
    run_next(world, repo, tmp_path, COMMIT)
    committed = declare(world, repo, tmp_path, "docs/specs")
    assert refused(committed, "E-DECLARE-KNOWN") == f"{PUSH} && tessr setup converge && tessr adopt docs/specs --plan", shown(committed)
    run_next(world, repo, tmp_path, PUSH)
    landed = declare(world, repo, tmp_path, "docs/specs")
    assert refused(landed, "E-DECLARE-KNOWN") == "tessr status specs", shown(landed)


def test_ac318_a_second_folder_declared_before_the_commit_makes_one_declaration_adopted_in_key_order(world, tmp_path):
    repo = project(world, tmp_path, files={**SPECS, "docs/rfcs/0001-one.md": "# One\n"})
    first = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC")
    assert first.code == 0, shown(first)
    second = declare(world, repo, tmp_path, "docs/rfcs", "--prefix", "RFC")
    assert second.code == 0, shown(second)
    assert last_line(second) == f"next: {COMMIT} && {PUSH} && tessr setup converge && tessr adopt docs/rfcs docs/specs --plan", shown(second)
    ran = run_next(world, repo, tmp_path, last_line(second).removeprefix("next: "))
    assert (numbers(world, repo, "rfcs"), numbers(world, repo, "specs")) == (["1"], ["1", "2"]), ran
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)


# -- refused, with nothing written --------------------------------------------------------------------------------

@pytest.mark.parametrize(("argv", "code"), [
    (("docs/adr/old/notes.txt", "--prefix", "SPEC"), "E-DECLARE-PATH"),
    (("docs/adr/old/README.md", "--prefix", "SPEC"), "E-DECLARE-PATH"),
    (("docs/none", "--prefix", "NONE"), "E-DECLARE-PATH"),
    ((".tessera", "--prefix", "TES"), "E-DECLARE-PATH"),
    (("docs/adr/old", "--prefix", "OLD"), "E-CONFIG-SEMANTIC"),
    (("docs/specs", "--prefix", "ADR"), "E-DECLARE-TAKEN"),
    (("docs/specs", "--key", "adr", "--prefix", "SPEC"), "E-DECLARE-TAKEN"),
], ids=["a file not markdown", "a file of the four names", "no folder", ".tessera", "inside adr's storage", "a prefix taken", "a key taken"])
def test_ac318_refused_with_nothing_written(world, tmp_path, argv, code):
    repo = project(world, tmp_path)
    (repo / "docs/adr/old").mkdir()
    write_lf(repo / "docs/adr/old/0002-older.md", "# Older\n")
    write_lf(repo / "docs/adr/old/notes.txt", "Notes.\n")
    write_lf(repo / "docs/adr/old/README.md", "# Old records\n")
    before = tree_state(world, repo)
    result = declare(world, repo, tmp_path, *argv)
    refused(result, code)
    assert tree_state(world, repo) == before, "a refused declaration wrote"


def test_ac318_a_taken_prefix_is_located_at_the_registry_and_names_the_command_to_choose_another(world, tmp_path):
    repo = project(world, tmp_path)
    result = declare(world, repo, tmp_path, "docs/specs", "--prefix", "ADR")
    assert refused(result, "E-DECLARE-TAKEN").endswith("tessr setup declare docs/specs --key specs --prefix <PREFIX>"), \
        shown(result)
    assert result.err.startswith("tessr: error[E-DECLARE-TAKEN]: registries.specs: "), shown(result)
    key = declare(world, repo, tmp_path, "docs/specs", "--key", "adr", "--prefix", "SPEC")
    assert refused(key, "E-DECLARE-TAKEN").endswith("tessr setup declare docs/specs --key <key> --prefix SPEC"), \
        shown(key)


def test_ac318_another_configuration_change_in_flight_is_refused_mixed(world, tmp_path):
    repo = project(world, tmp_path)
    text = (repo / CONFIG).read_text("utf-8").replace('name = "acme"', 'name = "other"')
    write_lf(repo / CONFIG, text)
    before = tree_state(world, repo)
    result = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC")
    assert refused(result, "E-DECLARE-MIXED") == (
        f"see the configuration change in flight: git diff origin/main -- {CONFIG}; then land it or undo it, and declare "
        "again: "
        "tessr setup declare docs/specs --prefix SPEC"), shown(result)
    assert result.err.startswith(f"tessr: error[E-DECLARE-MIXED]: {CONFIG}: "), shown(result)
    assert tree_state(world, repo) == before, "a refused declaration wrote"


# -- the refusals that met the lazy user ------------------------------------------------------------------------

def test_ac318_detect_and_adopt_on_an_undeclared_folder_name_the_declaration(world, tmp_path):
    repo = project(world, tmp_path, files={**SPECS, "docs/rulings/first.md": "# First\n"})
    detect = world.tessr(repo, "setup", "detect", "docs/specs")
    assert refused(detect, "E-MINT-REGISTRY") == LAZY_NEXT, shown(detect)
    adopt = world.tessr(repo, "adopt", "docs/specs")
    assert refused(adopt, "E-ADOPT-OUTSIDE") == LAZY_NEXT, shown(adopt)
    recognised = world.tessr(repo, "adopt", "docs/rulings")
    assert refused(recognised, "E-ADOPT-OUTSIDE") == "tessr setup declare docs/rulings", shown(recognised)


# -- the help ---------------------------------------------------------------------------------------------------

def test_the_help_of_declare_calls_a_prefix_taken_for_good_never_permanent(world, tmp_path):
    """ADR-26.2.19: a registry's key is permanent, its prefix is taken for good; the help of `--prefix` says the
    second, as the refusals do."""
    said = " ".join(world.tessr(project(world, tmp_path), "setup", "declare", "-h").out.split())
    assert "--prefix PREFIX the registry's prefix, taken for good once its ledger exists;" in said, said
    assert "permanent" not in said, said


def test_ac318_setup_lists_declare_first_and_the_short_helps_setup_line_names_it(world, tmp_path):
    repo = project(world, tmp_path)
    setup = world.tessr(repo, "setup", "-h")
    assert setup.code == 0, shown(setup)
    actions = setup.out.split("actions:\n", 1)[1].splitlines()
    assert actions[0] == "  declare     declare a registry over a folder of documents already there", setup.out
    short = world.tessr(repo, "-h")
    line = "  setup      declare, detect, validate, converge, hooks, agents, horizon, clear"
    assert line in short.out.splitlines() and len(line) == 79, short.out


# -- AC-318 amended (ADR-26.2.21): the move to the documents, no taken key or prefix suggested, no configuration yet --

def test_ac318_a_folder_is_recognised_by_its_last_component(world, tmp_path):
    repo = project(world, tmp_path, files={"technical_docs/rulings/first.md": "# First\n"})
    result = declare(world, repo, tmp_path, "technical_docs/rulings")
    assert result.code == 0, shown(result)
    assert result.out.splitlines()[0] == ('declared rulings at technical_docs/rulings: prefix RUL, title "Rulings"'), \
        shown(result)


def test_ac318_a_key_held_by_a_registry_with_no_entry_names_its_move_to_the_documents(world, tmp_path):
    repo = project(world, tmp_path, files={"technical_docs/adr/001-a.md": "# A\n"}, decision=False)
    before = tree_state(world, repo)
    result = declare(world, repo, tmp_path, "technical_docs/adr")
    move = "tessr registry move adr --path technical_docs/adr"
    assert refused(result, "E-DECLARE-TAKEN") == move, shown(result)
    assert all(line == f"  next: {move}" for line in result.err.splitlines() if line.startswith("  next: ")), \
        shown(result)
    assert tree_state(world, repo) == before, "a refused declaration wrote"
    run_next(world, repo, tmp_path, move)
    assert '\npath = "technical_docs/adr"\n' in (repo / CONFIG).read_text("utf-8"), (repo / CONFIG).read_text("utf-8")


def test_ac318_a_key_held_by_a_registry_whose_folder_holds_a_markdown_file_names_key_and_prefix_to_choose(
        world, tmp_path):
    repo = project(world, tmp_path, files={"technical_docs/adr/001-a.md": "# A\n", "docs/adr/notes.md": "# Notes\n"},
                   decision=False)
    result = declare(world, repo, tmp_path, "technical_docs/adr")
    assert refused(result, "E-DECLARE-TAKEN") == ("choose another prefix, taken for good once its ledger exists: tessr "
                                                  "setup declare technical_docs/adr --key <key> --prefix <PREFIX>"), \
        shown(result)


def test_ac318_a_key_held_by_a_registry_with_a_ledger_row_names_key_and_prefix_to_choose(world, tmp_path):
    repo = project(world, tmp_path, files={"technical_docs/adr/001-a.md": "# A\n"})
    (repo / "docs/adr/0001-use-postgres.md").unlink()
    result = declare(world, repo, tmp_path, "technical_docs/adr")
    nexts = [line.removeprefix("  next: ") for line in result.err.splitlines() if line.startswith("  next: ")]
    assert result.code == 1 and nexts == ["choose another key, permanent once its ledger exists: tessr setup declare "
                                          "technical_docs/adr --key <key> --prefix <PREFIX>",
                                          "choose another prefix, taken for good once its ledger exists: tessr setup "
                                          "declare technical_docs/adr --key <key> --prefix <PREFIX>"], shown(result)


def test_ac318_a_suggested_prefix_another_registry_declares_is_left_to_choose_with_the_reason(world, tmp_path):
    repo = project(world, tmp_path, files={**SPECS, "docs/rfcs/0001-one.md": "# One\n"})
    taken = declare(world, repo, tmp_path, "docs/rfcs", "--prefix", "SPECS")
    assert taken.code == 0, shown(taken)
    before = tree_state(world, repo)
    result = declare(world, repo, tmp_path, "docs/specs")
    assert refused(result, "E-DECLARE-PREFIX") == (
        "choose the key and the prefix, the key permanent and the prefix taken for good once the ledger exists; SPECS is taken: tessr setup declare "
        "docs/specs --key specs --prefix <PREFIX>"), shown(result)
    assert tree_state(world, repo) == before, "a refused declaration wrote"


def test_ac318_a_derived_key_another_registry_declares_is_left_to_choose_with_the_reason(world, tmp_path):
    repo = project(world, tmp_path, files={**SPECS, "other/specs/one.md": "# One\n"})
    assert declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC").code == 0
    result = declare(world, repo, tmp_path, "other/specs")
    assert refused(result, "E-DECLARE-PREFIX") == (
        "choose the key and the prefix, the key permanent and the prefix taken for good once the ledger exists; specs is taken: tessr setup declare "
        "other/specs --key <key> --prefix SPECS"), shown(result)


def test_ac318_a_mixed_change_names_a_taken_option_given_as_one_to_choose(world, tmp_path):
    repo = project(world, tmp_path)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('name = "acme"', 'name = "other"'))
    result = declare(world, repo, tmp_path, "docs/specs", "--key", "adr", "--prefix", "ADR")
    assert refused(result, "E-DECLARE-MIXED").endswith(
        "and declare again: tessr setup declare docs/specs --key <key> --prefix <PREFIX>"), shown(result)


@pytest.mark.parametrize("remote", [True, False], ids=["with a remote", "in Local mode"])
def test_ac318_with_no_configuration_the_declaration_writes_the_drafts_project_and_allocator_first(
        world, tmp_path, remote):
    seed = world.repo("acme-seed" if remote else "acme")
    for rel, text in SPECS.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents, no configuration")
    repo = seed
    if remote:
        bare = world.bare("acme.git")
        world.git(seed, "remote", "add", "origin", str(bare))
        world.git(seed, "push", "-q", "origin", "main")
        world.record_default(seed, bare)
        repo = world.clone(bare, "acme")
    result = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC", "--title", "Specifications")
    assert result.code == 0, shown(result)
    pointers = '[allocator]\nremote = "origin"\n' if remote else '[allocator]\nremote = ""\n'
    branch = "" if remote else 'default_branch = "main"\n'
    assert (repo / CONFIG).read_text("utf-8") == (f'schema = 15\n\n[project]\nname = "acme"\n{branch}\n{pointers}'
                                                  + SPECS_TABLE), (repo / CONFIG).read_text("utf-8")
    first = last_line(result).removeprefix("next: ")
    assert first.endswith(" && tessr init") and "tessr adopt" not in first, shown(result)
    initialised = run_next(world, repo, tmp_path, first)
    assert ("not adopted: 2 files of docs/specs are not numbered (docs/specs/auth-handshake.md …); if they are not "
            'records, declare candidates = "named"') in initialised.splitlines(), initialised
    planned = [line for line in initialised.splitlines() if line.startswith("next: ")][-1].removeprefix("next: ")
    assert planned == "tessr adopt docs/specs --plan; then, once adopted: tessr init", initialised
    ran = run_next(world, repo, tmp_path, planned)
    assert "adopted SPEC-1\t" in ran and "adopted SPEC-2\t" in ran, ran


# -- one check_links rule, one writer (ADR-26.2.21) ------------------------------------------------------------------

def declared_table(repo: Path, key: str) -> dict:
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"][key]


def test_a_declaration_over_a_folder_holding_no_markdown_file_writes_no_check_links_line(world, tmp_path):
    repo = project(world, tmp_path)
    (repo / "docs/empty").mkdir(parents=True)
    write_lf(repo / "docs/empty/notes.txt", "not a document\n")
    result = declare(world, repo, tmp_path, "docs/empty", "--prefix", "EMP")
    assert result.code == 0, shown(result)
    assert "check_links" not in declared_table(repo, "empty"), (repo / CONFIG).read_text("utf-8")
    assert "+check_links" not in result.out, shown(result)


def test_ac318_a_document_linking_to_a_missing_file_makes_the_declaration_write_check_links_false(world, tmp_path):
    """AC-318: with `docs/specs/wire-format.md` linking to a missing file, the same declaration writes `check_links =
    false` after `counter_start = 1`."""
    repo = project(world, tmp_path, files={**SPECS, "docs/specs/wire-format.md": "# Wire format\n" + DEAD_LINK})
    before = (repo / CONFIG).read_text("utf-8")
    result = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC", "--title", "Specifications")
    assert result.code == 0, shown(result)
    assert (repo / CONFIG).read_text("utf-8") == before + SPECS_TABLE.replace(
        "counter_start = 1\n", "counter_start = 1\ncheck_links = false\n"), (repo / CONFIG).read_text("utf-8")
    assert "+check_links = false" in result.out.splitlines(), shown(result)


@pytest.mark.parametrize(("document", "expected"), [("# First\n" + DEAD_LINK, False), ("# First\n", None)],
                         ids=["dead-link", "no-link"])
def test_a_declaration_over_a_folder_holding_an_untracked_markdown_file_judges_its_links(world, tmp_path, document,
                                                                                      expected):
    repo = project(world, tmp_path)
    (repo / "docs/drafts").mkdir(parents=True)
    write_lf(repo / "docs/drafts/first.md", document)
    result = declare(world, repo, tmp_path, "docs/drafts", "--prefix", "DRF")
    assert result.code == 0, shown(result)
    assert declared_table(repo, "drafts").get("check_links") is expected, (repo / CONFIG).read_text("utf-8")


def test_an_ignored_markdown_file_is_no_markdown_file_for_the_rule(world, tmp_path):
    repo = project(world, tmp_path)
    (repo / "docs/built").mkdir(parents=True)
    write_lf(repo / "docs/built/out.md", "# Out\n" + DEAD_LINK)
    write_lf(repo / "docs/built/.gitignore", "*.md\n")
    result = declare(world, repo, tmp_path, "docs/built", "--prefix", "BLT")
    assert result.code == 0, shown(result)
    assert "check_links" not in declared_table(repo, "built"), (repo / CONFIG).read_text("utf-8")


def test_a_declaration_with_no_configuration_writes_check_links_by_the_same_rule(world, tmp_path):
    for name, files, expected in (("bare", {}, None), ("held", {"docs/specs/a.md": "# A\n" + DEAD_LINK}, False),
                                  ("linked", {"docs/specs/a.md": "# A\n\n[b](b.md)\n", "docs/specs/b.md": "# B\n"},
                                   None)):
        repo = world.repo(name)
        (repo / "docs/specs").mkdir(parents=True)
        for rel, text in files.items():
            write_lf(repo / rel, text)
        result = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC")
        assert result.code == 0, shown(result)
        assert declared_table(repo, "specs").get("check_links") is expected, (repo / CONFIG).read_text("utf-8")


# -- AC-372 (ADR-26.2.24.2): a second declaration before the first landing adds to the draft ---------------------------

NEWCOMER = {"docs/dn/DN-001.md": "# One\n", "docs/rfc/RFC-1.md": "# First\n"}


def unconfigured(world, tmp_path: Path) -> Path:
    """A clone of a bare `origin` whose `main` holds `NEWCOMER` and no configuration."""
    seed = world.repo("acme-seed")
    for rel, text in NEWCOMER.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents, no configuration")
    bare = world.bare("acme.git")
    world.git(seed, "remote", "add", "origin", str(bare))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, bare)
    return world.clone(bare, "acme")


@pytest.mark.parametrize("staged", [False, True], ids=["the draft untracked", "the draft staged"])
def test_ac372_a_second_declaration_before_the_first_landing_adds_to_the_draft(world, tmp_path, staged):
    repo = unconfigured(world, tmp_path)
    first = declare(world, repo, tmp_path, "docs/dn", "--key", "dn", "--prefix", "DN")
    assert first.code == 0, shown(first)
    if staged:
        world.git(repo, "add", CONFIG)
    before = (repo / CONFIG).read_text("utf-8")
    files, _, refs = tree_state(world, repo)
    second = declare(world, repo, tmp_path, "docs/rfc", "--key", "rfc", "--prefix", "RFC")
    assert second.code == 0 and second.err == "", shown(second)
    after = (repo / CONFIG).read_text("utf-8")
    assert after.startswith(before), f"the second declaration changed a byte the first wrote:\n{before}\n---\n{after}"
    assert after[len(before):] == ('\n[registries.rfc]\nprefix = "RFC"\ntitle = "Rfc"\ncounter_start = 1\n\n'
                                   '[registries.rfc.storage]\nkind = "directory"\npath = "docs/rfc"\n'), after
    files_after, _, refs_after = tree_state(world, repo)
    assert {path: data for path, data in files_after.items() if path != CONFIG} == \
        {path: data for path, data in files.items() if path != CONFIG}, "a file other than the configuration changed"
    assert refs_after == refs, "the declaration moved a ref"
    line = last_line(second).removeprefix("next: ")
    assert line == f"{COMMIT} && {PUSH} && tessr init", shown(second)
    ran = run_next(world, repo, tmp_path, line)
    assert "adopted 1 in dn" in ran.splitlines() and "adopted 1 in rfc" in ran.splitlines(), ran


def mixed_project(world, tmp_path: Path, remote: bool) -> Path:
    repo = project(world, tmp_path, remote=remote, files={"docs/rfc/RFC-1.md": "# First\n"})
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('name = "acme"', 'name = "other"'))
    return repo


@pytest.mark.parametrize("where", ["unstaged", "staged", "committed on a branch"])
def test_ac372_a_mixed_change_names_the_diff_against_the_default_branch_which_shows_it(world, tmp_path, where):
    repo = mixed_project(world, tmp_path, remote=True)
    if where != "unstaged":
        world.git(repo, "add", CONFIG)
    if where == "committed on a branch":
        world.git(repo, "checkout", "-q", "-b", "rename")
        world.git(repo, "commit", "-q", "--no-verify", "-m", "Rename the project")
    before = tree_state(world, repo)
    result = declare(world, repo, tmp_path, "docs/rfc", "--key", "rfc", "--prefix", "RFC")
    diff = f"git diff origin/main -- {CONFIG}"
    assert refused(result, "E-DECLARE-MIXED") == (
        f"see the configuration change in flight: {diff}; then land it or undo it, and declare again: "
        "tessr setup declare docs/rfc --key rfc --prefix RFC"), shown(result)
    assert tree_state(world, repo) == before, "a refused declaration wrote"
    shown_diff = run_next(world, repo, tmp_path, diff)
    assert '-name = "acme"' in shown_diff and '+name = "other"' in shown_diff, shown_diff


def test_ac372_in_local_mode_the_mixed_change_names_the_diff_against_main(world, tmp_path):
    repo = mixed_project(world, tmp_path, remote=False)
    result = declare(world, repo, tmp_path, "docs/rfc", "--key", "rfc", "--prefix", "RFC")
    diff = f"git diff main -- {CONFIG}"
    assert refused(result, "E-DECLARE-MIXED").startswith(
        f"see the configuration change in flight: {diff}; then land it or undo it, and declare again: "), shown(result)
    shown_diff = run_next(world, repo, tmp_path, diff)
    assert '+name = "other"' in shown_diff, shown_diff

# -- the global registry, declared by a command (AC-415, AC-416, AC-417) -----------------------------------------

LEXICON = "docs/lexicon.md"
ROWED = "| Name | Aliases | Meaning |\n|---|---|---|\n| Ledger | | The record of numbers. |\n"
NEW_TABLE = "| Name | Aliases | Meaning |\n|---|---|---|\n"
"""The declaring file AC-415 says `--global` creates when it is absent."""
GLOBAL_NEXT = "declare one: tessr setup declare docs/lexicon.md --global"
"""AC-417's `next:` of a refusal that needs a global registry the project lacks."""


def global_table(key: str = "lexicon", prefix: str = "TERM", title: str = "Lexicon", path: str = LEXICON,
                 column: str = "Name", aliases: str | None = "Aliases") -> dict:
    rows = {"on": "table", "column": column, **({"aliases": aliases} if aliases is not None else {})}
    return {"key": key, "prefix": prefix, "title": title, "files": [path], "rows": rows}


def declared_global(repo: Path) -> dict | None:
    return tomllib.loads((repo / CONFIG).read_text("utf-8")).get("global")


def test_ac415_global_creates_the_file_appends_the_tables_and_its_next_lands_then_a_name_binds_term_1(world, tmp_path):
    """AC-415: with no such file, `--global` creates it holding the new table, appends `[global]` and `[global.rows]`
    with the defaults; its `next:`, run as printed, lands the configuration, after which `tessr mint lexicon
    "Ledger"` names the command that starts the Ledger, then binds the global registry's first number."""
    repo = project(world, tmp_path)
    before = (repo / CONFIG).read_text("utf-8")
    result = declare(world, repo, tmp_path, LEXICON, "--global")
    assert result.code == 0 and result.err == "", shown(result)
    assert (repo / LEXICON).read_text("utf-8") == NEW_TABLE, (repo / LEXICON).read_text("utf-8")
    after = (repo / CONFIG).read_text("utf-8")
    assert after.startswith(before) and declared_global(repo) == global_table(), after
    lines = result.out.splitlines()
    assert lines[0] == ('declared the global registry lexicon over docs/lexicon.md: prefix TERM, title "Lexicon", '
                        "names column Name, aliases column Aliases"), shown(result)
    next_line = lines[-1].removeprefix("next: ")
    assert next_line == ('git add .tessera/registries.toml docs/lexicon.md && git commit -m "Declare the global '
                         'registry" && git push origin main'), shown(result)
    run_next(world, repo, tmp_path, next_line)
    clean(world, repo)
    alone = run_bounded([sys.executable, "-m", "tessr", "mint", "lexicon", "Ledger"], cwd=repo, env=world.env,
                        capture_output=True, encoding="utf-8", input="")
    assert alone.returncode == 1 and "error[E-ALLOC-ABSENT]" in alone.stderr, alone.stdout + alone.stderr
    assert alone.stderr.rstrip().endswith("at a terminal: tessr setup converge"), alone.stderr
    world.first_ledgers(repo, "lexicon")
    minted = world.tessr(repo, "mint", "lexicon", "Ledger", env=shim(tmp_path))
    assert minted.code == 0 and minted.out.startswith("TERM" + "-1\t"), shown(minted)


def test_a_validation_starts_the_global_ledger_with_the_rows_then_the_drafted_name(world, tmp_path):
    # refs: AC-479
    from support.question import at_a_console
    repo = project(world, tmp_path, files={LEXICON: ROWED + "| Registry | | A folder of numbered documents. |\n"})
    assert declare(world, repo, tmp_path, LEXICON, "--global").code == 0
    world.commit_all(repo, "the global registry")
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "fetch", "-q", "origin")
    config = repo / CONFIG
    write_lf(config, config.read_text("utf-8") + '\n[policy]\ndraft = "all"\n')
    world.commit_all(repo, "every act drafted")
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "fetch", "-q", "origin")
    world.git(repo, "switch", "-qc", "topic")
    minted = world.tessr(repo, "mint", "lexicon", "Citation")
    assert minted.code == 0, shown(minted)
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
    world.commit_all(repo, "a drafted name")
    planned = world.tessr(repo, "draft", "stop", "--plan")
    assert planned.code == 0, shown(planned)
    digest = re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1]
    stopped = at_a_console(world, repo, "draft", "stop", "--digest", digest, typed="y\n")
    assert stopped.code == 0, shown(stopped)
    for number, name in enumerate(("Ledger", "Registry", "Citation"), 1):
        brief = world.tessr(repo, "brief", f"TERM-{number}")
        assert brief.code == 0 and name in brief.out, shown(brief)


@pytest.mark.parametrize("files", [{LEXICON: ROWED}, None], ids=["a-row", "no-row"])
def test_a_global_declaration_in_a_clone_with_no_hook_ends_on_init(world, tmp_path, files):
    # refs: AC-415
    repo = project(world, tmp_path, files=files)
    for name in ("pre-commit", "pre-merge-commit", "commit-msg"):
        (repo / ".git/hooks" / name).unlink(missing_ok=True)
    line = last_line(declare(world, repo, tmp_path, LEXICON, "--global"))
    assert line.endswith(f"&& {PUSH} && tessr init"), line


@pytest.mark.parametrize("drafting", [False, True], ids=["granting", "drafting"])
def test_a_global_declaration_over_a_file_with_a_row_starts_its_ledger_which_binds_it(world, tmp_path, drafting):
    # refs: AC-415
    """In a tree that drafts, the validation starts the Ledger, so the line ends on the landing."""
    repo = project(world, tmp_path, files={LEXICON: ROWED})
    if drafting:
        world.git(repo, "switch", "-q", "-c", "topic")
        started = world.tessr(repo, "draft", "start")
        assert started.code == 0, shown(started)
    line = last_line(declare(world, repo, tmp_path, LEXICON, "--global"))
    assert "tessr adopt" not in line, line
    if drafting:
        assert "tessr setup converge" not in line and "tessr init" not in line and "git commit" in line, line
        return
    assert line.endswith(f"&& {PUSH} && tessr setup converge"), line
    run_next(world, repo, tmp_path, line.removeprefix("next: "))
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
    bound = world.tessr(repo, "resolve", "TERM" + "-1", "--json")
    assert bound.code == 0 and bound.json()["state"] == "bound", shown(bound)


ONCE_INIT = "; then, once adopted: tessr init"
"""The clause a declaration's `next:` ends with where no hook runs the gate (ADR-26.2.24.7's rule 1)."""
"""A declaring file holding one row, whose name the declaration's `next:` adopts."""


def test_a_global_declaration_with_no_hook_plans_the_adoption_then_names_init_in_a_clause_of_its_own(world, tmp_path):
    """ADR-26.2.24.7's rule 1: with no hook running the gate, the global declaration of a file holding a row ends on
    the plan of its adoption, then `; then, once adopted: tessr init`; with no row, on `tessr init` itself."""
    repo = project(world, tmp_path)
    (repo / ".git/hooks/pre-commit").unlink()
    write_lf(repo / LEXICON, ROWED)
    world.commit_all(repo, "a lexicon")
    world.git(repo, "push", "-q", "origin", "main")
    result = declare(world, repo, tmp_path, LEXICON, "--global")
    assert result.code == 0, shown(result)
    assert last_line(result) == (f'next: git add .tessera/registries.toml && git commit -m "Declare the global registry" '
                                 f"&& {PUSH} && tessr setup converge && tessr adopt {LEXICON} --plan{ONCE_INIT}"), shown(result)
    world.git(repo, "checkout", "-q", "--", CONFIG)
    write_lf(repo / LEXICON, NEW_TABLE)
    world.commit_all(repo, "an empty lexicon")
    world.git(repo, "push", "-q", "origin", "main")
    empty = declare(world, repo, tmp_path, LEXICON, "--global")
    assert last_line(empty) == (f'next: git add .tessera/registries.toml && git commit -m "Declare the global registry" '
                                f"&& {PUSH} && tessr init"), shown(empty)


def test_a_landing_off_the_default_branch_with_nothing_after_it_ends_on_its_words(world, tmp_path):
    """ADR-26.2.24.7's rule 3: a landing on another branch that ends the line is a clause of words that does not open
    with `then`, here the global declaration of a declaring file holding no row, its hook Tessera's."""
    repo = project(world, tmp_path)
    world.git(repo, "switch", "-q", "-c", "topic")
    result = declare(world, repo, tmp_path, LEXICON, "--global")
    assert result.code == 0, shown(result)
    assert last_line(result) == (f'next: git add .tessera/registries.toml {LEXICON} && git commit -m "Declare the global '
                                 'registry"; land that commit on main (merge or pull request)'), shown(result)


def test_a_declaration_committed_off_the_default_branch_with_no_hook_names_init_after_the_plan(world, tmp_path):
    """ADR-26.2.24.7's rule 1: the declaration already committed on another branch, with no hook running the gate, is
    refused `E-DECLARE-KNOWN`, its `next:` the landing, the plan, then `tessr init` in a clause of its own."""
    repo = project(world, tmp_path)
    (repo / ".git/hooks/pre-commit").unlink()
    world.git(repo, "switch", "-q", "-c", "topic")
    assert declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC").code == 0
    run_next(world, repo, tmp_path, COMMIT)
    again = declare(world, repo, tmp_path, "docs/specs", "--prefix", "SPEC")
    assert refused(again, "E-DECLARE-KNOWN") == (f"land the commit of {CONFIG} on main (merge or pull request), and "
                                                 f"adopt its documents: tessr setup converge && tessr adopt docs/specs --plan{ONCE_INIT}"), \
        shown(again)


def test_ac415_key_prefix_and_title_are_written_as_given(world, tmp_path):
    """AC-415: `--key names --prefix NAME --title Names` writes those values."""
    repo = project(world, tmp_path)
    result = declare(world, repo, tmp_path, LEXICON, "--global", "--key", "names", "--prefix", "NAME", "--title", "Names")
    assert result.code == 0, shown(result)
    assert declared_global(repo) == global_table("names", "NAME", "Names"), (repo / CONFIG).read_text("utf-8")


@pytest.mark.parametrize("table, argv, column, aliases", [
    ("| Term | Meaning |\n|---|---|\n| Widget | A part. |\n", (), "Term", None),
    ("| Word | Aliases | Meaning |\n|---|---|---|\n", ("--column", "Word"), "Word", "Aliases"),
    ("| Name | Meaning |\n|---|---|\n", (), "Name", None),
], ids=["Term, no aliases", "--column Word", "Name, no aliases"])
def test_ac415_the_column_is_read_from_the_files_first_table(world, tmp_path, table, argv, column, aliases):
    """AC-415: on a file whose first table's header is `| Term | Meaning |`, `column = "Term"` and no `aliases`; with
    `--column Word` on a table holding a `Word` cell, `column = "Word"`. An existing file is left as it is."""
    repo = project(world, tmp_path, files={LEXICON: table})
    result = declare(world, repo, tmp_path, LEXICON, "--global", *argv)
    assert result.code == 0, shown(result)
    assert declared_global(repo) == global_table(column=column, aliases=aliases), (repo / CONFIG).read_text("utf-8")
    assert (repo / LEXICON).read_text("utf-8") == table, "the declaration rewrote an existing declaring file"


def test_ac415_plan_prints_the_tables_and_the_file_and_writes_nothing(world, tmp_path):
    """AC-415: `--plan` prints the tables and the file it would write, and `git status --porcelain` is the same
    before and after."""
    repo = project(world, tmp_path)
    before = world.git(repo, "status", "--porcelain", "--untracked-files=all")
    state = tree_state(world, repo)
    result = declare(world, repo, tmp_path, LEXICON, "--global", "--plan")
    assert result.code == 0, shown(result)
    assert world.git(repo, "status", "--porcelain", "--untracked-files=all") == before and \
        tree_state(world, repo) == state, "the plan wrote"
    assert "+[global]" in result.out.splitlines() and "+[global.rows]" in result.out.splitlines(), shown(result)
    at = result.out.splitlines().index("would create docs/lexicon.md:")
    assert result.out.splitlines()[at + 1:at + 3] == NEW_TABLE.splitlines(), shown(result)
    assert "next:" not in result.out, shown(result)


def test_ac416_a_file_with_no_declaring_column_is_refused_naming_the_header_and_column(world, tmp_path):
    """AC-416: an existing `docs/glossary.md` whose tables hold neither `Name` nor `Term` is refused `E-DECLARE-PATH`,
    its `next:` naming the header to add and `--column`; nothing is written."""
    repo = project(world, tmp_path, files={"docs/glossary.md": "| Word | Meaning |\n|---|---|\n| Widget | A part. |\n"})
    before = tree_state(world, repo)
    result = declare(world, repo, tmp_path, "docs/glossary.md", "--global")
    next_line = refused(result, "E-DECLARE-PATH")
    assert "| Name | Aliases | Meaning |" in next_line and "--column" in next_line, shown(result)
    assert ("expected a first table whose header holds the cell Name or Term, found the header Word | Meaning."
            in result.err), shown(result)
    assert tree_state(world, repo) == before, "a refused declaration wrote"


def test_ac416_a_name_column_in_a_later_table_alone_is_no_declaring_column(world, tmp_path):
    """AC-416, ADR-32.2.12: without `--column`, the names column is read from the file's first table alone: a `Name`
    cell in its second table is refused `E-DECLARE-PATH`, writing nothing."""
    text = "| Word | Meaning |\n|---|---|\n| Widget | A part. |\n\nText.\n\n| Name | Meaning |\n|---|---|\n"
    repo = project(world, tmp_path, files={"docs/glossary.md": text})
    before = tree_state(world, repo)
    refused(declare(world, repo, tmp_path, "docs/glossary.md", "--global"), "E-DECLARE-PATH")
    assert tree_state(world, repo) == before, "a refused declaration wrote"


def test_ac416_a_global_registry_declared_or_a_taken_prefix_is_refused_writing_nothing(world, tmp_path):
    """AC-416: `[global]` declared on the default branch, or only in the working tree, and `--prefix ADR` where a
    registry declares `ADR`, each exit 1 with `E-DECLARE-TAKEN`, writing or creating no file."""
    repo = project(world, tmp_path)
    taken = declare(world, repo, tmp_path, LEXICON, "--global", "--prefix", "ADR")
    before = tree_state(world, repo)
    refused(taken, "E-DECLARE-TAKEN")
    assert not (repo / LEXICON).exists(), "a refused declaration created the file"
    done = declare(world, repo, tmp_path, LEXICON, "--global")
    assert done.code == 0, shown(done)
    in_tree = tree_state(world, repo)
    again = declare(world, repo, tmp_path, "docs/other.md", "--global")
    refused(again, "E-DECLARE-TAKEN")
    assert tree_state(world, repo) == in_tree and not (repo / "docs/other.md").exists(), "a refusal wrote"
    run_next(world, repo, tmp_path, done.out.splitlines()[-1].removeprefix("next: "))
    landed = tree_state(world, repo)
    on_default = declare(world, repo, tmp_path, "docs/other.md", "--global")
    refused(on_default, "E-DECLARE-TAKEN")
    assert "the default branch already declares the global registry lexicon" in on_default.err, shown(on_default)
    assert tree_state(world, repo) == landed and before != landed, "a refusal wrote"


@pytest.mark.parametrize("option", ["--debt", "--fix", "--history", "--exclude"])
def test_adr26_2_25_3_global_refuses_a_debt_option_before_writing_anything(world, tmp_path, option):
    """ADR-26.2.25.3: `setup declare <file> --global` takes no debt option: given one, it is refused `E-CLI-USAGE`,
    its `next:` the command without it, and no file is written or created."""
    repo = project(world, tmp_path)
    before = tree_state(world, repo)
    result = declare(world, repo, tmp_path, LEXICON, "--global", "--key", "names", option, "docs/adr")
    assert refused(result, "E-CLI-USAGE") == "drop them: tessr setup declare docs/lexicon.md --global --key names", \
        shown(result)
    assert f"found {option} docs/adr." in result.err, shown(result)
    assert tree_state(world, repo) == before and not (repo / LEXICON).exists(), "a refused declaration wrote"


NO_CONFIGURATION = ("tessr: error[E-CONFIG-SOURCE]: docs/lexicon.md: a Global registry is declared into a "
                    "configuration that declares a Registry, and none exists here; expected .tessera/registries.toml "
                    "declaring a Registry, on the default branch or in your working tree, found none.\n"
                    "  next: declare a registry first: tessr setup declare <folder> --prefix <PREFIX>; then the "
                    "global registry: tessr setup declare docs/lexicon.md --global --key names\n")
"""AC-416's refusal of `--global` in a clone whose default branch and working tree hold no configuration."""


@pytest.mark.parametrize("plan", [False, True], ids=["act", "plan"])
def test_ac416_global_with_no_configuration_is_refused_and_its_next_declares_a_folder_then_names(world, tmp_path,
                                                                                               plan):
    """AC-416: in a clone of a remote whose default branch and working tree hold no configuration, `setup declare
    docs/lexicon.md --global --key names`, `--plan` included, exits 1 with `E-CONFIG-SOURCE` at the file and the
    `next:` that declares a folder first, writing nothing; that `next:` run as printed, its placeholders filled, on a
    repository whose one folder of documents `init` neither recognises nor finds numbered, leaves a configuration
    declaring `notes` and the Global registry `names`."""
    remote = world.bare("acme.git")
    seed = world.repo("acme-seed")
    (seed / "notes").mkdir(parents=True)
    write_lf(seed / "notes/weekly.md", "# Weekly\n")
    world.commit_all(seed, "a decision")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    repo = world.clone(remote, "acme")
    before = tree_state(world, repo)
    result = declare(world, repo, tmp_path, LEXICON, "--global", "--key", "names", *(["--plan"] if plan else []))
    assert (result.code, result.out, result.err) == (1, "", NO_CONFIGURATION), shown(result)
    assert tree_state(world, repo) == before, "a refused declaration wrote"
    first, second = NO_CONFIGURATION.splitlines()[1].removeprefix("  next: declare a registry first: ").split(
        "; then the global registry: ")
    run_next(world, repo, tmp_path, first.replace("<folder>", "notes").replace("<PREFIX>", "NOTE"))
    run_next(world, repo, tmp_path, second)
    declared = tomllib.loads((repo / CONFIG).read_text("utf-8"))
    assert "notes" in declared["registries"] and declared["global"]["key"] == "names", declared


def test_ac417_a_name_with_no_global_registry_names_its_declaration_which_runs(world, tmp_path):
    """AC-417: `tessr mint lexicon "Ledger"` and `tessr mint adr "Title" --alias "Other"` exit 1 with
    `E-MINT-REGISTRY` and the `next:` that declares one; that `next:`, run as printed, exits 0."""
    repo = project(world, tmp_path)
    for argv in (("lexicon", "Ledger"), ("adr", "Title", "--alias", "Other")):
        result = world.tessr(repo, "mint", *argv, env=shim(tmp_path))
        assert refused(result, "E-MINT-REGISTRY") == GLOBAL_NEXT, shown(result)
    run_next(world, repo, tmp_path, GLOBAL_NEXT.removeprefix("declare one: "))
    assert declared_global(repo) == global_table(), (repo / CONFIG).read_text("utf-8")


@pytest.mark.parametrize("key", ["ard", "ADR"])
def test_ac417_a_key_typed_for_a_declared_one_names_its_command_never_a_global_registry(world, tmp_path, key):
    """AC-417: with `adr` declared and no global registry, `tessr mint ard "Title"`, two letters swapped, and `tessr
    mint ADR "Title"`, the declared prefix written as a key, are typos first: `E-MINT-REGISTRY`, the `did you mean:`
    and the `next:` naming `tessr mint adr "Title"`, never the declaration of a global registry."""
    repo = project(world, tmp_path)
    result = world.tessr(repo, "mint", key, "Title", env=shim(tmp_path))
    assert refused(result, "E-MINT-REGISTRY").endswith('tessr mint adr "Title"'), shown(result)
    assert '  did you mean: tessr mint adr "Title"' in result.err.splitlines(), shown(result)
    assert "--global" not in result.err, shown(result)


def test_ac417_with_a_global_registry_declared_an_undeclared_key_names_no_global_declaration(world, tmp_path):
    repo = project(world, tmp_path)
    run_next(world, repo, tmp_path, "tessr setup declare docs/glossary.md --global --key names --prefix NAME "
                                    "--title Names")
    run_next(world, repo, tmp_path, "git add .tessera docs/glossary.md && git commit -q -m \"Declare names\" && "
                                    "git push -q origin main")
    result = world.tessr(repo, "mint", "lexicon", "Ledger", env=shim(tmp_path))
    assert "--global" not in refused(result, "E-MINT-REGISTRY"), shown(result)
