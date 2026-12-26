"""One hostile text in every place that a repository gives a stranger beside its configuration, the moves file, the ignore
list, the names of files, headings, links and declared names, and in the operands of commands: whatever a command prints, no word
of it stands in a `next:` outside a quoted operand (ADR-26.2.24.14). `tests/config` holds the same of the configuration."""

from __future__ import annotations

import json
import os

import pytest

from support.rewritten import REGISTRIES
from support.strangers import KINDS, MARK, ORDER, WRITTEN, amended, loose, unprinted
from support.world import World, local_repo_with, run_bounded, write_lf

GLOBAL = """
[global]
key = "names"
files = ["docs/names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
ID, BODY = "DEC-1", "0" * 40
FOREIGN = "xx::" + ID
"""An Address of a scope that nothing declares, in two pieces: this repository reads its own tests for citations."""
MOVES = ("retire\t{}\t1", "retire\tDEC-1\t1\t{}\t{}", "retire-name\t{}\t1\tVault", "retire-name\tVault\t1\t{}", "release-name\t{}\t1",
         "restore\t{}\t1", "relink\t{}\tdocs/dec/DEC-1.md", "relink\tDEC-1\t{}", "confirm\t{}\tA\tA\t" + BODY,
         "confirm\tDEC-1.1\t{}\t{}\t" + BODY, "section\t{}\tA\tDEC-1.2\tA\t" + BODY, "section\tDEC-1.1\t{}\tDEC-1.2\t{}\t" + BODY,
         "section\tDEC-1.1\tA\t{}\tA\t" + BODY, "released\t{}\tDEC-1", "released\tDEC-9\t{}", "draft\tDEC-draft-0a1b2c-1\t{}",
         "draft\t{}\tdocs/dec/x.md", "adopt\t{}", "{}")
"""The kinds of lines of the moves file, the text in each field that a stranger writes."""


def steps(world: World, repo, *argv: str) -> list[str]:
    """Each `next:` that a command prints, as text and in its `--json`, and nothing that a line cannot show."""
    env = {**world.env, "GIT_EDITOR": "false"}
    done = run_bounded(["tessr", *argv], cwd=repo, env=env, capture_output=True)
    text = (done.stdout + b"\n" + done.stderr).decode("utf-8", "surrogateescape")
    assert "Traceback" not in text and "E-ENGINE-INTERNAL" not in text, (argv, text[:1500])
    # a brief prints a document, and a tab stands between the fields of an act
    assert argv[0] == "brief" or not set(unprinted(done.stdout + done.stderr)) - {"'\\t'"}, (argv, done)
    out = [line.partition("next: ")[2] for line in text.split("\n") if line.lstrip().startswith("next: ")]
    answer = run_bounded(["tessr", *argv, "--json"], cwd=repo, env=env, capture_output=True).stdout.decode("utf-8")
    todo = [json.loads(answer)] if answer.startswith(("{", "[")) else []
    while todo:
        held = todo.pop()
        if isinstance(held, dict):
            for key, value in held.items():
                out += [value] if key in ("next", "apply") and isinstance(value, str) else []
                todo.append(value)
        elif isinstance(held, list):
            todo += held
    return out


def judged(world: World, repo, commands: tuple[tuple[str, ...], ...], least: int) -> None:
    told = [(argv, step) for argv in commands for step in steps(world, repo, *argv)]
    wrong = [(argv, step) for argv, step in told if loose(step)]
    assert len(told) >= least, f"{len(told)} next lines: the premise"
    assert not wrong, f"{len(wrong)} of {len(told)}: " + "\n".join(map(repr, wrong[:12]))


@pytest.fixture
def repo(world):
    return local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\n- Alpha.\n- Beta.\n",
                                   "docs/names.md": "# Names\n\n| Name | Meaning |\n|---|---|\n| Vault | a thing |\n"},
                           REGISTRIES + GLOBAL)


def test_no_word_of_a_text_in_the_moves_file_or_the_ignore_list_is_a_word_of_a_next(world, repo):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    kept = [text for text in WRITTEN if text.isprintable()]
    write_lf(repo / ".tessera/moves", "".join(line.replace("{}", text) + "\n" for text in kept for line in MOVES))
    judged(world, repo, (("check",), ("status",), ("fix", "--plan"), ("sync",)), 20)
    (repo / ".tessera/moves").unlink()
    items = "".join(f'[[ignore]]\ncode = {json.dumps(code)}\npath = {json.dumps(path)}\naddress = {json.dumps(address)}\n'
                    f'reason = {json.dumps(text)}\n\n' for text in WRITTEN for code, path, address in (
                        (text, "a.md", ID), ("E-CITE-UNKNOWN", text, ID), ("E-CITE-UNKNOWN", "a.md", text), ("E-LINK-TARGET", text, text)))
    write_lf(repo / ".tessera/ignore.toml", f"schema = 1\n\n{items}")
    judged(world, repo, (("check",), ("status",)), 10)


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no such name")
def test_no_word_of_a_text_in_a_name_a_heading_or_a_link_is_a_word_of_a_next(world, repo):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    for number, text in enumerate(WRITTEN, start=2):
        write_lf(repo / f"docs/dec/{text}.md", f"# {text}\n\n## {text}\n\nSee DEC-1.9, DEC-77 and [a]({text}.md).\n")
        write_lf(repo / f"docs/dec/DEC-{number}-{text}.md", f"# DEC-{number} — {text}\n\n- {text}\n\nSee DEC-{number}.4.\n")
        write_lf(repo / f"{text}.md", f"# {text}\n\nSee DEC-1.7, WORD-1, WORD-9, {FOREIGN} and [b](<{text}>).\n")
    names = (repo / "docs/names.md").read_text("utf-8")
    write_lf(repo / "docs/names.md", names + "".join(f"| {text} | a thing |\n" for text in WRITTEN))
    world.git(repo, "add", "-A")
    judged(world, repo, (("check",), ("check", "--tree", "staged"), ("status",), ("fix", "--plan"), ("fix",), ("sync",),
                         ("adopt", "docs/dec", "--plan"), ("setup", "validate", "--worktree")), 40)


@pytest.mark.parametrize("text", WRITTEN, ids=KINDS)
def test_no_word_of_an_operand_is_a_word_of_a_next(world, repo, text):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    judged(world, repo, (("brief", text), ("resolve", text), ("find", text), ("adopt", text, "--plan"), ("relink", ID, text),
                         ("retire", text), ("fix", "confirm", text), ("fix", "renumber", "--plan", f"{text}={text}"), ("mint", text, "A"),
                         ("mint", "names", text, "--plan"), ("explain", text), ("check", "--was", text), (text,)), 8)


@pytest.mark.parametrize("text", [WRITTEN[0], WRITTEN[2], WRITTEN[3], ORDER], ids=["words", "single", "expansion", "order"])
def test_no_word_of_an_operand_of_a_rarer_command_is_a_word_of_a_next(world, repo, text):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    judged(world, repo, (
        ("registry", "move", text), ("registry", "move", text, "--path", text), ("registry", "migrate", text, "--plan"),
        ("setup", "detect", text), ("setup", "declare", text), ("setup", "declare", "docs", "--key", text, "--prefix", text),
        ("setup", "horizon", text), ("setup", "clear", "--confirm", text, "--digest", text), ("status", text),
        ("ledger", "reset", text, "--plan"), ("ledger", "purge", text, "--plan"), ("ledger", "restore", text),
        ("find", "dec", "--where", f"{text} = 1"), ("find", "dec", "--where", f"state = {text}"), ("find", "dec", "--n", text),
        ("brief", ID, "--list", text), ("brief", ID, "--tree", text), ("resolve", ID, "--tree", text), ("check", "--tree", text),
        ("retire", ID, "--by", text), ("check", "--code", text), ("check", "--path", text), ("fix", "name", text),
        ("mint", "names", "Another", "--also", text, "--alias", text), ("kb", "export", text), ("draft", "stop", "--digest", text)), 20)


def ledger_of(world: World, repo, commit: str, name: str, prefix: str) -> str:
    """The Ledger `commit` as the first commit of another Registry, `name`, under `prefix`."""
    def blob(text: str) -> str:
        done = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=repo, env=world.env, input=text.encode("utf-8"),
                           capture_output=True)
        return done.stdout.decode("ascii").strip()

    written = {"registry": blob(f"{name}\n"), "prefixes": blob(f"{prefix}\n")}
    held = dict(reversed(line.split("\t")) for line in world.git(repo, "ls-tree", commit).split("\n"))
    tree = "".join(f"100644 blob {written.get(file, meta.split()[2])}\t{file}\n" for file, meta in sorted(held.items()))
    made = run_bounded(["git", "mktree"], cwd=repo, env=world.env, input=tree.encode("ascii"), capture_output=True)
    return world.git(repo, "commit-tree", made.stdout.decode("ascii").strip(), "-m", "a ledger")


PUSHED = (f"{MARK};{MARK}", f"$({MARK})", f"`{MARK}`", f"{MARK}'{MARK};{MARK}'{MARK}", f'{MARK}"{MARK};{MARK}"{MARK}', f"{MARK}&{MARK}")
"""The names of ledgers that somebody pushed and nothing declares: git lets a ref hold each."""


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no file of such a ref")
@pytest.mark.parametrize("held", ["its-own-ledger", "another-s-ledger", "a-commit-that-is-none"])
def test_no_word_of_the_name_of_a_ledger_that_was_pushed_is_a_word_of_a_next(world, repo, held):
    # refs: AC-draft-f3c4e1-1, AC-610, ADR-26.2.24.14
    commit = world.git(repo, "rev-parse", "HEAD" if held == "a-commit-that-is-none" else "refs/tessera/alloc/dec")
    for number, name in enumerate(PUSHED):
        world.git(repo, "update-ref", f"refs/tessera/alloc/{name}",
                  commit if held != "its-own-ledger" else ledger_of(world, repo, commit, name, f"Q{number}"))
    judged(world, repo, (("check",), ("status",), ("setup", "converge"), ("setup", "converge", "--plan"), ("system", "fetch"),
                         ("mint", "dec", "Another"), ("status", PUSHED[0]),
                         *((*command, name, *after) for name in PUSHED for command, after in (
                             (("ledger", "purge"), ()), (("ledger", "purge"), ("--plan",)), (("ledger", "reset"), ("--plan",)),
                             (("ledger", "purge"), ("--confirm", name, "--digest", "0" * 16)),
                             (("ledger", "purge"), ("--confirm", "another", "--digest", "0" * 16))))), 20)


@pytest.mark.parametrize("text", WRITTEN, ids=KINDS)
def test_no_word_of_the_prefix_that_a_pushed_ledger_records_is_a_word_of_a_next(world, repo, text):
    # refs: AC-draft-f3c4e1-1, AC-610, ADR-26.2.24.14
    """And it stops nothing that the same Ledger with a prefix of the usual kind does not: a push that is odd is no lock."""
    commands = (("check",), ("status",), ("brief", ID), ("setup", "converge", "--plan"), ("mint", "dec", "Another", "--plan"),
                ("ledger", "purge", "gone", "--plan"), ("system", "fetch"))
    commit, codes = world.git(repo, "rev-parse", "refs/tessera/alloc/dec"), []
    for prefix in ("GONE", text):
        commit = amended(world, repo, commit, registry="gone\n", prefixes=f"{prefix}\n")
        world.git(repo, "update-ref", "refs/tessera/alloc/gone", commit)
        codes.append([world.tessr(repo, *argv).code for argv in commands])
    assert codes[0] == codes[1] and codes[0][:3] == [0, 0, 0], codes
    judged(world, repo, (*commands, ("setup", "converge"), ("mint", "dec", "Another")), 4)


@pytest.mark.parametrize("text", [f"$({MARK});{MARK}", f"{MARK},{MARK}", f"{MARK}'{MARK}&{MARK}'{MARK}"], ids=["expansion", "comma", "single"])
def test_the_purge_of_a_pushed_ledger_with_an_odd_prefix_is_made_and_no_word_of_it_is_a_word_of_its_next(world, repo, text):
    # refs: AC-130, AC-draft-f3c4e1-1, ADR-26.2.24.14
    """In Local mode, where the purge writes the floor itself: a prefix that a ref can hold, whatever else it holds."""
    commit = world.git(repo, "rev-parse", "refs/tessera/alloc/dec")
    world.git(repo, "update-ref", "refs/tessera/alloc/gone", amended(world, repo, commit, registry="gone\n", prefixes=f"{text}\n"))
    planned = world.tessr(repo, "ledger", "purge", "gone", "--plan", "--json")
    assert planned.code == 0, planned
    done = world.tessr(repo, "ledger", "purge", "gone", "--confirm", "gone", "--digest", planned.json()["digest"], "--json")
    assert done.code == 0, done
    step = done.json()["next"]
    assert "move the horizon" in step and not loose(step), step
    assert "refs/tessera/alloc/gone" not in world.git(repo, "for-each-ref", "--format=%(refname)")


@pytest.mark.parametrize("finals", [("{}",), ("{}-1", "{}-2")], ids=["one", "two"])
@pytest.mark.parametrize("text", WRITTEN, ids=KINDS)
def test_no_word_of_the_ids_that_a_pushed_ledger_gives_a_draft_is_a_word_of_a_next_and_none_stops_a_check(world, text, finals):
    # refs: AC-draft-f3c4e1-1, ADR-2.2, ADR-26.2.24.14
    """The Ledger's `map`, whose second field is asked nothing: a page that cites the Provisional id reads it."""
    draft = "DEC-" + "draft-0a1b2c-1"
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 \u2014 First\n", "notes.md": f"# Notes\n\nSee {draft}.\n"}, REGISTRIES,
                           adopt=("docs/dec",))
    ref = "refs/tessera/alloc/dec"
    world.git(repo, "update-ref", ref, amended(world, repo, world.git(repo, "rev-parse", ref),
                                               map="".join(f"draft\t{draft}\t{final.format(text)}\n" for final in finals)))
    assert world.tessr(repo, "check").code in (0, 1)
    judged(world, repo, (("check",), ("status",), ("brief", draft)), 2)


@pytest.mark.parametrize("text", WRITTEN[:4] + (ORDER,), ids=(*KINDS[:4], "order"))
def test_no_word_of_two_lines_of_the_moves_file_that_conflict_is_a_word_of_a_next(world, repo, text):
    # refs: AC-draft-f3c4e1-1, AC-28, ADR-26.2.24.14
    write_lf(repo / ".tessera/moves", "".join(f"{line}\n" for line in (
        f"relink\t{text}\tdocs/dec/DEC-1.md", f"relink\t{text}\tdocs/dec/a.md", f"retire\t{text}\t1", f"retire\t{text}\t1\tDEC-1",
        f"section\t{text}\tA\tDEC-1.2\tA\t{BODY}", f"section\t{text}\tA\tDEC-1.3\tA\t{BODY}", f"released\t{text}\tDEC-1",
        f"released\t{text}\tDEC-2", f"draft\t{text}\tdocs/dec/x.md", f"draft\t{text}\tdocs/dec/y.md")))
    judged(world, repo, (("check",), ("status",), ("fix", "--plan"), ("sync",)), 6)


@pytest.mark.parametrize("line, wrong", [('prefix = "DEC"', 'prefix = ["DEC"]'), ('prefix = "DEC"', "prefix = { a = 1 }")],
                         ids=["list", "table"])
def test_a_value_of_another_kind_in_the_configuration_is_refused_at_its_place(world, repo, line, wrong):
    # refs: UGD-20.2
    path = repo / ".tessera/registries.toml"
    write_lf(path, path.read_text("utf-8").replace(line, wrong, 1))
    done = run_bounded(["tessr", "check"], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert "error[E-CONFIG-SCHEMA]: .tessera/registries.toml#registries.dec.prefix: " in done.stderr + done.stdout, done
    assert "E-ENGINE-INTERNAL" not in done.stderr + done.stdout and MARK not in done.stderr


HONEST = (
    (("brief", "Vaul"), "tessr brief Vault"),
    (("resolve", "DEC-1.7"), "correct the address, reading the entry first: tessr brief DEC-1"),
    (("find", "dex", "x"), "name one registry: dec (DEC), names (WORD)"),
    (("mint", "DEC", "A"), 'DEC is the prefix of registry dec: tessr mint dec "A"'),
    (("registry", "move", "dec"), "name the new path, the new template or both: tessr registry move dec --path <path> --template <template>"),
    (("retire", "DEC-1"), "if DEC-1 is superseded: tessr retire DEC-1 --by <its successor>; if it is withdrawn for good: tessr retire DEC-1 "
                          "--force"),
    (("ledger", "purge", "dec", "--plan"), "remove [registries.dec] from the configuration on the default branch first, or reset it and keep "
                                           "it declared"),
    (("setup", "horizon", "v9"), "name a first-parent commit of the default branch: git log --first-parent --format=%H main"),
    (("check",), "tessr adopt docs/dec/draft.md --plan"),
    (("setup", "validate", "--worktree"), "remove colour from [global]"),
    (("setup", "validate", "--worktree"), "remove shade from [registries.dec]"),
)
"""Lines that a user sees most, and each value in them one word: it stands bare, and the line is what it was."""


def test_a_value_of_one_word_stands_bare_in_the_lines_that_users_see_most(world, repo):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    write_lf(repo / "docs/dec/draft.md", "# A draft\n")
    path = repo / ".tessera/registries.toml"
    kept = path.read_text("utf-8")
    for argv, line in HONEST:
        if argv[:2] == ("setup", "validate"):
            write_lf(path, kept.replace("counter_start = 1", "counter_start = 1\nshade = 2", 1).replace("[global]", '[global]\ncolour = "red"'))
        assert line in steps(world, repo, *argv), (argv, steps(world, repo, *argv))
