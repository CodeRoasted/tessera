"""AC-395 (amended on 2026-12-08, ADR-26.2.25.2): the stop `E-CHECK-LEDGER` carries the findings it wraps as data, so
that the debt record names its cause without parsing its `found`; an item left undecided by a candidate or a citation
wraps none."""

from __future__ import annotations

from tessr.citations import check as checking
from tessr.foundation.errors import Diagnostic, TesseraError
from tessr.foundation.wire import debt_unjudged, debt_unjudged_line

REFUSED = Diagnostic("E-CONVERGE-PREFIX", "registries.specs.prefix",
                     "the prefix SPEC names numbers granted by two ledgers, refs/tessera/alloc/a and refs/tessera/alloc/b",
                     "a prefix one ledger granted numbers under", 'prefix = "SPEC" under registries.specs',
                     "declare specs under another prefix, then rewrite each SPEC token to the id it means")
"""A refusal convergence would make that is no history read's: the prefix two ledgers own (`converge.prefix_error`)."""


def test_ac395_a_refusal_convergence_would_make_is_wrapped_whole_and_its_stop_names_it_first():
    undecided = checking._refusal(TesseraError(REFUSED))
    assert undecided.wrapped == (REFUSED,), f"the one finding the refusal holds is carried as data\n{undecided}"
    stop = checking.undecided_error("specs", undecided, declared=False)
    assert stop.wrapped == (REFUSED,) and "wrapped" not in stop.to_json(), stop
    record = debt_unjudged(stop, "tessr init")
    shown = (f"E-CONVERGE-PREFIX at registries.specs.prefix: {REFUSED.message} (found {REFUSED.found}), so "
             f"E-CHECK-LEDGER: {stop.message}")
    assert (record["reason"], debt_unjudged_line(record)) == (shown, f"debt: not computed: {shown}"), record
    assert record["wrapped"] == [REFUSED.to_json()] and "wrapped_next" not in record, record


def test_ac395_a_candidate_left_undecided_wraps_no_finding_and_keeps_the_stops_own_form():
    undecided = checking._uncited("SPEC-9", "README.md:1:5")
    assert undecided.wrapped == (), undecided
    stop = checking.undecided_error("specs", undecided, declared=False)
    record = debt_unjudged(stop, "tessr init")
    assert record["reason"] == f"E-CHECK-LEDGER: {stop.message}; found {stop.found}", record
    assert record["wrapped"] == [] and "wrapped_next" not in record, record
