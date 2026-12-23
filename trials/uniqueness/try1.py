import sys; from lib import *
S=Path("/tmp/claude-0/s/771064769876/scratchpad")
w=World(S/"t1",S/sys.argv[1]/"src")
w.t("a","mint","dec",w.title()); w.kill_at("a",0); w.t("a","mint","dec",w.title()); print("\n".join(w.steps("a")));w.unfault("a")
w.git("a","switch","-qc","f"); w.t("a","draft","start"); w.t("a","mint","dec",w.title()); w.t("a","mint","not",w.title()); r=w.t("a","draft","stop","--plan"); print(r); 
w.t("b","mint","dec",w.title())
print("\n".join(w.log)); print(w.twice(), w.ledger("dec")); print(w.git("r.git","show","refs/tessera/alloc/dec:rows",check=False)); w.close()
