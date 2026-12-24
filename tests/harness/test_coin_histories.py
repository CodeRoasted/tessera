"""The model of the histories of two authors (`support.coinhistories`): what it lists, and that each history where the
second author's document passes has a limit of ADR-5.2 for its reason."""

from __future__ import annotations

import collections

from support import coinhistories as model

EVERY = [(shape, act) for shape in model.shapes() for act in model.acts(shape)]


def test_the_histories_hold_every_verdict_and_every_limit():
    # refs: ADR-5.2
    outcomes = [model.outcome(shape, act) for shape, act in EVERY]
    assert {each.verdict for each in outcomes} == {"empty", "silent", "told", "refused"}
    assert {each.limit for each in outcomes} == {"", *model.LIMITS}


def test_his_document_passes_by_a_limit_alone():
    # refs: ADR-5.2
    unnamed = [(shape, act) for shape, act in EVERY for each in [model.outcome(shape, act)]
               if each.doc and each.doc.author == model.HIS and each.verdict in ("silent", "told") and not each.limit]
    assert unnamed == []


def test_her_document_is_refused_only_where_her_squash_erased_its_title():
    # refs: AC-draft-753603-2
    refused = collections.Counter((shape.squashed, act.she, shape.landing) for shape, act in EVERY
                                  if model.hers(shape, act).verdict == "refused")
    assert set(refused) == {(True, "retitle", "")}
