"""_shown (one pass) against the literal repetition of conflicts() on the lines left: every sequence to N, then random long ones."""
import sys,itertools,random,time
from tessr.documents import markdown as M
K={'O':'<<<<<<< a','I':'=======','X':'>>>>>>> b'}
def lit(ms):
    gone=set()
    while True:
        f=M.conflicts([m for m in ms if m[0] not in gone])
        if not f: return gone
        for t in f: gone|=set(t)
def ref(ms):
    "my own reading of 'conflicts', from its words"
    return lit(ms)
def ck(s):
    ms=[(i,K[c]) for i,c in enumerate(s,1)]
    a,b=lit(ms),M._shown(ms)
    if a!=b: print('DIFF',''.join(s),sorted(a),sorted(b)); return 1
    return 0
N=int(sys.argv[1]);seed=int(sys.argv[2]);d=n=0
for L in range(N+1):
    for s in itertools.product('OIX',repeat=L):
        n+=1; d+=ck(s)
        if d>8: raise SystemExit('many')
print('exhaustive to',N,n,'diffs',d)
R=random.Random(seed);e=time.time()+60;k=0;lens=0
while time.time()<e:
    L=R.randint(11,200);w=R.choice([(1,1,1),(2,2,1),(3,2,2),(1,2,1),(5,5,4)])
    s=R.choices('OIX',w,k=L); k+=1; d+=ck(s)
print('random',k,'seed',seed,'diffs',d)
