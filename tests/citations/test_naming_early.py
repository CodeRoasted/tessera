"""The name matcher and the name records derived beside the session's fetch (ADR-3.2): in a clone that never fetched
its ledgers, the session's cold scan derives them for the names the working tree declares, keyed by that name set's
digest. A read whose Ledgers bind the same set reuses them and derives no name record again; a read whose Ledgers bind
another set (a retired name the history declared) derives its own, and every answer is byte-identical to the one a
read gives with no early work."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from support.brief import brief_repo
from support.names import landed
from support.world import write_lf
from tessr.foundation import gitio
from tessr.registries.index import INDEX_DIR, canonical_json


def cold(repo: Path) -> None:
    shutil.rmtree(repo / ".git/tessera" / INDEX_DIR, ignore_errors=True)


def names_records(repo: Path) -> dict[str, bytes]:
    """Every `names` record of the index, by file name."""
    return {path.name: path.read_bytes() for path in sorted((repo / ".git/tessera" / INDEX_DIR).glob("*/names/*.json"))}


def digests(records: dict[str, bytes]) -> set[str]:
    return {json.loads(data)["key"]["digest"] for data in records.values()}


def service_of(repo: Path):
    from tessr.engine.service import Service

    return Service(repo)


def test_a_read_binding_the_declared_name_set_reuses_the_early_matcher_and_name_records(world):
    repo = brief_repo(world, "early-names")
    cold(repo)
    service = service_of(repo)
    reference = canonical_json(gitio.serve(lambda: service.brief("LEX-3", "HEAD")))
    derived = names_records(repo)
    assert derived, "the reference brief wrote no names record: the fixture cites no name"
    cold(repo)
    service = service_of(repo)
    gitio.serve(service.cold_scan)
    early = names_records(repo)
    assert early == derived, (f"the early names records differ from those a brief derives:\n"
                              f"only early: {sorted(set(early) - set(derived))}\n"
                              f"only derived: {sorted(set(derived) - set(early))}")
    answer = canonical_json(gitio.serve(lambda: service.brief("LEX-3", "HEAD")))
    assert answer == reference, f"the brief after the early names differs:\n{reference[:3000]}\n{answer[:3000]}"
    assert names_records(repo) == early, "the brief derived name records again although its name set was the early one"


def test_a_read_binding_another_name_set_derives_its_own_and_answers_as_with_no_early_work(world):
    """On AC-256's repository once "Ledger" is retired and no longer declared, with a file citing it committed: the
    Ledgers bind "Ledger", which the history declared, and the working tree declares it no more, so the two name sets
    differ, and so do the file's name records under each."""
    repo = landed(world)
    write_lf(repo / "docs/z.md", "# Z\n\nthe Ledger again\n\nand the Ledger once more\n")
    world.commit_all(repo, "a file citing the retired name")
    cold(repo)
    service = service_of(repo)
    reference = canonical_json(gitio.serve(lambda: service.check("HEAD", False, None)))
    bound = digests(names_records(repo))
    cold(repo)
    service = service_of(repo)
    gitio.serve(service.cold_scan)
    early = digests(names_records(repo))
    assert early and early.isdisjoint(bound), (
        f"the fixture's declared and bound name sets share a digest ({early} and {bound}): the case is not exercised")
    answer = canonical_json(gitio.serve(lambda: service.check("HEAD", False, None)))
    assert answer == reference, f"the check after the early names differs:\n{reference[:3000]}\n{answer[:3000]}"
    assert digests(names_records(repo)) == early | bound, (
        f"the check read the early set's records or derived none of its own: {digests(names_records(repo))}")
