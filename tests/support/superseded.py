"""A Ledger write that lands and that another clone builds upon before its read-back (ADR-2.2, *Never twice*).

`superseding` gives a `tessr` process the environment that makes its engine, in the clone `victim` alone, run a
command of another clone right after its first push of the Ledger `registry` lands, and before that push's read-back:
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
        import tessr.registries.allocator as _allocator
        _push = _allocator.Allocator.push

        def _superseded(self, commit, registry, expected):
            pushed = _push(self, commit, registry, expected)
            if registry == _plan["registry"] and not _os.path.exists(_plan["landed"]):
                with open(_plan["landed"], "w", encoding="utf-8") as _file:
                    _file.write(commit if pushed.returncode == 0 else "")
                if pushed.returncode == 0:
                    _rival = {name: value for name, value in _os.environ.items() if name != %(env)r}
                    _ran = _subprocess.run([_sys.executable, "-m", "tessr", *_plan["argv"]], cwd=_plan["rival"],
                                           env=_rival, capture_output=True, timeout=120)
                    if _ran.returncode != 0:
                        raise AssertionError(f"the other clone's write: exit {_ran.returncode}: {_ran.stderr!r}")
            return pushed

        _allocator.Allocator.push = _superseded
"""


def superseding(directory: Path, victim: Path, registry: str, rival: Path, *argv: str) -> tuple[dict[str, str], Path]:
    """The environment of a `tessr` command run in `victim` whose engine, after its first push of the Ledger
    `registry` lands, runs `tessr <argv>` in `rival` before it reads the ref back; and the file in which that engine
    records the commit its push landed. The victim's engine must not be running yet, so it starts with this
    environment."""
    landed = directory / "landed"
    write_sitecustomize(directory, SHIM % {"env": SUPERSEDE_ENV})
    plan = {"victim": str(victim), "registry": registry, "rival": str(rival), "argv": list(argv), "landed": str(landed)}
    return {"PYTHONPATH": path_first(directory, str(SRC)), SUPERSEDE_ENV: json.dumps(plan)}, landed
