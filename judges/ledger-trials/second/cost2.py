exec(open('/dev/shm/p5-judge2/cost.py').read().split("N=int(")[0])
for x in 'no': open(cwd(x,'a')+'/docs/kb-guide/zz.md','w').write('# Zz\n'); t(x,'a','system','fetch'); t(x,'a','check',ok=(0,1))
S=[('check',('check',)),('mint --plan',('mint','kb-guide','Q','--plan')),('adopt --plan',('adopt','docs/kb-guide/zz.md','--plan')),('status',('status',)),('resolve ADR-2',('resolve','ADR-2'))]
import itertools
for i in range(12):
    for n,a in S:
        for x in ('no' if i%2 else 'on'): rec(n,x,t(x,'a',*a,ok=(0,1)))
for k,v in R.items():
    q=lambda x:f"{st.median(a for a,_ in v[x]):.0f} procs, median {st.median(b for _,b in v[x]):.0f} ms, min {min(b for _,b in v[x]):.0f}"
    print(f'{k:16} main {q("o")} | new {q("n")}')
for x in 'no': os.remove(cwd(x,'a')+'/docs/kb-guide/zz.md'); t(x,'a','system','engine','stop')
