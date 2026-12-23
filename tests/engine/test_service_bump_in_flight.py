"""AC-537, the fetch during a schema bump in flight (RUL-208): a fetch reads the Coordinate alone before it fetches,
reads the working tree's own configuration after it while a bump is in flight, and every writer waits for the landing.
The fixture is `support.bump`'s; the Action's sequence is asserted in tests/system/test_action.py."""

from __future__ import annotations

from pathlib import Path

from support.bump import (NEW, OLD, REGISTRIES, TREE_CONFIGURATION, TREE_LINE, appended, bump_remote, fresh_clone,
                          local_bump, published, scope_table)
from support.check import located, stamp_block
from support.world import STARTED, write_lf

SCHEMA_KEY = f"origin/main:{REGISTRIES}#schema"
LEDGERS = ("dec", "spec")


def refused_as_bump(result, location: str = SCHEMA_KEY, what: str = "") -> None:
    """`result`, a `--json` answer, refused `E-CONFIG-SCHEMA` at the Desired state's `schema` key, exit 1, its `next:`
    naming both schemas and no repair (RUL-208, point 5)."""
    error = result.error()
    errors = error if isinstance(error, list) else [error]
    assert (result.code, [(item["code"], item["location"]) for item in errors]) == (
        1, [("E-CONFIG-SCHEMA", location)]), f"{what}: exit {result.code}\n{result.out}\n{result.err}"
    said = errors[0]["next"]
    assert f"schema {OLD}" in said and f"schema {NEW}" in said and "repair" not in said, f"{what}: {said}"


def refs_under(world, repo: Path, prefix: str = "refs/tessera/") -> dict[str, str]:
    out = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", prefix)
    return dict(line.split(" ", 1) for line in out.splitlines() if line)


def store_bytes(clone: Path, scope: str) -> dict[str, bytes]:
    """Every file of `scope`'s store and its records beside it, by path, read whole."""
    root = clone / ".git/tessera/scopes"
    return {str(path.relative_to(root)): path.read_bytes() for path in sorted(root.rglob("*"))
            if path.is_file() and path.relative_to(root).parts[0].startswith(scope)}


def test_ac537_the_fetch_in_remote_mode_reads_the_working_trees_configuration(world):
    remote, _ = bump_remote(world)
    clone = fresh_clone(world, remote, "fresh")
    plan = world.tessr(clone, "system", "fetch", "--plan")
    assert plan.code == 0, f"the plan:\n{plan.out}\n{plan.err}"
    assert plan.out.splitlines()[-1] == TREE_LINE, f"the plan prints the configuration line:\n{plan.out}"
    assert "git fetch" in plan.out.splitlines()[0], f"the plan prints the git fetch command first:\n{plan.out}"
    assert refs_under(world, clone) == {}, "a plan moves no ref"
    fetched = world.tessr(clone, "system", "fetch", "--json")
    assert fetched.code == 0, f"the fetch:\n{fetched.out}\n{fetched.err}"
    answer = fetched.json()
    assert answer["configuration"] == TREE_CONFIGURATION, answer
    assert [(item["registry"], item["before"]) for item in answer["ledgers"]] == [(key, None) for key in LEDGERS], \
        f"each ledger new: {answer['ledgers']}"
    heads = {key: world.git(remote, "rev-parse", f"refs/tessera/alloc/{key}") for key in LEDGERS}
    assert {item["registry"]: item["after"] for item in answer["ledgers"]} == heads, answer["ledgers"]
    marks = (clone / ".git/tessera/high-water.json").read_text("utf-8")
    assert all(head in marks for head in heads.values()), f"each High-water mark at its Ledger head: {marks}"
    judged = world.tessr(clone, "check", "--tree", "HEAD", "--fetched")
    assert (judged.code, judged.err, judged.out.splitlines()[0]) == (0, "", "✓ 0 findings"), judged.out + judged.err
    assert stamp_block(world.tessr(clone, "check", "--tree", "HEAD", "--fetched", "--verbose").out).configuration == \
        f"configuration: commit (default branch at schema {OLD}, this tool reads schema {NEW})"


def test_ac537_the_human_fetch_names_the_working_tree(world):
    remote, _ = bump_remote(world)
    clone = fresh_clone(world, remote, "fresh")
    fetched = world.tessr(clone, "system", "fetch")
    assert (fetched.code, fetched.out.splitlines()[-1]) == (0, TREE_LINE), fetched.out + fetched.err
    assert [line.split()[:2] for line in fetched.out.splitlines() if line.startswith("  ")] == \
        [[key, "ledger"] for key in LEDGERS], fetched.out


def test_ac537_the_lazy_fetch(world):
    remote, _ = bump_remote(world)
    clone = fresh_clone(world, remote, "lazy")
    judged = world.tessr(clone, "check", "--verbose")
    assert (judged.code, judged.err, judged.out.splitlines()[0]) == (0, "", "✓ 0 findings"), judged.out + judged.err
    assert stamp_block(judged.out).fetched == "fetched by this run", judged.out


def test_ac537_the_foreign_scopes(world):
    pub, _ = published(world, "pub")
    remote, _ = bump_remote(world, scope_table(pub.as_uri()))
    clone = fresh_clone(world, remote, "fresh")
    fetched = world.tessr(clone, "system", "fetch")
    assert fetched.code == 0 and "scope pub: fetched" in fetched.out.splitlines(), fetched.out + fetched.err
    tip = world.git(pub, "rev-parse", "refs/heads/main")
    held = world.git(clone / ".git/tessera/scopes/pub.git", "--git-dir", ".", "rev-parse", "refs/tessera/tip")
    assert held == tip, f"the store holds the Scope's tip {tip}, found {held}"


def test_ac537_a_stale_record_of_the_default_branch(world):
    remote, developer = bump_remote(world)
    clone = fresh_clone(world, remote, "stale", branch="main")
    world.git(developer, "push", "-q", "origin", "bump:main")
    held = world.git(clone, "rev-parse", "origin/main")
    fetched = world.tessr(clone, "system", "fetch")
    landed = world.git(clone, "rev-parse", "origin/main")
    assert landed != held and landed == world.git(remote, "rev-parse", "main"), "the fetch moved origin/main"
    line = fetched.out.splitlines()[-1]
    assert fetched.code == 0 and line.startswith(f"configuration: default branch at {landed[:12]}") and \
        "schema" not in line, f"the fetched Default branch's commit, with no schema clause:\n{fetched.out}{fetched.err}"


def test_ac537_neither_configuration_read(world):
    pub, _ = published(world, "pub")
    remote, developer = bump_remote(world, scope_table(pub.as_uri()))
    world.git(developer, "switch", "-q", "-c", "unbumped", "main")
    world.git(developer, "commit", "-q", "--allow-empty", "-m", "a branch still at the old schema")
    world.git(developer, "push", "-q", "origin", "unbumped")
    clone = fresh_clone(world, remote, "unbumped", branch="unbumped")
    refused = world.tessr(clone, "system", "fetch", "--json")
    refused_as_bump(refused, what="the fetch")
    ledgers = {name for name in refs_under(world, clone) if not name.endswith(STARTED.removeprefix("refs/tessera/reset"))}
    assert ledgers == {f"refs/tessera/fetched/origin/{key}" for key in LEDGERS}, \
        "the fetch brought the ledgers before it refused"
    assert world.git(clone, "rev-parse", "origin/main") == world.git(remote, "rev-parse", "main")
    assert not (clone / ".git/tessera/scopes/pub.git").exists(), "no Scope is fetched"
    stored = fresh_clone(world, remote, "stored", branch="bump")
    assert world.tessr(stored, "system", "fetch").code == 0
    world.git(stored, "switch", "-q", "unbumped")
    before = store_bytes(stored, "pub")
    assert before, "the Scope's store was fetched before"
    pub_developer = world.root / "pub-developer"
    write_lf(pub_developer / "docs/later.md", "# Later\n")
    world.commit_all(pub_developer, "a later commit of the Scope")
    world.git(pub_developer, "push", "-q", "origin", "main")
    refused_as_bump(world.tessr(stored, "system", "fetch", "--json"), what="the fetch with a store")
    assert store_bytes(stored, "pub") == before, "the store is byte-unchanged"


def test_ac537_local_mode(world):
    repo = local_bump(world)
    fetched = world.tessr(repo, "system", "fetch", "--json")
    assert fetched.code == 0, fetched.out + fetched.err
    answer = {key: value for key, value in fetched.json().items() if key not in ("coordinate", "engine_version")}
    assert answer == {"mode": "local", "configuration": TREE_CONFIGURATION}, answer
    judged = world.tessr(repo, "check")
    assert (judged.code, judged.err, judged.out.splitlines()[0]) == (0, "", "✓ 0 findings"), judged.out + judged.err


def test_ac537_local_mode_fetches_the_scopes(world):
    pub, _ = published(world, "pub")
    repo = local_bump(world, scope_table(pub.as_uri()))
    fetched = world.tessr(repo, "system", "fetch")
    assert fetched.code == 0 and "scope pub: fetched" in fetched.out.splitlines(), fetched.out + fetched.err


WRITERS = (("sync",), ("sync", "--plan"), ("mint", "dec", "A title"), ("retire", "DEC-3", "--now", "--reason", "gone"),
           ("setup", "converge"))


def test_ac537_every_writer_waits_for_the_landing(world):
    remote, developer = bump_remote(world)
    clone = fresh_clone(world, remote, "fresh")
    assert world.tessr(clone, "system", "fetch").code == 0
    shared = refs_under(world, remote)
    tracked = world.git(clone, "ls-files", "-s")
    status = world.git(clone, "status", "--porcelain")
    for argv in WRITERS:
        refused_as_bump(world.tessr(clone, *argv, "--json"), what=" ".join(argv))
        assert refs_under(world, remote) == shared, f"{' '.join(argv)} moved a ref of the remote"
        assert (world.git(clone, "ls-files", "-s"), world.git(clone, "status", "--porcelain")) == (tracked, status), \
            f"{' '.join(argv)} changed a tracked file"
    world.git(developer, "switch", "-q", "main")
    world.git(developer, "commit", "-q", "--allow-empty", "-m", "pushed after the clone's fetch")
    world.git(developer, "push", "-q", "origin", "main")
    refused_as_bump(world.tessr(clone, "sync", "--json"), what="sync after a push")
    assert world.git(clone, "rev-parse", "origin/main") == world.git(remote, "rev-parse", "main"), \
        "sync fetches before it refuses"


COORDINATE_CHANGES = {
    "allocator.remote": None,
    "a scope added": '\n[scopes.other]\nurl = "https://example.invalid/other.git"\n',
    "project.scope": "scope",
}


def test_ac537_the_coordinates_tables_ride_no_bump(world):
    remote, _ = bump_remote(world)
    clone = fresh_clone(world, remote, "fresh")
    assert world.tessr(clone, "system", "fetch").code == 0
    world.git(clone, "remote", "add", "upstream", remote.as_uri())
    world.git(clone, "fetch", "-q", "upstream")
    world.git(clone, "remote", "set-head", "upstream", "--auto")
    registries = clone / REGISTRIES
    bumped = registries.read_text("utf-8")
    for name, change in COORDINATE_CHANGES.items():
        if change is None:
            assert bumped.count('remote = "origin"') == 1, bumped
            write_lf(registries, bumped.replace('remote = "origin"', 'remote = "upstream"'))
        elif change == "scope":
            write_lf(registries, bumped.replace("[project]\n", '[project]\nscope = "mine"\n', 1))
        else:
            write_lf(registries, bumped)
            appended(clone, change)
        world.git(clone, "add", REGISTRIES)
        refused = world.tessr(clone, "check", "--tree", "staged")
        assert (refused.code, located(refused)) == (1, [("E-CHECK-BUMP", REGISTRIES)]), \
            f"{name}: exit {refused.code}\n{refused.out}\n{refused.err}"
        write_lf(registries, bumped)
        world.git(clone, "add", REGISTRIES)
