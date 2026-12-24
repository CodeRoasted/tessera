"""ADR-5.2, rule S3 (RUL-199.4): a Registry may sit inside another's folder. A path then belongs to the innermost
Registry whose storage holds it, whatever the order of the Registries' keys, so the `next:` that `tessr check` prints
for a new file, run as printed, records that file in the Registry the finding names (AC-25: each `next:` is true of the
file it names).

Each layout runs under both orders of the keys, the outer Registry's key before the inner one's and after it. A case
marked GUARD passes on the build that takes the first Registry in key order; every other test fails there in the order
`outer-first`, and its case `inner-first` is a guard."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import shim
from support.routes import run_route
from support.world import run_bounded, write_lf

ORDERS = pytest.mark.parametrize(("outer", "inner"), [("aa", "bb"), ("bb", "aa")], ids=["outer-first", "inner-first"])
"""The outer Registry's key and the inner one's; `inner-first` is a GUARD in each test but those that say otherwise."""
OUT, INN = "OUTR", "INNR"
NUMBERED = "{n}-{title}.md"


def folder(key: str, prefix: str, path: str, extra: str = "") -> str:
    """A directory Registry holding only the files its template names."""
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{prefix}"\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "directory"\npath = "{path}"\ncandidates = "named"\n'
            f'file_name = "{NUMBERED}"\n{extra}')


def table(key: str, prefix: str, path: str) -> str:
    """A File registry, one row an Entry."""
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{prefix}"\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "file"\npath = "{path}"\n\n[registries.{key}.rows]\non = "table"\n'
            'column = "Id"\nkey = "id"\ntitle_column = "Name"\n')


def document(title: str) -> str:
    return f"# {title}\n\nThe body of {title}.\n"


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def landed(world, registries: str, *paths: str, files: dict[str, str] | None = None) -> Path:
    """A clone whose Default branch declares `registries` and holds a document at each of `paths` and `files`, every
    Ledger created and every numbered file and row of them adopted by that creation."""
    holds = {**{path: document(path) for path in paths}, **(files or {})}
    clone = world.clone(world.seeded_remote('schema = 15\n\n[project]\nname = "nested"\n' + registries, holds), "clone")
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, f"the fixture's Ledgers:\n{shown(converged)}"
    return clone


def add(clone: Path, *paths: str) -> None:
    for path in paths:
        (clone / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(clone / path, document(path))


def unregistered(world, clone: Path) -> dict[str, tuple[str, str]]:
    """The message and the `next:` of each `E-ENTRY-UNREGISTERED` of the staged tree, by its path."""
    world.git(clone, "add", "-A")
    found = world.tessr(clone, "check", "--tree", "staged", "--json").json()["errors"]
    assert {error["code"] for error in found} <= {"E-ENTRY-UNREGISTERED"}, found
    return {error["location"]: (error["message"], error["next"]) for error in found}


def adopted(world, clone: Path, *arguments: str) -> list[tuple[str, str]]:
    """What `tessr adopt <arguments>` records, `(<id>, <path>)`; a refusal fails the test, naming its text."""
    result = world.tessr(clone, "adopt", *arguments, "--json")
    assert result.code == 0, f"tessr adopt {' '.join(arguments)} is refused:\n{shown(result)}"
    return [(row["id"], row["path"]) for report in result.json()["registries"] for row in report["adopted"]]


@ORDERS
def test_ac25_the_next_check_prints_for_a_file_of_the_inner_registry_adopts_it_there(world, tmp_path, outer, inner):
    # refs: AC-draft-d3bced-1
    clone = landed(world, folder(outer, OUT, "docs") + folder(inner, INN, "docs/specs"),
                   "docs/1-a.md", "docs/specs/1-s.md")
    add(clone, "docs/specs/2-s.md")
    findings = unregistered(world, clone)
    assert list(findings) == ["docs/specs/2-s.md"], findings
    message, line = findings["docs/specs/2-s.md"]
    assert f"a candidate of registry {inner} " in message, message
    route = run_route(line, lambda command: run_bounded(
        ["sh", "-c", command], cwd=clone, env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8"))
    assert route.returncode == 0, f"{line!r}, run as printed, is refused:\n{route.stdout}{route.stderr}"
    assert f"adopted {INN}-2\tdocs/specs/2-s.md" in route.stdout, route.stdout
    assert unregistered(world, clone) == {}


@ORDERS
@pytest.mark.parametrize("argument", ["docs/specs/2-s.md", "docs/specs", "docs/specs/"],
                         ids=["path", "folder", "slash"])
def test_adr5_a_new_file_of_the_inner_registry_is_adopted_there_by_its_path_and_by_its_folder(
        world, argument, outer, inner):
    # refs: AC-draft-d3bced-1
    clone = landed(world, folder(outer, OUT, "docs") + folder(inner, INN, "docs/specs"),
                   "docs/1-a.md", "docs/specs/1-s.md")
    add(clone, "docs/specs/2-s.md")
    assert adopted(world, clone, argument) == [(f"{INN}-2", "docs/specs/2-s.md")]


@ORDERS
def test_adr5_a_drafted_adoption_of_a_file_of_the_inner_registry_is_granted_there(world, outer, inner):
    # refs: AC-draft-d3bced-1
    """The `draft` line of the Moves file names the path alone, so each reader of it asks which Registry holds it."""
    clone = landed(world, folder(outer, OUT, "docs") + folder(inner, INN, "docs/specs"),
                   "docs/1-a.md", "docs/specs/1-s.md")
    add(clone, "docs/specs/2-s.md")
    drafted = world.tessr(clone, "adopt", "docs/specs/2-s.md", "--provisional")
    assert drafted.code == 0, f"the drafted adoption is refused:\n{shown(drafted)}"
    line = (clone / ".tessera/moves").read_text("utf-8").splitlines()[-1].split("\t")
    assert line[0] == "draft" and line[1].startswith(f"{INN}-draft-") and line[2] == "docs/specs/2-s.md", line
    brief = world.tessr(clone, "brief", line[1])
    assert brief.code == 0 and "docs/specs/2-s.md" in brief.out, shown(brief)
    synced = world.tessr(clone, "sync")
    assert synced.code == 0, shown(synced)
    resolved = world.tessr(clone, "resolve", f"{INN}-2", "--json")
    assert resolved.code == 0 and "docs/specs/2-s.md" in resolved.out, shown(resolved)


@ORDERS
def test_adr34_a_draft_line_of_a_file_of_the_inner_registry_is_a_draft_of_it(world, outer, inner):
    # refs: AC-draft-d3bced-1
    """`drafts.lined` (ADR-34.2.9) finds the line's Registry by a search of its own: the line is written by hand, so
    this fails for that search alone, whatever `tessr adopt` answers."""
    clone = landed(world, folder(outer, OUT, "docs") + folder(inner, INN, "docs/specs"),
                   "docs/1-a.md", "docs/specs/1-s.md")
    add(clone, "docs/specs/2-s.md")
    provisional = f"{INN}-draft-abcdef-1"
    write_lf(clone / ".tessera/moves", f"draft\t{provisional}\tdocs/specs/2-s.md\n")
    brief = world.tessr(clone, "brief", provisional)
    assert brief.code == 0 and "docs/specs/2-s.md" in brief.out, shown(brief)


@ORDERS
def test_adr5_guard_a_new_file_of_the_outer_registry_stays_its_own(world, outer, inner):
    # refs: AC-draft-d3bced-1
    """GUARD in both orders: the outer Registry's file, by its path, then by its folder, which takes no file of the
    inner Registry."""
    clone = landed(world, folder(outer, OUT, "docs") + folder(inner, INN, "docs/specs"),
                   "docs/1-a.md", "docs/specs/1-s.md")
    add(clone, "docs/2-a.md", "docs/3-b.md", "docs/specs/2-s.md")
    assert adopted(world, clone, "docs/2-a.md") == [(f"{OUT}-2", "docs/2-a.md")]
    assert adopted(world, clone, "docs") == [(f"{OUT}-3", "docs/3-b.md")]


@pytest.mark.parametrize("keys", [("aa", "bb", "cc"), ("cc", "bb", "aa"), ("bb", "aa", "cc")],
                         ids=["outermost-first", "innermost-first", "middle-first"])
def test_adr5_of_three_levels_each_file_goes_to_the_innermost(world, keys):
    # refs: AC-draft-d3bced-1
    """`innermost-first` is a GUARD."""
    prefixes, paths = ("OUTR", "MIDL", "INNR"), ("docs", "docs/specs", "docs/specs/api")
    clone = landed(world, "".join(folder(*level) for level in zip(keys, prefixes, paths)),
                   *(f"{path}/1-x.md" for path in paths))
    new = [f"{path}/2-y.md" for path in paths]
    add(clone, *new)
    assert sorted(adopted(world, clone, *new)) == sorted((f"{prefix}-2", path) for prefix, path in zip(prefixes, new))


@ORDERS
def test_adr5_guard_a_sibling_folder_whose_name_begins_with_the_others_is_not_inside_it(world, outer, inner):
    # refs: AC-draft-d3bced-1
    """GUARD in both orders: `docs/spec` holds nothing of `docs/spec-old`, though the longer path begins with the
    shorter one."""
    clone = landed(world, folder(outer, OUT, "docs/spec") + folder(inner, INN, "docs/spec-old"),
                   "docs/spec/1-a.md", "docs/spec-old/1-s.md")
    add(clone, "docs/spec/2-a.md", "docs/spec-old/2-s.md", "docs/spec/3-b.md", "docs/spec-old/3-t.md")
    assert sorted(adopted(world, clone, "docs/spec/2-a.md", "docs/spec-old/2-s.md")) == [
        (f"{INN}-2", "docs/spec-old/2-s.md"), (f"{OUT}-2", "docs/spec/2-a.md")]
    assert sorted(adopted(world, clone, "docs/spec", "docs/spec-old")) == [
        (f"{INN}-3", "docs/spec-old/3-t.md"), (f"{OUT}-3", "docs/spec/3-b.md")]


@ORDERS
@pytest.mark.parametrize("argument", ["docs/specs/2-s.md", "docs/specs"], ids=["path", "folder"])
def test_adr5_a_registry_at_the_repository_root_leaves_the_files_of_the_one_below_to_it(world, argument, outer, inner):
    # refs: AC-draft-d3bced-1
    clone = landed(world, folder(outer, OUT, ".") + folder(inner, INN, "docs/specs"), "1-a.md", "docs/specs/1-s.md")
    add(clone, "2-a.md", "docs/specs/2-s.md")
    assert adopted(world, clone, argument) == [(f"{INN}-2", "docs/specs/2-s.md")]
    assert adopted(world, clone, "2-a.md") == [(f"{OUT}-2", "2-a.md")]


@ORDERS
def test_adr5_a_one_letter_folder_is_inside_a_registry_at_the_repository_root(world, outer, inner):
    # refs: AC-draft-d3bced-1
    """The root's path, `.`, is as long as `d`: a rule of the paths' lengths alone would leave the folder to the key
    order."""
    clone = landed(world, folder(outer, OUT, ".") + folder(inner, INN, "d"), "1-a.md", "d/1-s.md")
    add(clone, "d/2-s.md")
    assert adopted(world, clone, "d") == [(f"{INN}-2", "d/2-s.md")]


@ORDERS
@pytest.mark.parametrize("argument", ["docs/coins.md#INNR-2", "docs/coins.md"], ids=["row", "file"])
def test_adr5_a_row_of_a_file_registry_inside_a_directory_registrys_folder_is_adopted_there(
        world, argument, outer, inner):
    # refs: AC-draft-d3bced-1
    """Rule S8 admits the file: the outer Registry's template does not name it."""
    rows = "# Coins\n\n| Id | Name |\n|---|---|\n| INNR-1 | Alpha |\n"
    clone = landed(world, folder(outer, OUT, "docs") + table(inner, INN, "docs/coins.md"), "docs/1-a.md",
                   files={"docs/coins.md": rows})
    write_lf(clone / "docs/coins.md", rows + "| INNR-2 | Beta |\n")
    assert adopted(world, clone, argument) == [(f"{INN}-2", "docs/coins.md#INNR-2")]


@ORDERS
def test_adr5_guard_a_file_neither_registry_reads_is_no_candidate_of_either(world, outer, inner):
    """GUARD in both orders (ADR-5.2, `"named"`): in the inner folder, a file the inner Registry excludes and one its
    template does not name raise no finding, and `tessr adopt` of either is refused `E-ADOPT-OUTSIDE`. No document says
    which Registry that refusal names, so nothing is asserted of it."""
    clone = landed(world, folder(outer, OUT, "docs") + folder(inner, INN, "docs/specs", 'exclude = ["9-*.md"]\n'),
                   "docs/1-a.md", "docs/specs/1-s.md")
    add(clone, "docs/specs/9-kept-out.md", "docs/specs/notes.md")
    assert unregistered(world, clone) == {}
    for path in ("docs/specs/9-kept-out.md", "docs/specs/notes.md"):
        refused = world.tessr(clone, "adopt", path)
        assert refused.code == 1 and "error[E-ADOPT-OUTSIDE]" in refused.err, shown(refused)


@ORDERS
def test_adr26_a_file_the_outer_registry_includes_from_the_inner_folder_is_adopted_by_the_outer(world, outer, inner):
    # refs: AC-draft-d3bced-1
    """ADR-26.2.26.3: `include` names a candidate whatever its name, and the inner Registry's template does not name
    this one, so it is a candidate of the outer Registry alone. Here `outer-first` is the GUARD, and `inner-first` fails
    on the build that takes the first Registry in key order: a rule of depth alone would fail both."""
    including = folder(outer, OUT, "docs", 'include = ["specs/notes.md"]\n')
    clone = landed(world, including + folder(inner, INN, "docs/specs"),
                   "docs/1-a.md", "docs/specs/1-s.md")
    add(clone, "docs/specs/notes.md")
    message, _ = unregistered(world, clone)["docs/specs/notes.md"]
    assert f"a candidate of registry {outer} " in message, message
    assert adopted(world, clone, "docs/specs/notes.md") == [(f"{OUT}-2", "docs/specs/notes.md")]
