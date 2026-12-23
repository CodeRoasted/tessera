import json,re
from tessr.citations import citations as C
from tessr.documents import markdown as M
import glob
n=bad=0
for f in glob.glob('conf-new-*.json'):
    for k,v in json.load(open(f)).items():
        for x in v:
            for t in ([x[0]]+([x[0].replace('\n','\r\n')] if '\r' not in x[0] else [])):
                d=t.encode(); p=C._parsed(d); 
                if not p[5]: continue
                z={m for c in p[5] for m in c[:3]}; nl='\r\n' if '\r\n' in t else '\n'
                b=nl.join('' if i in z else l for i,l in enumerate(t.split(nl),1)).encode(); q=C._parsed(b) if not M.parse(b).conflicts else None
                if q is None: continue
                n+=1
                L=lambda ls:[(l.line,l.start,l.end) for l in ls]
                if (p[0],p[1],L(p[2]),p[3],p[4])!=(q[0],q[1],L(q[2]),q[3],q[4]): bad+=1; print(k,[i for i in range(5) if p[i]!=q[i]])
print('files',n,'readings that differ from the file with its marker lines blank',bad)
for v in json.load(open('conf-new-3.json'))['SIZE'][:5]+json.load(open('conf-2.json' if 0 else 'conf-new-2.json')).get('SIZE',[]):
    d=v[0].encode(); p=C._parsed(d); z={m for c in p[5] for m in c[:3]}
    b='\n'.join('' if i in z else l for i,l in enumerate(v[0].split('\n'),1)).encode(); q=C._parsed(b)
    if p[0]!=q[0] and not q[5] and '\r' not in v[0]: print(sorted(p[0]^q[0]),p[5]); print('\n'.join(f'{i:3} {l}' for i,l in enumerate(v[0].splitlines(),1))); break
