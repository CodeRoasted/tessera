"""AC-195: the entry bytes `check` reads, for the judgement of entries and for the identity of cited sections, are
read through one `git cat-file --batch` per judged tree, so the number of `git cat-file` processes does not grow
with the number of entries, and the answers are those of reading one entry per process. AC-263: a citing line's commit
off the first-parent chain is placed by one `git rev-list --parents` walk per tip, no `git merge-base`, and the entry's
object in every such commit is read in one batch. A citing line's commit after a readable boundary is asked of
one listing of the commits since the boundary, never one `git merge-base` per commit or per Citation (AC-313, on a
fixture whose effective identity baseline is the readable boundary, with the answers of asking `git merge-base`
byte for byte); the git processes of a check do not grow with its `E-CITE-SECTION` findings; and removing repeated
findings compares each with the kept findings of its own code, location and message only. A check validates each
configuration its history holds a number of times that does not grow with the commits that introduced its citing
lines, however few of them `registries_at` keeps; and a file whose bytes the working tree and a commit hold alike is
scanned for citations once, its working-tree copy keyed by the blob id git would give it, so a fresh clone, whose
every file `git diff-files` lists, is not scanned twice."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

from support.world import SRC, configured, local_repo_with, path_first, removed, write_lf, write_sitecustomize
from tessr.citations import check as checking
from tessr.foundation.errors import Diagnostic

NOTES_REGISTRIES = """\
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
"""

APPEND = '''
from tessr.foundation.lock import exclusive as _exclusive
from tessr.foundation.runtime import BINARY as _BINARY


def _append(path, text):
    """One whole line appended, under the file's lock: on Windows the C runtime's O_APPEND seeks to the end, then
    writes, so two processes appending at once write over each other's line, which is then lost."""
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | _BINARY)
    try:
        with _exclusive(fd):
            os.write(fd, text.encode("utf-8"))
    finally:
        os.close(fd)
'''
"""The shims' one log writer: every process of a check, the engine and its scan pool's workers among them, appends to
one log, and a line lost to a concurrent append would count as a file never scanned or a git never run (one note of
six missing from the scan log, hosted windows-2025, run 50260521840, 2026-12-18)."""

GIT_SHIM = '''import contextvars
import json
import os

from tessr.foundation import gitio

_log = os.environ["TESSR_TEST_GIT_LOG"]
_run = gitio.Git.run
_read_objects = gitio.Git.read_objects
_start_reader = gitio._Reader._start


def _logged(self, *args, input_bytes=None):
    _append(_log, json.dumps(list(args)) + "\\n")
    return _run(self, *args, input_bytes=input_bytes)


def _logged_reader(self):
    """A request's object reader, which no `Git.run` starts (ADR-29.2.1), logged at its start."""
    _append(_log, json.dumps(["cat-file", "--batch"]) + "\\n")
    return _start_reader(self)


def _one_per_process(self, specs):
    """Each spec read by a reader of its own: in a context outside the request, which starts one for the read and ends
    it before it returns (ADR-29.2.1)."""
    out = {}
    for spec in specs:
        out.update(contextvars.Context().run(_read_objects, self, [spec]))
    return out


gitio.Git.run = _logged
gitio._Reader._start = _logged_reader
if os.environ.get("TESSR_TEST_ONE_READ_PER_PROCESS") == "1":
    gitio.Git.read_objects = _one_per_process
if os.environ.get("TESSR_TEST_ANCESTRY_BY_MERGE_BASE") == "1":
    from tessr.citations import identity

    identity.History.listed = lambda self, ancestor, commit, tip: None
''' + APPEND

TREES = (("--tree", "staged", "--changed"), ("--tree", "HEAD"), ("--tree", "default"))
SIZES = (5, 50)


def note(number: int, count: int) -> str:
    """Note `number` cites the next note's body by a section address; note 1, the one edited, also cites a section
    that does not exist, so every answer holds one error to agree on."""
    cited = number % count + 1
    wrong = f"\nAnd NOTE-{cited}.missing, which is not a section.\n" if number == 1 else ""
    return (f"# NOTE-{number}\n\n## Body\n\nThe body of note {number}.\n\n## Refs\n\n"
            f"See NOTE-{cited}.body for the next one.\n{wrong}")


def notes_repo(world, count: int) -> Path:
    """`count` notes committed and adopted, and a one-file edit of note 1's body staged."""
    files = {f"docs/notes/NOTE-{number}.md": note(number, count) for number in range(1, count + 1)}
    repo = local_repo_with(world, files, registries=NOTES_REGISTRIES, name=f"notes-{count}")
    path = repo / "docs/notes/NOTE-1.md"
    write_lf(path, path.read_text("utf-8").replace("The body of note 1.", "The body of note 1, edited."))
    world.git(repo, "add", "--", "docs/notes/NOTE-1.md")
    return repo


def counted(world, repo: Path, shim: Path, log: Path, argv: tuple[str, ...], cold: bool,
            one_per_process: bool, merge_base: bool = False) -> tuple[int, Counter, str]:
    """One check answered by a fresh engine whose every git invocation the shim logs (the index deleted first when
    `cold`; each ancestry question asked of `git merge-base` when `merge_base`): its exit code, the count of each git
    subcommand, and its JSON answer."""
    world.tessr(repo, "system", "engine", "stop")
    if cold:
        removed(repo / ".git/tessera/index")
    log.unlink(missing_ok=True)
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_GIT_LOG": str(log),
           "TESSR_TEST_ONE_READ_PER_PROCESS": "1" if one_per_process else "0",
           "TESSR_TEST_ANCESTRY_BY_MERGE_BASE": "1" if merge_base else "0"}
    result = world.tessr(repo, "check", *argv, "--json", env=env)
    world.tessr(repo, "system", "engine", "stop")
    calls = [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.exists() else []
    return result.code, Counter(call[0] for call in calls if call), result.out


def test_ac195_entry_reads_do_not_grow_the_cat_file_count(world, tmp_path):
    shim = tmp_path / "git-shim"
    shim.mkdir()
    write_sitecustomize(shim, GIT_SHIM)
    log = tmp_path / "git.log"
    counts: dict[tuple[int, tuple[str, ...], bool], Counter] = {}
    for count in SIZES:
        repo = notes_repo(world, count)
        for argv in TREES:
            for cold in (True, False):
                code, calls, out = counted(world, repo, shim, log, argv, cold, False)
                where = f"{count} notes, check {' '.join(argv)}, {'cold' if cold else 'warm'} index"
                assert calls["cat-file"], f"{where}: the shim logged no git cat-file, so it did not run in the engine"
                codes = [error["code"] for error in json.loads(out)["errors"]]
                assert code == 1 and codes == ["E-CITE-SECTION"], f"{where}: exit {code}, errors {codes}\n{out}"
                one_code, _, one_out = counted(world, repo, shim, log, argv, cold, True)
                assert (one_code, one_out) == (code, out), \
                    f"{where}: batched reads answered exit {code}\n{out}\none read per process answered exit " \
                    f"{one_code}\n{one_out}"
                counts[(count, argv, cold)] = calls
    differing = [(argv, cold, counts[(SIZES[0], argv, cold)], counts[(SIZES[1], argv, cold)])
                 for argv in TREES for cold in (True, False)
                 if counts[(SIZES[0], argv, cold)]["cat-file"] != counts[(SIZES[1], argv, cold)]["cat-file"]]
    assert differing == [], "\n".join(
        f"check {' '.join(argv)}, {'cold' if cold else 'warm'} index: {small['cat-file']} git cat-file processes at "
        f"{SIZES[0]} notes, {large['cat-file']} at {SIZES[1]}; every subcommand at {SIZES[0]}: {dict(small)}; at "
        f"{SIZES[1]}: {dict(large)}" for argv, cold, small, large in differing)


MERGED_SIZES = (4, 16)


def merged_notes_repo(world, count: int) -> Path:
    """`count` notes committed and adopted on `main` without a citation; then, note by note, a branch forked from
    `main` adds the note's citation of the next note's body (note 1's also cites a section that does not exist) and
    is merged into `main` with `--no-ff`: every citing line is introduced by a commit off `main`'s first-parent
    chain, which enters it at its merge."""
    files = {f"docs/notes/NOTE-{number}.md": note(number, count).split("## Refs")[0]
             for number in range(1, count + 1)}
    repo = local_repo_with(world, files, registries=NOTES_REGISTRIES,
                           name=f"merged-notes-{count}")
    for number in range(1, count + 1):
        world.git(repo, "checkout", "-q", "-b", f"cite-{number}", "main")
        write_lf(repo / f"docs/notes/NOTE-{number}.md", note(number, count))
        world.commit_all(repo, f"note {number} cites the next note")
        world.git(repo, "checkout", "-q", "main")
        world.git(repo, "merge", "-q", "--no-ff", "-m", f"merge the citation of note {number}", f"cite-{number}")
    return repo


def test_ac263_entry_points_from_one_walk_and_introduced_states_from_one_read(world, tmp_path):
    shim = tmp_path / "git-shim"
    shim.mkdir()
    write_sitecustomize(shim, GIT_SHIM)
    log = tmp_path / "git.log"
    counts: dict[tuple[int, bool], Counter] = {}
    for count in MERGED_SIZES:
        repo = merged_notes_repo(world, count)
        first_parent = world.git(repo, "rev-list", "--first-parent", "main").split()
        branch_commits = [commit for commit in world.git(repo, "rev-list", "main").split()
                          if commit not in first_parent]
        assert len(branch_commits) == count, \
            f"{count} notes: {len(branch_commits)} commits off main's first-parent chain, one per citing branch expected"
        for cold in (True, False):
            where = f"{count} notes cited from merged branches, check --tree HEAD, {'cold' if cold else 'warm'} index"
            code, calls, out = counted(world, repo, shim, log, ("--tree", "HEAD"), cold, False)
            assert calls["cat-file"], f"{where}: the shim logged no git cat-file, so it did not run in the engine"
            codes = [error["code"] for error in json.loads(out)["errors"]]
            assert code == 1 and codes == ["E-CITE-SECTION"], f"{where}: exit {code}, errors {codes}\n{out}"
            walks = [call for call in (json.loads(line) for line in log.read_text("utf-8").splitlines())
                     if call[:2] == ["rev-list", "--parents"]]
            assert calls["merge-base"] == 0 and len(walks) == 1, \
                f"{where}: {calls['merge-base']} git merge-base and {len(walks)} git rev-list --parents, 0 and 1 " \
                f"expected; every subcommand: {dict(calls)}"
            counts[(count, cold)] = calls
    differing = [(cold, counts[(MERGED_SIZES[0], cold)], counts[(MERGED_SIZES[1], cold)]) for cold in (True, False)
                 if counts[(MERGED_SIZES[0], cold)]["cat-file"] != counts[(MERGED_SIZES[1], cold)]["cat-file"]]
    assert differing == [], "\n".join(
        f"{'cold' if cold else 'warm'} index: {small['cat-file']} git cat-file processes at {MERGED_SIZES[0]} notes, "
        f"{large['cat-file']} at {MERGED_SIZES[1]}; every subcommand at {MERGED_SIZES[0]}: {dict(small)}; at "
        f"{MERGED_SIZES[1]}: {dict(large)}" for cold, small, large in differing)


SCHEMA_10_SPECS = """\
schema = 14

[project]
name = "unread"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/specs"
"""
SCHEMA_8_SPECS = SCHEMA_10_SPECS.replace("schema = 14\n", "schema = 8\n", 1) + '\n[allocator]\nremote = ""\n'
"""`SCHEMA_10_SPECS` at schema 8, a schema this build does not read: the commit holding it lies before the readable
boundary (ADR-6.2)."""

CITING_COMMITS = 3
CITATIONS_PER_COMMIT = 12


def bumped_specs_repo(world) -> tuple[Path, str]:
    """Commit P declares `spec` under schema 8 and holds SPEC-1 with a section `errors`; commit B bumps the
    configuration to schema 14, the readable boundary; then each of `CITING_COMMITS` commits adds a file of
    `CITATIONS_PER_COMMIT` lines citing `SPEC-1.errors`, so every citing line is introduced after the boundary, by
    one of `CITING_COMMITS` commits. B's hash."""
    repo = world.repo("bumped")
    for directory in (".tessera", "docs/specs"):
        (repo / directory).mkdir(parents=True)
    write_lf(repo / ".tessera/registries.toml", SCHEMA_8_SPECS)
    write_lf(repo / "docs/specs/SPEC-1.md", "# SPEC-1\n\n## Errors\n\nThe errors it raises.\n")
    world.commit_all(repo, "P: spec under schema 8")
    world.write_config(repo, SCHEMA_10_SPECS, remote="")
    boundary = world.commit_all(repo, "B: the bump to schema 14")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        result = world.tessr(repo, *argv)
        assert result.code == 0, f"{argv}: exit {result.code}\n{result.out}{result.err}"
    for number in range(1, CITING_COMMITS + 1):
        lines = "".join(f"Line {line} cites SPEC-1.errors.\n\n" for line in range(1, CITATIONS_PER_COMMIT + 1))
        write_lf(repo / f"CITES-{number}.md", f"# Cites {number}\n\n{lines}")
        world.commit_all(repo, f"C{number}: {CITATIONS_PER_COMMIT} citations of SPEC-1.errors")
    return repo, boundary


def calls_of(log: Path) -> list[list[str]]:
    """Every git invocation the shim logged, its arguments after the global options."""
    return [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.exists() else []


def asked_of(calls: list[list[str]], ancestor: str, listed: set[str]) -> list[list[str]]:
    """The `git merge-base --is-ancestor <ancestor> <commit>` of `calls` for a commit of `listed`."""
    return [call for call in calls if call[:3] == ["merge-base", "--is-ancestor", ancestor] and call[3] in listed]


def naming(calls: list[list[str]], start: str) -> list[list[str]]:
    """The `git rev-list` of `calls` with an argument naming the range `<start>..`."""
    return [call for call in calls if call[:1] == ["rev-list"] and any(arg.startswith(f"{start}..") for arg in call)]


def test_ancestry_after_the_readable_boundary_is_read_from_one_listing_not_per_commit(world, tmp_path):
    """Every Citation of the fixture is introduced after the readable boundary B, so its judgement asks whether B is
    an ancestor of the line's commit, for `CITING_COMMITS` distinct commits and `CITING_COMMITS * CITATIONS_PER_COMMIT`
    citations. The check reads `git rev-list --parents B..<tip>` once and asks no `git merge-base` of a commit it
    lists; asked of `git merge-base` instead, the same check asks once per (B, commit) pair, never once per Citation."""
    shim = tmp_path / "git-shim"
    shim.mkdir()
    write_sitecustomize(shim, GIT_SHIM)
    log = tmp_path / "git.log"
    repo, boundary = bumped_specs_repo(world)
    after = set(world.git(repo, "rev-list", f"{boundary}..main").split())
    assert len(after) == CITING_COMMITS, f"{len(after)} commits after the boundary {boundary}, {CITING_COMMITS} expected"
    for cold in (True, False):
        where = f"check --tree HEAD, {'cold' if cold else 'warm'} index"
        code, calls, out = counted(world, repo, shim, log, ("--tree", "HEAD"), cold, False)
        assert code == 0 and json.loads(out)["errors"] == [], f"{where}: exit {code}, 0 and no error expected\n{out}"
        asked, listings = asked_of(calls_of(log), boundary, after), naming(calls_of(log), boundary)
        assert asked == [] and len(listings) == 1, \
            f"{where}: {len(asked)} git merge-base --is-ancestor from the boundary {boundary} for a commit after it, " \
            f"0 expected; {len(listings)} git rev-list naming {boundary}.., 1 expected; the listings: {listings}; " \
            f"every subcommand: {dict(calls)}"
        code, calls, by_merge_base = counted(world, repo, shim, log, ("--tree", "HEAD"), cold, False, merge_base=True)
        asked = asked_of(calls_of(log), boundary, after)
        pairs = {(call[2], call[3]) for call in asked}
        assert len(pairs) == CITING_COMMITS and len(asked) == len(pairs), \
            f"{where}, asked of git merge-base: {len(asked)} git merge-base --is-ancestor for {len(pairs)} distinct " \
            f"(boundary, commit) pairs, one per pair and {CITING_COMMITS} pairs expected, so the fixture reaches the " \
            f"readable-boundary arm; the calls: {asked}"
        assert by_merge_base == out, f"{where}: the answer read from the listing:\n{out}\nasked of git merge-base:\n" \
                                     f"{by_merge_base}"


SPECS_10 = configured(SCHEMA_10_SPECS, "")
SPECS_8 = SPECS_10.replace("schema = 14\n", "schema = 8\n", 1)
"""`SCHEMA_10_SPECS` in Local mode, and the same file at schema 8, a schema this build does not read, so a commit
holding it lies before the readable boundary and the node keys of the two are equal (ADR-6.2, carried over a bump)."""
SPEC_1 = "docs/specs/SPEC-1.md"
SPEC_2 = "docs/specs/SPEC-2.md"
GROWTH = (0, 50, 200)


def grown(world, count: int, name: str) -> tuple[Path, str, str]:
    """AC-313's fixture: `SPEC-1` with a section `errors` and `SPEC-2` adopted under schema 14; P moving the
    configuration to schema 8; Q, P's child; L declaring the identity baseline at Q; B, the bump back to schema 14,
    which the advance crosses, so B is both the effective identity baseline and the readable boundary; then `count`
    first-parent commits each appending to `SPEC-2` a line citing the section `SPEC-1.errors`. The repository, P and B."""
    repo = local_repo_with(world, {SPEC_1: "# SPEC-1\n\n## Errors\n\nThe errors it raises.\n",
                                   SPEC_2: "# SPEC-2\n\n## Uses\n\nWhat it uses.\n"},
                           registries=SCHEMA_10_SPECS, name=name, adopt=("docs/specs",))
    write_lf(repo / ".tessera/registries.toml", SPECS_8)
    p = world.commit_all(repo, "P: the configuration at schema 8")
    write_lf(repo / "x.py", "x = 1\n")
    q = world.commit_all(repo, "Q: a file no Citation names")
    identity = f'\n[identity]\nbaseline = "{q}"\n'
    write_lf(repo / ".tessera/registries.toml", SPECS_8 + identity)
    world.commit_all(repo, "L: the identity baseline at Q")
    write_lf(repo / ".tessera/registries.toml", SPECS_10 + identity)
    bump = world.commit_all(repo, "B: the bump back to schema 14")
    for number in range(1, count + 1):
        with (repo / SPEC_2).open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(f"\nLine {number} cites SPEC-1.errors.\n")
        world.commit_all(repo, f"G{number}: SPEC-2 cites SPEC-1.errors")
    return repo, p, bump


def warm(world, repo: Path, shim: Path, log: Path, merge_base: bool) -> tuple[int, list[list[str]], str]:
    """`check --tree default --json` answered a second time by one engine, every git invocation of the second logged:
    its exit code, the invocations and its JSON answer; each ancestry question asked of `git merge-base` when
    `merge_base`."""
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_GIT_LOG": str(log),
           "TESSR_TEST_ANCESTRY_BY_MERGE_BASE": "1" if merge_base else "0"}
    world.tessr(repo, "system", "engine", "stop")
    first = world.tessr(repo, "check", "--tree", "default", "--json", env=env)
    log.unlink(missing_ok=True)
    result = world.tessr(repo, "check", "--tree", "default", "--json", env=env)
    world.tessr(repo, "system", "engine", "stop")
    assert result.out == first.out, f"the warm answer differs from the cold one:\n{first.out}\n{result.out}"
    return result.code, calls_of(log), result.out


def ancestry_of(world, repo: Path, bump: str, shim: Path, log: Path, where: str) -> tuple[int, str, list[list[str]]]:
    """AC-313's three properties of a warm `check --tree default` of `repo`, whose effective identity baseline must
    be `bump`: no `git merge-base --is-ancestor <C>` of a commit `git rev-list C..HEAD` lists, at most two `git
    rev-list` naming `C..`, and the answer of the same run with each such question asked of `git merge-base`, byte for
    byte. Its exit code and answer, and the git invocations of the run that asked `git merge-base`."""
    listed = set(world.git(repo, "rev-list", f"{bump}..HEAD").split())
    code, calls, out = warm(world, repo, shim, log, merge_base=False)
    effective = json.loads(out)["configuration"]["baseline"]["effective"]
    assert effective == bump, f"{where}: the effective identity baseline is {effective}, the bump {bump} expected"
    asked, listings = asked_of(calls, bump, listed), naming(calls, bump)
    assert asked == [], f"{where}: {len(asked)} git merge-base --is-ancestor from C={bump} for a commit of C..HEAD, " \
                        f"0 expected: {asked}"
    assert len(listings) <= 2, f"{where}: {len(listings)} git rev-list naming C.., at most 2 expected: {listings}"
    by_code, by_calls, by_merge_base = warm(world, repo, shim, log, merge_base=True)
    assert (by_code, by_merge_base) == (code, out), \
        f"{where}: read from the listing, exit {code}:\n{out}\nasked of git merge-base, exit {by_code}:\n{by_merge_base}"
    return code, out, by_calls


def test_ac313_ancestry_of_the_identity_baseline_is_read_in_two_processes_whatever_the_commits_since_it(world, tmp_path):
    shim = tmp_path / "git-shim"
    shim.mkdir()
    write_sitecustomize(shim, GIT_SHIM)
    log = tmp_path / "git.log"
    for count in GROWTH:
        where = f"{count} commits since the identity baseline, check --tree default, warm"
        repo, _, bump = grown(world, count, f"grown-{count}")
        code, out, by_calls = ancestry_of(world, repo, bump, shim, log, where)
        assert (code, json.loads(out)["errors"]) == (0, []), f"{where}: exit {code}, 0 and no error expected\n{out}"
        growth = set(world.git(repo, "rev-list", f"{bump}..HEAD").split())
        asked = {call[3] for call in asked_of(by_calls, bump, growth)}
        assert asked == growth, \
            f"{where}, asked of git merge-base: git merge-base --is-ancestor from C={bump} for {len(asked)} commits " \
            f"of C..HEAD, all {len(growth)} expected, each having introduced a section Citation, so the fixture " \
            f"reaches the ancestry question it measures; not asked: {sorted(growth - asked)}"


def test_ac313_every_ancestry_answer_and_error_is_the_one_git_merge_base_gives(world, tmp_path):
    """AC-313's fixture at 20 commits, then a branch forked at P, before the identity baseline, and one forked at B,
    each adding a file citing `SPEC-1.errors`, merged in that order, and `SPEC-1`'s section retitled and rewritten:
    a commit of C..HEAD that descends from C, one that does not, and Citations that break, every error the same
    bytes read from the listing as asked of `git merge-base`."""
    shim = tmp_path / "git-shim"
    shim.mkdir()
    write_sitecustomize(shim, GIT_SHIM)
    log = tmp_path / "git.log"
    repo, p, bump = grown(world, 20, "merged")
    for branch, fork in (("before", p), ("after", bump)):
        world.git(repo, "checkout", "-q", "-b", branch, fork)
        write_lf(repo / f"{branch.upper()}.md", f"# {branch}\n\nSee SPEC-1.errors, from {branch}.\n")
        world.commit_all(repo, f"{branch}: a file citing SPEC-1.errors")
        world.git(repo, "checkout", "-q", "main")
        world.git(repo, "merge", "-q", "--no-ff", "-m", f"merge {branch}", branch)
    write_lf(repo / SPEC_1, "# SPEC-1\n\n## Faults\n\nAnother text.\n")
    world.commit_all(repo, "R: SPEC-1's section retitled and rewritten")
    descendants = set(world.git(repo, "rev-list", "--ancestry-path", f"{bump}..HEAD").split())
    branched = {name: world.git(repo, "rev-parse", name) for name in ("before", "after")}
    assert (branched["before"] in descendants, branched["after"] in descendants) == (False, True), \
        f"the branch forked before the identity baseline must not descend from it, the one forked at it must: {branched}"
    code, out, _ = ancestry_of(world, repo, bump, shim, log, "20 commits and two merged branches, check --tree default")
    codes = sorted({error["code"] for error in json.loads(out)["errors"]})
    assert code == 1 and codes == ["E-CITE-HISTORY", "E-CITE-IDENTITY"], \
        f"exit {code}, the codes {codes}; exit 1 with E-CITE-HISTORY (the line written before the readable boundary) " \
        f"and E-CITE-IDENTITY (the lines the rewrite breaks) expected\n{out}"


FINDING_SIZES = (5, 200)


def missing_sections_repo(world, count: int) -> Path:
    """Two notes committed and adopted, then a staged edit of note 1 adding `count` lines, each citing an entry never
    allocated and a section of note 2 that does not exist: `2 * count` findings, `count` of them `E-CITE-SECTION`."""
    files = {f"docs/notes/NOTE-{number}.md": note(number, 2) for number in (1, 2)}
    repo = local_repo_with(world, files, registries=NOTES_REGISTRIES, name=f"missing-{count}")
    path = repo / "docs/notes/NOTE-1.md"
    added = "".join(f"Line {line} cites NOTE-{900 + line} and NOTE-2.gone-{line}.\n\n" for line in range(count))
    write_lf(path, path.read_text("utf-8") + "\n" + added)
    world.git(repo, "add", "--", "docs/notes/NOTE-1.md")
    return repo


def test_git_processes_do_not_grow_with_section_findings(world, tmp_path):
    """`check --tree staged --changed` with 5 and with 200 lines each adding an unknown entry and an unknown section:
    the findings are all reported, and the number of git processes of every subcommand is the same at both sizes."""
    shim = tmp_path / "git-shim"
    shim.mkdir()
    write_sitecustomize(shim, GIT_SHIM)
    log = tmp_path / "git.log"
    counts: dict[int, Counter] = {}
    for count in FINDING_SIZES:
        repo = missing_sections_repo(world, count)
        code, calls, out = counted(world, repo, shim, log, ("--tree", "staged", "--changed"), False, False)
        found = Counter(error["code"] for error in json.loads(out)["errors"])
        expected = {"E-CITE-UNKNOWN": count, "E-CITE-SECTION": count + 1}
        assert code == 1 and found == expected, \
            f"{count} lines: exit {code}, findings {dict(found)}, exit 1 and {expected} expected (note 1's own " \
            f"missing section is the one more)\n{out}"
        counts[count] = calls
    small, large = (counts[size] for size in FINDING_SIZES)
    assert small == large, \
        f"git processes by subcommand at {FINDING_SIZES[0]} lines: {dict(small)}; at {FINDING_SIZES[1]}: " \
        f"{dict(large)}; equal counts expected, the subcommands that grew: " \
        f"{ {name: (small[name], large[name]) for name in small | large if small[name] != large[name]} }"


class _Compared(Diagnostic):
    """A finding that counts the equality tests made on it, in `compared`."""

    compared = [0]

    def __eq__(self, other: object) -> bool:
        _Compared.compared[0] += 1
        return super().__eq__(other)

    __hash__ = None


def test_removing_repeated_findings_is_linear_and_keeps_the_dataclass_equality():
    """`check._sorted` over 4000 distinct findings and their 4000 repeats keeps the 4000, in `sort_key` order,
    with at most one equality test per finding (a pass comparing each finding with every kept one makes about 16
    million); two findings equal but for their `suggestions` are both kept."""
    distinct = [_Compared("E-CITE-SECTION", f"docs/a.md:{line}:1", f"NOTE-2.gone-{line}: it does not resolve",
                          "an address under NOTE-2", f"NOTE-2.gone-{line}", "correct the address")
                for line in range(4000, 0, -1)]
    repeats = [_Compared(*(getattr(error, name) for name in ("code", "location", "message", "expected", "found",
                                                            "next")))
               for error in distinct]
    _Compared.compared[0] = 0
    kept = checking._sorted(distinct + repeats)
    assert _Compared.compared[0] <= len(distinct + repeats), \
        f"{_Compared.compared[0]} equality tests for {len(distinct + repeats)} findings, at most one each expected"
    assert kept == sorted(distinct, key=checking.identity.sort_key) and all(
        a is b for a, b in zip(kept, sorted(distinct, key=checking.identity.sort_key))), \
        f"{len(kept)} findings kept, the 4000 first occurrences in sort order expected; the first five: {kept[:5]}"
    plain = Diagnostic("E-RESOLVE-UNKNOWN", "a.md:1:1", "m", "e", "f", "n")
    suggested = Diagnostic("E-RESOLVE-UNKNOWN", "a.md:1:1", "m", "e", "f", "n",
                           suggestions=({"address": "NOTE-1", "title": "One"},))
    assert checking._sorted([plain, suggested, plain, suggested]) == sorted([plain, suggested],
                                                                            key=checking.identity.sort_key), \
        "two findings that differ only in suggestions must both be kept once"


CONFIGURATION_SHIM = '''import json
import os

from tessr.config import config

config.DECLARED_CACHE_ENTRIES = int(os.environ["TESSR_TEST_DECLARED_ENTRIES"])
_log = os.environ["TESSR_TEST_VALIDATION_LOG"]
_declared_registries = config.declared_registries


def _logged(git, contents, ctx=None):
    """Each configuration `registries_at_many` validates, one line per validation."""
    _append(_log, json.dumps(sorted(contents)) + "\\n")
    return _declared_registries(git, contents, ctx)


config.declared_registries = _logged
''' + APPEND
"""`registries_at` keeps the configurations of `TESSR_TEST_DECLARED_ENTRIES` commits, fewer than a judgement's
introducing commits, and each configuration it validates is logged."""

DECLARED_ENTRIES = 2


def test_configuration_validations_do_not_grow_with_the_introducing_commits(world, tmp_path):
    """`check --tree HEAD`, cold, on `merged_notes_repo` at 4 and at 16 notes, every citing line introduced by a commit
    off `main`'s first-parent chain, all of them holding one configuration, with `registries_at` keeping
    `DECLARED_ENTRIES` commits: the configurations validated are as many at both sizes. Validated once per commit, or
    dropped by `registries_at` before the judgement read them and validated again, they grow with the notes."""
    shim = tmp_path / "configuration-shim"
    write_sitecustomize(shim, CONFIGURATION_SHIM)
    log = tmp_path / "validations.log"
    validated: dict[int, int] = {}
    for count in MERGED_SIZES:
        repo = merged_notes_repo(world, count)
        world.tessr(repo, "system", "engine", "stop")
        removed(repo / ".git/tessera/index")
        log.unlink(missing_ok=True)
        env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_VALIDATION_LOG": str(log),
               "TESSR_TEST_DECLARED_ENTRIES": str(DECLARED_ENTRIES)}
        result = world.tessr(repo, "check", "--tree", "HEAD", "--json", env=env)
        world.tessr(repo, "system", "engine", "stop")
        codes = [error["code"] for error in json.loads(result.out)["errors"]]
        assert result.code == 1 and codes == ["E-CITE-SECTION"], \
            f"{count} notes: exit {result.code}, errors {codes}, exit 1 and one E-CITE-SECTION expected\n{result.out}"
        assert log.exists(), f"{count} notes: the shim logged no validation, so it did not run in the engine"
        validated[count] = len(log.read_text("utf-8").splitlines())
    small, large = (validated[size] for size in MERGED_SIZES)
    assert small == large, \
        f"configurations validated by a cold check --tree HEAD, every citing line introduced off the first-parent " \
        f"chain and one configuration in the history, registries_at keeping {DECLARED_ENTRIES} commits: {small} at " \
        f"{MERGED_SIZES[0]} notes, {large} at {MERGED_SIZES[1]}; as many at both sizes expected"


SCAN_SHIM = '''import os

from tessr.citations import citations

_log = os.environ["TESSR_TEST_SCAN_LOG"]
_scan_record = citations._scan_record


def _logged(path, data, *args, **kwargs):
    """Each file the citation table scans, its path one line."""
    _append(_log, path + "\\n")
    return _scan_record(path, data, *args, **kwargs)


citations._scan_record = _logged
''' + APPEND

SCANNED_NOTES = 6


def test_a_file_the_working_tree_holds_as_committed_is_scanned_once(world, tmp_path):
    """`SCANNED_NOTES` notes committed, then every one of them touched, its bytes unchanged, so `git diff-files` lists
    each, as it lists every file of a fresh clone: on a cold index, `check --tree worktree` then `check --tree HEAD`
    scan each note once in all. Keyed apart in the working tree (by a digest of its bytes) and in the commit (by its
    blob id), each would be scanned twice."""
    files = {f"docs/notes/NOTE-{number}.md": note(number, SCANNED_NOTES) for number in range(1, SCANNED_NOTES + 1)}
    repo = local_repo_with(world, files, registries=NOTES_REGISTRIES, name="touched-notes")
    for path in files:
        stamp = (repo / path).stat().st_mtime + 60
        os.utime(repo / path, (stamp, stamp))
    listed = world.git(repo, "diff-files", "--name-only").split()
    assert sorted(listed) == sorted(files), \
        f"git diff-files lists {listed} once every note is touched, every note expected"
    shim = tmp_path / "scan-shim"
    write_sitecustomize(shim, SCAN_SHIM)
    log = tmp_path / "scans.log"
    world.tessr(repo, "system", "engine", "stop")
    removed(repo / ".git/tessera/index")
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_SCAN_LOG": str(log)}
    answers = [world.tessr(repo, "check", "--tree", tree, "--json", env=env) for tree in ("worktree", "HEAD")]
    world.tessr(repo, "system", "engine", "stop")
    for tree, result in zip(("worktree", "HEAD"), answers):
        codes = [error["code"] for error in json.loads(result.out)["errors"]]
        assert result.code == 1 and codes == ["E-CITE-SECTION"], \
            f"check --tree {tree}: exit {result.code}, errors {codes}, exit 1 and one E-CITE-SECTION expected\n" \
            f"{result.out}"
    scanned = Counter(log.read_text("utf-8").splitlines()) if log.exists() else Counter()
    notes = Counter({path: 1 for path in files})
    assert scanned == notes, \
        f"the files scanned by check --tree worktree then --tree HEAD on a cold index, every note touched and " \
        f"unchanged: {dict(sorted(scanned.items()))}; each note once expected: {dict(sorted(notes.items()))}"
