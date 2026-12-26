from at import *
import h
world=new()
try:
    sc=cited(world,list(REPLACED),notes="See pub::@-1.2.\n\nAnd pub::@-1.2.\n")
    for a in (['fix'],['fix','--plan'],['fix','--json'],['fix','--plan','--json'],['fix','docs/notes.md'],['help','fix'],['fix','--help']):
        r=subprocess.run([sys.executable,'-m','tessr',*a],cwd=sc.priv,env=world.env,capture_output=True,text=True); o=r.stdout
        if '--json' in a: j=json.loads(o); o=json.dumps({k:j[k] for k in ('exit','unproved','rewrites','fix_plan','plan','written','next') if k in j})
        print('$ tessr',*a,'->',r.returncode,'\n',o[-1500:],'\n ERR',r.stderr[:900],flush=True)
    # many long titles
    world.stop_all()
finally: world.stop_all()
world=new()
try:
    s=[Step([Section(2,"T%02d"%i+"x"*n,"b%d"%i)]) for i,n in enumerate([150]*12+[300])]
    sc=cited(world,[*s,Step([Section(3,s[-1].held[0].title,"b12")],[goes(s[-1].held[0],3)])]); r=h.D(world,sc); print(r.code,len(r.err),r.err[:260],'...',re.findall(r'and \d+ more[^,]*|.{30}in scope',r.err)) if (re:=__import__('re')) else 0
finally: world.stop_all()
