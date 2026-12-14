"""The validation's cost does not grow with the entries it reads (`tessr draft stop`, the validation's own judgement
and its stale rewrites, ADR-34.2.9): the git processes it starts, every attribution (`git blame`, one per citing
file) and object reader aside, are as many at 16 cited entries as at 4. Two repeated reads made a clone of Tessera's
own repository miss the engine's answer bound (2026-12-14): the identity judge of `sync`'s stale rewrites judged a
Registry again for every cited entry it read, each judgement asking `git log` for the history of the configuration
and `git rev-parse` for the clone's shallow and grafts files, so a validation of public main started 1940 git
processes, 1108 of them those repeated asks, where it now starts 731."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from support.world import SRC, local_repo_with, path_first, write_lf, write_sitecustomize

REGISTRIES = """\
schema = 14

[project]
name = "notes"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.rules]
prefix = "RULE"
title = "Rules"
counter_start = 1

[registries.rules.storage]
kind = "file"
path = "docs/rules.md"

[registries.rules.rows]
on = "heading"
level = 2
"""
DRAFT_ALL = '\n[policy]\ndraft = "all"\n'
"""Every act drafted, declared once the Ledgers are converged, which a drafting tree never writes."""

GIT_SHIM = '''import json
import os

from tessr.foundation import gitio
from tessr.foundation.lock import exclusive
from tessr.foundation.runtime import BINARY

_log = os.environ["TESSR_TEST_GIT_LOG"]
_run = gitio.Git.run


def _logged(self, *args, input_bytes=None):
    fd = os.open(_log, os.O_WRONLY | os.O_APPEND | os.O_CREAT | BINARY)
    try:
        with exclusive(fd):
            os.write(fd, (json.dumps({"options": list(self.options), "args": list(args)}) + "\\n").encode("utf-8"))
    finally:
        os.close(fd)
    return _run(self, *args, input_bytes=input_bytes)


gitio.Git.run = _logged
'''

SIZES = (4, 16)
ATTRIBUTION = "blame"
"""The one subcommand whose count follows the citing files by design: one attribution per file (ADR-6.2)."""


def note(number: int, count: int) -> str:
    """Note `number` cites the next note's body by a section address, and rule `number`'s body the same way."""
    cited = number % count + 1
    return (f"# NOTE-{number}\n\n## Body\n\nThe body of note {number}.\n\n## Refs\n\n"
            f"See NOTE-{cited}.body for the next one, and RULE-{number}.body for its rule.\n")


def rules(count: int) -> str:
    return "# Rules\n\n" + "".join(f"## RULE-{number} — Rule {number}\n\n### Body\n\nRule {number} holds.\n\n"
                                   for number in range(1, count + 1))


def drafting_repo(world, count: int) -> Path:
    """`count` notes and `count` rules committed and converged, then a rule minted whose row the tree does not hold,
    as a branch not landed yet holds the row of a number the Ledger granted it (Tessera's own criteria and rulings
    files hold none of the rows their open pull requests minted): each judgement of the rules reads the file's history
    for that row. Then every act drafted (`policy.draft = "all"`) by a commit that also edits note 1's body: the
    validation judges the working tree, then plans its stale rewrites."""
    files = {f"docs/notes/NOTE-{number}.md": note(number, count) for number in range(1, count + 1)}
    files["docs/rules.md"] = rules(count)
    repo = local_repo_with(world, files, registries=REGISTRIES, name=f"validated-{count}")
    minted = world.tessr(repo, "mint", "rules", "Rule of another branch")
    assert minted.code == 0, f"tessr mint rules: exit {minted.code}\n{minted.out}{minted.err}"
    world.git(repo, "checkout", "--", "docs/rules.md")
    path = repo / "docs/notes/NOTE-1.md"
    write_lf(path, path.read_text("utf-8").replace("The body of note 1.", "The body of note 1, edited."))
    configuration = repo / ".tessera/registries.toml"
    write_lf(configuration, configuration.read_text("utf-8") + DRAFT_ALL)
    world.commit_all(repo, "draft every act, and edit note 1")
    return repo


def once_per_request(call: tuple[str, ...]) -> bool:
    """A git ask whose answer never changes while a request runs: the first-parent history of the configuration at a
    commit, whether the clone is shallow, where a file of `$GIT_DIR` lives (`Git.first_parent_changes`, `is_shallow`,
    `git_path`)."""
    return (call[:3] == ("log", "--first-parent", "--format=%H") and call[4:] == ("--", ".tessera/registries.toml")
            or call == ("rev-parse", "--is-shallow-repository") or call[:2] == ("rev-parse", "--git-path"))


def validated(world, repo: Path, shim: Path, log: Path) -> tuple[Counter, Counter, str]:
    """`tessr draft stop` answered by a fresh engine with a cold Derived index, every git process it starts logged:
    the count of each subcommand (a `-c` option skipped), the count of each ask made once per request
    (`once_per_request`) by the view's options and its arguments, and the validation's answer."""
    world.tessr(repo, "system", "engine", "stop")
    log.unlink(missing_ok=True)
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_GIT_LOG": str(log)}
    result = world.tessr(repo, "draft", "stop", "--json", env=env)
    world.tessr(repo, "system", "engine", "stop")
    assert result.code == 0, f"tessr draft stop: exit {result.code}\n{result.out}{result.err}"
    logged = [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.exists() else []
    calls = [call["args"] for call in logged]
    subcommands = Counter(next(arg for i, arg in enumerate(call) if arg != "-c" and (i == 0 or call[i - 1] != "-c"))
                          for call in calls if call)
    return subcommands, Counter((*call["options"], *call["args"]) for call in logged
                                if once_per_request(tuple(call["args"]))), result.out


def test_the_validations_git_processes_do_not_grow_with_the_entries_it_reads(world, tmp_path):
    shim = tmp_path / "git-shim"
    shim.mkdir()
    write_sitecustomize(shim, GIT_SHIM)
    log = tmp_path / "git.log"
    counts: dict[int, Counter] = {}
    for count in SIZES:
        counts[count], asks, out = validated(world, drafting_repo(world, count), shim, log)
        repeated = {" ".join(call): times for call, times in asks.items() if times > 1}
        assert asks and repeated == {}, f"{count} entries: an ask whose answer a request never changes, made more " \
                                        f"than once by the one request of the validation: {repeated}; every such " \
                                        f"ask: {dict(asks)}"
        assert counts[count][ATTRIBUTION], f"{count} entries: the shim logged no git blame, so the identity judge " \
                                           f"did not run in the engine: {dict(counts[count])}\n{out}"
    small, large = ({key: value for key, value in counts[size].items() if key != ATTRIBUTION} for size in SIZES)
    grown = {key: (small.get(key, 0), large.get(key, 0)) for key in sorted({*small, *large})
             if small.get(key, 0) != large.get(key, 0)}
    assert grown == {}, (
        f"the validation's git processes grew with its entries, as (at {SIZES[0]}, at {SIZES[1]}) per subcommand: "
        f"{grown}; every subcommand at {SIZES[0]}: {dict(counts[SIZES[0]])}; at {SIZES[1]}: {dict(counts[SIZES[1]])}")


def test_the_identity_judge_of_the_stale_rewrites_judges_each_registry_once_per_tree(world, monkeypatch):
    """The validation's plan, served in-process as the engine serves a request: the identity judge of its stale
    rewrites (`Service._citation_judge`) judges each Registry once per tree it reads, as `check` does, so the
    judgements the plan makes are as many at 16 cited entries as at 4."""
    from tessr.engine import service as served
    from tessr.foundation import gitio

    judged: list[tuple[str, str]] = []
    real = served.judge

    def counted(git, registry, head, tree, index):
        judged.append((registry.key, tree.kind))
        return real(git, registry, head, tree, index)

    monkeypatch.setattr(served, "judge", counted)
    counts: dict[int, Counter] = {}
    for count in SIZES:
        repo = drafting_repo(world, count)
        world.tessr(repo, "system", "engine", "stop")
        judged.clear()
        planned = gitio.serve(lambda: served.Service(repo).draft_stop(True))
        assert planned["drafting"] is True and "digest" in planned["sync"], f"{count} entries: {planned}"
        counts[count] = Counter(judged)
    assert counts[SIZES[0]] == counts[SIZES[1]], (
        f"the validation's plan judged the registries more often as its cited entries grew, as (registry, tree kind): "
        f"times; at {SIZES[0]}: {dict(counts[SIZES[0]])}; at {SIZES[1]}: {dict(counts[SIZES[1]])}")
