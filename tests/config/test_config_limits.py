"""The limits of a TOML file of Tessera's own: 32 arrays and inline tables inside one another, 32 dotted parts in one
key, and an integer of 4,300 digits. Past one of them the file does not parse, and the engine still answers."""

from __future__ import annotations

import pytest

from support.oddfiles import CONFIG, IGNORE, LONG, judged, odd_repo, put
from support.world import write_lf

SYNTAX = "E-CONFIG-SYNTAX"


def arrays(count: int) -> str:
    return "[" * count + "]" * count


def tables(count: int) -> str:
    return "{a = " * (count - 1) + "{}" + "}" * (count - 1)


def both(count: int) -> str:
    opens = ["[" if level % 2 else "{a = " for level in range(count - 1)]
    return "".join(opens) + "[]" + "".join("]" if one == "[" else "}" for one in reversed(opens))


def dotted(count: int) -> str:
    return ".".join(["a"] * count)


PAST = {
    "an integer of 5,000 digits": f"odd = {LONG}\n",
    "an integer of 4,301 digits": f"odd = {'9' * 4_301}\n",
    "a negative one": f"odd = -{LONG}\n",
    "33 arrays": f"odd = {arrays(33)}\n",
    "33 inline tables": f"odd = {tables(33)}\n",
    "33 of both": f"odd = {both(33)}\n",
    "a key of 33 parts": f"{dotted(33)} = 1\n",
    "a key of 33 parts in an inline table": f"odd = {{{dotted(33)} = 1}}\n",
    "3,000 arrays": f"odd = {arrays(3_000)}\n",
    "3,000 inline tables": f"odd = {tables(3_000)}\n",
}
WITHIN = {
    "an integer of 4,300 digits": f"odd = {'9' * 4_300}\n",
    "32 arrays": f"odd = {arrays(32)}\n",
    "32 inline tables": f"odd = {tables(32)}\n",
    "32 of both": f"odd = {both(32)}\n",
    "a key of 32 parts": f"{dotted(32)} = 1\n",
    "100 arrays side by side": f"odd = [{'[], ' * 100}]\n",
    "brackets in strings": f"odd = [\"{'[' * 100}\", '{'{' * 100}', \"\\\"{'[' * 100}\"]\n",
    "brackets in a long string": f'odd = """\n{"[" * 100}\n"""\n',
    "brackets in a comment": f"odd = 1 # {'[' * 100}\n",
    "dots in a quoted key": f'"{dotted(100)}" = 1\n',
}


def written(repo, path: str, line: str) -> str:
    """The file at `path` with `line` first, whatever else it holds kept."""
    return line + ((repo / path).read_text("utf-8") if path == CONFIG else "schema = 1\n")


def answers(world, repo) -> None:
    result = world.tessr(repo, "brief", "DEC-1")
    assert result.code == 0, result.err[-400:]


files = pytest.mark.parametrize("path", [CONFIG, IGNORE])


@files
@pytest.mark.parametrize("line", PAST.values(), ids=PAST)
def test_a_file_past_a_limit_does_not_parse(world, path, line):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.1, ADR-draft-32c1f8-13.2.3, ADR-draft-32c1f8-13.2.4
    repo = odd_repo(world)
    before = (repo / CONFIG).read_text("utf-8")
    put(world, repo, {path: written(repo, path, line)})
    code, findings = judged(world, repo)
    assert code == 1 and [(found, place.split(":")[0]) for found, place in findings] == [(SYNTAX, path)], findings
    for argv in (("brief", "DEC-1"), ("status",), ("setup", "validate", "--worktree")):
        told = world.tessr(repo, *argv)
        assert "E-ENGINE-INTERNAL" not in told.out + told.err, (argv, told.err[-400:])
    write_lf(repo / CONFIG, before)
    answers(world, repo)


@files
def test_a_file_at_each_limit_parses(world, path):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.1, ADR-draft-32c1f8-13.2.3
    """What is said of it is what is said of any key no schema knows."""
    repo = odd_repo(world)
    before = (repo / CONFIG).read_text("utf-8")
    said = {}
    for name, line in WITHIN.items():
        write_lf(repo / CONFIG, before)
        put(world, repo, {path: written(repo, path, line)})
        said[name] = {code for code, _ in judged(world, repo)[1]}
    assert said == dict.fromkeys(WITHIN, {"E-CONFIG-SCHEMA"})


@files
@pytest.mark.parametrize("line", [PAST["an integer of 5,000 digits"], PAST["33 arrays"]], ids=["integer", "arrays"])
def test_the_staged_tree_and_a_commit_say_the_same(world, path, line):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4
    repo = odd_repo(world)
    world.git(repo, "switch", "-q", "-c", "odd")
    put(world, repo, {path: written(repo, path, line)})
    trees = {"staged": judged(world, repo, "--tree", "staged")}
    world.git(repo, "commit", "-q", "--no-verify", "-m", "a file past a limit")
    trees["commit"] = judged(world, repo, "--tree", "HEAD")
    for tree, (code, findings) in trees.items():
        assert code == 1 and (SYNTAX, path) in [(found, place.split(":")[0]) for found, place in findings], \
            (tree, findings)


@pytest.mark.parametrize("line", [PAST["an integer of 5,000 digits"], PAST["3,000 arrays"]], ids=["integer", "arrays"])
def test_a_view_policy_past_a_limit_is_refused_as_one_that_does_not_parse(world, line):
    # refs: ADR-draft-32c1f8-13.2.4
    repo = odd_repo(world)
    said = []
    for text in ("odd = = 1\n", line):
        put(world, repo, {"views.toml": text})
        refused = world.tessr(repo, "kb", "export", "public", "--plan", "--json")
        said.append((refused.code, refused.json()["error"]["code"]))
    assert said[0] == said[1], said
