from t24 import *
def wit(w): w.log.append("WITNESS "+repr(w.git("r.git","show","refs/tessera/cleared:counters",check=False))+" start "+w.git("r.git","show","refs/tessera/cleared:start",check=False)[:12]+" FLOOR "+repr(w.git("r.git","show","refs/tessera/floor/DEC:counter",check=False))+" "+repr([l.split("\t")[2]+"@"+l.split("\t")[3][:7] for l in w.git("r.git","show","refs/tessera/floor/DEC:purged",check=False).splitlines()]))
def keepcfg(w): return (w.root/"a/.tessera/registries.toml").read_text()
def decl(w,text,m="declare"): (w.root/"a/.tessera").mkdir(exist_ok=True); (w.root/"a/.tessera/registries.toml").write_text(text); w.land("a",m)
def nodocs(w): shutil.rmtree(w.root/"a/docs/dec",ignore_errors=True)
def without(t): return t[:t.index("[registries.dec]")]+t[t.index("[registries.not]"):]
def purge_(w,text): nodocs(w); decl(w,without(text),"withdraw"); return w.button("a","dec","ledger","purge","dec")
def horizon(w,c): w.run("a","setup","horizon",c); w.land("a","horizon")
def clear_re(w,keep=True):
    t=keepcfg(w); nodocs(w); w.clear("a"); wit(w); decl(w,t if keep else re.sub(r'(?m)^horizon = .*\n','',t),"again"); w.log.append("CONFIG horizon: "+str(re.findall(r"horizon.*",keepcfg(w)))); w.word("a","setup","converge",answer="y")
def at(w,where):
    "DEC-1..3 purged at P; horizon before / at / after P; then two numbers; clear; reinstall; mint"
    t=keepcfg(w); w.file("a","docs/old.md","tok600"); w.land("a","old"); before=w.git("a","rev-parse","HEAD")
    for _ in range(3): w.mint("a")
    r=purge_(w,t); P=re.search(r"setup horizon ([0-9a-f]{40})",r.out)[1]; decl(w,t); w.file("a","docs/o2.md","tok601"); w.land("a","later"); after=w.git("a","rev-parse","HEAD")
    h={"before":before,"at":P,"after":after}[where]; horizon(w,h); w.word("a","setup","converge",answer="y"); w.log.clear(); wit(w); w.mint("a"); w.mint("a"); clear_re(w); w.mint("a")
def before(w): at(w,"before")
def at_(w): at(w,"at")
def after(w): at(w,"after")
def second_mark(w, clear=True):
    "first purge freed; a second Ledger gives 1,2,3; rewound to 2; purged by a, whose mark is 3; then a clear (or none)"
    t=keepcfg(w)
    for _ in range(5): w.mint("a")
    r=purge_(w,t); P=re.search(r"setup horizon ([0-9a-f]{40})",r.out)[1]; decl(w,t); horizon(w,P); t=keepcfg(w); w.word("a","setup","converge",answer="y"); w.log.clear(); w.mint("a"); w.mint("a"); two=w.head("dec"); w.mint("a"); w.rewind("dec",two); purge_(w,t); wit(w); decl(w,t)
    if clear: clear_re(w)
    else: w.word("a","setup","converge",answer="y")
    w.mint("a")
def second_mark_noclear(w): second_mark(w,False)
def third(w):
    "the same, the clear made by a clone whose mark is above, the Ledger standing and rewound"
    t=keepcfg(w)
    for _ in range(5): w.mint("a")
    r=purge_(w,t); P=re.search(r"setup horizon ([0-9a-f]{40})",r.out)[1]; decl(w,t); horizon(w,P); w.word("a","setup","converge",answer="y"); w.log.clear(); w.mint("a"); w.mint("a"); two=w.head("dec"); w.mint("a"); w.rewind("dec",two); clear_re(w); w.mint("a")
def nohorizon(w):
    "reinstalled with the horizon left out of the configuration"
    t=keepcfg(w)
    for _ in range(5): w.mint("a")
    r=purge_(w,t); P=re.search(r"setup horizon ([0-9a-f]{40})",r.out)[1]; decl(w,t); horizon(w,P); w.word("a","setup","converge",answer="y"); w.log.clear(); w.mint("a"); w.mint("a"); clear_re(w,False); w.mint("a")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="a")
