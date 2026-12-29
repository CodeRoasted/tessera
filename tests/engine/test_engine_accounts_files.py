"""What root's `tessr` meets in its own clone in the place of a folder, a log or a lock (ADR-3.2.2, "Another account"):
it follows no link, writes in no file with a second name, waits on no pipe, and says what to move. So nothing outside
the clone is changed, which root's rights would allow."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.accounts import ASIDE, ROOT, Accounts, refused, refused_at_once
from support.linked import way_out
from support.world import write_sitecustomize


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def outside_of(two) -> Path:
    """An empty folder of root's, outside each clone."""
    outside = two.root / "outside"
    two.as_root("sh", "-c", f'rm -rf "{outside}" && mkdir "{outside}"')
    return outside


def ledger(two) -> str:
    remote = two.root / f"clones-{ROOT}/clone.git"
    return two.ok(ROOT, two.git_program, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/", cwd=remote)


def test_a_link_in_the_place_of_a_folder_of_root_s_clone_is_refused(two):
    # refs: AC-draft-6aa761-1
    """`.git/tessera`, then each folder that a command makes below it, then the folder of the Registry: each made a link
    to an empty folder outside, so the command has everything to write there."""
    clone = two.scoped(ROOT)
    runtime = clone / ".git/tessera"
    assert two.tessr(ROOT, clone, "check").code == 1
    two.stop(ROOT, clone)
    views = {path.split("/")[0] for path in two.stores(clone) if path.startswith("view/")}
    below = [path for path, (mode, *_) in two.tree(runtime).items() if mode & 0o170000 == 0o040000 and "/" not in path and path not in views]
    assert {"index", "scopes"} <= set(below), f"the premise: the folders of the clone's state: {below}"
    wrong = []
    for place, argv in ((runtime, ("check",)), *((runtime / name, ("check",)) for name in below),
                        (clone / "docs/dec", ("mint", "dec", "Second"))):
        outside, before = outside_of(two), ledger(two)
        two.as_root("sh", "-c", f'mv "{place}" "{place}.kept" && ln -s "{outside}" "{place}"')
        said = two.tessr(ROOT, clone, *argv)
        try:
            refused(said, found=place.name, following=f"make {place} a folder of the clone, not a link, then run the "
                                                       "command again")
        except AssertionError as error:
            wrong.append(f"--- {place.name}: {error}")
        two.kill_engines()
        if two.tree(outside):
            wrong.append(f"--- {place.name}: written outside: {sorted(two.tree(outside))[:5]}")
        if ledger(two) != before:
            wrong.append(f"--- {place.name}: a refused command moved the Ledger")
        two.as_root("sh", "-c", f'rm "{place}" && mv "{place}.kept" "{place}"')
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("whose", ["the clone's", "a Scope's"])
def test_a_link_in_the_place_of_a_folder_of_views_is_deleted(two, whose):
    # refs: AC-draft-6aa761-1
    """An engine that starts deletes what stands there, the link and not the file below what it names."""
    clone = two.scoped(ROOT)
    assert two.tessr(ROOT, clone, "check").code == 1
    two.stop(ROOT, clone)
    folders = {path[: path.index("view/") + 4] for path in two.tree(clone / ".git/tessera") if "view/" in path}
    folder = next((path for path in sorted(folders) if (path == "view") == (whose == "the clone's")), None)
    assert folder is not None, f"the premise: a folder of {whose} views: {sorted(folders)}"
    place, outside = clone / ".git/tessera" / folder, outside_of(two)
    two.as_root("sh", "-c", f'mkdir "{outside}/kept" && echo outside > "{outside}/kept/file" && rm -rf "{place}" && '
                            f'ln -s "{outside}" "{place}"')
    before = two.tree(outside)
    said = two.tessr(ROOT, clone, "check")
    assert said.code == 1 and b"DEC-999" in said.err, f"the command is answered: {said}"
    assert two.tree(outside) == before, "what the link names is changed"
    left = two.tree(clone / ".git/tessera").get(folder)
    assert left is None or left[4] is None, "the link is still there"


def test_a_link_in_the_place_of_a_file_of_root_s_clone_is_replaced(two):
    # refs: AC-draft-6aa761-1
    """`clone-id`, `engine.json` and a record of the Derived index become files, and those they named are unchanged. Of
    the records, those of the documents' citations are read by each `check`."""
    clone, outside = two.clone(ROOT), outside_of(two)
    runtime = clone / ".git/tessera"
    assert two.tessr(ROOT, clone, "check").code == 1
    two.stop(ROOT, clone)
    records = [path for path in two.tree(runtime) if path.startswith("index/") and "/citations/" in path]
    assert records, f"the premise: records of the Derived index: {sorted(two.tree(runtime))}"
    places = ["clone-id", "engine.json", *records]
    for at, place in enumerate(places):
        two.as_root("sh", "-c", f'echo outside > "{outside}/{at}" && rm -f "{runtime}/{place}" && '
                                f'ln -s "{outside}/{at}" "{runtime}/{place}"')
    before = two.tree(outside)
    said = two.tessr(ROOT, clone, "check")
    assert said.code == 1 and b"DEC-999" in said.err, said
    tree = two.tree(runtime)
    links = [place for place in places if tree[place][4] is not None]
    assert (links, two.tree(outside)) == ([], before)


def put(two, kind: str, place: Path, outside: Path) -> None:
    """`kind` at `place`: a link to a file outside, a second name of it, a folder or a named pipe."""
    two.as_root("sh", "-c", f'rm -rf "{place}" "{outside}/file" && echo outside > "{outside}/file" && ' + {
        "a link": f'ln -s "{outside}/file" "{place}"', "a second name": f'ln "{outside}/file" "{place}"',
        "a folder": f'mkdir "{place}"', "a named pipe": f'mkfifo "{place}"'}[kind])


KINDS = ("a link", "a second name", "a folder", "a named pipe")


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("name", ["engine.log", "engine.lock"])
def test_a_log_or_a_lock_that_is_no_regular_file_is_refused_until_it_is_moved(two, name, kind):
    # refs: AC-draft-6aa761-1
    clone, outside = two.clone(ROOT), outside_of(two)
    place = clone / ".git/tessera" / name
    put(two, kind, place, outside)
    before = two.tree(outside)
    following = refused_at_once(two, lambda: two.tessr(ROOT, clone, "check", seconds=10), found=name)
    assert two.tree(outside) == before, f"the file outside is changed: {before} {two.tree(outside)}"
    told = ASIDE.fullmatch(following)
    assert told is not None, f"`next` says what to move: {following!r}"
    assert two.engines() == []
    two.ok(ROOT, "sh", "-c", f"mv {told[1]} moved-aside", cwd=clone)
    said = two.tessr(ROOT, clone, "check")
    assert said.code == 1 and b"DEC-999" in said.err, f"answered once {name} is out of the way: {said}"


@pytest.mark.parametrize("kind", KINDS)
def test_a_door_whose_log_is_no_regular_file_answers_and_says_once_that_it_has_none(two, kind):
    # refs: AC-draft-6aa761-1
    clone, outside = two.clone(ROOT), outside_of(two)
    put(two, kind, clone / ".git/tessera/mcp.log", outside)
    before = two.tree(outside)
    calls = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                                                          "clientInfo": {"name": "claude-code", "version": "1"}}},
             {"method": "notifications/initialized", "params": {}},
             *({"id": at, "method": "tools/call", "params": {"name": "brief", "arguments": {"address": "DEC-1"}}}
               for at in (2, 3))]
    stdin = b"".join(json.dumps({"jsonrpc": "2.0", **call}).encode() + b"\n" for call in calls)
    two.ok(ROOT, *two.command("status"), cwd=clone)  # a loaded machine needs 20 s to start an engine, which is none of the log's
    said = two.tessr(ROOT, clone, "system", "mcp", "--client", "claude-code", stdin=stdin, seconds=15)
    replies = [json.loads(line) for line in said.out.splitlines()]
    assert {2, 3} <= {reply.get("id") for reply in replies if "First" in json.dumps(reply)}, f"the door answers: {said}"
    assert two.tree(outside) == before, "the file outside is changed"
    told = [line for line in said.err.decode("utf-8", "replace").splitlines() if "mcp.log" in line]
    assert len(told) == 1, f"said once that it has no log: {said}"


def test_a_python_that_cannot_rename_in_an_open_folder_serves_no_root(two):
    # refs: AC-draft-6aa761-1
    clone = two.clone(ROOT)
    folder = Path(two.world.root) / "no-rename"
    write_sitecustomize(folder, "import os\nos.supports_dir_fd.discard(os.rename)\n")
    two.as_root("cp", *map(str, folder.glob("*.py")), str(two.package))
    before = two.tree(clone / ".git")
    said = two.tessr(ROOT, clone, "check")
    refused(said, found="rename", following="run it as an account that is not root")
    assert (two.tree(clone / ".git"), two.engines()) == (before, [])


# -- a file of Tessera's own that is a link --------------------------------------------------------------------------------

CONFIGURATION = ".tessera/registries.toml"
BEGIN = "<!-- tessera:begin"


def test_a_configuration_that_is_a_link_to_a_file_beside_it_is_refused_to_root(two):
    # refs: AC-draft-6aa761-1
    """For root, a link that stays in the clone counts as one that leads out: nothing is said of what it names."""
    clone = two.clone(ROOT)
    place = clone / CONFIGURATION
    two.as_root("sh", "-c", 'mv "$1" "$2" && ln -s held.toml "$1"', "sh", str(place), str(place.with_name("held.toml")))
    said = two.tessr(ROOT, clone, "check")
    refused(said, found=CONFIGURATION, following=way_out(str(place)))
    two.kill_engines()
    two.as_root("sh", "-c", 'rm "$1" && mv "$2" "$1"', "sh", str(place), str(place.with_name("held.toml")))
    said = two.tessr(ROOT, clone, "check")
    assert said.code == 1 and b"DEC-999" in said.err, f"root is answered once it is a file: {said}"


WHO = ["root", "another account"]


def account(two, who: str) -> int:
    return ROOT if who == "root" else two.user


@pytest.mark.parametrize("who", WHO)
def test_setup_agents_writes_in_the_one_file_that_has_two_names(two, who):
    # refs: AC-draft-6aa761-1
    clone = two.clone(uid := account(two, who))
    two.write(uid, clone / "AGENTS.md", "# Ours\n\nA line of the project's.\n")
    two.ok(uid, "ln", "-s", "AGENTS.md", str(clone / "CLAUDE.md"))
    said = two.tessr(uid, clone, "setup", "agents", "--edit", "AGENTS.md")
    assert said.code == 0, said
    text = (clone / "AGENTS.md").read_text("utf-8")
    assert text.count(BEGIN) == 1 and "A line of the project's." in text, f"the block is beside the project's text:\n{text}"
    assert (clone / "CLAUDE.md").is_symlink() and (clone / "CLAUDE.md").readlink() == Path("AGENTS.md"), "the link is gone"


@pytest.mark.parametrize("who", WHO)
def test_status_names_an_instruction_file_that_is_a_link_to_any_other_file(two, who):
    # refs: AC-draft-6aa761-1
    """A file that Tessera names itself is never read through a link, whichever account asks and wherever it leads."""
    clone = two.clone(uid := account(two, who))
    said = two.tessr(uid, clone, "setup", "agents")
    assert said.code == 0 and (clone / "AGENTS.md").is_file(), f"the premise: AGENTS.md is managed: {said}"
    told = "A line that only the other file holds"
    two.write(uid, clone / "docs/other.md", f"{told}\n")
    before = two.tessr(uid, clone, "status")
    assert not [line for line in notices(before) if "CLAUDE.md" in line], f"the premise: no notice yet: {before}"
    two.ok(uid, "ln", "-sf", "docs/other.md", str(clone / "CLAUDE.md"))
    said = two.tessr(uid, clone, "status")
    assert said.code == 0 and told.encode() not in said.out + said.err, said
    assert [line for line in notices(said) if "CLAUDE.md" in line], f"`notice[agents]` names CLAUDE.md: {said}"


def notices(said) -> list[str]:
    return [line for line in (said.out + said.err).decode("utf-8", "replace").splitlines() if "notice[agents]" in line]
