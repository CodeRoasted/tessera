"""cost7.py prep | run : the first E-CITE-FROM that blame leaves, on 20,000 files with large binaries; and what an ordinary check pays."""
import sys,time,resource,random; exec(open("/home/user/lab/verdict7/hand7/c.py").read().split("S={}")[0])
D=ROOT/"cost7"
OLD="/home/user/lab/verdict2/full" # 5dad3b1e, the code before the rule
def prep(name,n,bins):
    r=R("new",name,verbose=False); rnd=random.Random(5); W="alpha beta gamma delta note river stone cloud".split()
    for i in range(n):
        p=r.d/f"src/p{i%200:03}/f{i:05}.{'md' if i%5==0 else 'py'}"; p.parent.mkdir(parents=True,exist_ok=True); p.write_text("".join("# "+" ".join(rnd.choices(W,k=9))+"\n" for _ in range(rnd.randrange(20,200))))
    (r.d/"bin").mkdir()
    for i,mb in enumerate(bins): (r.d/f"bin/b{i}.dat").write_bytes(os.urandom(mb<<20))
    r.x("git config core.compression 1"); r.start({"NOTE-1":"# One\n","docs/a.md":pg("a"),"docs/held.md":"# H\n\nx\n"},[],cfg=cfg(),shape=None); r.t("sync",show=False); r.c("ad"); r.w(".tessera/registries.toml",cfg()%SH); r.c("shape")
    r.x("git clone -q -b main ../remote.git ../fresh"); print(name,"size",r.x("du -sh ../remote.git").stdout.split()[0])
def ck(r,build,d,label,cold=True):
    env={**r.env,"PYTHONPATH":build+"/src"}
    if cold:
        subprocess.run("python3 -m tessr system engine stop",shell=True,cwd=d,env=env,capture_output=True); shutil.rmtree(d/".git/tessera/index",ignore_errors=True)
    env["TESSR_X"]="1"; t=time.time()
    p=subprocess.run("/usr/bin/time -f 'MAXRSS %M KB' python3 -m tessr check --tree default --json" if os.path.exists("/usr/bin/time") else "python3 -m tessr check --tree default --json",shell=True,cwd=d,env=env,capture_output=True,text=True); t=time.time()-t
    try: e=[x["code"] for x in json.loads(p.stdout)["errors"]]
    except Exception: e=p.stdout[-300:]+p.stderr[-300:]
    peak=0
    for q in Path("/proc").glob("[0-9]*"):
        try:
            if (q/"cwd").exists() and "tessr" in (q/"cmdline").read_text() and str(d) in ((q/"cmdline").read_text()+os.readlink(q/"cwd")+(q/"environ").read_text()): peak=max(peak,int(re.search(r"VmHWM:\s+(\d+)",(q/"status").read_text())[1]))
        except (OSError,TypeError): pass
    print(f"  {label:58} {t*1000:8.0f} ms  exit {p.returncode} {e}  engine peak {peak/1024:.0f} MB  {p.stderr.strip()[-60:]}",flush=True)
def world7(name):
    r=object.__new__(R); r.build,r.v="new",False; r.root=ROOT/f"{name}-new"; r.d=r.root/"me"; r.F="docs/notes/"
    r.env={**os.environ,"HOME":str(HOME),"GIT_CONFIG_NOSYSTEM":"1","NO_COLOR":"1","PYTHONUTF8":"1"}; return r
def run(name):
    r=world7(name); N=BUILDS["new"]; d=r.root/"fresh"; g=lambda c: subprocess.run(c,shell=True,cwd=d,env=r.env,capture_output=True,text=True)
    g("git checkout -q -B main origin/main"); print("==",name); 
    for b,l in ((OLD,"before the rule"),(N,"this build")): ck(r,b,d,l+": nothing refused, cold"); ck(r,b,d,l+": nothing refused, warm",False)
    g("git rm -q docs/held.md; git commit -qm x; git mv docs/a.md docs/held.md; git commit -qm y; git checkout -q --detach; git push -q origin HEAD:main -f; git checkout -q -B main; git fetch -q")
    for b,l in ((OLD,"before the rule"),(N,"this build")): ck(r,b,d,l+": the page moved, same blob, cold"); ck(r,b,d,l+": the same, warm",False)
    f=d/"docs/held.md"; f.write_text(f.read_text().replace("here","there")); g("git add -A; git commit -qm z; git push -q origin HEAD:main -f; git fetch -q")
    for b,l in ((OLD,"before the rule"),(N,"this build")): ck(r,b,d,l+": one real E-CITE-FROM, cold (CI)"); ck(r,b,d,l+": the same, warm",False); ck(r,b,d,l+": the same, warm",False)
    subprocess.run("python3 -m tessr system engine stop",shell=True,cwd=d,env={**r.env,"PYTHONPATH":N+"/src"},capture_output=True)
if sys.argv[1]=="prep": prep("many7",20000,[5]*40+[60,120]) if sys.argv[2]=="many7" else prep("bin7",50,[4]*200)
else: run(sys.argv[2])
