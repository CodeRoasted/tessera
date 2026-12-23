"""AC-279: `tessr setup detect` reads a file the proposed `exclude` covers as `excluded` and judges it by no template; it prints
a `next:` line for the Document form (the report's `form_next`, its text AC-280's) only for a Registry the default
branch declares with a form other than the proposed one; `migrate` and `move` on a key the working tree alone declares
name the landing as their next (UGD-2, UGD-21)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.upgrade import RELEASED, at_schema
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

HEAD = """\
schema = 15

[project]
name = "coverage"
"""


def dec(storage: str = "", table: str = "") -> str:
    """`dec` (prefix `DEC`) at docs/dec, `storage` appended to its storage table and `table` after it."""
    return (f'\n[registries.dec]\nprefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n\n'
            f'[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n{storage}{table}')


NOTES = ('\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n'
         '[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n')
NOTES_FILES = {"docs/notes/NOTE-1.md": "# NOTE-1 — One\n"}
PADDED = '"{n:04}-{title}.md"'
EXCLUDED = {"0001-a.md": "# a\n", "0002-b.md": "# b\n", "0008-notes.md": "# notes\n", "README.md": "# Read me\n"}
DOCUMENT = "# DEC-{n} — Decision {n}\n\n## 1 Context\n\n- D1. Why {n}.\n\n## 2 Decision\n\n- D2. What {n}.\n"
FORMED = {f"DEC-{n}.md": DOCUMENT.format(n=n) for n in (1, 2, 3)}
"""Three documents under which detect proposes a heading `number` and an item `code` rule (AC-248's fixture)."""


def write(repo: Path, files: dict[str, str], folder: str = "docs/dec") -> None:
    for rel, text in files.items():
        path = repo / folder / rel if folder else repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        write_lf(path, text)


def committed(world, name: str, registries: str | None, files: dict[str, str]) -> Path:
    """A local-mode repository whose main branch holds `registries` (no `.tessera/` when None) and `files` (paths
    under docs/dec), not converged."""
    repo = world.repo(name)
    if registries is not None:
        world.write_config(repo, registries, remote="")
    write(repo, files)
    world.commit_all(repo, "the default branch")
    return repo


def plan(world, repo: Path, *argv: str) -> tuple[dict, list[str]]:
    """`tessr setup detect <argv> --plan`'s report, and its human lines; both exit 0."""
    run = world.tessr(repo, "setup", "detect", *argv, "--plan", "--json")
    assert run.code == 0, run.out
    human = world.tessr(repo, "setup", "detect", *argv, "--plan", "--verbose")
    assert human.code == 0, human.out
    return run.json(), human.out.splitlines()


def report_of(payload: dict, key: str = "dec") -> dict:
    return next(item for item in payload["registries"] if item["registry"] == key)


def rows(report: dict) -> dict[str, dict]:
    return {row["path"]: row for row in report["files"]}


def excluded_row(path: str) -> dict:
    return {"path": path, "outcome": "excluded", "id": None, "stated": None}


def snapshot(world, repo: Path) -> dict:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


# -- a file the proposed exclude covers reads `excluded` ---------------------------------------------------------

def test_ac279_a_file_the_declared_exclude_covers_reads_excluded_and_every_printed_id_resolves(world):
    declared = dec(f'file_name = {PADDED}\nexclude = ["0008-notes.md", "README.md"]\n')
    repo = committed(world, "excluded", HEAD + declared, EXCLUDED)
    payload, human = plan(world, repo)
    assert payload["diff"] == "", payload["diff"]
    coverage = rows(report_of(payload))
    for path in ("docs/dec/0008-notes.md", "docs/dec/README.md"):
        assert coverage[path] == excluded_row(path), f"{path} is covered by the declared exclude: {coverage[path]}"
        assert f"  {path}\texcluded" in human, f"{path} is not listed as excluded:\n" + "\n".join(human)
    printed = {row["id"]: path for path, row in coverage.items() if row["id"] is not None}
    assert printed == {"DEC-1": "docs/dec/0001-a.md", "DEC-2": "docs/dec/0002-b.md"}, printed
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out
    for entry, path in printed.items():
        resolved = world.tessr(repo, "resolve", entry, "--json")
        assert (resolved.code, resolved.json().get("path")) == (0, path), \
            f"{entry}, printed by detect's coverage, does not resolve after converge: {resolved.out}"
    adopt = world.tessr(repo, "adopt", "docs/dec", "--plan")
    assert adopt.code == 0 and adopt.out.splitlines()[0] == "nothing to adopt", adopt.out


def test_ac279_a_readme_the_proposal_appends_to_exclude_reads_excluded(world):
    declared = dec(f'file_name = {PADDED}\nexclude = ["0008-notes.md"]\n')
    repo = committed(world, "appended", HEAD + declared, EXCLUDED)
    payload, human = plan(world, repo)
    report = report_of(payload)
    assert (report["declared_exclude"], report["exclude"]) == (
        ["0008-notes.md"], ["0008-notes.md", "README.md"]), report
    assert '+exclude = ["0008-notes.md", "README.md"]' in payload["diff"].splitlines(), payload["diff"]
    coverage = rows(report)
    for path in ("docs/dec/0008-notes.md", "docs/dec/README.md"):
        assert coverage[path] == excluded_row(path), f"{path} is covered by the proposed exclude: {coverage[path]}"
        assert f"  {path}\texcluded" in human, "\n".join(human)


def test_ac279_init_reads_a_readme_in_a_drafted_folder_excluded(world):
    repo = world.repo("init")
    write(repo, {"0001-first.md": "# First\n", "README.md": "# Read me\n"}, folder="docs/adr")
    init = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json")
    assert init.code == 0, init.out
    proposal = next(item for item in init.drafted()["proposals"] if item["path"] == "docs/adr")
    assert rows(proposal)["docs/adr/README.md"] == excluded_row("docs/adr/README.md"), proposal["files"]


# -- an excluded file sways no template choice --------------------------------------------------------------------

def test_ac279_a_file_the_declared_exclude_covers_is_judged_by_no_candidate_template(world):
    declared = HEAD + dec('exclude = ["old/**"]\n')
    numbered = {"0001-a.md": "# a\n", "0002-b.md": "# b\n"}
    without = committed(world, "without", declared, numbered)
    within = committed(world, "within", declared, {**numbered, "old/003-old.md": "# old\n"})
    (bare, bare_human), (old, old_human) = plan(world, without), plan(world, within)
    for payload, human in ((bare, bare_human), (old, old_human)):
        report = report_of(payload)
        assert (report["template"], report["renames"], report["withheld"]) == ("{n:04}-{title}.md", [], []), report
        assert not [line for line in human if line.lstrip().startswith("rename")], "\n".join(human)
    assert old["diff"] == bare["diff"], f"old/003-old.md swayed the proposal:\n{old['diff']}\n---\n{bare['diff']}"
    assert f"+file_name = {PADDED}" in bare["diff"].splitlines(), bare["diff"]
    assert rows(report_of(old))["docs/dec/old/003-old.md"] == excluded_row("docs/dec/old/003-old.md")


# -- `next: tessr registry migrate` only for a Registry the default branch declares with another form -----------------------

def form_next(world, repo: Path) -> str | None:
    """dec's `form_next`, after asserting the human output prints it as a `next:` line exactly when it is not null;
    what the line says is AC-280's."""
    payload, human = plan(world, repo)
    report = report_of(payload)
    nexts = [line for line in human if line.startswith("  next: ")]
    assert nexts == ([] if report["form_next"] is None else [f"  next: {report['form_next']}"]), "\n".join(human)
    return report["form_next"]


def test_ac279_form_next_follows_the_default_branchs_form_not_the_working_trees(world):
    repo = committed(world, "declared", HEAD + dec(), FORMED)
    report = report_of(plan(world, repo)[0])
    assert report["document"] is not None and report["declared_document"] is None, report
    assert form_next(world, repo) is not None, "the default branch declares the default form, the proposal another"
    assert world.tessr(repo, "setup", "detect", "--json").code == 0
    payload, _ = plan(world, repo)
    assert (payload["diff"], report_of(payload)["document"]) == ("", report_of(payload)["declared_document"])
    assert form_next(world, repo) is not None, \
        "the working tree keeps the proposed form, the default branch still declares the default one"


def in_flight(world, name: str, default: str | None) -> Path:
    """`dec` declared in the working tree alone over FORMED: the default branch holds `default` as its
    configuration (no `.tessera/` when None) and NOTES' files."""
    repo = world.repo(name)
    if default is not None:
        world.write_config(repo, default, remote="")
    write(repo, NOTES_FILES, folder="")
    world.commit_all(repo, "the default branch")
    world.write_config(repo, HEAD + NOTES + dec(), remote="")
    write(repo, FORMED)
    return repo


def test_ac279_a_registry_the_working_tree_alone_declares_gets_no_form_next(world):
    for name, default in (("declared-elsewhere", HEAD + NOTES), ("no-configuration", None)):
        repo = in_flight(world, name, default)
        report = report_of(plan(world, repo)[0])
        assert report["document"] is not None, f"{name}: the fixture must get a proposed form: {report}"
        assert form_next(world, repo) is None, f"{name}: dec has no Address to move"


@pytest.mark.parametrize("schema", [*RELEASED, SCHEMA_VERSION])
def test_form_next_reads_the_default_branch_at_this_tools_schema_alone(world, schema):
    # refs: ADR-6.2, AC-279
    """The Default branch declares `dec` with another form than the proposed one. While the schema bump waits to land,
    the older configuration there declares nothing to this command: the reader of released schemas serves history and
    foreign commits alone. At the tool's own schema the same repository gets the line."""
    repo = committed(world, "waiting", at_schema(HEAD, schema) + dec(), FORMED)
    world.write_config(repo, at_schema(HEAD, SCHEMA_VERSION) + dec(), remote="")
    report = report_of(plan(world, repo)[0])
    assert report["document"] is not None and report["declared_document"] is None, report
    assert (form_next(world, repo) is not None) == (schema == SCHEMA_VERSION)


def test_ac279_migrate_and_move_on_a_key_the_default_branch_does_not_declare_name_the_landing(world):
    repo = in_flight(world, "landing", HEAD + NOTES)
    untouched = snapshot(world, repo)
    expected = "land the declaration of dec on the default branch: until then it has no entry to migrate or move"
    for argv in (("registry", "migrate", "dec", "--plan"), ("registry", "move", "dec", "--template", "{n:04}-{title}.md", "--plan")):
        run = world.tessr(repo, *argv, "--json")
        error = run.error()
        assert (run.code, error["code"], error["next"]) == (1, "E-MINT-REGISTRY", expected), \
            f"{' '.join(argv)}: {run.out}"
        assert snapshot(world, repo) == untouched, f"{' '.join(argv)} wrote"
