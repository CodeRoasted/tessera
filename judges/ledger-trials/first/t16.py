from t15 import *
def L1c(w):
    "L1 with a citation of the first draft in b's tree"
    part(w); a=dr(w,"a","f","Decision"); w.validate("a"); b=dr(w,"b","g","Decision"); retitle(w,"b",b,"tok802 shard"); w.file("b","docs/note.md","tok805",f"\nSee {b}.\n"); w.commit("b"); w.log.clear()
    w.run("b","mint","dec","tok802 shard","--provisional"); next((w.root/"b/docs/dec").glob(f"{b}*")).unlink(); w.validate("b"); w.run("b","sync"); w.run("b","fix"); w.log.append("NOTE "+(w.root/"b/docs/note.md").read_text()); w.run("b","check")
def bak(w):
    "backup advice: system fetch in a clone that was not put back"
    w.mint("a"); w.run("b","system","fetch"); one=w.head("dec"); w.mint("a"); w.run("b","system","fetch"); w.rewind("dec",one); w.log.clear(); w.run("b","system","fetch"); 
    m=re.search(r"git push[^;\n]*",w.log[-1]); w.sh("b",m[0]); w.mint("b")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="abc")
