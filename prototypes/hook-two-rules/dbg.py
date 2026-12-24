import sys; from pathlib import Path
from lib import *
if __name__=="__main__":
    import tessr.citations.check as C
    svc=Service(Path(sys.argv[1])); svc.begin_operation()
    g=C.given_before
    def gb(*a,**k):
        o=g(*a,**k); print("BASE", sorted(map(str,o or []))[:40]); return o
    C.given_before=gb
    for t,ch in (("HEAD",False),("staged",False),("staged",True)):
        o=svc.check(t,ch,None); print(t,ch,[(e["code"],e["location"]) for e in o["errors"] if "UNBOUND" in e["code"]])
