"""ADR-5.2: every git process Tessera starts is told to read no replace ref (`GIT_NO_REPLACE_OBJECTS`), whatever the
user's own environment says of it. Git itself reports it, by its trace: each process names its arguments and, of the
variables `GIT_TRACE2_ENV_VARS` lists, those it was given, which holds on Windows too. A process that reads an object
view is told nothing: git finds no ref there, whatever refs the clone has (ADR-29.2.5). Every remote is a local bare repository."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.ledgerlanded import REGISTRIES, configured, intact, land, write_lf
from support.view import ok

VARIABLE = "GIT_NO_REPLACE_OBJECTS"
TABLE = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]


def started(log: Path) -> list[tuple[list[str], dict[str, str]]]:
    """The arguments of each git process `log` traces, those that git started itself aside, and what it was given of
    `VARIABLE` and `GIT_DIR`."""
    calls: dict[str, list[str]] = {}
    given: dict[str, dict[str, str]] = {}
    for line in log.read_text("utf-8").splitlines():
        event = json.loads(line)
        if "/" in event["sid"]:
            continue
        if event["event"] == "start":
            calls[event["sid"]] = event["argv"][1:]
        elif event["event"] == "def_param" and event["param"] in (VARIABLE, "GIT_DIR"):
            given.setdefault(event["sid"], {})[event["param"]] = event["value"]
    return [(argv, given.get(sid, {})) for sid, argv in calls.items()]


@pytest.mark.parametrize("own", [None, "1", "0"], ids=["unset", "one", "zero"])
def test_every_git_process_is_told_to_read_no_replace_ref(world, own):
    # refs: ADR-5.2
    remote, a = intact(world)
    ok(world.tessr(a, "system", "engine", "stop"), "the engine started without the trace")
    log = world.root / "trace.jsonl"
    env = {"GIT_TRACE2_EVENT": str(log), "GIT_TRACE2_ENV_VARS": f"{VARIABLE},GIT_DIR", **({VARIABLE: own} if own is not None else {})}
    assert VARIABLE not in world.env, "the premise: the harness sets none"
    write_lf(a / ".git/other", "Another text.\n")
    world.git(a, "replace", "HEAD:.tessera/registries.toml", world.git(a, "hash-object", "-w", ".git/other"))
    views = a / ".git/tessera/view"
    found, viewed = {}, set()

    def seen_in_a_view(given: dict[str, str]) -> bool:
        if Path(given.get("GIT_DIR", "/")).parent != views:
            return False
        view = Path(given["GIT_DIR"])
        refs = [path for path in (view / "refs").rglob("*") if path.is_file()]
        assert (view / "HEAD").is_file() and not refs and not (view / "packed-refs").exists(), f"the view has refs: {refs}"
        viewed.add(view)
        return True

    def run(*argv: str):
        write_lf(log, "")
        result = ok(world.tessr(a, *argv, env=env), " ".join(argv))
        calls = started(log)
        bare = [" ".join(args) for args, given in calls if not given.get(VARIABLE) and not seen_in_a_view(given)]
        if bare or not calls:
            found[" ".join(argv[:3])] = bare or "no git process seen"
        return result

    run("mint", "adr", "Five")
    run("check")
    write_lf(a / "docs/adr/loose.md", "# Loose\n")
    run("adopt", "docs/adr/loose.md")
    run("sync")
    run("brief", "DOC-1")
    for path in (a / "docs/adr").glob("*.md"):
        path.unlink()
    land(world, a, "adr is removed", configured(a, TABLE, ""))
    plan = run("ledger", "purge", "adr", "--plan", "--json").json()
    run("ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"])
    assert not found, json.dumps(found, indent=1)
    assert viewed, "the premise: a git reads an object view"
