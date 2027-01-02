"""AC-19 local mode, AC-20 init's draft, AC-21 agents."""

from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path

from support.check import shim
from support.world import run_bounded, write_lf
from tessr.citations.citations import scan_bytes, token_pattern
from tessr.registries.agents import INSTRUCTION_FILES

PRESET_PREFIX = "ADR"


def tree_bytes(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(root).parts}


COMMIT_NEXT = 'git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml'


def declare_and_commit(world, repo, *paths: str):
    world.git(repo, "add", ".tessera", *paths)
    world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")


def test_ac20_init_then_mint(world):
    repo = world.repo("fresh")
    init = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json")
    assert init.code == 0, init.err
    assert [step["step"] for step in init.json()["steps"]] == ["draft", "hooks"], init.out
    payload = init.drafted()
    assert payload["remote"] == "" and payload["default_branch"] == "main"
    assert payload["next"] == COMMIT_NEXT + " && tessr init", payload["next"]
    assert "actions" not in payload, payload
    assert world.git(repo, "for-each-ref", "refs/heads") == "", "init must not commit"
    assert world.git(repo, "for-each-ref", "refs/tessera") == "", "init must write no ledger"
    assert sorted(path.name for path in repo.iterdir()) == [".git", ".tessera"], "init must create no directory"
    assert sorted(path.name for path in (repo / ".tessera").iterdir()) == ["registries.toml"]
    assert world.tessr(repo, "setup", "validate", "--worktree").code == 0
    declare_and_commit(world, repo)
    minted = world.tessr(repo, "mint", "adr", "Adopt Tessera", "--json")
    assert minted.code == 0, minted.err
    assert minted.json()["id"] == f"{PRESET_PREFIX}-1"
    assert (repo / f"docs/adr/{PRESET_PREFIX}-1.md").read_text("utf-8") == f"# {PRESET_PREFIX}-1 — Adopt Tessera\n"
    assert world.git(repo, "rev-list", "--count", "main") == "1", "Tessera made a commit"
    assert world.git(repo, "status", "--porcelain") == "?? docs/"


def test_ac20_init_with_a_remote_writes_files_only(world):
    """AC-20 (amended 2026-10-28, RUL-111; 2026-11-10, AC-272): with a remote, `init` run on the default branch writes
    the one file and pushes nothing; its next command commits, pushes, then converges. The repository is a clone, which
    records the remote's HEAD: `init` refuses a clone that records none (AC-272)."""
    seed = world.repo("seed")
    write_lf(seed / "README.md", "# Fresh\n")
    world.commit_all(seed, "readme")
    remote = world.bare()
    world.git(seed, "push", "-q", str(remote), "main")
    repo = world.clone(remote, "fresh")
    before = (tree_bytes(repo), directories(repo))
    init = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json")
    assert init.code == 0, init.out + init.err
    payload = init.drafted()
    assert payload["next"] == COMMIT_NEXT + " && git push origin main && tessr init", payload["next"]
    assert "actions" not in payload, payload
    assert world.git(repo, "for-each-ref", "refs/tessera") == ""
    assert world.git(repo, "ls-remote", str(remote), "refs/tessera/*") == "", "init must push no ref"
    after = ({rel: data for rel, data in tree_bytes(repo).items() if not rel.startswith(".tessera/")}, directories(repo))
    assert after == before, "init must write no other file and create no directory"
    assert sorted(path.name for path in (repo / ".tessera").iterdir()) == ["registries.toml"]


DEAD_LINK = "\nSee [the plan](plan.md).\n"
"""A link to a file no tree holds, which C5 would refuse: the folder holding it is drafted `check_links = false`."""
DRAFT_CASES = {
    "added": {"docs/decisions/0001-use-postgres.md": "# Use Postgres\n" + DEAD_LINK,
              "docs/adr/0001-record.md": "# Record\n"},
    "moved": {"doc/adr/0001-record.md": "# Record\n" + DEAD_LINK},
    "taken": {"adr/0001-a.md": "# A\n", "docs/adr/0001-b.md": "# B\n"},
}
EMPTY_DESIGN_NOTES = "drafted design-notes at docs/design-notes: 0 files, {PREFIX}-{n}.md"
"""The line of the preset's `design-notes`, at a folder that holds no file (AC-299)."""
DRAFT_HEADLINES = {
    "added": ["drafted adr at docs/adr: 1 file, {n:04}-{title}.md",
              "drafted decisions at docs/decisions (added): 1 file, {n:04}-{title}.md, links not judged",
              EMPTY_DESIGN_NOTES],
    "moved": ["drafted adr at doc/adr (moved from docs/adr): 1 file, {n:04}-{title}.md, links not judged",
              EMPTY_DESIGN_NOTES],
    "taken": ["not declared: adr at adr (adr already declared at docs/adr)",
              "drafted adr at docs/adr: 1 file, {n:04}-{title}.md", EMPTY_DESIGN_NOTES],
}
HEADLINE = re.compile(r"(drafted|not declared:) \S+ at ")


def directories(root: Path) -> list[str]:
    return sorted(os.path.relpath(path, root) for path, _, _ in os.walk(root)
                  if not {".git", ".tessera"} & set(Path(os.path.relpath(path, root)).parts))


def drafted(world, name: str, files: dict[str, str], as_json: bool):
    """`init --preset decisions` over `files`, staged in a repository with no commit, whose index `init` finds its
    folders in (ADR-26.2.21), and what it left: its result, the parsed drafts, and whether the
    repository's refs, directories and files other than `.tessera/` are as before it."""
    repo = world.repo(name)
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.git(repo, "add", "-A")
    before = (tree_bytes(repo), directories(repo))
    result = world.tessr(repo, "init", "--defaults", "--preset", "decisions", *(["--json"] if as_json else []))
    assert result.code == 0, result.out + result.err
    assert world.tessr(repo, "setup", "validate", "--worktree").code == 0, f"{name}: the drafts do not validate"
    after = ({rel: data for rel, data in tree_bytes(repo).items() if not rel.startswith(".tessera/")}, directories(repo))
    assert after == before and world.git(repo, "for-each-ref") == "", f"{name}: init changed the repository"
    texts = {label: (repo / ".tessera" / label).read_text("utf-8") for label in ("registries.toml",)}
    declared = tomllib.loads(texts["registries.toml"])["registries"]
    registries = {key: {name: value for name, value in table.items() if name != "storage"}
                  for key, table in declared.items()}
    return result, registries, {key: table["storage"] for key, table in declared.items()}, texts


def test_ac20_init_drafts_a_registry_for_every_recognised_folder(world):
    """AC-20's drafting clause (amended 2026-10-28): the four rules, in the list's byte order."""
    outcomes = {}
    for case, files in DRAFT_CASES.items():
        result, registries, storage, texts = drafted(world, f"{case}/json/repo", files, as_json=True)
        proposals = {proposal["path"]: proposal for proposal in result.drafted()["proposals"]}
        outcomes[case] = (proposals, registries, storage)
        text, _, _, text_drafts = drafted(world, f"{case}/text/repo", files, as_json=False)
        assert text_drafts == texts, f"{case}: the text and JSON runs drafted different files"
        headlines = [line for line in text.out.splitlines() if HEADLINE.match(line)]
        assert headlines == DRAFT_HEADLINES[case], f"{case}: one line per recognised folder:\n{text.out}"

    proposals, registries, storage = outcomes["added"]
    assert registries["decisions"] == {"prefix": "DEC", "title": "Decisions", "counter_start": 1,
                                       "check_links": False}, registries
    assert storage["decisions"] == {"kind": "directory", "path": "docs/decisions",
                                    "file_name": "{n:04}-{title}.md"}, storage
    assert (proposals["docs/decisions"]["declared"], proposals["docs/decisions"]["drafted"]) == (True, "added")
    assert storage["adr"]["path"] == "docs/adr" and "drafted" not in proposals["docs/adr"], proposals["docs/adr"]
    assert "check_links" not in registries["adr"] and proposals["docs/adr"]["check_links"] is True, \
        "docs/adr holds no link C5 would refuse, so it is drafted with no check_links line (ADR-26.2.21)"
    assert proposals["docs/decisions"]["check_links"] is False, proposals["docs/decisions"]

    proposals, registries, storage = outcomes["moved"]
    assert storage["adr"]["path"] == "doc/adr", storage
    assert (proposals["doc/adr"]["drafted"], proposals["doc/adr"]["from"]) == ("moved", "docs/adr"), proposals

    proposals, registries, storage = outcomes["taken"]
    assert storage["adr"]["path"] == "docs/adr" and sorted(registries) == ["adr", "design-notes"], (storage, registries)
    taken = proposals["adr"]
    assert (taken["registry"], taken["declared"], taken["reason"]) == (
        "adr", False, "adr already declared at docs/adr"), taken


def test_init_proposes_existing_folders(world):
    repo = world.repo("fresh")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/0001-first.md", "# first\n")
    write_lf(repo / "docs/adr/0002-second.md", "# second\n")
    (repo / "docs/design").mkdir(parents=True)
    write_lf(repo / "docs/design/overview.md", "x\n")
    world.git(repo, "add", "docs")
    payload = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json").drafted()
    proposals = {p["path"]: p for p in payload["proposals"]}
    assert proposals["docs/adr"]["declared"] and proposals["docs/adr"]["file_name"] == "{n:04}-{title}.md"
    assert [(row["path"], row["id"]) for row in proposals["docs/adr"]["files"]] == [
        ("docs/adr/0001-first.md", f"{PRESET_PREFIX}-1"), ("docs/adr/0002-second.md", f"{PRESET_PREFIX}-2")]
    assert "drafted" not in proposals["docs/adr"], proposals["docs/adr"]
    design = proposals["docs/design"]
    assert (design["declared"], design["registry"], design["drafted"], design["from"]) == (
        True, "design-notes", "moved", "docs/design-notes"), design
    assert [row["path"] for row in design["files"]] == ["docs/design/overview.md"]
    declared = tomllib.loads((repo / ".tessera/registries.toml").read_text("utf-8"))["registries"]
    assert declared["design-notes"]["storage"]["path"] == "docs/design", declared["design-notes"]
    assert declared["adr"]["storage"] == {"kind": "directory", "path": "docs/adr", "file_name": "{n:04}-{title}.md"}, \
        declared["adr"]
    assert "actions" not in payload and world.git(repo, "for-each-ref", "refs/tessera") == "", payload
    assert (repo / "docs/design/overview.md").read_text("utf-8") == "x\n"
    declare_and_commit(world, repo, "docs/adr")
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out
    adopted = [a for a in converged.json()["actions"] if a["action"] == "init-ledger" and a["registry"] == "adr"][0]
    assert [row["id"] for row in adopted["adopted"]] == [f"{PRESET_PREFIX}-1", f"{PRESET_PREFIX}-2"], adopted
    third = world.tessr(repo, "mint", "adr", "Third", "--json").json()
    assert (third["id"], third["path"]) == (f"{PRESET_PREFIX}-3", "docs/adr/0003-third.md"), third


def test_init_leaves_an_unnumbered_file_unregistered(world):
    """An unnumbered file in a preset folder no longer refuses init; it stays unregistered
    until `tessr adopt`, and the numbered ones are adopted when the ledger is created, by a convergence and on a
    person's word (ADR-2.2), never by the adoption."""
    repo = world.repo("fresh")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/0001-first.md", "# first\n")
    write_lf(repo / "docs/adr/notes.md", "notes\n")
    world.git(repo, "add", "docs")
    result = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json")
    assert result.code == 0, result.out
    rows = {row["path"]: row["outcome"] for row in result.drafted()["proposals"][0]["files"]}
    assert rows == {"docs/adr/0001-first.md": "numbered", "docs/adr/notes.md": "not-numbered"}, rows
    declare_and_commit(world, repo, "docs/adr")
    created = world.tessr(repo, "setup", "converge", "--json")
    assert created.code == 0, created.out
    assert [(row["id"], row["path"]) for action in created.json()["actions"] if action["action"] == "init-ledger"
            and action["registry"] == "adr" for row in action["adopted"]] == [
        (f"{PRESET_PREFIX}-1", "docs/adr/0001-first.md")], created.out
    assert world.tessr(repo, "resolve", f"{PRESET_PREFIX}-2").code == 1, "the creation leaves notes.md unregistered"
    adopted = world.tessr(repo, "adopt", "docs/adr/notes.md", "--json")
    assert adopted.code == 0, adopted.out
    assert adopted.json()["registries"][0]["adopted"] == [
        {"id": f"{PRESET_PREFIX}-2", "number": 2, "path": "docs/adr/notes.md"}], adopted.out


def test_ac21_agents_block_and_skill_idempotent(world):
    repo = world.repo("fresh")
    world.tessr(repo, "init", "--defaults", "--preset", "decisions")
    declare_and_commit(world, repo)
    write_lf(repo / "CLAUDE.md", "# Project rules\n\nBe careful.\n")
    first = world.tessr(repo, "setup", "agents", "--edit", "CLAUDE.md", "--json")
    assert first.code == 0, first.err
    files = {item["path"]: item["changed"] for item in first.json()["files"]}
    assert files == {"CLAUDE.md": True, "llms.txt": True, ".claude/skills/tessera/SKILL.md": True,
                     ".claude/skills/tessera-map/SKILL.md": True,
                     ".claude/plugins/tessera/.claude-plugin/plugin.json": True,
                     ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md": True,
                     ".claude/plugins/tessera/hooks/hooks.json": True,
                     ".claude/plugins/.claude-plugin/marketplace.json": True, ".tessera/registries.toml": True}, files
    claude = (repo / "CLAUDE.md").read_text("utf-8")
    assert claude.startswith("# Project rules\n\nBe careful.\n\n<!-- tessera:begin")
    for needle in ("`adr`", "`ADR`", "`design-notes`", "`DN`", "tessr mint", "tessr status"):
        assert needle in claude, f"{needle} missing from the block"
    snapshot = tree_bytes(repo)
    second = world.tessr(repo, "setup", "agents", "--json")
    assert all(not item["changed"] for item in second.json()["files"]), second.out
    assert tree_bytes(repo) == snapshot, "a second run changed bytes"


def test_ac21_agents_md_created_when_no_instruction_file(world):
    repo = world.repo("fresh")
    world.tessr(repo, "init", "--defaults", "--preset", "planning")
    declare_and_commit(world, repo)
    world.tessr(repo, "setup", "agents")
    text = (repo / "AGENTS.md").read_text("utf-8")
    assert "`roadmap`" in text and "`RM`" in text and "`wip`" in text
    assert text.count("<!-- tessera:begin") == 1 and text.endswith("<!-- tessera:end -->\n")


def test_ac21_generated_files_cite_nothing(world):
    """Every file `tessr setup agents` writes lands in the user's citation scope, so none of its text may be a
    citation under any prefix the user could declare: a candidate is every string of the prefix grammar
    (`[A-Z][A-Z0-9]{0,7}`) that ends just before a `-` the token grammar could continue, scanned by the
    citation scanner itself, code spans excluded as in a real check."""
    repo = world.repo("fresh")
    world.tessr(repo, "init", "--defaults", "--preset", "decisions")
    declare_and_commit(world, repo)
    result = world.tessr(repo, "setup", "agents", "--json")
    assert result.code == 0, result.err
    paths = [item["path"] for item in result.json()["files"]]
    assert set(INSTRUCTION_FILES) & set(paths) and len(paths) == 10 and paths[-1] == ".tessera/registries.toml", paths
    found = []
    for rel in paths:
        data = (repo / rel).read_bytes()
        text = data.decode("utf-8")
        candidates = {run[start:] for run in re.findall(r"[A-Z0-9]+(?=-(?:draft-|[1-9]))", text)
                      for start in range(len(run)) if re.fullmatch(r"[A-Z][A-Z0-9]{0,7}", run[start:])}
        if candidates:
            found += [citation.location + " " + citation.address
                      for citation in scan_bytes(rel, data, token_pattern(sorted(candidates), []))]
    assert found == [], "generated text cites: " + ", ".join(found)


def hooked_commit(world, repo: Path, tmp_path: Path, *argv: str) -> None:
    """`git commit <argv>` through the commit hook, with a `tessr` on `PATH` that runs this checkout; it must pass."""
    done = run_bounded(["git", "commit", "-q", *argv], cwd=repo, env={**world.env, **shim(tmp_path)},
                       capture_output=True, encoding="utf-8")
    assert done.returncode == 0, f"git commit {' '.join(argv)}: exit {done.returncode}\n{done.stdout}{done.stderr}"


def test_ac19_local_mode_then_publish(world, tmp_path):
    """Every commit runs through the commit hook (AC-19 amended, ADR-8.2): the hooks are written before the first one,
    as `tessr init` writes them, and `tessr init` once the draft lands; the move to the remote is one commit, made
    after the remote holds `main` and its HEAD is recorded, in that order."""
    repo = world.repo("solo")
    assert world.tessr(repo, "init", "--defaults").code == 0
    assert world.tessr(repo, "setup", "hooks", env=shim(tmp_path)).code == 0
    world.git(repo, "add", ".tessera")
    hooked_commit(world, repo, tmp_path, "-m", "Declare Tessera registries")
    chained = world.tessr(repo, "init", env=shim(tmp_path))
    assert chained.code == 0, chained.out + chained.err
    assert (repo / ".git/hooks/pre-commit").is_file()
    numbers = []
    for index in range(100):
        result = world.tessr(repo, "mint", "adr", f"Decision {index}", "--json")
        assert result.code == 0, result.err
        numbers.append(result.json()["number"])
    assert numbers == list(range(1, 101))
    local = {ref: sha for ref, sha in (line.split(" ") for line in world.git(
        repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/alloc/").splitlines())}
    declared = tomllib.loads((repo / ".tessera/registries.toml").read_text("utf-8"))["registries"]
    assert sorted(local) == [f"refs/tessera/alloc/{key}" for key in sorted(declared)], (local, declared)
    remote = world.bare()
    world.git(repo, "remote", "add", "origin", str(remote))
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "remote", "set-head", "origin", "--auto")
    configuration = (repo / ".tessera/registries.toml").read_text("utf-8").replace('remote = ""', 'remote = "origin"').replace(
        'default_branch = "main"\n', "")
    write_lf(repo / ".tessera/registries.toml", configuration)
    hooked_commit(world, repo, tmp_path, "-am", "Declare the remote")
    world.git(repo, "push", "-q", "origin", "main")
    converge = world.tessr(repo, "setup", "converge", "--json")
    assert converge.code == 0, converge.err
    assert sorted(a["action"] for a in converge.json()["actions"]) == ["publish-ledger"] * len(declared)
    assert world.remote_refs(remote, "refs/tessera/alloc/") == local, "publishing must keep the same commit SHAs"
    assert world.tessr(repo, "setup", "converge", "--json").json()["actions"] == []
    nxt = world.tessr(repo, "mint", "adr", "First remote", "--json").json()
    assert nxt["id"] == f"{PRESET_PREFIX}-101"
    assert world.remote_refs(remote)["refs/tessera/alloc/adr"] != local["refs/tessera/alloc/adr"]
    assert world.git(remote, "rev-parse", "refs/tessera/alloc/adr~1") == local["refs/tessera/alloc/adr"]
    assert world.git(repo, "for-each-ref", "refs/tessera/alloc/") == "", "a published Ledger waits no more (ADR-2.2)"
    assert world.ledger_file(remote, "refs/tessera/alloc/adr", "counter") == "101\n"


def test_ac19_the_first_commit_through_the_hook_declares_documents_already_there(world, tmp_path):
    """The commit that lands the first configuration, on a branch with no commit yet, beside a document its Registry
    adopts, passes the hook: the absent Ledger is projected with the day of the commit being made (ADR-8.2)."""
    repo = world.repo("first")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/0001-first.md", "# First\n")
    assert world.tessr(repo, "init", "--defaults").code == 0
    assert world.tessr(repo, "setup", "hooks", env=shim(tmp_path)).code == 0
    world.git(repo, "add", "-A")
    hooked_commit(world, repo, tmp_path, "-m", "Declare Tessera registries")
    chained = world.tessr(repo, "init", env=shim(tmp_path))
    assert chained.code == 0 and world.tessr(repo, "check").code == 0, chained.out + chained.err


def test_ac19_publish_meets_different_history(world):
    """Two Local-mode clones each mint `ADR-1`; one moves to the remote through the commit hook its
    draft installed, and publishes; the other, reset to the remote's `main`, holds a different local Ledger."""
    remote = world.bare()
    for name in ("one", "two"):
        repo = world.repo(name)
        world.tessr(repo, "init", "--defaults", "--preset", "decisions")
        declare_and_commit(world, repo)
        assert world.tessr(repo, "mint", "adr", f"from {name}").code == 0
    one, two = world.root / "one", world.root / "two"
    world.git(one, "remote", "add", "origin", str(remote))
    world.git(one, "push", "-q", "origin", "main")
    world.record_default(one, remote)
    configuration = (one / ".tessera/registries.toml").read_text("utf-8").replace('remote = ""', 'remote = "origin"').replace(
        'default_branch = "main"\n', "")
    write_lf(one / ".tessera/registries.toml", configuration)
    world.git(one, "commit", "-q", "-am", "Declare the remote")
    world.git(one, "push", "-q", "origin", "main")
    assert world.tessr(one, "setup", "converge").code == 0
    world.git(two, "remote", "add", "origin", str(remote))
    world.git(two, "fetch", "-q", "origin")
    world.git(two, "remote", "set-head", "origin", "--auto")
    world.git(two, "branch", "-q", "-u", "origin/main")
    world.git(two, "reset", "-q", "--hard", "origin/main")
    result = world.tessr(two, "setup", "converge", "--json")
    assert result.code == 1, result.out
    error = result.error()
    assert error["code"] == "E-ALLOC-PUBLISH", error
    local_head = world.git(two, "rev-parse", "refs/tessera/alloc/adr")
    assert local_head in error["expected"] and world.remote_refs(remote)["refs/tessera/alloc/adr"] in error["found"]


def test_ac38_mapping_skill_byte_identical_and_idempotent(world):
    texts = []
    for name in ("one", "nested/two"):
        repo = world.repo(name)
        world.tessr(repo, "init", "--defaults", "--preset", "decisions")
        declare_and_commit(world, repo)
        assert world.tessr(repo, "setup", "agents").code == 0
        texts.append((repo / ".claude/skills/tessera-map/SKILL.md").read_bytes())
        snapshot = tree_bytes(repo)
        second = world.tessr(repo, "setup", "agents", "--json")
        assert all(not item["changed"] for item in second.json()["files"]), second.out
        assert tree_bytes(repo) == snapshot
    assert texts[0] == texts[1]
    for needle in (b"tessr setup declare", b"tessr setup detect", b"tessr adopt", b"--plan", b"never adopt",
                   b"never edit a document"):
        assert needle in texts[0], needle
