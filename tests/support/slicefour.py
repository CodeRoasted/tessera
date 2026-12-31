"""The mark of a test that holds what the fourth slice of the title rule takes out (ADR-6.2): form steps and rooted forms."""

from __future__ import annotations

import pytest

from tessr.citations import identity

until_slice_4 = pytest.mark.xfail(
    hasattr(identity, "_is_form_step"), strict=True, raises=AssertionError,
    reason="slice 4 of the title rule: the test holds a form step's wording or a rooted text, which that slice takes out")
"""It holds while the code of form steps is there. The day it goes, the test runs with no mark, red: it is then removed or
written again."""
