"""AC-343: a refusal that splits a configuration change (`E-CHECK-DECLARE`, `E-CHECK-RELOCATE`, `E-CHECK-FORM`,
`E-CHECK-BUMP`) names an order that passes and says what landing is where the user stands (ADR-8.2): committed and
pushed to the default branch with a remote, committed in Local mode, merged into it from another branch. Each `next:`
of the remote fixture is followed as printed, and each commit it names passes the commit hook and lands (AC-39)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from support.world import local_repo_with, run_bounded, write_lf

ADR = """\
schema = 14

[project]
name = "split"

[registries.adr]
prefix = "DEC"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""

EXCLUDE = '\n[citations]\nexclude = ["scripts/**"]\n'
NOTES = ('\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n'
         '[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n')
FILES = {"docs/adr/DEC-1.md": "# DEC-1 — First\n\nThe first record.\n",
         "scripts/fixture.py": "# a fixture that names NOTE-9999 on purpose\n"}
NOTE_1 = "# NOTE-1 — First\n\nThe first note.\n"

UNTRACKED = '\n[links]\nuntracked = ["https://example.org/**"]\n'
DECLARE_FIRST = ("commit the declaration of notes alone and push it to origin main, then commit the change to links.untracked "
                 "and push it")
DECLARE_PUSHED = ("land the declaration of notes, already committed: git push origin main; commit the change to "
                  "links.untracked and push it")
DECLARE_BRANCH = "land the declaration of notes alone on main (merge or pull request), then the change to links.untracked"
DECLARE_LOCAL = "commit the declaration of notes alone, then the change to links.untracked"

def configuration(repo: Path, text: str) -> None:
    write_lf(repo / ".tessera/registries.toml", text)


def note(repo: Path) -> None:
    """`docs/notes/NOTE-1.md`, the notes' one document."""
    (repo / "docs/notes").mkdir(parents=True, exist_ok=True)
    write_lf(repo / "docs/notes/NOTE-1.md", NOTE_1)


def remote_text(world, remote: Path, text: str) -> str:
    """`text` as the remote fixture's configuration file holds it: its `[allocator]` table naming origin last."""
    return text + "\n[allocator]\n" + world.git(remote, "show", "main:.tessera/registries.toml").split(
        "\n[allocator]\n", 1)[1]


def refusal(world, repo: Path, *tree: str) -> tuple[int, list[tuple[str, str]], str]:
    """The exit of `check` on `tree` (the working tree by default), its findings' codes and locations, and the `next`
    of its first."""
    result = world.tessr(repo, "check", *tree, "--json")
    errors = result.json()["errors"]
    return result.code, [(error["code"], error["location"]) for error in errors], errors[0]["next"] if errors else ""


def hooked(world, repo: Path) -> subprocess.CompletedProcess:
    """The commit hook on the staged tree, run as git runs it: its output on standard output (UG-7.5)."""
    return run_bounded([sys.executable, "-m", "tessr", "system", "pre-commit"], cwd=repo, env=world.env,
                       capture_output=True, stdin=subprocess.DEVNULL, encoding="utf-8")


def committed(world, repo: Path, *paths: str, message: str) -> None:
    """`paths` staged, the commit hook passed on them, then committed."""
    world.git(repo, "add", *paths)
    hook = hooked(world, repo)
    assert hook.returncode == 0, f"{message}: the commit hook refused it:\n{hook.stdout}\n{hook.stderr}"
    world.git(repo, "commit", "-q", "-m", message)


def remote_clone(world, name: str) -> tuple[Path, Path]:
    remote = world.seeded_remote(ADR, FILES)
    clone = world.clone(remote, name)
    assert world.tessr(clone, "setup", "converge").code == 0
    adopted = world.tessr(clone, "adopt", "docs/adr")
    assert adopted.code == 0, adopted.err
    return remote, clone


def test_ac343_a_declaration_carries_an_exclusion_and_lands_in_one_commit(world):
    """The amended AC-343: a declaration carries the entries it adds to the outcome lists (ADR-8.2), so the pattern it
    adds to `citations.exclude` applies to `scripts/fixture.py`'s `NOTE-9999`, a finding of `notes`, and the one commit
    passes the commit hook and lands."""
    remote, clone = remote_clone(world, "declare")
    configuration(clone, remote_text(world, remote, ADR + EXCLUDE + NOTES))
    note(clone)
    assert refusal(world, clone) == (0, [], "")
    committed(world, clone, "-A", message="Declare the notes, the scripts excluded")
    world.git(clone, "push", "-q", "origin", "main")
    landed = world.tessr(clone, "check", "--tree", "HEAD")
    assert landed.code == 0, landed.out + landed.err


def test_ac343_a_declaration_with_an_untracked_pattern_names_the_declaration_first_and_each_commit_lands(world):
    """The declaration, carrying its exclusion of the scripts, lands first, and `links.untracked` after it; the `next:`
    says `alone` of the first part, as every split refusal's does."""
    remote, clone = remote_clone(world, "declare-untracked")
    mixed = remote_text(world, remote, ADR + EXCLUDE + NOTES + UNTRACKED)
    configuration(clone, mixed)
    note(clone)
    assert refusal(world, clone) == (1, [("E-CHECK-DECLARE", ".tessera/registries.toml")], DECLARE_FIRST)
    printed = world.tessr(clone, "check")
    assert f"  next: {DECLARE_FIRST}" in printed.err.splitlines(), printed.err

    configuration(clone, remote_text(world, remote, ADR + EXCLUDE + NOTES))
    committed(world, clone, "-A", message="Declare the notes")
    configuration(clone, mixed)
    world.git(clone, "add", "-A")
    hook = hooked(world, clone)
    assert hook.returncode == 1 and f"  next: {DECLARE_PUSHED}" in hook.stdout.splitlines(), hook.stdout
    assert refusal(world, clone, "--tree", "staged") == (
        1, [("E-CHECK-DECLARE", ".tessera/registries.toml")], DECLARE_PUSHED)

    world.git(clone, "push", "-q", "origin", "main")
    committed(world, clone, "-A", message="Leave example.org untracked")
    world.git(clone, "push", "-q", "origin", "main")
    landed = world.tessr(clone, "check", "--tree", "HEAD")
    assert landed.code == 0, landed.err
    assert world.git(remote, "rev-parse", "main") == world.git(clone, "rev-parse", "HEAD")


def test_ac343_on_another_branch_landing_is_a_merge(world):
    remote, clone = remote_clone(world, "branch")
    world.git(clone, "checkout", "-q", "-b", "feature")
    configuration(clone, remote_text(world, remote, ADR + EXCLUDE + NOTES + UNTRACKED))
    note(clone)
    assert refusal(world, clone) == (1, [("E-CHECK-DECLARE", ".tessera/registries.toml")], DECLARE_BRANCH)


def test_ac343_in_local_mode_landing_is_a_commit(world):
    repo = local_repo_with(world, FILES, ADR, name="local", adopt=("docs/adr",))
    head, allocator = (repo / ".tessera/registries.toml").read_text("utf-8").split("\n[allocator]\n")
    configuration(repo, f"{head}{EXCLUDE}{NOTES}{UNTRACKED}\n[allocator]\n{allocator}")
    note(repo)
    assert refusal(world, repo) == (1, [("E-CHECK-DECLARE", ".tessera/registries.toml")], DECLARE_LOCAL)
    configuration(repo, f"{head}{EXCLUDE}{NOTES}\n[allocator]\n{allocator}")
    committed(world, repo, "-A", message="Declare the notes")
    configuration(repo, f"{head}{EXCLUDE}{NOTES}{UNTRACKED}\n[allocator]\n{allocator}")
    committed(world, repo, "-A", message="Leave example.org untracked")


def relocated(world, remote: Path, clone: Path, extra: str, name: str) -> None:
    """`adr` relocated to `records/adr` in the working tree, its file renamed to the template it declares, the storage
    table given the keys `extra`."""
    (clone / "records").mkdir()
    world.git(clone, "mv", "docs/adr", "records/adr")
    if name != "DEC-1.md":
        world.git(clone, "mv", "records/adr/DEC-1.md", f"records/adr/{name}")
    text = ADR.replace('path = "docs/adr"', f'path = "records/adr"\n{extra}')
    configuration(clone, remote_text(world, remote, text))


def test_ac343_a_relocation_with_a_storage_exclude_names_the_relocation_first(world):
    remote, clone = remote_clone(world, "relocate")
    relocated(world, remote, clone, 'exclude = ["README.md"]', "DEC-1.md")
    assert refusal(world, clone) == (
        1, [("E-CHECK-RELOCATE", ".tessera/registries.toml")],
        "commit the change to registries.adr.storage.exclude alone and push it to origin main, then commit the "
        "relocation of adr and push it")

    both = (clone / ".tessera/registries.toml").read_text("utf-8")
    configuration(clone, both.replace('path = "records/adr"', 'path = "docs/adr"'))
    world.git(clone, "reset", "-q")
    committed(world, clone, ".tessera/registries.toml", message="Exclude the folder's readme")
    world.git(clone, "push", "-q", "origin", "main")
    configuration(clone, both)
    committed(world, clone, "-A", message="Relocate the records")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "check", "--tree", "HEAD").code == 0


def test_ac343_a_relocation_with_its_file_name_passes_as_one_relocation(world):
    remote, clone = remote_clone(world, "renamed")
    relocated(world, remote, clone, 'file_name = "{n:03}-{title}.md"', "001-first.md")
    code, found, _ = refusal(world, clone)
    assert (code, found) == (0, []), found


def test_ac343_a_form_change_names_its_parts_in_the_same_order_and_words(world):
    remote, clone = remote_clone(world, "form")
    form = ('\n[registries.adr.document]\nkind = "markdown"\n\n[[registries.adr.document.labels]]\non = "heading"\n'
            'shape = "token"\nsyntax = "{label}. "\n')
    configuration(clone, remote_text(world, remote, ADR + form + EXCLUDE))
    assert refusal(world, clone) == (
        1, [("E-CHECK-FORM", ".tessera/registries.toml")],
        "commit the change to citations.exclude alone and push it to origin main, then commit the form change of adr "
        "and push it")

    configuration(clone, remote_text(world, remote, ADR + EXCLUDE))
    committed(world, clone, "-A", message="Exclude the scripts from citations")
    world.git(clone, "push", "-q", "origin", "main")
    configuration(clone, remote_text(world, remote, ADR + form + EXCLUDE))
    committed(world, clone, "-A", message="Label the records' headings")
    world.git(clone, "push", "-q", "origin", "main")


def test_ac343_patterns_added_to_a_storage_exclude_land_first_and_a_removal_does_not():
    """The rule on its own (ADR-8.2): the citation lists, and a Registry's `storage.exclude` that gains a pattern, land
    first; one that loses a pattern, or another storage key, does not."""
    from tessr.citations.check import lands_first

    key = ("registries", "adr", "storage", "exclude")
    assert lands_first("citations.exclude", {}, {}) and lands_first("citations.history", {}, {})
    assert lands_first("registries.adr.storage.exclude", {}, {key: ["README.md"]})
    assert lands_first("registries.adr.storage.exclude", {key: ["a.md"]}, {key: ["a.md", "README.md"]})
    assert not lands_first("registries.adr.storage.exclude", {key: ["a.md", "README.md"]}, {key: ["a.md"]})
    assert not lands_first("registries.adr.storage.exclude", {key: ["a.md"]}, {key: ["b.md"]})
    assert not lands_first("registries.adr.storage.file_name", {}, {("registries", "adr", "storage", "file_name"): "x"})
