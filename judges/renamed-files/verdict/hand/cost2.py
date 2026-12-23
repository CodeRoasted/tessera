import sys; sys.argv=[sys.argv[0],"time0"]+sys.argv[1:]
src=open("cost.py").read().split('if sys.argv[1]=="prep"')[0]; exec(src)
if sys.argv[2]=="prep":
    r=R("new","still",verbose=False); N=1000; docs={f"n{i:04}":text(f"q{i}",600,True) for i in range(N)}
    for n,t in docs.items(): r.w(n,t)
    r.w(".tessera/registries.toml",CFG%""); r.x("git checkout -q -B main"); r.c("root",push=False); r.x("git push -q -u origin main"); r.x("git remote set-head origin main"); r.t("sync")
    p=r.t("adopt "+" ".join(f"docs/notes/{n}.md" for n in docs)); assert p.returncode==0,p.stderr[-800:]
    r.c("adopted"); r.w(".tessera/registries.toml",CFG%SHAPE); r.c("shape")
    for i in range(0,300): f=r.d/f"docs/notes/n{i:04}.md"; f.write_text(f.read_text()[:-2]+"q\n")
    r.c("edits"); print(r.t("check").stdout[:200])
    for b in BUILDS: shutil.rmtree(C/f"still-{b}",ignore_errors=True); shutil.copytree(r.root,C/f"still-{b}",symlinks=True)
else:
    timing("still",7)
    for w in ("still","many"):
        for b in BUILDS:
            d=C/f"{w}-{b}/me"; ts=[]
            for i in range(5):
                run(b,"tessr system engine stop",d,ok=True); shutil.rmtree(d/".git/tessera/index",ignore_errors=True); t,p=run(b,"tessr check",d,ok=True); ts.append(t)
            print(f"{w} cold index, engine stopped: {b} {st.median(ts)*1000:.0f} ms (min {min(ts)*1000:.0f}, max {max(ts)*1000:.0f}) exit {p.returncode}")
