from t20 import *
def reg(w):
    "a Registry withdrawn and declared again while b only mints"
    w.mint("a"); w.run("b","system","fetch"); w.undeclare("a","dec"); w.mint("b","not"); w.redeclare("a"); w.log.clear(); w.mint("b","dec"); w.sh("b","git push origin main && tessr setup converge && tessr mint dec tok800"); w.run("b","system","fetch"); w.mint("b","dec")
def new(w):
    "a Registry declared by a and landed; b has it by pull of a branch only; an ordinary mint"
    pass
if __name__=="__main__": run(reg,clones="ab")
