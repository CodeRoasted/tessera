"""In a partial clone, a command that gives a number, or writes, is refused before it does anything, and one that only reads
does neither (RUL-62, ADR-29.2.5). Which commands write is one list, the one by which a blank is refused, which
`test_cli_blank.py` reads whole: each command of the parser's has its command lines here, so a new one is missed by name."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from support.filtered import Traced, clone_of_git, refs_of, restart, team, work_of
from support.installed import configured, land
from support.world import World, write_lf
from tessr.doors import cli

LOOSE, FILE = "docs/adr/loose.md", "out.kb.zip"
PLAN = ((), ("--plan",))
WRITES = {
    "adopt": [(LOOSE, *plan) for plan in (*PLAN, ("--provisional",))], "draft start": [()], "draft stop": PLAN, "fix": PLAN,
    "fix confirm": [("DEC-1.1", *plan) for plan in PLAN], "fix name": [("Ledger", *plan) for plan in PLAN],
    "fix renumber": [("DEC-1.1=DEC-1.2", *plan) for plan in PLAN], "init": [("--defaults",), ("--plan",)],
    "kb export": [("public", *plan) for plan in PLAN], "ledger reset": [("adr", "--plan"), ("adr", "--confirm", "adr", "--digest", "0" * 16)],
    "ledger restore": [("DEC-1",), ("DEC-1", "--plan")], "mint": [("adr", "Of the clone", *plan) for plan in (*PLAN, ("--provisional",))],
    "registry migrate": [("adr", *plan) for plan in PLAN], "registry move": [("adr", "--path", "docs/moved", *plan) for plan in PLAN],
    "relink": [("DEC-1", LOOSE, *plan) for plan in ((), ("--now",))], "retire": [("DEC-1", "--force", *plan) for plan in (*PLAN, ("--now",))],
    "setup agents": PLAN, "setup clear": PLAN, "setup converge": PLAN,
    "setup declare": [("docs/notes", "--prefix", "NOTE", *plan) for plan in PLAN], "setup detect": [("--shape", *plan) for plan in PLAN],
    "setup hooks": [()], "setup horizon": [("HEAD", *plan) for plan in PLAN], "sync": PLAN}
"""The command lines of each command that writes, `--plan` and the other ways to run it included."""
OF_NO_CLONE = {"kb import", "kb merge"}
"""Those that write for a knowledge folder, and read no clone."""
READS = {
    "brief": [("DEC-1",)], "check": [(), ("--tree", "staged"), ("--fetched",)], "explain": [("E-GIT",)], "find": [("adr", "rule")],
    "resolve": [("DEC-1",)], "setup validate": [(), ("--worktree",)], "status": [(), ("adr",)], "system complete": [("--", "brief", "")],
    "system completion": [("bash",)], "system engine status": [()], "system engine stop": [()], "system fetch": [("--plan",), ()],
    "system graph": [()], "system hint": [("DEC-1",)], "system index rebuild": [()], "system mcp": [("close",), ("open",)],
    "system post-merge": [()], "system post-rewrite": [("amend",)], "system pre-commit": [()], "system pre-merge-commit": [()]}
"""The same for each that only reads, every hook's own command included."""
APART = {"kb text", "kb verify", "system lsp", "system identity"}
"""Two read a file alone, and one serves an editor; the last creates the repository's fingerprint, which is no number."""


def commands(reads: bool) -> set[str]:
    """Each command of the command line that only reads, or each other, by its words."""
    def below(parser: cli._Parser) -> Iterator[cli._Parser]:
        for one in parser.commands.values():
            yield from (one, *below(one))

    return {" ".join(one.path) for one in below(cli._parser()) if one.reads is reads and (not one.commands or one.declared.acts)}


def held(world: World, remote: Path, repo: Path) -> dict[str, object]:
    """What no command may change there."""
    git = repo / ".git"
    return {"a Ledger of the remote": refs_of(world, remote), "the work": work_of(world, repo), "a setting": (git / "config").read_bytes(),
            "a hook": sorted((git / "hooks").iterdir())}


def changed(before: dict[str, object], after: dict[str, object]) -> list[str]:
    return [what for what in before if before[what] != after[what]]


def test_a_command_that_gives_a_number_or_writes_is_refused_and_changes_nothing(world):
    # refs: AC-638, AC-636, RUL-62, ADR-29.2.5
    """The clone lacks an old picture alone, which no command reads. Each is asked there, and a mint from a linked worktree."""
    assert WRITES.keys() == commands(reads=False) - OF_NO_CLONE
    remote, _ = team(world)
    repo, linked = clone_of_git(world, remote, "partial", "--filter=blob:limit=1k"), world.root / "linked"
    world.git(repo, "worktree", "add", "-q", "--detach", str(linked))
    world.clones.append(linked)
    write_lf(repo / LOOSE, "# Loose\n\nOf no number.\n")
    before, refs, traced, bad = held(world, remote, repo), refs_of(world, repo), Traced(world), []
    lines = [(repo, *command.split(), *line) for command, written in WRITES.items() for line in written]
    for at, *argv in [*lines, (linked, "mint", "adr", "Of a worktree")]:
        if not restart(answer := world.tessr(at, *argv, env=traced.env)):
            bad.append(f"{at.name}: {' '.join(argv)}: exit {answer.code}: {(answer.out + answer.err)[:200]}")
        if told := changed(before, now := held(world, remote, repo)):
            bad.append(f"{at.name}: {' '.join(argv)}: it changed {told}")
            before = now
    assert bad == [], "\n".join(bad)
    assert refs_of(world, repo) == refs
    assert traced.fetches() == []


def test_a_command_that_only_reads_gives_no_number_and_writes_nothing_of_the_user_s(world):
    # refs: AC-638, AC-636, RUL-62, ADR-29.2.5
    """The policy has the commit hook adopt each new file that is staged, as one is here. In a whole clone the hook gives it
    a number."""
    assert READS.keys() == commands(reads=True) - APART
    remote, author = team(world)
    configured(author, "\n[policy]\nadopt_on_commit = true\n")
    land(world, author, "The commit hook adopts")
    partial, whole = (clone_of_git(world, remote, name, *options) for name, options in (("partial", ("--filter=blob:limit=1k",)), ("whole", ())))
    for repo in (partial, whole):
        write_lf(repo / LOOSE, "# Loose\n\nOf no number.\n")
        world.git(repo, "add", "-A")
    before, bad = held(world, remote, partial), []
    for command, lines in READS.items():
        for line in lines:
            answer = world.tessr(partial, *command.split(), *line)
            if told := changed(before, now := held(world, remote, partial)):
                bad.append(f"{command} {' '.join(line)}: exit {answer.code}: it changed {told}")
                before = now
            if command in ("system pre-commit", "system pre-merge-commit") and not restart(answer):
                bad.append(f"{command}: exit {answer.code}: {(answer.out + answer.err)[:200]}")
    assert bad == [], "\n".join(bad)
    world.tessr(whole, "system", "pre-commit")
    assert changed(before, held(world, remote, partial)) == ["a Ledger of the remote"], "the premise: the hook adopts in a whole clone"
