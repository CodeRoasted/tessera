"""tools/suite.py, the landing suite's script, imported for its tests (tests/harness/test_suite_selection.py,
tests/harness/test_reads.py)."""

from __future__ import annotations

import importlib.util
import sys
import types

from support.world import REPO

NAME = "tools_suite"


def landing_suite() -> types.ModuleType:
    """tools/suite.py, imported once under a name of its own, kept in `sys.modules` as its dataclasses need."""
    if NAME not in sys.modules:
        spec = importlib.util.spec_from_file_location(NAME, REPO / "tools" / "suite.py")
        sys.modules[NAME] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[NAME])
    return sys.modules[NAME]
