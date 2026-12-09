"""AC-319: `check`, `brief`, `resolve` and `status <registry>` print their stamp as one line, `stamp: <tree> ·
<configuration> · ledgers <digest>`, where the block stood; `--verbose` prints the block, byte for byte, `status
<registry>`'s with its `ledgers:` line added; `--json` keeps its bytes, but for `status <registry>`'s `ledger_digest`
(ADR-26.2.20).

The fixture is a bare remote declaring two File registries, `risk` and `chore`, and the Global registry, each with an
entry granted and landed, cloned once (`A`) with its ledgers fetched by `setup converge`. Every run is the CLI's, in a
subprocess: the line is the CLI door's rendering of the engine's answer, and `check`'s digest is computed in the door
from the heads its answer carries, so only the printed bytes prove the digest is the one the engine gives `brief`.

The block `--verbose` prints is asserted against its form as UG-7.1 and UG-4.3 state it, spelt out here from the
`--json` answer's fields, not from the renderer, so a renderer that drifted from the build before this criterion fails
here."""

from __future__ import annotations

import json
import re
from pathlib import Path

from support.check import shim
from support.view import ok
from support.world import git_shell, run_bounded, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "stamp"

[registries.risk]
prefix = "RISK"
title = "Risks"
counter_start = 1

[registries.risk.storage]
kind = "file"
path = "docs/risks.md"

[registries.risk.rows]
on = "heading"
level = 2

[registries.chore]
prefix = "CHORE"
title = "Chores"
counter_start = 1

[registries.chore.storage]
kind = "file"
path = "docs/chores.md"

[registries.chore.rows]
on = "heading"
level = 2

[global]
files = ["docs/names.md"]
prefix = "NAME"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
FILES = {"docs/risks.md": "# Risks\n", "docs/chores.md": "# Chores\n",
         "docs/names.md": "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"}
NOTES = "docs/notes.md"
VERBOSE_HELP = "print the stamp in full: the coordinate, the configuration and each ledger head"
LINE = re.compile(r"stamp: (?:(?P<tree>.+?) · )?(?P<configuration>.+?) · (?P<ledgers>ledgers .+)")
HEX12 = re.compile(r"[0-9a-f]{12}")
STATUS_KEYS = {"configuration", "coordinate", "engine_version", "entries", "kind", "registry"}
"""The fields of `tessr status <registry> --json` before this criterion (ADR-26.2.4)."""
CHECK_KEYS = {"arms_run", "baseline_candidate", "configuration", "coordinate", "engine_version", "errors",
              "exit", "fetched", "ledgers", "directives"}
"""The fields of a clean `tessr check --json` on this fixture, before this criterion and after, `directives` included
(AC-524): no stamp field."""


def fixture(world) -> tuple[Path, Path]:
    """The remote, and its clone `A`, converged: its ledgers fetched, RISK-1, CHORE-1 and NAME-1 granted and landed."""
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, "A")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    for argv in (("risk", "Vendor lock-in"), ("chore", "Write the runbook"), ("global", "Runbook")):
        ok(world.tessr(clone, "mint", *argv), f"mint {argv}")
    world.commit_all(clone, "the first entries")
    world.git(clone, "push", "-q", "origin", "main")
    return remote, clone


def run(world, clone: Path, *argv: str, code: int = 0, stdin: bytes | None = None):
    result = world.tessr(clone, *argv, stdin=stdin)
    assert result.code == code, f"tessr {' '.join(argv)}: exit {result.code}, expected {code}\n{result.out}{result.err}"
    return result


def head(world, clone: Path) -> str:
    return world.git(clone, "rev-parse", "HEAD")


def digest(world, clone: Path, *tree: str) -> str:
    """The Ledger digest `tessr brief --json` answers in `clone`."""
    return run(world, clone, "brief", "RISK-1", "--json", *tree).json()["ledger_digest"]


def last(output: str) -> str:
    assert output.endswith("\n"), f"the output ends in LF: {output!r}"
    return output.splitlines()[-1]


def heads_block(heads: dict[str, str | None], clause: str = "") -> list[str]:
    """`check`'s ledgers lines as UG-7.1 states them: `ledgers:` and its clause, then one line per Ledger, in key
    order, two spaces, its key and its head."""
    return [f"ledgers:{clause}", *(f"  {key} {heads[key]}" for key in sorted(heads))]


def test_ac319_a_clean_check_prints_its_verdict_and_one_line(world):
    """Two lines exactly: the verdict, then the stamp, its digest `brief --json`'s at the same heads; the same digest
    recomputed from the heads `check --json` carries."""
    _, clone = fixture(world)
    at, judged = head(world, clone), digest(world, clone)
    result = run(world, clone, "check")
    expected = f"✓ 0 findings\nstamp: worktree {at[:12]} · default branch {at[:12]} · ledgers {judged}\n"
    assert (result.out, result.err) == (expected, ""), f"expected\n{expected}found\n{result.out}{result.err}"
    heads = run(world, clone, "check", "--json").json()["ledgers"]
    assert sorted(heads) == ["chore", "global", "risk"] and all(heads.values()), heads
    from tessr.foundation.wire import ledger_digest
    assert ledger_digest(heads) == judged, (heads, judged)


def test_ac319_the_tree_part_names_the_paths_that_differ_the_staged_tree_a_commit_and_a_proposal(world):
    _, clone = fixture(world)
    at = head(world, clone)[:12]
    for path in ("docs/risks.md", "docs/chores.md"):
        write_lf(clone / path, (clone / path).read_text("utf-8") + "\nEdited.\n")
    two = run(world, clone, "check")
    coordinate = run(world, clone, "check", "--json").json()["coordinate"]
    assert coordinate["differ"] == 2 and HEX12.fullmatch(coordinate["digest"]), coordinate
    assert LINE.fullmatch(last(two.out))["tree"] == f"worktree {at}, 2 paths differ ({coordinate['digest']})", two.out
    world.git(clone, "checkout", "-q", "--", "docs/risks.md")
    one = run(world, clone, "check")
    single = run(world, clone, "check", "--json").json()["coordinate"]["digest"]
    assert LINE.fullmatch(last(one.out))["tree"] == f"worktree {at}, 1 path differs ({single})", one.out
    world.git(clone, "add", "docs/chores.md")
    staged = run(world, clone, "check", "--tree", "staged")
    assert LINE.fullmatch(last(staged.out))["tree"].startswith(f"staged {at}"), staged.out
    committed = run(world, clone, "check", "--tree", "HEAD")
    assert LINE.fullmatch(last(committed.out))["tree"] == f"commit {at}", committed.out
    world.git(clone, "reset", "-q", "--hard")
    proposed_text = b"# A\n\nSee CHORE-1.\n"
    proposal = run(world, clone, "check", "--propose", "docs/a.md", stdin=proposed_text)
    blob = run_bounded(["git", "hash-object", "--stdin"], input=proposed_text, cwd=clone, env=world.env,
                       capture_output=True, check=True).stdout.decode("ascii").strip()
    tree = LINE.fullmatch(last(proposal.out))["tree"]
    assert tree.endswith(f", proposed docs/a.md {blob[:12]}") and tree.startswith(f"worktree {at}"), proposal.out


def test_ac319_the_line_says_how_fresh_the_ledgers_are_and_which_configuration_judged(world):
    remote, clone = fixture(world)
    minter = world.clone(remote, "B")
    ok(world.tessr(minter, "mint", "risk", "Key person"), "mint in B")
    world.commit_all(minter, "risk: Key person")
    world.git(minter, "push", "-q", "origin", "main")
    world.git(clone, "pull", "-q", "origin", "main")
    write_lf(clone / NOTES, "# Notes\n\nSee RISK-2.\n")
    world.commit_all(clone, "notes")
    lazy = run(world, clone, "check")
    fetched = digest(world, clone)
    assert last(lazy.out).endswith(f" · ledgers {fetched} (fetched by this run)"), lazy.out
    stated = run(world, clone, "check", "--fetched")
    assert last(stated.out).endswith(f" · ledgers {fetched} (stated fetched)"), stated.out
    at = world.git(clone, "rev-parse", "origin/main")[:12]
    toml = clone / ".tessera/registries.toml"
    write_lf(toml, toml.read_text("utf-8") + '\n[citations]\nexclude = ["docs/scratch/**"]\n')
    differs = run(world, clone, "check")
    assert LINE.fullmatch(last(differs.out))["configuration"] == f"default branch {at} (your working tree differs, and takes effect once it lands on origin/main)", \
        differs.out
    world.git(clone, "checkout", "-q", "--", ".tessera/registries.toml")
    write_lf(toml, toml.read_text("utf-8") + '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\n'
             'counter_start = 1\n\n[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n')
    world.git(clone, "add", ".tessera/registries.toml")
    declared = world.tessr(clone, "check", "--tree", "staged")
    assert LINE.fullmatch(last(declared.out))["configuration"] == "staged (declares notes)", \
        declared.out + declared.err


def test_ac319_brief_resolve_and_status_print_the_line_where_the_block_stood(world):
    """`brief` the line first, then `resolved:`; `resolve` its answer, then the line, which names no tree; `status
    <registry>` its rows, then the line: one digest, `brief`'s, in all three."""
    _, clone = fixture(world)
    at, judged = head(world, clone)[:12], digest(world, clone)
    line = f"stamp: worktree {at} · default branch {at} · ledgers {judged}"
    brief = run(world, clone, "brief", "RISK-1").out.splitlines()
    assert brief[:2] == [line, "resolved: address RISK-1"], brief[:3]
    resolved = run(world, clone, "resolve", "RISK-1").out.splitlines()
    assert len(resolved) == 2 and resolved[0].startswith("RISK-1\tdocs/risks.md:") and \
        resolved[1] == f"stamp: default branch {at} · ledgers {judged}", resolved
    status = run(world, clone, "status", "risk").out.splitlines()
    assert status[0].startswith('risk RISK "Risks" · durable · file docs/risks.md · counter 1 · ') and \
        status[1].startswith('RISK-1 "Vendor lock-in" · bound · docs/risks.md:') and status[2:] == [line], status
    assert run(world, clone, "status", "risk", "--json").json()["ledger_digest"] == judged


def test_ac319_verbose_prints_the_block_and_json_keeps_its_bytes(world):
    """`--verbose` prints each command's text of the build before this criterion: the block as UG-7.1 and UG-4.3
    state it, spelt out here from the `--json` fields, every other line the one-line run's; `status <registry>`'s ends
    with `ledgers: <d>`. `--json` is the same bytes with and without `--verbose`."""
    _, clone = fixture(world)
    at, judged = head(world, clone), digest(world, clone)
    coordinate = f"coordinate: worktree at {at}, 0 paths differ"
    configuration = f"configuration: default branch at {at[:12]}"
    heads = run(world, clone, "check", "--json").json()["ledgers"]
    expected = {
        ("check",): ["✓ 0 findings", coordinate, configuration, *heads_block(heads)],
        ("brief", "RISK-1"): [coordinate, configuration, f"ledgers: {judged}"],
        ("resolve", "RISK-1"): [configuration, f"ledgers: {judged}"],
        ("status", "risk"): [coordinate, configuration, f"ledgers: {judged}"],
    }
    for argv, block in expected.items():
        short = run(world, clone, *argv).out.splitlines()
        verbose = run(world, clone, *argv, "--verbose").out.splitlines()
        if argv[0] == "brief":
            assert verbose == [*block, *short[1:]], f"{argv}:\n" + "\n".join(verbose)
        elif argv[0] == "check":
            assert verbose == block, f"{argv}:\n" + "\n".join(verbose)
        else:
            assert verbose == [*short[:-1], *block], f"{argv}:\n" + "\n".join(verbose)
        plain = run(world, clone, *argv, "--json").out
        assert run(world, clone, *argv, "--json", "--verbose").out == plain, argv
    assert set(run(world, clone, "check", "--json").json()) == CHECK_KEYS
    status = run(world, clone, "status", "risk", "--json").json()
    assert set(status) == STATUS_KEYS | {"ledger_digest"} and status["ledger_digest"] == judged, sorted(status)


def test_ac319_a_mint_fetched_from_another_clone_moves_the_counter_and_the_digest(world):
    remote, clone = fixture(world)
    before = run(world, clone, "status", "risk").out.splitlines()
    minter = world.clone(remote, "B")
    ok(world.tessr(minter, "mint", "risk", "Key person"), "mint in B")
    run(world, clone, "system", "fetch")
    after = run(world, clone, "status", "risk").out.splitlines()
    assert " · counter 1 · " in before[0] and " · counter 2 · " in after[0], (before[0], after[0])
    old, new = (LINE.fullmatch(lines[-1])["ledgers"] for lines in (before, after))
    assert old != new and new == f"ledgers {digest(world, clone)}", (old, new)


def test_ac319_verbose_is_an_option_of_the_four_commands_alone(world):
    _, clone = fixture(world)
    for argv in (("status",), ("mint", "risk", "Other"), ("sync",)):
        refused = run(world, clone, *argv, "--verbose", code=1)
        assert refused.out == "" and "error[E-CLI-USAGE]" in refused.err, f"{argv}: {refused.err}"
    for argv in (("check",), ("brief",), ("resolve",), ("status", "risk")):
        helped = " ".join(run(world, clone, *argv, "-h").out.split())
        assert f"--verbose {VERBOSE_HELP}" in helped, f"{argv}: {helped}"


def test_ac319_a_refused_commit_ends_the_hook_output_with_the_line(world, tmp_path):
    _, clone = fixture(world)
    env = {**world.env, **shim(tmp_path)}
    ok(world.tessr(clone, "setup", "hooks"), "setup hooks")
    write_lf(clone / NOTES, "# Notes\n\nSee RISK-41.\n")
    world.git(clone, "add", NOTES)
    at = head(world, clone)[:12]
    hooked = run_bounded([git_shell("sh"), str(clone / ".git/hooks/pre-commit")], cwd=clone, env=env,
                         capture_output=True, encoding="utf-8")
    assert hooked.returncode == 1, hooked.stdout + hooked.stderr
    line = LINE.fullmatch(last(hooked.stdout))
    assert line is not None and line["tree"].startswith(f"staged {at}, 1 path differs (") and \
        line["configuration"] == f"default branch {at}", hooked.stdout
    committed = run_bounded(["git", "commit", "-q", "-m", "attempt"], cwd=clone, env=env, capture_output=True,
                            encoding="utf-8")
    assert committed.returncode != 0 and last(committed.stdout + committed.stderr) == last(hooked.stdout), \
        committed.stdout + committed.stderr


def test_ac319_a_check_that_read_no_ledger_says_so(world):
    """`ledgers none read` where the block said `ledgers: none read`: a clone whose configuration cannot be read."""
    _, clone = fixture(world)
    write_lf(clone / ".tessera/registries.toml", "schema = [\n")
    world.commit_all(clone, "a broken configuration")
    broken = world.tessr(clone, "check", "--tree", "HEAD")
    assert broken.code != 0 and last(broken.out) == f"stamp: commit {head(world, clone)[:12]} · ledgers none read", \
        broken.out + broken.err
    verbose = world.tessr(clone, "check", "--tree", "HEAD", "--verbose")
    assert last(verbose.out) == "ledgers: none read", verbose.out
    assert json.loads(world.tessr(clone, "check", "--tree", "HEAD", "--json").out)["ledgers"] == {}


def test_ac319_an_absent_ledger_counts_in_checks_digest_as_in_briefs(world):
    """A Registry the default branch declares and no `setup converge` gave a Ledger: `check` judges it as its
    initialisation, and its digest counts that Ledger with an empty head, as `brief`'s does at the same heads."""
    remote, clone = fixture(world)
    declarer = world.clone(remote, "B")
    toml = declarer / ".tessera/registries.toml"
    write_lf(toml, toml.read_text("utf-8") + '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\n'
             'counter_start = 1\n\n[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n')
    world.commit_all(declarer, "declare notes")
    world.git(declarer, "push", "-q", "origin", "main")
    world.git(clone, "pull", "-q", "origin", "main")
    heads = run(world, clone, "check", "--json").json()["ledgers"]
    assert heads["notes"] is None and all(heads[key] for key in ("chore", "global", "risk")), heads
    judged = digest(world, clone)
    assert last(run(world, clone, "check").out).endswith(f" · ledgers {judged}"), judged
