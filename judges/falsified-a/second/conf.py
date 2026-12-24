"""usage: conf.py SEED SECONDS  -- git merge-file conflicts over random markdown, judged by tessr's parse and by an independent reading."""
import sys,random,subprocess,time,re,os,collections,json,tempfile
from markdown_it import MarkdownIt
from tessr.documents import markdown as M
from tessr.citations import citations as C
seed=int(sys.argv[1]);secs=float(sys.argv[2]);R=random.Random(seed)
md=MarkdownIt('commonmark').enable('table')
O=re.compile(r'<{7}( |$)');I=re.compile(r'={7}$');X=re.compile(r'>{7}( |$)')
def lines_of(t): 
    ls=re.split(r'\r\n|\n|\r',t); return ls[:-1] if ls and ls[-1]=='' else ls
def fm(ls):
    if not ls or not re.match(r'---[ \t]*$',ls[0]): return 0
    for i,l in enumerate(ls[1:],2):
        if re.match(r'(---|\.\.\.)[ \t]*$',l): return i
    return 0
def blocks(ls,kinds=('fence','html_block','code_block')):
    n=fm(ls); t='\n'.join(['']*n+ls[n:])+'\n'
    return [(k.type,k.map[0]+1,k.map[1]) for k in md.parse(t) if k.type in kinds and k.map]
def tri(ms):
    "each closing, in order, taken by the last opening that has an unused middle between: written from the words"
    out=[];used=set()
    for n,k in ms:
        if k!='X': continue
        for o,_ in reversed([m for m in ms if m[1]=='O' and m[0]<n and m[0] not in used]):
            mid=[m[0] for m in ms if m[1]=='I' and o<m[0]<n and m[0] not in used]
            if mid: out.append((o,mid[0],n)); used|={o,mid[0]}; break
    return out
def oracle(ls):
    ms=[(i,'O' if O.match(l) else 'I' if I.match(l) else 'X') for i,l in enumerate(ls,1) if O.match(l) or I.match(l) or X.match(l)]
    gone=set()
    for _,a,b in blocks(ls,('fence','html_block')):
        inner=[x for x in ms if a<=x[0]<=b]
        while True:   # every conflict the block holds whole is text, a nested one too
            t=tri(inner)
            if not t: break
            for q in t: gone|=set(q); inner=[x for x in inner if x[0] not in q]
    rest=[x for x in ms if x[0] not in gone]
    # any O<I<X subsequence
    st=0
    for n,k in rest:
        if st==0 and k=='O': st=1
        elif st==1 and k=='I': st=2
        elif st==2 and k=='X': st=3
    return st==3,rest,gone
W=['alpha DEC-1','beta DEC-99','see `DEC-98` code','gamma DEC-2.1','delta','some <b>raw</b> DEC-97','*em* DEC-3']
def show(ind=''):
    return [ind+'<<<<<<< HEAD',ind+'ours DEC-96',*( [ind+'||||||| base',ind+'was'] if R.random()<.2 else []),ind+'=======',ind+'theirs DEC-95',ind+'>>>>>>> side']
def el(d=0):
    k=R.randrange(17)
    f=R.choice(['```','~~~','````','~~~~~']); 
    body=lambda n=3:[R.choice(W) for _ in range(R.randint(0,n))]
    if k<=3: return body(3)+['']
    if k in(4,5,6):
        inner=body()
        if R.random()<.25: inner+=show()
        if R.random()<.2: inner+=[R.choice(['```','~~~'])+R.choice(['','js'])]
        return [f+R.choice(['','js','py','ts']),*inner]+([f] if R.random()<.93 else [])+([''] if R.random()<.7 else [])
    if k==7: return ['','    '+R.choice(W),'    '+R.choice(W),'']
    if k==8: return ['<!-- '+R.choice(W)]+body()+(show() if R.random()<.2 else [])+['-->']
    if k==9: return [R.choice(['<pre>','<div>','<script>','<details>'])]+body()+(show() if R.random()<.2 else [])+[R.choice(['</pre>','</div>','</script>','']),'']
    if k==10: return ['- '+R.choice(W),'  '+R.choice(W),'  '+f,'  x DEC-94','  '+f,'- '+R.choice(W),'']
    if k==11: return ['> '+R.choice(W),'> '+f,'> y',R.choice(['> '+f,'>']),'']
    if k==12: return ['| a | b |','|---|---|','| '+R.choice(W)+' | c |','']
    if k==13: return ['## '+R.choice(W),'']
    if k==14: return [R.choice(W),R.choice(['=======','-------','===']),'']
    if k==15: return R.choice([show(' '),show()[:R.randint(1,3)],['======='],['>>>>>>> z'],['<<<<<<< q'],['<<<<<<<< eight'],['|||||||']])
    return ['1. '+R.choice(W),'','   '+f,'   k','   '+f,'']
def edit(b,rate):
    out=[]
    for l in b:
        r=R.random()
        if r<rate*.3: continue
        if r<rate*.45: out+=el(); continue
        if r<rate*.6: out+=[R.choice(['```','~~~','````','-->','<!-- c','</pre>','<pre>','','    ind','```js','---'])]
        if r<rate*.8 and l.strip():
            l=re.sub(r'(js|py|ts)?$',R.choice(['js','py','ts','',' new','rb']),l,count=1)
        out.append(l)
    return out
T=tempfile.mkdtemp(dir='/dev/shm');st=collections.Counter();ex=collections.defaultdict(list)
pat=C.pattern_for if hasattr(C,'pattern_for') else None
end=time.time()+secs;DUMP=[]
while time.time()<end:
    base=[]
    if R.random()<.25: base=['---','title: T','k: DEC-5','---']
    for _ in range(R.randint(1,6)): base+=el()
    rate=R.choice([.1,.25,.5]);a=edit(base,rate);b=edit(base,rate)
    nl=R.choice(['\n','\n','\n','\r\n']);
    docs=[(nl.join(x)+(nl if R.random()<.85 else '')) for x in(base,a,b)]
    for n,t in zip('oab',docs): open(f'{T}/{n}','wb').write(t.encode())
    size=R.choice([7]*9+[8,6,10]);style=R.choice([[],['--diff3'],['--zdiff3']])
    p=subprocess.run(['git','merge-file','-p','-q',*style,f'--marker-size={size}','-L','GITA','-L','GITO','-L','GITB',f'{T}/a',f'{T}/o',f'{T}/b'],capture_output=True)
    st['merges']+=1
    data=p.stdout;text=data.decode()
    for clean in docs[1:]:   # documents without a conflict of git's
        ls=lines_of(clean);want,_,_=oracle(ls);got=M.parse(clean.encode(),tables=True).conflicts;st['clean docs']+=1
        if want: st['clean refused by rule']+=1
        if got and not want: st['CLEAN: text, refused']+=1; ex['CLEAN_REFUSED'].append((clean,want,got))
        if want and not got: st['CLEAN: must refuse, passes']+=1; ex['CLEAN_PASS'].append((clean,want,got))
    if not p.returncode: st['no conflict']+=1; continue
    ls=lines_of(text);want,rest,gone=oracle(ls)
    doc=M.parse(data,tables=True);got=doc.conflicts
    if size!=7:
        st['size!=7']+=1; st['size!=7 refused']+=bool(got)
        if bool(got)!=want: ex['SIZE'].append((text,want,got))
        continue
    real=[]
    for i,l in enumerate(ls,1):
        if l=='<<<<<<< GITA': o=i
        if l=='>>>>>>> GITB': real.append((o,i))
    bl=blocks(ls,('fence','html_block'))
    must=[(o,c) for o,c in real if not any(x<=o and c<=y for _,x,y in bl)]
    st['conflicted files']+=1; st['real conflicts']+=len(real); st['real, must be refused']+=len(must); st['files must']+=bool(must); st['across code']+=any(any(x<=o<=y or x<=c<=y for _,x,y in bl) for o,c in must)
    if not must and not want: st['wholly text files']+=1
    if must and not got: st['MISSED FILE']+=1; ex['MISSED'].append((text,must,got))
    if len(DUMP)<250 and (must or R.random()<.3): DUMP.append((text,want,[g[0] for g in got]))
    if must and not got: st['MISSED but must (rule text)']+=not want
    if want and not got: st['RULE: must refuse, passes']+=1; ex['RULE_PASS'].append((text,must,got))
    if got and not want: st['RULE: text, refused']+=1; ex['RULE_REFUSED'].append((text,must,got))
    heads={g[0] for g in got}
    for o,c in must:
        if o not in heads:
            st['real conflict not located (file refused)']+=1; ex['HIDDEN'].append((text,must,got))
    for g in got:
        if (g[0],g[2]) not in real: st['finding that is no git pair']+=1; ex['ODD'].append((text,must,got))
    # resolve what is told, one after the other, both sides kept, until green
    cur=ls;n=0;g2=got
    while g2 and n<12:
        z={m for g in g2 for m in g[:3]}; cur=[l for i,l in enumerate(cur,1) if i not in z]; n+=1
        g2=M.parse(('\n'.join(cur)+'\n').encode(),tables=True).conflicts
    if got:
        left=[(i,l) for i,l in enumerate(cur,1) if l in('<<<<<<< GITA','>>>>>>> GITB')]
        st['green with git markers left after resolving']+=bool(left)
        bz=blocks(cur,('fence','html_block')); pr=[];oo=None
        for i,l in left:
            if 'GITA' in l: oo=i
            elif oo: pr.append((oo,i)); oo=None
        if [1 for a_,b_ in pr if not any(x<=a_ and b_<=y for _,x,y in bz)]: st['GREEN WITH A WHOLE GIT PAIR ACROSS BLOCKS']+=1; ex['LEFT'].append((text,'\n'.join(cur),got))
    # coded flag
    cb=blocks(ls,('fence','code_block'))
    for g in got:
        c=any(x<=m<=y for m in g[:3] for _,x,y in cb)
        if c!=g[3]: st['CODED MISMATCH']+=1; ex['CODED'].append((text,g,cb))
    # code lines after blanking
    if got:
        z={m for g in got for m in g[:3]}
        bls=[('' if i in z else l) for i,l in enumerate(ls,1)]
        code={i for _,x,y in blocks(bls) for i in range(x,y+1) if bls[i-1].strip()}
        mine={i for a_,b_ in M._code_blocks(doc.root) for i in range(a_,b_+1) if i<=len(bls) and bls[i-1].strip()}
        if code!=mine: st['CODE LINES MISMATCH']+=1; ex['CODE'].append((text,sorted(code^mine),got))
print(seed,dict(st)); json.dump(DUMP,open(f'dump-{seed}.json','w'))
json.dump({k:v[:40] for k,v in ex.items()},open(f'conf-{os.environ.get("TAG","new")}-{seed}.json','w'))
for k,v in ex.items():
    v.sort(key=lambda x:len(x[0])); print('---',k,len(v)); print(v[0][0]); print(v[0][1:])
