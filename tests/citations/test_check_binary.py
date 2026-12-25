"""A markdown file with a NUL byte among its first 8,000, which git calls binary and whose Citations nobody reads:
`check` refuses it once, at the line of the first NUL, in every tree. A later NUL, or a file whose name does not say
markdown, is no finding."""

from __future__ import annotations

import pytest

from support.oddfiles import FILES, IGNORE, TWO, citers, in_each_tree, judged, odd_repo, put
from support.union import git_run
from support.world import SYMLINKS

BINARY = "E-CHECK-BINARY"
UNKNOWN = "E-CITE-UNKNOWN"
NEXT = ("save the file as UTF-8 text with no NUL byte, or, if nothing in it should cite, list it in citations.exclude "
        "and land that change on main first")
HIDDEN = b"See DEC-999.\nA \0 byte.\n"
TEXT = "See DEC-999.\nAnd DEC-1.\n"


def test_a_nul_byte_is_one_finding_at_its_line_and_stops_no_brief(world):
    # refs: AC-draft-32c1f8-11, ADR-draft-32c1f8-13.2.8
    repo = odd_repo(world)
    put(world, repo, {"n.md": HIDDEN})
    result = world.tessr(repo, "check", "--json")
    assert result.code == 1 and [(error["code"], error["location"], error["next"]) for error in result.json()["errors"]
                                 ] == [(BINARY, "n.md:2:1", NEXT)], result.out[-600:]
    assert world.tessr(repo, "brief", "DEC-1").code == 0


@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-le", "utf-16-be"])
def test_a_file_saved_as_utf_16_is_refused_until_it_is_saved_as_utf_8(world, encoding):
    # refs: AC-draft-32c1f8-11, ADR-draft-32c1f8-13.2.8
    repo = odd_repo(world)
    put(world, repo, {"n.md": TEXT.encode(encoding)})
    assert judged(world, repo) == (1, [(BINARY, "n.md:1:1")])
    put(world, repo, {"n.md": TEXT})
    assert judged(world, repo) == (1, [(UNKNOWN, "n.md:1:5")])
    assert citers(world, repo, "DEC-1") == ["n.md:2"]


def test_every_tree_refuses_a_nul_in_an_entry_and_in_a_debt_file(world):
    # refs: AC-draft-32c1f8-11, ADR-draft-32c1f8-13.2.8, ADR-7.2
    """No item of either list is stale for a file whose text nobody read."""
    repo = odd_repo(world, 'debt = ["old.md"]')
    items = "".join(f'\n[[ignore]]\ncode = "{UNKNOWN}"\npath = "{path}"\naddress = "DEC-999"\nreason = "Kept."\n'
                    for path in (TWO, "old.md"))
    put(world, repo, {TWO: FILES[TWO].encode() + b"\0\n", "old.md": HIDDEN, IGNORE: f"schema = 1\n{items}"})
    for tree, (code, findings) in in_each_tree(world, repo).items():
        assert not {"E-DEBT-STALE", "E-IGNORE-STALE"} & set(dict(findings)), (tree, findings)
        assert code == 1 and [found for found in findings if found[0] == BINARY] == [
            (BINARY, f"{TWO}:4:1"), (BINARY, "old.md:2:1")], (tree, findings)


def test_the_hook_refuses_a_nul_and_an_untracked_candidate_holds_one_too(world):
    # refs: AC-draft-32c1f8-11, ADR-draft-32c1f8-13.2.8, ADR-7.2
    repo = odd_repo(world)
    assert world.tessr(repo, "setup", "hooks").code == 0
    put(world, repo, {"docs/adr/free.md": b"# Free\n\n\0\n"})
    world.git(repo, "reset", "-q")
    assert (BINARY, "docs/adr/free.md:3:1") in judged(world, repo)[1]
    (repo / "docs/adr/free.md").unlink()
    put(world, repo, {"n.md": HIDDEN})
    refused = git_run(repo, world.env, "commit", "-m", "a hidden citation")
    assert refused.returncode == 1 and f"error[{BINARY}]: n.md:2:1" in refused.stdout + refused.stderr, \
        (refused.stdout + refused.stderr)[-600:]


@pytest.mark.parametrize(("at", "found"), [(7_999, [(BINARY, "n.md:2:1")]), (8_000, [(UNKNOWN, "n.md:1:5")])])
def test_the_first_8000_bytes_decide(world, at, found):
    # refs: AC-draft-32c1f8-11, ADR-draft-32c1f8-13.2.8
    repo = odd_repo(world)
    put(world, repo, {"n.md": b"See DEC-999.\n".ljust(at, b".") + b"\0\n"})
    assert judged(world, repo) == (1, found)


def test_a_later_nul_hides_no_citation(world):
    # refs: AC-draft-32c1f8-11
    repo = odd_repo(world)
    put(world, repo, {"n.md": b"See DEC-1.\n".ljust(9_000, b".") + b"\nSee DEC-2.\n\0\nSee DEC-2.\n"})
    assert judged(world, repo) == (0, [])
    assert (citers(world, repo, "DEC-1"), citers(world, repo, "DEC-2")) == (["n.md:1"], ["n.md:3", "n.md:5"])


@SYMLINKS
def test_what_is_no_markdown_of_the_scope_gives_no_finding(world):
    # refs: AC-draft-32c1f8-11, ADR-draft-32c1f8-13.2.8
    """An excluded file, a history file, files whose names say no markdown, and a link named as markdown that leads to
    one of them."""
    repo = odd_repo(world, 'exclude = ["raw/**"]\nhistory = ["past/**"]')
    put(world, repo, {"raw/n.md": HIDDEN, "past/n.md": HIDDEN, "logo.png": b"\x89PNG\r\n\0\0", "data.txt": HIDDEN})
    (repo / "link.md").symlink_to("data.txt")
    world.git(repo, "add", "-A")
    assert in_each_tree(world, repo) == dict.fromkeys(("worktree", "staged", "commit"), (0, []))


def test_no_item_of_the_ignore_list_accepts_a_nul(world):
    # refs: AC-draft-32c1f8-11, ADR-draft-32c1f8-13.2.8
    repo = odd_repo(world)
    put(world, repo, {"n.md": HIDDEN, IGNORE: (
        f'schema = 1\n\n[[ignore]]\ncode = "{BINARY}"\npath = "n.md"\nreason = "Kept."\n')})
    assert judged(world, repo) == (1, [(BINARY, "n.md:2:1"), ("E-IGNORE-CODE", f"{IGNORE}#ignore[0].code")])


def test_ten_thousand_nul_bytes_are_one_finding(world):
    # refs: AC-draft-32c1f8-11, ADR-draft-32c1f8-13.2.8
    repo = odd_repo(world)
    put(world, repo, {"n.md": b"# Notes\r\n" + (b"\0" * 100 + b"\r\n") * 100})
    assert judged(world, repo) == (1, [(BINARY, "n.md:2:1")])
