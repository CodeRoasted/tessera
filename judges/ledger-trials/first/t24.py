from t21 import *
def hz(w):
    "remote clear at 3; horizon frees; Local mode gives 1,2, purges; remote again"
    for _ in range(3): w.mint("a")
    shutil.rmtree(w.root/"a/docs/dec"); r=w.clear("a"); w.redeclare("a"); h=re.search(r"tessr setup horizon ([0-9a-f]{40})",r.out)[1]
    w.log.clear(); w.run("a","setup","horizon",h); w.land("a","horizon"); T=w.root/"a/.tessera/registries.toml"; remote=T.read_text(); w.log.append(remote[:300])
    loc=remote.replace('remote = "origin"','remote = ""').replace('name = "t"\n','name = "t"\ndefault_branch = "main"\n'); T.write_text(loc); w.commit("a","local"); w.word("a","setup","converge",answer="y"); w.mint("a"); w.mint("a"); w.log.append("LOCAL"); shutil.rmtree(w.root/"a/docs/dec")
    i=loc.index("[registries.dec]"); j=loc.index("[registries.not]"); T.write_text(loc[:i]+loc[j:]); w.commit("a","withdraw"); w.button("a","dec","ledger","purge","dec"); T.write_text(remote); w.commit("a","remote again"); w.git("a","push","-q","origin","HEAD:main"); w.log.append("own "+w.git("a","for-each-ref","refs/tessera"))
    w.word("a","setup","converge",answer="y"); w.log.append("own "+w.git("a","for-each-ref","refs/tessera")+"\nremote "+w.git("r.git","for-each-ref","refs/tessera")); w.mint("a")
if __name__=="__main__": run(hz,clones="a")
