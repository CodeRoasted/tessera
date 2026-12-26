"""check on main with the parse bomb at the tip; a debt/paths check of the JSON"""
exec(open('/tmp/claude-0/s/575538055764/scratchpad/judge-safety/w.py').read().split("note=")[0])
from support.foreign_history import *
try:
    s=cited(world,[]); n=int(sys.argv[1])
    evil=document(Section(3,"Second",SECOND.words))+"\n## 7. "+"[a]("*n+"\n"
    world.git(s.pub,"config","core.hooksPath","/dev/null"); land(world,s.pub,Step(files={ENGINE_FILE:evil, MOVES:goes(SECOND,3)}),"evil tip"); world.git(s.pub,"push","-q","origin","main"); 
    e={**world.env,'PYTHONPATH':str(J/'base/src')}
    subprocess.run([sys.executable,'-m','tessr','system','engine','stop'],cwd=s.priv,env=e)
    t=time.time(); r=subprocess.run([sys.executable,'-m','tessr','system','fetch'],cwd=s.priv,env=e,capture_output=True,text=True); print('fetch %.1f'%(time.time()-t))
    for i in range(2): t=time.time(); r=subprocess.run([sys.executable,'-m','tessr','check'],cwd=s.priv,env=e,capture_output=True,text=True); print('origin/main check, tip holds %d bytes of [a](: %.1fs'%(4*n,time.time()-t),r.returncode,r.stderr[:100])
finally: world.stop_all()
