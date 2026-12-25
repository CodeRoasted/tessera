import os, json, pytest
from collections import Counter
import test_zz_chain as Z
from test_zz_chain import *
class Stop(Exception): pass
def test_dig(world):
    seed=int(os.environ["SEED"]); want=os.environ.get("WANT","")
    c=Chain(desk(world)); seen,bad=Counter(),[]
    real=Z.judge
    def judge(c,op,old,out,seen,bad,seed,tree="HEAD"):
        n=len(bad); real(c,op,old,out,seen,bad,seed,tree)
        new=[b for b in bad[n:] if want in b[2] or want in ""]
        if new:
            print("BAD",new,"\nPRINTED"); print("\n".join(out)); c.h.must("branch","-f","OLD",old)
            print(c.h.must("log","--graph","--format=%h %s","HEAD","OLD"))
            f=new[0][3]
            for rev in c.h.must("rev-list","--reverse","--topo-order","HEAD","OLD","^zero").split():
                print("==",c.h.must("log","-1","--format=%h %s",rev)); print("   items:", " / ".join(l.split()[2] for l in c.h.must("show",rev+":"+DEC_1).split("\n") if l.startswith("- ")))
                sub=c.h.must("log","-1","--format=%s",rev)
                print("   ", [l for l in c.h.git("show",rev+":"+f).stdout.split("\n") if "DEC-1" in l])
            print("TWIN NOW",[l for l in (c.t/f).read_text().split("\n") if "DEC-1" in l]); print("TWIN OLD",[l for l in c.h.must("log","-g","--format=%H","-1",cwd=c.t).split()] )
            c.h.must("branch","-f","OLD",old)
            t=next((x for x in c.h.must("log","-g","--format=%H",cwd=c.t).split() if c.h.must("log","-1","--format=%s",x,cwd=c.t)==c.h.must("log","-1","--format=%s","OLD") ),None)
            print("TWIN O", [l for l in c.h.must("show",t+":"+f,cwd=c.t).split("\n") if "DEC-1" in l])
            print("blame O"); print(c.h.must("blame","-s","OLD","--",f)); print("blame twin O"); print(c.h.must("blame","-s",t,"--",f,cwd=c.t)); 
            for x in ("OLD",):
                r=c.h.tessr("check","--tree",tree,"--was",x); print("TOLD",r.out,r.err)
            print(c.h.must("log","--format=%h %s","-8",cwd=c.t))
            raise Stop
    Z.judge=judge
    try: history(c,seed,seen,bad)
    except Stop: pass
    finally: Z.judge=real
