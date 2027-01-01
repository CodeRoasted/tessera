"""AC-426, AC-427, AC-428 (ADR-33.2.3, ADR-33.2.4, RUL-171): a declared foreign scope is fetched into a store of its
own when the Ledgers are, the clone's shallow file untouched; each foreign Citation is verified, refused or unverified
at its scope's fetched coordinate, which the stamp names; a scope that cannot be fetched leaves its Citations
unverified, with one notice, and never an error.

Tokens are spelled with `@` for the fixture's prefix, which this repository declares (`support.scopes.spelled`)."""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path

import pytest

from support.appending import APPEND
from support.interjecting import Interjecting
from support.remotes import Daemon, Refusing, Silent, Throttle, bridged
from support.scopes import CITING, ENGINE, landed, scopes_fixture, spelled
from support.view import ok
from support.world import SRC, path_first, pause, remove_tree, resume, run_bounded, write_lf, write_sitecustomize

STORE = "tessera/scopes/pub.git"


def git_dir(world, clone: Path) -> Path:
    return Path(world.git(clone, "rev-parse", "--absolute-git-dir"))


def store_of(world, clone: Path) -> Path:
    return git_dir(world, clone) / STORE


def refs(world, repo: Path, prefix: str) -> dict[str, str]:
    out = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", prefix)
    return dict(line.split(" ", 1) for line in out.splitlines() if line)


def holds(world, repo: Path, oid: str) -> bool:
    return run_bounded(["git", "cat-file", "-e", oid], cwd=repo, env=world.env, capture_output=True).returncode == 0


def by_code(found) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for error in found.json()["errors"]:
        out.setdefault(error["code"], []).append(error)
    return out


def tip_of(world, remote: Path) -> str:
    return world.git(remote, "rev-parse", "HEAD")


def test_ac426_system_fetch_and_sync_fetch_a_store_of_its_own_at_depth_one_with_the_ledgers_whole(world):
    scopes = scopes_fixture(world)
    shallow = git_dir(world, scopes.priv) / "shallow"
    before = shallow.read_bytes() if shallow.exists() else None
    for verb in (("system", "fetch"), ("sync",)):
        ok(world.tessr(scopes.priv, *verb), " ".join(verb))
        store = store_of(world, scopes.priv)
        assert world.git(store, "rev-parse", "--is-bare-repository") == "true"
        assert world.git(store, "rev-parse", "refs/tessera/tip") == tip_of(world, scopes.pub_remote)
        assert world.git(store, "rev-list", "--count", "refs/tessera/tip") == "1", "the store is shallow at depth 1"
        assert refs(world, store, "refs/tessera/alloc/") == refs(world, scopes.pub_remote, "refs/tessera/alloc/")
        assert not holds(world, scopes.priv, tip_of(world, scopes.pub_remote)), "no foreign object is in the clone"
        assert (shallow.read_bytes() if shallow.exists() else None) == before
        landed(world, scopes.pub, {"docs/more.md": f"# More {verb[0]}\n"}, "pub moves")


def test_ac426_check_fetches_once_lazily_and_the_hook_and_fetched_fetch_nothing(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    landed(world, scopes.pub, {"docs/adr/@-1.md": ENGINE + "\n## 3. Third\n\nNew.\n"}, "pub adds a section")
    write_lf(scopes.priv / "docs/more.md", spelled("# More\n\nSee pub::@-1.3.\n"))
    world.git(scopes.priv, "add", "docs/more.md")
    for argv in (("check", "--fetched", "--json"), ("check", "--tree", "staged", "--json")):
        found = world.tessr(scopes.priv, *argv)
        sections = [error for error in found.json()["errors"] if error["location"].startswith("docs/more.md")]
        assert [error["code"] for error in sections] == ["E-CITE-SECTION"], (argv, found.out)
        assert "tessr system fetch" in sections[0]["next"], sections[0]
        assert world.git(store_of(world, scopes.priv), "rev-parse", "refs/tessera/tip") != tip_of(world, scopes.pub_remote)
    found = world.tessr(scopes.priv, "check", "--json")
    assert not [error for error in found.json()["errors"] if error["location"].startswith("docs/more.md")], found.out
    assert world.git(store_of(world, scopes.priv), "rev-parse", "refs/tessera/tip") == tip_of(world, scopes.pub_remote)


def test_ac426_the_fetch_a_refusal_names_brings_the_address_on_a_drafting_branch(world):
    """The `next:` of a foreign Address the fetched tip does not hold names the command that fetches the scope, and on
    a drafting branch whose tree holds that very finding, running it brings the Address: `tessr sync` would refuse
    there before any fetch (`E-DRAFT-FINDINGS`)."""
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    old_tip = world.git(store_of(world, scopes.priv), "rev-parse", "refs/tessera/tip")
    ok(world.tessr(scopes.pub, "mint", "adr", "Third"), "mint in pub")
    landed(world, scopes.pub, {"docs/adr/@-3.md": "# @-3 — Third\n"}, "pub: a third decision")
    world.git(scopes.priv, "switch", "-q", "-c", "work")
    ok(world.tessr(scopes.priv, "draft", "start"), "draft start")
    write_lf(scopes.priv / "docs/more.md", spelled("# More\n\nSee pub::@-3.\n"))
    world.git(scopes.priv, "add", "docs/more.md")
    found = world.tessr(scopes.priv, "check", "--fetched", "--json")
    (refused,) = [error for error in found.json()["errors"] if error["location"].startswith("docs/more.md")]
    expected = (f"if {spelled('pub::@-3')} was written in pub after this clone's fetch at {old_tip[:12]}: tessr system "
                "fetch; if it was not: correct it to an address pub allocated")
    assert (refused["code"], refused["next"]) == ("E-CITE-UNKNOWN", expected), refused
    ok(world.tessr(scopes.priv, "system", "fetch"), "the fetch the refusal names")
    again = world.tessr(scopes.priv, "check", "--fetched", "--json")
    assert not [error for error in again.json()["errors"] if error["location"].startswith("docs/more.md")], again.out


def test_ac426_a_deleted_store_fetched_again_gives_the_same_verdicts(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    first = world.tessr(scopes.priv, "check", "--fetched", "--json").json()
    remove_tree(store_of(world, scopes.priv))  # git writes its packs read-only, which Windows will not delete
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch again")
    second = world.tessr(scopes.priv, "check", "--fetched", "--json").json()
    assert (first["errors"], first["scopes"]) == (second["errors"], second["scopes"])


def test_ac69_a_foreign_number_its_scopes_counter_skipped_is_said_skipped(world):
    """ADR-26.2.24.7, amended: a foreign Citation reads a skipped number as an own one does. `pub` adopts `@-5`, its
    counter moving past `@-3` and `@-4`; `priv`'s Citation of `pub::@-4` is refused with the skip and an id the
    Ledger holds, its Citation of `pub::@-9`, above the counter, with the range up to it."""
    scopes = scopes_fixture(world)
    write_lf(scopes.pub / spelled("docs/adr/@-5.md"), spelled("# @-5 — Five\n"))
    ok(world.tessr(scopes.pub, "adopt", spelled("docs/adr/@-5.md")), "adopt in pub")
    landed(world, scopes.pub, {}, "pub: a numbered file")
    landed(world, scopes.priv, {CITING: "# Notes\n\nSee pub::@-1, pub::@-4 and pub::@-9.\n"}, "priv: notes")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    found = world.tessr(scopes.priv, "check", "--json")
    refused = sorted((error["found"], error["message"].rsplit(", in scope pub at ", 1)[0], error["expected"])
                     for error in found.json()["errors"]
                     if error["code"] == "E-CITE-UNKNOWN")
    assert refused == [
        (spelled("pub::@-4"), spelled("pub::@-4: @-4 was never allocated in pub's registry adr, whose counter skipped "
                                      "it"), "an id the adr ledger holds"),
        (spelled("pub::@-9"), spelled("pub::@-9: @-9 was never allocated in pub's registry adr"),
         spelled("an id up to @-5"))], \
        f"the foreign refusals of check, exit {found.code}:\n{found.out}"


def test_ac427_each_foreign_citation_is_verified_or_refused_at_the_fetched_tip_which_the_stamp_names(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    found = world.tessr(scopes.priv, "check", "--json")
    errors = found.json()["errors"]
    assert [(error["code"], error["location"], error["found"]) for error in errors] == [
        ("E-CITE-UNKNOWN", f"{CITING}:3:31", spelled("pub::@-9"))], found.out
    tip = tip_of(world, scopes.pub_remote)
    item = found.json()["scopes"]["pub"]
    assert item["tip"] == tip and len(item["ledgers"]) == 12, item
    verdicts = {cited["token"]: cited["verdict"] for cited in item["citations"]}
    assert verdicts == {spelled("pub::@-1"): "verified", spelled("pub::@-1.2"): "verified",
                        spelled("pub::@-9"): "refused", spelled("pub::@-2"): "verified"}, verdicts
    text = world.tessr(scopes.priv, "check")
    assert f"scope pub at {tip[:12]}, ledgers {item['ledgers']}" in text.out.splitlines(), text.out


def test_ac427_before_any_fetch_each_citation_is_unverified_with_one_notice_and_no_finding(world):
    scopes = scopes_fixture(world)
    found = world.tessr(scopes.priv, "check", "--tree", "staged", "--json")
    assert found.code == 0 and found.json()["errors"] == [], found.out
    assert [item["token"] for item in found.json()["unverified"]] == [
        spelled(token) for token in ("pub::@-1", "pub::@-1.2", "pub::@-9", "pub::@-2")]
    text = world.tessr(scopes.priv, "check", "--tree", "staged")
    notices = [line for line in text.out.splitlines() if line.startswith("tessr: notice[scope]: ")]
    assert notices == ["tessr: notice[scope]: pub: 4 citations unverified: not fetched"], text.out
    assert "scope pub not fetched" in text.out.splitlines(), text.out


def test_ac427_no_finding_names_a_file_of_pub_and_fix_plan_changes_none(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    found = world.tessr(scopes.priv, "check", "--json")
    assert all(error["location"].startswith(CITING) for error in found.json()["errors"]), found.out
    plan = world.tessr(scopes.priv, "fix", "--plan", "--json").json()
    assert plan["fix_plan"]["diff"] == "", plan["fix_plan"]


UNREACHABLE = "https://someone:s3cret@127.0.0.1:9/pub.git"


def test_ac428_an_unreachable_scope_is_one_notice_with_credentials_removed_and_never_an_error(world):
    scopes = scopes_fixture(world)
    path = scopes.priv / ".tessera/registries.toml"
    text = path.read_text("utf-8").replace(f'url = "{scopes.pub_remote.as_posix()}"', f'url = "{UNREACHABLE}"')
    write_lf(path, text)
    world.commit_all(scopes.priv, "pub moves out of reach")
    world.git(scopes.priv, "push", "-q", "origin", "main")
    fetched = world.tessr(scopes.priv, "system", "fetch")
    assert fetched.code == 0, fetched.err
    notices = [line for line in fetched.out.splitlines() if line.startswith("tessr: notice[scope]: ")]
    assert len(notices) == 1 and notices[0].startswith("tessr: notice[scope]: pub: fetching failed ("), fetched.out
    assert "s3cret" not in fetched.out + fetched.err and "someone" not in fetched.out + fetched.err, fetched.out
    found = world.tessr(scopes.priv, "check")
    assert found.code == 0, found.out + found.err
    notices = [line for line in found.out.splitlines() if line.startswith("tessr: notice[scope]: ")]
    assert len(notices) == 1 and notices[0].startswith(
        "tessr: notice[scope]: pub: 4 citations unverified: fetching failed ("), found.out
    assert "s3cret" not in found.out, found.out


def test_ac428_a_store_fetched_before_the_url_broke_judges_at_its_coordinate(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    tip = tip_of(world, scopes.pub_remote)
    path = scopes.priv / ".tessera/registries.toml"
    write_lf(path, path.read_text("utf-8").replace(f'url = "{scopes.pub_remote.as_posix()}"', f'url = "{UNREACHABLE}"'))
    world.commit_all(scopes.priv, "pub moves out of reach")
    world.git(scopes.priv, "push", "-q", "origin", "main")
    found = world.tessr(scopes.priv, "check", "--json")
    assert [error["code"] for error in found.json()["errors"]] == ["E-CITE-UNKNOWN"], found.out
    assert found.json()["scopes"]["pub"]["tip"] == tip
    text = world.tessr(scopes.priv, "check")
    assert f"scope pub at {tip[:12]}" in text.out, text.out


def test_ac428_git_s_first_error_line_has_the_user_and_password_of_a_url_removed():
    from tessr.citations.scopes import first_error

    said = b"\nfatal: unable to access 'https://someone:s3cret@host/pub.git/': Could not resolve host: host\nmore\n"
    assert first_error(said) == "fatal: unable to access 'https://host/pub.git/': Could not resolve host: host"
    assert first_error(b"") == "git failed"


def test_ac428_a_fetch_that_succeeds_again_ends_the_failure_notice(world):
    scopes = scopes_fixture(world)
    path = scopes.priv / ".tessera/registries.toml"
    good = path.read_text("utf-8")
    write_lf(path, good.replace(f'url = "{scopes.pub_remote.as_posix()}"', f'url = "{UNREACHABLE}"'))
    world.commit_all(scopes.priv, "pub moves out of reach")
    world.git(scopes.priv, "push", "-q", "origin", "main")
    ok(world.tessr(scopes.priv, "system", "fetch"), "failing fetch")
    write_lf(path, good)
    world.commit_all(scopes.priv, "pub back in reach")
    world.git(scopes.priv, "push", "-q", "origin", "main")
    fetched = ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    assert "notice[scope]" not in fetched.out, fetched.out
    found = world.tessr(scopes.priv, "check", "--fetched", "--json").json()
    assert found["scopes"]["pub"]["failed"] is None, found["scopes"]


def test_ac426_a_command_line_check_fetches_a_scope_never_fetched_once(world):
    scopes = scopes_fixture(world)
    found = world.tessr(scopes.priv, "check", "--json").json()
    assert found["unverified"] == [] and found["scopes"]["pub"]["tip"] == tip_of(world, scopes.pub_remote), found


def objects(world, repo: Path) -> set[str]:
    """Every object `repo`'s own store holds, loose or packed, a cruft pack's included."""
    listed = world.git(repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)")
    return set(listed.split())


def reached(world, repo: Path, *starts: str) -> set[str]:
    """Every object `starts` reach in `repo`, `--all` for every ref."""
    return {line.split(" ", 1)[0] for line in world.git(repo, "rev-list", "--objects", *starts).splitlines()}


def moved(world, scopes, step: int) -> str:
    """`pub`'s tip moved by a commit whose file no earlier tip holds; the new tip."""
    landed(world, scopes.pub, {"docs/more.md": f"# More {step}\n\n" + "x" * 4000 + f"{step}\n"}, f"pub moves {step}")
    return tip_of(world, scopes.pub_remote)


PREVIOUS = "refs/tessera/previous/"


def held(world, store: Path) -> dict[str, str]:
    """The store's tip and Ledger heads, by full name."""
    return {**refs(world, store, "refs/tessera/tip"), **refs(world, store, "refs/tessera/alloc/")}


def kept_previous(world, store: Path) -> dict[str, str]:
    """`refs/tessera/previous/`, each under the name of the ref it keeps."""
    return {"refs/" + name[len(PREVIOUS):]: oid for name, oid in refs(world, store, PREVIOUS).items()}


def test_ac426_a_fetch_that_moves_the_tip_keeps_the_previous_refs_and_nothing_beyond(world):
    """After a fetch that moves `pub`'s tip, `refs/tessera/previous/` holds the tip and Ledger heads the store held
    before it, every object of the previous tip is there and readable, and none that neither the store's refs nor
    those reach."""
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    store = store_of(world, scopes.priv)
    before = held(world, store)
    previous = before["refs/tessera/tip"]
    moved(world, scopes, 0)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch after the move")
    assert world.git(store, "rev-parse", "refs/tessera/tip") == tip_of(world, scopes.pub_remote)
    assert {name: oid for name, oid in kept_previous(world, store).items() if name in before} == before, (
        kept_previous(world, store), before)
    kept = reached(world, store, previous)
    present = objects(world, store)
    beyond = present - reached(world, store, "--all")
    assert not beyond, f"{len(beyond)} objects neither a ref nor a previous ref reaches: {sorted(beyond)[:5]}"
    assert kept <= present, f"{len(kept - present)} objects of the previous tip pruned"
    read = run_bounded(["git", "cat-file", "--batch"], cwd=store, env=world.env, capture_output=True,
                       input="".join(oid + "\n" for oid in sorted(kept)).encode("ascii"))
    assert read.returncode == 0 and b" missing" not in read.stdout, "a read of the previous tip after the prune"
    assert not refs(world, store, "refs/incoming/"), "a fetch's landing place holds nothing after it"


def test_ac426_after_two_moves_however_close_the_tip_before_the_previous_is_gone(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    store = store_of(world, scopes.priv)
    first = world.git(store, "rev-parse", "refs/tessera/tip")
    moved(world, scopes, 0)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch after the first move")
    second = world.git(store, "rev-parse", "refs/tessera/tip")
    only_first = reached(world, store, first) - reached(world, store, second)
    assert only_first, "the first tip holds no object of its own: the case proves nothing"
    moved(world, scopes, 1)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch after the second move, at once")
    assert kept_previous(world, store)["refs/tessera/tip"] == second
    assert not only_first & objects(world, store), "an object only the tip before the previous reached remains"
    assert reached(world, store, second) <= objects(world, store), "the previous tip's objects are kept"


def test_ac426_a_ledger_deleted_on_its_remote_is_kept_one_fetch_then_dropped(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    store = store_of(world, scopes.priv)
    ledgers = refs(world, store, "refs/tessera/alloc/")
    name, head = sorted(ledgers.items())[0]
    world.git(scopes.pub_remote, "update-ref", "-d", name)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch after the Ledger's deletion")
    assert name not in refs(world, store, "refs/tessera/alloc/"), "the deleted Ledger is still the store's"
    assert kept_previous(world, store).get(name) == head, kept_previous(world, store)
    moved(world, scopes, 0)
    ok(world.tessr(scopes.priv, "system", "fetch"), "the next fetch")
    assert name not in kept_previous(world, store), "the deleted Ledger outlived one fetch"


def test_adr33_a_request_reads_a_store_s_refs_once_and_never_mixes_two_tips(world):
    """Within one request, every read of a store, its view and its coordinate, names the tip the request read first,
    though another fetch moves the store meanwhile; a fetch the request makes itself is read after it."""
    from tessr.citations import scopes as foreign
    from tessr.foundation import gitio
    from tessr.foundation.gitio import Git
    from tessr.registries.index import DerivedIndex

    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    first = tip_of(world, scopes.pub_remote)
    moved(world, scopes, 0)
    git, url = Git(scopes.priv), scopes.pub_remote.as_posix()
    index = DerivedIndex(world.root / "scope-index", persist=False, through=(git,))
    seen: dict[str, object] = {}

    def request() -> None:
        seen["view"] = foreign.opened(git, index, "pub").tip
        mover = threading.Thread(target=lambda: seen.setdefault("other", foreign.fetch(git, "pub", url)))
        mover.start()
        mover.join(120)
        seen["moved"] = world.git(store_of(world, scopes.priv), "rev-parse", "refs/tessera/tip")
        seen["again"] = foreign.opened(git, index, "pub").tip
        seen["coordinate"] = foreign.coordinate(git, "pub").split(" ")[0]
        moved(world, scopes, 1)
        assert foreign.fetch(git, "pub", url).error is None
        seen["own"] = foreign.coordinate(git, "pub").split(" ")[0]

    gitio.serve(request)
    assert seen["moved"] != first, "the other fetch did not move the store: the case proves nothing"
    assert (seen["view"], seen["again"], seen["coordinate"]) == (first, first, first), seen
    assert seen["own"] == tip_of(world, scopes.pub_remote), seen


LAZY_FETCH_SECONDS = 50.0
"""How long the throttled transfer of a check's lazy fetch takes in AC-426's queue criterion: within the lazy fetch's
60 s."""
ANSWERED_SECONDS = 15.0
"""Within how long a command that does not wait for that fetch is answered, in seconds: far under its 50 s."""


@pytest.mark.slow
def test_ac426_a_scope_fetch_runs_beside_the_queue_and_a_check_does_not_wait_on_its_lock(world):
    """A `tessr check` whose lazy fetch of `pub` takes about 50 s: a `tessr mint` sent 1 s after it is answered with no
    wait for that fetch; a second `tessr check` sent meanwhile does not wait on `pub`'s lock, and judges at the store
    as it stands, its stamp's line for `pub` naming that tip; the first check's fetch then completes. The fetch is
    asked by the fixture's `pub::@-9`, refused at the first tip."""
    import subprocess
    import sys
    import time

    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "pub fetched at its first tip")
    first = stamp_tip(world, scopes.priv)
    daemon = served(world, scopes)
    newest = tip_of(world, scopes.pub_remote)
    throttle = Throttle(daemon.port, CHUNK, LAZY_FETCH_SECONDS / (BIG / CHUNK))
    try:
        pointed(world, scopes, daemon.url(scopes.pub_remote.name, throttle.port))
        began = time.monotonic()
        checking = subprocess.Popen([sys.executable, "-m", "tessr", "check", "--json"], cwd=scopes.priv, env=world.env,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        time.sleep(1.0)
        sent = time.monotonic()
        minted = world.tessr(scopes.priv, "mint", "adr", "Beside the fetch", "--json")
        mint_took = time.monotonic() - sent
        sent = time.monotonic()
        second = world.tessr(scopes.priv, "check")
        second_took = time.monotonic() - sent
        assert checking.poll() is None, "the first check ended before the mint and the second check were answered"
        out, err = checking.communicate(timeout=120)
        first_took = time.monotonic() - began
    finally:
        throttle.close()
        daemon.close()
    assert minted.code == 0 and mint_took < ANSWERED_SECONDS, f"mint answered after {mint_took:.1f} s: {minted.err}"
    assert second_took < ANSWERED_SECONDS, f"the second check answered after {second_took:.1f} s"
    assert f"scope pub at {first[:12]}, ledgers " in second.out.splitlines()[2], second.out
    assert checking.returncode in (0, 1), out + err
    assert stamp_tip(world, scopes.priv) == newest, "the first check's lazy fetch completed beside the queue"
    assert LAZY_FETCH_SECONDS - 10 <= first_took < 60 + 15, f"the first check took {first_took:.1f} s"


def test_ac426_system_fetch_deletes_the_store_of_a_scope_no_table_declares(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    store = store_of(world, scopes.priv)
    assert store.is_dir()
    path = scopes.priv / ".tessera/registries.toml"
    table = f'\n[scopes.pub]\nurl = "{scopes.pub_remote.as_posix()}"\n'
    assert path.read_text("utf-8").count(table) == 1
    write_lf(path, path.read_text("utf-8").replace(table, "\n"))
    for name in world.git(scopes.priv, "grep", "-lF", "pub::").splitlines():
        write_lf(scopes.priv / name, "# Notes\n\nNothing cited.\n")
    world.commit_all(scopes.priv, "priv no longer cites pub")
    world.git(scopes.priv, "push", "-q", "origin", "main")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch without pub")
    assert not store.exists() and not store.with_name("pub.git.failed").exists(), sorted(store.parent.iterdir())


# -- AC-428, the amendments ------------------------------------------------------------------------------------------

def pointed(world, scopes, url: str) -> None:
    """`priv`'s `[scopes.pub] url` set to `url`, landed, and `priv`'s engine stopped, so the one the next command starts
    reaches an ssh URL through the test `ssh` (`remotes.bridged`)."""
    bridged(world)
    ok(world.tessr(scopes.priv, "system", "engine", "stop"), "priv's engine stopped")
    path = scopes.priv / ".tessera/registries.toml"
    write_lf(path, path.read_text("utf-8").replace(f'url = "{scopes.pub_remote.as_posix()}"', f'url = "{url}"'))
    world.commit_all(scopes.priv, "pub's url changes")
    world.git(scopes.priv, "push", "-q", "origin", "main")


def scope_notices(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("tessr: notice[scope]: ")]


def test_ac428_the_notice_names_the_last_fetch_a_store_judges_at(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    tip = tip_of(world, scopes.pub_remote)
    pointed(world, scopes, UNREACHABLE)
    ok(world.tessr(scopes.priv, "system", "fetch"), "failing fetch")
    found = world.tessr(scopes.priv, "check", "--fetched")
    (notice,) = scope_notices(found.out)
    assert notice.startswith("tessr: notice[scope]: pub: fetching failed (") and (
        f"); judged at its last fetch, {tip[:12]}; not fetched again until " in notice), found.out


LATER = """import types
import tessr.citations.scopes as _scopes

_time = _scopes.time


def _later():
    try:
        with open({path!r}) as file:
            return float(file.read())
    except FileNotFoundError:
        return 0.0


_moved = types.SimpleNamespace(**vars(_time))
_moved.monotonic = lambda: _time.monotonic() + _later()
_scopes.time = _moved
"""
"""An engine whose Scopes count their pause on a clock that the file `path` moves on. Its other clocks stand, so that it does
not end as one that nobody asked for ten minutes does."""


def test_ac428_a_failed_scope_is_not_fetched_lazily_for_ten_minutes_and_system_fetch_tries_at_once(world):
    import calendar
    import time

    scopes = scopes_fixture(world)
    later, shim = world.root / "later", world.root / "later-shim"
    write_sitecustomize(shim, LATER.format(path=str(later)))
    env = {"PYTHONPATH": path_first(shim, str(SRC))}

    def pid() -> int:
        return json.loads((git_dir(world, scopes.priv) / "tessera/engine.json").read_text("utf-8"))["pid"]

    refusing = Refusing()
    try:
        pointed(world, scopes, refusing.url())
        ok(world.tessr(scopes.priv, "system", "engine", "stop"), "the engine stopped, to start with the shim")
        failed_after = time.time()
        first = world.tessr(scopes.priv, "check", env=env)
        failed_before = time.time()
        assert first.code == 0 and refusing.connections == 1, (refusing.connections, first.out, first.err)
        engine = pid()
        second = world.tessr(scopes.priv, "check", env=env)
        assert refusing.connections == 1, f"a check within ten minutes fetched again: {second.out}"
        (notice,) = scope_notices(second.out)
        said = re.fullmatch(r"tessr: notice\[scope\]: pub: 4 citations unverified: fetching failed \(.*\); not fetched again "
                            r"until (\S+)", notice)
        assert said, notice
        until = calendar.timegm(time.strptime(said[1], "%Y-%m-%dT%H:%M:%SZ"))
        assert int(failed_after) + 600 <= until <= failed_before + 600, (failed_after, notice, failed_before)
        ok(world.tessr(scopes.priv, "system", "fetch", env=env), "system fetch")
        assert refusing.connections == 2, "tessr system fetch tries a failed scope at once"
        ok(world.tessr(scopes.priv, "sync", env=env), "sync")
        assert refusing.connections == 3, "tessr sync tries a failed scope at once"
        write_lf(later, "590")
        early = world.tessr(scopes.priv, "check", env=env)
        assert refusing.connections == 3, f"a check before ten minutes were over fetched again: {early.out}"
        write_lf(later, "601")
        aged = world.tessr(scopes.priv, "check", env=env)
        assert refusing.connections == 4, f"ten minutes after the failure, a check fetches again: {aged.out}"
        assert pid() == engine, "the premise: one engine answered every command, so its memory held the pause"
    finally:
        refusing.close()


@pytest.mark.parametrize("scheme", ["ssh", "https"])
def test_ac428_an_attempt_fails_when_the_remote_gives_no_first_byte_within_five_seconds(world, scheme):
    import time

    scopes = scopes_fixture(world)
    silent = Silent()
    try:
        pointed(world, scopes, silent.url(scheme))
        started = time.monotonic()
        fetched = world.tessr(scopes.priv, "system", "fetch", "--json")
        elapsed = time.monotonic() - started
    finally:
        silent.close()
    assert fetched.code == 0, fetched.out + fetched.err
    (item,) = fetched.json()["scopes"]
    assert item["error"] == "the remote did not answer within 5 s" and silent.connections == 1, (item, elapsed)
    assert elapsed < 20, f"tessr system fetch took {elapsed:.1f} s against a remote that never answers"


def test_ac428_the_second_git_fetch_of_an_attempt_has_five_seconds_of_its_own_for_its_first_byte(world):
    """An attempt is two git fetches, the Ledgers' then the tip's: what the first received is no answer to the second."""
    scopes = scopes_fixture(world)
    daemon = Daemon(scopes.pub_remote.parent, world.env)
    half = Throttle(daemon.port, 65536, 0.0, answered=1)
    try:
        pointed(world, scopes, daemon.url(scopes.pub_remote.name, half.port))
        fetched = world.tessr(scopes.priv, "system", "fetch", "--json")
    finally:
        half.close()
        daemon.close()
    assert fetched.code == 0, fetched.out + fetched.err
    (item,) = fetched.json()["scopes"]
    assert item["error"] == "the remote did not answer within 5 s" and half.connections == 2, (item, half.connections)


# -- AC-428, what a fetch waits for: slow, each bound read on the clock -------------------------------------------

BIG = 1 << 20
"""The bytes of the incompressible file `pub`'s tip gains, so its pack is about 1 MiB."""
CHUNK = 4096
STREAMED_SECONDS = 120.0
"""How long the throttled transfer of `pub`'s tip takes in all, never pausing (AC-428): past the lazy fetch's 60 s, and
past the 90 s every request of the command line waits for each next byte of its answer (twice the 30 s mint
retry budget and 15 s), which `tessr system fetch` outlasts by the interim answers its engine sends (ADR-3.3.4)."""
ANSWER_SECONDS = 90.0
"""The command line's answer bound at the default mint retry budget."""


def served(world, scopes) -> Daemon:
    """`pub`'s tip grown by `BIG` incompressible bytes, the same on every run (a seeded generator's), and `pub`'s remote
    served by `git daemon`."""
    import random

    (scopes.pub / "docs/big.bin").write_bytes(random.Random(BIG).randbytes(BIG))
    world.commit_all(scopes.pub, "pub grows")
    world.git(scopes.pub, "push", "-q", "origin", "main")
    return Daemon(scopes.pub_remote.parent, world.env)


INTERIM_SECONDS = 10.0
"""At most how often the engine sends an interim answer while a fetch receives bytes (ADR-33.2.3)."""
JITTER = 0.25
"""What the delivery of two interim answers through 127.0.0.1 may move their gap by, in seconds."""


def requested(proxy: Interjecting, path: str) -> int:
    """The index, among the requests `proxy` relayed, of the last one to `path`."""
    return max(index for index, line in enumerate(proxy.requests) if line.split(b" ")[1] == path.encode("ascii"))


WATCHED = APPEND + """
import time as _watched_time
import tessr.citations.scopes as _watched_scopes

_watched_look = _watched_scopes.Watch.__call__


def _watched(self):
    sizes, reason = self.sizes, _watched_look(self)
    if self.sizes != sizes or reason is not None:
        _append({log!r}, f"{{_watched_time.monotonic()!r}} {{self.sizes[0]}} {{self.sizes[1]}} {{reason}}\\n")
    return reason


_watched_scopes.Watch.__call__ = _watched
"""
"""Each look of a scope fetch's watch (`scopes.Watch`) that found its traces grown, or ended the fetch, written to `log`:
its instant, the packet and pack traces' sizes, and the reason it ended the fetch, None while it went on."""


def interim_shim(world, seconds: float) -> dict[str, str]:
    """The environment under which an engine sends its interim answers at most every `seconds` instead of 10: a
    `sitecustomize` first on its `PYTHONPATH` (`support.world.shortened_client_waits`' pattern). Each look of a scope
    fetch's watch that saw bytes, or ended the fetch, is written to `watched_log(world)` (`WATCHED`)."""
    directory = world.root / "interim-shim"
    directory.mkdir(parents=True, exist_ok=True)
    write_sitecustomize(directory,
                        f"import tessr.citations.scopes\ntessr.citations.scopes.INTERIM_SECONDS = {float(seconds)!r}\n"
                        + WATCHED.format(log=str(watched_log(world))))
    return {"PYTHONPATH": path_first(directory, str(SRC))}


def watched_log(world) -> Path:
    return world.root / "watched.log"


def watched(world, throttle: Throttle) -> str:
    """What a failed fetch's two sides did: the throttle's silences, and the watch's longest wait between two looks
    that saw the traces grow, with the instant and reason it ended the fetch, if it did, in seconds from the
    throttle's first byte down."""
    log = watched_log(world)
    looks = [line.split(" ", 3) for line in log.read_text("utf-8").splitlines()] if log.exists() else []
    origin = throttle.downs[0][0] if throttle.downs else 0.0
    grew = [float(look[0]) for look in looks if look[3] == "None"]
    gaps = [(later - earlier, earlier) for earlier, later in zip(grew, grew[1:])]
    longest = max(gaps, default=(0.0, origin))
    ended = [f"{float(look[0]) - origin:.1f} s: {look[3]} (traces {look[1]} and {look[2]} bytes)"
             for look in looks if look[3] != "None"]
    return (f"throttle: {throttle.silences()}. watch: {len(grew)} looks saw bytes, longest wait between them "
            f"{longest[0]:.1f} s from {longest[1] - origin:.1f} s, ended at {ended}")


def stamp_tip(world, clone) -> str | None:
    found = world.git(store_of(world, clone), "for-each-ref", "--format=%(objectname)", "refs/tessera/tip")
    return found or None


@pytest.mark.slow
def test_ac428_a_slow_transfer_completes_in_system_fetch_and_a_lazy_check_stops_at_sixty_seconds(world):
    import time

    scopes = scopes_fixture(world)
    daemon = served(world, scopes)
    throttle = Throttle(daemon.port, CHUNK, STREAMED_SECONDS / (BIG / CHUNK))
    try:
        pointed(world, scopes, daemon.url(scopes.pub_remote.name, throttle.port))
        started = time.monotonic()
        checked = world.tessr(scopes.priv, "check")
        waited = time.monotonic() - started
        assert checked.code == 0, checked.out + checked.err
        assert scope_notices(checked.out) == [
            "tessr: notice[scope]: pub: the fetch takes longer than a check waits: run tessr system fetch"], checked.out
        assert 60 <= waited < 85, f"the lazy fetch stopped after {waited:.1f} s, not at 60 s"
        store = store_of(world, scopes.priv)
        assert not (store / "HEAD").exists() or stamp_tip(world, scopes.priv) is None, "the store is left as it was"
        proxy = Interjecting(scopes.priv)
        try:
            started = time.monotonic()
            fetched = world.tessr(scopes.priv, "system", "fetch", "--json")
            took = time.monotonic() - started
        finally:
            proxy.close()
    finally:
        throttle.close()
        daemon.close()
    assert fetched.code == 0, f"after {took:.1f} s: {fetched.out}{fetched.err}"
    (item,) = fetched.json()["scopes"]
    assert item["fetched"] and item["error"] is None, item
    assert took >= ANSWER_SECONDS + 10, f"the transfer took {took:.1f} s: not past the answer bound"
    assert stamp_tip(world, scopes.priv) == tip_of(world, scopes.pub_remote), "system fetch has no total bound"
    interims = proxy.interims[requested(proxy, "/v1/fetch")]
    gaps = [later - earlier for earlier, later in zip(interims, interims[1:])]
    assert len(interims) >= (took - ANSWER_SECONDS) / INTERIM_SECONDS, (len(interims), took)
    assert all(gap >= INTERIM_SECONDS - JITTER for gap in gaps), f"interim answers closer than 10 s: {gaps}"


@pytest.mark.slow
@pytest.mark.parametrize("verb", [("system", "fetch"), ("sync",)])
def test_adr3_4_an_interim_answer_comes_only_while_bytes_arrive(world, verb):
    """With the engine's interim answers at most every 1 s, a transfer of about 8 s that falls silent 6 s midway:
    `tessr system fetch` and `tessr sync` are answered, their interim answers never closer than 1 s, and none while the
    remote is silent, so one gap spans the silence."""
    scopes = scopes_fixture(world)
    daemon = served(world, scopes)
    throttle = Throttle(daemon.port, CHUNK, 8.0 / (BIG / CHUNK), pause_after=BIG // 2, pause=6.0)
    environment = interim_shim(world, 1.0)
    try:
        pointed(world, scopes, daemon.url(scopes.pub_remote.name, throttle.port))
        ok(world.tessr(scopes.priv, "system", "engine", "stop"), "the engine stopped, to start with the shim")
        ok(world.tessr(scopes.priv, "status", env=environment), "an engine with interim answers each 1 s")
        proxy = Interjecting(scopes.priv)
        try:
            answered = world.tessr(scopes.priv, *verb, "--json", env=environment)
        finally:
            proxy.close()
    finally:
        throttle.close()
        daemon.close()
    assert answered.code == 0, answered.out + answered.err
    (item,) = answered.json()["scopes"]
    assert item["fetched"] and item["error"] is None, f"{item}; {watched(world, throttle)}"
    interims = proxy.interims[requested(proxy, "/v1/" + verb[-1])]
    gaps = [later - earlier for earlier, later in zip(interims, interims[1:])]
    assert len(interims) >= 4 and min(gaps) >= 1.0 - JITTER, f"interim answers at {interims}, gaps {gaps}"
    assert max(gaps) >= 5.0, f"interim answers while the remote was silent: gaps {gaps}"


@pytest.mark.slow
def test_ac428_an_engine_paused_mid_fetch_fails_engine_lost_ninety_seconds_after_its_last_interim_answer(world):
    import json
    import subprocess
    import sys
    import time

    scopes = scopes_fixture(world)
    daemon = served(world, scopes)
    throttle = Throttle(daemon.port, CHUNK, 300.0 / (BIG / CHUNK))
    paused: int | None = None
    try:
        pointed(world, scopes, daemon.url(scopes.pub_remote.name, throttle.port))
        ok(world.tessr(scopes.priv, "status"), "the engine started")
        pid = json.loads((scopes.priv / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
        proxy = Interjecting(scopes.priv)
        try:
            fetching = subprocess.Popen([sys.executable, "-m", "tessr", "system", "fetch", "--json"], cwd=scopes.priv,
                                        env=world.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            deadline = time.monotonic() + 60
            while not any(proxy.interims) and fetching.poll() is None and time.monotonic() < deadline:
                time.sleep(0.1)
            assert any(proxy.interims), "no interim answer within 60 s of the fetch"
            pause(pid)
            paused = pid
            out, err = fetching.communicate(timeout=ANSWER_SECONDS + 60)
            ended = time.monotonic()
            last = max(instant for request in proxy.interims for instant in request)
        finally:
            if paused is not None:
                resume(paused)
            proxy.close()
    finally:
        throttle.close()
        daemon.close()
    error = json.loads(out)["error"]
    assert fetching.returncode == 2 and error["code"] == "E-ENGINE-LOST", (out, err)
    assert error["found"].startswith(f"no answer within {ANSWER_SECONDS:g} seconds of the last interim answer"), error
    assert ANSWER_SECONDS <= ended - last < ANSWER_SECONDS + 5, f"lost {ended - last:.1f} s after the last interim"


@pytest.mark.slow
@pytest.mark.parametrize("verb", [("system", "fetch"), ("check",)])
def test_ac428_a_transfer_that_pauses_thirty_seconds_fails_as_a_failed_fetch(world, verb):
    import time

    scopes = scopes_fixture(world)
    daemon = served(world, scopes)
    throttle = Throttle(daemon.port, CHUNK, 0.0, pause_after=16 * CHUNK, pause=40.0)
    try:
        pointed(world, scopes, daemon.url(scopes.pub_remote.name, throttle.port))
        started = time.monotonic()
        found = world.tessr(scopes.priv, *verb, "--json")
        ended = time.monotonic()
    finally:
        throttle.close()
        daemon.close()
    failed = (found.json()["scopes"][0]["error"] if verb[0] == "system"
              else found.json()["scopes"]["pub"]["failed"])
    assert failed == "the remote sent nothing for 30 s", found.out
    # The fetch must end before the pause does, timed from the pause's own start: the command's start also counts its
    # engine's start and the transfer before the pause, which the pause's length does not bound.
    assert len(throttle.paused) == 1, f"the transfer paused {len(throttle.paused)} times"
    assert ended - started >= 30, f"{' '.join(verb)} ended {ended - started:.1f} s after it started"
    assert ended - throttle.paused[0] < 40, \
        (f"{' '.join(verb)} ended {ended - throttle.paused[0]:.1f} s after the pause began, the pause lasting 40 s "
         f"and beginning {throttle.paused[0] - started:.1f} s after the command started")
    assert stamp_tip(world, scopes.priv) is None, "a failed fetch leaves the store as it was"


SCHEMA_LINE = "schema = 15\n"


def unread_tip(world, scopes) -> str:
    """`pub`'s tip moved to a commit whose configuration states schema 99, which this build does not read, committed
    with no hook, as a repository on another build of Tessera commits it; the new tip."""
    path = scopes.pub / ".tessera/registries.toml"
    text = path.read_text("utf-8")
    assert text.startswith(SCHEMA_LINE), text[:40]
    write_lf(path, "schema = 99\n" + text[len(SCHEMA_LINE):])
    world.git(scopes.pub, "add", "-A")
    world.git(scopes.pub, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "pub moves to schema 99")
    world.git(scopes.pub, "push", "-q", "origin", "main")
    return tip_of(world, scopes.pub_remote)


def test_ac428_a_tip_of_a_schema_this_build_does_not_read_keeps_the_last_readable_tip(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    readable = tip_of(world, scopes.pub_remote)
    before = world.tessr(scopes.priv, "check", "--fetched", "--json").json()
    new = unread_tip(world, scopes)
    said = ok(world.tessr(scopes.priv, "system", "fetch"), "fetch of the unread tip")
    assert f"scope pub: kept at {readable[:12]}: its configuration at {new[:12]} is schema 99, which this build does " \
        "not read" in said.out.splitlines() and "scope pub: fetched" not in said.out, said.out
    synced = ok(world.tessr(scopes.priv, "sync"), "sync of the unread tip")
    assert f"scope pub: kept at {readable[:12]}: its configuration at {new[:12]}" in synced.out, synced.out
    store = store_of(world, scopes.priv)
    assert world.git(store, "rev-parse", "refs/tessera/tip") == readable
    after = world.tessr(scopes.priv, "check", "--fetched", "--json").json()
    assert (after["errors"], after["scopes"]["pub"]["citations"], after["scopes"]["pub"]["tip"]) == (
        before["errors"], before["scopes"]["pub"]["citations"], readable), after["scopes"]
    text = world.tessr(scopes.priv, "check", "--fetched")
    assert scope_notices(text.out) == [
        f"tessr: notice[scope]: pub: its configuration at {new[:12]} is schema 99, which this build does not read; "
        f"judged at its last readable fetch, {readable[:12]}"], text.out
    assert not holds(world, store, new), "a tip kept out is pruned from the store"


def test_ac428_with_no_readable_tip_ever_fetched_the_citations_are_unverified_and_check_exits_0(world):
    scopes = scopes_fixture(world)
    new = unread_tip(world, scopes)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch of the unread tip")
    record = git_dir(world, scopes.priv) / "tessera/scopes/pub.git.unread"
    kept = record.stat().st_mtime_ns
    found = world.tessr(scopes.priv, "check")
    assert found.code == 0, found.out + found.err
    assert scope_notices(found.out) == [
        f"tessr: notice[scope]: pub: its configuration at {new[:12]} is schema 99, which this build does not read; "
        "4 citations unverified"], found.out
    assert record.stat().st_mtime_ns == kept, "a check fetches no scope whose tip is kept out until it moves"
    refused = world.tessr(scopes.priv, "resolve", spelled("pub::@-1"), "--json")
    assert refused.error()["code"] == "E-SCOPE-UNFETCHED" and "schema 99" in refused.error()["message"], refused.out


def test_ac466_a_padded_foreign_token_reads_under_the_foreign_registry_s_cite_policy(world):
    scopes = scopes_fixture(world)
    write_lf(scopes.priv / "docs/padded.md", spelled("# Padded\n\nSee pub::@-001.\n"))
    world.git(scopes.priv, "add", "docs/padded.md")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    relaxed = world.tessr(scopes.priv, "check", "--tree", "staged", "--json")
    assert not [error for error in relaxed.json()["errors"] if error["location"].startswith("docs/padded.md")], \
        relaxed.out
    config = scopes.pub / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace("[registries.adr]\n", '[registries.adr]\ncite_policy = "strict"\n', 1))
    world.commit_all(scopes.pub, "pub reads its prefix strictly")
    world.git(scopes.pub, "push", "-q", "origin", "main")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch again")
    strict = world.tessr(scopes.priv, "check", "--tree", "staged", "--json")
    found = [(error["code"], error["location"]) for error in strict.json()["errors"]
             if error["location"].startswith("docs/padded.md")]
    assert found == [("E-CITE-PADDED", "docs/padded.md:3:5")], strict.out
