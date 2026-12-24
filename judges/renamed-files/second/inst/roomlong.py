import myfaults as m,subprocess,shutil
n='room-of-any';f,a,b,*_=m.F[n];C=m.H.parent/'planted'/'roomlong';shutil.rmtree(C,ignore_errors=True);subprocess.run(['cp','-r',str(m.FULL),str(C)]);p=C/f;p.write_text(p.read_text().replace(a,b))
print(subprocess.run(['python3','gen.py','--build',str(C),'--seeds','8810000:8900000','--seconds','800','--stop','1','--quick','--only','b'],capture_output=True,text=True).stdout[:3000])
