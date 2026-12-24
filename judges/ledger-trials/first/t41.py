from t40 import *
def twop(w):
    "dec gives DEC-1..2, its prefix becomes PLN and gives PLN-3; another Registry, not, purged behind a horizon; a clear; both prefixes stay taken"
    t=keepcfg(w); w.mint("a"); w.mint("a"); w.land("a"); t2=t.replace('prefix = "DEC"','prefix = "PLN"\nformer = ["DEC"]') ; w.run("a","registry","prefix","dec","PLN","--plan"); w.run("a","registry","prefix","dec","PLN"); w.land("a","prefix"); w.log.append(re.findall(r"(?s)\[registries.dec\].*?\[registries.dec.storage\]",keepcfg(w))[0]); w.word("a","setup","converge",answer="y"); w.run("a","mint","dec","tok700"); t=keepcfg(w); w.log.append("-----"); r=purge_(w,t); w.log.append("FLOORS "+w.git("r.git","for-each-ref","refs/tessera")); P=re.search(r"setup horizon ([0-9a-f]{40})",r.out)[1]; decl(w,t)
    w.word("a","setup","converge",answer="y"); w.run("a","mint","dec","tok701"); nodocs(w); w.clear("a"); wit(w)
def floors2(w):
    "floors of two prefixes, a horizon between the two purges: only the first is freed"
    t=keepcfg(w); [w.mint("a","not") for _ in range(3)]; nd=w.root/"a/docs/not"; tn=t[:t.index("[registries.not]")]; shutil.rmtree(nd); decl(w,tn,"no not"); r=w.button("a","not","ledger","purge","not"); P=re.search(r"setup horizon ([0-9a-f]{40})",r.out)[1]; decl(w,t); w.file("a","docs/z.md","tok611"); w.land("a","z"); [w.mint("a") for _ in range(4)]; purge_(w,t); decl(w,t); horizon(w,P); t=keepcfg(w); w.word("a","setup","converge",answer="y"); w.log.clear(); w.mint("a"); w.mint("a","not"); clear_re(w); w.mint("a"); w.mint("a","not")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="a")
