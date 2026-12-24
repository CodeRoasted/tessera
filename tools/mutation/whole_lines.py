"""Which lines of the package each test runs, in every process it starts: the raw hits that whole_map.py reads.

To take the hits of the suite, on a private copy of the campaign's commit (whole_report.py says which):
1. copy whole_lines.py and whole_lines_plugin.py into the site-packages of the Python that runs the tests, and beside
   them a file `whole_lines.pth` of this one line, so that every process a test starts is followed too:
       import os; os.environ.get('WHOLE_LINES_OUT') and __import__('whole_lines')
2. in the copy, with an empty directory HITS:
       WHOLE_LINES_OUT=HITS WHOLE_LINES_SRC=$PWD/src/tessr/ python3 -m pytest -n 4 --dist worksteal -m "not slow" \\
         -p no:cacheprovider -p whole_lines_plugin -q -o tmp_path_retention_policy=none
   HITS then holds a file for each process (`T <test>`, then `<file>:<line>` once for each line that test ran), `times`
   and `failed`. It takes 4 processors about 5 hours. A run cut in two parts takes the same HITS; the
   tests that failed in the first are given to `whole_map.py build` with `--failed-first`.
3. whole_map.py: `share`, then `build`.

It does nothing unless WHOLE_LINES_OUT is set. A process that a test starts with an `env` of its own gets the names too.
"""

import os
import sys

OUT = os.environ.get("WHOLE_LINES_OUT")
if OUT:
    SRC = os.environ["WHOLE_LINES_SRC"]
    KEEP = tuple(SRC + d + "/" for d in ("engine","foundation","doors","config","citations","registries","recovery","migrations","documents","kb"))
    mon = sys.monitoring
    TOOL = 3
    state = {"test": os.environ.get("WHOLE_LINES_TEST", ""), "fd": None, "pid": None}
    def emit(text):
        pid = os.getpid()
        if state["pid"] != pid:
            state["fd"] = os.open(f"{OUT}/{pid}", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            state["pid"] = pid
            os.write(state["fd"], f"T {state['test']}\n".encode())
        try:
            os.write(state["fd"], text.encode())
        except OSError:
            state["pid"] = None
    def start(code, offset):
        if code.co_filename.startswith(KEEP) and not code.co_filename.endswith("unicode15.py"):
            mon.set_local_events(TOOL, code, mon.events.LINE)
        return mon.DISABLE
    def line(code, number):
        emit(f"{code.co_filename[len(SRC):]}:{number}\n")
        return mon.DISABLE
    def switch(test):
        state["test"] = test
        os.environ["WHOLE_LINES_TEST"] = test
        if state["pid"] == os.getpid():
            emit(f"T {test}\n")
        mon.restart_events()
    try:
        mon.use_tool_id(TOOL, "whole_lines")
        mon.register_callback(TOOL, mon.events.PY_START, start)
        mon.register_callback(TOOL, mon.events.LINE, line)
        mon.set_events(TOOL, mon.events.PY_START)
    except ValueError:
        pass

    import subprocess
    _init = subprocess.Popen.__init__
    def __init__(self, *a, **k):
        if k.get("env") is not None:
            k["env"] = {**k["env"], **{n: os.environ[n] for n in ("WHOLE_LINES_OUT", "WHOLE_LINES_SRC", "WHOLE_LINES_TEST") if n in os.environ}}
        _init(self, *a, **k)
    subprocess.Popen.__init__ = __init__
