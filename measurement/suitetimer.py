"""Instrument: per test phases, per fixture setups, sleeps in the test process. One JSONL per process, no product change."""
import json, os, time, threading, pytest
OUT=os.environ.get("SUITETIMER_OUT")
_f=None
def w(**k):
    global _f
    if not OUT: return
    if _f is None: _f=open(f"{OUT}/{os.environ.get('PYTEST_XDIST_WORKER','main')}-{os.getpid()}.jsonl","a",buffering=1)
    _f.write(json.dumps(k)+"\n")
_cur=[None]; _slept=[0.0]
_sleep=time.sleep
def sleep(s):
    if threading.current_thread() is threading.main_thread(): _slept[0]+=s
    _sleep(s)
time.sleep=sleep
@pytest.hookimpl(wrapper=True)
def pytest_collection(session):
    t=time.monotonic(); r=yield; w(k="collect",s=time.monotonic()-t,n=len(session.items)); return r
@pytest.hookimpl(wrapper=True)
def pytest_fixture_setup(fixturedef,request):
    t=time.monotonic()
    try: return (yield)
    finally: w(k="fix",name=fixturedef.argname,base=fixturedef.baseid,scope=fixturedef.scope,s=time.monotonic()-t,test=request.node.nodeid if fixturedef.scope=="function" else _cur[0])
@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item,nextitem):
    _cur[0]=item.nodeid; _slept[0]=0; t=time.time()
    r=yield
    w(k="test",id=item.nodeid,t0=t,t1=time.time(),slept=_slept[0]); return r
def pytest_runtest_logreport(report):
    if not os.environ.get("PYTEST_XDIST_WORKER") and not hasattr(report,"node"): pass
    if hasattr(report,"node"): return
    w(k="phase",id=report.nodeid,when=report.when,s=report.duration,o=report.outcome)
