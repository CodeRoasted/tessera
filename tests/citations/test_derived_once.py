"""A record is derived once however two reads of one engine interleave (ADR-3.2): the second one finds no record, the
first ends, and only then the second takes the record to derive."""

from __future__ import annotations

import threading
from collections import Counter

import pytest

from citations.test_scanpool import cold, fixture, service_at, table_of, versioned
from tessr.foundation import gitio
from tessr.registries import entries
from tessr.registries.index import DerivedIndex, InFlight, canonical_json


def history(service) -> str:
    registry = next(registry for registry in service.desired().registries.values() if registry.is_file)
    return canonical_json(gitio.serve(lambda: entries.keys_seen(
        service.git, registry, service.git.resolve("HEAD"), service.index)))


def address_tables(service) -> None:
    gitio.serve(service.cold_scan)


READS = {"citations": (fixture, table_of), "row-history": (versioned, history), "nodes": (versioned, address_tables)}


@pytest.mark.parametrize("kind", READS)
def test_a_read_that_ends_before_another_takes_its_records_leaves_it_none_to_derive(world, monkeypatch, kind):
    made, read = READS[kind]
    repo = made(world)
    cold(repo)
    service = service_at(repo, 2)
    writes: Counter = Counter()
    put, claim = DerivedIndex.put, InFlight.claim
    derived: Counter = Counter()
    answers: list = []

    def counted(self, named, key, value, decoded=None):
        if named == kind:
            writes[canonical_json(key)] += 1
        put(self, named, key, value, decoded)

    def late(self, named, *asked):
        if named == kind and threading.current_thread() is second and not answers:
            first = threading.Thread(target=lambda: answers.append(read(service)))
            first.start()
            first.join(120)
            derived.update(writes)
        return claim(self, named, *asked)

    monkeypatch.setattr(DerivedIndex, "put", counted)
    monkeypatch.setattr(InFlight, "claim", late)
    second = threading.Thread(target=lambda: answers.append(read(service)))
    second.start()
    second.join(240)
    assert not second.is_alive() and len(answers) == 2, "the second read gave no answer"
    assert answers[0] == answers[1], "the two reads answer differently"
    assert derived, "the first read derived nothing"
    assert writes == derived, f"{len(writes - derived)} records of {len(derived)} were derived again"
