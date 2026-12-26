import sys
R='/tmp/claude-0/s/575538055764/scratchpad/'
sys.path[:0]=[R+'wt-sim/sim']
sys.path.insert(0,R+'wt-judge-rule/src')
from tessr.citations import foreign_history as fh
import run, offer
from rules import Case, Past, ALL
from model import doc
def product(c):
    past,a=c.past,c.a; d=doc(a)
    sec=lambda s: fh.Section(s.title,s.body,s.title,s.body,not s.body)
    vs={};key={}
    for i in past.reached:
        st=past.commits[i].state
        if a in st:
            key[i]=past.bytes(i,d)
            vs[key[i]]=fh.Version((sec(st[a]),),frozenset((s.title,s.body) for b,s in st.items() if b!=a and doc(b)==d))
    steps={(key[p],key[i]) for i in key for p in past.commits[i].parents if p in key and key[p]!=key[i]}
    lines=[fh.Line(l.title,l.body,l.source!=l.target,l.to) for l in past.lines if l.source==a]
    return fh.unproved(a,vs,steps,lines) is None
def both(c): return product(c)==c.rule(ALL|{"slid"})
run.TABLES['drawn']={"the lines alone":run.ORACLE["the lines alone"],"the rule":Case.rule,"S":run.SLID["S   rule + slid in"],"PRODUCT":product,"product==S":both}
if __name__=='__main__': run.main()
