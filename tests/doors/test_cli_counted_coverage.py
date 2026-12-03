"""AC-45 and AC-181 (ADR-26.2.24.12): `init`, `setup declare` and `setup detect` print a Registry's coverage as one line
per outcome with its count, each file under `--verbose`; every line that names a defect or asks a decision is printed
either way; `--json` is the same bytes with the option and without it; the Entry shape is proposed on request,
`setup detect --shape`; a convergence that creates a Ledger prints its skipped numbers on one line."""

from __future__ import annotations

from pathlib import Path

from support.world import World, write_lf

FILES = {"text/0001-one.md": "# One\n", "text/0002-two.md": "# Two\n", "text/0004-four.md": "# Four\n",
         "text/0005-five.md": "# Five\n\n## Summary\n\nFive.\n", "text/0009-nine.md": "# Nine\n\n## Summary\n\nNine.\n",
         "text/0007-a.md": "# A\n", "text/0007-b.md": "# B\n", "text/README.md": "# Read me\n",
         "text/x/one.md": "# Companion\n", "text/x/two.md": "# Companion\n"}
"""Five records numbered 1 to 9 with gaps at 3 and 6 to 8, a pair stating 7, a README, two unnumbered companions."""
COUNTS = ["  5 numbered, RFC-1 to RFC-9", "  3 excluded",
          "  2 not numbered (unregistered until adopted): text/x/one.md …"]
DUPLICATE = "  duplicate: RFC-7 is stated by 2 files, none numbered: text/0007-a.md, text/0007-b.md"


def clone_of(world: World, name: str = "counted") -> Path:
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel, text in FILES.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, name)


def test_ac45_the_coverage_is_counted_and_listed_under_verbose(world):
    clone = clone_of(world)
    argv = ("setup", "declare", "text", "--prefix", "RFC", "--plan")
    counted = world.tessr(clone, *argv)
    assert counted.code == 0, counted.out + counted.err
    lines = counted.out.splitlines()
    at = lines.index("text: file_name {n:04}-{title}.md (unchanged)")
    assert lines[at + 1:at + 4] == COUNTS, counted.out
    assert DUPLICATE in lines and not any("\t" in line for line in lines), counted.out
    listed = world.tessr(clone, *argv, "--verbose")
    assert "  text/0001-one.md\tRFC-1" in listed.out.splitlines() and DUPLICATE in listed.out.splitlines(), listed.out
    assert not any(line in listed.out.splitlines() for line in COUNTS), listed.out
    assert world.tessr(clone, *argv, "--json").out == world.tessr(clone, *argv, "--json", "--verbose").out


def test_ac181_the_shape_is_proposed_on_request_and_a_ledger_s_skipped_numbers_are_one_line(world):
    clone = clone_of(world, "ranged")
    declared = world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC")
    assert declared.code == 0 and "shape" not in declared.out, declared.out
    assert "shape" not in (clone / ".tessera/registries.toml").read_text("utf-8")
    detected = world.tessr(clone, "setup", "detect", "--plan")
    assert "shape" not in detected.out, detected.out
    shaped = world.tessr(clone, "setup", "detect", "--shape", "--plan")
    assert any(line.startswith("  shape: ") for line in shaped.out.splitlines()), shaped.out
    world.commit_all(clone, "Declare text")
    world.git(clone, "push", "-q", "origin", "main")
    planned = world.tessr(clone, "setup", "converge", "--plan")
    assert ("would skip 4 numbers of RFC in 2 ranges, RFC-3 …: tessr mint never grants them; a file that states one is "
            "still adopted at it") in planned.out.splitlines(), planned.out
    listed = world.tessr(clone, "setup", "converge", "--plan", "--verbose")
    assert "would skip RFC-6 to RFC-8: tessr mint never grants them; a file that states one is still adopted at it" in \
        listed.out.splitlines(), listed.out
