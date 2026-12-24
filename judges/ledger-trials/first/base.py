import sys,re,os,shutil,subprocess
sys.dont_write_bytecode=True
sys.path.insert(0,'/home/user/wt/p5a/trials/uniqueness')
from pathlib import Path
import lib, truth
from lib import World, config
SRC=os.environ.get('SRC','/home/user/wt/p5j/src')
OLD='main' in SRC
def W(name,**k):
    root=Path('/dev/shm/p5-judge/a/x')/f"w-{name}-{os.getpid()}"
    return World(root,SRC,**k)
def show(w,frm=0): print("\n".join(w.log[frm:]))
def run(f,**k):
    w=W(f.__name__,**k); w.log.clear()
    print("=====",f.__name__,"OLD" if OLD else "NEW")
    try: f(w)
    except Exception as e: import traceback; traceback.print_exc()
    show(w); w.stop(); bad,_=truth.judge(w); print("JUDGE",bad, w.limits, w.hits); w.close()
