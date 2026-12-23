"""AC-4 desired state, AC-11 regression, AC-12 provisional, AC-13 mint output, and mint refusals, AC-302 among them."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

from support.drafts import DRAFTS_REGISTRIES, FILES
from support.several import KEEP, REACHING, SEVERAL, git_commands
from support.world import EXAMPLE_REGISTRIES, SRC, local_repo_with, write_lf

REF = "refs/tessera/alloc/dec"


def heads(world, repo):
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/remotes")


def test_ac4_worktree_or_feature_branch_registry_unknown_to_mint(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    world.write_config(clone, EXAMPLE_REGISTRIES + '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n'
                       '\n[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n')
    assert world.tessr(clone, "setup", "validate", "--worktree").code == 0
    refused = world.tessr(clone, "mint", "notes", "A note", "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-MINT-REGISTRY", refused.out
    world.git(clone, "checkout", "-q", "-b", "feature")
    world.commit_all(clone, "declare notes on a feature branch")
    world.git(clone, "push", "-q", "origin", "feature")
    still = world.tessr(clone, "mint", "notes", "A note", "--json")
    assert still.code == 1 and still.error()["code"] == "E-MINT-REGISTRY", still.out
    world.git(clone, "checkout", "-q", "main")
    world.git(clone, "merge", "-q", "feature")
    world.git(clone, "push", "-q", "origin", "main")
    landed = world.tessr(clone, "mint", "notes", "A note", "--json")
    assert landed.code == 0 and landed.json()["id"] == "NOTE-1", landed.out


def test_ac13_mint_output_and_no_commit(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    before = heads(world, clone)
    remote_before = world.git(remote, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads")
    title = "Use TOML — strictly"
    result = world.tessr(clone, "mint", "dec", title, "--json")
    assert result.code == 0, result.err
    entry = result.json()
    assert {k: entry[k] for k in ("id", "number", "address", "path", "provisional")} == {
        "id": "DEC-1", "number": 1, "address": "DEC-1", "path": "docs/dec/DEC-1.md", "provisional": False}
    assert (clone / "docs/dec/DEC-1.md").read_bytes() == f"# DEC-1 — {title}\n".encode("utf-8")
    assert heads(world, clone) == before, "mint must not move any branch"
    assert world.git(remote, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads") == remote_before
    assert world.ledger_file(remote, REF, "op") == f"mint 1 {title}\n"
    blob = world.git(clone, "hash-object", "docs/dec/DEC-1.md")
    assert world.ledger_file(remote, REF, "entries") == f"1\tactive\tDEC-1.md\t{blob}\n", "a mint records its file"
    assert world.ledger_file(remote, REF, "counter") == "1\n"
    minter = world.ledger_file(remote, REF, "minter")
    clone_id = (clone / ".git/tessera/clone-id").read_text("utf-8").splitlines()[0]
    assert minter.startswith(clone_id + " ") and len(minter.split()[1]) == 16
    second = world.tessr(clone, "mint", "dec", "Second", "--json").json()
    assert second["id"] == "DEC-2"
    human = world.tessr(clone, "mint", "dec", "Third")
    assert human.out == "DEC-3\tdocs/dec/DEC-3.md\n"
    world.git(clone, "fsck", "--strict", "--no-dangling")
    world.git(remote, "fsck", "--strict", "--no-dangling")


@pytest.mark.parametrize("title", ["", " lead", "trail ", "two\nlines", "x" * 201])
def test_mint_title_refused(world, title):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    result = world.tessr(clone, "mint", "dec", title, "--json")
    assert result.code == 1 and result.error()["code"] == "E-MINT-TITLE", result.out


def test_mint_exists_is_refused_before_any_number_is_granted(world):
    """AC-13: a file at the path of the number the mint expects refuses it before the grant, its `next:` offering
    adopt; the Ledger is unchanged."""
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    counter = world.ledger_file(remote, REF, "counter")
    write_lf(clone / "docs/dec/DEC-1.md", "squatter\n")
    result = world.tessr(clone, "mint", "dec", "Taken", "--json")
    assert result.code == 1 and result.error()["code"] == "E-MINT-EXISTS", result.out
    assert result.error()["next"] == ("if it is a document of yours: tessr adopt docs/dec/DEC-1.md --plan; "
                                      "if it is not: move it away, then mint again"), result.out
    assert (clone / "docs/dec/DEC-1.md").read_text("utf-8") == "squatter\n"
    assert world.ledger_file(remote, REF, "counter") == counter, "nothing is granted"
    (clone / "docs/dec/DEC-1.md").unlink()
    assert world.tessr(clone, "mint", "dec", "Next", "--json").json()["id"] == "DEC-1"


def test_ac11_force_push_to_ancestor_refused(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    world.tessr(clone, "mint", "dec", "One")
    world.tessr(clone, "mint", "dec", "Two")
    seen = world.remote_refs(remote)[REF]
    ancestor = world.git(remote, "rev-parse", f"{seen}~1")
    world.git(remote, "update-ref", REF, ancestor)
    result = world.tessr(clone, "mint", "dec", "Three", "--json")
    assert result.code == 1, result.out
    error = result.error()
    assert error["code"] == "E-ALLOC-REGRESSION" and seen in error["expected"], error
    assert f"git push origin {seen}:{REF}" in error["next"], error["next"]
    assert world.remote_refs(remote)[REF] == ancestor, "a refused mint must not push"
    world.git(clone, "push", "-q", "origin", f"{seen}:{REF}")
    assert world.tessr(clone, "mint", "dec", "Three", "--json").json()["id"] == "DEC-3"


def test_ac11_deleted_ref_refused(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    world.tessr(clone, "mint", "dec", "One")
    seen = world.remote_refs(remote)[REF]
    world.git(remote, "update-ref", "-d", REF)
    result = world.tessr(clone, "mint", "dec", "Two", "--json")
    assert result.code == 1, result.out
    assert result.error()["code"] == "E-ALLOC-REGRESSION"
    assert seen in result.error()["expected"]
    assert result.error()["next"] == ("if origin is a fork or a copy: tessr explain E-ALLOC-ABSENT; if its ledger was "
                                      "deleted, the owner of these numbers puts it back at a terminal: tessr setup "
                                      "converge"), result.error()
    assert "git push" not in result.out + result.err, "another clone may have seen a later head: no line prints a push"
    assert REF not in world.remote_refs(remote), "a refused mint must not recreate the ref"
    converge = world.tessr(clone, "setup", "converge", "--json")
    assert converge.code == 1 and converge.error()["code"] == "E-ALLOC-REGRESSION"


def test_ac11_unrelated_history_refused(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    world.tessr(clone, "mint", "dec", "One")
    other = world.clone(remote, "other")
    seen = world.remote_refs(remote)[REF]
    world.git(other, "fetch", "-q", "origin", f"{REF}:refs/x")
    tree = world.git(other, "rev-parse", "refs/x^{tree}")
    foreign = world.git(other, "commit-tree", tree, "-m", "rewritten")
    world.git(other, "push", "-q", "--force", "origin", f"{foreign}:{REF}")
    result = world.tessr(clone, "mint", "dec", "Two", "--json")
    assert result.code == 1 and result.error()["code"] == "E-ALLOC-REGRESSION"
    assert (result.error()["found"], result.error()["next"]) == (
        f"{foreign}, which carries another history", JOIN_NEXT), result.error()
    assert result.error()["expected"] == f"{seen} or a descendant", result.error()
    assert world.remote_refs(remote)[REF] == foreign, "a refused mint must not push"


JOIN_NEXT = "tessr ledger reset dec --plan"
"""AC-11: the `next` of a Ledger whose head carries commits the last-seen head lacks, never a push."""
SLUGGED = EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"\n')


def test_ac11_another_clone_minted_on_the_rewound_ledger_names_the_reset_plan_never_a_push(world):
    """A push of the head the clone saw would delete DEC-2 as the other clone granted it, and the next mint would
    grant DEC-2 again: the refusal names the reset plan, which lists DEC-2 as granted by both histories."""
    remote = world.seeded_remote(SLUGGED)
    clone = world.clone(remote, "clone")
    world.tessr(clone, "mint", "dec", "One")
    rewound = world.remote_refs(remote)[REF]
    world.tessr(clone, "mint", "dec", "Two")
    world.git(remote, "update-ref", REF, rewound)
    other = world.clone(remote, "other")
    assert world.tessr(other, "mint", "dec", "Other", "--json").json()["id"] == "DEC-2"
    head = world.remote_refs(remote)[REF]
    for argv in (("mint", "dec", "Three"), ("setup", "converge",)):
        result = world.tessr(clone, *argv, "--json")
        assert (result.code, result.error()["code"]) == (1, "E-ALLOC-REGRESSION"), result.out
        assert result.error()["next"] == JOIN_NEXT and "--force" not in result.error()["next"], result.error()
        assert result.error()["found"] == f"{head}, which carries another history", result.error()
    human = world.tessr(clone, "mint", "dec", "Three")
    assert f"\n  next: {JOIN_NEXT}\n" in human.err and "git push" not in human.err, human.err
    assert world.remote_refs(remote)[REF] == head, "a refused mint must not push"
    plan = world.tessr(clone, "ledger", "reset", "dec", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    assert [(item["id"], item["reason"]) for item in plan.json()["released"]] == [
        ("DEC-2", "granted twice before this reset")], plan.json()["released"]


DRAFT = re.compile(r"DEC-draft-([0-9a-f]{6})-1")
GRANTING = ("refs/tessera/alloc/", "refs/tessera/reset/", "refs/tessera/floor/")
"""The refs whose move would be a grant: every Ledger, reset and floor ref."""
VIEW = re.compile(r"refs/tessera/fetched(?:-reset|-floor)?/origin/(.+)")


def tessera_refs(world, repo) -> dict[str, str]:
    out = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")
    return dict(line.split(" ", 1) for line in out.splitlines() if line)


def granting(refs: dict[str, str]) -> dict[str, str]:
    return {name: sha for name, sha in refs.items() if name.startswith(GRANTING)}


def marks(repo) -> bytes | None:
    path = repo / ".git/tessera/high-water.json"
    return path.read_bytes() if path.exists() else None


def provisional_in_each_mode(world, repo, remote=None) -> None:
    """In `repo`, `mint --provisional` grants `DEC-draft-<clone6>-1` at `<storage>/<id>.md` though the template pads
    the number, and grants nothing; it reads nothing from the remote (AC-534): every ref under `refs/tessera/` of the
    clone, the fetched refs and the High-water marks among them, and of `remote` when given, is byte-unchanged,
    whether the remote answers or not."""
    before = (tessera_refs(world, repo), marks(repo), remote and world.remote_refs(remote))
    result = world.tessr(repo, "mint", "dec", "A draft", "--provisional", "--json")
    assert result.code == 0, result.out
    entry = result.json()
    assert DRAFT.fullmatch(entry["id"]) and entry["provisional"] is True and entry["number"] is None, entry
    assert entry["path"] == f"docs/dec/{entry['id']}.md", entry
    assert (repo / entry["path"]).read_text("utf-8") == f"# {entry['id']} — A draft\n"
    after = (tessera_refs(world, repo), marks(repo), remote and world.remote_refs(remote))
    assert after == before, f"a provisional mint moved a ref or a mark:\nbefore {before}\nafter  {after}"


def test_ac12_provisional_in_every_mode(world):
    remote = world.seeded_remote(padded_storage("{n:03}-{title}.md"))
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    offline = remote.with_name("remote-away.git")
    remote.rename(offline)
    refused = world.tessr(clone, "mint", "dec", "Offline", "--json")
    assert refused.code == 2 and refused.error()["code"] == "E-ALLOC-REMOTE", refused.out
    provisional_in_each_mode(world, clone)
    offline.rename(remote)

    reachable = world.clone(remote, "reachable")
    assert world.tessr(reachable, "setup", "converge").code == 0
    elsewhere = world.clone(remote, "elsewhere")
    assert world.tessr(elsewhere, "mint", "dec", "Granted elsewhere", "--json").json()["id"] == "DEC-1"
    provisional_in_each_mode(world, reachable, remote)
    final = world.tessr(reachable, "mint", "dec", "Final", "--json")
    assert final.code == 0 and (final.json()["id"], final.json()["path"]) == ("DEC-2", "docs/dec/002-final.md"), \
        final.out

    local = local_repo_with(world, {}, registries=padded_storage("{n:03}-{title}.md"), name="local")
    provisional_in_each_mode(world, local)
    final = world.tessr(local, "mint", "dec", "Final", "--json")
    assert final.code == 0 and (final.json()["id"], final.json()["path"]) == ("DEC-1", "docs/dec/001-final.md"), \
        final.out


@pytest.mark.parametrize("mode", ["unreachable", "reachable", "local"])
def test_ac12_a_draft_mint_before_any_ledger_creates_none(world, mode):
    """The default branch declares three Registries (`support.drafts`) and the remote, or the repository in Local
    mode, holds no ref under `refs/tessera/`: a draft mint in each grants a Provisional id, and every ref of the remote,
    and every `refs/tessera/` ref of the clone, is byte-unchanged; the clone's view had no remote head to move to."""
    if mode == "local":
        repo = world.repo("local")
        world.write_config(repo, DRAFTS_REGISTRIES, remote="")
        for rel, text in FILES.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(repo / rel, text)
        world.commit_all(repo, "configuration, no Ledger")
        remote = None
    else:
        remote = world.seeded_remote(DRAFTS_REGISTRIES, FILES)
        repo = world.clone(remote, "clone")
    on_remote = remote and world.remote_refs(remote, "refs/")
    assert remote is None or not world.remote_refs(remote), "the fixture's remote holds no Ledger"
    away = remote and remote.with_name("away.git")
    if mode == "unreachable":
        remote.rename(away)
    try:
        for registry, title in (("adr", "A draft"), ("tasks", "A chore"), ("notes", "Quokka")):
            minted = world.tessr(repo, "mint", registry, title, "--provisional", "--json")
            assert minted.code == 0, f"{registry}: {minted.out}"
    finally:
        if mode == "unreachable":
            away.rename(remote)
    if remote is not None:
        assert world.remote_refs(remote, "refs/") == on_remote, "a draft mint wrote a ref of the remote"
    assert tessera_refs(world, repo) == {}, "a draft mint created, published or stamped a Ledger"


def traced(world, repo: Path, trace: Path, *argv: str):
    """`tessr <argv>` in `repo`, its engine started for it, the git commands of the engine and of the client traced
    to `trace` (`GIT_TRACE2_EVENT`), every process git starts included; the engine stopped before and after."""
    world.tessr(repo, "system", "engine", "stop")
    result = world.tessr(repo, *argv, env={"GIT_TRACE2_EVENT": str(trace)})
    world.tessr(repo, "system", "engine", "stop")
    return result


DRAFT_MINTS = {"provisional": ("mint", "adr", "A draft", "--provisional", "--json"),
               "also": ("mint", "adr", "A draft", "--provisional", "--also", "Another", "--json"),
               "tasks": ("mint", "tasks", "A chore", "--provisional", "--json"),
               "drafting": ("mint", "adr", "A draft", "--json")}
"""AC-534's four draft mints; `drafting` runs in a tree whose Moves file holds the line `drafting`."""
PROVISIONAL = re.compile(r"-draft-[0-9a-f]{6}-[0-9]+")


def draft_mint_fixture(world) -> tuple[Path, Path, Path]:
    """A bare remote declaring the directory registries `adr` and `tasks` (`support.several`); clone `a`, converged,
    with one grant of its own in `adr`; and clone `b`."""
    remote = world.seeded_remote(SEVERAL, KEEP)
    a = world.clone(remote, "a")
    assert world.tessr(a, "setup", "converge").code == 0
    assert world.tessr(a, "mint", "adr", "Granted", "--json").code == 0
    b = world.clone(remote, "b")
    return remote, a, b


def drafted_mint(world, repo: Path, name: str, trace: Path):
    """AC-534's draft mint `name` in `repo`, traced (`traced`); the line `drafting` written first for `drafting`."""
    if name == "drafting":
        write_lf(repo / ".tessera/moves", "drafting\n")
    return traced(world, repo, trace, *DRAFT_MINTS[name])


def printed(result, repo: Path) -> list[tuple[str, str]]:
    """What a draft mint printed and wrote, each Provisional id read as its shape: each entry's path, and its file's
    bytes."""
    entries = [result.json(), *result.json().get("also", [])]
    return [(PROVISIONAL.sub("-draft-<id>", entry["path"]),
             PROVISIONAL.sub("-draft-<id>", (repo / entry["path"]).read_text("utf-8"))) for entry in entries]


@pytest.mark.parametrize("name", sorted(DRAFT_MINTS))
def test_ac534_a_draft_mint_runs_no_git_command_against_the_remote(world, name):
    """AC-534: each draft mint runs no git command that reaches the remote, the client's and the engine's, and every
    ref under `refs/tessera/` of the clone and of the remote, and the High-water marks, are byte-unchanged; it prints
    the Provisional ids and paths, and writes the files, the same mint prints and writes with the remote unreachable,
    and again with a mint of `b` landed after `a`'s last fetch."""
    remote, a, b = draft_mint_fixture(world)
    away = world.clone(remote, "away")
    assert world.tessr(away, "setup", "converge").code == 0
    assert world.tessr(away, "mint", "adr", "Granted", "--json").code == 0
    world.git(away, "remote", "set-url", "origin", str(remote.with_name("nowhere.git")))
    before = (tessera_refs(world, a), marks(a), world.remote_refs(remote, "refs/"))
    minted = drafted_mint(world, a, name, world.root / f"trace-{name}.json")
    assert minted.code == 0, minted.out
    reaching = [argv for argv in git_commands(world.root / f"trace-{name}.json") if argv and argv[0] in REACHING]
    assert reaching == [], f"the draft mint reached the remote: {reaching}"
    assert (tessera_refs(world, a), marks(a), world.remote_refs(remote, "refs/")) == before, \
        "a draft mint moved a ref or a mark"
    offline = drafted_mint(world, away, name, world.root / f"trace-away-{name}.json")
    assert offline.code == 0, offline.out
    assert printed(offline, away) == printed(minted, a), f"offline: {offline.out}\nreachable: {minted.out}"
    assert world.tessr(b, "mint", "adr", "Granted by b", "--json").code == 0
    trace = world.root / f"trace-again-{name}.json"
    again = drafted_mint(world, a, name, trace)
    assert again.code == 0, again.out
    assert [argv for argv in git_commands(trace) if argv and argv[0] in REACHING] == [], \
        "with b's mint landed, the draft mint reached the remote"
    assert printed(again, a) == [(path, text) for path, text in printed(minted, a)], again.out
    assert (tessera_refs(world, a), marks(a)) == before[:2], "b's mint moved a's view through a draft mint"


def test_ac534_a_ledger_regressed_on_the_remote_is_found_by_the_validation(world):
    """AC-534: `adr`'s Ledger, which `a` saw at `H`, is forced back on the remote to `H`'s parent. The draft mint exits
    0 with its Provisional id; `tessr sync` exits 1 `E-ALLOC-REGRESSION` naming `H`, its `next:` the push AC-11 gives,
    granting and renaming nothing; in a drafting tree `tessr draft stop --plan` refuses the same. After that push,
    `tessr sync` grants the draft the number after the last one `H` records."""
    remote, a, _ = draft_mint_fixture(world)
    assert world.tessr(a, "mint", "adr", "Second", "--json").code == 0
    seen = world.remote_refs(remote)["refs/tessera/alloc/adr"]
    world.git(remote, "update-ref", "refs/tessera/alloc/adr", f"{seen}~1")
    minted = world.tessr(a, "mint", "adr", "A draft", "--provisional", "--json")
    assert minted.code == 0 and "-draft-" in minted.json()["id"], minted.out
    status = world.git(a, "status", "--porcelain", "--untracked-files=all")
    push = f"git push origin {seen}:refs/tessera/alloc/adr"
    synced = world.tessr(a, "sync", "--json")
    assert (synced.code, synced.error()["code"], synced.error()["expected"].split()[0], synced.error()["next"]) == (
        1, "E-ALLOC-REGRESSION", seen, f"restore it with: {push}"), synced.out
    assert world.git(a, "status", "--porcelain", "--untracked-files=all") == status, "a refused sync wrote a file"
    world.git(a, "add", "-A")
    world.commit_all(a, "the draft")
    write_lf(a / ".tessera/moves", "drafting\n")
    planned = world.tessr(a, "draft", "stop", "--plan", "--json")
    assert (planned.code, planned.error()["code"], planned.error()["expected"].split()[0]) == (
        1, "E-ALLOC-REGRESSION", seen), planned.out
    (a / ".tessera/moves").unlink()
    world.git(a, "push", "origin", f"{seen}:refs/tessera/alloc/adr")
    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0, synced.out
    assert [mapping["id"] for mapping in synced.json()["mappings"]] == ["DEC-3"], synced.out


def test_sync_of_drafts_minted_offline_rewrites_their_exact_tokens(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "mint", "dec", "Online first", "--json").json()["id"] == "DEC-1"
    offline = remote.with_name("remote-away.git")
    remote.rename(offline)
    refused = world.tessr(clone, "mint", "dec", "Offline", "--json")
    assert refused.code == 2 and refused.error()["code"] == "E-ALLOC-REMOTE", refused.out
    clone6 = (clone / ".git/tessera/clone-id").read_text("utf-8")[:6]
    drafts = []
    for index, (registry, title) in enumerate([("dec", "Draft A"), ("wip", "Draft W"), ("dec", "Draft B")], start=1):
        result = world.tessr(clone, "mint", registry, title, "--provisional", "--json")
        assert result.code == 0, result.out
        entry = result.json()
        prefix = "DEC" if registry == "dec" else "WIP"
        assert entry["id"] == f"{prefix}-draft-{clone6}-{index}" and entry["provisional"] is True
        assert entry["number"] is None
        drafts.append(entry)
    status = world.tessr(clone, "status", "--json").json()
    pending = {reg["registry"]: reg["provisional_pending"] for reg in status["registries"]}
    assert pending["dec"] == 2 and pending["wip"] == 1, pending
    write_lf(clone / "NOTES.md", f"see {drafts[0]['id']} and {drafts[2]['id']}x and {drafts[1]['id']}.\n")
    world.git(clone, "add", "NOTES.md")
    world.git(clone, "add", drafts[0]["path"])
    world.git(clone, "commit", "-q", "-m", "drafts")
    offline.rename(remote)
    synced = world.tessr(clone, "sync", "--json")
    assert synced.code == 0, synced.out
    mappings = synced.json()["mappings"]
    assert [(m["provisional"], m["id"]) for m in mappings] == [
        (drafts[0]["id"], "DEC-2"), (drafts[2]["id"], "DEC-3"), (drafts[1]["id"], "WIP-1")], \
        f"each Registry granted whole, registries in key order: {mappings}"
    assert (clone / "docs/dec/DEC-2.md").read_text("utf-8") == "# DEC-2 — Draft A\n"
    assert (clone / "docs/wip/WIP-1.md").read_text("utf-8") == "# WIP-1 — Draft W\n"
    assert not (clone / drafts[0]["path"]).exists()
    rewritten = {m["provisional"]: m["rewritten"] for m in mappings}
    assert rewritten[drafts[0]["id"]] == ["NOTES.md"], rewritten
    assert rewritten[drafts[1]["id"]] == ["NOTES.md"], rewritten
    assert rewritten[drafts[2]["id"]] == [], "a token followed by a word character is not a citation"
    assert (clone / "NOTES.md").read_text("utf-8") == f"see DEC-2 and {drafts[2]['id']}x and WIP-1.\n"
    assert world.tessr(clone, "sync", "--json").json()["mappings"] == []
    assert world.tessr(clone, "status", "--json").json()["registries"][1]["provisional_pending"] == 0


def test_sync_when_the_ledger_is_created_after_a_provisional_mint(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    offline = remote.with_name("away.git")
    remote.rename(offline)
    draft = world.tessr(clone, "mint", "dec", "Before any ledger", "--provisional", "--json").json()
    offline.rename(remote)
    assert world.remote_refs(remote) == {}, "no ledger may exist before the sync creates it"
    result = world.tessr(clone, "sync", "--json")
    assert result.code == 0, result.out
    mappings = result.json()["mappings"]
    assert [(m["provisional"], m["id"], m["path"]) for m in mappings] == [
        (draft["id"], "DEC-1", "docs/dec/DEC-1.md")], mappings
    assert world.ledger_file(remote, REF, "counter") == "1\n"
    assert (clone / "docs/dec/DEC-1.md").read_text("utf-8") == "# DEC-1 — Before any ledger\n"


def test_a_draft_another_clone_minted_is_never_a_candidate(world):
    """ADR-2.2: a draft file the default branch holds, whichever clone minted it, is never a candidate: convergence
    neither adopts nor refuses it, and `adopt` of its storage adopts nothing; the sync of any clone whose working tree
    states it grants its number."""
    remote = world.seeded_remote(extra={"docs/dec/DEC-draft-000000-1.md": "# DEC-draft-000000-1 — Elsewhere\n"})
    clone = world.clone(remote, "clone")
    result = world.tessr(clone, "setup", "converge", "--json")
    assert result.code == 0, result.out
    assert world.ledger_file(remote, REF, "entries") is None, "a draft is never adopted by convergence"
    plan = world.tessr(clone, "adopt", "docs/dec", "--plan", "--json").json()
    assert [row["path"] for reg in plan["registries"] for row in reg["adopted"]] == [], plan
    synced = world.tessr(clone, "sync", "--json")
    assert synced.code == 0, synced.out
    assert [(m["provisional"], m["id"], m["path"]) for m in synced.json()["mappings"]] == [
        ("DEC-draft-000000-1", "DEC-1", "docs/dec/DEC-1.md")], synced.out


def padded_storage(template: str) -> str:
    """The example configuration, `dec` named by `template`."""
    return EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', f'path = "docs/dec"\nfile_name = "{template}"\n')


def test_ac43_mint_renders_the_declared_template(world):
    remote = world.seeded_remote(padded_storage("{n:04}-{title}.md"),
                                 extra={"docs/dec/0003-use-mysql.md": "# DEC-3 — Use MySQL\n"})
    clone = world.clone(remote, "clone")
    result = world.tessr(clone, "mint", "dec", "Use Postgres", "--json")
    assert result.code == 0, result.out
    entry = result.json()
    assert (entry["id"], entry["path"]) == ("DEC-4", "docs/dec/0004-use-postgres.md"), entry
    assert (clone / "docs/dec/0004-use-postgres.md").read_bytes() == "# DEC-4 — Use Postgres\n".encode("utf-8")
    assert world.git(clone, "status", "--porcelain") == "?? docs/dec/0004-use-postgres.md"


def test_mint_creates_parent_directories_inside_the_storage_path(world):
    remote = world.seeded_remote(padded_storage("{n}-{title}/README.md"))
    clone = world.clone(remote, "clone")
    entry = world.tessr(clone, "mint", "dec", "Auth flow", "--json").json()
    assert entry["path"] == "docs/dec/1-auth-flow/README.md", entry
    assert (clone / entry["path"]).read_text("utf-8") == "# DEC-1 — Auth flow\n"


def test_mint_title_rendering_too_long_takes_no_number(world):
    """The title field is cut to 60 characters (ADR-4.2), so the template's own literal, 200 characters, pushes the
    file name past 255 bytes: 1 + 1 + 200 + 1 + 60 + 3 = 266."""
    literal = "p" * 200
    remote = world.seeded_remote(padded_storage("{n}-" + literal + "-{title}.md"))
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    result = world.tessr(clone, "mint", "dec", "ß" * 200, "--json")
    assert result.code == 1, result.out
    error = result.error()
    assert error["code"] == "E-MINT-TITLE" and "266 bytes" in error["found"], error
    assert world.ledger_file(remote, REF, "counter") == "0\n", "a refused title must not consume a number"
    assert world.tessr(clone, "mint", "dec", "ß" * 20, "--json").json()["path"] == \
        "docs/dec/1-" + literal + "-" + "ss" * 20 + ".md"


def test_provisional_keeps_draft_name_and_sync_renders_the_template(world):
    remote = world.seeded_remote(padded_storage("{n:03}-{title}.md"))
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    offline = remote.with_name("away.git")
    remote.rename(offline)
    draft = world.tessr(clone, "mint", "dec", "Offline idea", "--provisional", "--json").json()
    clone6 = (clone / ".git/tessera/clone-id").read_text("utf-8")[:6]
    assert draft["path"] == f"docs/dec/DEC-draft-{clone6}-1.md", draft
    offline.rename(remote)
    mappings = world.tessr(clone, "sync", "--json").json()["mappings"]
    assert [(m["id"], m["path"]) for m in mappings] == [("DEC-1", "docs/dec/001-offline-idea.md")], mappings
    assert (clone / "docs/dec/001-offline-idea.md").read_text("utf-8") == "# DEC-1 — Offline idea\n"
    assert not (clone / draft["path"]).exists()


QUEUE_TEMPLATE = "{PREFIX}-{n}-{title}.md"


def queued(world, name: str = "clone") -> tuple[Path, Path]:
    """A clone of a remote whose `dec` is named `{PREFIX}-{n}-{title}.md`, its counter at 2: the clone granted the
    first number and another clone the second, so the clone's next mint fetches before it pushes (ADR-2.2, *When a
    mint pushes first*)."""
    remote = world.seeded_remote(padded_storage(QUEUE_TEMPLATE))
    clone = world.clone(remote, name)
    other = world.clone(remote, f"{name}-other")
    for title, minter in (("One", clone), ("Two", other)):
        assert world.tessr(minter, "mint", "dec", title).code == 0
    return remote, clone


def test_ac13_a_file_at_the_path_the_mint_expects_refuses_it_before_the_grant(world):
    remote, clone = queued(world)
    write_lf(clone / "docs/dec/DEC-3-queue.md", "# Queue, drafted by hand\n")
    head = world.remote_refs(remote)[REF]
    refused = world.tessr(clone, "mint", "dec", "Queue", "--json")
    error = refused.error()
    assert (refused.code, error["code"], error["location"]) == (1, "E-MINT-EXISTS", "docs/dec/DEC-3-queue.md"), \
        refused.out
    assert error["next"] == ("if it is a document of yours: tessr adopt docs/dec/DEC-3-queue.md --plan; if it is not: move it "
                             "away, then mint again"), error
    assert "gap" not in refused.out
    assert world.remote_refs(remote)[REF] == head, "a refused mint granted its number"
    adopted = world.tessr(clone, "adopt", "docs/dec/DEC-3-queue.md", "--json")
    assert adopted.code == 0, adopted.out
    assert world.tessr(clone, "resolve", "DEC-3", "--json").json()["path"] == "docs/dec/DEC-3-queue.md"


RACE_HOOK = """#!/bin/sh
# Clone A's pre-push hook: before A's first push of the Ledger of dec, clone B mints, once.
grep -q ' refs/tessera/alloc/dec ' || exit 0
[ -e "{guard}" ] && exit 0
: > "{guard}"
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX GIT_COMMON_DIR
cd "{b}" && PYTHONPATH="{src}" "{python}" -m tessr mint dec Taken > "{log}" 2>&1
exit 0
"""


def test_ac13_a_file_at_the_number_the_mint_wins_is_that_entrys_document(world):
    """Clone A, its view at 2, expects `DEC-3`; between A's fetch and its push, clone B takes `DEC-3` (A's
    pre-push hook runs B's mint once), so A's mint wins `DEC-4`, where a file already sits: the number is
    granted and the file is its document."""
    remote, a = queued(world, "a")
    b = world.clone(remote, "b")
    write_lf(a / "docs/dec/DEC-4-queue.md", "# Queue, drafted by hand\n")
    assert world.tessr(b, "status").code == 0, "b's engine is this world's, stopped at teardown"
    hook = a / ".git/hooks/pre-push"
    write_lf(hook, RACE_HOOK.format(guard=world.root / "raced", b=b, src=SRC, python=sys.executable,
                                    log=world.root / "raced.log"))
    hook.chmod(0o755)
    raced = world.tessr(a, "mint", "dec", "Queue", "--json")
    assert (world.root / "raced").exists(), "the race did not run: A never pushed the Ledger"
    assert world.ledger_file(remote, REF, "op") == "mint 4 Queue\n", "B took DEC-3, A won DEC-4"
    error = raced.error()
    assert (raced.code, error["code"], error["location"]) == (1, "E-MINT-EXISTS", "docs/dec/DEC-4-queue.md"), raced.out
    assert world.ledger_file(remote, REF, "counter") == "4\n", "the number the mint won is granted"
    assert "DEC-4" in error["message"] and "document" in error["message"], error
    assert error["next"] == "keep it as DEC-4, or move it away and retire DEC-4", error
    assert "gap" not in raced.out
    resolved = world.tessr(a, "resolve", "DEC-4", "--json")
    assert (resolved.code, resolved.json()["path"]) == (0, "docs/dec/DEC-4-queue.md"), resolved.out


def test_ac273_local_mode_never_sets_a_ledger_back_over_another_history(world):
    """AC-273 in Local mode: a ref rewound to an ancestor gets `git update-ref` with its value, a deleted ref
    `git update-ref` alone, both refused by git if the ref moved; a ref holding another history gets the reset plan."""
    repo = local_repo_with(world, {}, registries=EXAMPLE_REGISTRIES, name="local")
    world.tessr(repo, "mint", "dec", "One")
    world.tessr(repo, "mint", "dec", "Two")
    seen = world.git(repo, "rev-parse", REF)
    ancestor = world.git(repo, "rev-parse", f"{seen}~1")
    foreign = world.git(repo, "commit-tree", world.git(repo, "rev-parse", f"{seen}^{{tree}}"), "-m", "other")
    cases = [(["update-ref", REF, ancestor], f"restore it with: git update-ref {REF} {seen} {ancestor}"),
             (["update-ref", "-d", REF], "the owner of these numbers puts it back at a terminal: tessr setup converge"),
             (["update-ref", REF, foreign], "tessr ledger reset dec --plan")]
    for move, expected in cases:
        world.git(repo, *move)
        result = world.tessr(repo, "mint", "dec", "Three", "--json")
        assert (result.code, result.error()["code"], result.error()["next"]) == (1, "E-ALLOC-REGRESSION", expected), \
            (move, result.out)
        world.git(repo, "update-ref", REF, seen)
    assert world.tessr(repo, "mint", "dec", "Three", "--json").json()["id"] == "DEC-3"


# -- AC-302: a prefix, or a key in another case, given as a registry ----------------------------------------------------

PREFIXED_REGISTRIES = """\
schema = 15

[project]
name = "prefixed"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.design-notes]
prefix = "DN"
title = "Design notes"
counter_start = 1

[registries.design-notes.storage]
kind = "directory"
path = "docs/design-notes"

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "TERM"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
CLASHING_REGISTRY = """
[registries.dn]
prefix = "DD"
title = "Decision drafts"
counter_start = 1

[registries.dn.storage]
kind = "directory"
path = "docs/dn"
"""
"""A registry keyed `dn` beside `design-notes`, whose prefix `DN` is that key under case folding."""
TODAYS_NEXT = "declare the registry on the default branch, or use a declared key"


def prefixed_repo(world, registries: str = PREFIXED_REGISTRIES) -> Path:
    return local_repo_with(world, {"docs/lexicon.md": "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"},
                           registries=registries)


@pytest.mark.parametrize("argv, expected", [
    (("ADR", "Use PostgreSQL"), 'ADR is the prefix of registry adr: tessr mint adr "Use PostgreSQL"'),
    (("Adr", "Use PostgreSQL", "--provisional"),
     'Adr is registry adr written in another case: tessr mint adr "Use PostgreSQL" --provisional'),
    (("DN", "Cache keys"), 'DN is the prefix of registry design-notes: tessr mint design-notes "Cache keys"'),
    (("TERM", "Cache", "--alias", "Caches", "--plan"),
     'TERM is the prefix of registry lexicon: tessr mint lexicon "Cache" --alias Caches --plan'),
    (("XYZ", "Use PostgreSQL"), TODAYS_NEXT),
], ids=["prefix", "case", "prefix-of-a-two-word-key", "global-prefix", "unknown"])
def test_ac302_a_prefix_or_a_case_given_as_a_registry_is_refused_with_the_whole_command(world, argv, expected):
    repo = prefixed_repo(world)
    before = tessera_refs(world, repo)
    result = world.tessr(repo, "mint", *argv, "--json")
    error = result.error()
    assert (result.code, error["code"], error["next"]) == (1, "E-MINT-REGISTRY", expected), result.out
    assert tessera_refs(world, repo) == before, "a refused mint moved a ledger"
    assert not (repo / "docs/adr").exists() or not any((repo / "docs/adr").iterdir()), "a refused mint wrote a file"
    text = world.tessr(repo, "mint", *argv)
    assert (text.code, text.out) == (1, ""), text.err
    assert f"  next: {expected}\n" in text.err, text.err


def test_an_unknown_key_lists_the_global_registrys_key_and_only_alias_and_in_are_the_global_registrys_alone(world):
    """`mint` takes the global registry's key, so an unknown key's `expected` lists it after the declared
    registries'. `--alias` and `--in` on another registry are refused `E-CLI-USAGE` naming those two
    options alone: `--plan` is every registry's."""
    repo = prefixed_repo(world)
    unknown = world.tessr(repo, "mint", "XYZ", "Use PostgreSQL", "--json").error()
    assert (unknown["code"], unknown["expected"]) == ("E-MINT-REGISTRY", "one of adr, design-notes, lexicon"), unknown
    for option in (("--alias", "Caches"), ("--in", "docs/lexicon.md")):
        refused = world.tessr(repo, "mint", "adr", "Cache", *option, "--json")
        error = refused.error()
        assert (refused.code, error["code"], error["message"], error["next"]) == (
            1, "E-CLI-USAGE", "--alias and --in apply to the global registry alone",
            "mint into lexicon, or drop the option"), refused.out
    planned = world.tessr(repo, "mint", "adr", "Cache", "--plan", "--json")
    assert planned.code == 0 and planned.json()["plan"] is True, planned.out


def test_ac302_two_registries_matching_under_case_folding_keep_todays_next(world):
    repo = prefixed_repo(world, PREFIXED_REGISTRIES.replace("[global]", CLASHING_REGISTRY + "\n[global]", 1))
    result = world.tessr(repo, "mint", "Dn", "x", "--json")
    error = result.error()
    assert (result.code, error["code"], error["next"]) == (1, "E-MINT-REGISTRY", TODAYS_NEXT), result.out
