"""usage: ord.py SEED SECONDS -- ordinary guides that show conflicts in fences, ordinary edits on two sides, git merge-file; each file whose git conflict no one block holds, passed by parse"""
import sys,random,subprocess,time,re,collections,json,tempfile,os
from tessr.documents import markdown as M
seed,secs=int(sys.argv[1]),float(sys.argv[2]);R=random.Random(seed)
P=['Merging takes two steps.','Ask before you delete a line.','Keep what each side means.','Run the check, then commit.','Read both sides first.','The marker lines go last.','Then stage the file.']
L=['','text','diff','console','sh','ini']
def shown(k): return [R.choice(['<<<<<<< HEAD','<<<<<<< HEAD','<<<<<<< main']),f'port = {k}','=======',f'port = {k+1}',R.choice(['>>>>>>> feature','>>>>>>> side'])]
def ex(k,f='```'): return [f+R.choice(L),*shown(k),f]
def doc():
    d=['# Merging','',R.choice(P),'']
    for i in range(R.randint(1,3)):
        d+=[f'## Case {i+1}','',R.choice(P),'']
        d+=ex(80+10*i) if R.random()<.75 else ['```sh','git status','git add x','```']
        d+=R.choice([[''],[]])+[R.choice(P),'']
    return d
def one(d,k):
    d=list(d); fences=[i for i,l in enumerate(d) if l.startswith('```')]; op=fences[0::2]; ports=[i for i,l in enumerate(d) if l.startswith('port')]; prose=[i for i,l in enumerate(d) if l in P]
    o=R.choice(['lang','lang','port','port','prose','prose','label','addex','delex','addline','wholeex','longer'])
    if o=='lang': d[R.choice(op)]='```'+R.choice(L)
    elif o=='port' and ports: d[R.choice(ports)]=f'port = {k}'
    elif o=='prose': d[R.choice(prose)]=R.choice(P)+' '+str(k)
    elif o=='label':
        m=[i for i,l in enumerate(d) if l[:7] in('<<<<<<<','>>>>>>>')]
        if m: i=R.choice(m); d[i]=d[i][:8]+R.choice(['main','topic','yours'])
    elif o=='addex': i=R.choice(prose)+1; d[i:i]=['']+ex(k)+['']+[R.choice(P)]
    elif o=='delex': j=R.randrange(len(op)); del d[op[j]:fences[2*j+1]+1]
    elif o=='addline' and ports: d.insert(R.choice(ports)+1,f'host = {k}')
    elif o=='wholeex': j=R.randrange(len(op)); d[op[j]:fences[2*j+1]+1]=ex(k)
    elif o=='longer': j=R.randrange(len(op)); d[op[j]]='`'+d[op[j]]; d[fences[2*j+1]]='````'
    return d
def edit(d,k):
    for _ in range(R.choice([1,1,2,2,3])):
        try: d=one(d,k+_)
        except (IndexError,ValueError): pass
    return d
T=tempfile.mkdtemp(dir='/dev/shm');st=collections.Counter();miss=[];wrong=[]
end=time.time()+secs
while time.time()<end:
    b=doc();a=edit(b,100+R.randrange(50));c=edit(b,200+R.randrange(50))
    for n,t in zip('oab',(b,a,c)): open(f'{T}/{n}','w').write('\n'.join(t))
    p=subprocess.run(['git','merge-file','-p','-q',*R.choice([[],[],[],['--diff3'],['--zdiff3']]),'-L','GITA','-L','GITO','-L','GITB',f'{T}/a',f'{T}/o',f'{T}/b'],capture_output=True)
    st['merges']+=1
    if not p.returncode: continue
    t=p.stdout.decode();ls=t.split('\n');D=M.parse(p.stdout,tables=True);first=M.parse(re.sub(r'(?m)^=======$','=======',t).encode());got=D.conflicts
    # blocks of the file as written
    lines=M.split_lines(p.stdout); root=M._parsed(lines,list(lines),True).root; bl=M._code_blocks(root,('code_block','html_block'))
    A=[i for i,l in enumerate(ls,1) if l=='<<<<<<< GITA'];B=[i for i,l in enumerate(ls,1) if l=='>>>>>>> GITB']
    must=[(x,y) for x,y in zip(A,B) if not any(u<=x and y<=v for u,v in bl)]
    st['conflicted']+=1; st['must']+=bool(must)
    if not must: st['wholly in blocks']+=1; continue
    if not got: st['MISSED']+=1; miss.append((t,must)); continue
    if not {g[0] for g in got}&{x for x,_ in must}: st['refused, no git opening named']+=1; wrong.append((t,must,got))
    if [x for x,_ in must if x not in {g[0] for g in got}]: st['a git conflict not named']+=1
print(seed,dict(st)); json.dump((miss,wrong),open(f'ord-{seed}.json','w'))
