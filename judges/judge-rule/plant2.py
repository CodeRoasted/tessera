import subprocess,os,plant
s=open(plant.H).read(); env={**os.environ,"PATH":"/opt/tv/bin:"+os.environ["PATH"],"PYTHONPATH":plant.B+"/src"}
def run(k):
    r=subprocess.run(["timeout","300","pytest","-q","-p","no:cacheprovider","-n","6","--tb=short","-rf","tests/citations/test_judge_missing.py",*(["-k",k] if k else [])],cwd=plant.B,env=env,capture_output=True,text=True)
    return r.stdout
print("PRODUCT",*[l[:300] for l in run("m8 or m13 or m14 or m24").splitlines() if l.startswith(("FAILED","E  ")) or "passed" in l],sep="\n  ",flush=True)
for i in (8,13,14,24):
    n,a,b=plant.F[i]; open(plant.H,"w").write(s.replace(a,b))
    try: o=run(f"m{i}")
    finally: open(plant.H,"w").write(s)
    print(i,n,o.splitlines()[-1:],flush=True)
