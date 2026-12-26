from stop2 import *
world=new()
try:
    sc=base(world); sh=Sh(world,sc)
    case(world,sc,sh,'h:6')                       # local rewrite written by the interrupted run?
    # held in the judgement after an interrupted read: hold the first git after; 'a' index counts store gits
    sh.arm('h:5'); write_lf(sc.priv/CITING,LOCAL); world.tessr(sc.priv,'check'); sh.arm('h:5'); t0=time.time()
    res=[]
    def run(n,*a): p=spawn(world,sc,*a); o=p.communicate(); res.append((round(time.time()-t0,1),n,p.returncode,(o[0]+o[1]).replace('\n',' | ')[:300]))
    T=lambda *a:(lambda x:(x.start(),x)[1])(threading.Thread(target=run,args=a))
    f1=T('fixA','fix'); print('held',sh.held()); f2=T('fixB','fix'); time.sleep(2.5); (sh.d/'held').unlink(); (sh.d/'hold').write_text('a:5')
    old=fh.engine_pid(world,sc.priv); s1=T('stop','system','engine','stop'); print('second judgement held',sh.held()); m=T('mint','mint','adr','N'); time.sleep(3)
    print('engines:',[p for p,c in procs(world) if 'tessr.engine' in c],'old',old,'lock held',lockheld(world,sc),'answered',[r[1] for r in res],'notes',(sc.priv/CITING).read_text().strip()); sh.go()
    for x in (f1,f2,s1,m): x.join()
    [print('  ',*r) for r in sorted(res)]; print((sc.priv/CITING).read_text())
    # the client interrupted (Ctrl-C) during the read
    write_lf(sc.priv/CITING,LOCAL); world.tessr(sc.priv,'check'); sh.arm('h:5'); p=spawn(world,sc,'fix'); sh.held(); import signal; p.send_signal(signal.SIGINT); print('ctrl-c',p.wait(),p.stderr.read()[-200:]); time.sleep(1); sh.go(); time.sleep(4); print('notes after the client left:',(sc.priv/CITING).read_text().strip()); print([l for l in log(world,sc).splitlines() if 'closed its' in l])
    # idle engine shorter than the read
    world.tessr(sc.priv,'system','engine','stop')
    import re; print(re.findall(r'"(TESS[A-Z_]*IDLE[A-Z_]*)"',(R/'src/tessr/foundation/settings.py').read_text() if (R/'src/tessr/foundation/settings.py').exists() else ''))
finally: world.stop_all()
