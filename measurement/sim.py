"""Part times under the shard rule before and after, from hosted runs' own --durations=25 and part wall times."""
import json,sys,importlib.util,types,collections
D=sys.argv[1]
def load(tree):
    for m in [m for m in sys.modules if m.startswith('support')]: del sys.modules[m]
    sys.path.insert(0,f'{D}/{tree}/tests')
    import support.shards as s; f=s.slice_of; sys.path.pop(0); return f
old,new=load('base'),load('p1')
I=lambda ids:[types.SimpleNamespace(nodeid=i) for i in ids]
ids=[l.rstrip('\n') for l in open(f'{D}/out/ids.txt')]
from support.order import WHOLE_FILES
dur=json.load(open(f'{D}/ci/dur.json'))
runs={'51357412712':(6,4,[987.37,814.34,944.49,711.70,857.19,930.35]),'51351911948':(6,4,[1325.24,1131.89,1015.64,693.10,977.21,965.09]),
 '51309000232':(6,4,[1568.45,734.01,1114.96,887.38,1025.77,693.76]),'51265928098':(5,3,[3322.77,3262.15,2236.18,2691.20,2446.75])}
for r,(n,w,wall) in runs.items():
    o,e=old(I(ids),n),new(I(ids),n)
    full={}
    for i in ids: full.setdefault(i.split(' ')[0],i)   # the log cuts a parametrised id at its first space
    known=[];lost=0
    for k,v in dur.items():
        t,when=k.rsplit('|',1)
        if r in v and t in full: known.append((full[t],when,v[r]))
        elif r in v: lost+=v[r]
    load_=[x*w for x in wall]; 
    setups=collections.defaultdict(list)
    for i,when,s in known:
        f=i.split('::')[0]
        if when=='setup' and f in WHOLE_FILES: setups[f].append((s,o[i],e[i]))
        else: load_[o[i]]-=s; load_[e[i]]+=s
    saved=0
    for f,v in setups.items():
        for s,a,_ in v: load_[a]-=s
        load_[v[0][2]]+=max(s for s,*_ in v); saved+=sum(s for s,*_ in v)-max(s for s,*_ in v)
    # the other tests of WHOLE_FILES move too: their count only is known, so they are left where they were
    after=[x/w for x in load_]
    print(r,'before max',round(max(wall)),'mean',round(sum(wall)/n),'| after',[round(x) for x in after],'max',round(max(after)),'mean',round(sum(after)/n),'| builds saved, worker-s',round(saved),'unmatched s',round(lost))
