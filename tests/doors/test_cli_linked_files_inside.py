"""A file that Tessera names itself, turned into a link to a file of the clone: what the refusal does not depend on (who
made the link, what git knows of either file, what the target holds, when the link was put there), and the links that are
followed: a chain of the files that `tessr setup agents` manages, and a folder of the clone."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from support.landedrepo import CONFIG, MOVES, REGISTRIES, directory
from support.linked import (DECRYPTED, IGNORED, KEPT, LEXICON, OUTSIDE, RULES, SECRET, UNTRACKED, Clone, outcome, stranger,
                            swapping, way_out)
from support.world import SYMLINKS, Result, write_lf, write_sitecustomize

pytestmark = SYMLINKS

IGNORE, ATTRIBUTES, SKILL = ".tessera/ignore.toml", ".gitattributes", ".claude/skills/tessera/SKILL.md"
AGENTS, CLAUDE, LLMS = "AGENTS.md", "CLAUDE.md", "llms.txt"
OURS, PROSE, BEGINS = "# Our rules\n\nWrite tests.\n", f"# {SECRET}\n", "<!-- tessera:begin"
COMMANDS = [(CONFIG, "check"), (IGNORE, "check"), (MOVES, "check"), (ATTRIBUTES, "setup converge"),
            ("views.toml", "kb export public --plan"), (AGENTS, "setup agents"), (CLAUDE, "setup agents"),
            (LLMS, "setup agents"), (SKILL, "setup agents")]
"""Each kind of name, and a command that needs the file."""


def refusal(result: Result, name: str) -> str | None:
    """What `result` lacks of the refusal of a link at `name`, None where it is that refusal."""
    said = result.err.splitlines()
    whole = (result.code == 2 and len(said) == 2 and said[0].startswith("tessr: error[E-ENGINE-UNREACHABLE]: ")
             and f"{name} is a link to " in said[0] and said[1] == f"  next: {way_out(name)}")
    return None if whole else outcome(result)


def link_to(clone: Clone, name: str, target: str) -> None:
    """`name` a link to `target`, a path of the clone, as a pull request writes it: relative to the link's folder."""
    clone.link(name, os.path.relpath(clone.path / target, (clone.path / name).parent))


def committed(clone: Clone, base: str) -> None:
    clone.commit()


def staged(clone: Clone, base: str) -> None:
    clone.commit()
    clone.world.git(clone.path, "reset", "-q", "--soft", base)


def checked_out_then_reset(clone: Clone, base: str) -> None:
    clone.commit()
    clone.world.git(clone.path, "reset", "-q", base)


def never_added(clone: Clone, base: str) -> None:
    pass


def target_staged(clone: Clone, base: str) -> None:
    clone.world.git(clone.path, "add", "-f", "--", KEPT[UNTRACKED])


def target_staged_then_unstaged(clone: Clone, base: str) -> None:
    target_staged(clone, base)
    clone.world.git(clone.path, "reset", "-q", base, "--", KEPT[UNTRACKED])


def target_committed_then_forgotten(clone: Clone, base: str) -> None:
    target_staged(clone, base)
    clone.world.git(clone.path, "commit", "-q", "--no-verify", "-m", "a target", "--", KEPT[UNTRACKED])
    clone.world.git(clone.path, "rm", "-q", "--cached", "--", KEPT[UNTRACKED])


STATES = (committed, staged, checked_out_then_reset, never_added, target_staged, target_staged_then_unstaged,
          target_committed_then_forgotten)


@pytest.mark.parametrize("name, command", COMMANDS)
def test_the_refusal_is_the_same_whatever_git_knows_of_the_link_and_of_its_target(world, name, command):
    # refs: AC-draft-5a18af-1
    clone = stranger(world)
    base, wrong = world.git(clone.path, "rev-parse", "HEAD"), []
    answers, opened = set(), {}
    for state in STATES:
        world.git(clone.path, "reset", "-q", "--hard", base)
        world.git(clone.path, "clean", "-fdq")
        clone.keep(UNTRACKED)
        link_to(clone, name, KEPT[UNTRACKED])
        state(clone, base)
        before = world.git(clone.path, "status", "--porcelain")
        result = clone.run(*command.split())
        lacks = refusal(result, name)
        if lacks or world.git(clone.path, "status", "--porcelain") != before:
            wrong.append(f"{state.__name__}: {lacks}")
        answers.add((result.code, result.err))
        opened[state.__name__] = clone.reads()
        Path(world.env["TESSR_TEST_OPENED"]).unlink(missing_ok=True)
    assert not wrong, "\n".join(wrong)
    opened.pop(target_committed_then_forgotten.__name__)  # a file that HEAD holds is read under its own name
    assert (len(answers), {state: who for state, who in opened.items() if who}) == (1, {}), answers
    assert SECRET not in "".join(clone.said).lower()


def nothing(target: Path) -> None:
    pass


def a_folder(target: Path) -> None:
    target.mkdir()


def closed(target: Path) -> None:
    target.write_bytes(b"closed")
    target.chmod(0)


def holding(data: bytes):
    return lambda target: target.write_bytes(data)


@pytest.mark.parametrize("name, command", COMMANDS)
def test_the_refusal_has_the_same_bytes_whatever_the_target_holds(world, name, command):
    # refs: AC-draft-5a18af-1
    clone = stranger(world)
    target = clone.path / KEPT[IGNORED]
    clone.keep(IGNORED)
    own = (clone.path / name).read_bytes() if (clone.path / name).is_file() else b"schema = 1\n"
    link_to(clone, name, KEPT[IGNORED])
    clone.commit()
    answers = {}
    for what, made in {"the word": holding(f"{SECRET} = 1\n".encode()), "what its reader takes": holding(own),
                       "an empty file": holding(b""), "not UTF-8": holding(b"\xff\xfe\x00"), "nothing": nothing,
                       "a folder": a_folder, "a closed file": closed}.items():
        if target.is_dir():
            target.rmdir()
        target.unlink(missing_ok=True)
        made(target)
        answers[what] = clone.run(*command.split())
    lacks = refusal(answers["the word"], name)
    assert lacks is None, lacks
    differing = {what: outcome(answer) for what, answer in answers.items() if answer != answers["the word"]}
    assert (differing, clone.reads()) == ({}, [])


@pytest.mark.parametrize("name, command, target", [
    (IGNORE, "check", CONFIG), (MOVES, "check", IGNORE), (AGENTS, "setup agents", CONFIG),
    (CONFIG, "check", AGENTS), (LLMS, "setup agents", ATTRIBUTES)])
def test_a_link_to_another_file_that_tessera_names_is_refused_but_between_the_files_for_agents(world, name, command, target):
    # refs: AC-draft-5a18af-1
    clone = stranger(world, files={AGENTS: OURS, IGNORE: "schema = 1\n"})
    link_to(clone, name, target)
    clone.commit()
    lacks = refusal(clone.run(*command.split()), name)
    assert lacks is None, lacks


@pytest.mark.parametrize("end", [RULES, *KEPT.values(), OUTSIDE])
@pytest.mark.parametrize("first, second", [(CLAUDE, AGENTS), (AGENTS, CLAUDE)])
def test_two_names_of_one_file_are_refused_where_that_file_is_a_link_itself(world, first, second, end):
    # refs: AC-draft-5a18af-1
    clone = stranger(world, files={RULES: OURS})
    for kind, name in KEPT.items():
        if name == end:
            clone.keep(kind)
    clone.link(first, second)
    clone.link(second, clone.secret if end == OUTSIDE else end)
    clone.commit()
    before, wrong = world.git(clone.path, "status", "--porcelain"), []
    for options in ("", "--plan", f"--edit {second}", f"--edit {first} --edit {second}"):
        lacks = refusal(clone.run("setup", "agents", *options.split()), second)
        if lacks:
            wrong.append(f"{options}: {lacks}")
    assert not wrong, "\n".join(wrong)
    assert (os.readlink(clone.path / first), world.git(clone.path, "status", "--porcelain")) == (second, before)
    assert (clone.path / RULES).read_text("utf-8") == OURS
    assert (clone.holding(), clone.reads()) == ([], [])


@pytest.mark.parametrize("chain", [(LLMS, CLAUDE, AGENTS), (LLMS, AGENTS, CLAUDE)], ids="-".join)
def test_one_file_under_three_names_that_link_each_to_the_next_takes_one_block(world, chain):
    # refs: AC-draft-32c1f8-12, AC-draft-5a18af-1
    clone = stranger(world, files={chain[-1]: OURS})
    for name, to in zip(chain, chain[1:]):
        clone.link(name, to)
    clone.commit()
    ran = [clone.run("setup", "agents", "--edit", chain[-1]), clone.run("setup", "agents")]
    assert [each.code for each in ran] == [0, 0], clone.said
    text = (clone.path / chain[-1]).read_text("utf-8")
    assert (text.startswith(OURS), text.count(BEGINS)) == (True, 1), text
    assert [os.readlink(clone.path / name) for name in chain[:-1]] == list(chain[1:])


def without_stamp(result: Result) -> tuple[int, list[str]]:
    return result.code, [line for line in (result.out + result.err).splitlines() if not line.startswith("stamp: ")]


def test_a_folder_of_skills_that_is_a_link_to_a_folder_of_the_clone_is_followed(world):
    # refs: AC-draft-5a18af-1
    clone = stranger(world)
    (clone.path / "shared").mkdir()
    clone.link(".claude/skills", "../shared")
    ran = [clone.run("setup", "agents") for _ in ("first", "second")]
    assert [each.code for each in ran] == [0, 0], clone.said
    assert os.readlink(clone.path / ".claude/skills") == "../shared"
    assert "name: tessera" in (clone.path / "shared/tessera/SKILL.md").read_text("utf-8")


def test_a_tessera_folder_that_is_a_link_to_a_folder_of_the_clone_is_followed(world):
    # refs: AC-draft-32c1f8-12
    clone = stranger(world)
    commands = (("brief", "DEC-1"), ("setup", "validate", "--worktree"), ("status",))
    ordinary = [without_stamp(clone.run(*command)) for command in commands]
    shutil.move(clone.path / ".tessera", clone.path / "settings")
    clone.link(".tessera", "settings")
    assert [without_stamp(clone.run(*command)) for command in commands] == ordinary
    write_lf(clone.path / "settings/registries.toml", f"{SECRET} = 1\n" + REGISTRIES)
    named = clone.run("setup", "validate", "--worktree")
    assert (named.code != 0, SECRET in outcome(named)) == (True, True), outcome(named)


@pytest.mark.parametrize("folder, place, name, command", [
    (".claude/skills", "shared", SKILL, "setup agents"), (".claude", "shared", SKILL, "setup agents --plan"),
    (".tessera", "settings", CONFIG, "check"), (".tessera", "settings", MOVES, "check")])
@pytest.mark.parametrize("kind", KEPT)
def test_a_link_at_the_files_own_name_is_refused_behind_a_folder_that_is_followed(world, folder, place, name, command, kind):
    # refs: AC-draft-5a18af-1
    clone = stranger(world)
    clone.keep(kind)
    if (clone.path / folder).is_dir():
        shutil.move(clone.path / folder, clone.path / place)
    else:
        (clone.path / place).mkdir()
    clone.link(folder, os.path.relpath(clone.path / place, (clone.path / folder).parent))
    link_to(clone, f"{place}/{Path(name).relative_to(folder).as_posix()}", KEPT[kind])
    clone.commit()
    before = world.git(clone.path, "status", "--porcelain")
    refused = clone.run(*command.split())
    assert (refused.code, "error[E-ENGINE-UNREACHABLE]: " in refused.err, name in refused.err) == (2, True, True), \
        outcome(refused)
    assert f"if you made this link, put the text in {name} itself" in refused.err, refused.err
    assert world.git(clone.path, "status", "--porcelain") == before
    assert (clone.holding(), clone.reads()) == ([], [])


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="this system opens no file with its last link refused")
@pytest.mark.parametrize("name, text, command", [
    (CONFIG, None, "status"), (CONFIG, None, "brief DEC-1"), (MOVES, "", "check"), (IGNORE, "schema = 1\n", "check"),
    (ATTRIBUTES, None, "setup converge"), (AGENTS, OURS, f"setup agents --edit {AGENTS}"),
    ("views.toml", "schema = 1\n", "kb export public --plan")])
def test_a_file_that_becomes_a_link_to_a_secret_of_the_clone_just_before_its_open_is_refused(world, name, text, command):
    # refs: AC-draft-5a18af-1
    clone = stranger(world, files=None if text is None else {name: text})
    clone.keep(IGNORED)
    if not (clone.path / name).exists():
        write_lf(clone.path / name, "# ours\n")
        clone.commit()
    base, place, wrong, at = world.git(clone.path, "rev-parse", "HEAD"), clone.path / name, [], 0
    while at < 20:
        at += 1
        clone.run("system", "engine", "stop")
        world.git(clone.path, "reset", "-q", "--hard", base)
        world.git(clone.path, "clean", "-fdq")
        write_sitecustomize(world.root / "engine-starts-shim", swapping(place, clone.path / KEPT[IGNORED], at))
        result = clone.run(*command.split())
        if not place.is_symlink():
            break
        if (result.code, "error[E-ENGINE-UNREACHABLE]: " in result.err) != (2, True):
            wrong.append(f"at the open {at}: {outcome(result)}")
    assert not wrong, "\n".join(wrong)
    assert 1 < at < 20, f"no process opened {name}, or without end"
    assert (clone.holding(), clone.reads()) == ([], [])


@pytest.mark.parametrize("target", [OUTSIDE, IGNORED])
@pytest.mark.parametrize("command", ["setup converge --new-ledger more", "setup converge --plan --new-ledger more"])
def test_setup_converge_is_refused_before_it_starts_a_ledger(world, target, command):
    # refs: AC-draft-32c1f8-12, AC-draft-5a18af-1
    clone = stranger(world)
    clone.keep(IGNORED)
    write_lf(clone.path / CONFIG, REGISTRIES + LEXICON + directory("more", "MORE", "docs/more"))
    clone.commit("one more registry")
    world.git(clone.path, "push", "-q", "--no-verify", "origin", "HEAD:main")
    remote = Path(world.git(clone.path, "remote", "get-url", "origin"))
    clone.link(ATTRIBUTES, clone.target(target))
    before = world.remote_refs(remote), world.git(clone.path, "for-each-ref")
    lacks = refusal(clone.run(*command.split()), ATTRIBUTES)
    assert lacks is None, lacks
    assert (world.remote_refs(remote), world.git(clone.path, "for-each-ref")) == before
    (clone.path / ATTRIBUTES).unlink()
    done = clone.run("setup", "converge", "--new-ledger", "more")
    assert (done.code, "refs/tessera/alloc/more" in world.remote_refs(remote)) == (0, True), outcome(done)


@pytest.mark.parametrize("links", [{LLMS: KEPT[DECRYPTED]}, {AGENTS: RULES}, {CLAUDE: AGENTS, AGENTS: CLAUDE}],
                         ids=["a-secret", "a-document", "a-ring"])
def test_status_goes_on_without_a_file_for_agents_that_is_a_link(world, links):
    # refs: AC-draft-5a18af-1
    clone = stranger(world, files={AGENTS: OURS, RULES: PROSE})
    assert clone.run("setup", "agents", "--edit", AGENTS).code == 0
    clone.keep(DECRYPTED)
    for name, target in links.items():
        clone.link(name, target)
    clone.commit()
    told = clone.run("status")
    assert told.code == 0, outcome(told)
    assert clone.reads() == []
    assert SECRET not in "".join(clone.said).lower()
