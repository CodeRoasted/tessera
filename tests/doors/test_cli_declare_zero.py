"""AC-515 (ADR-4.2, RUL-199.5): a file whose name states 0 holds no number, since an id's number is at least 1. The
drafts judge the template on the folder's other files, keep it, and exclude that file, saying why; `E-FORM-NAME` for
such a name says what it found, and its `next:` names the exclusion and a rename that works, never the template's
rendering of 0, which is the name the file has.

The fixture is adr/madr's shape, small: `docs/decisions` holding `0000-use-records.md`, the template's own record
numbered 0, and `0001-a.md` to `0003-c.md` beside it, no file citing another, on a remote with no configuration."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.asked import exclusion
from support.check import shim
from support.routes import run_route
from support.world import World, run_bounded, write_lf

FOLDER = "docs/decisions"
FILES = {f"{FOLDER}/0000-use-records.md": "# Use records\n", f"{FOLDER}/0001-a.md": "# A\n",
         f"{FOLDER}/0002-b.md": "# B\n", f"{FOLDER}/0003-c.md": "# C\n"}
CONFIG = ".tessera/registries.toml"
EXCLUDED = f"  1 excluded (states 0, and an id's number is at least 1): {FOLDER}/0000-use-records.md"
RENAME_LINE = "  to give such a document an id, rename it to a number no file states before you declare"
TEMPLATE = "{n:04}-{title}.md"
ZERO_MESSAGE = "the file name states 0, and an id's number is at least 1"
ZERO_NEXT = ("if it is a record: rename it so that its name states a number no file states; if it is no record: "
             + exclusion("decisions", "0000-other.md", listed=True, refused=False))


def clone_of(world: World, files: dict[str, str], name: str = "madr") -> Path:
    """A clone of a remote whose `main` holds `files` and no `.tessera/`."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel, text in files.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    clone = world.clone(remote, name)
    world.clones.append(clone)
    return clone


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def storage(repo: Path) -> dict:
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]["decisions"]["storage"]


def run_next(world: World, repo: Path, tmp_path: Path, line: str) -> str:
    """`line` run as its reader runs it, each command line pasted whole in `repo`, an adoption's plan followed by its
    apply; its standard output and error."""
    ran = run_route(line, lambda command: run_bounded(["sh", "-c", command], cwd=repo,
                                                       env={**world.env, **shim(tmp_path)}, capture_output=True,
                                                       encoding="utf-8"))
    assert ran.returncode == 0, f"{line}: exit {ran.returncode}\nstdout:\n{ran.stdout}\nstderr:\n{ran.stderr}"
    return ran.stdout + ran.stderr


def test_ac515_the_declaration_keeps_the_template_excludes_the_file_that_states_0_and_says_why(world):
    repo = clone_of(world, FILES)
    verbose = world.tessr(repo, "setup", "declare", FOLDER, "--prefix", "ADR", "--plan", "--verbose")
    assert verbose.code == 0, shown(verbose)
    each = verbose.out.splitlines()
    assert each.index(f"  {FOLDER}/0000-use-records.md\texcluded (states 0, and an id's number is at least 1)") < \
        each.index(RENAME_LINE), shown(verbose)
    declared = world.tessr(repo, "setup", "declare", FOLDER, "--prefix", "ADR")
    assert declared.code == 0, shown(declared)
    assert storage(repo) == {"kind": "directory", "path": FOLDER, "file_name": TEMPLATE,
                             "exclude": ["0000-use-records.md"]}, (repo / CONFIG).read_text("utf-8")
    printed = declared.out.splitlines()
    assert "  3 numbered, ADR-1 to ADR-3" in printed, shown(declared)
    assert printed.index(EXCLUDED) < printed.index(RENAME_LINE), shown(declared)
    assert printed.count(RENAME_LINE) == 1, shown(declared)
    assert not any(line.lstrip().startswith(("rename:", "not proposed:")) for line in printed), shown(declared)


def test_ac515_init_s_plan_proposes_the_same_template_and_exclusion(world):
    repo = clone_of(world, FILES)
    planned = world.tessr(repo, "init", "--plan")
    assert planned.code == 0, shown(planned)
    drafted = planned.out.splitlines()
    assert f'file_name = "{TEMPLATE}"' in drafted and 'exclude = ["0000-use-records.md"]' in drafted, shown(planned)
    assert not any(line.lstrip().startswith("not proposed:") for line in drafted), shown(planned)
    written = world.tessr(repo, "init", "--defaults")
    assert written.code == 0, shown(written)
    assert any(line.startswith(f"drafted decisions at {FOLDER}: 3 files, {TEMPLATE}") for line in written.out.splitlines()), \
        shown(written)


def test_ac515_the_declaration_run_as_printed_adopts_adr_1_to_3_and_the_tokens_of_0_cite_nothing(world, tmp_path):
    repo = clone_of(world, FILES)
    declared = world.tessr(repo, "setup", "declare", FOLDER, "--prefix", "ADR")
    assert declared.code == 0, shown(declared)
    run_next(world, repo, tmp_path, declared.out.splitlines()[-1].removeprefix("next: "))
    run_next(world, repo, tmp_path, "tessr init")
    for number, name in ((1, "0001-a.md"), (2, "0002-b.md"), (3, "0003-c.md")):
        resolved = world.tessr(repo, "resolve", f"ADR-{number}", "--json")
        assert (resolved.code, resolved.json()["path"]) == (0, f"{FOLDER}/{name}"), shown(resolved)
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
    write_lf(repo / "docs/notes.md", "# Notes\n\nThe template's record is ADR-0, written ADR-0000 in madr.\n")
    world.commit_all(repo, "notes")
    noted = world.tessr(repo, "check")
    assert noted.code == 0, shown(noted)
    briefed = world.tessr(repo, "brief", "ADR-0")
    assert briefed.code == 1 and briefed.err.startswith("tessr: error[E-BRIEF-TERM]: "), shown(briefed)


def test_ac515_a_file_stating_0_added_later_is_refused_with_a_next_that_works_and_counter_start_0_is_no_schema(
        world, tmp_path):
    repo = clone_of(world, FILES)
    declared = world.tessr(repo, "setup", "declare", FOLDER, "--prefix", "ADR")
    run_next(world, repo, tmp_path, declared.out.splitlines()[-1].removeprefix("next: "))
    write_lf(repo / FOLDER / "0000-other.md", "# Other\n")
    checked = world.tessr(repo, "check", "--json")
    findings = [error for error in checked.json()["errors"] if error["code"] == "E-FORM-NAME"]
    assert checked.code == 1 and len(findings) == 1, shown(checked)
    finding = findings[0]
    assert finding["location"] == f"{FOLDER}/0000-other.md", finding
    assert finding["message"].startswith(ZERO_MESSAGE), finding
    assert (finding["expected"], finding["found"]) == ("a number of 1 or more", "the digits 0000"), finding
    assert finding["next"] == ZERO_NEXT, finding
    adopted = world.tessr(repo, "adopt", f"{FOLDER}/0000-other.md", "--plan")
    assert adopted.code == 1 and adopted.err.startswith(
        f"tessr: error[E-FORM-NAME]: {FOLDER}/0000-other.md: {ZERO_MESSAGE}"), shown(adopted)
    assert adopted.err.splitlines()[-1] == f"  next: {ZERO_NEXT}", shown(adopted)
    text = (repo / CONFIG).read_text("utf-8")
    write_lf(repo / CONFIG, text.replace("counter_start = 1", "counter_start = 0"))
    validated = world.tessr(repo, "setup", "validate", "--worktree")
    assert validated.code == 1 and "error[E-CONFIG-SCHEMA]" in validated.err and "counter_start" in validated.err, \
        shown(validated)
