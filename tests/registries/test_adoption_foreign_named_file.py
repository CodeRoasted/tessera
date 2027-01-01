"""Under `candidates = "all"`, a file whose name holds a number that the declaration does not read (`eip-1.md` in an `ERC`
Registry, ADR-5.2) is withheld from every adoption of its folder, by `tessr adopt <folder>` and by the commit hook, and
adopted only by its own path; every report of it says the number and names the ways out, so no `next:` printed for it
leads back to the adoption of its folder.

The fixture is the case the amendment was read from: the folder `ERCS`, whose records are `erc-{n}.md`, holding
its own copy of a document of another numbering beside a plain file."""

from __future__ import annotations

import subprocess
from pathlib import Path

from support.asked import exclusion, told
from support.check import shim
from support.world import run_bounded, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "ercs"

[registries.ercs]
prefix = "ERC"
title = "ERCs"
counter_start = 1

[registries.ercs.storage]
kind = "directory"
path = "ERCS"
file_name = "erc-{n}.md"
"""
RECORDS = {"ERCS/erc-20.md": "# ERC-20 — Token\n\nBody.\n", "ERCS/erc-721.md": "# ERC-721 — NFT\n\nBody.\n"}
OTHERS = {"ERCS/eip-1.md": "# EIP-1 — Purpose\n\nBody.\n", "ERCS/RFC_7231-notes.md": "# Notes on RFC 7231\n\nBody.\n",
          "ERCS/notes.md": "# Notes\n\nBody.\n"}


def withheld(path: str, number: int) -> str:
    return f"withheld 1 file of ERCS whose name holds a number that erc-{{n}}.md does not read: {path} holds {number}"


def ways_out(path: str, refused: bool = False, before: str = "") -> str:
    """The line of `path` (AC-672, AC-draft-9b013e-1); `refused` where the finding refuses the tree, `before` what its
    adoption waits for."""
    return ('to take each number from its name: candidates = "numbered" in [registries.ercs.storage]; if it is no record: '
            f"{exclusion('ercs', path.removeprefix('ERCS/'), refused=refused)}; if it is a record of another number: "
            f"{before}tessr adopt {path} --plan")


def clone_of(world, registries: str = REGISTRIES, others: dict[str, str] = OTHERS) -> Path:
    """A clone of a remote whose `ercs` Ledger binds ERC-20 and ERC-721 alone, which its creation adopts (an adoption
    starts no Ledger, ADR-2.2), every file committed on `main`."""
    remote = world.seeded_remote(registries, {**RECORDS, **others})
    clone = world.clone(remote, "clone")
    created = world.tessr(clone, "setup", "converge")
    assert created.code == 0, f"the fixture's Ledger:\n{created.out}{created.err}"
    rows = world.ledger_file(remote, "refs/tessera/alloc/ercs", "entries").splitlines()
    assert [row.split("\t")[:3] for row in rows] == [["20", "active", "erc-20.md"], ["721", "active", "erc-721.md"]], rows
    return clone


def test_ac174_the_folders_adoption_withholds_a_name_of_another_numbering_and_adopts_the_rest(world):
    clone = clone_of(world)
    plan = world.tessr(clone, "adopt", "ERCS", "--plan")
    assert plan.code == 0, plan.out + plan.err
    lines = plan.out.splitlines()
    assert "would adopt ERC-722\tERCS/notes.md" in lines, plan.out
    line = ("withheld 2 files of ERCS whose names hold a number that erc-{n}.md does not read: ERCS/RFC_7231-notes.md holds "
            "7231, ERCS/eip-1.md holds 1")
    assert line in lines and lines.index(line) > lines.index("would adopt ERC-722\tERCS/notes.md"), \
        f"the withheld line after the adopted ones:\n  expected: {line!r}\n{plan.out}"
    assert not any(line.startswith("would adopt ") and "eip-1.md" in line for line in lines), plan.out
    applied = world.tessr(clone, "adopt", "ERCS", "--json")
    assert applied.code == 0, applied.out + applied.err
    answer = applied.json()
    adopted = [(row["id"], row["path"]) for report in answer["registries"] for row in report["adopted"]]
    assert adopted == [("ERC-722", "ERCS/notes.md")], f"ERC-722 alone:\n  actual: {adopted!r}"
    assert [(row["registry"], row["path"], row["holds"]) for row in answer["withheld"]] == [
        ("ercs", "ERCS/RFC_7231-notes.md", 7231), ("ercs", "ERCS/eip-1.md", 1)], answer["withheld"]
    resolved = world.tessr(clone, "resolve", "ERC-723", "--json")
    assert resolved.code != 0, f"no Ledger row for a withheld file:\n{resolved.out}"


def test_ac174_check_and_init_name_what_the_name_holds_and_the_ways_out(world):
    clone = clone_of(world, others={"ERCS/eip-1.md": OTHERS["ERCS/eip-1.md"]})
    judged = world.tessr(clone, "check", "--tree", "default", "--json")
    assert (judged.code, judged.json()["errors"], told(judged.json())) == (
        0, [], [("ERCS/eip-1.md", ways_out("ERCS/eip-1.md"))]), judged.out
    init = world.tessr(clone, "init")
    shown = init.out + init.err
    lines = shown.splitlines()
    own = [index for index, line in enumerate(lines) if line.startswith("not adopted: ") and "ERCS/eip-1.md" in line]
    assert len(own) == 1, f"one not adopted: line of its own:\n{shown}"
    assert lines[own[0] + 1].strip() == f"next: {ways_out('ERCS/eip-1.md')}", f"its next: follows it:\n{shown}"
    assert "tessr adopt ERCS --plan" not in shown and "tessr adopt ERCS " not in shown, \
        f"no line leads back to the folder's adoption:\n{shown}"


def test_ac174_a_branch_that_adds_it_is_refused_with_what_the_name_holds_and_the_ways_out(world):
    clone = clone_of(world, others={})
    world.git(clone, "switch", "-q", "-c", "work")
    write_lf(clone / "ERCS/eip-1.md", OTHERS["ERCS/eip-1.md"])
    world.commit_all(clone, "eip-1")
    judged = world.tessr(clone, "check", "--tree", "HEAD", "--json")
    [error] = judged.json()["errors"]
    assert (error["code"], error["location"], error["next"]) == (
        "E-ENTRY-UNREGISTERED", "ERCS/eip-1.md", ways_out("ERCS/eip-1.md", refused=True)), judged.out
    assert error["message"].endswith("; its name holds 1"), error["message"]


def test_ac174_its_own_path_adopts_it_at_the_next_number(world):
    clone = clone_of(world)
    plan = world.tessr(clone, "adopt", "ERCS/eip-1.md", "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert "would adopt ERC-722\tERCS/eip-1.md\t(not numbered: the name holds 1)" in plan.out.splitlines(), plan.out
    applied = world.tessr(clone, "adopt", "ERCS/eip-1.md", "--json")
    adopted = [(row["id"], row["path"]) for report in applied.json()["registries"] for row in report["adopted"]]
    assert (applied.code, adopted) == (0, [("ERC-722", "ERCS/eip-1.md")]), applied.out


def test_ac174_the_commit_hooks_adoption_withholds_it_and_the_commit_is_refused_with_the_ways_out(world, tmp_path):
    policy = REGISTRIES + "\n[policy]\nadopt_on_commit = true\n"
    clone = clone_of(world, policy, {})
    assert world.tessr(clone, "setup", "hooks").code == 0
    write_lf(clone / "ERCS/eip-2.md", "# EIP-2 — Homestead\n\nBody.\n")
    world.git(clone, "add", "ERCS/eip-2.md")
    proc = run_bounded(["git", "commit", "-q", "-m", "eip-2"], cwd=clone, env={**world.env, **shim(tmp_path)},
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
    assert proc.returncode != 0, f"the commit is refused:\n{proc.stdout}"
    assert withheld("ERCS/eip-2.md", 2) in proc.stdout.splitlines(), proc.stdout
    assert "error[E-ENTRY-UNREGISTERED]: ERCS/eip-2.md: " in proc.stdout, proc.stdout
    for refused in (False, True):
        assert f"  next: {ways_out('ERCS/eip-2.md', refused)}" in proc.stdout.splitlines(), proc.stdout
    resolved = world.tessr(clone, "resolve", "ERC-722", "--json")
    assert resolved.code != 0, f"the hook wrote no row:\n{resolved.out}"


def test_ac174_detect_lists_what_it_holds_on_its_not_numbered_line(world):
    clone = clone_of(world)
    detected = world.tessr(clone, "setup", "detect", "ercs", "--plan")
    assert detected.code == 0, detected.out + detected.err
    line = [line for line in detected.out.splitlines() if line.startswith("  3 not numbered (")]
    assert len(line) == 1 and "ERCS/eip-1.md (holds 1)" in line[0] \
        and "ERCS/RFC_7231-notes.md (holds 7231)" in line[0], f"the not numbered line:\n{detected.out}"


def test_ac174_under_named_the_file_is_no_candidate_and_nothing_names_it(world):
    named = REGISTRIES.replace('file_name = "erc-{n}.md"\n', 'file_name = "erc-{n}.md"\ncandidates = "named"\n')
    clone = clone_of(world, named, {"ERCS/eip-1.md": OTHERS["ERCS/eip-1.md"]})
    for argv in (("adopt", "ERCS", "--plan"), ("check", "--tree", "default"), ("init",)):
        result = world.tessr(clone, *argv)
        assert "eip-1.md" not in result.out + result.err, f"tessr {' '.join(argv)} names it:\n{result.out}{result.err}"


def test_ac174_a_drafted_adoption_of_the_folder_withholds_it_too(world):
    clone = clone_of(world, others={"ERCS/eip-1.md": OTHERS["ERCS/eip-1.md"], "ERCS/notes.md": OTHERS["ERCS/notes.md"]})
    world.git(clone, "switch", "-q", "-c", "work")
    started = world.tessr(clone, "draft", "start")
    assert started.code == 0, started.out + started.err
    drafted = world.tessr(clone, "adopt", "ERCS")
    assert drafted.code == 0, drafted.out + drafted.err
    lines = drafted.out.splitlines()
    assert withheld("ERCS/eip-1.md", 1) in lines, f"the drafted adoption names what it withheld:\n{drafted.out}"
    moves = (clone / ".tessera/moves").read_text("utf-8")
    assert "ERCS/notes.md" in moves and "eip-1.md" not in moves, f"no draft line for the withheld file:\n{moves}"


def test_ac174_before_its_ledger_exists_the_initialisations_refusal_names_the_ways_out(world):
    repo = world.repo("local")
    world.write_config(repo, REGISTRIES, remote="")
    for rel, text in {**RECORDS, "ERCS/eip-1.md": OTHERS["ERCS/eip-1.md"]}.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.commit_all(repo, "a Local mode repository whose Ledger does not exist yet")
    judged = world.tessr(repo, "check", "--tree", "default", "--json")
    errors = judged.json()["errors"]
    assert (judged.code, [error["code"] for error in errors]) == (2, ["E-CHECK-LEDGER"]), judged.out
    assert "ERCS/eip-1.md" in errors[0]["found"] and errors[0]["found"].endswith(
        "; its name holds 1"), errors[0]["found"]
    expected = ways_out("ERCS/eip-1.md", before="tessr setup converge && ")
    assert errors[0]["next"] == expected, f"next:\n  actual:   {errors[0]['next']!r}\n  expected: {expected!r}"


def test_ac174_a_commit_that_declares_the_registry_names_the_ways_out_before_it_lands(world):
    """AC-135's case: a commit declaring `ercs` beside a landed Registry `dec`, judged by its own configuration."""
    landed = REGISTRIES.replace("[registries.ercs]", "[registries.dec]\nprefix = \"DEC\"\ntitle = \"Decisions\"\n"
                                "counter_start = 1\n\n[registries.dec.storage]\nkind = \"directory\"\npath = "
                                "\"docs/dec\"\n\n[registries.ercs]")
    base = landed.split("\n[registries.ercs]")[0] + "\n"
    remote = world.seeded_remote(base, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    world.tessr(seeded, "system", "engine", "stop")
    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*",
              "+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*")
    world.write_config(clone, landed)
    for rel, text in {**RECORDS, "ERCS/eip-1.md": OTHERS["ERCS/eip-1.md"]}.items():
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(clone / rel, text)
    commit = world.commit_all(clone, "declare ercs")
    judged = world.tessr(clone, "check", "--tree", commit, "--json")
    answer = judged.json()
    assert (judged.code, answer["errors"], answer["projected"]["ercs"]["adopted"]) == (0, [], ["ERC-20", "ERC-721"]), judged.out
    expected = ways_out("ERCS/eip-1.md").replace("another number: ", "another number, once this has landed: ")
    assert told(answer) == [("ERCS/eip-1.md", expected)], judged.out
