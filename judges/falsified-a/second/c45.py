import sys,re
from tessr.documents import markdown as M
import itertools
src=open(M.__file__).read()
def var(a,b):
    ns={}; exec(compile(src.replace(a,b),'x','exec'),{**M.__dict__},ns) if 0 else None
    import types; m=types.ModuleType('tessr.documents.mdv'); m.__package__='tessr.documents'; sys.modules[m.__name__]=m; exec(compile(src.replace(a,b),'x','exec'),m.__dict__); return m
V={'c4':var("(-opened.pop(), number)","(-opened.pop(0), number)"),'c5':var("(-opened.pop(), number)","(opened.pop(), number)")}
K={'O':'<<<<<<< a','I':'=======','X':'>>>>>>> b','F':'```'}
V['c5']=var("(-opened.pop(), number))\n        elif halves:\n            first, middle = heappop(halves)\n            shown.update((-first,","(opened.pop(), number))\n        elif halves:\n            first, middle = heappop(halves)\n            shown.update((first,")
for n,m in V.items():
    c=[0,0];e=None
    for s in itertools.product('OIXF',repeat=8):
        if s.count('F')!=2 or s[0]!='F': continue
        t='\n'.join(K[x] for x in s).encode(); a=M.parse(t).conflicts;b=m.parse(t).conflicts
        c[0]+=bool(a)!=bool(b);c[1]+=[x[:3] for x in a]!=[x[:3] for x in b]
        if bool(a)!=bool(b) and not e: e=(''.join(s),a,b)
    print(n,'verdict differs',c[0],'lines differ',c[1],e)
