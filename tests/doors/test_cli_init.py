"""AC-285: `tessr init` runs the set-up chain, draft, validation, convergence, hook, in that order, and stops at the
first step that refuses, with that step's exit code and `next:` (ADR-26.2.3); `tessr setup <step>` runs one step
alone."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from support.routes import run_route
from support.check import shim
from support.world import run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION
from tessr.doors.cli import CONVERGED, UNPAINTED, _text
from tessr.engine import service
from tessr.registries import converge
from tessr.registries.agents import PLUGIN_MANIFEST_PATH

CONFIG = ".tessera/registries.toml"
HOOK = ".git/hooks/pre-commit"
MERGE_HOOK = ".git/hooks/pre-merge-commit"
POST_HOOK = ".git/hooks/post-merge"
REWRITE_HOOK = ".git/hooks/post-rewrite"
WROTE_FETCH = "wrote remote.origin.fetch: 4 lines, so git fetch and git pull bring the ledgers"
UNCHANGED_FETCH = "unchanged remote.origin.fetch"
"""The line of git's fetch configuration `tessr setup hooks` writes, and so `init`, after the hooks' (ADR-2.2)."""
LANDING_NEXT = ('next: git add .tessera/registries.toml && git commit -m "Declare Tessera registries"'
                ' -- .tessera/registries.toml && git push origin main && '
                "tessr init")
AGENTS_LINE = "next: tessr setup agents"
AGENTS_GLOSS = "for coding agents: instructions, skills and the Claude Code plugin"
DECISIONS_REFS = ["refs/tessera/alloc/adr", "refs/tessera/alloc/design-notes"]
FOREIGN_HOOK = b"#!/bin/sh\n# the team's own hook\nexit 0\n"


def clone(world, name: str = "acme", files: tuple[str, ...] = ("docs/adr/0001-use-postgres.md",)) -> tuple[Path, Path]:
    """A clone of a remote whose HEAD names `main`, which holds `files`, by default one decision record, and no
    `.tessera/`; the clone and the remote."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel in files:
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, f"# {Path(rel).stem}\n")
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, name), remote


def unhooked(repo: Path) -> None:
    """The two hooks the draft wrote removed (AC-421): a clone with no hook, as a teammate's fresh clone is, for a
    clause about the step that writes them or a configuration landed from elsewhere."""
    (repo / HOOK).unlink()
    (repo / MERGE_HOOK).unlink()
    (repo / POST_HOOK).unlink()
    (repo / REWRITE_HOOK).unlink(missing_ok=True)


def landed(world, repo: Path) -> None:
    """The draft's `next:` less its last command: the configuration committed and pushed to `main`."""
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")
    world.git(repo, "push", "-q", "origin", "main")


def state(world, repo: Path, remote: Path) -> tuple[dict[str, bytes], str, dict[str, str], bytes | None]:
    """Every file of the working tree but `.git/`, every ref of the clone, every ref of the remote, and the hook."""
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    hook = repo / HOOK
    return files, world.git(repo, "for-each-ref"), world.remote_refs(remote, "refs/"), \
        hook.read_bytes() if hook.exists() else None


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def lines(result) -> list[str]:
    return result.out.splitlines()


def test_ac285_the_draft_writes_the_configuration_and_stops(world):
    repo, remote = clone(world)
    result = world.tessr(repo, "init", "--defaults", "--preset", "decisions")
    assert result.code == 0, shown(result)
    assert (repo / CONFIG).is_file(), shown(result)
    assert world.remote_refs(remote) == {}, "the draft created a ref on the remote"
    assert (repo / HOOK).is_file() and (repo / MERGE_HOOK).is_file() and (repo / POST_HOOK).is_file(), "the draft wrote no hook (AC-421)"
    assert lines(result)[0] == f"drafted {CONFIG}" and lines(result)[-6:] == [
        f"wrote {HOOK}", f"wrote {MERGE_HOOK}", f"wrote {POST_HOOK}", f"wrote {REWRITE_HOOK}", WROTE_FETCH, LANDING_NEXT], shown(result)
    (repo / CONFIG).unlink()
    answer = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json")
    assert answer.code == 0, shown(answer)
    assert [step["step"] for step in answer.json()["steps"]] == ["draft", "hooks"], shown(answer)
    assert answer.json()["next"] == answer.drafted()["next"] == LANDING_NEXT.removeprefix("next: "), shown(answer)


def test_ac285_a_configuration_on_no_commit_of_main_stops_the_chain_with_the_drafts_next(world):
    repo, remote = clone(world)
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    before = state(world, repo, remote)
    result = world.tessr(repo, "init")
    assert result.code == 1, shown(result)
    assert state(world, repo, remote) == before, f"init wrote something:\n{shown(result)}"
    assert lines(result) == [f"unchanged {CONFIG}", f"unchanged {HOOK}", f"unchanged {MERGE_HOOK}", f"unchanged {POST_HOOK}", f"unchanged {REWRITE_HOOK}", UNCHANGED_FETCH], \
        shown(result)
    assert "error[E-CONFIG-SOURCE]" in result.err and result.err.rstrip("\n").splitlines()[-1] == f"  {LANDING_NEXT}", \
        shown(result)
    answer = world.tessr(repo, "init", "--json")
    assert (answer.json()["refused"], answer.error()["code"]) == ("validate", "E-CONFIG-SOURCE"), shown(answer)
    assert answer.code == 1 and "next" not in answer.json(), shown(answer)


def test_ac285_in_local_mode_a_default_branch_with_no_commit_stops_the_chain_with_the_drafts_next(world):
    repo = world.repo("solo")
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    hooks = (repo / HOOK).read_bytes(), (repo / MERGE_HOOK).read_bytes(), (repo / POST_HOOK).read_bytes()
    result = world.tessr(repo, "init")
    assert result.code == 1, shown(result)
    assert lines(result) == [f"unchanged {CONFIG}", f"unchanged {HOOK}", f"unchanged {MERGE_HOOK}", f"unchanged {POST_HOOK}", f"unchanged {REWRITE_HOOK}"], shown(result)
    assert "error[E-CONFIG-SOURCE]" in result.err and result.err.rstrip("\n").splitlines()[-1] == \
        '  next: git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && tessr init', shown(result)
    assert world.git(repo, "for-each-ref") == "", shown(result)
    assert ((repo / HOOK).read_bytes(), (repo / MERGE_HOOK).read_bytes(), (repo / POST_HOOK).read_bytes()) == hooks, "the run wrote a hook"
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")
    again = world.tessr(repo, "init")
    assert again.code == 0 and lines(again)[:2] == [f"unchanged {CONFIG}", "valid (default)"], shown(again)
    assert (repo / HOOK).is_file(), shown(again)


def refused_next(world, repo: Path) -> str:
    """The `next:` of `tessr init` refused at its validation, which writes nothing; the same as its `--json` error's."""
    result = world.tessr(repo, "init")
    assert result.code == 1 and "error[E-CONFIG-SOURCE]" in result.err, shown(result)
    answer = world.tessr(repo, "init", "--json")
    assert (answer.json()["refused"], answer.error()["code"]) == ("validate", "E-CONFIG-SOURCE"), shown(answer)
    text = result.err.rstrip("\n").splitlines()[-1].removeprefix("  next: ")
    assert answer.error()["next"] == text, shown(answer)
    return text


def test_ac285_in_local_mode_on_another_branch_the_next_lands_the_commit_on_the_default_branch(world):
    repo = world.repo("solo")
    write_lf(repo / "README.md", "solo\n")
    world.commit_all(repo, "a first commit")
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    world.git(repo, "switch", "-q", "-c", "feature")
    assert refused_next(world, repo) == ('git add .tessera/registries.toml && git commit -m "Declare Tessera registries"'
                                         ' -- .tessera/registries.toml; then land '
                                         "that commit on main (merge or cherry-pick), and set up this clone: tessr init")
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")
    assert refused_next(world, repo) == ("land the commit of .tessera on main (merge or cherry-pick), and set up "
                                         "this clone: tessr init")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "feature")
    world.git(repo, "switch", "-q", "feature")
    again = world.tessr(repo, "init")
    assert again.code == 0 and lines(again)[:2] == [f"unchanged {CONFIG}", "valid (default)"], shown(again)


def test_ac285_a_configuration_committed_and_not_landed_gets_a_next_with_no_commit(world):
    repo, remote = clone(world)
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")
    assert refused_next(world, repo) == "git push origin main && tessr init"
    world.git(repo, "switch", "-q", "-c", "feature")
    assert refused_next(world, repo) == ("land the commit of .tessera on main (merge or pull request), and set up "
                                         "this clone: git fetch origin && tessr init")
    world.git(repo, "push", "-q", "origin", "feature:main")
    world.git(repo, "fetch", "-q", "origin")
    assert world.tessr(repo, "init").code == 0


def test_ac285_once_on_main_init_validates_converges_and_installs_the_hook_in_order(world):
    repo, remote = clone(world)
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    landed(world, repo)
    result = world.tessr(repo, "init")
    assert result.code == 0, shown(result)
    assert lines(result) == [
        f"unchanged {CONFIG}",
        "valid (default)",
        "created ledger adr refs/tessera/alloc/adr",
        "adopted 1 in adr",
        "created directory design-notes docs/design-notes",
        "created ledger design-notes refs/tessera/alloc/design-notes",
        f"unchanged {HOOK}",
        f"unchanged {MERGE_HOOK}", f"unchanged {POST_HOOK}", f"unchanged {REWRITE_HOOK}",
        UNCHANGED_FETCH,
        AGENTS_GLOSS, AGENTS_LINE], shown(result)
    assert sorted(world.remote_refs(remote, "refs/tessera/alloc/")) == DECISIONS_REFS, world.remote_refs(remote)
    assert (repo / "docs/design-notes").is_dir() and (repo / HOOK).is_file(), shown(result)
    before = state(world, repo, remote)
    again = world.tessr(repo, "init")
    assert again.code == 0, shown(again)
    assert lines(again) == [f"unchanged {CONFIG}", "valid (default)", "converged: no action", f"unchanged {HOOK}",
                            f"unchanged {MERGE_HOOK}", f"unchanged {POST_HOOK}", f"unchanged {REWRITE_HOOK}", UNCHANGED_FETCH, AGENTS_GLOSS, AGENTS_LINE], shown(again)
    assert state(world, repo, remote) == before, f"init run twice changed something:\n{shown(again)}"
    steps = world.tessr(repo, "init", "--json").json()
    assert [step["step"] for step in steps["steps"]] == ["draft", "validate", "converge", "hooks"], steps
    assert "error" not in steps and steps["next"] == "tessr setup agents", steps


def test_ac285_a_configuration_validate_refuses_stops_the_chain_before_any_ledger_and_hook(world):
    repo, remote = clone(world)
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    unhooked(repo)
    text = (repo / CONFIG).read_text("utf-8")
    write_lf(repo / CONFIG, text.replace('prefix = "ADR"', 'prefix = "adr"'))
    landed(world, repo)
    alone = world.tessr(repo, "setup", "validate", "--json")
    assert alone.code == 1, shown(alone)
    result = world.tessr(repo, "init", "--json")
    assert result.code == alone.code, shown(result)
    assert result.json()["refused"] == "validate" and result.error() == alone.error(), shown(result)
    assert world.remote_refs(remote) == {} and world.git(repo, "for-each-ref", "refs/tessera") == "", shown(result)
    assert not (repo / HOOK).exists(), shown(result)


def test_ac285_a_convergence_that_refuses_stops_the_chain_before_the_hook(world):
    repo, remote = clone(world)
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    unhooked(repo)
    landed(world, repo)
    world.git(repo, "remote", "set-url", "origin", str(world.root / "gone.git"))
    alone = world.tessr(repo, "setup", "converge", "--json")
    assert alone.code != 0, shown(alone)
    result = world.tessr(repo, "init", "--json")
    assert result.code == alone.code, shown(result)
    assert result.json()["refused"] == "converge" and result.error()["code"] == alone.error()["code"], shown(result)
    assert [step["step"] for step in result.json()["steps"]] == ["draft", "validate"], shown(result)
    assert not (repo / HOOK).exists(), shown(result)


def test_ac285_a_hook_tessera_did_not_write_is_kept_with_its_notice_after_the_ledgers(world):
    """A pre-commit hook Tessera did not write, holding no line that runs the gate, is kept: the chain creates the
    ledgers, writes the other hook, names the kept one with its notice, and exits 0 (ADR-26.2.18)."""
    repo, remote = clone(world)
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    landed(world, repo)
    (repo / HOOK).write_bytes(FOREIGN_HOOK)
    result = world.tessr(repo, "init")
    assert result.code == 0 and result.err == "", shown(result)
    assert sorted(world.remote_refs(remote, "refs/tessera/alloc/")) == DECISIONS_REFS, shown(result)
    assert (repo / HOOK).read_bytes() == FOREIGN_HOOK, "init replaced a hook it did not write"
    assert lines(result)[-8:] == [
        f"unchanged {MERGE_HOOK}", f"unchanged {POST_HOOK}", f"unchanged {REWRITE_HOOK}",
        f"tessr: notice[hook]: {HOOK}: a pre-commit hook Tessera did not write, and tessr cannot see whether it runs "
        "tessr system pre-commit: commits are checked here only if it does",
        "  next: make this line the first command of that hook, or add it to the configuration of the tool that "
        'runs it: "tessr system pre-commit || exit $?"',
        UNCHANGED_FETCH, AGENTS_GLOSS, AGENTS_LINE], shown(result)


def test_ac285_a_preset_with_a_configuration_present_is_refused_and_the_file_kept(world):
    repo, remote = clone(world)
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    drafted = (repo / CONFIG).read_bytes()
    before = state(world, repo, remote)
    for preset in ("decisions", "full"):
        result = world.tessr(repo, "init", "--preset", preset, "--json")
        assert result.code == 1, shown(result)
        assert (result.json()["refused"], result.error()["code"]) == ("draft", "E-INIT-EXISTS"), shown(result)
        assert result.json()["steps"] == [], shown(result)
    assert (repo / CONFIG).read_bytes() == drafted and state(world, repo, remote) == before


def test_ac285_init_names_setup_agents_until_its_files_hold_this_builds_bytes(world):
    repo, remote = clone(world)
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    landed(world, repo)
    first = world.tessr(repo, "init")
    assert first.code == 0 and lines(first)[-2:] == [AGENTS_GLOSS, AGENTS_LINE], shown(first)
    assert world.tessr(repo, "setup", "agents").code == 0
    current = world.tessr(repo, "init")
    assert current.code == 0 and AGENTS_LINE not in lines(current) and AGENTS_GLOSS not in lines(current), \
        shown(current)
    assert lines(current)[-4:] == [f"unchanged {MERGE_HOOK}", f"unchanged {POST_HOOK}", f"unchanged {REWRITE_HOOK}", UNCHANGED_FETCH], shown(current)
    assert world.tessr(repo, "init", "--json").json()["next"] is None, "a complete set-up names a next"
    manifest = repo / PLUGIN_MANIFEST_PATH
    data = manifest.read_bytes()
    manifest.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    changed = world.tessr(repo, "init")
    assert changed.code == 0 and lines(changed)[-1] == AGENTS_LINE, shown(changed)


def test_ac285_each_setup_step_makes_its_own_change_and_no_other(world):
    repo, remote = clone(world)
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    unhooked(repo)
    landed(world, repo)
    before = state(world, repo, remote)
    validated = world.tessr(repo, "setup", "validate")
    assert (validated.code, lines(validated)) == (0, ["valid (default)"]), shown(validated)
    assert state(world, repo, remote) == before, "setup validate changed something"
    detected = world.tessr(repo, "setup", "detect")
    assert detected.code == 0, shown(detected)
    assert state(world, repo, remote) == before, f"setup detect changed something:\n{shown(detected)}"
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0 and lines(converged)[0] == "created ledger adr refs/tessera/alloc/adr", shown(converged)
    assert sorted(world.remote_refs(remote, "refs/tessera/alloc/")) == DECISIONS_REFS and not (repo / HOOK).exists(), shown(converged)
    after_converge = state(world, repo, remote)
    hooked = world.tessr(repo, "setup", "hooks")
    assert (hooked.code, lines(hooked)) == (0, [f"wrote {HOOK}", f"wrote {MERGE_HOOK}", f"wrote {POST_HOOK}", f"wrote {REWRITE_HOOK}", UNCHANGED_FETCH]), shown(hooked)
    files, refs, remote_refs, hook = state(world, repo, remote)
    assert (files, refs, remote_refs) == after_converge[:3] and hook is not None, "setup hooks changed something else"
    agents = world.tessr(repo, "setup", "agents", "--json")
    assert agents.code == 0, shown(agents)
    written = {item["path"] for item in agents.json()["files"]}
    files_after, refs_after, remote_after, hook_after = state(world, repo, remote)
    assert {path for path in files_after if files_after[path] != files.get(path)} == written, written
    assert (refs_after, remote_after, hook_after) == (refs, remote_refs, hook), "setup agents changed a ref or the hook"


# -- AC-299: the draft declares what it finds, and adr alone when it finds none ------------------------------------------

NO_RECOGNISED_FOLDER = ("README.md",)
"""A repository whose only markdown file is `README.md` at its root: no folder of documents (ADR-26.2.21)."""
ADR_ALONE = "drafted adr at docs/adr: 0 files, {PREFIX}-{n}.md"


def drafted_keys(repo: Path) -> list[str]:
    """The keys of the registries the drafted configuration declares, in the order it declares them."""
    return list(tomllib.loads((repo / CONFIG).read_text("utf-8")).get("registries", {}))


def test_ac299_without_a_preset_the_draft_declares_the_recognised_folders_alone(world):
    repo, _ = clone(world, files=("docs/adr/0001-use-postgres.md", "docs/wip/WIP-1.md"))
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    assert sorted(drafted_keys(repo)) == ["adr", "wip"], f"{drafted_keys(repo)}\n{shown(result)}"
    for key, path in (("adr", "docs/adr"), ("wip", "docs/wip")):
        assert any(line.startswith(f"drafted {key} at {path}: 1 file, ") for line in lines(result)), \
            f"no drafted line for {key}:\n{shown(result)}"


def test_ac299_with_no_recognised_folder_the_draft_declares_adr_alone(world):
    repo, _ = clone(world, files=NO_RECOGNISED_FOLDER)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    declared = tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]
    assert list(declared) == ["adr"], f"{list(declared)}\n{shown(result)}"
    adr = declared["adr"]
    assert (adr["prefix"], adr["title"], adr["storage"]["path"]) == \
        ("ADR", "Architecture decision records", "docs/adr"), adr
    assert lines(result) == [f"drafted {CONFIG}", "default branch: main", ADR_ALONE, f"wrote {HOOK}",
                             f"wrote {MERGE_HOOK}", f"wrote {POST_HOOK}", f"wrote {REWRITE_HOOK}", WROTE_FETCH, LANDING_NEXT], shown(result)


def test_ac299_a_preset_names_each_of_its_registries_with_no_file(world):
    repo, _ = clone(world, files=NO_RECOGNISED_FOLDER)
    result = world.tessr(repo, "init", "--defaults", "--preset", "decisions")
    assert result.code == 0, shown(result)
    assert sorted(drafted_keys(repo)) == ["adr", "design-notes"], f"{drafted_keys(repo)}\n{shown(result)}"
    assert "drafted design-notes at docs/design-notes: 0 files, {PREFIX}-{n}.md" in lines(result), shown(result)
    assert ADR_ALONE in lines(result), shown(result)
    (repo / CONFIG).unlink()
    answer = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json")
    proposals = answer.drafted()["proposals"]
    assert sorted(item["registry"] for item in proposals) == ["adr", "design-notes"], proposals
    assert all(item["declared"] and item["files"] == [] for item in proposals), proposals


@pytest.mark.parametrize("files", [("docs/adr/0001-use-postgres.md", "docs/wip/WIP-1.md"), NO_RECOGNISED_FOLDER],
                         ids=["folders", "none"])
@pytest.mark.parametrize("preset", [(), ("--preset", "decisions"), ("--preset", "planning"), ("--preset", "full")],
                         ids=["no-preset", "decisions", "planning", "full"])
def test_ac299_every_registry_the_draft_declares_has_its_drafted_line_before_the_next(world, files, preset):
    repo, _ = clone(world, files=files)
    result = world.tessr(repo, "init", "--defaults", *preset)
    assert result.code == 0, shown(result)
    printed = lines(result)
    assert printed[-1] == LANDING_NEXT, shown(result)
    for key in drafted_keys(repo):
        assert any(line.startswith(f"drafted {key} at ") for line in printed[:-1]), \
            f"[registries.{key}] has no drafted line:\n{shown(result)}"


# -- AC-299: folders recognised by their last component, numbered folders reported, no adr beside documents --------------

TECHNICAL_DOCS = ("technical_docs/adr/001-a.md", "technical_docs/adr/002-b.md", "technical_docs/adr/README.md",
                  "technical_docs/design_notes/DN-021-c.md", "technical_docs/design_notes/DN-102-d.md")
"""AC-299's repository whose documents live in `technical_docs`, as a real documentation repository's do."""
UNDECLARED = ("technical_docs/change_requests/CR-1-a.md", "technical_docs/change_requests/CR-2-b.md",
              "technical_docs/studies/001-a.md", "technical_docs/studies/002-b.md")
CR_LINE = ("not declared: technical_docs/change_requests holds 2 numbered documents: tessr setup declare "
           "technical_docs/change_requests --key change-requests --prefix CR")
STUDIES_COMMAND = "tessr setup declare technical_docs/studies --key studies --prefix <PREFIX>"
STUDIES_LINE = f"not declared: technical_docs/studies holds 2 numbered documents: {STUDIES_COMMAND}"
INIT_EMPTY = ("tessr: error[E-INIT-EMPTY]: .tessera/registries.toml: init recognises none of your folders of documents, "
              "and declares no registry at a folder that does not exist beside them; expected a folder it recognises, "
              "found 2 folders of documents, none recognised.\n"
              "  next: if your documents are in a folder, as a not declared: line above names it: tessr setup "
              "declare <folder> --prefix <PREFIX>; if you have none yet: mkdir -p docs/adr && tessr setup declare "
              "docs/adr\n")
CONVENTIONAL = "mkdir -p docs/adr && tessr setup declare docs/adr"


def configuration(repo: Path) -> dict:
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))


def test_ac299_a_folder_is_recognised_by_its_last_component_and_no_adr_is_drafted_beside_it(world):
    repo, _ = clone(world, files=TECHNICAL_DOCS)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    declared = configuration(repo)["registries"]
    assert sorted(declared) == ["adr", "design-notes"], f"{sorted(declared)}\n{shown(result)}"
    assert (declared["adr"]["prefix"], declared["adr"]["storage"]) == ("ADR", {
        "kind": "directory", "path": "technical_docs/adr", "file_name": "{n:03}-{title}.md",
        "exclude": ["README.md"]}), declared["adr"]
    notes = declared["design-notes"]
    assert (notes["prefix"], notes["title"], notes["storage"]) == ("DN", "Design notes", {
        "kind": "directory", "path": "technical_docs/design_notes", "file_name": "{PREFIX}-{n:03}-{title}.md"}), notes
    printed = lines(result)
    for line in ("drafted adr at technical_docs/adr: 2 files, {n:03}-{title}.md",
                 "drafted design-notes at technical_docs/design_notes: 2 files, {PREFIX}-{n:03}-{title}.md"):
        assert line in printed, f"no line {line!r}, the documents holding no link:\n{shown(result)}"
    assert "check_links" not in (repo / CONFIG).read_text("utf-8"), "no link C5 would refuse, so no check_links line"
    assert not (repo / "docs").exists(), f"init wrote at docs/adr:\n{shown(result)}"
    assert printed[-1] == LANDING_NEXT, shown(result)
    landed(world, repo)
    again = world.tessr(repo, "init")
    assert again.code == 0, shown(again)
    assert not (repo / "docs").exists(), f"the second run created docs/adr:\n{shown(again)}"


def test_ac299_a_numbered_folder_it_does_not_recognise_is_reported_with_the_declaration_that_declares_it(world):
    repo, _ = clone(world, files=(*TECHNICAL_DOCS, *UNDECLARED, "technical_docs/one/001-a.md",
                                  ".claude/notes/DN-1-x.md", ".claude/notes/DN-2-y.md", "docs/.hidden/001-a.md",
                                  "docs/.hidden/002-b.md"))
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    reported = [line for line in lines(result) if line.startswith("not declared: ")]
    assert reported == [CR_LINE, STUDIES_LINE], shown(result)
    assert sorted(configuration(repo)["registries"]) == ["adr", "design-notes"], shown(result)
    (repo / CONFIG).unlink()
    answer = world.tessr(repo, "init", "--defaults", "--json")
    numbered = [item for item in answer.drafted()["proposals"] if not item["declared"]]
    assert [(item["path"], item["declared"], item["reason"], item["command"]) for item in numbered] == [
        ("technical_docs/change_requests", False, "numbered", CR_LINE.split(": ", 2)[2]),
        ("technical_docs/studies", False, "numbered", STUDIES_COMMAND)], numbered


def test_ac299_folders_of_documents_none_recognised_refuse_init_empty_and_write_nothing(world, tmp_path):
    repo, remote = clone(world, files=("guide/intro.md", "technical_docs/studies/001-a.md",
                                       "technical_docs/studies/002-b.md"))
    before = state(world, repo, remote)
    result = world.tessr(repo, "init", "--defaults")
    assert (result.code, result.out, result.err) == (1, STUDIES_LINE + "\n", INIT_EMPTY), shown(result)
    assert state(world, repo, remote) == before, "a refused init wrote"
    ran = run_bounded(["sh", "-c", CONVENTIONAL], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, f"{CONVENTIONAL}: exit {ran.returncode}\n{ran.stdout}\n{ran.stderr}"
    written = configuration(repo)
    assert (written["schema"], written["project"], written["allocator"]) == (SCHEMA_VERSION, {"name": "acme"},
                                                                             {"remote": "origin"}), written
    assert written["registries"] == {"adr": {
        "prefix": "ADR", "title": "Architecture decision records", "counter_start": 1,
        "storage": {"kind": "directory", "path": "docs/adr"}}}, written["registries"]
    assert "check_links" not in (repo / CONFIG).read_text("utf-8"), (repo / CONFIG).read_text("utf-8")


PROSE = ("handbook/onboarding/welcome.md", "notes/weekly.md", "specs/payments.md", "README.md")
"""A repository whose documents are prose in folders `init` neither recognises nor finds numbered."""
PROSE_QUESTION = ("3 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision "
                  "records? [y/N]")
UNREPORTED_NEXT = ("if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; if you have "
                   "none yet: mkdir -p docs/adr && tessr setup declare docs/adr")
PROSE_REFUSAL = ("tessr: error[E-INIT-EMPTY]: .tessera/registries.toml: init recognises none of your folders of "
                 "documents, and creates docs/adr beside them only on a yes; expected a folder it recognises, or yes to "
                 "docs/adr, found 3 folders of documents, none numbered or recognised.\n"
                 f"  next: {UNREPORTED_NEXT}\n")


def test_ac299_beside_folders_of_prose_the_plan_asks_for_docs_adr_and_says_it_would_write_nothing(world, tmp_path):
    repo, remote = clone(world, files=PROSE)
    before = state(world, repo, remote)
    plan = world.tessr(repo, "init", "--plan")
    assert (plan.code, plan.err) == (0, ""), shown(plan)
    assert lines(plan) == ["init would ask, and this plan takes each default in brackets:", "  Project name [acme]",
                           "  Scope [acme] (from origin's URL)", f"  {PROSE_QUESTION}", "would write nothing: no registry declared",
                           f"next: {UNREPORTED_NEXT}"], shown(plan)
    assert state(world, repo, remote) == before, f"a plan wrote:\n{shown(plan)}"
    defaults = world.tessr(repo, "init", "--defaults")
    assert (defaults.code, defaults.out, defaults.err) == (1, "", PROSE_REFUSAL), shown(defaults)
    assert state(world, repo, remote) == before, f"a refused init wrote:\n{shown(defaults)}"
    ran = run_bounded(["sh", "-c", CONVENTIONAL], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, f"{CONVENTIONAL}: exit {ran.returncode}\n{ran.stdout}\n{ran.stderr}"
    assert sorted(configuration(repo)["registries"]) == ["adr"], (repo / CONFIG).read_text("utf-8")


def test_ac299_the_same_repository_with_a_folder_it_recognises_drafts_there_and_nothing_at_docs_adr(world):
    repo, _ = clone(world, files=("guide/intro.md", "technical_docs/studies/001-a.md",
                                  "technical_docs/studies/002-b.md", "technical_docs/adr/001-x.md"))
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    assert STUDIES_LINE in lines(result), shown(result)
    declared = configuration(repo)["registries"]
    assert list(declared) == ["adr"] and declared["adr"]["storage"]["path"] == "technical_docs/adr", declared
    assert not (repo / "docs").exists(), shown(result)


def test_ac299_the_first_of_two_folders_recognised_as_one_key_is_drafted_and_the_other_reported(world):
    repo, _ = clone(world, files=("decisions/adr/001-a.md", "technical_docs/adr/001-b.md"))
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    assert configuration(repo)["registries"]["adr"]["storage"]["path"] == "decisions/adr", shown(result)
    assert "not declared: adr at technical_docs/adr (adr already declared at decisions/adr)" in lines(result), \
        shown(result)


def test_ac299_a_reported_folder_never_names_a_key_or_a_prefix_the_draft_or_a_line_above_takes(world):
    repo, _ = clone(world, files=("docs/adr/0001-a.md", "notes/ADR-1-x.md", "notes/ADR-2-y.md",
                                  "one/studies/001-a.md", "one/studies/002-b.md", "two/studies/001-a.md",
                                  "two/studies/002-b.md"))
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    reported = [line for line in lines(result) if line.startswith("not declared: ")]
    assert reported == [
        "not declared: notes holds 2 numbered documents: tessr setup declare notes --key notes --prefix <PREFIX>",
        "not declared: one/studies holds 2 numbered documents: tessr setup declare one/studies --key studies "
        "--prefix <PREFIX>",
        "not declared: two/studies holds 2 numbered documents: tessr setup declare two/studies --key <key> "
        "--prefix <PREFIX>"], shown(result)


ONCE_INIT = "; then, once adopted: tessr init"
"""The clause a declaration's `next:` ends with, once a configuration has landed, while the gate runs on no hook: `init`
runs once the plan is applied (ADR-26.2.24.7's rule 1), never joined to the plan, which grants nothing."""
FIRST_ROUTE = ('next: git add .tessera/registries.toml && git commit -m "Declare Tessera registries"'
               ' -- .tessera/registries.toml && git push origin '
               "main && tessr init")
"""A declaration's `next:` while the default branch holds no configuration (AC-519): the first landing's line, which
names no adoption, as every `next:` of that state does."""
TESSERA_HOOK = b"#!/bin/sh\n# Tessera pre-commit hook"
TESSERA_MERGE_HOOK = b"#!/bin/sh\n# Tessera pre-merge-commit hook"


def run_line(world, repo: Path, line: str, tmp_path: Path):
    """`line`, a `next:` line less its `next: `, run as printed with `sh` from the repository root, `tessr` on PATH;
    the repository's engine, which the line may start, is stopped at teardown."""
    if repo not in world.clones:
        world.clones.append(repo)
    return run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def ran_shown(ran) -> str:
    return f"exit {ran.returncode}\nstdout:\n{ran.stdout}\nstderr:\n{ran.stderr}"


def test_ac299_the_route_from_init_empty_ends_with_tessr_init_and_the_hooks_installed(world, tmp_path):
    repo, _ = clone(world, files=("guide/intro.md", "technical_docs/studies/001-a.md",
                                  "technical_docs/studies/002-b.md"))
    assert world.tessr(repo, "init", "--defaults").code == 1
    assert not any((repo / hook).exists() for hook in (HOOK, MERGE_HOOK, POST_HOOK)), "the fixture's clone holds a hook"
    declared = run_line(world, repo, CONVENTIONAL, tmp_path)
    printed = declared.stdout.splitlines()
    assert (declared.returncode, printed[-1]) == (0, FIRST_ROUTE), ran_shown(declared)
    ran = run_route(printed[-1][len("next: "):], lambda command: run_line(world, repo, command, tmp_path))
    assert ran.returncode == 0, ran_shown(ran)
    assert (repo / HOOK).read_bytes().startswith(TESSERA_HOOK), (repo / HOOK).read_bytes()
    assert (repo / MERGE_HOOK).read_bytes().startswith(TESSERA_MERGE_HOOK), (repo / MERGE_HOOK).read_bytes()
    assert ran.stdout.splitlines()[-1] == AGENTS_LINE, ran_shown(ran)


def test_ac299_the_declaration_that_creates_the_configuration_writes_the_hooks_and_still_ends_with_tessr_init(
        world, tmp_path):
    repo, _ = clone(world, files=("guide/intro.md", "technical_docs/studies/001-a.md",
                                  "technical_docs/studies/002-b.md"))
    declared = run_line(world, repo, CONVENTIONAL, tmp_path)
    assert (repo / HOOK).read_bytes().startswith(TESSERA_HOOK), ran_shown(declared)
    assert (repo / MERGE_HOOK).read_bytes().startswith(TESSERA_MERGE_HOOK), ran_shown(declared)
    assert (declared.returncode, declared.stdout.splitlines()[-1]) == (0, FIRST_ROUTE), \
        ran_shown(declared)


def test_ac299_once_the_configuration_landed_a_declaration_ends_with_the_adoption_where_the_hook_is_tesseras(
        world, tmp_path):
    repo, _ = clone(world, files=("guide/intro.md", "technical_docs/studies/001-a.md",
                                  "technical_docs/studies/002-b.md"))
    declared = run_line(world, repo, CONVENTIONAL, tmp_path)
    landed_route = run_route(declared.stdout.splitlines()[-1][len("next: "):],
                             lambda command: run_line(world, repo, command, tmp_path))
    assert landed_route.returncode == 0, ran_shown(landed_route)
    further = run_line(world, repo, "tessr setup declare technical_docs/studies --key studies --prefix ST", tmp_path)
    route = ('next: git add .tessera/registries.toml && git commit -m "Declare Tessera registries"'
             ' -- .tessera/registries.toml && git push origin '
             "main && tessr setup converge && tessr adopt technical_docs/studies --plan")
    assert (further.returncode, further.stdout.splitlines()[-1]) == (0, route), ran_shown(further)
    world.git(repo, "checkout", "-q", "--", ".tessera")
    (repo / HOOK).unlink()
    unhooked_run = run_line(world, repo, "tessr setup declare technical_docs/studies --key studies --prefix ST",
                            tmp_path)
    assert (unhooked_run.returncode, unhooked_run.stdout.splitlines()[-1]) == (0, f"{route}{ONCE_INIT}"), \
        ran_shown(unhooked_run)


ROOT_FILES = ("adr-001-use-adrs.md", "adr-002-cache.md", "README.md", "guide.txt")
"""Decision records at the repository root, named as adr-tools' lowercase form names them, beside a README."""
ROOT_DRAFTED = ("drafted: adr at the repository root: 2 numbered documents named by adr-{n:03}-{title}.md; the root's "
                "other markdown files are not candidates, links not judged")
ROOT_MOVES = ("mkdir -p docs/adr && git mv adr-001-use-adrs.md adr-002-cache.md docs/adr/ && tessr setup declare "
              "docs/adr", "mkdir -p docs/rfc && git mv rfc-001-c.md rfc-002-d.md docs/rfc/ && tessr setup declare "
              "docs/rfc --key rfc --prefix RFC")


def test_ac299_numbered_records_at_the_root_are_drafted_where_they_stand(world, tmp_path):
    repo, _ = clone(world, files=ROOT_FILES)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0 and ROOT_DRAFTED in lines(result), shown(result)
    storage = configuration(repo)["registries"]["adr"]["storage"]
    assert storage == {"kind": "directory", "path": ".", "candidates": "named", "file_name": "adr-{n:03}-{title}.md"}, \
        storage
    assert not (repo / "docs").exists(), shown(result)
    route = run_line(world, repo, lines(result)[-1][len("next: "):], tmp_path)
    assert (route.returncode, route.stdout.splitlines()[-1]) == (0, AGENTS_LINE), ran_shown(route)
    for entry_id, path in (("ADR-1", "adr-001-use-adrs.md"), ("ADR-2", "adr-002-cache.md")):
        resolved = world.tessr(repo, "resolve", entry_id, "--json")
        assert (resolved.code, resolved.json()["path"]) == (0, path), shown(resolved)
    assert world.git(repo, "ls-tree", "--name-only", "HEAD").split() == [".tessera", "README.md", "adr-001-use-adrs.md",
                                                                          "adr-002-cache.md", "guide.txt"]


def test_ac299_records_of_two_prefixes_at_the_root_are_each_moved_into_a_folder(world):
    repo, remote = clone(world, "two", files=(*ROOT_FILES, "rfc-001-c.md", "rfc-002-d.md"))
    before = state(world, repo, remote)
    result = world.tessr(repo, "init", "--defaults")
    expected = [f"not declared: the repository root holds 2 numbered documents ({prefix}), and one folder holds one "
                f"Registry, beside another prefix's records; move them into a folder and declare it: {move}"
                for prefix, move in zip(("ADR", "RFC"), ROOT_MOVES)]
    assert (result.code, lines(result)) == (1, expected), shown(result)
    assert "error[E-INIT-EMPTY]" in result.err and result.err.endswith(f"  next: {'; '.join(ROOT_MOVES)}\n"), \
        shown(result)
    assert state(world, repo, remote) == before, "a refused init wrote"
    planned = world.tessr(repo, "init", "--plan")
    assert planned.code == 0 and lines(planned)[3:5] == expected, shown(planned)
    assert "[registries" not in planned.out and all(f"# {move}" in lines(planned) for move in ROOT_MOVES), \
        shown(planned)


def test_ac299_numbered_records_at_the_root_stating_no_prefix_name_their_own_declaration_as_next(world):
    """The root holds `0001-a.md` and `0002-b.md`, whose names state no prefix, and no folder of documents: the one
    `not declared:` line declares the root, and `E-INIT-EMPTY`'s `next:` is that line's command, led by the choice it
    leaves, never the generic line naming a folder."""
    repo, remote = clone(world, "bare-root", files=("0001-a.md", "0002-b.md", "README.md"))
    before = state(world, repo, remote)
    result = world.tessr(repo, "init", "--defaults")
    command = "tessr setup declare . --key <key> --prefix <PREFIX>"
    assert (result.code, lines(result)) == (1, [f"not declared: . holds 2 numbered documents: {command}"]), \
        shown(result)
    assert "error[E-INIT-EMPTY]" in result.err and result.err.endswith(
        f"  next: choose the key and the prefix of these records: {command}\n"), shown(result)
    assert state(world, repo, remote) == before, "a refused init wrote"


def test_ac299_a_hook_tessera_did_not_write_still_ends_the_route_with_tessr_init(world, tmp_path):
    repo, _ = clone(world, files=("guide/intro.md", "technical_docs/studies/001-a.md",
                                  "technical_docs/studies/002-b.md"))
    assert world.tessr(repo, "init", "--defaults").code == 1
    (repo / HOOK).write_bytes(FOREIGN_HOOK)
    declared = run_line(world, repo, CONVENTIONAL, tmp_path)
    assert declared.stdout.splitlines()[-1] == FIRST_ROUTE, ran_shown(declared)


UNTRACKED_DOCS = {"technical_docs/adr/001-a.md": "# A\n", "technical_docs/adr/002-b.md": "# B\n",
                  "notes/todo.md": "# Todo\n", "build/adr/001-x.md": "# X\n", ".gitignore": "build/\n"}
FIRST_COMMIT_NEXT = ("next: git add .tessera/registries.toml technical_docs/adr/001-a.md technical_docs/adr/002-b.md && "
                     'git commit -m "Declare Tessera registries" -- .tessera/registries.toml technical_docs/adr/001-a.md '
                     "technical_docs/adr/002-b.md && tessr init")


def untracked_repo(world, name: str, files: dict[str, str]) -> Path:
    """A repository made by `git init`, no commit and no remote, holding `files`, none of them added."""
    repo = world.repo(name)
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    return repo


def test_ac299_before_a_first_commit_init_reads_what_git_add_would_add(world, tmp_path):
    repo = untracked_repo(world, "untracked", UNTRACKED_DOCS)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    declared = configuration(repo)["registries"]
    assert list(declared) == ["adr"] and declared["adr"]["storage"]["path"] == "technical_docs/adr", declared
    printed = lines(result)
    assert "drafted adr at technical_docs/adr: 2 files, {n:03}-{title}.md" in printed, shown(result)
    assert not (repo / "docs").exists(), f"init drafted at docs/adr:\n{shown(result)}"
    assert "build/adr" not in result.out, shown(result)
    assert printed[-1] == FIRST_COMMIT_NEXT, shown(result)
    ran = run_line(world, repo, printed[-1][len("next: "):], tmp_path)
    assert ran.returncode == 0, ran_shown(ran)
    entries = world.ledger_file(repo, "refs/tessera/alloc/adr", "entries")
    assert [line.split("\t")[:3] for line in entries.splitlines()] == [
        ["1", "active", "001-a.md"], ["2", "active", "002-b.md"]], entries
    status = world.git(repo, "status", "--porcelain=v1", "--untracked-files=all")
    assert "?? notes/todo.md" in status.splitlines(), status


def test_ac299_before_a_first_commit_a_repository_whose_documents_are_all_ignored_gets_docs_adr(world):
    repo = untracked_repo(world, "ignored", {"build/adr/001-x.md": "# X\n", "build/notes/a.md": "# A\n",
                                             ".gitignore": "build/\n"})
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    assert configuration(repo)["registries"]["adr"]["storage"]["path"] == "docs/adr", shown(result)
    assert lines(result)[-1] == 'next: git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && tessr init', \
        shown(result)


# -- AC-299: a second numbering of a drafted prefix is reported with the exclusion the draft holds, never offered as a
# Registry ---------------------------------------------------------------------------------------------------------------

HISTORY_LINE = ("excluded: technical_docs/history/notes-v1 holds 2 numbered documents titled under DN, the prefix of "
                'design-notes at technical_docs/design_notes: "technical_docs/history/notes-v1/**" is in '
                "citations.exclude")
"""AC-299's line for the second numbering under `--defaults`, which drafts its exclusion; `--plan` prints it with
`would exclude:` in place of `excluded:`."""


def titled(world, files: dict[str, str]) -> tuple[Path, Path]:
    """`clone`, its files holding the given root titles."""
    remote = world.bare("acme.git")
    seed = world.repo("acme-seed")
    for rel, title in files.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, f"# {title}\n\nText.\n")
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, "acme"), remote


HISTORY = {"technical_docs/design_notes/DN-001-a.md": "DN-1 — A", "technical_docs/design_notes/DN-002-b.md": "DN-2 — B"}
"""A drafted Registry, `design-notes`, prefix `DN`: an example whose ids this repository's own registries never cite."""


HISTORY_STRICT = ('would draft cite_policy = "strict" for design-notes: the tree holds another numbering of DN '
                  "(technical_docs/history/notes-v1 …), so a padded id is refused, never read as DN's; set cite_policy "
                  '= "relaxed" to read every padding')
"""The line of the strict cite policy `--plan` would draft beside that second numbering (ADR-26.2.21, RUL-183.1)."""


@pytest.mark.parametrize(("first", "second"), [("DN-41 — A", "DN-42 — B"), ("DN 0041: A", "DN 0042 — B"),
                                               ("DN-0041 A", "DN-0042 B")])
def test_ac299_a_folder_titled_under_a_drafted_prefix_is_reported_with_its_exclusion_and_no_declaration(
        world, first, second):
    """A title states the drafted prefix as ADR-26.2.21 reads it: `-` or one space, digits padded or not, then the end,
    `:`, ` —` or a space among the separators it takes."""
    repo, _ = titled(world, {**HISTORY, "technical_docs/history/notes-v1/041-a.md": first,
                             "technical_docs/history/notes-v1/042-b.md": second})
    planned = world.tessr(repo, "init", "--plan")
    assert planned.code == 0, shown(planned)
    reported = [line for line in planned.out.split("would write .tessera/registries.toml:\n", 1)[0].splitlines()
                if not line.startswith(("init would ask", "  "))]
    assert reported == [HISTORY_LINE.replace("excluded: ", "would exclude: ", 1), HISTORY_STRICT], shown(planned)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    reported = [line for line in lines(result) if line.startswith(("not declared: ", "excluded: ", "judged as it "))]
    assert reported == [HISTORY_LINE], shown(result)
    assert "tessr setup declare" not in result.out and "if it is a history" not in result.out, shown(result)
    assert [line for line in lines(result) if "citations.exclude" in line] == [HISTORY_LINE], \
        f"no line advises the exclusion the draft holds:\n{shown(result)}"
    written = configuration(repo)
    assert written.get("citations") == {"exclude": ["technical_docs/history/notes-v1/**"]}, \
        f"every default excludes a second numbering (ADR-26.2.23):\n{written}"
    assert list(written["registries"]) == ["design-notes"], written
    (repo / CONFIG).unlink()
    answer = world.tessr(repo, "init", "--defaults", "--json")
    item = next(item for item in answer.drafted()["proposals"] if not item["declared"])
    assert (item["path"], item["reason"], item["prefix"], item["exclude"], "command" in item) == (
        "technical_docs/history/notes-v1", "second-numbering", "DN", "technical_docs/history/notes-v1/**", False), item


@pytest.mark.parametrize(("first", "second"), [("Old 41 — A", "Old 42 — B"), ("Dn 41: A", "Dn 42: B"),
                                               ("The DN 41 review", "The DN 42 review")])
def test_ac299_a_folder_whose_titles_state_no_prefix_gets_the_declaration_of_any_numbered_folder(world, first, second):
    """A title states no prefix when it does not begin with the prefix exactly, in its case (ADR-26.2.21)."""
    repo, _ = titled(world, {**HISTORY, "technical_docs/history/notes-v1/041-a.md": first,
                             "technical_docs/history/notes-v1/042-b.md": second})
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0, shown(result)
    assert [line for line in lines(result) if line.startswith("not declared: ")] == [
        "not declared: technical_docs/history/notes-v1 holds 2 numbered documents: tessr setup declare "
        "technical_docs/history/notes-v1 --key notes-v1 --prefix <PREFIX>"], shown(result)


# -- AC-285: init --plan says what init would do from the same state ----------------------------------------------

LEXICON = "# Names\n\n| Name | Meaning |\n|---|---|\n| Ledger | The record of numbers. |\n"
WRITES = {"created ": "would create ", "published ": "would publish ", "recorded ": "would record ",
          "wrote ": "would write ", "adopted ": "would adopt "}
"""Each verb a run prints for a write, and the words its plan prints in its place (ADR-26.2.24.3, ADR-26.2.24.9)."""
KEPT = ("unchanged ", "valid ", "converged: ")
ONCE = "once .tessera/registries.toml lands on origin/main, tessr init would create ledger lexicon"
FIRST_NAME = "TERM" + "-1"
"""The fixture's first name, spelled so that this file, in this repository's citation scope, cites no number of its
Global registry."""
BIND = f'  would bind "Ledger" to {FIRST_NAME}: 1 citation in 1 file'


KINDS = [("create-directory", {"path": "docs/adr"}, "created directory adr docs/adr"),
       ("init-ledger", {"ref": "refs/tessera/alloc/adr"}, "created ledger adr refs/tessera/alloc/adr"),
       ("adopt-ledger", {"ref": "refs/tessera/alloc/adr"}, "adopted into ledger adr refs/tessera/alloc/adr"),
       ("publish-ledger", {"ref": "refs/tessera/alloc/adr"}, "published ledger adr refs/tessera/alloc/adr"),
       ("publish-floors", {"ref": "refs/tessera/floor/DOC", "prefix": "DOC", "counter": 2}, "published floor DOC at 2"),
       ("publish-floors", {"ref": "refs/tessera/cleared"}, "published the clear's witness"),
       ("put-back-ledger", {"ledger": "0123456789ab" + "c" * 28}, "put back ledger adr at 0123456789ab"),
       ("record-prefix", {"ref": "refs/tessera/alloc/adr"}, "recorded prefix adr refs/tessera/alloc/adr"),
       ("record-start", {"ref": "refs/tessera/alloc/adr"}, "recorded start adr refs/tessera/alloc/adr"),
       ("record-removed", {"ref": "refs/tessera/alloc/adr"}, "recorded removed numbers adr refs/tessera/alloc/adr"),
       ("merge-union", {"path": "docs/risks.md"}, "wrote union merge adr docs/risks.md")]
"""Each kind of action a convergence takes, what locates it, and the line the run prints for it (ADR-26.2.24.9)."""


def test_a_convergence_says_each_action_with_a_verb_in_the_past_and_its_plan_with_would() -> None:
    """ADR-26.2.24.9: an answer holding every kind of action prints the seven lines of the section's table, ADR-13.2's
    for the records Local mode wrote and ADR-2.2's for a Ledger put back, a verb in the past tense, the thing, the key, then the path, the ref or the head, and no line starting `did `; its plan prints
    each with `would` and the verb's base form; the two are equal once each `would <verb>` is read for its past
    tense; and the table names every kind the engine makes, so none is printed as its kind."""
    actions = [{"action": kind, "registry": "adr", **where} for kind, where, _ in KINDS]
    ran = _text("setup converge", {"plan": False, "actions": actions}, UNPAINTED).splitlines()
    assert ran == [line for _, _, line in KINDS], ran
    assert [line for line in ran if line.startswith("did ")] == [], ran
    planned = _text("setup converge", {"plan": True, "actions": actions}, UNPAINTED).splitlines()
    assert planned == ["would create directory adr docs/adr", "would create ledger adr refs/tessera/alloc/adr",
                       "would adopt into ledger adr refs/tessera/alloc/adr",
                       "would publish ledger adr refs/tessera/alloc/adr",
                       "would publish floor DOC at 2", "would publish the clear's witness",
                       "would put back ledger adr at 0123456789ab",
                       "would record prefix adr refs/tessera/alloc/adr",
                       "would record start adr refs/tessera/alloc/adr",
                       "would record removed numbers adr refs/tessera/alloc/adr",
                       "would write union merge adr docs/risks.md"], planned
    past = {"would create ": "created ", "would publish ": "published ", "would record ": "recorded ",
            "would write ": "wrote ", "would adopt ": "adopted ", "would put back ": "put back "}
    assert [next(done + line[len(would):] for would, done in past.items() if line.startswith(would))
            for line in planned] == ran
    source = Path(converge.__file__).read_text("utf-8") + Path(service.__file__).read_text("utf-8")
    made = set(re.findall(r'Action\("([a-z-]+)"', source)) | set(re.findall(r'\{"action": "([a-z-]+)"', source))
    made |= {getattr(converge, name) for name in re.findall(r"\bAction\(([A-Z_]+),", source)}
    assert made == {*CONVERGED, "put-back-ledger"} == {kind for kind, _, _ in KINDS}, (sorted(made), sorted(CONVERGED))


def test_a_new_ledger_that_numbers_existing_files_says_how_many() -> None:
    """ADR-26.2.24.9 as amended: an `init-ledger` whose `adopted` list holds rows is followed by `adopted
    <n> in <key>`, `would adopt <n> in <key>` under `--plan`; one that adopts nothing adds no line."""
    adopted = [{"id": f"ADR-{number}", "path": f"doc/adr/000{number}-x.md", "blob": "0" * 40} for number in (1, 2, 3)]
    actions = [{"action": "init-ledger", "registry": "adr", "ref": "refs/tessera/alloc/adr", "adopted": adopted},
               {"action": "init-ledger", "registry": "notes", "ref": "refs/tessera/alloc/notes", "adopted": []}]
    ran = _text("setup converge", {"plan": False, "actions": actions}, UNPAINTED).splitlines()
    assert ran == ["created ledger adr refs/tessera/alloc/adr", "adopted 3 in adr",
                   "created ledger notes refs/tessera/alloc/notes"], ran
    planned = _text("setup converge", {"plan": True, "actions": actions}, UNPAINTED).splitlines()
    assert planned == ["would create ledger adr refs/tessera/alloc/adr", "would adopt 3 in adr",
                       "would create ledger notes refs/tessera/alloc/notes"], planned


def planned_then_run(world, repo: Path, remote: Path) -> tuple[list[str], list[str]]:
    """`tessr init --plan`, which changes no file, index entry or ref, then `tessr init`; their lines."""
    before = (state(world, repo, remote), world.git(repo, "ls-files", "-s"))
    plan = world.tessr(repo, "init", "--plan")
    assert plan.code == 0, shown(plan)
    assert (state(world, repo, remote), world.git(repo, "ls-files", "-s")) == before, f"the plan wrote:\n{shown(plan)}"
    run = world.tessr(repo, "init")
    assert run.code == 0, shown(run)
    return lines(plan), lines(run)


def assert_plan_says_the_run(plan: list[str], run: list[str]) -> None:
    """Every line of the run starting with a verb of `WRITES` is in the plan with its `would` form in its place, in the same order,
    and every line starting `unchanged `, `valid ` or `converged: ` is in the plan as it is. The question a new Ledger asks is no step."""
    written = tuple(WRITES)
    expected = [WRITES[line.split(" ", 1)[0] + " "] + line.split(" ", 1)[1] if line.startswith(written) else line
                for line in run if line.startswith(written + KEPT)]
    said = [line for line in plan if line.startswith(("would ",) + KEPT) and not line.startswith("would ask: ")]
    assert said == expected, f"the plan's steps are not the run's:\nplan: {plan}\nrun:  {run}"


def test_ac285_init_plan_says_what_init_would_do_in_each_state_of_the_global_registry(world):
    """ADR-26.2.24.3, AC-285: `docs/lexicon.md` holds `Ledger`, cited once; the Global registry `lexicon` declared in the
    working tree, then committed and not pushed: the plan holds `converged: no action` and no `would create ledger`,
    then, after its steps, the creation under the line saying when, its binding, and the configuration line last;
    landed: `would create ledger lexicon` with its binding and `would write union merge`, and no `once ` line. In each state the
    plan's steps are the run's, in `would` form."""
    repo, remote = clone(world, "lexicon", ("docs/adr/0001-use-postgres.md",))
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    landed(world, repo)
    assert world.tessr(repo, "init").code == 0
    write_lf(repo / "docs/lexicon.md", LEXICON)
    write_lf(repo / "docs/adr/0001-use-postgres.md", "# 0001-use-postgres\n\nThe Ledger is kept.\n")
    world.git(repo, "add", "docs")
    world.git(repo, "commit", "-q", "-m", "a lexicon")
    world.git(repo, "push", "-q", "origin", "main")
    declared = world.tessr(repo, "setup", "declare", "docs/lexicon.md", "--global")
    assert declared.code == 0, shown(declared)

    for label in ("declared in the working tree", "committed and not pushed"):
        if label == "committed and not pushed":
            world.git(repo, "add", CONFIG)
            world.git(repo, "commit", "-q", "-m", "Declare the global registry")
        plan, run = planned_then_run(world, repo, remote)
        assert_plan_says_the_run(plan, run)
        assert "converged: no action" in plan and not [line for line in plan if line.startswith("would create ledger")], \
            f"{label}: {plan}"
        tail = plan[plan.index(ONCE):]
        assert tail[:2] == [ONCE, BIND] and len(tail) == 3 and tail[2].startswith("configuration: ") and \
            "takes effect once it lands on origin/main" in tail[2], f"{label}: {plan}"

    world.git(repo, "push", "-q", "origin", "main")
    plan, run = planned_then_run(world, repo, remote)
    assert_plan_says_the_run(plan, run)
    assert plan[plan.index("would create ledger lexicon refs/tessera/alloc/lexicon") + 1] == BIND, plan
    assert "would write union merge lexicon docs/lexicon.md" in plan and not [line for line in plan if line.startswith("once ")], \
        plan


def test_ac285_init_plan_on_a_clone_with_no_hook_says_it_would_write_it(world):
    """AC-285: on a clone whose configuration landed and which holds no hook, the plan holds `would write
    .git/hooks/pre-commit` and writes no file; the run then writes it."""
    repo, remote = clone(world)
    assert world.tessr(repo, "init", "--defaults", "--preset", "decisions").code == 0
    landed(world, repo)
    assert world.tessr(repo, "init").code == 0
    unhooked(repo)
    plan, run = planned_then_run(world, repo, remote)
    assert f"would write {HOOK}" in plan and f"wrote {HOOK}" in run, (plan, run)
    assert_plan_says_the_run(plan, run)
