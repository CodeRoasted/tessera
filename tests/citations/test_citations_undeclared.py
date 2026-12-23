"""ADR-4.2, ADR-7.2 (RUL-203.1, RUL-203.3, RUL-210.1): a Registry that declares none of `id_width`, `id_separator` and
`cite_separator` is answered as it was before they existed, byte for byte, but for
the refusal of an argument in another spelling (`COMMANDS`). This test guards: it passes on the build before
the keys, whose answers `tests/fixtures/spelling/undeclared.json` records (main at 0e2b4969), and fails on a build that
changes one.

Placement: the commands and the MCP door on one local fixture that writes every spelling. Determinism: every file and
number is fixed; what differs between two runs of one build, a commit, a digest and the version, is replaced."""

from __future__ import annotations

import json
import re

from support.ids import NAMES, NAMES_FILE, NOTES, config, declared, registry
from support.mcp import Mcp, declare_mcp
from support.world import FIXTURES

FILES = {"notes/0007-seven.md": "# Seven\n\nIt follows NOTE-12.\n",
         "notes/0012-twelve.md": "# NOTE 12: Twelve\n\n## [intro] Intro\n\nText.\n", **NAMES_FILE,
         NOTES: "NOTE-12\n\nNOTE-012\n\nNOTE12\n\nNOTE 12\n\nNOTE 0012\n\nNOTE-12.intro\n\nNOTE-99\n\nNOTE99\n\nNOTE 99\n"}
COMMANDS = (("brief", "NOTE-12"), ("brief", "NOTE-012"), ("resolve", "NOTE-12.intro"), ("status", "notes"), ("status",),
            ("check",), ("fix", "--plan"), ("mint", "notes", "Next"))
"""No argument in another spelling: AC-527 and AC-544 give its refusal a suggestion it does not have today, in a repository
that declares no key too."""
VARIES = re.compile(r'(?<![0-9a-z])[0-9a-f]{12}(?:[0-9a-f]{28})?(?![0-9a-z])|(?<="engine_version":")[^"]*'
                    r'|(?<="engine_version": ")[^"]*')


def answered(world) -> dict[str, list]:
    repo = declared(world, FILES, config(registry("notes", "NOTE", "{n:04}-{title}.md", label=("token", "[{label}] ")),
                                         NAMES), ("notes",))
    held = {}
    for argv in COMMANDS:
        for flags in ((), ("--json",)) if argv[0] != "mint" else ((),):
            result = world.tessr(repo, *argv, *flags)
            held[" ".join((*argv, *flags))] = [result.code, VARIES.sub("*", result.out), VARIES.sub("*", result.err)]
    declare_mcp(world, repo)
    door = Mcp(world, repo)
    try:
        for tool, asked in (("kinds", {}), ("list", {"registry": "notes"}), ("citers", {"address": "NOTE-12"}),
                            ("hint", {"text": "NOTE-12, NOTE12 and NOTE 12"})):
            held[f"mcp {tool}"] = [0, VARIES.sub("*", json.dumps(door.data(tool, asked), sort_keys=True)), ""]
    finally:
        assert door.close() == 0
    return held


def test_a_repository_that_declares_none_of_the_keys_is_answered_as_before(world):
    recorded = json.loads((FIXTURES / "spelling/undeclared.json").read_text("utf-8"))
    found = answered(world)
    assert found.keys() == recorded.keys()
    assert {asked: found[asked] for asked in found if found[asked] != recorded[asked]} == {}
