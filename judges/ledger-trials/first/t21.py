from t20 import *
def back(w,c,r,end="purge"):
    "follow the printed way back in clone c, redeclared"
    m=re.search(r"if this %s was a mistake: (.*)"%end,r.out); line=m[1]; w.log.append("PRINTED "+line)
    cmd=line.split("in a clone that holds this Ledger: ")[-1] if end=="purge" else line
    x=w.sh(c,cmd)
    for _ in range(4):
        d=re.findall(r"^digest (\w+)",x.out,re.M); n=[l for l in x.nexts]
        if d and "nothing to reset" not in x.out:
            a=[y for y in re.findall(r"tessr (ledger reset [^&;\n]*)",cmd)[-1].split() if y!="--plan"]; x=w.run(c,*a,"--confirm",a[2],"--digest",d[-1]); w.log.append("REFS "+w.git("r.git","for-each-ref","--format=%(objectname:short) %(refname)","refs/tessera")); return x
        g=[l for l in n if "git push" in l]
        if g: x=w.sh(c,g[0][g[0].index("git push"):]); w.log.append("REFS "+w.git("r.git","for-each-ref","--format=%(objectname:short) %(refname)","refs/tessera")); return x
        if not n: return x
        cmd=n[-1]; x=w.sh(c,cmd[re.search(r"(git|tessr) ",cmd).start():])
def rewound_purge(w):
    "rewound remote, purge, way back as printed, idle a then b mint, honest numbers"
    w.mint("a"); w.mint("a"); two_=w.head("dec"); w.mint("b"); w.rewind("dec",two_); w.log.clear(); r=w.purge("b"); w.redeclare("b"); back(w,"b",r); w.mint("a"); w.mint("b"); w.run("a","check"); w.run("b","check"); rows(w,"end")
def two_purges(w):
    w.mint("a"); w.mint("a"); w.mint("b"); r=w.purge("b"); w.redeclare("b"); back(w,"b",r); w.mint("a"); w.facts.pop("config"); w.pull("a"); w.log.clear(); r=w.purge("a"); w.redeclare("a"); back(w,"a",r); w.mint("b"); w.mint("a"); rows(w,"end")
def two_purges_apart(w):
    "a purge, a new ledger, a second purge; the way back of the second, then of the first"
    w.mint("a"); w.mint("a"); r1=w.purge("a"); w.redeclare("a"); w.word("a","setup","converge",answer="y"); w.mint("a"); w.facts.pop("config"); w.commit("a"); w.log.clear(); r2=w.purge("a"); w.redeclare("a"); back(w,"a",r2); rows(w,"2nd back"); back(w,"a",r1); rows(w,"1st back"); w.mint("b"); w.mint("a"); rows(w,"end")
def clear_back(w):
    w.mint("a"); w.mint("a"); two_=w.head("dec"); w.mint("b"); w.rewind("dec",two_); w.log.clear(); r=w.clear("b"); back(w,"b",r,"clear"); w.mint("a"); w.pull("b"); w.mint("b"); rows(w,"end")
def pub_back(w):
    "after a publication from Local mode: purge on the remote, way back; and a local purge's way back after publication"
    w.mint("a"); w.mint("a"); p=w.root/"a/.tessera/registries.toml"; w.commit("a"); p.write_text(config(w.keys)); w.commit("a"); w.git("a","push","-q","origin","main"); w.local=False; w.run("a","setup","converge"); w.clone("b"); w.mint("b"); w.log.clear(); r=w.purge("a"); w.redeclare("a"); back(w,"a",r); w.mint("b"); w.mint("a"); rows(w,"end")
def pub_back2(w):
    w.mint("a"); w.mint("a"); w.commit("a"); p=w.root/"a/.tessera/registries.toml"; p.write_text(config(["not"],None)); shutil.rmtree(w.root/"a/docs/dec"); w.commit("a"); r=w.button("a","dec","ledger","purge","dec"); p.write_text(config(w.keys)); w.commit("a"); w.git("a","push","-q","origin","main"); w.local=False; w.log.clear(); w.git("a","remote","set-head","origin","--auto"); back(w,"a",r); w.run("a","setup","converge"); w.mint("a"); w.clone("b"); w.mint("b"); w.log.append("remote "+w.git("r.git","for-each-ref","refs/tessera")); rows(w,"end")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],**(dict(keys=("dec","not"),clones="a",local=True) if f.startswith("pub") else dict(clones="ab")))
