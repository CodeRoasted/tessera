"""AC-514 (RUL-199, ADR-5.2, ADR-26.2.19): `tessr setup declare` writes `candidates = "named"` on request and where the
folder holds a numbering of its own below it, so a Registry nested in another's folder is declared by two commands, in
either order; S3's refusal names both configurations that validate; the hint names the option, the command as typed
with `--candidates named`, beside two records or more and never beside one."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.check import shim
from support.world import run_bounded, write_lf
from tessr.doors.client import Client

CONFIG = ".tessera/registries.toml"
PROPOSALS = {"proposals/0001-a.md": "# A\n\nThe first proposal.\n",
             "proposals/0002-b.md": "# B\n\nThe second proposal cites SE-0001 and ST-0001.\n",
             "proposals/testing/0001-t.md": "# T\n\nThe first test.\n",
             "proposals/testing/0002-u.md": "# U\n\nThe second test.\n"}
"""AC-514's fixture: `proposals` and `proposals/testing`, each numbered from 1, `0002-b.md` citing one id of each."""
OUTER = ("setup", "declare", "proposals", "--prefix", "SE")
INNER = ("setup", "declare", "proposals/testing", "--key", "testing", "--prefix", "ST")
S3_NEXT = ('give each registry its own directory, or have registries.proposals hold only the files its template '
           'names: candidates = "named" in its storage table')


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


def storage(repo: Path, key: str) -> dict:
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"][key]["storage"]


def pasted(world, repo: Path, tmp_path: Path, line: str):
    """`line` run as a reader pastes it, through `sh -c`, `tessr` on its PATH as this build."""
    ran = run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, f"{line}: exit {ran.returncode}\nstdout:\n{ran.stdout}\nstderr:\n{ran.stderr}"
    return ran


def last_next(result) -> str:
    return [line for line in result.out.splitlines() if line.startswith("next: ")][-1].removeprefix("next: ")


def test_ac514_a_folder_holding_a_numbering_of_its_own_is_declared_named_and_the_inner_one_then_lands(world,
                                                                                                         tmp_path):
    remote = remote_with(world, PROPOSALS, "nested")
    repo = world.clone(remote, "nested")
    outer = world.tessr(repo, *OUTER)
    assert outer.code == 0, shown(outer)
    assert storage(repo, "proposals").get("candidates") == "named", (repo / CONFIG).read_text("utf-8")
    lines = outer.out.splitlines()
    assert "  candidates: named, since proposals/testing holds a numbering of its own" in lines, shown(outer)
    assert "  2 numbered, SE-1 to SE-2" in lines, shown(outer)
    assert not any("not numbered" in line or "not candidates" in line for line in lines), (
        f"the files of a sub-folder holding a numbering of its own are in no count of files not numbered\n"
        f"{shown(outer)}")
    inner = world.tessr(repo, *INNER)
    assert inner.code == 0, shown(inner)
    validated = world.tessr(repo, "setup", "validate", "--worktree")
    assert validated.code == 0 and validated.out.strip() == "valid (worktree)", shown(validated)
    pasted(world, repo, tmp_path, last_next(inner).split("; then")[0])
    initialised = world.tessr(repo, "init")
    assert initialised.code == 0, shown(initialised)
    assert {"refs/tessera/alloc/proposals", "refs/tessera/alloc/testing"} <= set(world.remote_refs(remote)), \
        world.remote_refs(remote)
    for key, prefix in (("proposals", "SE"), ("testing", "ST")):
        listed = world.tessr(repo, "status", key, "--json")
        assert listed.code == 0, shown(listed)
        assert sorted(entry["address"] for entry in listed.json()["entries"]) == [f"{prefix}-1", f"{prefix}-2"], listed.out
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
    briefed = world.tessr(repo, "brief", "SE-2", "--json")
    assert briefed.code == 0, shown(briefed)
    cited = sorted(item["address"] for item in briefed.json()["cites"])
    assert cited == ["SE-1", "ST-1"], f"SE-2 cites one Entry of each Registry\n{briefed.out}"
    for rel, text in PROPOSALS.items():
        assert (repo / rel).read_text("utf-8") == text, f"{rel} differs from the fixture"


def test_ac514_declared_in_the_other_order_the_configuration_holds_the_same_keys_and_values(world):
    remote = remote_with(world, PROPOSALS, "order")
    first, second = world.clone(remote, "outer-first"), world.clone(remote, "inner-first")
    for repo, commands in ((first, (OUTER, INNER)), (second, (INNER, OUTER))):
        for command in commands:
            ran = world.tessr(repo, *command)
            assert ran.code == 0, f"tessr {' '.join(command)}\n{shown(ran)}"
    read = [tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"] for repo in (first, second)]
    assert read[0] == read[1], f"outer first:\n{read[0]}\ninner first:\n{read[1]}"
    assert read[1]["proposals"]["storage"]["candidates"] == "named", read[1]


def test_ac514_candidates_all_writes_no_line_and_s3_then_names_both_configurations_that_validate(world):
    remote = remote_with(world, PROPOSALS, "all")
    repo = world.clone(remote, "all")
    declared = world.tessr(repo, *OUTER, "--candidates", "all")
    assert declared.code == 0, shown(declared)
    assert "candidates" not in storage(repo, "proposals"), (repo / CONFIG).read_text("utf-8")
    assert not any(line.startswith("  candidates: ") for line in declared.out.splitlines()), shown(declared)
    before = (repo / CONFIG).read_bytes()
    refused = world.tessr(repo, *INNER)
    assert refused.code == 1 and refused.err.startswith("tessr: error[E-CONFIG-SEMANTIC]: "), shown(refused)
    assert refused.err.splitlines()[-1] == f"  next: {S3_NEXT}", shown(refused)
    assert (repo / CONFIG).read_bytes() == before, "a refused declaration wrote the configuration"


def test_ac514_the_hint_names_the_command_as_typed_with_candidates_named_beside_two_records_and_not_one(world,
                                                                                                         tmp_path):
    remote = remote_with(world, {"notes/0001-a.md": "# A\n", "notes/0002-b.md": "# B\n", "notes/notes.md": "# Notes\n",
                                 "one/0001-a.md": "# A\n", "one/notes.md": "# Notes\n"}, "hint")
    repo = world.clone(remote, "hint")
    hinted = world.tessr(repo, "setup", "declare", "notes", "--prefix", "NOTE")
    assert hinted.code == 0, shown(hinted)
    assert "candidates" not in storage(repo, "notes"), (repo / CONFIG).read_text("utf-8")
    hint = "  hint: 1 file of notes is not numbered; if it is not a record: "
    [line] = [line for line in hinted.out.splitlines() if line.startswith("  hint: ")]
    assert line == f"{hint}tessr setup declare notes --prefix NOTE --candidates named", shown(hinted)
    named = world.clone(remote, "named")
    pasted(world, named, tmp_path, line.removeprefix(hint))
    validated = world.tessr(named, "setup", "validate", "--worktree")
    assert validated.code == 0, shown(validated)
    assert storage(named, "notes").get("candidates") == "named", (named / CONFIG).read_text("utf-8")
    again = world.clone(remote, "named-again")
    declared = world.tessr(again, "setup", "declare", "notes", "--prefix", "NOTE", "--candidates", "named")
    assert declared.code == 0, shown(declared)
    lines = declared.out.splitlines()
    assert "  2 numbered, NOTE-1 to NOTE-2" in lines, shown(declared)
    assert "  not candidates: 1 file the template does not name (notes.md)" in lines, shown(declared)
    assert not any(line.startswith("  hint: ") for line in lines), shown(declared)
    planned = world.tessr(repo, "setup", "declare", "one", "--prefix", "ONE", "--plan", "--json")
    assert planned.code == 0 and "candidates_next" not in planned.json()["registries"][0], planned.out
    single = world.tessr(repo, "setup", "declare", "one", "--prefix", "ONE")
    assert single.code == 0, shown(single)
    assert not any(line.startswith("  hint: ") for line in single.out.splitlines()), (
        f"beside one record, the hint is not printed (ADR-5.2)\n{shown(single)}")
    assert "candidates" not in storage(repo, "one"), (repo / CONFIG).read_text("utf-8")


def test_ac514_candidates_takes_named_or_all_and_never_with_global(world):
    remote = remote_with(world, PROPOSALS, "usage")
    repo = world.clone(remote, "usage")
    for argv in ((*OUTER, "--candidates", "some"), ("setup", "declare", "lexicon.md", "--global", "--candidates", "named")):
        refused = world.tessr(repo, *argv)
        assert refused.code == 1 and refused.err.startswith("tessr: error[E-CLI-USAGE]: "), \
            f"tessr {' '.join(argv)}\n{shown(refused)}"
        assert not (repo / ".tessera").exists(), f"tessr {' '.join(argv)} wrote the configuration"
    status, answer = Client(repo).request("POST", "/v1/declare", {"path": "proposals", "prefix": "SE", "plan": True,
                                                                  "candidates": "some"})
    assert answer["error"]["code"] == "E-CLI-USAGE", (status, answer)
    assert answer["error"]["next"] == "tessr setup declare proposals --prefix SE --candidates named", answer
    assert not (repo / ".tessera").exists(), "a refused request wrote the configuration"


def test_ac514_a_declared_storage_or_a_recognised_folder_below_is_a_numbering_of_its_own(world):
    """The draft writes `"named"` for a folder below which another Registry's storage is declared, though that folder
    holds one numbered file, and for a folder below which `init`'s draft recognises one (ADR-26.2.19)."""
    remote = remote_with(world, {"proposals/0001-a.md": "# A\n", "proposals/0002-b.md": "# B\n",
                                 "proposals/testing/0001-t.md": "# T\n", "guides/0001-a.md": "# A\n",
                                 "guides/0002-b.md": "# B\n", "guides/adr/use-postgres.md": "# Use Postgres\n"},
                         "below")
    repo = world.clone(remote, "below")
    plain = world.tessr(repo, *OUTER, "--plan")
    assert plain.code == 0 and "candidates = \"named\"" not in plain.out, (
        f"one numbered file is no numbering of its own\n{shown(plain)}")
    inner = world.tessr(repo, *INNER)
    assert inner.code == 0, shown(inner)
    outer = world.tessr(repo, *OUTER)
    assert outer.code == 0, shown(outer)
    assert storage(repo, "proposals").get("candidates") == "named", (repo / CONFIG).read_text("utf-8")
    assert "  candidates: named, since proposals/testing holds a numbering of its own" in outer.out.splitlines(), \
        shown(outer)
    guides = world.tessr(repo, "setup", "declare", "guides", "--prefix", "GD")
    assert guides.code == 0, shown(guides)
    assert storage(repo, "guides").get("candidates") == "named", (repo / CONFIG).read_text("utf-8")
    assert "  candidates: named, since guides/adr holds a numbering of its own" in guides.out.splitlines(), \
        shown(guides)


def test_ac514_s3_keeps_its_line_where_named_candidates_would_not_validate(world):
    """Two storages at one path, and a folder inside a `"named"` storage whose template names it, are refused S3 with
    the line that names no `candidates`: neither configuration validates with it."""
    repo = world.clone(remote_with(world, PROPOSALS, "s3"), "s3")
    table = ('schema = 14\n\n[project]\nname = "s3"\n\n[allocator]\nremote = "origin"\n\n'
             '[registries.proposals]\nprefix = "SE"\ntitle = "Proposals"\ncounter_start = 1\n\n'
             '[registries.proposals.storage]\nkind = "directory"\npath = "proposals"\n{extra}\n'
             '[registries.testing]\nprefix = "ST"\ntitle = "Testing"\ncounter_start = 1\n\n'
             '[registries.testing.storage]\nkind = "directory"\npath = "{inner}"\n')
    (repo / ".tessera").mkdir()
    for extra, inner in (("", "proposals"), ('candidates = "named"\nfile_name = "{title}/{n:04}.md"\n',
                                             "proposals/testing")):
        write_lf(repo / CONFIG, table.format(extra=extra, inner=inner))
        refused = world.tessr(repo, "setup", "validate", "--worktree")
        assert refused.code == 1, shown(refused)
        assert "  next: give each registry its own directory, neither inside the other" in refused.err.splitlines(), \
            shown(refused)
