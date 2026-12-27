"""The first request of an engine is answered whatever its background build does (ADR-22.2.4). The build that `hint`
starts reads every document and pauses while a prompt is answered; a prompt that waits for a document the paused build
holds would wait for ever.

The interleaving is forced in the engine by `HELD`: the prompt that starts the build goes on once the build has reached
its first pause, and the build leaves that pause once `prompts` prompts have entered. Each of the two holds ends by itself
after `HOLD_SECONDS`, so an engine that starts no build, or pauses nowhere, is only slower."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import pytest

from support.mcp import Mcp
from support.unfetched import CONFIG, LEXICON, NAMES, declared, land, never_fetched, ok, published, pulled
from support.world import SRC, alive, path_first, within, write_lf, write_sitecustomize

BOUND = 20.0
"""The seconds one answer may take, the engine's start and both holds included; the hang it catches has no end."""
HOLD_SECONDS = 4.0
HELD = """import sys
if "tessr.engine.engine" in sys.orig_argv:
    import pathlib, threading
    import tessr.engine.service as service
    kind, paused, lock, entered = service.Service, threading.Event(), threading.Condition(), []
    start, pause, read = kind._build_hint, kind._after_prompts, kind.hint

    def _build_hint(self, *given):
        start(self, *given)
        paused.wait({hold!r})

    def _after_prompts(self):
        if not paused.is_set():
            pathlib.Path({mark!r}).write_text("paused")
            paused.set()
            with lock:
                lock.wait_for(lambda: len(entered) >= {prompts}, {hold!r})
        pause(self)

    def judged(self, *given, **named):
        if getattr(prompting, "on", False):
            with lock:
                entered.append(1)
                lock.notify_all()
        return judge(self, *given, **named)

    def hint(self, *given):
        prompting.on = True
        try:
            return read(self, *given)
        finally:
            prompting.on = False

    judge, prompting = kind.judged, threading.local()
    kind._build_hint, kind._after_prompts, kind.hint, kind.judged = _build_hint, _after_prompts, hint, judged
"""
PROMPT = {"text": "What do Keel and DOC-1 say?"}
FIRST = {
    "hint": ("hint", PROMPT), "kinds": ("kinds", {}), "check": ("check", {}), "find": ("find", {"words": "Quay"}),
    "find-the-plan": ("find", {"plan": True}), "list": ("list", {"registry": "aaa"}), "brief": ("brief", {"address": "DOC-1"}),
    "brief-a-name": ("brief", {"address": "Keel"}), "resolve": ("resolve", {"address": "DOC-1"}),
    "cites": ("cites", {"address": "DOC-1"}), "citers": ("citers", {"address": "DOC-2"}),
}


class Held:
    """A clone whose engine is held as `HELD` says."""

    def __init__(self, world, tmp_path: Path, clone: Path, prompts: int):
        self.world, self.clone, self.mark = world, clone, tmp_path / "paused"
        write_sitecustomize(tmp_path / "held", HELD.format(hold=HOLD_SECONDS, mark=str(self.mark), prompts=prompts))
        self.env = {"PYTHONPATH": path_first(tmp_path / "held", str(SRC))}
        self.doors: list[Mcp] = []

    def door(self) -> Mcp:
        self.doors.append(Mcp(self.world, self.clone, env=self.env))
        return self.doors[-1]

    def ask(self, door: Mcp, tool: str, arguments: dict) -> dict:
        return within(lambda: door.tool(tool, arguments), f"answer to {tool} {json.dumps(arguments)}", BOUND)

    def asked_until_paused(self, door: Mcp) -> None:
        """The prompt again until one has met a build in its pause, the premise: none starts one before the session's fetch
        has answered (ADR-22.2.5). Each is answered."""
        until = time.monotonic() + BOUND
        while not self.mark.exists():
            assert time.monotonic() < until, f"no prompt met a build in its pause for {BOUND:g} s"
            self.ask(door, "hint", PROMPT)
            time.sleep(0.01)


@contextmanager
def held(world, tmp_path: Path, clone: Path, prompts: int = 1):
    """`Held`, its doors closed and its engine ended: one that a hang keeps alive is killed, and fails the test."""
    ok(world.tessr(clone, "system", "engine", "stop"))
    scene = Held(world, tmp_path, clone, prompts)
    answered = False
    try:
        yield scene
        answered = True
    finally:
        endpoint = clone / ".git/tessera/engine.json"
        pid = json.loads(endpoint.read_text("utf-8"))["pid"] if endpoint.is_file() else None
        if not answered:
            for door in scene.doors:
                door.proc.kill()
            if pid is not None and alive(pid):
                os.kill(pid, signal.SIGTERM if os.name == "nt" else signal.SIGKILL)
    for door in scene.doors:
        assert door.close() == 0
    try:
        ended = world.tessr(clone, "system", "engine", "stop")
        assert ended.code == 0, ended.out + ended.err
        until = time.monotonic() + BOUND
        while alive(pid):
            assert time.monotonic() < until, f"the engine {pid} still runs {BOUND:g} s after its stop"
            time.sleep(0.01)
    except (AssertionError, subprocess.TimeoutExpired):
        os.kill(pid, signal.SIGTERM if os.name == "nt" else signal.SIGKILL)
        raise


def declared_here(world) -> Path:
    """A clone that fetched its Ledgers and took by a pull `specs` and `aaa`, which nobody converged: no number landed
    after them, so the Global registry's names are read from the files, by the build that `hint` starts."""
    clone = never_fetched(world, published(world))
    ok(world.tessr(clone, "system", "fetch"))
    colleague = world.root / "first"
    write_lf(colleague / CONFIG, (colleague / CONFIG).read_text("utf-8") + declared("specs", "SPEC") + NAMES)
    write_lf(colleague / "docs/lexicon.md", LEXICON.replace("| Id ", "").replace("|---|---|---|---|", "|---|---|---|")
             + "| Keel | | A part. |\n")
    land(world, colleague, "two registries more, not converged")
    world.git(clone, "pull", "-q")
    return clone


SCENES = {"left-by-a-pull": lambda world, tmp_path: pulled(world, tmp_path), "not-converged": lambda world, _: declared_here(world)}


@pytest.mark.parametrize("scene", SCENES)
@pytest.mark.parametrize("first", FIRST)
def test_the_first_request_is_answered_and_a_prompt_after_it(world, tmp_path, scene, first):
    # refs: AC-560, ADR-22.2.4, ADR-22.2.5
    clone = SCENES[scene](world, tmp_path)
    with held(world, tmp_path, clone) as engine:
        door = engine.door()
        engine.ask(door, *FIRST[first])
        if (scene, first) == ("not-converged", "hint"):
            engine.asked_until_paused(door)
        engine.ask(door, "hint", PROMPT)


def test_a_prompt_that_meets_the_paused_build_is_answered(world, tmp_path):
    # refs: ADR-22.2.4
    """Two doors: the second prompt is sent once the build that the first started has paused, and the build goes on once
    the second has entered."""
    clone = declared_here(world)
    with held(world, tmp_path, clone, prompts=2) as engine:
        one, two = engine.door(), engine.door()
        engine.ask(one, "resolve", {"address": "DOC-1"})  # which waits for the session's fetch: no prompt starts a build before
        one.post("first", "tools/call", {"name": "hint", "arguments": PROMPT})
        within(lambda: wait_for(engine.mark), "pause of the build, the premise", BOUND)
        engine.ask(two, "hint", PROMPT)
        within(lambda: one.reply("first"), "answer to the first prompt", BOUND)


def wait_for(path: Path) -> None:
    while not path.exists():
        time.sleep(0.01)
