from t5 import *
def p2c(w):
    part(w); w.log.clear(); a=dr(w,"a","f","Decision"); w.validate("a"); f=next((w.root/"a/docs/dec").glob("DEC-001*")); b=dr(w,"b","g","Decision"); retitle(w,"b",b,"tok802 shard"); w.validate("b"); w.run("b","resolve","DEC-1"); w.run("a","resolve","DEC-1")
for f in sys.argv[1:]: run(globals()[f],clones="ab",keys=("dec","not","wip"))
