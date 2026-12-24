"""of the files ord.py missed: what main says, and what a rule 'refuse too where a marker line set aside by none stands outside code in a file that shows a conflict' says; its false alarms on clean documents"""
import json,re,sys
from tessr.documents import markdown as M
def left(t):
    b=t.encode();ls=M.split_lines(b);root=M._parsed(ls,list(ls),True).root;bl=M._code_blocks(root)
    ms=[(l.number,l.text) for l in ls if M.OPENING.match(l.text) or M.MIDDLE.match(l.text) or M.CLOSING.match(l.text)]
    sh=set()
    for a,z in bl: sh|=M._shown([m for m in ms if a<=m[0]<=z])
    lo=[m for m in ms if m[0] not in sh and not M.MIDDLE.match(m[1])]
    out=[m for m in lo if not any(a<=m[0]<=z for a,z in bl)]
    return bool(lo),bool(out),bool(sh)
n=a=o=0
for s in (1,2,3):
    for t,_ in json.load(open(f'ord-{s}.json'))[0]:
        x=left(t);n+=1;a+=x[0];o+=x[1] and x[2]
print('missed',n,'a leftover marker anywhere',a,'a leftover < or > outside code',o)
