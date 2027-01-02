"""Every command that gives a name, or says whose a file is, asks the one function (ADR-5.2; AC-draft-495df9-2, *One door*)."""

from __future__ import annotations

import contextlib
import sys

import pytest

from support import whose
from support.exchanged import Names, at, new_text
from support.filenames import landed
from tessr.engine.service import MintRequest
from tessr.foundation.errors import TesseraError


COMMANDS = {
    "check": lambda names: names.service.check("staged", False, None),
    "sync": lambda names: names.service.sync(),
    "adopt": lambda names: names.service.adopt([at("old")], True),
    "adopt the folder": lambda names: names.service.adopt(["docs/adr"], True),
    "relink": lambda names: names.service.relink("DEC-6", at("old")),
    "mint": lambda names: names.service.mint_plan(MintRequest("adr", "Arrivals", provisional=False, plan=True)),
    "registry move": lambda names: names.service.move("adr", None, "{n}-{title}.md", True)}


@pytest.mark.parametrize("command", COMMANDS)
def test_each_command_asks_the_one_function(world, monkeypatch, command):
    # refs: AC-draft-495df9-2
    names = Names(world)
    landed(names, lambda: names.renamed([("old", "cache")]))
    names.git("checkout", "-q", "main")
    names.holds({"old": new_text("Arrivals")})
    asked, one = [], whose.core().whose

    def told(*args, **options):
        asked.append(args)
        return one(*args, **options)
    for module in [module for name, module in sys.modules.items() if name.startswith("tessr.")]:
        for name, held in list(vars(module).items()):
            if held is one:
                monkeypatch.setattr(module, name, told)
    with contextlib.suppress(TesseraError):  # refused or not, it asked
        COMMANDS[command](names)
    assert asked, f"{command} answers of {at('old')} by itself"
