import sys; sys.argv=[sys.argv[0],"time0"]
exec(open("cost.py").read().split('if sys.argv[1]=="prep"')[0])
res={}; fs=subprocess.run("git ls-files 'docs/**/*.md' | sort",shell=True,cwd=C/"repo-new",env=ENV,capture_output=True,text=True).stdout.split()
for b in BUILDS: run(b,"tessr check --tree staged --changed",C/f"repo-{b}",ok=True)
for i in range(15):
    for b in (("new","main") if i%2 else ("main","new")):
        d=C/f"repo-{b}"; f=d/fs[(i*37)%len(fs)]; f.write_bytes(f.read_bytes().rstrip()+b"\n\n"); subprocess.run("git add -A",shell=True,cwd=d,env=ENV)
        for k,c in (("changed","tessr check --tree staged --changed"),("again","tessr check --tree staged --changed"),("commit","git commit -q -m x")):
            t,p=run(b,c,d,ok=True); res.setdefault((k,b),[]).append(t)
        subprocess.run("git reset -q --hard HEAD~1",shell=True,cwd=d,env=ENV)
for k in ("changed","again","commit"): print("repo",k,*(f"{b} median {st.median(res[(k,b)])*1000:.0f} ms [{min(res[(k,b)])*1000:.0f}-{max(res[(k,b)])*1000:.0f}]" for b in BUILDS),"n=15")
