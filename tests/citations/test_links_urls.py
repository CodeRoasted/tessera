"""A link to a URL into the tree is judged by its path alone, and rewritten where a relative link is; every other URL is
left alone (AC-draft-4ba790-4). The tests of `tessr fix` wait for the rewrite of AC-518, decided and not built."""

from __future__ import annotations

import pytest

from support.urls import (BLOB, HOST, PLAIN, TREE, WIRE, declared_repo, declaring, edited, errors, located)

DECLARED = declaring(PLAIN, [BLOB + "{path}", TREE + "{path}"], notes=[f"{HOST}/pull/{{n}}"])
DEAD = [f"[b]({BLOB}docs/notes/0001-old.md)", f"[c]: {BLOB}docs/lost.md"]
SOUND = [f'[a]({BLOB}{WIRE}?plain=1#L9999 "Wire")',
         f"{BLOB}docs/lost.md in prose and `{BLOB}docs/lost.md`",
         f"[d]({HOST}/pull/99)",
         f"[e]({HOST}/blob/other/docs/lost.md)",
         f"[f]({TREE}docs/) and [g]({TREE})",
         f"[h]({BLOB}docs/my%20page.md)",
         f"still {BLOB}{WIRE} and <{BLOB}{WIRE}> and [the number]({HOST}/pull/1)"]
"""The lines that give no finding, the last one beside the criterion's: the Entry's own path, written bare."""


def readme(*lines: str) -> str:
    return "# Readme\n" + "".join(f"\n{line}\n" for line in lines)


FILES = {WIRE: "# NOTE-1 — Wire\n", "docs/my page.md": "# My page\n", "tools/fetch.sh": f"curl {BLOB}docs/${{NAME}}.json\n",
         "README.md": readme(*DEAD, *SOUND)}
NEXT = "correct the link's path, or add the file it names"
FOUND = [("E-LINK-TARGET", "README.md:3"), ("E-LINK-TARGET", "README.md:5")]


def repo_with(world, files: dict[str, str] | None = None, registries: str = DECLARED, name: str = "judged",
              adopt: tuple[str, ...] = ("docs/notes",)):
    return declared_repo(world, {**FILES, **(files or {})}, registries, name=name, adopt=adopt)


def test_the_two_dead_links_are_refused_and_nothing_else(world):
    # refs: AC-draft-4ba790-4
    repo = repo_with(world)
    result = world.tessr(repo, "check", "--json")
    assert (result.code, located(result)) == (1, FOUND), result.out
    for error, url, path in zip(errors(result), (f"{BLOB}docs/notes/0001-old.md", f"{BLOB}docs/lost.md"),
                                ("docs/notes/0001-old.md", "docs/lost.md")):
        assert url in error["message"] and path in error["message"].replace(url, ""), error
        assert (error["found"], error["next"]) == (path, NEXT), error
    printed = world.tessr(repo, "check", "--verbose")
    assert "tools/fetch.sh" not in printed.out + printed.err, printed.err
    for path in ("docs/notes/0001-old.md", "docs/lost.md"):
        edited(repo, path, "# Found\n")
    world.git(repo, "add", "-A")
    followed = world.tessr(repo, "check", "--json")
    assert "E-LINK-TARGET" not in [code for code, _ in located(followed)], \
        f"the files added, as `next:` says: {followed.out}"


@pytest.mark.parametrize("lists, code, debt", [
    ('\n[citations]\ndebt = ["README.md"]\n', 0, 2), ('\n[citations]\nhistory = ["README.md"]\n', 0, 0)],
    ids=["debt", "history"])
def test_a_dead_url_in_debt_is_counted_and_in_history_is_none(world, lists, code, debt):
    # refs: AC-draft-4ba790-4
    repo = repo_with(world, registries=DECLARED + lists)
    result = world.tessr(repo, "check", "--json")
    assert (result.code, errors(result)) == (code, []), result.out
    assert len(result.json().get("debt") or []) == debt, result.out


def test_a_dead_url_in_a_registry_whose_links_are_unjudged_is_none(world):
    # refs: AC-draft-4ba790-4
    unjudged = DECLARED.replace("[registries.notes]\n", "[registries.notes]\ncheck_links = false\n")
    files = {"README.md": readme(*SOUND), "docs/notes/0002-dead.md": f"# NOTE-2 — Dead\n\n{DEAD[0]}\n\n{DEAD[1]}\n"}
    judged = repo_with(world, files, name="judged")
    assert located(world.tessr(judged, "check", "--json")) == [
        ("E-LINK-TARGET", "docs/notes/0002-dead.md:3"), ("E-LINK-TARGET", "docs/notes/0002-dead.md:5")]
    result = world.tessr(repo_with(world, files, unjudged, name="unjudged"), "check", "--json")
    assert (result.code, errors(result)) == (0, []), result.out


def test_a_url_to_a_path_a_build_writes_is_an_untracked_link(world):
    # refs: AC-draft-4ba790-4
    """`links.untracked` holds for a URL as for a relative link (ADR-draft-4ba790-1, 2.4)."""
    built = DECLARED + 'untracked = ["docs/lost.md"]\n'
    result = world.tessr(repo_with(world, registries=built), "check", "--json")
    assert located(result) == FOUND[:1], result.out
    assert [(item["line"], item["resolved"]) for item in result.json()["untracked_links"]] == [(5, "docs/lost.md")]


@pytest.mark.parametrize("url, found", [
    (f"{BLOB}docs/../README.md", None), (f"{BLOB}docs//notes/./0001-wire.md", None), (f"{TREE}docs/notes/", None),
    (f"{BLOB}docs/notes/0001-Wire.md", "docs/notes/0001-Wire.md"), (f"{BLOB}docs/gone/", "docs/gone"),
    (f"{BLOB}{WIRE}#nowhere", None), ("http://GIT.example/acme/docs/blob/main/docs/lost.md", "docs/lost.md"),
    (f"{BLOB}docs/lost%23.md", "docs/lost#.md")])
def test_a_path_is_read_as_a_relative_link_from_the_root(world, url, found):
    # refs: AC-draft-4ba790-4
    repo = repo_with(world, {"README.md": readme(f"[x]({url})")})
    result = world.tessr(repo, "check", "--json")
    assert [(error["code"], error["found"]) for error in errors(result)] == (
        [("E-LINK-TARGET", found)] if found else []), result.out


def test_a_url_of_a_file_added_in_the_same_commit_is_no_finding(world):
    # refs: AC-draft-4ba790-4
    repo = repo_with(world, {"README.md": readme(*SOUND)})
    edited(repo, "README.md", readme(*SOUND, f"[new]({BLOB}docs/new.md)"))
    world.git(repo, "add", "README.md")
    alone = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert [code for code, _ in located(alone)] == ["E-LINK-TARGET"], alone.out
    edited(repo, "docs/new.md", "# New\n")
    world.git(repo, "add", "-A")
    both = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (both.code, errors(both)) == (0, []), both.out


# -- the rewrite, which waits for AC-518 -------------------------------------------------------------------------------

MOVED = "docs/notes/0001-c++ wire.md"


def run_next(world, repo, error: dict, expected: str):
    """The finding's `next:`, run as printed."""
    assert error["next"] == expected, error
    return world.tessr(repo, *error["next"].split()[1:])


def test_fix_rewrites_the_path_of_a_moved_file_and_no_other_byte(world):
    # refs: AC-draft-4ba790-4
    repo = repo_with(world, {"README.md": readme(*SOUND)})
    world.git(repo, "mv", WIRE, MOVED)
    found = world.tessr(repo, "check", "--json")
    assert located(found) == [("E-LINK-TARGET", "README.md:3")], found.out
    fixed = run_next(world, repo, errors(found)[0], "tessr fix")
    assert fixed.code == 0, fixed.out + fixed.err
    wanted = readme(SOUND[0].replace(WIRE, "docs/notes/0001-c%2B%2B%20wire.md"), *SOUND[1:])
    assert (repo / "README.md").read_bytes() == wanted.encode("utf-8")
    after = world.tessr(repo, "check", "--json")
    assert (after.code, errors(after)) == (0, []), after.out


def test_fix_rewrites_the_folder_of_a_moved_entry(world):
    # refs: AC-draft-4ba790-4
    link = f"[p]({TREE}plans/7-cache)"
    repo = repo_with(world, {"README.md": readme(link), "plans/7-cache/README.md": "# PLAN-7 — Cache\n"},
                     adopt=("docs/notes", "plans"))
    world.git(repo, "mv", "plans/7-cache", "plans/7-store")
    found = world.tessr(repo, "check", "--json")
    assert located(found) == [("E-LINK-TARGET", "README.md:3")], found.out
    fixed = run_next(world, repo, errors(found)[0], "tessr fix")
    assert fixed.code == 0, fixed.out + fixed.err
    assert (repo / "README.md").read_text("utf-8") == readme(link.replace("7-cache", "7-store"))
    assert world.tessr(repo, "check").code == 0


OWN = f"# NOTE-1 — Wire\n\n[own]({BLOB}{WIRE})\n\nbare {BLOB}{WIRE} here\n\n<{BLOB}{WIRE}>\n"


def test_an_entry_moved_by_hand_keeps_its_number_though_it_holds_its_own_bare_url(world):
    # refs: AC-draft-4ba790-4
    repo = repo_with(world, {WIRE: OWN, "README.md": "# Readme\n"})
    world.git(repo, "mv", WIRE, "docs/notes/0001-wires.md")
    found = world.tessr(repo, "check", "--json")
    assert located(found) == [("E-LINK-TARGET", "docs/notes/0001-wires.md:3")], found.out
    assert run_next(world, repo, errors(found)[0], "tessr fix").code == 0
    assert (repo / "docs/notes/0001-wires.md").read_text("utf-8") == OWN.replace(
        f"[own]({BLOB}{WIRE})", f"[own]({BLOB}docs/notes/0001-wires.md)")
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert staged.code == 0, staged.err
    world.git(repo, "commit", "-q", "-m", "renamed")
    assert "docs/notes/0001-wires.md" in world.tessr(repo, "resolve", "NOTE-1").out


def test_a_registry_move_rewrites_the_link_alone_and_the_entry_stays_bound(world):
    # refs: AC-draft-4ba790-4
    """`tessr registry move` rewrites a relative link today; its reading of a URL needs no part of AC-518."""
    repo = repo_with(world, {WIRE: OWN, "README.md": "# Readme\n"})
    moved = world.tessr(repo, "registry", "move", "notes", "--path", "docs/records")
    assert moved.code == 0, moved.out + moved.err
    assert (repo / "docs/records/0001-wire.md").read_text("utf-8") == OWN.replace(
        f"[own]({BLOB}{WIRE})", f"[own]({BLOB}docs/records/0001-wire.md)")
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert staged.code == 0, staged.err
    world.git(repo, "commit", "-q", "-m", "moved")
    assert "docs/records/0001-wire.md" in world.tessr(repo, "resolve", "NOTE-1").out
    landed_check = world.tessr(repo, "check", "--tree", "default")
    assert landed_check.code == 0, landed_check.err


def test_a_url_made_dead_by_a_deletion_is_found_by_changed(world):
    # refs: AC-draft-4ba790-4
    repo = repo_with(world, {"README.md": readme(f"[h]({BLOB}docs/my%20page.md)")})
    world.git(repo, "rm", "-q", "docs/my page.md")
    result = world.tessr(repo, "check", "--tree", "staged", "--changed", "--json")
    assert located(result) == [("E-LINK-TARGET", "README.md:3")], result.out
