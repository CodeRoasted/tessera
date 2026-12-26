import simprod as s, run
from rules import ALL
def nobody(c):
    a=c.a; st={(x.commits[i].state[a].title,x.commits[i].state[a].body) for x in [c.past] for i in x.reached if a in x.commits[i].state}
    return not any(l.source==a!=l.target and l.body is None and len({b for t,b in st if t==l.title})>1 for l in c.past.lines)
S=lambda c: c.rule(ALL|{"slid"}) and nobody(c)
run.TABLES['drawn']={"the rule":s.Case.rule,"S+nobody":S,"PRODUCT":s.product,"differs":lambda c:S(c)!=s.product(c)}
if __name__=='__main__': run.main()
