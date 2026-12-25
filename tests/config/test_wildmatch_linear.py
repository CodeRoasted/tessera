"""The time a pattern of the configuration takes on a path: bounded by the product of their lengths, however many stars
the pattern holds. The first tests match in a process of their own, which a backtracking matcher would never leave; the
last run `tessr` on a repository whose configuration holds such a pattern, and ask it something else after."""

from __future__ import annotations

import subprocess
import sys

import pytest

from support.linear import CAP_SECONDS, HOLDERS, ON_LINUX, REGISTRIES, judged_in

STARS, NAME = 12, 60
"""The pattern and the name that never ended: as many stars, each before an `a`, then a `b`; as many `a`."""
MORE = 4
MOST_MORE = 32
"""How many times as long `MORE` times the stars beside `MORE` times the name may take: twice the product."""
ALLOWED_SECONDS = 1.0
"""How much more processor time a command may take with that pattern than with `b`."""
MATCHING = """
import sys, time
from tessr.config import wildmatch
stars, name, runs = map(int, sys.argv[1:])
least = None
for attempt in range(3):
    began = time.process_time()
    for run in range(runs):
        mark = f"x{attempt}y{run}z"  # a pattern of its own, so that nothing kept from another answers for it
        assert not wildmatch.matches(mark + "*a" * stars + "*b", mark + "a" * name)
        assert wildmatch.matches(mark + "*a" * stars + "*b", mark + "a" * name + "b")
    least = min(time.process_time() - began, least or 1e9)
print(least)
"""


def pattern(stars: int) -> str:
    return "*a" * stars + "*b"


def matching(stars: int, name: int, runs: int = 100) -> float:
    """The processor time of `runs` matches of a pattern of `stars` stars, a name of `name` letters."""
    argv = [sys.executable, "-c", MATCHING, str(stars), str(name), str(runs)]
    try:
        done = subprocess.run(argv, capture_output=True, encoding="utf-8", timeout=CAP_SECONDS * 3)
    except subprocess.TimeoutExpired:
        raise AssertionError(f"a pattern of {stars} stars beside a name of {name} letters: no end after "
                             f"{CAP_SECONDS * 3:.0f} s") from None
    assert done.returncode == 0, done.stderr
    return float(done.stdout)


def test_a_pattern_and_a_name_four_times_as_long_take_at_most_twice_the_product():
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    few, many = matching(STARS, NAME), matching(STARS * MORE, NAME * MORE)
    assert many <= MOST_MORE * few, f"{many / few:.1f} times as long ({few:.3f} s, {many:.3f} s)"


KEYS = {
    "exclude": lambda text, value: text.replace('path = "docs/records"\n', f'path = "docs/records"\nexclude = ["{value}"]\n'),
    "citations-exclude": lambda text, value: f'{text}\n[citations]\nexclude = ["{value}"]\n',
    "citations-history": lambda text, value: f'{text}\n[citations]\nhistory = ["{value}"]\n',
    "links-untracked": lambda text, value: f'{text}\n[links]\nuntracked = ["{value}"]\n',
}
"""Each key that holds patterns, in a configuration of its own."""
COMMANDS = {"check-staged": ("check", "--tree", "staged"), "check-landed": ("check",),
            "validate": ("setup", "validate", "--worktree")}
"""Each command, and whether the pattern is staged alone or on the default branch, whose configuration says what most
keys leave out."""


@pytest.fixture(scope="module")
def judged(tmp_path_factory: pytest.TempPathFactory):
    """Files that each key's pattern is matched against, and none matches: candidates of the Registry, a file with a dead
    id, and a file with a link to nothing."""
    name = "a" * NAME
    with judged_in(tmp_path_factory.mktemp("wildmatch-linear")) as made:
        for path in (f"docs/records/{name}", f"docs/records/{name}.md", name, f"{name}.md"):
            made.write(path, ("REC-" + "9\n").encode("ascii"))
        made.write(HOLDERS["markdown"][0], f"[a](../{name}c)\n".encode("ascii"))
        made.world.git(made.repo, "add", "-A")
        made.world.git(made.repo, "commit", "-q", "--no-verify", "-m", "names of many letters")
        yield made


@ON_LINUX
@pytest.mark.parametrize("command", COMMANDS)
@pytest.mark.parametrize("key", KEYS)
def test_a_command_ends_whose_configuration_holds_a_pattern_of_many_stars(judged, key, command):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    git, base = judged.world.git, judged.world.git(judged.repo, "rev-parse", "HEAD")
    used = {}
    try:
        for value in ("b", pattern(STARS)):
            judged.world.write_config(judged.repo, KEYS[key](REGISTRIES, value), remote="")
            git(judged.repo, "add", "-A")
            if command == "check-landed":
                git(judged.repo, "commit", "-q", "--no-verify", "-m", f"{key}: {value}")
            used[value], code, said = judged.run(*COMMANDS[command])
            assert code in (0, 1) and b"E-CONFIG" not in said, said
    finally:
        git(judged.repo, "reset", "-q", "--hard", base)
    simple, starred = used["b"], used[pattern(STARS)]
    assert starred <= simple + ALLOWED_SECONDS, f"{starred:.2f} s, and {simple:.2f} s with the pattern b"
    _, code, said = judged.run("status")
    assert code == 0, said
