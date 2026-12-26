import plant,subprocess,sys,os,re
D="/tmp/claude-0/s/575538055764/scratchpad/j2-rule"; B=D+"/m2"; H=B+"/src/tessr/citations/foreign_history.py"
src=open("/tmp/claude-0/s/575538055764/scratchpad/wt-j2-rule/src/tessr/citations/foreign_history.py").read()
for k,seeds in (("K4","0 4"),("K5","0 4 10"),("P14","0 4 10"),("P19","0 4 10")):
    n,a,b=next(f for f in plant.F if f[0].startswith(k+" ")); open(H,"w").write(src.replace(a,b))
    env={**os.environ,"PATH":"/opt/tv/bin:"+os.environ["PATH"],"PYTHONPATH":B+"/src","J2SEEDS":seeds}
    r=subprocess.run(["timeout","120","pytest","-q","-p","no:cacheprovider","-n","3","-rA","--tb=line","tests/citations/test_j2_random.py"],cwd=B,env=env,capture_output=True,text=True)
    print(n,"|",re.findall(r"WRONG \d+ LOST \d+",r.stdout),r.stdout.splitlines()[-1:],flush=True)
open(H,"w").write(src)
