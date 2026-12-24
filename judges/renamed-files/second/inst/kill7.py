"""kill7.py <fault> <hand scenario>...: does the hand script see the fault that the tests missed?"""
import sys; n=sys.argv[1]; sc=sys.argv[2:]; src=open("faults7.py").read().split('if sys.argv[1]=="--list"')[0]; exec(src)
import os
C=H/"planted"/("k-"+n); shutil.rmtree(C,ignore_errors=True); subprocess.run(["git","clone","-q","-s",str(FULL),str(C)],check=True,stderr=subprocess.DEVNULL); subprocess.run(["git","checkout","-q","--detach","0edddc3f"],cwd=C,check=True)
f,a,b,_=F[n]; t=(C/f).read_text(); assert t.count(a)==1; (C/f).write_text(t.replace(a,b))
p=subprocess.run(["python3",str(H/"hand7"/("d.py" if sc==["d"] else "c.py")),*([] if sc==["d"] else sc)],env={**os.environ,"TESSR_NEW":str(C)},capture_output=True,text=True)
print(n,sc,"SEEN" if "BAD" in p.stdout or "CRASH" in p.stdout else "missed",[l[:170] for l in p.stdout.splitlines() if "BAD" in l or "CRASH" in l][:2],p.stderr[-200:]); shutil.rmtree(C,ignore_errors=True)

if sc==["d"]: print("differs from the build:",p.stdout!=(H/"logs/d.txt").read_text(),[l for l in p.stdout.splitlines() if l not in (H/"logs/d.txt").read_text().splitlines()])
