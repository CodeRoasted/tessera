"""AC-519 (RUL-200, ADR-26.2.3): before the first landing every `next:` ends on `tessr init`, a declaration's
included, and `init` names the adoption plan while a document of a declared Registry has no number; it grants no
number to a file whose name states none."""

from __future__ import annotations

from pathlib import Path

from support.check import shim
from support.world import run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
SPECS = {"docs/specs/SPEC-1-wire-format.md": "# Wire format\n", "docs/specs/SPEC-2-retry-budget.md": "# Retry budget\n",
         "docs/specs/auth-handshake.md": "# Auth handshake\n"}
COMMIT = 'git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml'
FIRST = f"{COMMIT} && git push origin main && tessr init"
NOT_ADOPTED = ("not adopted: 1 file of docs/specs is not numbered (docs/specs/auth-handshake.md); if it is not a "
               'record, declare candidates = "named"')
ADOPT_NEXT = "next: tessr adopt docs/specs --plan; then, once adopted: tessr init"


def remote_with(world, files: dict[str, str], name: str) -> Path:
    """A bare remote whose default branch `main` holds `files` and a README, and no configuration."""
    seed = world.repo(f"{name}-seed")
    write_lf(seed / "README.md", "# Seed\n")
    for rel, text in files.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    remote = world.bare(f"{name}.git")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return remote


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def pasted(world, repo: Path, tmp_path: Path, line: str):
    """`line` run as one shell command, as a reader pastes it, `tessr` on its PATH as this build."""
    if repo not in world.clones:
        world.clones.append(repo)
    ran = run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, f"{line}: exit {ran.returncode}\nstdout:\n{ran.stdout}\nstderr:\n{ran.stderr}"
    return ran


def last_line(result) -> str:
    return result.out.splitlines()[-1]


def declared_and_landed(world, tmp_path: Path, files: dict[str, str], name: str, *extra: str) -> Path:
    """A clone of a remote holding `files` and no configuration, `docs/specs` declared, its line run as printed."""
    repo = world.clone(remote_with(world, files, name), name)
    declared = world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPEC", *extra)
    assert declared.code == 0 and last_line(declared) == f"next: {FIRST}", shown(declared)
    pasted(world, repo, tmp_path, FIRST)
    return repo


def test_ac519_the_declaration_the_hook_and_init_name_one_order_and_init_names_the_adoption(world, tmp_path):
    repo = world.clone(remote_with(world, SPECS, "specs"), "specs")
    declared = world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPEC")
    assert declared.code == 0 and last_line(declared) == f"next: {FIRST}", shown(declared)
    committed = pasted(world, repo, tmp_path, COMMIT)
    said = (committed.stdout + committed.stderr).splitlines()
    assert said[said.index("tessr: notice[config]: the default branch holds no configuration, and this tree declares "
                           "the first one: land it") + 1] == "  next: git push origin main && tessr init", said
    pasted(world, repo, tmp_path, "git push origin main")
    runs = [world.tessr(repo, "init") for _ in range(3)]
    assert runs[1].out == runs[2].out and runs[0].code == runs[1].code == runs[2].code == 0, shown(runs[2])
    initialised = runs[0]
    lines = initialised.out.splitlines()
    assert "adopted 2 in specs" in lines, shown(initialised)
    assert lines.index(NOT_ADOPTED) > lines.index("adopted 2 in specs"), shown(initialised)
    assert lines[-1] == ADOPT_NEXT, shown(initialised)
    listed = world.tessr(repo, "status", "specs", "--json")
    assert [entry["address"] for entry in listed.json()["entries"]] == ["SPEC-1", "SPEC-2"], listed.out
    assert listed.json()["kind"]["counter"] == 2, listed.out
    answered = world.tessr(repo, "init", "--json").json()
    assert answered["next"] == ADOPT_NEXT.removeprefix("next: "), answered
    converged = next(step["answer"] for step in answered["steps"] if step["step"] == "converge")
    assert converged["unregistered"] == [{"registry": "specs", "path": "docs/specs/auth-handshake.md"}], converged
    adopted = world.tessr(repo, "adopt", "docs/specs")
    assert adopted.code == 0 and adopted.out.startswith("adopted SPEC-3\t"), shown(adopted)
    again = world.tessr(repo, "init")
    assert not any(line.startswith("not adopted:") for line in again.out.splitlines()), shown(again)
    assert last_line(again) == "next: tessr setup agents", shown(again)
    agents = world.tessr(repo, "setup", "agents")
    assert agents.code == 0, shown(agents)
    pasted(world, repo, tmp_path, last_line(agents).removeprefix("next: "))
    done = world.tessr(repo, "init", "--json").json()
    assert done["next"] is None, done
    assert world.tessr(repo, "check", "--tree", "default").code == 0


def test_ac519_an_adoption_before_init_gives_the_ledger_init_would_have_reached(world, tmp_path):
    rows = []
    for name, early in (("init-first", False), ("adopt-first", True)):
        remote = remote_with(world, SPECS, name)
        repo = world.clone(remote, name)
        assert world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPEC").code == 0
        pasted(world, repo, tmp_path, f"{COMMIT} && git push origin main")
        for command in (("adopt", "docs/specs"), ("init",)) if early else (("init",), ("adopt", "docs/specs")):
            ran = world.tessr(repo, *command)
            assert ran.code == 0, f"tessr {' '.join(command)}\n{shown(ran)}"
        text = world.git(remote, "cat-file", "-p", "refs/tessera/alloc/specs:entries")
        rows.append([tuple(line.split("\t")[:3]) for line in text.splitlines() if line])
    assert rows[0] == rows[1] and len(rows[0]) == 3, rows


def test_ac519_with_nothing_left_to_adopt_init_ends_on_the_agents(world, tmp_path):
    numbered = {path: text for path, text in SPECS.items() if "auth" not in path}
    for name, files, extra in (("absent", numbered, ()), ("named", SPECS, ("--candidates", "named"))):
        repo = declared_and_landed(world, tmp_path, files, name, *extra)
        initialised = world.tessr(repo, "init")
        assert initialised.code == 0, shown(initialised)
        assert not any(line.startswith("not adopted:") for line in initialised.out.splitlines()), shown(initialised)
        assert last_line(initialised) == "next: tessr setup agents", shown(initialised)


def test_ac519_two_folders_left_to_adopt_are_named_in_key_order(world, tmp_path):
    repo = world.clone(remote_with(world, {**SPECS, "docs/notes/first-note.md": "# First note\n"}, "two"), "two")
    assert world.tessr(repo, "setup", "declare", "docs/notes", "--prefix", "NOTE").code == 0
    declared = world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPEC")
    assert last_line(declared) == f"next: {FIRST}", shown(declared)
    pasted(world, repo, tmp_path, FIRST)
    initialised = world.tessr(repo, "init")
    named = [line for line in initialised.out.splitlines() if line.startswith("not adopted:")]
    assert [line.split(" of ")[1].split(" ")[0] for line in named] == ["docs/notes", "docs/specs"], shown(initialised)
    assert last_line(initialised) == "next: tessr adopt docs/notes docs/specs --plan; then, once adopted: tessr init", \
        shown(initialised)


def test_ac519_in_local_mode_and_off_the_default_branch_the_declaration_ends_on_the_landing_row(world, tmp_path):
    local = world.repo("local")
    for rel, text in SPECS.items():
        (local / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(local / rel, text)
    world.commit_all(local, "documents")
    declared = world.tessr(local, "setup", "declare", "docs/specs", "--prefix", "SPEC")
    assert last_line(declared) == f"next: {COMMIT} && tessr init", shown(declared)
    repo = world.clone(remote_with(world, SPECS, "branch"), "branch")
    world.git(repo, "switch", "-q", "-c", "feature")
    off = world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPEC")
    assert last_line(off) == (f"next: {COMMIT}; then land that commit on main (merge or pull request), and set up this "
                              "clone: git fetch origin && tessr init"), shown(off)


def test_ac519_once_landed_a_further_declaration_ends_on_its_adoption(world, tmp_path):
    repo = declared_and_landed(world, tmp_path, {**SPECS, "docs/rfcs/0001-one.md": "# One\n"}, "further")
    assert world.tessr(repo, "init").code == 0
    further = world.tessr(repo, "setup", "declare", "docs/rfcs", "--prefix", "RFC")
    assert last_line(further) == f"next: {COMMIT} && git push origin main && tessr setup converge && tessr adopt docs/rfcs --plan", \
        shown(further)
