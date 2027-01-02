"""AC-465 (ADR-5.2, ADR-26.2.21, ADR-26.2.19, ADR-2.2): a Registry shares its folder, the repository root included: a
storage declaring `candidates = "named"` holds exactly the files its file-name template names; `init` drafts the
records at the root where they stand, `setup declare .` and `registry move --path .` declare the root, `setup detect`
proposes `"named"` for a shared folder it does not recognise by name, S3 reads a named storage by its template, a file
that states the prefix off the template is refused `E-FORM-NAME` with its rename, and `E-MINT-NUMBERING` routes records
at the root to the move of the Registry there.

Fixtures name records as adr-tools' lowercase form does, `adr-001-…md`; the `DEC` prefix is one Tessera's own tree
declares no Registry for."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from support.asked import exclusion
from support.check import shim
from support.routes import run_route
from support.world import run_bounded, write_lf
from tessr.registries.adoption import leading_number

CONFIG = ".tessera/registries.toml"
TITLES = ("use-adrs", "configuration", "config-implementation", "module-loading", "user-facing-config",
          "core-runtime", "configuration-updates", "abstract-modules", "datomic-config-ontology", "persistent-configs",
          "asset-pipeline", "additional-validation", "error-reporting", "project-templates", "data-abstraction-model",
          "db-migrations", "use-events")
RECORDS = {f"adr-{number:03}-{title}.md": f"# Architecture Decision Record: {title}\n"
           for number, title in enumerate(TITLES, 1)}
"""The 17 records at the root of the second quickstart run's repository, `adr-001-use-adrs.md` to
`adr-017-use-events.md`."""
PADDED = "ADR-" + "005"
"""The padded id the files beside the records cite, written in two pieces: a build of tessr older than the cite policy,
such as the one a commit hook may run, reads it written whole in this file as a finding."""
BESIDE = {"README.md": f"# Arachne\n\nThe configuration is decided in {PADDED}.\n",
          "CONTRIBUTING.md": f"# Contributing\n\nRead {PADDED} first.\n", "docs/guide.md": "# Guide\n"}
DRAFTED = ("drafted: adr at the repository root: 17 numbered documents named by adr-{n:03}-{title}.md; the root's other "
           "markdown files are not candidates, links not judged")
TABLE = {"prefix": "ADR", "title": "Architecture decision records", "counter_start": 1, "check_links": False,
         "storage": {"kind": "directory", "path": ".", "candidates": "named", "file_name": "adr-{n:03}-{title}.md"}}
"""The Registry table `init` drafts at the root, and `setup declare .` writes."""


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def ran(result) -> str:
    return f"exit {result.returncode}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"


def clone(world, name: str, files: dict[str, str]) -> tuple[Path, Path]:
    """A clone of a remote whose `main` holds `files` and no `.tessera/`; the clone and the remote."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel, text in files.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "records")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, name), remote


def run_line(world, repo: Path, line: str, tmp_path: Path):
    """`line` run as printed with `sh` from the repository root, `tessr` on PATH."""
    if repo not in world.clones:
        world.clones.append(repo)
    return run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def configuration(repo: Path) -> dict:
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))


def adopted_root(world, tmp_path: Path, name: str = "arachne", extra: dict[str, str] | None = None) -> Path:
    """The 17 records and the files beside them, `init --defaults` run and its `next:` run as printed."""
    repo, _ = clone(world, name, {**RECORDS, **BESIDE, **(extra or {})})
    drafted = world.tessr(repo, "init", "--defaults")
    assert drafted.code == 0, shown(drafted)
    route = run_line(world, repo, drafted.out.splitlines()[-1].removeprefix("next: "), tmp_path)
    assert route.returncode == 0, ran(route)
    return repo


def test_ac465_init_drafts_the_records_at_the_root_where_they_stand(world):
    repo, _ = clone(world, "drafted", {**RECORDS, **BESIDE})
    drafted = world.tessr(repo, "init", "--defaults")
    assert drafted.code == 0, shown(drafted)
    declared = configuration(repo)["registries"]
    assert declared == {"adr": TABLE}, declared
    printed = drafted.out.splitlines()
    assert DRAFTED in printed, shown(drafted)
    assert not any(line.startswith("not declared:") for line in printed), shown(drafted)
    assert "mkdir" not in drafted.out and "git mv" not in drafted.out, shown(drafted)


def test_ac465_the_convergence_adopts_the_17_records_and_moves_none(world, tmp_path):
    repo, _ = clone(world, "converged", {**RECORDS, **BESIDE})
    drafted = world.tessr(repo, "init", "--defaults")
    route = run_line(world, repo, drafted.out.splitlines()[-1].removeprefix("next: "), tmp_path)
    assert route.returncode == 0 and "adopted 17 in adr" in route.stdout, ran(route)
    for number, title in ((1, "use-adrs"), (17, "use-events")):
        resolved = world.tessr(repo, "resolve", f"ADR-{number}", "--json")
        assert (resolved.code, resolved.json()["path"]) == (0, f"adr-{number:03}-{title}.md"), shown(resolved)
    moved = [line for line in world.git(repo, "status", "--porcelain").splitlines() if not line.endswith(".claude/")]
    assert not [line for line in moved if line[3:] in RECORDS or line[3:] in BESIDE], moved


def test_ac465_the_root_s_other_files_are_no_candidates_and_a_mint_writes_at_the_root(world, tmp_path):
    repo = adopted_root(world, tmp_path, "checked")
    checked = world.tessr(repo, "check", "--json")
    assert checked.code == 0 and checked.json()["errors"] == [], shown(checked)
    assert "debt" not in configuration(repo).get("citations", {}), configuration(repo)
    briefed = world.tessr(repo, "brief", "ADR-5", "--json")
    citers = {item["path"] for group in briefed.json()["cited_by"] for item in group["citers"]} \
        if briefed.code == 0 else set()
    assert {"README.md", "CONTRIBUTING.md"} <= citers, shown(briefed)
    minted = world.tessr(repo, "mint", "adr", "Use Postgres")
    assert (minted.code, minted.out) == (0, f"ADR-{len(RECORDS) + 1}\tadr-018-use-postgres.md\n"), shown(minted)


def test_ac465_adopt_names_the_template_and_a_file_off_it_is_refused_with_its_rename(world, tmp_path):
    repo = adopted_root(world, tmp_path, "adopting")
    refused = world.tessr(repo, "adopt", "README.md")
    assert refused.code == 1 and "E-ADOPT-OUTSIDE" in refused.err and "adr-{n:03}-{title}.md" in refused.err, \
        shown(refused)
    write_lf(repo / "adr-19-cache.md", "# Cache\n")
    write_lf(repo / "notes-1.md", "# Notes\n")
    world.git(repo, "add", "adr-19-cache.md", "notes-1.md")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    found = {error["location"]: error for error in staged.json()["errors"]}
    assert found["adr-19-cache.md"]["code"] == "E-FORM-NAME" and "cannot own" in found["adr-19-cache.md"]["message"], \
        shown(staged)
    assert "notes-1.md" not in found, shown(staged)
    world.git(repo, "rm", "-q", "--cached", "adr-19-cache.md")
    (repo / "adr-19-cache.md").unlink()
    alone = world.tessr(repo, "check", "--tree", "staged")
    assert alone.code == 0, shown(alone)


def staged_findings(world, repo: Path) -> dict[str, dict]:
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    return {error["location"]: error for error in staged.json()["errors"]}


def test_ac465_a_name_stating_the_prefix_off_the_template_is_refused_with_its_rename_never_adopted(world, tmp_path):
    repo = adopted_root(world, tmp_path, "offtemplate")
    for name in ("ADR-019-cache.md", "adr_020.md", "adr-template.md", "docs/ADR-021-elsewhere.md"):
        write_lf(repo / name, "# A record\n")
    world.git(repo, "add", "ADR-019-cache.md", "adr_020.md", "adr-template.md", "docs/ADR-021-elsewhere.md")
    found = staged_findings(world, repo)
    assert "docs/ADR-021-elsewhere.md" not in found, "a file below the depth the template names files at was judged"
    assert found["ADR-019-cache.md"]["code"] == "E-FORM-NAME" and found["ADR-019-cache.md"]["next"] == (
        "to adopt it as ADR-19, the number its name states: git mv ADR-019-cache.md adr-019-cache.md && tessr adopt "
        f"adr-019-cache.md --plan; if it is no record: {exclusion('adr', 'ADR-019-cache.md', refused=False)}"), found
    assert found["adr_020.md"]["code"] == "E-FORM-NAME" and found["adr_020.md"]["next"] == (
        "if it is a record: rename it to a name adr-{n:03}-{title}.md names; if it is no record: "
        + exclusion("adr", "adr_020.md", refused=False)), found
    assert "adr-template.md" not in found, found
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + "\n[policy]\nadopt_on_commit = true\n")
    world.git(repo, "add", CONFIG)
    committed = run_line(world, repo, "git commit -q -m hook", tmp_path)
    assert committed.returncode != 0, ran(committed)
    for entry_id in ("ADR-19", "ADR-" + "20"):
        assert world.tessr(repo, "resolve", entry_id).code == 1, f"the commit hook adopted {entry_id}"
    world.git(repo, "reset", "-q", "--", CONFIG)
    world.git(repo, "checkout", "-q", "--", CONFIG)
    renamed = run_route(found["ADR-019-cache.md"]["next"], lambda command: run_line(world, repo, command, tmp_path))
    assert renamed.returncode == 0 and "adopted ADR-19\tadr-019-cache.md" in renamed.stdout, ran(renamed)
    write_lf(repo / "ADR-019-again.md", "# Again\n")
    world.git(repo, "add", "ADR-019-again.md")
    taken = staged_findings(world, repo)["ADR-019-again.md"]
    assert taken["next"].startswith("if it is a record: rename it to a name adr-{n:03}-{title}.md names"), taken


NOTICED = "0018-use-redis.md"
EIGHTEEN = "ADR-" + "18"
"""The id the noticed file is adopted as, written in two pieces: written whole in this file, it would cite an entry the
public cut leaves out; so are the other ids of this file's fixtures."""
ONE, THREE = "ADR-" + "1", "ADR-" + "3"
NOTICE_NEXT = ("if it is a record of adr: rename it to adr-018-use-redis.md, then: tessr adopt adr-018-use-redis.md --plan; "
               f"if it is not: {exclusion('adr', NOTICED)}")
NOTICE_ROUTE = "git mv 0018-use-redis.md adr-018-use-redis.md && tessr adopt adr-018-use-redis.md --plan"
"""The first action of `NOTICE_NEXT`, as an author types it."""
NOTICE_LINES = ("tessr: notice[name]: 0018-use-redis.md starts with a number but adr-{n:03}-{title}.md does not name "
                f"it\n  next: {NOTICE_NEXT}\n")
HELD_NEXT = ("if it is a record of adr: rename it to <new path>, as adr-{n:03}-{title}.md names a record, then: tessr adopt "
             f"<new path> --plan; if it is not: {exclusion('adr', '01-intro.md')}")
HELD_LINES = (f"tessr: notice[name]: 01-intro.md starts with a number but adr-{{n:03}}-{{title}}.md does not name it, "
              f"and {ONE} is adr-001-use-adrs.md, so adopting it takes another number\n"
              f"  next: {HELD_NEXT}\n")


def test_ac465_a_name_starting_with_a_number_off_the_template_is_noticed_never_refused(world, tmp_path):
    """ADR-5.2's name notice: `0018-use-redis.md`, numbered as adr-tools numbers, is noticed with the literal rename
    to the template's rendering of 18, then the adoption's plan there, in `check`, the commit hook and `status`, and
    never refuses a commit; `adopt` refuses it `E-ADOPT-OUTSIDE` with the same literal path. `01-intro.md`, whose
    number the Ledger holds (`ADR-1`), is noticed with its holder and the rename to a path the owner chooses, until
    `storage.exclude` names it. A year (`2024-notes.md`) and a name with no title (`0019.md`) are not noticed."""
    repo = adopted_root(world, tmp_path, "noticed")
    for name in (NOTICED, "2024-notes.md", "01-intro.md", "0019.md"):
        write_lf(repo / name, "# 18. Use Redis\n")
    world.git(repo, "add", NOTICED, "2024-notes.md", "01-intro.md", "0019.md")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, staged.json()["errors"]) == (0, []), shown(staged)
    assert staged.json()["name_notices"] == [
        {"path": NOTICED, "registry": "adr", "template": "adr-{n:03}-{title}.md", "target": "adr-018-use-redis.md",
         "holder": None, "next": NOTICE_NEXT},
        {"path": "01-intro.md", "registry": "adr", "template": "adr-{n:03}-{title}.md", "target": None,
         "holder": {"id": ONE, "path": "adr-001-use-adrs.md"}, "next": HELD_NEXT}], shown(staged)
    printed = world.tessr(repo, "check", "--tree", "staged")
    assert printed.code == 0 and NOTICE_LINES in printed.out and HELD_LINES in printed.out, shown(printed)
    adopted = world.tessr(repo, "adopt", NOTICED, "--plan")
    assert adopted.code == 1 and "E-ADOPT-OUTSIDE" in adopted.err and (
        f"next: to adopt it as {EIGHTEEN}, the number its name states: git mv 0018-use-redis.md adr-018-use-redis.md && "
        "tessr adopt adr-018-use-redis.md --plan\n") in adopted.err, shown(adopted)
    committed = run_line(world, repo, "git commit -q -m 'four files numbered another way'", tmp_path)
    assert committed.returncode == 0 and NOTICE_LINES in committed.stdout + committed.stderr \
        and HELD_LINES in committed.stdout + committed.stderr, ran(committed)
    write_lf(repo / "README.md", BESIDE["README.md"] + "One more line.\n")
    world.git(repo, "add", "README.md")
    other = run_line(world, repo, "git commit -q -m 'README edited'", tmp_path)
    assert other.returncode == 0 and "notice[name]" not in other.stdout + other.stderr, ran(other)
    world.git(repo, "push", "-q", "origin", "main")
    status = world.tessr(repo, "status")
    assert status.code == 0 and NOTICE_LINES.removeprefix("tessr: ") in status.out \
        and HELD_LINES.removeprefix("tessr: ") in status.out, shown(status)
    assert [(notice["path"], notice["holder"]) for notice in world.tessr(repo, "status", "--json").json()["notices"]
            if notice["kind"] == "name"] == [(NOTICED, None), ("01-intro.md", {"id": ONE, "path": "adr-001-use-adrs.md"})], \
        shown(status)
    route = run_line(world, repo, NOTICE_ROUTE, tmp_path)
    assert route.returncode == 0 and route.stdout.splitlines()[-1] == "next: tessr adopt adr-018-use-redis.md", \
        ran(route)
    applied = run_line(world, repo, "tessr adopt adr-018-use-redis.md", tmp_path)
    assert applied.returncode == 0 and f"adopted {EIGHTEEN}\tadr-018-use-redis.md" in applied.stdout, ran(applied)
    after = world.tessr(repo, "check", "--json")
    assert (after.code, [notice["path"] for notice in after.json()["name_notices"]]) == (0, ["01-intro.md"]), \
        shown(after)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace(
        'candidates = "named"', 'candidates = "named"\nexclude = ["01-intro.md"]'))
    world.git(repo, "add", CONFIG)
    landed = run_line(world, repo, "git commit -q -m 'exclude 01-intro.md' && git push -q origin main", tmp_path)
    assert landed.returncode == 0, ran(landed)
    excluded = world.tessr(repo, "check", "--json")
    assert excluded.code == 0 and "name_notices" not in excluded.json(), shown(excluded)
    world.git(repo, "mv", "adr-002-configuration.md", "0030-configuration.md")
    moved = world.tessr(repo, "check", "--json")
    assert "name_notices" not in moved.json() and "E-ENTRY-NAME" in {error["code"] for error in moved.json()["errors"]}, \
        f"an Entry's file renamed is E-ENTRY-NAME, never noticed: {shown(moved)}"


def test_ac465_a_held_number_whose_file_the_tree_does_not_hold_is_named_by_its_state(world, tmp_path):
    """ADR-5.2's name notice names a holder whose file the judged tree does not hold by its state: `ADR-3`, its file
    deleted, reads `<id> is unbound`, its state in that tree, and `--json`'s holder carries no path and that state."""
    repo = adopted_root(world, tmp_path, "stated")
    world.git(repo, "rm", "-q", "adr-003-config-implementation.md")
    write_lf(repo / "03-implementation.md", "# Implementation\n")
    world.git(repo, "add", "03-implementation.md")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    notices = staged.json()["name_notices"]
    assert [(notice["path"], notice["target"], notice["holder"]) for notice in notices] == [
        ("03-implementation.md", None, {"id": THREE, "path": None, "state": "unbound"})], shown(staged)
    printed = world.tessr(repo, "check", "--tree", "staged")
    assert (f"tessr: notice[name]: 03-implementation.md starts with a number but adr-{{n:03}}-{{title}}.md does not "
            f"name it, and {THREE} is unbound, so adopting it takes another number\n") in printed.out, \
        shown(printed)


@pytest.mark.parametrize("name, read", [("0019-use-redis.md", (19, "use-redis")), ("7_cache.md", (7, "cache")),
                                        ("012 notes.md", (12, "notes")), ("0000-zero.md", None),
                                        ("0019redis.md", None), ("0019.md", None), ("0019-.md", None),
                                        ("2024-notes.md", None), ("notes-1.md", None)])
def test_ac465_a_leading_number_is_digits_a_separator_and_a_title(name, read):
    """ADR-5.2's name notice reads a name as digits reading 1 or more, then `-`, `_` or a space, then a title; a
    year is no Entry's number."""
    stated = leading_number(name)
    assert (None if stated is None else (stated.number, stated.title)) == read, stated


def test_ac465_init_plan_names_the_files_off_the_template_before_the_first_check(world):
    repo, _ = clone(world, "planned", {**RECORDS, **BESIDE, "ADR-019-cache.md": "# Cache\n", "adr_020.md": "# T\n"})
    planned = world.tessr(repo, "init", "--plan")
    assert planned.code == 0 and ("off the template: 2 files state ADR and adr-{n:03}-{title}.md does not name them "
                                  "(ADR-019-cache.md …); tessr check refuses each with its rename"
                                  ) in planned.out.splitlines(), shown(planned)


def test_ac465_a_bound_entry_renamed_off_the_template_is_followed_and_refused_with_the_move_back(world, tmp_path):
    repo = adopted_root(world, tmp_path, "renamed")
    world.git(repo, "mv", "adr-001-use-adrs.md", "use-adrs.md")
    resolved = world.tessr(repo, "resolve", "ADR-1", "--json", "--tree", "worktree")
    assert (resolved.code, resolved.json()["path"]) == (0, "use-adrs.md"), shown(resolved)
    found = {error["location"]: error for error in world.tessr(repo, "check", "--json").json()["errors"]}
    assert found["use-adrs.md"]["code"] == "E-ENTRY-NAME" and found["use-adrs.md"]["next"] == (
        "move it back: git mv use-adrs.md adr-001-use-adrs.md"), found


def test_ac465_setup_declare_dot_writes_the_root_s_table(world, tmp_path):
    repo, _ = clone(world, "declared", {**RECORDS, "README.md": "# Arachne\n"})
    declared = world.tessr(repo, "setup", "declare", ".")
    assert declared.code == 0, shown(declared)
    assert configuration(repo)["registries"] == {"adr": TABLE}, configuration(repo)
    assert "  not candidates: 1 file the template does not name (README.md)" in declared.out.splitlines(), \
        shown(declared)
    route = run_route(declared.out.splitlines()[-1].removeprefix("next: "),
                      lambda command: run_line(world, repo, command, tmp_path))
    assert route.returncode == 0, ran(route)
    listed = world.tessr(repo, "status", "adr", "--json")
    assert ("ADR-17", "adr-017-use-events.md") in [(entry["address"], entry["path"]) for entry in
                                                  listed.json()["entries"]], listed.out
    empty, _ = clone(world, "unnumbered", {"README.md": "# A\n"})
    prefixed = world.tessr(empty, "setup", "declare", ".", "--prefix", "ADR")
    assert prefixed.code == 0, shown(prefixed)
    assert configuration(empty)["registries"]["adr"]["storage"]["file_name"] == "{PREFIX}-{n}.md", \
        configuration(empty)


STORAGE = ('schema = 15\n\n[project]\nname = "shared"\n\n[allocator]\nremote = "origin"\n\n'
           '[registries.adr]\nprefix = "ADR"\ntitle = "Decisions"\ncounter_start = 1\n\n'
           '[registries.adr.storage]\nkind = "directory"\npath = "."\n{candidates}file_name = "{template}"\n\n'
           '[registries.rulings]\nprefix = "RUL"\ntitle = "Rulings"\ncounter_start = 1\n\n'
           '[registries.rulings.storage]\nkind = "directory"\npath = "docs/rulings"\n')


def semantic(world, repo: Path, text: str) -> set[tuple[str, str]]:
    (repo / CONFIG).parent.mkdir(exist_ok=True)
    write_lf(repo / CONFIG, text)
    validated = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    return {(error["code"], error["location"].split("#", 1)[1]) for error in validated.json().get("error", [])}


ROOT_PATH = ("E-CONFIG-SEMANTIC", "registries.adr.storage.path")
"""S3 of a root storage that is not `"named"`."""
OVERLAP = ("E-CONFIG-SEMANTIC", "registries.rulings.storage.path")
"""S3 between the root's storage and `docs/rulings`, located at the second key."""


@pytest.mark.parametrize(("candidates", "template", "expected"), [
    ('candidates = "named"\n', "adr-{n:03}-{title}.md", set()),
    ('candidates = "all"\n', "adr-{n:03}-{title}.md", {ROOT_PATH, OVERLAP}),
    ("", "adr-{n:03}-{title}.md", {ROOT_PATH, OVERLAP}),
    ('candidates = "named"\n', "{title}/{PREFIX}-{n}.md", {OVERLAP}),
    ('candidates = "some"\n', "adr-{n:03}-{title}.md",
     {("E-CONFIG-SCHEMA", "registries.adr.storage.candidates"), OVERLAP}),
])
def test_ac465_the_root_takes_named_candidates_and_s3_reads_a_named_storage_by_its_template(world, candidates,
                                                                                          template, expected):
    repo, _ = clone(world, "validated", {"README.md": "# A\n"})
    found = semantic(world, repo, STORAGE.format(candidates=candidates, template=template))
    assert found == expected, found


def test_ac465_two_registries_at_the_root_overlap(world):
    repo, _ = clone(world, "twice", {"README.md": "# A\n"})
    text = STORAGE.format(candidates='candidates = "named"\n', template="adr-{n:03}-{title}.md").replace(
        'path = "docs/rulings"', 'path = "."\ncandidates = "named"\nfile_name = "rul-{n}.md"')
    found = semantic(world, repo, text)
    assert ("E-CONFIG-SEMANTIC", "registries.rulings.storage.path") in found, found


def test_ac465_a_root_of_several_prefixes_keeps_the_move_of_each(world):
    repo, _ = clone(world, "several", {"adr-001-a.md": "# A\n", "adr-002-b.md": "# B\n", "rfc-001-c.md": "# C\n",
                                       "rfc-002-d.md": "# D\n"})
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 1 and not (repo / CONFIG).exists(), shown(result)
    assert result.out.splitlines() == [
        "not declared: the repository root holds 2 numbered documents (ADR), and one folder holds one Registry, "
        "beside another prefix's records; move them into a folder and declare it: mkdir -p docs/adr && git mv adr-001-a.md adr-002-b.md docs/adr/ && tessr "
        "setup declare docs/adr",
        "not declared: the repository root holds 2 numbered documents (RFC), and one folder holds one Registry, "
        "beside another prefix's records; move them into a folder and declare it: mkdir -p docs/rfc && git mv rfc-001-c.md rfc-002-d.md docs/rfc/ && tessr "
        "setup declare docs/rfc --key rfc --prefix RFC"], shown(result)


DETECTED = ('schema = 15\n\n[project]\nname = "detect"\n\n[allocator]\nremote = "origin"\n\n'
            '[registries.notes]\nprefix = "DEC"\ntitle = "Notes"\ncounter_start = 1\n\n'
            '[registries.notes.storage]\nkind = "directory"\npath = "notes"\ncandidates = "named"\n'
            'file_name = "dec-{n:03}-{title}.md"\n')


def test_ac465_detect_hints_at_named_for_an_unrecognised_folder_and_changes_nothing(world):
    repo, _ = clone(world, "hinted", {"notes/dec-001-a.md": "# A\n", "notes/dec-002-b.md": "# B\n",
                                      "notes/guide.md": "# G\n", "notes/howto.md": "# H\n",
                                      CONFIG: DETECTED.replace('candidates = "named"\n', "")})
    detected = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert "candidates" not in detected.json()["diff"], detected.out
    printed = world.tessr(repo, "setup", "detect", "--plan").out.splitlines()
    assert '  hint: 2 files of notes are not numbered; if they are not records, declare candidates = "named"' in printed, \
        printed


def test_ac465_detect_judges_a_named_folder_s_template_and_lists_the_files_it_does_not_name(world):
    repo, _ = clone(world, "detect", {"notes/dec-001-a.md": "# A\n", "notes/dec-002-b.md": "# B\n",
                                      "notes/guide.md": "# G\n", "notes/howto.md": "# H\n", CONFIG: DETECTED})
    detected = world.tessr(repo, "setup", "detect", "--plan", "--verbose")
    assert detected.code == 0, shown(detected)
    printed = detected.out.splitlines()
    assert "  not candidates: 2 files the template does not name (guide.md …)" in printed, shown(detected)
    assert "  notes/dec-001-a.md\tDEC-1" in printed and not any("guide.md\t" in line for line in printed), \
        shown(detected)
    assert not any(line.startswith("  hint: ") for line in printed), shown(detected)


NUMBERED = ('schema = 15\n\n[project]\nname = "numbering"\n\n[allocator]\nremote = "origin"\n\n[registries.dec]\n'
            'prefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n\n[registries.dec.storage]\nkind = "directory"\n'
            'path = "docs/dec"\n')
ROUTE = ('number those records in dec, each under the number its name states: tessr registry move dec --path . && tessr '
         'setup detect dec && git add .tessera/registries.toml && git commit -m "Number the DEC records in dec"'
         ' -- .tessera/registries.toml && git '
         "push origin main && tessr setup converge")


def test_ac465_the_first_grant_beside_records_at_the_root_moves_the_registry_there(world, tmp_path):
    repo, _ = clone(world, "rootgrant", {"dec-001-use-git.md": "# 1. Use git\n", "dec-002-use-markdown.md": "# 2.\n",
                                         "dec-003-cache.md": "# 3. Cache\n", CONFIG: NUMBERED})
    assert world.tessr(repo, "setup", "converge").code == 0
    assert world.tessr(repo, "setup", "hooks").code == 0
    refused = world.tessr(repo, "mint", "dec", "Use Postgres")
    assert refused.code == 1 and refused.err.endswith(f"  next: {ROUTE}\n") and "git mv" not in refused.err, \
        shown(refused)
    route = run_line(world, repo, ROUTE.split(": ", 1)[1], tmp_path)
    assert route.returncode == 0 and "adopted 3 in dec" in route.stdout, ran(route)
    for number, name in ((1, "dec-001-use-git.md"), (3, "dec-003-cache.md")):
        resolved = world.tessr(repo, "resolve", f"DEC-{number}", "--json")
        assert (resolved.code, resolved.json()["path"]) == (0, name), shown(resolved)


MOVED = ('schema = 15\n\n[project]\nname = "moved"\n\n[allocator]\nremote = "origin"\n\n[registries.dec]\n'
         'prefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n\n[registries.dec.storage]\nkind = "directory"\n'
         'path = "docs/dec"\nfile_name = "dec-{n:03}-{title}.md"\n')


def test_ac465_registry_move_to_the_root_moves_each_file_there_and_writes_named(world):
    repo, _ = clone(world, "moving", {"docs/dec/dec-001-use-git.md": "# Use git\n", "README.md": "# R\n", CONFIG: MOVED})
    assert world.tessr(repo, "setup", "converge").code == 0
    moved = world.tessr(repo, "registry", "move", "dec", "--path", ".", "--json")
    assert moved.code == 0 and moved.json()["moves"] == [{"from": "docs/dec/dec-001-use-git.md",
                                                          "to": "dec-001-use-git.md"}], shown(moved)
    assert (repo / "dec-001-use-git.md").is_file() and not (repo / "docs/dec/dec-001-use-git.md").exists(), shown(moved)
    assert configuration(repo)["registries"]["dec"]["storage"] == {
        "kind": "directory", "path": ".", "candidates": "named", "file_name": "dec-{n:03}-{title}.md"}, \
        configuration(repo)
