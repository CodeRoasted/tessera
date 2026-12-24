import json,sys
for s in (1,2,3):
    m,w=json.load(open(f'/home/user/lab/verdict8/ord-{s}.json')); m.sort(key=lambda x:len(x[0]));w.sort(key=lambda x:len(x[0]))
    if m: print('-----MISSED',m[0][1]);print('\n'.join(f'{i} {l}' for i,l in enumerate(m[0][0].splitlines(),1)))
    if w: print('=====WRONG',w[0][1:]);print('\n'.join(f'{i} {l}' for i,l in enumerate(w[0][0].splitlines(),1)))
