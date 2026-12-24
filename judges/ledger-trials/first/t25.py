from t20 import *
def s1(w):
    "N2 by reads and in other clones: check, resolve, sync of an honest DEC-2 in a clone that lacks S; and after S's clone released nothing"
    w.mint("a"); pid=dr(w,"b","f","tok901 one"); w.push("b"); w.validate("b"); w.push("b"); two_=w.head("dec"); w.mint("c"); w.purge("c"); w.git("c","push","-q","origin",f"{two_}:refs/tessera/alloc/dec"); w.redeclare("c"); w.log.clear()
    w.run("b","system","fetch"); w.run("b","check"); w.run("b","resolve","DEC-2"); w.git("b","fetch","-q","origin"); w.git("b","merge","-q","--no-edit","origin/main"); w.run("b","sync"); w.run("b","check"); w.land("b"); w.run("b","sync"); rows(w,"end")
def s2(w):
    "a reset with the retained map: a draft branch validated after a purge undone by the PRINTED way, in a clone that lacks the deleted head"
    w.mint("a"); pid=dr(w,"b","f","tok901 one"); w.push("b"); w.validate("b",commit=False); w.git("b","stash","-qu"); two_=w.head("dec"); w.mint("c"); w.rewind("dec",two_); r=w.purge("c"); w.redeclare("c"); m=re.search(r"(tessr ledger reset dec --plan --include \w+ --floor \d+)",r.out); x=w.sh("c",m[1]); d=re.findall(r"^digest (\w+)",x.out,re.M)
    a=m[1].split()[1:]; a.remove("--plan"); w.run("c",*a,"--confirm","dec","--digest",d[-1]); w.log.clear(); w.validate("b"); rows(w,"end")
def s3(w):
    "clear: honest DEC-2 of b, S given to c only, cleared, undone by the older head"
    w.mint("a"); w.land("a"); pid=dr(w,"b","f","tok901 one"); w.push("b"); w.validate("b",commit=False); w.git("b","stash","-qu"); two_=w.head("dec"); w.mint("c"); w.clear("c"); w.git("c","push","-q","origin",f"{two_}:refs/tessera/alloc/dec"); w.redeclare("c"); w.log.clear(); w.validate("b"); rows(w,"end")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="abc")
