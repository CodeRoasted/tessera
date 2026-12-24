import json,glob,collections
from tessr.documents import markdown as M
c=collections.Counter();ex=[]
for s in (1,2,3):
    for t,m in json.load(open(f'miss-{s}.json')):
        g=M.parse(t.encode(),tables=True).conflicts; c['missed by build']+=1
        c['caught']+=bool(g); c['at git\'s own <<<<<<<']+=bool(g) and g[0][0] in {x[0] for x in m}; c['exact git triple ends']+=bool(g) and (g[0][0],g[0][2]) in {tuple(x) for x in m}
        if not g: ex.append(t)
print(dict(c)); ex.sort(key=len)
for t in ex[:3]: print('---');print('\n'.join(f'{i} {l}' for i,l in enumerate(t.split('\n'),1)))
