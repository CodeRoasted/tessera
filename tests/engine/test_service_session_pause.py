"""AC-560: a session's fetch that failed starts the pause, and no request that comes meanwhile queues another (ADR-22.2.5). Each case puts
a second request at one instant of the first, which a run over processes meets one time in many."""

from __future__ import annotations

import contextvars
import threading

import pytest

from support.lazy import stale_pair
from support.world import WAIT_SECONDS
from tessr.engine.service import Service
from tessr.foundation import gitio
from tessr.registries.allocator import Allocator

MEANWHILE_SECONDS = 2.0
"""How long a request made as the pause begins has to be answered, where nothing makes it wait."""


@pytest.fixture
def service(world, monkeypatch) -> Service:
    """The service of a clone that never fetched its Ledgers, and whose remote fails each fetch."""
    _, _, (clone,) = stale_pair(world, "A")
    assert world.tessr(clone, "system", "engine", "stop").code == 0
    for ref in world.git(clone, "for-each-ref", "--format=%(refname)", "refs/tessera/").split():
        world.git(clone, "update-ref", "-d", ref)
    (clone / ".git/tessera/high-water.json").unlink(missing_ok=True)
    monkeypatch.setattr(Allocator, "fetch_within", lambda allocator, seconds: None)
    return Service(clone)


def asked(service: Service) -> tuple[str | None, bool]:
    return gitio.serve(service.session_asked)


def test_ac560_a_request_as_the_fetch_ends_finds_the_fetch_or_the_pause(service, monkeypatch):
    begins, answers = service.pause_lazy_fetch, []
    context = contextvars.copy_context()
    other = threading.Thread(target=lambda: context.run(lambda: answers.append(asked(service))))

    def begun() -> None:
        other.start()
        other.join(MEANWHILE_SECONDS)
        begins()

    monkeypatch.setattr(service, "pause_lazy_fetch", begun)
    assert asked(service) == ("origin", True), "the premise: the clone lacks its Ledgers"
    assert gitio.serve(lambda: service.session_fetch("origin")) is False
    other.join(WAIT_SECONDS)
    assert answers == [(None, False)], "a request between the fetch's end and the pause queued another fetch"


def test_ac560_a_request_that_a_whole_fetch_passed_meanwhile_finds_the_pause(service, monkeypatch):
    shows, passed = service._shows_fetched, []

    def meanwhile() -> bool:
        if not passed:
            passed.append(True)
            assert service.session_asked() == ("origin", True)
            assert service.session_fetch("origin") is False
        return shows()

    monkeypatch.setattr(service, "_shows_fetched", meanwhile)
    assert asked(service) == (None, False), "a request that began before the fetch failed queued another"
