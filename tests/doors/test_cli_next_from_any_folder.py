"""A command that `tessr` prints runs from the folder where its reader stands: below the top each command line opens
with `cd <top> && `, at the top none does. Each line is run as printed, from the folder it was printed in, by a shell
that comes back there before each command."""

from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

import pytest

from support.check import shim
from support.declaring import CONFIG, project
from support.drafted import drafted_fixture
from support.mcp import Mcp
from support.printed import commands, printed, with_agents
from support.restore import land
from support.view import ok
from support.world import run_bounded, write_lf
from tessr.foundation.errors import in_next

SPECS = ('\n[registries.specs]\nprefix = "SPEC"\ntitle = "Specs"\ncounter_start = 1\n\n[registries.specs.storage]\n'
         'kind = "directory"\npath = "{path}"\n')


def sh(world, tmp_path, at: Path, line: str):
    return run_bounded(["sh", "-c", line], cwd=at, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def specs(world, tmp_path, *names: str, folder: str = "docs/specs") -> Path:
    """A clone whose landed configuration declares `folder`, which holds the documents `names`, landed and not
    adopted."""
    repo = project(world, tmp_path, True, True)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + SPECS.format(path=folder))
    world.git(repo, "add", CONFIG)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "declare specs")
    (repo / folder).mkdir(parents=True)
    (repo / "docs").mkdir(exist_ok=True)
    for name in names:
        write_lf(repo / folder / name, f"# {name.removesuffix('.md')}\n")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "documents")
    world.git(repo, "push", "-q", "origin", "main")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    return repo


def adopted(world, repo: Path) -> list[str]:
    listed = ok(world.tessr(repo, "status", "specs", "--json"), "status").json()
    return sorted(row["path"] for row in listed["entries"])


# -- the paths of a line ------------------------------------------------------------------------------------------------

def test_a_declaration_made_below_the_top_ends_on_a_line_that_runs_there(world, tmp_path):
    # refs: AC-39, AC-318, ADR-26.2.24.2
    repo = project(world, tmp_path, True, True)
    (repo / "docs/specs").mkdir(parents=True)
    for name in ("a.md", "b c.md"):
        write_lf(repo / "docs/specs" / name, f"# {name}\n")
    line = printed(ok(world.tessr(repo / "docs", "setup", "declare", "specs", "--prefix", "SPEC"), "declare"))
    assert line.startswith(f'cd {repo.as_posix()} && git add docs/specs/a.md "docs/specs/b c.md" && git commit -m "Add the documents"'
                           ' -- docs/specs/a.md "docs/specs/b c.md" '
                           "&& "), line
    assert line.count("cd ") == 1, line
    ran = sh(world, tmp_path, repo / "docs", line)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert world.git(repo, "status", "--porcelain") == "", ran.stdout


def test_an_adoptions_plan_made_below_the_top_ends_on_the_apply_that_runs_there(world, tmp_path):
    # refs: AC-39, ADR-26.2.24.2, ADR-26.2.24.7
    repo = specs(world, tmp_path, "a.md", "b c.md")
    line = printed(ok(world.tessr(repo / "docs", "adopt", "specs", "--plan"), "plan"))
    assert line == f"cd {repo.as_posix()} && tessr adopt docs/specs", line
    ran = sh(world, tmp_path, repo / "docs", line)
    assert ran.returncode == 0 and adopted(world, repo) == ["docs/specs/a.md", "docs/specs/b c.md"], ran.stderr


@pytest.mark.parametrize("name", ["b c.md", "it's.md", "été.md", "-draft.md", "cost $5 & more.md"],
                         ids=["a-space", "a-quote", "an-accent", "a-leading-dash", "a-dollar"])
def test_one_document_named_in_its_folder_is_adopted_from_there(world, tmp_path, name):
    # refs: AC-39, ADR-26.2.24.2
    repo = specs(world, tmp_path, name, "other.md")
    at = repo / "docs/specs"
    line = printed(ok(world.tessr(at, "adopt", "--plan", "--", name), "plan"))
    assert shlex.split(line)[-1] == f"docs/specs/{name}" and line.startswith(f"cd {repo.as_posix()} && tessr adopt "), line
    ran = sh(world, tmp_path, at, line)
    assert ran.returncode == 0 and adopted(world, repo) == [f"docs/specs/{name}"], line + ran.stderr


@pytest.mark.parametrize("at", ["", "docs"], ids=["top", "subfolder"])
def test_a_folder_whose_path_starts_with_a_dash_is_adopted_by_its_plans_line(world, tmp_path, at):
    # refs: AC-39, ADR-26.2.24.2
    repo = specs(world, tmp_path, "a.md", folder="-specs")
    typed = os.path.relpath(repo / "-specs", repo / at)
    line = printed(ok(world.tessr(repo / at, "adopt", "--plan", "--", typed), "plan"))
    ran = sh(world, tmp_path, repo / at, line)
    assert ran.returncode == 0 and adopted(world, repo) == ["-specs/a.md"], line + ran.stderr


def test_an_adoptions_json_names_the_top_from_every_folder(world, tmp_path):
    # refs: AC-39, ADR-26.2.24.2
    repo = specs(world, tmp_path, "a.md")
    below = ok(world.tessr(repo / "docs", "adopt", "specs", "--plan", "--json"), "plan below")
    top = ok(world.tessr(repo, "adopt", "docs/specs", "--plan", "--json"), "plan at the top")
    assert below.out == top.out
    assert below.json()["apply"] == "tessr adopt docs/specs", below.out
    assert sh(world, tmp_path, repo, below.json()["apply"]).returncode == 0
    assert adopted(world, repo) == ["docs/specs/a.md"]


# -- the lines that show, and the lines that rename ---------------------------------------------------------------------

def in_flight(world, tmp_path) -> Path:
    """A change of the configuration in flight, and a folder to declare beside it."""
    repo = project(world, tmp_path, True, True)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('title = "Decisions"', 'title = "Choices"'))
    (repo / "docs/specs").mkdir(parents=True)
    write_lf(repo / "docs/specs/a.md", "# A\n")
    return repo


def test_the_diff_that_a_refusal_names_shows_the_change_from_below_the_top(world, tmp_path):
    # refs: AC-39, AC-318, ADR-26.2.24.2
    repo = in_flight(world, tmp_path)
    refused = world.tessr(repo / "docs", "setup", "declare", "specs", "--prefix", "SPEC")
    assert refused.code == 1 and "E-DECLARE-MIXED" in refused.err, refused.err
    line = refused.err.splitlines()[-1].removeprefix("  next: ")
    assert line.startswith(f"see the configuration change in flight: cd {repo.as_posix()} && git diff origin/main -- {CONFIG}; "), line
    shows, again = commands(line)
    for _ in range(2):
        ran = sh(world, tmp_path, repo / "docs", shows)
        assert ran.returncode == 0 and '+title = "Choices"' in ran.stdout, "a change in flight is shown as none"
    assert again == f"cd {repo.as_posix()} && tessr setup declare docs/specs --prefix SPEC", line
    world.git(repo, "checkout", "-q", "--", CONFIG)
    ran = sh(world, tmp_path, repo / "docs", again)
    assert ran.returncode == 0 and 'path = "docs/specs"' in (repo / CONFIG).read_text("utf-8"), ran.stderr


@pytest.mark.parametrize("tracked", [True, False], ids=["git-mv", "mv"])
def test_a_rename_line_runs_where_it_is_printed(world, tmp_path, tracked):
    # refs: AC-39, ADR-26.2.24.2
    repo = project(world, tmp_path, True, True)
    third = f"SPEC-{4}-it's.md"
    (repo / "docs/specs").mkdir(parents=True)
    for name in ("0001-wire.md", "0002-auth.md", third):
        write_lf(repo / "docs/specs" / name, f"# {name}\n")
    if tracked:
        world.commit_all(repo, "documents")
    done = ok(world.tessr(repo / "docs", "setup", "declare", "specs", "--prefix", "SPEC"), "declare")
    [rename] = [text.removeprefix("  rename: ") for text in done.out.splitlines() if text.startswith("  rename: ")]
    assert rename.startswith(f"cd {repo.as_posix()} && {'git mv' if tracked else 'mv -n'} -- "), rename
    ran = sh(world, tmp_path, repo / "docs", rename)
    assert ran.returncode == 0, ran.stderr
    assert (repo / "docs/specs/0004-it's.md").is_file() and not (repo / "docs/specs" / third).exists()


def test_the_lines_that_load_the_plugin_name_the_top(world, tmp_path):
    # refs: AC-39, AC-296, ADR-26.2.24.2
    repo = with_agents(world)

    def loads(at: Path) -> list[str]:
        out = ok(world.tessr(at, "setup", "agents"), "setup agents").out.splitlines()
        return [line for line in out if "claude --plugin-dir" in line or "claude plugin" in line]

    at_the_top = loads(repo)
    assert len(at_the_top) == 3 and all(line.startswith("  claude ") for line in at_the_top), at_the_top
    assert loads(repo / "docs") == [f"  cd {repo.as_posix()} && {line.strip()}" for line in at_the_top]


# -- where the reader stands --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("top", ["a b", "it's", "a $HOME b", "l'été $1", "-x"])
def test_a_top_that_a_shell_reads_otherwise_is_one_operand(world, tmp_path, top):
    # refs: AC-39, ADR-26.2.24.2
    repo = specs(world, tmp_path, "a.md")
    moved = world.root / "of" / top
    moved.parent.mkdir()
    ok(world.tessr(repo, "system", "engine", "stop"), "stop")
    repo.rename(moved)
    world.clones.append(moved)
    line = printed(ok(world.tessr(moved / "docs", "adopt", "specs", "--plan"), "plan"))
    assert shlex.split(line)[:3] == ["cd", moved.as_posix(), "&&"], line
    ran = sh(world, tmp_path, moved / "docs", line)
    assert ran.returncode == 0 and adopted(world, moved) == ["docs/specs/a.md"], line + ran.stderr


def test_at_the_top_reached_by_a_link_no_line_opens_with_a_cd(world, tmp_path):
    # refs: AC-39, ADR-26.2.24.2
    repo = specs(world, tmp_path, "a.md")
    link = world.root / "link"
    link.symlink_to(repo, target_is_directory=True)
    planned = ok(world.tessr(link, "adopt", "docs/specs", "--plan", env={"PWD": str(link)}), "plan")
    assert printed(planned) == "tessr adopt docs/specs", planned.out
    below = printed(ok(world.tessr(link / "docs", "adopt", "specs", "--plan", env={"PWD": str(link / "docs")}), "plan"))
    ran = sh(world, tmp_path, link / "docs", below)
    assert re.match("cd (/|[A-Z]:/)", below) and ran.returncode == 0 and adopted(world, repo) == ["docs/specs/a.md"], below


def short_name(path: Path) -> Path:
    """`path` as Windows also names it, each long name cut to eight characters: `C:/Users/RUNNER~1/…`."""
    import ctypes  # Windows only
    held = ctypes.create_unicode_buffer(1024)
    assert ctypes.WinDLL("kernel32").GetShortPathNameW(str(path), held, len(held)), path
    return Path(held.value)


@pytest.mark.skipif(os.name != "nt", reason="short names are Windows' own")
@pytest.mark.parametrize("command", ["adopt", "fix"])
def test_at_the_top_written_by_its_short_name_a_typed_path_is_the_clones(world, tmp_path, command):
    # refs: AC-39, ADR-26.2.24.2
    repo = specs(world, tmp_path, "a.md")
    short = short_name(repo)
    if short == repo:
        pytest.skip("this disk gives no short name")
    plain, typed = (world.tessr(at, command, "docs/specs/a.md", "--plan") for at in (repo, short))
    if plain.code != 0:
        pytest.fail(f"the premise, by the long name: {plain}")
    assert (typed.code, typed.out, typed.err) == (plain.code, plain.out, plain.err), typed


def junction(path: Path, to: Path) -> Path:
    import _winapi  # Windows only
    _winapi.CreateJunction(str(to), str(path))
    return path


def linked(path: Path, to: Path) -> Path:
    path.symlink_to(to, target_is_directory=True)
    return path


windows = pytest.mark.skipif(os.name != "nt", reason="junctions and short names are Windows' own")
LEADS = [pytest.param(linked, id="link"), pytest.param(junction, id="junction", marks=windows)]


@pytest.fixture(params=["link", pytest.param("junction", marks=windows), pytest.param("short", marks=windows)])
def reached(request, world, tmp_path) -> tuple[Path, Path]:
    """A clone, and its folder by another name that leads there."""
    repo = specs(world, tmp_path, "a.md")
    if request.param == "short":
        other = short_name(repo)
        if other == repo:
            pytest.skip("this disk gives no short name")
        return repo, other
    return repo, {"link": linked, "junction": junction}[request.param](world.root / "other", repo)


def said(world, at: Path, *argv: str, stdin: bytes | None = None) -> tuple[int, str, str]:
    result = world.tessr(at, *argv, stdin=stdin)
    return result.code, result.out, result.err


@pytest.mark.parametrize("folder, typed", [("", "docs/specs/a.md"), ("docs", "specs/a.md"), ("docs/specs", "../specs/a.md"),
                                           ("docs/specs", "a.md")], ids=["top", "below", "up and down", "beside"])
def test_a_typed_path_is_the_clones_by_whatever_name_its_folder_was_reached(world, reached, folder, typed):
    # refs: AC-187
    repo, other = reached
    for argv in (("adopt", typed, "--plan"), ("fix", typed, "--plan"), ("check", "--path", typed)):
        if argv[0] == "check":
            write_lf(repo / "docs/specs/a.md", "# a\n\nSee SPEC-99.\n")
        plain = said(world, repo / folder, *argv)
        assert "OUTSIDE" not in plain[2] and "E-CLI-USAGE" not in plain[2], plain
        assert argv[0] == "fix" or "docs/specs/a.md" in plain[1] + plain[2], plain
        assert said(world, other / folder, *argv) == plain, argv


def test_a_path_outside_is_refused_by_whatever_name_the_clones_folder_was_reached(world, reached):
    # refs: AC-187
    repo, other = reached
    write_lf(repo.parent / "beside.md", "# Beside\n")
    for at in (repo, other):
        for typed in ("../beside.md", str(repo.parent / "beside.md")):
            adopt, fix = (said(world, at, command, typed, "--plan") for command in ("adopt", "fix"))
            assert adopt[0] == 1 and "error[E-ADOPT-OUTSIDE]" in adopt[2], (at, typed, adopt)
            assert fix[0] == 1 and "error[E-CLI-USAGE]" in fix[2], (at, typed, fix)


@pytest.mark.parametrize("lead", [LEADS[0], pytest.param(junction, id="junction", marks=[windows, pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="a junction of the clone is taken for a folder, from its own top too: adopt "
    "takes a document outside the clone through it")])])
def test_a_link_of_the_clone_that_leads_outside_is_refused_by_whatever_name_its_folder_was_reached(world, reached, lead):
    # refs: AC-187
    repo, other = reached
    away = world.root / "away"
    away.mkdir()
    write_lf(away / "b.md", "# Away\n")
    lead(repo / "docs/specs/out", away)
    plain = said(world, repo, "adopt", "docs/specs/out/b.md", "--plan")
    assert plain[0] == 1 and "error[E-ADOPT-" in plain[2], plain
    assert said(world, other, "adopt", "docs/specs/out/b.md", "--plan") == plain
    for at in (repo, other):
        stood = said(world, at / "docs/specs/out", "adopt", "b.md", "--plan")
        assert stood[0] != 0 and "error[" in stood[2], (at, stood)
    assert (away / "b.md").read_text("utf-8") == "# Away\n" and adopted(world, repo) == []


@pytest.mark.parametrize("folder, typed, code", [
    ("", "docs/specs/named.md", "SYMLINK"), ("docs/specs", "named.md", "SYMLINK"), ("docs", "specs/named.md", "SYMLINK"),
    ("", "docs/way/a.md", "OUTSIDE"), ("docs/specs", "../way/a.md", "OUTSIDE")],
    ids=["a link", "a link beside", "a link below", "through a link", "up and through a link"])
def test_a_link_that_a_typed_path_names_is_met_and_not_followed(world, reached, folder, typed, code):
    # refs: AC-187, ADR-5
    """The document that the link leads to is one that `tessr adopt` takes by its own path."""
    repo, other = reached
    (repo / "docs/specs/named.md").symlink_to("a.md")
    linked(repo / "docs/way", repo / "docs/specs")
    assert said(world, repo, "adopt", "docs/specs/a.md", "--plan")[0] == 0
    for at in (repo, other):
        refused = said(world, at / folder, "adopt", typed, "--plan")
        assert refused[0] == 1 and f"error[E-ADOPT-{code}]" in refused[2], (at, refused)


@pytest.mark.parametrize("lead", LEADS)
def test_a_path_typed_in_a_folder_that_a_link_of_the_clone_leads_to_is_that_folders(world, tmp_path, lead):
    # refs: AC-187
    repo = specs(world, tmp_path, "a.md")
    lead(repo / "short", repo / "docs/specs")
    assert said(world, repo / "short", "adopt", "a.md", "--plan") == said(world, repo / "docs/specs", "adopt", "a.md", "--plan")


@windows
def test_an_absolute_path_by_short_names_is_the_clones(world, tmp_path):
    # refs: AC-187
    repo = specs(world, tmp_path, "a.md")
    short = short_name(repo)
    if short == repo:
        pytest.skip("this disk gives no short name")
    plain, typed = (said(world, repo, "adopt", str(at / "docs/specs/a.md"), "--plan") for at in (repo, short))
    assert plain[0] == 0 and typed == plain
    plain, typed = (said(world, repo, "check", "--propose", str(at / "docs/specs/a.md"), stdin=b"# a\n\nSee SPEC-99.\n")
                    for at in (repo, short))
    assert "docs/specs/a.md:3:" in plain[1] + plain[2] and typed == plain, typed


def test_in_a_linked_worktree_a_line_names_that_worktree(world, tmp_path):
    # refs: AC-39, ADR-26.2.24.2
    repo = specs(world, tmp_path, "a.md")
    linked = world.root / "linked"
    world.git(repo, "worktree", "add", "-q", "-b", "topic", str(linked))
    world.clones.append(linked)
    assert printed(ok(world.tessr(linked / "docs", "adopt", "specs", "--plan"), "plan")) == \
        f"cd {linked.as_posix()} && tessr adopt docs/specs"


def test_from_the_folder_above_the_clone_a_line_runs_in_the_clone(world, tmp_path):
    # refs: AC-39, AC-552, ADR-26.2.24.2, ADR-37.2.3
    repo = with_agents(world)
    above = world.root / "above"
    above.mkdir()
    ok(world.tessr(repo, "system", "engine", "stop"), "stop")
    repo = repo.rename(above / "widget")
    world.clones.append(repo)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('"docs/decisions"', '"docs/other"'))
    (repo / "docs/decisions").rename(repo / "docs/other")
    status = world.tessr(above, "status")
    named = [line.strip() for line in status.out.splitlines() if "tessr setup agents" in line and "next: " in line]
    assert named == [f"next: cd {repo.as_posix()} && tessr setup agents"], status.out + status.err
    ran = sh(world, tmp_path, above, named[0].removeprefix("next: "))
    assert ran.returncode == 0 and "docs/other" in (repo / "AGENTS.md").read_text("utf-8"), ran.stderr
    write_lf(repo / "docs/other/draft.md", "# A draft\n")
    world.git(repo, "add", "docs/other/draft.md")
    checked = world.tessr(above, "check")
    lines = [line.strip().removeprefix("next: ") for line in (checked.out + checked.err).splitlines() if "next: " in line]
    assert checked.code == 1 and any(map(commands, lines)), checked.out + checked.err
    assert all(command.startswith(f"cd {repo.as_posix()} && ") for line in lines for command in commands(line)), lines
    refused = world.tessr(above, "mint", "decisions", "Next step")
    assert refused.err.splitlines()[-1] == '  next: cd widget && tessr mint decisions "Next step"', refused.err


@pytest.mark.parametrize("argv", [("status",), ("adopt", "docs/none.md"), ("resolve", "DEC-99"), ("setup", "agents")],
                         ids=["notice", "refusal", "suggestion", "answer"])
def test_colour_and_folder_change_nothing_but_the_opening(world, tmp_path, argv):
    # refs: AC-39, ADR-26.2.24.2
    repo = with_agents(world)
    write_lf(repo / "llms.txt", "stale\n")
    below = tuple(word.removeprefix("docs/") for word in argv)

    def shown(at: Path, words: tuple[str, ...]) -> list[str]:
        done = sh(world, tmp_path, at, shlex.join(["tessr", *words, "--color=always"]))
        if argv == ("setup", "agents"):
            write_lf(repo / "llms.txt", "stale\n")
        return [line for line in re.sub("\x1b\\[[0-9]*m", "", done.stdout + done.stderr).splitlines() if "next: " in line]

    top, under = shown(repo, argv), shown(repo / "docs", below)
    assert top and not any("cd " in line for line in top), top
    assert [line.replace(f"cd {repo.as_posix()} && ", "") for line in under] == top, under
    assert [len(commands(line.strip().removeprefix("next: "))) for line in under] == \
        [line.count(f"cd {repo.as_posix()} && ") for line in under], under


# -- in a hook ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("linked", [False, True], ids=["clone", "linked-worktree"])
def test_a_commit_refused_below_the_top_prints_lines_that_run_there(world, tmp_path, linked):
    # refs: AC-39, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    ok(world.tessr(repo, "setup", "hooks"), "hooks")
    if linked:
        tree = world.root / "linked"
        world.git(repo, "worktree", "add", "-q", "-b", "topic", str(tree))
        world.clones.append(tree)
        repo = tree
    world.git(repo, "mv", "docs/decisions/DEC-1.md", "docs/decisions/DEC-1-kept.md")
    write_lf(repo / "docs/decisions/DEC-1-kept.md", "# DEC-1 — Decision 1\n\nEvery word of it is another.\n" * 9)
    world.git(repo, "add", "-A")

    def nexts(at: Path, *words: str) -> list[str]:
        ran = sh(world, tmp_path, at, shlex.join(["git", *words, "commit", "-m", "both"]))
        assert ran.returncode == 1 and "tessr: error[E-" in ran.stdout + ran.stderr, ran.stdout + ran.stderr
        return [line for line in (ran.stdout + ran.stderr).splitlines() if line.startswith("  next: ")]

    top = nexts(repo)
    assert any(commands(line.removeprefix("  next: ")) for line in top) and not any("cd " in line for line in top), top
    for below in (nexts(repo / "docs"), nexts(repo, "-C", "docs")):
        assert [line.replace(f"cd {repo.as_posix()} && ", "") for line in below] == top, below
        assert all(command.startswith(f"cd {repo.as_posix()} && ") for line in below
                   for command in commands(line.removeprefix("  next: "))), below


@pytest.mark.parametrize("linked", [False, True], ids=["clone", "linked-worktree"])
def test_an_alias_of_git_prints_lines_that_run_where_it_was_typed(world, tmp_path, linked):
    # refs: AC-39, ADR-26.2.24.2
    """Git runs `!tessr status` at the top, wherever the alias is typed."""
    repo = with_agents(world)
    if linked:
        tree = world.root / "linked"
        world.git(repo, "worktree", "add", "-q", "-b", "topic", str(tree))
        world.clones.append(tree)
        repo = tree
    world.git(repo, "config", "alias.st", "!tessr status")
    world.git(repo, "config", "alias.ag", "!tessr setup agents")
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('"docs/decisions"', '"docs/other"'))
    (repo / "docs/decisions").rename(repo / "docs/other")

    def nexts(at: Path, *words: str) -> list[str]:
        ran = sh(world, tmp_path, at, shlex.join(["git", *words, "st"]))
        return [line.strip().removeprefix("next: ") for line in (ran.stdout + ran.stderr).splitlines()
                if line.strip().startswith("next: ")]

    top = nexts(repo)
    assert "tessr setup agents" in top and not any("cd " in line for line in top), top
    for below in (nexts(repo / "docs"), nexts(repo, "-C", "docs"), nexts(repo.parent, "-C", str(repo / "docs"))):
        assert [line.replace(f"cd {repo.as_posix()} && ", "") for line in below] == top, below
        assert f"cd {repo.as_posix()} && tessr setup agents" in below, below
    line = sh(world, tmp_path, repo / "docs", "git ag").stdout.splitlines()[-1].removeprefix("next: ")
    assert commands(line) == [line] and line.startswith(f"cd {repo.as_posix()} && git add "), line
    done = sh(world, tmp_path, repo / "docs", line)
    assert done.returncode == 0 and "llms.txt" in world.git(repo, "diff", "--cached", "--name-only"), line + done.stderr


# -- the MCP door -------------------------------------------------------------------------------------------------------

def test_the_doors_instructions_name_the_top_where_its_folder_is_another(world, tmp_path):
    # refs: ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + '\n[mcp]\nclients = ["claude-code"]\n')
    land(world, repo, "admit the door")
    said = f"Run every command its answers name from {in_next(repo.as_posix(), '')}."  # a path of Windows holds a colon
    for at, named in ((repo / "docs", True), (repo, False)):
        session = Mcp(world, at)
        told = session.initialized["result"]["instructions"]
        assert session.close() == 0
        assert (said in told) is named and ("Run every command its answers name from" in told) is named, told
