"""AC-5 convergence, AC-6 never delete, AC-7 determinism, AC-22 adoption in place, and the refusals."""

from __future__ import annotations

import os
from pathlib import Path

from support.question import at_a_console
from support.world import EXAMPLE_REGISTRIES, FETCH_LEDGERS, write_lf

KEYS = ["acceptance", "dec", "design-notes", "roadmap", "rulings", "wip"]


def listing(root: Path) -> list[str]:
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(name for name in dirnames if name != ".git")
        rel = os.path.relpath(dirpath, root)
        out.extend(sorted(os.path.normpath(os.path.join(rel, name)) + "/" for name in dirnames))
        out.extend(sorted(os.path.normpath(os.path.join(rel, name)) for name in filenames))
    return sorted(out)


def test_ac5_convergence_creates_dirs_and_refs_then_nothing(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    result = world.tessr(clone, "setup", "converge", "--json")
    assert result.code == 0, result.err
    actions = result.json()["actions"]
    assert [(a["action"], a["registry"]) for a in actions] == [
        (kind, key) for key in KEYS for kind in ("create-directory", "init-ledger")], actions
    for key in KEYS:
        assert (clone / "docs" / key).is_dir(), f"docs/{key} missing"
    refs = world.remote_refs(remote)
    assert sorted(refs) == [f"refs/tessera/alloc/{key}" for key in KEYS], refs
    for key in KEYS:
        assert world.ledger_file(remote, f"refs/tessera/alloc/{key}", "counter") == "0\n"
        assert world.ledger_file(remote, f"refs/tessera/alloc/{key}", "registry") == f"{key}\n"
    again = world.tessr(clone, "setup", "converge", "--json")
    assert again.code == 0 and again.json()["actions"] == [], again.out
    assert world.git(clone, "status", "--porcelain") == "", "converge must not touch tracked files"


def test_converge_plan_matches_applied_and_changes_nothing(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    plan = world.tessr(clone, "setup", "converge", "--plan", "--json").json()
    assert world.remote_refs(remote) == {}, "plan must not create refs"
    assert not (clone / "docs").exists(), "plan must not create directories"
    applied = world.tessr(clone, "setup", "converge", "--json").json()
    assert plan["actions"] == applied["actions"], f"plan {plan['actions']}\napplied {applied['actions']}"


PLANNED_HEAD = """\
schema = 15

[project]
name = "planned"
"""

PLANNED_ADR_NOTES = """
[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""

PLANNED_TASKS = """
[registries.tasks]
prefix = "{prefix}"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "directory"
path = "docs/tasks"
"""
"""The three registries of AC-5's plan clause, in key order: `adr`, whose folder holds two numbered records before its
Ledger exists; `notes`, with no folder; `tasks`, whose prefix changes once its Ledger exists. No prefix of these is one
this repository declares."""


def test_ac5_the_plan_lists_the_run_line_for_line(world):
    """AC-5's plan clause, on a world taking three kinds of action in five lines: an init-ledger adopting two records,
    a create-directory and an init-ledger adopting none, a create-directory (git keeps no empty folder, so a fresh clone
    lacks `docs/tasks`) and a record-prefix. The run is the one answered `y` at a terminal, whose lines a plan prints after
    the question it would ask (ADR-2.2)."""
    remote = world.seeded_remote(PLANNED_HEAD + PLANNED_TASKS.format(prefix="TSK"))
    author = world.clone(remote, "author")
    assert world.tessr(author, "setup", "converge").code == 0, "the premise: tasks holds a Ledger recording TSK"
    world.write_config(author, PLANNED_HEAD + PLANNED_ADR_NOTES + PLANNED_TASKS.format(prefix="TODO"))
    (author / "docs/adr").mkdir(parents=True)
    for n, title in ((1, "First"), (2, "Second")):
        write_lf(author / f"docs/adr/DEC-{n}.md", f"# DEC-{n} — {title}\n\nBody.\n")
    world.commit_all(author, "declare adr and notes, and the tasks prefix TODO")
    world.git(author, "push", "-q", "origin", "HEAD:main")
    clone = world.clone(remote, "clone")

    plan = world.tessr(clone, "setup", "converge", "--plan")
    assert plan.code == 0, plan.out + plan.err
    planned = plan.out.splitlines()
    configuration = next(index for index, line in enumerate(planned) if line.startswith("configuration: "))
    run = at_a_console(world, clone, "setup", "converge", typed="y\n", terminals="stdin,stderr")
    assert run.code == 0, run.out + run.err
    assert "holds no ledger of adr, notes. " in run.err, f"the premise: the run asks for both ledgers\n{run.err}"
    ran = run.out.splitlines()
    assert [" ".join(line.split()[:3]) for line in ran] == [
        "created ledger adr", "adopted 2 in", "created directory notes", "created ledger notes",
        "created directory tasks", "recorded prefix tasks"], \
        f"the premise: the run takes the five actions, in key order, adr's saying how many files it numbered\n{run.out}"
    rows = world.ledger_file(remote, "refs/tessera/alloc/adr", "entries").splitlines()
    assert [row.split("\t")[:3] for row in rows] == [["1", "active", "DEC-1.md"], ["2", "active", "DEC-2.md"]], \
        f"the premise: adr's init-ledger adopted both records: {rows}"
    assert planned[0] == f"would ask: {run.err.strip()}", f"the plan:\n{plan.out}\nthe question:\n{run.err}"
    assert planned[1:configuration] == [line.replace("created ", "would create ", 1).replace("recorded ", "would record ", 1)
                                       .replace("adopted ", "would adopt ", 1) for line in ran], \
        f"converge --plan:\n{plan.out}\nconverge:\n{run.out}"


WITHOUT_WIP = EXAMPLE_REGISTRIES.replace('[registries.wip]\nprefix = "WIP"\ntitle = "Work in progress"\ncounter_start = 1\n\n'
                                         '[registries.wip.storage]\nkind = "directory"\npath = "docs/wip"\n\n', "")


def test_ac6_never_delete(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "mint", "wip", "Item one").code == 0
    world.commit_all(clone, "entry")
    ref = "refs/tessera/alloc/wip"
    before_ref = world.remote_refs(remote)[ref]
    before_file = (clone / "docs/wip/WIP-1.md").read_bytes()
    world.write_config(clone, WITHOUT_WIP)
    world.commit_all(clone, "drop wip")
    world.git(clone, "push", "-q", "origin", "main")
    result = world.tessr(clone, "setup", "converge", "--json")
    assert result.code == 1, result.out
    assert result.error()["code"] == "E-CONVERGE-REMOVED"
    assert result.error()["location"] == ref
    assert world.remote_refs(remote)[ref] == before_ref
    assert (clone / "docs/wip/WIP-1.md").read_bytes() == before_file
    assert sorted(os.listdir(clone / "docs/wip")) == ["WIP-1.md"]


def test_undeclared_ledger_at_initial_value_is_reported_not_refused(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    world.write_config(clone, WITHOUT_WIP)
    world.commit_all(clone, "drop wip")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "setup", "converge").code == 0
    status = world.tessr(clone, "status", "--json").json()
    assert [u["registry"] for u in status["undeclared"]] == ["wip"], status


def test_ac7_two_clones_byte_identical(world):
    remote = world.seeded_remote()
    first = world.clone(remote, "a/first")
    second = world.clone(remote, "elsewhere/deeper/second")
    plans = []
    for clone in (first, second):
        plans.append(world.tessr(clone, "setup", "converge", "--plan", "--json").out)
    assert plans[0] == plans[1], f"plans differ:\n{plans[0]}\n{plans[1]}"
    assert world.tessr(first, "setup", "converge").code == 0
    assert world.tessr(second, "setup", "converge").code == 0
    assert listing(first) == listing(second)
    shas = [world.git(clone, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/fetched/") for clone in (first, second)]
    assert shas[0] == shas[1] and shas[0], shas
    statuses = [world.tessr(clone, "status", "--json").out for clone in (first, second)]
    assert statuses[0] == statuses[1], f"status differs:\n{statuses[0]}\n{statuses[1]}"
    replans = [world.tessr(clone, "setup", "converge", "--plan", "--json").out for clone in (first, second)]
    assert replans[0] == replans[1]


def test_ac7_initial_commit_is_independent_of_clone(world):
    """Two unrelated remotes with the same declaration get the same ledger commit SHAs."""
    shas = []
    for index in range(2):
        remote = world.bare(f"r{index}.git")
        seed = world.repo(f"seed{index}")
        world.write_config(seed)
        world.commit_all(seed)
        world.git(seed, "remote", "add", "origin", str(remote))
        world.git(seed, "push", "-q", "origin", "main")
        world.record_default(seed, remote)
        assert world.tessr(seed, "setup", "converge").code == 0
        shas.append(world.remote_refs(remote))
    assert shas[0] == shas[1]


ADOPT_REGISTRIES = EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{n:04}-{title}.md"\n')


def test_ac22_adoption_in_place(world):
    remote = world.seeded_remote(ADOPT_REGISTRIES, extra={"docs/dec/0001-a.md": "# a\n", "docs/dec/0003-b.md": "# b\n"})
    clone = world.clone(remote, "clone")
    result = world.tessr(clone, "setup", "converge", "--json")
    assert result.code == 0, result.err
    adopted = world.ledger_file(remote, "refs/tessera/alloc/dec", "entries")
    blob_a = world.git(clone, "hash-object", "docs/dec/0001-a.md")
    blob_b = world.git(clone, "hash-object", "docs/dec/0003-b.md")
    assert adopted == f"1\tactive\t0001-a.md\t{blob_a}\n3\tactive\t0003-b.md\t{blob_b}\n", adopted
    assert world.ledger_file(remote, "refs/tessera/alloc/dec", "op") == "adopt 1 3\n"
    assert world.ledger_file(remote, "refs/tessera/alloc/dec", "counter") == "3\n"
    assert world.git(clone, "status", "--porcelain") == ""
    minted = world.tessr(clone, "mint", "dec", "Next", "--json").json()
    assert minted["id"] == "DEC-4", minted
    entries = world.ledger_file(remote, "refs/tessera/alloc/dec", "entries")
    assert entries.startswith(adopted) and entries[len(adopted):].startswith("4\tactive\t0004-next.md\t"), entries


def test_ac22_duplicate_number_refused(world):
    remote = world.seeded_remote(ADOPT_REGISTRIES, extra={
        "docs/dec/0001-a.md": "# a\n", "docs/dec/0003-b.md": "# b\n", "docs/dec/0003-c.md": "# c\n"})
    clone = world.clone(remote, "clone")
    result = world.tessr(clone, "setup", "converge", "--json")
    assert result.code == 1
    error = result.error()
    assert error["code"] == "E-CONVERGE-DUPLICATE"
    assert "docs/dec/0003-b.md" in error["found"] and "docs/dec/0003-c.md" in error["found"]
    assert "refs/tessera/alloc/dec" not in world.remote_refs(remote)


def test_unnumbered_file_left_unregistered(world):
    """Convergence adopts numbered files when it creates a ledger and never unnumbered ones;
    an unnumbered candidate is simply unregistered, and a non-markdown file is not a candidate at all."""
    remote = world.seeded_remote(ADOPT_REGISTRIES, extra={"docs/dec/0001-a.md": "# a\n", "docs/dec/notes.md": "x\n",
                                                               "docs/dec/diagram.png": "png\n"})
    clone = world.clone(remote, "clone")
    result = world.tessr(clone, "setup", "converge", "--json")
    assert result.code == 0, result.out
    blob = world.git(clone, "hash-object", "docs/dec/0001-a.md")
    assert world.ledger_file(remote, "refs/tessera/alloc/dec", "entries") == f"1\tactive\t0001-a.md\t{blob}\n"
    plan = world.tessr(clone, "adopt", "docs/dec", "--plan", "--json").json()
    assert [(row["id"], row["path"]) for reg in plan["registries"] for row in reg["adopted"]] == [
        ("DEC-2", "docs/dec/notes.md")], plan


def test_storage_path_is_a_file(world):
    remote = world.seeded_remote(extra={"docs/wip": "not a dir\n"})
    clone = world.clone(remote, "clone")
    result = world.tessr(clone, "setup", "converge", "--json")
    assert result.code == 1 and result.error()["code"] == "E-CONVERGE-PATH", result.out


def test_form_name_refused_names_the_file(world):
    """A name the template matches but cannot own refuses convergence, one error per file."""
    remote = world.seeded_remote(ADOPT_REGISTRIES, extra={
        "docs/dec/0001-a.md": "# a\n", "docs/dec/03-b.md": "# b\n", "docs/dec/0000-c.md": "# c\n"})
    clone = world.clone(remote, "clone")
    result = world.tessr(clone, "setup", "converge", "--json")
    assert result.code == 1, result.out
    errors = result.error()
    found = [(err["code"], err["location"]) for err in errors]
    assert found == [("E-FORM-NAME", "docs/dec/0000-c.md"), ("E-FORM-NAME", "docs/dec/03-b.md")], found
    assert world.remote_refs(remote) == {}, "a refused convergence must change no ref"


def test_default_template_numbers_by_prefix_only(world):
    """With no file_name, only `<PREFIX>-<n>.md` is numbered: a padded name is refused, any other is unregistered."""
    remote = world.seeded_remote(extra={"docs/dec/DEC-2.md": "# two\n", "docs/dec/DEC-07.md": "# seven\n",
                                        "docs/dec/0003-c.md": "# c\n"})
    clone = world.clone(remote, "clone")
    result = world.tessr(clone, "setup", "converge", "--json")
    assert result.code == 1, result.out
    error = result.error()
    assert (error["code"], error["location"], error["found"]) == ("E-FORM-NAME", "docs/dec/DEC-07.md", "the digits 07")


# -- AC-140: the first ledger is read from the default branch ---------------------------------------

NOTES_REGISTRIES = """\
schema = 15

[project]
name = "first"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
NOTE = "# NOTE-{n} — Note {n}\n\nBody of note {n}.\n"


GLOBAL = """
[global]
files = ["docs/names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
"""A Global registry, declared with `notes` by `declared_over_files(..., also=GLOBAL)`, its Ledger absent too."""


def declared_over_files(world, tag: str, also: str = ""):
    """A remote whose default branch has just declared `notes` over NOTE-1 and NOTE-3, with no `notes` ledger;
    clone A holding an untracked NOTE-2.md and a modified NOTE-1.md, clone B a clean checkout, both fetched."""
    remote = world.bare(f"{tag}.git")
    seed = world.repo(f"{tag}-seed")
    world.write_config(seed, NOTES_REGISTRIES)
    (seed / "docs/dec").mkdir(parents=True)
    write_lf(seed / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nBody.\n")
    world.commit_all(seed, "dec")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    assert world.tessr(seed, "setup", "converge").code == 0
    world.write_config(seed, NOTES_REGISTRIES + NOTES + also)
    if also:
        write_lf(seed / "docs/names.md", "# Names\n\n| Name |\n|---|\n")
    (seed / "docs/notes").mkdir()
    for number in (1, 3):
        write_lf(seed / f"docs/notes/NOTE-{number}.md", NOTE.format(n=number))
    world.commit_all(seed, "declare notes")
    world.git(seed, "push", "-q", "origin", "main")
    world.tessr(seed, "system", "engine", "stop")
    a, b = world.clone(remote, f"{tag}-a"), world.clone(remote, f"{tag}-b")
    for clone in (a, b):
        world.git(clone, "fetch", "-q", "origin", *FETCH_LEDGERS)
    write_lf(a / "docs/notes/NOTE-2.md", NOTE.format(n=2))
    write_lf(a / "docs/notes/NOTE-1.md", NOTE.format(n=1) + "Edited in A only.\n")
    return remote, a, b


def first_ledger(world, clone: Path) -> tuple[dict, str]:
    """`converge --plan`'s init-ledger action for notes, and the commit `check --tree default` projects."""
    plan = world.tessr(clone, "setup", "converge", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    actions = [action for action in plan.json()["actions"] if action["action"] == "init-ledger"]
    projected = world.tessr(clone, "check", "--tree", "default", "--json")
    assert projected.code == 0, projected.out
    return actions[0] if len(actions) == 1 else {"actions": actions}, projected.json()["projected"]["notes"]["commit"]


def test_ac140_the_first_ledger_is_read_from_the_default_branch(world):
    remote, a, b = declared_over_files(world, "first")
    blobs = {number: world.git(b, "rev-parse", f"origin/main:docs/notes/NOTE-{number}.md") for number in (1, 3)}
    action_a, projected_a = first_ledger(world, a)
    action_b, projected_b = first_ledger(world, b)
    assert action_a == action_b, (action_a, action_b)
    assert action_a["adopted"] == [{"id": f"NOTE-{n}", "path": f"docs/notes/NOTE-{n}.md", "blob": blobs[n]}
                                   for n in (1, 3)], action_a
    assert projected_a == projected_b == action_a["commit"], (projected_a, projected_b, action_a)
    assert world.tessr(a, "setup", "converge").code == 0
    written = world.remote_refs(remote)["refs/tessera/alloc/notes"]
    assert written == action_a["commit"], (written, action_a)

    plan = world.tessr(a, "adopt", "docs/notes/NOTE-2.md", "--plan", "--json")
    assert plan.code == 0 and [(row["id"], row["path"]) for reg in plan.json()["registries"]
                               for row in reg["adopted"]] == [("NOTE-2", "docs/notes/NOTE-2.md")], plan.out + plan.err
    bound = world.tessr(a, "resolve", "NOTE-1", "--tree", "worktree", "--json")
    assert bound.code == 0 and bound.json()["state"] == "bound", bound.out + bound.err

    remote_again, a_again, b_again = declared_over_files(world, "again")
    assert world.tessr(b_again, "setup", "converge").code == 0
    assert world.remote_refs(remote_again)["refs/tessera/alloc/notes"] == written, "B first, byte-identical"


def test_ac140_adopt_before_any_convergence_with_a_global_registry_declared(world):
    """AC-140 (ruled 2026-11-11): with `[global]` declared beside `notes`, both Ledgers absent, `adopt --plan` and then
    `adopt` of A's untracked NOTE-2 each exit 0 before any convergence, the apply creating the Ledgers and adopting
    NOTE-2; neither gives `E-ENGINE-INTERNAL`."""
    remote, a, _ = declared_over_files(world, "global", also=GLOBAL)
    assert "refs/tessera/alloc/notes" not in world.remote_refs(remote)
    plan = world.tessr(a, "adopt", "--plan", "docs/notes/NOTE-2.md", "--json")
    assert plan.code == 0, plan.out + plan.err
    applied = world.tessr(a, "adopt", "docs/notes/NOTE-2.md", "--json")
    assert applied.code == 0, applied.out + applied.err
    assert {"refs/tessera/alloc/notes", "refs/tessera/alloc/global"} <= set(world.remote_refs(remote)), \
        world.remote_refs(remote)
    rows = world.ledger_file(remote, "refs/tessera/alloc/notes", "entries")
    assert [line.split("\t")[:3] for line in rows.splitlines()] == [
        ["1", "active", "NOTE-1.md"], ["2", "active", "NOTE-2.md"], ["3", "active", "NOTE-3.md"]], rows


def test_ac140_local_mode_reads_the_default_branch(world):
    repo = world.repo("local")
    world.write_config(repo, NOTES_REGISTRIES + NOTES, remote="")
    (repo / "docs/notes").mkdir(parents=True)
    for number in (1, 3):
        write_lf(repo / f"docs/notes/NOTE-{number}.md", NOTE.format(n=number))
    world.commit_all(repo, "declare notes")
    write_lf(repo / "docs/notes/NOTE-2.md", NOTE.format(n=2))
    write_lf(repo / "docs/notes/NOTE-1.md", NOTE.format(n=1) + "Edited.\n")
    projected = world.tessr(repo, "check", "--tree", "default", "--json")
    assert projected.code == 0, projected.out
    assert world.tessr(repo, "setup", "converge").code == 0
    blobs = {number: world.git(repo, "rev-parse", f"refs/heads/main:docs/notes/NOTE-{number}.md") for number in (1, 3)}
    assert world.ledger_file(repo, "refs/tessera/alloc/notes", "entries") == "".join(
        f"{n}\tactive\tNOTE-{n}.md\t{blobs[n]}\n" for n in (1, 3))
    assert world.git(repo, "rev-parse", "refs/tessera/alloc/notes") == projected.json()["projected"]["notes"]["commit"]


def test_ac140_init_writes_no_ledger_and_the_first_convergence_reads_the_commit(world):
    """AC-140's init clause: `init` over an untracked numbered file writes no ledger; the convergence after a commit
    of `.tessera/` alone adopts nothing, and after a commit holding the file too adopts it with the committed blob."""
    first = "docs/adr/0001-first.md"
    outcomes = {}
    for name, committed in (("alone", (".tessera",)), ("with-file", (".tessera", "docs/adr"))):
        repo = world.repo(name)
        (repo / "docs/adr").mkdir(parents=True)
        write_lf(repo / first, "# first\n")
        init = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json")
        assert init.code == 0, init.out + init.err
        assert world.git(repo, "for-each-ref", "refs/tessera") == "", f"{name}: init wrote a ref"
        world.git(repo, "add", *committed)
        world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")
        blob = world.git(repo, "rev-parse", f"HEAD:{first}") if "docs/adr" in committed else None
        write_lf(repo / first, "# first\n\nEdited after the commit.\n")
        converged = world.tessr(repo, "setup", "converge", "--json")
        assert converged.code == 0, converged.out + converged.err
        plan = world.tessr(repo, "adopt", "docs/adr", "--plan", "--json")
        assert plan.code == 0, plan.out + plan.err
        outcomes[name] = (world.ledger_file(repo, "refs/tessera/alloc/adr", "counter"),
                          world.ledger_file(repo, "refs/tessera/alloc/adr", "entries"), blob,
                          [(row["id"], row["path"]) for reg in plan.json()["registries"] for row in reg["adopted"]])
    counter, entries, _, candidates = outcomes["alone"]
    assert (counter, entries or "") == ("0\n", ""), outcomes["alone"]
    assert candidates == [("ADR-1", first)], f"{first} must be an unregistered candidate: {candidates}"
    counter, entries, blob, candidates = outcomes["with-file"]
    assert (counter, entries, candidates) == ("1\n", f"1\tactive\t0001-first.md\t{blob}\n", []), outcomes["with-file"]


# -- a side effect's convergence refusal names its registry (ADR-1) ---------------------------------

AFAR = "while converging registry wip (not among your arguments): "
KEPT = "refs/tessera/alloc/wip"


def refused_wip(world) -> Path:
    """A clone whose convergence is refused about registry `wip` alone: it holds a Ledger of `wip` kept in Local mode,
    of another history than the remote's. A file that the creation of a Ledger refuses holds up that Registry alone,
    whose Ledger waits (ADR-2.2), so no act in another one meets that refusal."""
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    tree = world.git(clone, "rev-parse", "refs/tessera/fetched/origin/wip^{tree}")
    world.git(clone, "update-ref", KEPT, world.git(clone, "commit-tree", tree, "-m", "another history"))
    write_lf(clone / "docs/dec/draft.md", "# A draft\n")
    write_lf(clone / "docs/wip/notes.md", "# Notes\n")
    return clone


def refusal(result) -> tuple[str, str, str]:
    error = result.error()
    return error["code"], error["location"], error["message"]


def test_a_side_effect_names_the_other_registry_its_convergence_refused_on(world):
    clone = refused_wip(world)
    alone = world.tessr(clone, "setup", "converge", "--json")
    code, location, message = refusal(alone)
    assert alone.code == 1 and code == "E-ALLOC-PUBLISH" and location == KEPT, alone.out
    assert not message.startswith("while converging"), "converge has no registry among its arguments"
    for argv in (("adopt", "docs/dec/draft.md"), ("mint", "dec", "A title"), ("retire", "--now", "DEC-1")):
        result = world.tessr(clone, *argv, "--json")
        assert (result.code, refusal(result)) == (1, (code, location, AFAR + message)), (argv, result.out)
        human = world.tessr(clone, *argv)
        assert f"error[E-ALLOC-PUBLISH]: {KEPT}: {AFAR}{message};" in human.err, (argv, human.err)
    for argv in (("adopt", "docs/wip/notes.md"), ("mint", "wip", "A title")):
        result = world.tessr(clone, *argv, "--json")
        assert (result.code, refusal(result)) == (1, (code, location, message)), (argv, result.out)
