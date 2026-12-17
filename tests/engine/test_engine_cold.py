"""The session's cold derivations beside its fetch (ADR-3.2) name the job they serve to every reader they start, so a
line of the engine's log about a reader ended late (ADR-29.2.2) says which cold derivation it served."""

from __future__ import annotations

import tessr.foundation.gitio as gitio
from tessr.engine import engine


def test_a_reader_started_by_a_cold_derivation_names_the_engines_job_it_serves():
    served = {}

    def derive() -> None:
        scope = gitio._SCOPE.get(None)
        served["request"] = None if scope is None else scope.request

    for name in ("cold scan", "cold row tables"):
        served.clear()
        engine._cold(None, name, derive)
        assert served == {"request": f"the engine's {name}"}, (
            f"the session's {name} ran in a scope naming {served.get('request', 'nothing, no scope')!r}, not "
            f"\"the engine's {name}\": a reader it ends late would be logged without the job it served")
