from t5 import *
import weave
def rel(w):
    "two drafts validated on two histories, both DEC-1; a reset joins and releases it; each branch validated again"
    zero=w.head("dec"); w.log.clear(); a=dr(w,"a","f","tok801 one"); w.push("a"); b=dr(w,"b","g","tok802 two"); w.push("b"); w.validate("a",commit=False); w.git("r.git","update-ref","refs/tessera/alloc/dec",zero); 
    w.run("b","status"); w.stop("b"); w.validate("b",commit=False)
    w.log.append("# both hold DEC-1"); w.git("a","stash","-qu"); w.git("a","switch","-q","main"); w.button("a","dec","ledger","reset","dec"); w.log.append("ROWS "+w.git("r.git","show","refs/tessera/alloc/dec:entries")+"\nMAP "+w.git("r.git","show","refs/tessera/alloc/dec:map"))
    w.git("a","switch","-q","f"); w.validate("a"); w.git("b","stash","-qu"); w.validate("b"); w.run("a","check"); w.run("b","check"); w.log.append("ROWS "+w.git("r.git","show","refs/tessera/alloc/dec:entries"))
def rel2(w):
    "one draft validated DEC-1 (not landed); a reset with a floor releases? then validated again"
    w.log.clear(); a=dr(w,"a","f","tok801 one"); w.push("a"); w.git("b","fetch","-q"); w.git("b","switch","-qc","f","origin/f"); w.validate("a"); w.delete("dec"); w.git("a","switch","-q","main"); w.button("a","dec","ledger","reset","dec","--floor","5"); w.validate("b"); w.mint("a")
def land_btw(w):
    "a validation raced by its own number landing, twice: number then repaired by the relink printed"
    a=dr(w,"b","f","tok801 one"); r=w.run("b","draft","stop","--plan"); d=re.search(r"^digest (\w+)",r.out,re.M)[1]; w.log.clear()
    weave.held(w,"b",("draft","stop","--digest",d),"push",lambda:(w.hand("a","dec",1),w.land("a"))); w.validate("b"); w.pull("a"); w.run("a","check"); w.run("a","adopt","docs/dec"); w.sh("a","tessr relink DEC-1 docs/dec/"+next((w.root/"a/docs/dec").glob("DEC-001*")).name+" --now"); w.run("a","resolve","DEC-1"); w.run("b","resolve","DEC-1"); w.run("a","check")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="ab",keys=("dec","not"))
