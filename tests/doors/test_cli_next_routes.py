"""No `next:` leads to a refusal, or to a final act where a way back exists. Each case prints its `next:`,
judges it as printed by AC-39's rules (`support.paste.paste_defects`), runs the command it names through a POSIX
shell with this build's `tessr` first on the PATH (`run`), and reaches a passing state or a plan.

Every case but the hook's runs on a remote of its own (`two_registries`): `main` declares the directory Registries
`adr` (DOC-1) and `notes` (NOTE-1), converged, cloned as A."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from support.check import shim
from support.paste import paste_defects, printed_nexts
from support.regressed import rejoined
from support.restore import HEADER, LEXICON, NAMES_REGISTRIES
from support.view import ok
from support.world import run_bounded, write_lf
from tessr.foundation.wire import INSTALL_LINE

TWO = """\
schema = 15

[project]
name = "two"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/doc"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
DOCS = {"docs/doc/DOC-1.md": "# DOC-1 — One\n\nBody.\n", "docs/notes/NOTE-1.md": "# NOTE-1 — One\n\nBody.\n"}


def two_registries(world) -> tuple[Path, Path]:
    """The remote and clone A, `adr` and `notes` converged."""
    remote = world.seeded_remote(TWO, DOCS)
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    return remote, a


def run(world, repo: Path, line: str, tmp_path: Path, code: int = 0) -> subprocess.CompletedProcess:
    """`line`, a command a `next:` names, run as a reader pastes it, through `sh` in `repo`, this build's `tessr` first
    on the PATH; its exit must be `code`."""
    ran = run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == code, f"{line}: exit {ran.returncode}\nstdout:\n{ran.stdout}\nstderr:\n{ran.stderr}"
    return ran


def pasted(text: str) -> str:
    """`text`, a `next:` as printed, judged by AC-39's rules: it must paste."""
    assert paste_defects(text) == [], f"the next: does not paste: {text}\n{paste_defects(text)}"
    return text


def nexts(result) -> list[str]:
    """Every `next:` a command printed on either stream, in order."""
    return printed_nexts(result.out + result.err)


def after(text: str, lead: str) -> str:
    """The command `text` names after the words `lead` and `: `, up to the end of its clause (`; `) or of the line."""
    assert lead + ": " in text, f"no {lead!r} in: {text}"
    return text.split(lead + ": ", 1)[1].split("; ", 1)[0]


def test_a_removed_registry_with_a_live_row_names_its_restore_then_two_landings_and_each_step_passes(world,
                                                                                                         tmp_path):
    _, a = two_registries(world)
    toml = (a / ".tessera/registries.toml").read_text("utf-8")
    write_lf(a / ".tessera/registries.toml", toml[:toml.index("[registries.notes]")] + toml[toml.index("[allocator]"):])
    world.git(a, "rm", "-rq", "docs/notes")
    world.git(a, "add", "-A")
    refused = world.tessr(a, "check", "--tree", "staged")
    [line] = [text for text in nexts(refused) if "[registries.notes]" in text]
    assert pasted(line) == (
        "restore [registries.notes] in .tessera/registries.toml, which keeps NOTE-1; to remove notes instead, first "
        "end each active Entry on a branch that still declares it: tessr retire NOTE-1 --force; land that branch, "
        "then record it: tessr sync; once it is recorded, remove [registries.notes]"), refused.out + refused.err
    world.git(a, "reset", "-q", "--hard", "HEAD")
    run(world, a, after(line, "declares it"), tmp_path)
    world.git(a, "add", "-A")
    ok(world.tessr(a, "check", "--tree", "staged"), "the retirement, drafted on a branch that still declares notes")
    world.git(a, "commit", "-q", "-m", "retire NOTE-1")
    world.git(a, "push", "-q", "origin", "HEAD:main")
    run(world, a, after(line, "then record it"), tmp_path)
    world.git(a, "add", "-A")
    world.git(a, "commit", "-q", "-m", "recorded")
    write_lf(a / ".tessera/registries.toml", toml[:toml.index("[registries.notes]")] + toml[toml.index("[allocator]"):])
    world.git(a, "rm", "-rq", "docs/notes")
    world.git(a, "add", "-A")
    ok(world.tessr(a, "check", "--tree", "staged"), "the removal, once NOTE-1's retirement is recorded")


def test_a_deleted_document_the_default_branch_binds_offers_its_drafted_retirement_and_it_passes(world,
                                                                                                         tmp_path):
    _, a = two_registries(world)
    world.git(a, "checkout", "-q", "-b", "drop")
    world.git(a, "rm", "-q", "docs/doc/DOC-1.md")
    refused = world.tessr(a, "check", "--tree", "staged")
    [line] = [text for text in nexts(refused) if "DOC-1" in text]
    assert pasted(line).endswith("to end it, drafted, if it is superseded: tessr retire DOC-1 --by <its successor>; if "
                                 "it is withdrawn for good: tessr retire DOC-1 --force"), line
    run(world, a, after(line, "withdrawn for good"), tmp_path)
    world.git(a, "add", "-A")
    passed = ok(world.tessr(a, "check", "--tree", "staged"), "the deletion with its drafted retirement")
    assert "notice[draft]" in passed.out + passed.err, passed.out + passed.err


def changed(result) -> dict[str, list[str]]:
    """What the configuration line of `result` says the tree changes."""
    configuration = result.json()["configuration"]
    return {verb: configuration[verb] for verb in ("declares", "redeclares", "edits", "removes", "relocates", "reforms",
                                                   "changes", "loosens") if configuration.get(verb)}


def test_a_branch_behind_the_default_branchs_relocation_is_judged_alone_and_the_merge_passes(world, tmp_path):
    # refs: ADR-8.2, AC-draft-2b4b1f-1
    _, a = two_registries(world)
    world.git(a, "checkout", "-q", "-b", "behind")
    world.git(a, "checkout", "-q", "main")
    world.git(a, "mv", "docs/notes", "docs/n2")
    toml = a / ".tessera/registries.toml"
    write_lf(toml, toml.read_text("utf-8").replace('path = "docs/notes"', 'path = "docs/n2"'))
    world.git(a, "commit", "-qam", "relocate notes")
    world.git(a, "push", "-q", "origin", "main")
    ok(world.tessr(a, "setup", "converge"), "converge the relocation")
    world.git(a, "checkout", "-q", "behind")
    write_lf(toml, toml.read_text("utf-8").replace('title = "Decisions"', 'title = "Choices"'))
    edits = {"edits": ["adr"]}
    assert changed(ok(world.tessr(a, "check", "--json"), "the title, on the branch's own base")) == edits
    world.git(a, "commit", "-qam", "retitle adr")
    run(world, a, "git merge -q --no-edit origin/main", tmp_path)
    assert changed(ok(world.tessr(a, "check", "--json"), "the branch, merged, changes the title alone")) == edits


def test_a_branch_behind_the_default_branch_relocates_and_retitles_in_one_commit(world, tmp_path):
    # refs: ADR-8.2, AC-125
    _, a = two_registries(world)
    world.git(a, "checkout", "-q", "-b", "own")
    world.git(a, "checkout", "-q", "main")
    write_lf(a / "docs/doc/DOC-1.md", "# DOC-1 — One\n\nBody, edited.\n")
    world.git(a, "commit", "-qam", "edit DOC-1")
    world.git(a, "push", "-q", "origin", "main")
    world.git(a, "checkout", "-q", "own")
    world.git(a, "mv", "docs/notes", "docs/n2")
    toml = a / ".tessera/registries.toml"
    write_lf(toml, toml.read_text("utf-8").replace('path = "docs/notes"', 'path = "docs/n2"')
             .replace('title = "Decisions"', 'title = "Choices"'))
    both = {"edits": ["adr"], "relocates": ["notes"]}
    assert changed(ok(world.tessr(a, "check", "--json"), "both, on the branch's own base")) == both
    world.git(a, "commit", "-qam", "relocate notes, retitle adr")
    run(world, a, "git merge -q --no-edit origin/main", tmp_path)
    assert changed(ok(world.tessr(a, "check", "--json"), "the branch, merged")) == both


def test_a_released_names_brief_reads_the_entry_it_named(world, tmp_path):
    remote = world.seeded_remote(NAMES_REGISTRIES, {LEXICON: HEADER, "docs/decisions/DEC-1.md": "# DEC-1 — One\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    ok(world.tessr(a, "mint", "lexicon", "Gate"), "mint Gate")
    ok(world.tessr(a, "mint", "lexicon", "Fence"), "mint Fence")
    world.commit_all(a, "two names")
    world.git(a, "push", "-q", "origin", "HEAD:main")
    write_lf(a / LEXICON, HEADER + "| Gate | |\n")
    ok(world.tessr(a, "retire", "LEX-2", "--force", "--release", "--now"), "release Fence")
    world.commit_all(a, "release Fence")
    world.git(a, "push", "-q", "origin", "HEAD:main")
    refused = world.tessr(a, "brief", "Fence")
    assert refused.code == 1, refused.out + refused.err
    [line] = nexts(refused)
    assert pasted(line) == "read the Entry it named: tessr brief LEX-2", line
    shown = run(world, a, after(line, "read the Entry it named"), tmp_path)
    assert "LEX-2" in shown.stdout, shown.stdout


def test_a_global_registry_ledger_of_another_history_names_its_reset_and_it_plans(world, tmp_path):
    remote = world.seeded_remote(NAMES_REGISTRIES, {LEXICON: HEADER, "docs/decisions/DEC-1.md": "# DEC-1 — One\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    ok(world.tessr(a, "mint", "lexicon", "Gate"), "mint Gate")
    world.commit_all(a, "a name")
    world.git(a, "push", "-q", "origin", "HEAD:main")
    world.git(remote, "update-ref", "-d", "refs/tessera/alloc/lexicon")
    b = world.clone(remote, "b")
    world.first_ledgers(b, "lexicon")  # started again from its rows, on a later word
    refused = world.tessr(a, "system", "fetch")
    assert refused.code == 1 and "error[E-ALLOC-REGRESSION]" in refused.out + refused.err, refused.out + refused.err
    [line] = nexts(refused)
    assert pasted(line) == rejoined("lexicon"), line
    plan = json.loads(run(world, a, "tessr ledger reset lexicon --plan --json", tmp_path).stdout)
    assert plan["digest"], plan


def test_a_local_ledger_of_another_history_names_the_reset_that_joins_both_and_it_plans(world, tmp_path):
    remote, a = two_registries(world)
    c = world.clone(remote, "c")
    ok(world.tessr(c, "system", "fetch"), "fetch in C")
    ok(world.tessr(a, "mint", "adr", "Two"), "mint DOC-2 in A")
    mine = world.git(a, "rev-parse", "refs/tessera/fetched/origin/adr")
    world.git(remote, "update-ref", "-d", "refs/tessera/alloc/adr")
    d = world.clone(remote, "d")
    world.first_ledgers(d, "adr")  # started again, on a later word
    ok(world.tessr(d, "mint", "adr", "Other"), "mint another DOC-2 in D")
    world.git(c, "fetch", "-q", str(a), f"+{mine}:refs/tessera/alloc/adr")
    refused = world.tessr(c, "setup", "converge")
    assert refused.code == 1 and "error[E-ALLOC-PUBLISH]" in refused.out + refused.err, refused.out + refused.err
    [line] = nexts(refused)
    assert pasted(line) == f"the reset's plan joins both histories: tessr ledger reset adr --plan --include {mine}"
    plan = json.loads(run(world, c, f"{after(line, 'joins both histories')} --json", tmp_path).stdout)
    assert plan["digest"], plan


def test_a_renamed_remote_is_named_for_its_rename_and_the_rename_passes(world, tmp_path):
    remote, _ = two_registries(world)
    b = world.clone(remote, "b")
    world.git(b, "remote", "rename", "origin", "upstream")
    for argv in (("mint", "adr", "Two"), ("check",)):
        refused = world.tessr(b, *argv)
        assert refused.code == 1, refused.out + refused.err
        [line] = [text for text in nexts(refused) if "rename" in text]
        assert pasted(line) == ("this clone names its remote upstream, and the configuration names it origin: git "
                                "remote rename upstream origin"), (argv, line)
    run(world, b, after(line, "names it origin"), tmp_path)
    ok(world.tessr(b, "check"), "check, once the remote bears the configuration's name")


def test_a_tree_behind_a_landed_clear_is_told_to_take_it_and_the_merge_passes(world, tmp_path):
    remote, a = two_registries(world)
    c = world.clone(remote, "c")
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "plan the clear").json()
    ok(world.tessr(a, "setup", "clear", "--confirm", "two", "--digest", plan["digest"]), "clear")
    world.git(a, "commit", "-q", "-m", "Clear Tessera")
    world.git(a, "push", "-q", "origin", "main")
    world.git(c, "fetch", "-q", "origin")
    cleared = world.git(c, "rev-parse", "origin/main")
    for argv in (("check",), ("status",)):
        answer = world.tessr(c, *argv)
        said = answer.out + answer.err
        assert "declares the first one" not in said, f"{argv}: {said}"
        [line] = [text for text in nexts(answer) if "cleared Tessera" in text]
        assert pasted(line).startswith(f"the default branch cleared Tessera at {cleared[:12]}: take the clear: git "
                                       "merge origin/main; to install Tessera again instead: "), (argv, line)
    run(world, c, f"{after(line, 'take the clear')} -q", tmp_path)
    assert not (c / ".tessera/registries.toml").exists(), "the merge took the clear"


def test_a_clear_that_stages_nothing_names_no_commit(world, tmp_path):
    remote, a = two_registries(world)
    c = world.clone(remote, "c")
    ok(world.tessr(c, "system", "fetch"), "fetch in C")
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "plan the clear").json()
    ok(world.tessr(a, "setup", "clear", "--confirm", "two", "--digest", plan["digest"]), "clear")
    world.git(a, "commit", "-q", "-m", "Clear Tessera")
    world.git(a, "push", "-q", "origin", "main")
    world.git(c, "pull", "-q")
    plan = ok(world.tessr(c, "setup", "clear", "--plan", "--json"), "plan C's clear").json()
    project = plan["project"]
    cleared = ok(world.tessr(c, "setup", "clear", "--confirm", project, "--digest", plan["digest"]), "C's clear")
    assert world.git(c, "diff", "--cached", "--name-only") == "", "C's clear staged a path"
    assert nexts(cleared) == [] and "git commit" not in cleared.out + cleared.err, cleared.out + cleared.err


def test_an_unknown_option_names_the_help_and_it_runs(world, tmp_path):
    _, a = two_registries(world)
    refused = world.tessr(a, "mint", "adr", "-plan")
    [line] = nexts(refused)
    assert pasted(line) == "write -- before an operand that starts with -; to list the options: tessr mint --help"
    run(world, a, after(line, "to list the options"), tmp_path)


def test_an_unreachable_remote_names_ls_remote_then_the_command_and_both_run_once_it_answers(world,
                                                                                                    tmp_path):
    remote, a = two_registries(world)
    away = remote.with_name(remote.name + ".away")
    remote.rename(away)
    refused = world.tessr(a, "system", "fetch")
    away.rename(remote)
    assert refused.code == 2 and "error[E-ALLOC-REMOTE]" in refused.out + refused.err, refused.out + refused.err
    [line] = nexts(refused)
    assert pasted(line) == ("check that this clone reaches the remote: git ls-remote origin; once it answers, run it "
                            "again: tessr system fetch"), line
    run(world, a, after(line, "reaches the remote"), tmp_path)
    run(world, a, after(line, "run it again"), tmp_path)


def test_a_hook_with_no_tessr_on_its_path_refuses_naming_the_install_and_once_installed_the_commit_passes(
        world, tmp_path):
    _, a = two_registries(world)
    ok(world.tessr(a, "setup", "hooks"), "hooks")
    write_lf(a / "notes.md", "Notes.\n")
    world.git(a, "add", "notes.md")
    bare = {**world.env, "PATH": "/usr/bin:/bin"}
    refused = run_bounded(["git", "commit", "-q", "-m", "notes"], cwd=a, env=bare, capture_output=True, encoding="utf-8")
    assert refused.returncode == 1, refused.stderr
    assert refused.stderr.splitlines()[0] == (
        "tessr: error[E-HOOK-TESSR]: pre-commit: this hook runs tessr, which is not on the PATH git gave it, so the "
        "commit is not checked and is refused; expected tessr on PATH, or no Tessera hook in this clone, found the hook "
        "and no tessr."), refused.stderr
    [line] = printed_nexts(refused.stderr)
    assert pasted(line) == INSTALL_LINE, line
    installed = {**world.env, **shim(tmp_path)}
    passed = run_bounded(["git", "commit", "-q", "-m", "notes"], cwd=a, env=installed, capture_output=True,
                         encoding="utf-8")
    assert passed.returncode == 0, passed.stderr
