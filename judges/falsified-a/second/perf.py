import sys,time
from tessr.documents import markdown as M
O,I,X='<<<<<<< a\n','=======\n','>>>>>>> b\n'
C={
'20000 shown':('~~~\n'+O+I+X+'~~~\n\n')*20000,
'20000 shown in one fence':'~~~\n'+(O+I+X)*20000+'~~~\n',
'100000 markers prose, O only':O*100000,
'100000 markers prose, whole':(O+I+X)*33333,
'33333 deep in a fence, first side':'~~~\n'+O*33333+(I+X)*33333+'~~~\n',
'33333 deep in a fence, second side':'~~~\n'+(O+I)*33333+X*33333+'~~~\n',
'33333 O I in fence, no X':'~~~\n'+(O+I)*33333+'~~~\n',
'20000 across fences':(O+'```js\n'+I+'```ts\n'+X+'x\n```\n\n')*20000,
'20000 O alone each in a fence, then X':('```\n'+O+'```\n')*20000+I+X,
'quote nest 200 + shown':'> '*200+'x\n\n~~~\n'+O+I+X+'~~~\n',
'40000 plain paras, one conflict':'text\n\n'*40000+O+I+X,
'40000 plain paras, none':'text\n\n'*40000,
}
for n,t in C.items():
    b=t.encode();a=time.perf_counter()
    try: d=M.parse(b,tables=True); r=len(getattr(d,'conflicts',[]))
    except RecursionError: r='RECURSION'
    print('%-40s %7d B %8.0f ms conflicts %s'%(n,len(b),1000*(time.perf_counter()-a),r)); sys.stdout.flush()
