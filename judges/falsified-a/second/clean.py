"""clean.py SEED N -- guides that hold no conflict of git's: whole examples in fences, single markers in prose, setext headings, quotes, lists, unfinished examples; what is refused"""
import random,sys,collections
from tessr.documents import markdown as M
R=random.Random(int(sys.argv[1]));st=collections.Counter();NEST=len(sys.argv)>3
T=['Merging','A line of text.','Then stage it.']
def whole(): return ['<<<<<<< '+R.choice(['HEAD','main']),'a',*(['||||||| base','o'] if R.random()<.2 else []),'=======','b','>>>>>>> side']
def el():
    k=R.randrange(13);f=R.choice(['```','~~~','````'])
    return ([f+R.choice(['','text']),*whole(),*(whole() if R.random()<.3 else []),f,''] if k<4 else
     ['<!--',*whole(),'-->',''] if k==4 else
     [R.choice(['<<<<<<< HEAD','<<<<<<<','<<<<<<< opens the first side, from HEAD.']),''] if k==5 else
     [R.choice(['>>>>>>> side','>>>>>>>','>>>>>>> closes the second side.','>>>>>>> a quote seven deep']),''] if k==6 else
     [R.choice(T),'=======',''] if k==7 else ['> > >>>>> q','> <<<<<<< HEAD','> =======','> >>>>>>> b',''] if k==8 else
     ['- <<<<<<< HEAD','- =======','- >>>>>>> side',''] if k==9 else
     [f,*R.choice([['<<<<<<< HEAD'],['======='],['>>>>>>> side'],['<<<<<<< HEAD','a','=======']]),f,''] if k==10 else
     ([f,*R.choice([['<<<<<<< o','a','=======',*whole(),'>>>>>>> outer'],['<<<<<<< o',*whole(),'=======','b','>>>>>>> outer']]),f,''] if NEST else [R.choice(T),'']) if k==11 else [R.choice(T),''])
ex=[]
for _ in range(int(sys.argv[2])):
    d=[l for _ in range(R.randint(2,8)) for l in el()]; t='\n'.join(d).encode(); st['docs']+=1
    ls=M.split_lines(t);root=M._parsed(ls,list(ls),True).root;code={n for a,z in M._code_blocks(root) for n in range(a,z+1)}
    out=[('O' if M.OPENING.match(l.text) else 'I' if M.MIDDLE.match(l.text) else 'X') for l in ls if l.number not in code and (M.OPENING.match(l.text) or M.MIDDLE.match(l.text) or M.CLOSING.match(l.text))]
    import re
    if re.search('O.*I.*X',''.join(out)): st['main refuses']+=1; continue
    got=M.parse(t,tables=True).conflicts
    if got: st['main accepts, refused']+=1; ex.append(('\n'.join(d),got))
print(sys.argv[1:],dict(st),file=sys.stderr); ex.sort(key=lambda x:len(x[0]))
for e in ex[:2]: print(e[0]);print(e[1])
