"""AC-296 (ADR-26.2.12): `tessr setup agents` writes the `[mcp]` table admitting Claude Code where the project has
not written one and the configuration file equals the default branch's, says so after the plugin's load lines, and
ends with the `next:` that commits every file it manages that is not committed as written, whichever run wrote it, and
lands that commit; it writes nothing into a table the project wrote, nor beside a configuration change in flight.
AC-348 (ADR-26.2.21): it writes from the configuration the commit will hold, the working tree's; a move that leaves its
files naming another configuration starts its `next:` with `tessr setup agents`, `tessr status` names them in
`notice[agents]`, and that command's `next:` lands the files in the commit that lands the move."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.check import shim
from support.terminal import POSIX_ONLY, Asked, late_interrupted
from support.mcp import Mcp
from support.routes import run_route
from support.world import run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
AGENT_PATHS = ["AGENTS.md", "CLAUDE.md", "llms.txt", ".claude/skills/tessera/SKILL.md", ".claude/skills/tessera-map/SKILL.md",
               ".claude/plugins/tessera/.claude-plugin/plugin.json",
               ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md", ".claude/plugins/tessera/hooks/hooks.json",
               ".claude/plugins/.claude-plugin/marketplace.json"]
WRITTEN_PATHS = [*AGENT_PATHS, CONFIG]
COMMIT = f'git add {" ".join(WRITTEN_PATHS)} && git commit -m "Set up Tessera for agents" -- {" ".join(WRITTEN_PATHS)}'
TABLE = b'\n[mcp]\nclients = ["claude-code"]\n'
ADMITS = "[mcp] admits claude-code once this commit lands on main"
DRAFTS = ('an agent that handles Tessera should draft: the block tells it to, and policy.draft = "all" on main makes '
          "every branch draft")
"""The line `setup agents` prints before its `next:` (AC-480)."""
WITHHELD = "[mcp] does not list claude-code: the plugin's MCP server is refused until mcp.clients lists it"
DEFERRED = (f"[mcp] not written: {CONFIG} differs from main; run tessr setup agents again once that change "
            "lands")
RETIRED = "add this table to .tessera/registries.toml on the default branch"
"""The line an earlier build printed before the `[mcp]` table it never wrote (AC-296: no output holds it)."""
NOTES = '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n' \
        '[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n'


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def lines(result) -> list[str]:
    return result.out.splitlines()


def clean(world, repo: Path) -> None:
    status = world.git(repo, "status", "--porcelain", "--untracked-files=all")
    assert status == "", f"the fixture's working tree is not clean:\n{status}"


def set_up(world, name: str = "acme") -> Path:
    """A clone of a remote `origin` whose default branch `main` holds one decision record, set up by `tessr init
    --preset decisions` and the draft's `next:` (the `adr` registry, `ADR-1` adopted, the commit hook installed); no
    `[mcp]` table; checked out on `main`, the working tree clean."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    (seed / "docs/adr").mkdir(parents=True)
    write_lf(seed / "docs/adr/0001-use-postgres.md", "# Use Postgres\n")
    world.commit_all(seed, "a decision")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    repo = world.clone(remote, name)
    drafted = world.tessr(repo, "init", "--defaults", "--preset", "decisions")
    assert drafted.code == 0, shown(drafted)
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")
    world.git(repo, "push", "-q", "origin", "main")
    chain = world.tessr(repo, "init")
    assert chain.code == 0, shown(chain)
    assert b"[mcp]" not in (repo / CONFIG).read_bytes()
    clean(world, repo)
    return repo


def local_set_up(world, name: str = "solo") -> Path:
    """A repository with no remote, `main` holding the `decisions` preset's configuration in Local mode, the working
    tree clean."""
    repo = world.repo(name)
    write_lf(repo / "README.md", "# Solo\n")
    world.commit_all(repo, "a first commit")
    drafted = world.tessr(repo, "init", "--defaults", "--preset", "decisions")
    assert drafted.code == 0, shown(drafted)
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")
    chain = world.tessr(repo, "init")
    assert chain.code == 0, shown(chain)
    clean(world, repo)
    return repo


def restore(world, repo: Path) -> None:
    """The working tree as the commit checked out holds it: what `setup agents` wrote, undone."""
    world.git(repo, "checkout", "-q", "--", ".")
    world.git(repo, "clean", "-q", "-fd")
    clean(world, repo)


def agents(world, repo: Path):
    text = world.tessr(repo, "setup", "agents")
    assert text.code == 0, shown(text)
    assert not any(line.startswith(RETIRED) for line in lines(text)), shown(text)
    return text


def test_ac296_the_table_is_written_committed_by_the_next_line_and_admits_the_plugin(world, tmp_path):
    repo = set_up(world)
    before = (repo / CONFIG).read_bytes()
    text = agents(world, repo)
    name = repo.name
    assert lines(text) == [
        *(f"wrote {path}" for path in WRITTEN_PATHS),
        "load the Claude Code plugin for one session:",
        "  claude --plugin-dir .claude/plugins/tessera",
        "or install it, to keep it:",
        "  claude plugin marketplace add ./.claude/plugins",
        f"  claude plugin install tessera@tessera-{name}",
        ADMITS, DRAFTS,
        f"next: {COMMIT} && git push origin main"], shown(text)
    assert (repo / CONFIG).read_bytes() == before + TABLE, (repo / CONFIG).read_text("utf-8")
    restore(world, repo)
    payload = world.tessr(repo, "setup", "agents", "--json").json()
    assert payload["mcp"] == "written" and payload["next"] == f"{COMMIT} && git push origin main", payload
    assert "mcp_table" not in payload, payload

    ran = run_bounded(["sh", "-c", payload["next"]], cwd=repo, env={**world.env, **shim(tmp_path)},
                      capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"{payload['next']}: exit {ran.returncode}\n{ran.stdout}{ran.stderr}"
    clean(world, repo)
    assert world.git(repo, "rev-parse", "HEAD") == world.git(repo, "rev-parse", "refs/remotes/origin/main")
    session = Mcp(world, repo)
    assert "result" in session.initialized, session.initialized
    assert session.data("resolve", {"address": "ADR-1"})["address"] == "ADR-1"
    assert session.close() == 0

    again = agents(world, repo)
    assert lines(again) == [*(f"unchanged {path}" for path in WRITTEN_PATHS),
                            "load the Claude Code plugin for one session:",
                            "  claude --plugin-dir .claude/plugins/tessera",
                            "or install it, to keep it:",
                            "  claude plugin marketplace add ./.claude/plugins",
                            f"  claude plugin install tessera@tessera-{name}", DRAFTS], shown(again)
    payload = world.tessr(repo, "setup", "agents", "--json").json()
    assert (payload["mcp"], payload["next"]) == ("declared", None), payload
    clean(world, repo)


def test_ac296_run_again_before_the_commit_lands_its_next_line_still_names_it(world):
    """The `next:` follows the files, never the run that wrote them: run again before its commit, every file
    `unchanged`, the same commit; committed and not pushed, the push alone; pushed, none. The configuration file is
    named only while its one change is the `[mcp]` table: a change of the user's own beside it is left out."""
    repo = set_up(world)
    first = world.tessr(repo, "setup", "agents", "--json").json()
    assert first["next"] == f"{COMMIT} && git push origin main", first
    again = agents(world, repo)
    assert lines(again)[:len(WRITTEN_PATHS)] == [f"unchanged {path}" for path in WRITTEN_PATHS], shown(again)
    assert lines(again)[-1] == f"next: {COMMIT} && git push origin main", shown(again)
    world.git(repo, "add", *WRITTEN_PATHS)
    world.git(repo, "commit", "-q", "-m", "Set up Tessera for agents")
    committed = agents(world, repo)
    assert lines(committed)[-1] == "next: git push origin main", shown(committed)
    world.git(repo, "push", "-q", "origin", "main")
    pushed = world.tessr(repo, "setup", "agents", "--json").json()
    assert pushed["next"] is None, pushed

    other = set_up(world, "other")
    world.tessr(other, "setup", "agents")
    write_lf(other / CONFIG, (other / CONFIG).read_text("utf-8") + NOTES)
    mixed = world.tessr(other, "setup", "agents", "--json").json()
    assert mixed["next"] == f'git add {" ".join(AGENT_PATHS)}', mixed


def test_ac296_a_table_that_does_not_list_claude_code_is_withheld_and_kept(world):
    repo = set_up(world)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + '\n[mcp]\nclients = ["other"]\n')
    world.git(repo, "commit", "-q", "-am", "the project's own [mcp] table")
    world.git(repo, "push", "-q", "origin", "main")
    before = (repo / CONFIG).read_bytes()
    text = agents(world, repo)
    assert WITHHELD in lines(text) and ADMITS not in lines(text), shown(text)
    assert lines(text)[-1].startswith("next: git add AGENTS.md "), shown(text)
    assert CONFIG not in lines(text)[-1], shown(text)
    assert (repo / CONFIG).read_bytes() == before
    payload = world.tessr(repo, "setup", "agents", "--json").json()
    assert payload["mcp"] == "withheld", payload
    assert (repo / CONFIG).read_bytes() == before


def test_ac296_a_configuration_change_in_flight_defers_the_table(world):
    repo = set_up(world)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + NOTES)
    before = (repo / CONFIG).read_bytes()
    text = agents(world, repo)
    assert DEFERRED in lines(text) and ADMITS not in lines(text), shown(text)
    assert CONFIG not in lines(text)[-1], shown(text)
    assert (repo / CONFIG).read_bytes() == before
    payload = world.tessr(repo, "setup", "agents", "--json").json()
    assert payload["mcp"] == "deferred", payload
    assert (repo / CONFIG).read_bytes() == before


def test_ac296_the_next_line_names_the_landing_off_the_default_branch_and_in_local_mode(world):
    repo = set_up(world)
    world.git(repo, "checkout", "-q", "-b", "feature")
    text = agents(world, repo)
    assert lines(text)[-3:] == [
        ADMITS, DRAFTS, f"next: {COMMIT}; land that commit on main (merge or pull request)"], shown(text)

    solo = local_set_up(world)
    text = agents(world, solo)
    assert lines(text)[-3:] == [ADMITS, DRAFTS, f"next: {COMMIT}"], shown(text)
    restore(world, solo)
    world.git(solo, "checkout", "-q", "-b", "feature")
    text = agents(world, solo)
    assert lines(text)[-1] == f"next: {COMMIT}; land that commit on main (merge or cherry-pick)", shown(text)


# -- AC-348 (ADR-26.2.21): setup agents writes from the configuration the commit will hold ------------------------------

STALE = ["CLAUDE.md", "llms.txt", ".claude/skills/tessera/SKILL.md"]
NOTICE = f"notice[agents]: {', '.join(STALE)} name another configuration"
AGENTS_NEXT = "next: tessr setup agents"
MOVED = "technical_docs/adr"
STAGE_NEXT = f'next: git add {" ".join(STALE)}'
THE_MOVE = f"{MOVED}/0001-use-postgres.md .tessera/registries.toml docs/adr/0001-use-postgres.md"
MOVE_NEXT = (f'{AGENTS_NEXT} && git add {" ".join(STALE)} && git commit -m "Move adr to {MOVED}" -- {" ".join(STALE)} '
             f"{THE_MOVE} && git push origin main")
ORDER = ["CLAUDE.md", "llms.txt", ".claude/skills/tessera/SKILL.md", ".claude/skills/tessera-map/SKILL.md",
         ".claude/plugins/tessera/.claude-plugin/plugin.json", ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md",
         ".claude/plugins/tessera/hooks/hooks.json", ".claude/plugins/.claude-plugin/marketplace.json"]
"""Every file `tessr setup agents` manages in AC-348's fixture, in the order it prints them."""
SPECS_FILE = "docs/specs/wire-format.md"
DECLARE_NEXT = ("next: tessr setup agents && git add .tessera/registries.toml CLAUDE.md llms.txt "
                '.claude/skills/tessera/SKILL.md && git commit -m "Declare Tessera registries" -- '
                '.tessera/registries.toml CLAUDE.md llms.txt .claude/skills/tessera/SKILL.md && git push origin main && '
                "tessr setup converge && tessr adopt docs/specs --plan")


def notices(world, repo: Path) -> list[str]:
    """The lines of `tessr status` from its first notice on."""
    status = world.tessr(repo, "status")
    assert status.code == 0, shown(status)
    printed = status.out.splitlines()
    first = next((at for at, line in enumerate(printed) if line.startswith("notice[")), len(printed))
    return printed[first:]


def agents_fixture(world, name: str = "acme") -> Path:
    """AC-348's fixture: a clone of a remote `origin`, `main` checked out, `adr` declared at `docs/adr` holding `ADR-1`,
    a folder `technical_docs`, `docs/specs/wire-format.md`, and a `CLAUDE.md`; `tessr setup agents` has written its
    files and they are committed and pushed. The `[mcp]` table it appended is not: the configuration file stays the default branch's, with no
    `[mcp]` table, so the answer after a move is `deferred`, as AC-348 states it."""
    repo = set_up(world, name)
    write_lf(repo / "CLAUDE.md", "# Acme\n\nOur own notes.\n")
    (repo / "technical_docs").mkdir()
    write_lf(repo / "technical_docs/README.txt", "Technical documents.\n")
    (repo / "docs/specs").mkdir()
    write_lf(repo / SPECS_FILE, "# Wire format\n\nBytes.\n")
    world.git(repo, "add", "CLAUDE.md", "technical_docs/README.txt", SPECS_FILE)
    world.git(repo, "commit", "-q", "-m", "CLAUDE.md, technical_docs and docs/specs")
    written = world.tessr(repo, "setup", "agents", "--edit", "CLAUDE.md")
    assert written.code == 0, shown(written)
    world.git(repo, "checkout", "-q", "--", CONFIG)
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "Set up Tessera for agents")
    world.git(repo, "push", "-q", "origin", "main")
    clean(world, repo)
    assert not (repo / "AGENTS.md").exists(), "the block goes into CLAUDE.md, the one instruction file present"
    assert "docs/adr" in (repo / "CLAUDE.md").read_text("utf-8")
    return repo


def run_next(world, repo: Path, line: str, tmp_path: Path):
    """A `next:` line run as its reader runs it (`run_route`), each command line by a shell, an adoption's plan
    followed by its apply, with the commit hook calling this checkout."""
    assert line.startswith("next: "), line
    return run_route(line[len("next: "):], lambda command: run_bounded(
        ["sh", "-c", command], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8"))


def test_ac348_the_move_ends_on_one_commit_that_lands_the_files_with_the_move(world, tmp_path):
    repo = agents_fixture(world)
    assert not [line for line in notices(world, repo) if line.startswith("notice[agents]")], \
        "every file equal to what this build writes for the working tree's configuration: no notice"

    moved = world.tessr(repo, "registry", "move", "adr", "--path", MOVED)
    assert moved.code == 0, shown(moved)
    assert moved.out.splitlines()[-1] == MOVE_NEXT, shown(moved)

    printed = notices(world, repo)
    assert NOTICE in printed and printed[printed.index(NOTICE) + 1] == f"  {AGENTS_NEXT}", "\n".join(printed)

    rewritten = agents(world, repo)
    out = lines(rewritten)
    assert [f"wrote {path}" for path in STALE] == [line for line in out if line.startswith("wrote ")], \
        shown(rewritten)
    assert DEFERRED in out, f"the configuration differs from the default branch's: [mcp] deferred\n{rewritten.out}"
    assert out[-1] == STAGE_NEXT, shown(rewritten)
    assert b"[mcp]" not in (repo / CONFIG).read_bytes(), "no [mcp] table is written beside a change in flight"
    for path in STALE:
        text = (repo / path).read_text("utf-8")
        assert MOVED in text and "`docs/adr`" not in text and "(docs/adr)" not in text, f"{path}:\n{text}"
    assert not [line for line in notices(world, repo) if line.startswith("notice[agents]")], \
        "the command the notice names clears it"

    landed = run_next(world, repo, MOVE_NEXT, tmp_path)
    assert landed.returncode == 0, f"{MOVE_NEXT}: exit {landed.returncode}\n{landed.stdout}{landed.stderr}"
    clean(world, repo)
    committed = world.git(repo, "show", "-M", "--name-status", "--format=%s", "HEAD").splitlines()
    assert committed[0] == f"Move adr to {MOVED}", committed
    changes = sorted((line.split("\t")[0][:1], line.split("\t")[-1]) for line in committed[1:] if line)
    assert changes == sorted([*(("M", path) for path in [*STALE, CONFIG]), ("R", f"{MOVED}/0001-use-postgres.md")]), \
        f"one commit holds the staged move and the three files:\n{chr(10).join(committed)}"
    at_head = tomllib.loads(world.git(repo, "show", f"HEAD:{CONFIG}"))
    assert at_head["registries"]["adr"]["storage"]["path"] == MOVED, at_head
    for path in STALE:
        assert MOVED in world.git(repo, "show", f"HEAD:{path}"), path
    assert world.git(repo, "rev-parse", "HEAD") == world.git(repo, "rev-parse", "refs/remotes/origin/main"), \
        "the next pushed the commit"


def test_ac348_setup_agents_refuses_an_invalid_configuration_as_validate_does_and_writes_nothing(world):
    repo = agents_fixture(world, "invalid")
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('prefix = "ADR"', "prefix = 5", 1))
    before = {path: (repo / path).read_bytes() for path in [*STALE, CONFIG]}
    status = world.git(repo, "status", "--porcelain", "--untracked-files=all")
    validated = world.tessr(repo, "setup", "validate", "--worktree")
    assert validated.code != 0 and "next:" in validated.err, shown(validated)
    refused = world.tessr(repo, "setup", "agents")
    assert (refused.code, refused.out, refused.err) == (validated.code, "", validated.err), \
        f"setup agents:\n{shown(refused)}\nsetup validate --worktree:\n{shown(validated)}"
    assert {path: (repo / path).read_bytes() for path in before} == before, "writes nothing"
    assert world.git(repo, "status", "--porcelain", "--untracked-files=all") == status
    assert not [line for line in notices(world, repo) if line.startswith("notice[agents]")], \
        "a configuration that does not validate has no rendering: status names no file, check names the defect"


def test_setup_agents_renders_a_registry_the_working_tree_declares(world):
    """The rendering is the working tree's configuration, whatever the default branch declares: a Registry added and
    not landed is named, and the `[mcp]` table waits for it."""
    repo = agents_fixture(world, "added")
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + NOTES)
    stale = notices(world, repo)
    assert NOTICE in stale and stale[stale.index(NOTICE) + 1] == f"  {AGENTS_NEXT}", "\n".join(stale)
    written = world.tessr(repo, "setup", "agents", "--json")
    assert written.code == 0 and written.json()["mcp"] == "deferred", shown(written)
    assert "docs/notes" in (repo / "llms.txt").read_text("utf-8")
    assert not [line for line in notices(world, repo) if line.startswith("notice[agents]")]
    chained = world.tessr(repo, "init", "--json")
    assert chained.code == 0 and chained.json()["next"] is None, \
        f"init compares the files with the same rendering, the working tree's\n{shown(chained)}"


def test_a_file_setup_agents_never_wrote_names_no_configuration(world):
    """`notice[agents]` names only files present: a repository that never ran `setup agents` gets no notice, and its
    moves end on their own commit alone."""
    repo = set_up(world, "never")
    for path in ("AGENTS.md", "llms.txt"):
        assert not (repo / path).exists(), path
    moved = world.tessr(repo, "registry", "move", "adr", "--path", MOVED, "--json")
    assert moved.code == 0, shown(moved)
    assert moved.json()["next"] == f'git commit -m "Move adr to {MOVED}" -- {THE_MOVE} && git push origin main', shown(moved)
    assert not [line for line in notices(world, repo) if line.startswith("notice[agents]")]


def test_init_names_setup_agents_while_the_working_tree_configuration_does_not_validate(world):
    """`tessr init` compares the files with the same rendering: a configuration that does not validate has none, so it
    names `tessr setup agents`, which refuses with `tessr setup validate --worktree`'s `next:`."""
    repo = agents_fixture(world, "chain")
    chained = world.tessr(repo, "init", "--json")
    assert chained.code == 0 and chained.json()["next"] is None, shown(chained)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('prefix = "ADR"', "prefix = 5", 1))
    chained = world.tessr(repo, "init", "--json")
    assert chained.code == 0 and chained.json()["next"] == "tessr setup agents", shown(chained)


def test_a_plan_names_no_setup_agents_and_a_hand_edit_is_named_stale(world):
    """A file edited inside its block names another configuration too; a move's plan writes nothing, so it never ends
    with `next: tessr setup agents`, whatever the files hold."""
    repo = agents_fixture(world, "edited")
    claude = repo / "CLAUDE.md"
    write_lf(claude, claude.read_text("utf-8").replace("`docs/adr`", "`docs/decisions`", 1))
    printed = notices(world, repo)
    notice = "notice[agents]: CLAUDE.md name another configuration"
    assert notice in printed and printed[printed.index(notice) + 1] == f"  {AGENTS_NEXT}", "\n".join(printed)
    planned = world.tessr(repo, "registry", "move", "adr", "--path", MOVED, "--plan", "--json")
    assert planned.code == 0 and planned.json()["next"] is None, shown(planned)


def test_ac348_declare_chains_setup_agents_into_the_commit_it_names(world, tmp_path):
    repo = agents_fixture(world, "declared")
    declared = world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPEC")
    assert declared.code == 0, shown(declared)
    assert declared.out.splitlines()[-1] == DECLARE_NEXT, shown(declared)
    ran = run_next(world, repo, declared.out.splitlines()[-1], tmp_path)
    assert ran.returncode == 0, f"{DECLARE_NEXT}\nexit {ran.returncode}\n{ran.stdout}{ran.stderr}"
    assert "adopted SPEC-1\tdocs/specs/wire-format.md" in ran.stdout.splitlines(), ran.stdout
    committed = world.git(repo, "show", "--name-status", "--format=%s", "HEAD").splitlines()
    assert committed[0] == "Declare Tessera registries", committed
    assert sorted(line for line in committed[1:] if line) == sorted(f"M\t{path}" for path in [*STALE, CONFIG]), \
        f"one commit holds the declaration and the three files:\n{chr(10).join(committed)}"
    for path in STALE:
        assert "specs" in world.git(repo, "show", f"HEAD:{path}"), path
    assert world.git(repo, "rev-parse", "HEAD") == world.git(repo, "rev-parse", "refs/remotes/origin/main")
    assert not [line for line in notices(world, repo) if line.startswith("notice[agents]")]


def test_ac348_a_deleted_agent_file_is_never_stale(world, tmp_path):
    repo = agents_fixture(world, "deleted")
    world.git(repo, "rm", "-q", "llms.txt")
    world.git(repo, "commit", "-q", "-m", "No llms.txt")
    world.git(repo, "push", "-q", "origin", "main")
    chained = world.tessr(repo, "init", "--json")
    assert chained.code == 0 and chained.json()["next"] is None, \
        f"every file that exists is up to date: init names no setup agents for the one removed\n{shown(chained)}"
    moved = world.tessr(repo, "registry", "move", "adr", "--path", MOVED)
    assert moved.code == 0 and moved.out.splitlines()[-1] == MOVE_NEXT.replace(" llms.txt", ""), shown(moved)
    notice = "notice[agents]: CLAUDE.md, .claude/skills/tessera/SKILL.md name another configuration"
    assert notice in notices(world, repo), "\n".join(notices(world, repo))
    updated = world.tessr(repo, "setup", "agents")
    assert updated.code == 0, shown(updated)
    assert "llms.txt" not in updated.out, f"setup agents neither writes nor names a file the project removed\n" \
        f"{shown(updated)}"
    assert updated.out.splitlines()[-1] == STAGE_NEXT.replace(" llms.txt", ""), shown(updated)
    assert not (repo / "llms.txt").exists()
    assert "llms.txt" not in world.git(repo, "status", "--short", "--untracked-files=all")
    world.git(repo, "checkout", "HEAD~1", "--", "llms.txt")
    restored = world.tessr(repo, "setup", "agents")
    assert restored.code == 0 and "wrote llms.txt" in restored.out.splitlines(), shown(restored)
    assert MOVED in (repo / "llms.txt").read_text("utf-8"), "the file taken back from git is brought up to date"
    other = agents_fixture(world, "deleted-declare")
    world.git(other, "rm", "-q", "llms.txt")
    world.git(other, "commit", "-q", "-m", "No llms.txt")
    world.git(other, "push", "-q", "origin", "main")
    declared = world.tessr(other, "setup", "declare", "docs/specs", "--prefix", "SPEC")
    assert declared.code == 0, shown(declared)
    assert declared.out.splitlines()[-1] == DECLARE_NEXT.replace(" llms.txt", ""), shown(declared)
    ran = run_next(world, other, declared.out.splitlines()[-1], tmp_path)
    assert ran.returncode == 0, f"{declared.out.splitlines()[-1]}\nexit {ran.returncode}\n{ran.stdout}{ran.stderr}"
    assert "llms.txt" not in world.git(other, "status", "--short", "--untracked-files=all"), \
        "the chain leaves no untracked llms.txt behind"
    assert not (other / "llms.txt").exists()


def test_ac348_with_every_managed_file_removed_setup_agents_writes_them_all(world):
    repo = agents_fixture(world, "removed")
    managed = [line for line in world.git(repo, "ls-files", "llms.txt", ".claude").splitlines() if line]
    assert managed, "the fixture's setup wrote its files"
    world.git(repo, "rm", "-q", *managed)
    claude = repo / "CLAUDE.md"
    text = claude.read_text("utf-8")
    write_lf(claude, text[:text.index("<!-- tessera:begin")].rstrip("\n") + "\n")
    world.git(repo, "commit", "-q", "-am", "No agent files")
    chained = world.tessr(repo, "init", "--json")
    assert chained.code == 0 and chained.json()["next"] == "tessr setup agents", \
        f"none exists: init names the first setup\n{shown(chained)}"
    written = world.tessr(repo, "setup", "agents", "--edit", "CLAUDE.md")
    assert written.code == 0, shown(written)
    wrote = [line[len("wrote "):] for line in written.out.splitlines() if line.startswith("wrote ")]
    assert wrote == [*ORDER, CONFIG] and sorted(managed) == sorted(ORDER[1:]), shown(written)
    assert "<!-- tessera:begin" in claude.read_text("utf-8")
    chained = world.tessr(repo, "init", "--json")
    assert chained.code == 0 and chained.json()["next"] is None, shown(chained)


def test_ac348_with_no_configuration_on_the_default_branch_declare_names_no_setup_agents(world):
    remote = world.bare("bare-first.git")
    seed = world.repo("bare-first-seed")
    write_lf(seed / "CLAUDE.md", "# Acme\n\n<!-- tessera:begin -->\nan earlier block\n<!-- tessera:end -->\n")
    (seed / "docs/specs").mkdir(parents=True)
    write_lf(seed / SPECS_FILE, "# Wire format\n")
    world.commit_all(seed, "a first commit")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    repo = world.clone(remote, "first")
    declared = world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPEC")
    assert declared.code == 0, shown(declared)
    assert "tessr setup agents" not in declared.out.splitlines()[-1], shown(declared)
    refused = world.tessr(repo, "setup", "agents")
    assert refused.code != 0 and "error[E-CONFIG-SOURCE]" in refused.err, shown(refused)


def test_ac348_a_block_exists_only_where_its_file_holds_it(world):
    """An instruction file without the block is no managed file: once the setup is made, a new `AGENTS.md` is left as
    the project wrote it, and the block in `CLAUDE.md` is updated."""
    repo = agents_fixture(world, "blockless")
    write_lf(repo / "AGENTS.md", "# Agents\n\nOur own.\n")
    moved = world.tessr(repo, "registry", "move", "adr", "--path", MOVED)
    assert moved.code == 0, shown(moved)
    updated = world.tessr(repo, "setup", "agents")
    assert updated.code == 0 and "AGENTS.md" not in updated.out, shown(updated)
    assert (repo / "AGENTS.md").read_text("utf-8") == "# Agents\n\nOur own.\n"
    assert MOVED in (repo / "CLAUDE.md").read_text("utf-8")



# -- AC-377 (ADR-26.2.24.4): setup agents asks before it edits a file the project holds ---------------------------------

HELD_CLAUDE = "# Acme\n\nOur own notes.\n"
ASK_NEXT = ("to answer at a terminal: tessr setup agents; to answer in writing, read what it would add, then answer "
            "each file with --edit or --leave: tessr setup agents --plan")
CLAUDE_QUESTION = "Add this to CLAUDE.md? [Y/n]"


def held(world, name: str = "acme", claude: bool = True) -> Path:
    """AC-377's fixture: `set_up`, its default branch declaring `adr` with no `[mcp]` table, with a committed
    `CLAUDE.md` holding no Tessera block (none without `claude`) and no `llms.txt`."""
    repo = set_up(world, name)
    if claude:
        write_lf(repo / "CLAUDE.md", HELD_CLAUDE)
        world.git(repo, "add", "CLAUDE.md")
        world.git(repo, "commit", "-q", "-m", "Our CLAUDE.md")
        world.git(repo, "push", "-q", "origin", "main")
    return repo


def worktree_bytes(repo: Path) -> dict[str, bytes]:
    return {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(repo).parts}


@POSIX_ONLY
def test_ac377_at_a_terminal_it_shows_the_diff_asks_its_only_question_and_enter_writes_as_before(world):
    from support.terminal import Asked

    repo, twin = held(world), held(world, "twin")
    config = (repo / CONFIG).read_bytes()
    answered = world.tessr(twin, "setup", "agents", "--edit", "CLAUDE.md")
    assert answered.code == 0, shown(answered)
    terminal = Asked(world, repo, "setup", "agents")
    claude = terminal.answer(CLAUDE_QUESTION, "")
    assert claude.startswith("--- a/CLAUDE.md\n+++ b/CLAUDE.md\n@@ ") and "+<!-- tessera:begin" in claude, claude
    done = terminal.finish()
    assert done.code == 0 and b"? [Y/n]" not in done.out, done.shown()
    assert (repo / "CLAUDE.md").read_text("utf-8") == (twin / "CLAUDE.md").read_text("utf-8").replace("twin", "acme")
    assert (repo / CONFIG).read_bytes() == config + TABLE


@POSIX_ONLY
def test_ac377_n_leaves_claude_md_byte_unchanged_its_next_names_it_not_and_mcp_is_written(world):
    from support.terminal import Asked

    repo = held(world)
    config = (repo / CONFIG).read_bytes()
    terminal = Asked(world, repo, "setup", "agents")
    terminal.answer(CLAUDE_QUESTION, "n")
    done = terminal.finish()
    out = done.out.decode("utf-8")
    assert done.code == 0 and out.splitlines()[0] == " left CLAUDE.md unchanged", done.shown()
    assert (repo / "CLAUDE.md").read_text("utf-8") == HELD_CLAUDE
    assert (repo / CONFIG).read_bytes() == config + TABLE, done.shown()
    next_line = [line for line in out.splitlines() if line.startswith("next: ")]
    assert len(next_line) == 1 and "CLAUDE.md" not in next_line[0], done.shown()


def test_ac377_with_no_terminal_it_refuses_e_agents_ask_and_writes_nothing(world):
    repo = held(world)
    before = worktree_bytes(repo)
    result = world.tessr(repo, "setup", "agents")
    assert (result.code, result.out) == (1, ""), shown(result)
    assert result.err == ("tessr: error[E-AGENTS-ASK]: CLAUDE.md: setup agents would add Tessera's block to a file this "
                          "project holds, and no terminal is here to ask; expected a terminal, or an answer for each such "
                          f"file, found neither.\n  next: {ASK_NEXT}\n"), shown(result)
    assert worktree_bytes(repo) == before, "a refused setup agents wrote"


def test_ac377_the_plan_prints_every_file_and_under_claude_md_alone_its_diff_and_question(world):
    repo = held(world)
    before = worktree_bytes(repo)
    plan = world.tessr(repo, "setup", "agents", "--plan")
    assert plan.code == 0 and worktree_bytes(repo) == before, shown(plan)
    printed = plan.out.splitlines()
    for path in ["CLAUDE.md", *AGENT_PATHS[1:], CONFIG]:
        assert f"would write {path}" in printed, shown(plan)
    claude = printed.index("would write CLAUDE.md")
    assert printed[claude + 1] == "--- a/CLAUDE.md" and CLAUDE_QUESTION in printed[claude:printed.index(
        "would write llms.txt")], shown(plan)
    assert printed[-1] == f"would write {CONFIG}" and sum("? [Y/n]" in line for line in printed) == 1, shown(plan)


def test_ac377_the_written_answer_on_a_pipe_and_the_answers_no_file_needs(world):
    repo = held(world)
    config = (repo / CONFIG).read_bytes()
    result = world.tessr(repo, "setup", "agents", "--edit", "CLAUDE.md")
    assert result.code == 0, shown(result)
    assert "<!-- tessera:begin" in (repo / "CLAUDE.md").read_text("utf-8")
    assert (repo / CONFIG).read_bytes() == config + TABLE, shown(result)
    again = held(world, "again")
    before = worktree_bytes(again)
    for answer in (("--edit", "llms.txt"), ("--edit", CONFIG), ("--leave", CONFIG)):
        refused = world.tessr(again, "setup", "agents", "--edit", "CLAUDE.md", *answer)
        assert refused.code != 0 and refused.err.startswith(f"tessr: error[E-CLI-USAGE]: {' '.join(answer)}: "), \
            shown(refused)
    assert worktree_bytes(again) == before, "a refused answer wrote"


def test_ac377_without_claude_md_a_pipe_asks_nothing_creates_agents_md_and_writes_mcp(world):
    repo = held(world, claude=False)
    config = (repo / CONFIG).read_bytes()
    result = world.tessr(repo, "setup", "agents")
    assert result.code == 0 and result.err == "", shown(result)
    assert (repo / "AGENTS.md").is_file() and (repo / CONFIG).read_bytes() == config + TABLE, shown(result)


def test_ac377_a_block_between_tesseras_markers_and_its_own_files_are_written_without_a_question(world):
    repo = held(world)
    first = world.tessr(repo, "setup", "agents", "--edit", "CLAUDE.md")
    assert first.code == 0, shown(first)
    written = worktree_bytes(repo)
    claude = written["CLAUDE.md"].decode("utf-8")
    start, end = claude.index("<!-- tessera:begin"), claude.index("<!-- tessera:end -->")
    write_lf(repo / "CLAUDE.md", claude[:start] + "<!-- tessera:begin -->\nan earlier block\n" + claude[end:])
    owned = [".claude/skills/tessera/SKILL.md", ".claude/plugins/tessera/.claude-plugin/plugin.json"]
    for path in owned:
        write_lf(repo / path, "an earlier rendering\n")
    result = world.tessr(repo, "setup", "agents")
    assert result.code == 0 and "?" not in result.out, shown(result)
    assert all(worktree_bytes(repo)[path] == written[path] for path in ["CLAUDE.md", *owned]), shown(result)


@POSIX_ONLY
def test_ac377_an_end_of_input_at_a_question_writes_nothing_and_refuses(world):
    from support.terminal import Asked

    repo = held(world)
    before = worktree_bytes(repo)
    terminal = Asked(world, repo, "setup", "agents")
    terminal.end_input(CLAUDE_QUESTION)
    done = terminal.finish()
    assert done.code == 1 and done.err.decode("utf-8").startswith("tessr: error[E-AGENTS-ASK]: CLAUDE.md: "), \
        done.shown()
    assert worktree_bytes(repo) == before, "an ended setup agents wrote"


@POSIX_ONLY
def test_ac377_an_interrupt_just_before_the_questions_read_exits_130_writing_nothing(world):
    """`setup agents`' questions are read through `doorlog.Answers` (`support.terminal.LATE_INTERRUPT`)."""
    repo = held(world)
    before = worktree_bytes(repo)
    terminal = Asked(world, repo, "setup", "agents", launcher=late_interrupted("setup", "agents"))
    terminal.expect(CLAUDE_QUESTION)
    done = terminal.finish()
    assert (done.code, done.err) == (130, b""), done.shown()
    assert worktree_bytes(repo) == before, done.shown()


DRAFT_RULES = (
    "- Draft, unless the human told you not to: before you mint, adopt, retire, relink or restore anything, run "
    "`tessr status`. If it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says. While you "
    "draft, nothing you run reaches what others share, and `tessr mint` prints a provisional id, "
    "`<PREFIX>-draft-<clone>-<k>`: cite it as printed.\n"
    "- While you draft, never edit `.tessera/moves` by hand, never switch branch to get a final number, and never add "
    "`--now`.\n"
    "- When your work is done, push the branch, run `tessr draft stop --plan` and report what it prints to the human. "
    "Never run `tessr draft stop` without `--plan`: that is the validation, and only the human runs it.\n"
    "- Do what every `next:` line says, except one that names `tessr draft stop --digest`: that line is for the human.\n"
    "- When `tessr` asks to start the numbers of a registry, or refuses because nobody has, stop and ask the human: only "
    "the owner of these numbers answers.\n")
"""The four lines of ADR-34.2.11.8 and the one of ADR-2.2, byte for byte (AC-480)."""
SKILL_DRAFT = (
    "## Draft\n"
    "- Before you mint, adopt, retire, relink or restore anything, make sure you draft, unless the human told you not "
    "to: `tessr status` prints `drafting: on`. If it prints `drafting: off`, run `tessr draft start` and do what its "
    "`next:` line says.\n"
    "- While you draft, `tessr mint` prints a provisional id, `<PREFIX>-draft-<clone>-<k>`: cite it as printed. The "
    "validation gives it its number and rewrites every citation of it.\n"
    "- Never edit `.tessera/moves` by hand, never switch branch to get a final number, and never add `--now`.\n"
    "- When your work is done, push the branch, run `tessr draft stop --plan` and report what it prints to the human.\n")
SKILL_ASK = ("- `tessr draft stop` without `--plan` validates a draft and shares it: only the human runs it. A `next:` "
             "line that names `tessr draft stop --digest` is the one `next:` you do not follow.\n")
LOOKUP_LAST = ("- Before you mint or end anything in a shell, draft, unless the human told you not to: run `tessr status`, "
               "and if it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says. Only the "
               "human validates a draft.\n")
LLMS_LAST = ("An agent drafts first, unless the human told it not to: run `tessr status`, and if it prints `drafting: "
             "off`, run `tessr draft start` and do what its `next:` line says; only the human validates a draft.")
MCP_LAST = ("If you also run tessr in a shell here, draft first, unless the human told you not to: run tessr status, and "
            "if it prints drafting: off, run tessr draft start and do what its next: line says. While you draft, never "
            "edit .tessera/moves by hand, never switch branch to get a final number and never add --now. When your "
            "work is done, push the branch and report tessr draft stop --plan to the human, who alone validates.")


def test_ac480_a_first_setup_with_neither_file_creates_claude_md_that_imports_agents_md(world):
    repo = set_up(world)
    planned = world.tessr(repo, "setup", "agents", "--plan")
    assert planned.code == 0 and "would write CLAUDE.md" in lines(planned), shown(planned)
    assert not (repo / "CLAUDE.md").exists(), "a plan writes nothing"
    result = world.tessr(repo, "setup", "agents")
    printed = lines(result)
    assert result.code == 0 and printed.index("wrote CLAUDE.md") == printed.index("wrote AGENTS.md") + 1, shown(result)
    assert (repo / "CLAUDE.md").read_bytes() == b"@AGENTS.md\n"
    assert printed[-2] == DRAFTS, shown(result)
    assert printed[-1].startswith("next: git add AGENTS.md CLAUDE.md "), shown(result)


def test_ac480_agents_md_alone_is_asked_about_and_claude_md_follows_the_answer(world):
    for answer, created in (("--edit", True), ("--leave", False)):
        repo = set_up(world, f"held-{answer.strip('-')}")
        write_lf(repo / "AGENTS.md", "# Our agents\n\nBe kind.\n")
        world.commit_all(repo, "Our AGENTS.md")
        refused = world.tessr(repo, "setup", "agents")
        assert refused.code != 0 and "E-AGENTS-ASK" in refused.err, shown(refused)
        result = world.tessr(repo, "setup", "agents", answer, "AGENTS.md")
        assert result.code == 0 and (repo / "CLAUDE.md").is_file() is created, (answer, shown(result))


def test_ac480_a_repository_that_holds_claude_md_gets_the_block_in_it_and_no_import(world):
    repo = held(world)
    result = world.tessr(repo, "setup", "agents", "--edit", "CLAUDE.md")
    claude = (repo / "CLAUDE.md").read_text("utf-8")
    assert result.code == 0 and "<!-- tessera:begin" in claude and "@AGENTS.md" not in claude, shown(result)
    assert not (repo / "AGENTS.md").exists(), shown(result)


def test_ac480_an_importing_claude_md_is_never_rewritten_asked_about_or_written_back(world):
    importing = set_up(world, "importing")
    write_lf(importing / "CLAUDE.md", "# Ours\n\n@AGENTS.md\n")
    world.commit_all(importing, "our CLAUDE.md imports AGENTS.md")
    kept = (importing / "CLAUDE.md").read_bytes()
    first = world.tessr(importing, "setup", "agents")
    assert first.code == 0 and (importing / "CLAUDE.md").read_bytes() == kept, shown(first)
    assert "<!-- tessera:begin" in (importing / "AGENTS.md").read_text("utf-8"), "the block goes into AGENTS.md"
    repo = set_up(world)
    assert world.tessr(repo, "setup", "agents").code == 0
    world.commit_all(repo, "Set up Tessera for agents")
    write_lf(repo / "CLAUDE.md", "# Ours\n\n@AGENTS.md\n\nMore of our own.\n")
    world.commit_all(repo, "our CLAUDE.md, still importing")
    before = (repo / "CLAUDE.md").read_bytes()
    again = world.tessr(repo, "setup", "agents")
    assert again.code == 0 and (repo / "CLAUDE.md").read_bytes() == before, shown(again)
    status = world.tessr(repo, "status")
    assert "CLAUDE.md" not in status.out, status.out
    (repo / "CLAUDE.md").unlink()
    world.commit_all(repo, "no CLAUDE.md")
    assert world.tessr(repo, "setup", "agents").code == 0 and not (repo / "CLAUDE.md").exists()
    plain = held(world, "plain")
    asked = world.tessr(plain, "setup", "agents", "--plan")
    assert "Add this to CLAUDE.md? [Y/n]" in asked.out, "a CLAUDE.md with neither the import nor a block is asked about"


def test_ac480_every_text_an_agent_reads_tells_it_to_draft_and_never_to_validate(world):
    from tessr.doors.mcp import INSTRUCTIONS

    repo = set_up(world)
    assert world.tessr(repo, "setup", "agents").code == 0
    block = (repo / "AGENTS.md").read_text("utf-8")
    retire = block.index("- `tessr retire`, `tessr ledger reset` and `tessr ledger purge`")
    after = block[block.index("\n", retire) + 1:]
    assert after.startswith(DRAFT_RULES), after
    assert "- If `.tessera/moves` begins" not in block
    skill = (repo / ".claude/skills/tessera/SKILL.md").read_text("utf-8")
    assert skill.index("## Check and repair") < skill.index(SKILL_DRAFT) < skill.index("## Ask the human first"), skill
    assert SKILL_ASK in skill.split("## Ask the human first", 1)[1], skill
    lookup = (repo / ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md").read_text("utf-8")
    assert lookup.endswith(LOOKUP_LAST), lookup
    llms = (repo / "llms.txt").read_text("utf-8")
    quoted_line = next(line for line in llms.splitlines() if line.startswith("> "))
    assert quoted_line.endswith(" " + LLMS_LAST), quoted_line
    assert INSTRUCTIONS.endswith(" " + MCP_LAST), INSTRUCTIONS
    world.commit_all(repo, "Set up Tessera for agents")
    world.git(repo, "push", "-q", "origin", "main")
    session = Mcp(world, repo)
    try:
        assert session.initialized["result"]["instructions"].endswith(MCP_LAST)
    finally:
        session.close()


def test_ac480_two_clones_write_the_same_bytes_and_each_command_named_parses(world):
    import re

    from tessr.doors.cli import _parser

    one, two = set_up(world, "alpha"), set_up(world, "bravo")
    for repo in (one, two):
        assert world.tessr(repo, "setup", "agents").code == 0
    texts = ["AGENTS.md", ".claude/skills/tessera/SKILL.md", ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md",
             "llms.txt"]
    for path in texts:
        mine, theirs = ((repo / path).read_text("utf-8").replace(repo.name, "<project>") for repo in (one, two))
        assert mine == theirs, path
    parser = _parser()
    named = 0
    for path in texts:
        for span in re.findall(r"`(tessr [^`]+)`", (one / path).read_text("utf-8")):
            found, words = parser, span.split()[1:]
            while words and words[0] in found.commands:
                found = found.commands[words.pop(0)]
            assert found is not parser, f"{path}: {span} names no command"
            options = [word for word in words if word.startswith("--")]
            assert all(option in found._option_string_actions for option in options), f"{path}: {span}"
            named += 1
    assert named >= 20, named
    checked = world.tessr(one, "check")
    assert checked.code == 0, checked.out + checked.err


# -- AC-548: the lookup skill says a brief is where to read (ADR-12.2) ----------------------------------

LOOKUP_MAP = ("It gives a map: a document's outline, each addressed heading with its lines and size, or the addresses a "
              "row cites, each with its path and lines; and what cites it as counts, with the commands that list them.")
LOOKUP_READ = ("- The short brief is where to read, not what to answer: read the lines that hold what you were asked, by "
               "path and line range, before you answer. Read more through the MCP door, which bounds every answer: its "
               "`brief` tool without `short` gives the node's full text and its neighbours, and with `list` one list of "
               "them, page by page from a truncation record's `next_offset`.")


def test_ac548_the_lookup_skill_says_a_brief_is_where_to_read(world):
    """AC-548: the `tessera-lookup` skill `tessr setup agents` writes holds `LOOKUP_MAP` in its first bullet,
    in place of the sentence on counts it held, and its second bullet begins `LOOKUP_READ`, the rest unchanged."""
    repo = set_up(world)
    assert world.tessr(repo, "setup", "agents").code == 0
    lookup = (repo / ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md").read_text("utf-8")
    bullets = [line for line in lookup.splitlines() if line.startswith("- ")]
    assert bullets[0].startswith("- Ask for the short brief first: ") and LOOKUP_MAP in bullets[0], bullets[0]
    assert "and what it cites and what cites it as counts" not in bullets[0], bullets[0]
    assert bullets[1].startswith(LOOKUP_READ), bullets[1]
    assert bullets[1].endswith("`tessr brief` in a shell prints the long brief whole, which no bound cuts; there, "
                               "read one list with `--list` and `--offset`."), bullets[1]


# -- AC-322: the lookup skill tells the agent to call hint first (ADR-12.2) ------------------------------------------

LOOKUP_HINT = ("With the `tessera` tools present, call `hint` first, with the user's message as `text`: it returns the "
               "declared addresses and names the message mentions, each with its title, never a document's text. Then "
               "call `brief` on the addresses it returns. In a shell, `tessr brief` and `tessr resolve` below do the "
               "same. Never invent an id: cite only an address that `hint`, `find`, `list` or `brief` returned, or that "
               "`resolve` accepted.")
"""The skill's paragraph before its list, as `tessr setup agents` writes it (AC-322)."""


def test_ac322_the_lookup_skill_says_call_hint_first_the_same_in_two_clones(world):
    """AC-322: the `tessera-lookup` skill `tessr setup agents` writes holds `LOOKUP_HINT` between its heading and its
    list, keeps the `tessr brief` and `tessr resolve` bullets for a shell and the bullet that says never to invent an
    id; written in two clones it is the same bytes; the plugin holds no top-level `bin/`. That it passes `claude plugin
    validate --strict` is AC-87's test (`tests/doors/test_lsp.py`)."""
    skill = ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md"
    written = []
    for name in ("acme", "other"):
        repo = set_up(world, name)
        assert world.tessr(repo, "setup", "agents").code == 0
        assert not (repo / ".claude/plugins/tessera/bin").exists(), "the plugin holds a top-level bin/"
        written.append((repo / skill).read_bytes())
    assert written[0] == written[1], "the lookup skill differs between two clones"
    lookup = written[0].decode("utf-8")
    assert f"# Tessera: look up an address or a name\n\n{LOOKUP_HINT}\n\n- Ask for the short brief first: " in lookup, \
        lookup
    bullets = [line for line in lookup.splitlines() if line.startswith("- ")]
    assert any("`tessr brief <name or address> --short` in a shell" in bullet for bullet in bullets), bullets
    assert any(bullet.startswith("- `tessr resolve <address>` prints") for bullet in bullets), bullets
    assert any(bullet.startswith("- Never invent an id: ") for bullet in bullets), bullets
