"""Line coverage per test, across processes: active only when MUTCOV_OUT is set."""
import os, sys
OUT = os.environ.get("MUTCOV_OUT")
if OUT:
    SRC = os.environ["MUTCOV_SRC"]
    KEEP = tuple(SRC + d + "/" for d in ("engine", "foundation", "doors", "config"))
    mon = sys.monitoring
    TOOL = 3
    state = {"test": os.environ.get("MUTCOV_TEST", ""), "fd": None, "pid": None}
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
        os.environ["MUTCOV_TEST"] = test
        if state["pid"] == os.getpid():
            emit(f"T {test}\n")
        mon.restart_events()
    try:
        mon.use_tool_id(TOOL, "mutcov")
        mon.register_callback(TOOL, mon.events.PY_START, start)
        mon.register_callback(TOOL, mon.events.LINE, line)
        mon.set_events(TOOL, mon.events.PY_START)
    except ValueError:
        pass

    import subprocess
    _init = subprocess.Popen.__init__
    def __init__(self, *a, **k):
        if k.get("env") is not None:
            k["env"] = {**k["env"], **{n: os.environ[n] for n in ("MUTCOV_OUT", "MUTCOV_SRC", "MUTCOV_TEST") if n in os.environ}}
        _init(self, *a, **k)
    subprocess.Popen.__init__ = __init__
