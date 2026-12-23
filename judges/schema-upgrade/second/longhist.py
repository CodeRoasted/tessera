"""A repository with a long history: N commits, 200 entries, each cited; schema given; the last commit a landed bump when `14`."""
from sh import *
N=int(sys.argv[1]); sch=int(sys.argv[2]); name=f'long{sch}'
r=R(name,reg('spec','SPEC','docs/spec')+num('spec'),{'README.md':'# x\n'})
also=' '.join(f"--also 'S {i}'" for i in range(2,121)); r(f"tessr mint spec 'S 1' {also}",q=1)
sec=lambda i,k,v: f'\n## {k}. Part {k}\n\nPart {k} of {i} says {v}.\n'
st={i:[0]*4 for i in range(1,121)}
def wr(i): r.w(f'docs/spec/SPEC-{i}.md',f'# SPEC-{i} — S {i}\n'+''.join(sec(i,k+1,st[i][k]) for k in range(4)))
for i in st: wr(i)
r.w('README.md','# x\n'); r.save('docs')
if sch==15: r.bump(15); r.save('s15',nv=1)
import random; g=random.Random(5); lines=[]
fi=['blob']
for c in range(N):
    i=g.randrange(1,121); k=g.randrange(4); st[i][k]=c; wr(i)
    if c%3==0: lines.append(f'See SPEC-{g.randrange(1,121)}.{g.randrange(1,5)} line {c}.\n'); r.w(f'docs/g{c%40}.md',(r.r(f'docs/g{c%40}.md') if (r.d/f'docs/g{c%40}.md').exists() else '# g\n')+'\n'+lines[-1])
    r(f"git add -A && git commit -q --no-verify -m c{c}",q=1)
if sch==14: r.bump(15); r('git add -A && git commit -q --no-verify -m bump',q=1)
r('git push -q origin main',q=1); r.b='new'; r('tessr check'); r.stop(); print(r('git rev-list --count HEAD',q=1))
