"""A Ledger write that lands and that another clone builds upon before its read-back (ADR-2.2, *Never twice*).

`superseding` gives a `tessr` process the environment that makes its engine, in the clone `victim` alone, run a
command of another clone right after its first push of the Ledger `registry` lands, a reset's included, and before that
push's read-back:
the other clone fetches the commit the push landed and writes its own on top of it, so the head read back descends
from the commit the victim built. The engine records the commit it pushed in `landed`, and nothing when its push did
not land, so a test proves the injection happened before it reads what followed."""

from __future__ import annotations

import json
from pathlib import Path

from support.world import SRC, path_first, write_sitecustomize

SUPERSEDE_ENV = "TESSR_TEST_SUPERSEDE"

SHIM = """
if "tessr.engine.engine" in _sys.orig_argv and _os.environ.get(%(env)r):
    import json as _json
    import subprocess as _subprocess
    _plan = _json.loads(_os.environ[%(env)r])
    if _os.path.samefile(_sys.orig_argv[_sys.orig_argv.index("--repo") + 1], _plan["victim"]):
        import tessr.recovery.reset as _reset
        import tessr.registries.allocator as _allocator
        from tessr.registries.ledger import ledger_ref as _ledger_ref

        def _landed(commit, pushed):
            if _os.path.exists(_plan["landed"]):
                return
            with open(_plan["landed"], "w", encoding="utf-8") as _file:
                _file.write(commit if pushed.returncode == 0 else "")
            if pushed.returncode != 0:
                return
            _rival = {name: value for name, value in _os.environ.items() if name != %(env)r}
            for _argv in [*_plan["before"], [_sys.executable, "-m", "tessr", *_plan["argv"]]]:
                _ran = _subprocess.run(_argv, cwd=_plan["rival"], env=_rival, capture_output=True, timeout=120)
                if _ran.returncode != 0:
                    raise AssertionError(f"the other clone's {_argv}: exit {_ran.returncode}: {_ran.stderr!r}")

        _push = _allocator.Allocator.push

        def _superseded(self, commit, registry, expected):
            pushed = _push(self, commit, registry, expected)
            if registry == _plan["registry"]:
                _landed(commit, pushed)
            return pushed

        _allocator.Allocator.push = _superseded
        _reset_push = _reset.Reset.push

        def _reset_superseded(self, commit, old, alloc, created):
            pushed = _reset_push(self, commit, old, alloc, created)
            if alloc == _ledger_ref(_plan["registry"]):
                _landed(commit, pushed)
            return pushed

        _reset.Reset.push = _reset_superseded
"""


def superseding(directory: Path, victim: Path, registry: str, rival: Path, *argv: str,
                before: tuple[tuple[str, ...], ...] = ()) -> tuple[dict[str, str], Path]:
    """The environment of a `tessr` command run in `victim` whose engine, after its first push of the Ledger
    `registry` lands, a write of that Ledger or a reset of it, runs each command of `before` (a whole command line, in
    `rival`) then `tessr <argv>` in `rival` before it reads the ref back; and the file in which that engine records the
    commit its push landed. The victim's engine must not be running yet, so it starts with this environment."""
    landed = directory / "landed"
    write_sitecustomize(directory, SHIM % {"env": SUPERSEDE_ENV})
    plan = {"victim": str(victim), "registry": registry, "rival": str(rival), "before": [list(item) for item in before],
            "argv": list(argv), "landed": str(landed)}
    return {"PYTHONPATH": path_first(directory, str(SRC)), SUPERSEDE_ENV: json.dumps(plan)}, landed
