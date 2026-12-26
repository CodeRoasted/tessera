from mem import *
def big(world,sc,F=100000,N=5000,flat=0):
    import random; rnd=random.Random(1)
    s=S(world,sc); d=s.blob(tip_doc())
    names=[(b"src/m%d/f%d.txt"%(i%300,i) if not flat else b"src/f_%060d.txt"%i) for i in range(F)]
    s.commit([(p,s.blob(b"file %d\n"%i)) for i,p in enumerate(names)])
    for v in range(N):
        ch=[(p,s.blob(b"e%d %d\n"%(v,j))) for j,p in enumerate(rnd.sample(names,4))]
        if v%50==0: ch.append((s.doc,s.blob(tip_doc()+b"\nedit %d\n"%v)))
        s.commit(ch)
    s.commit([(b"src",None)]) if False else None
    # an honest move of the document to another file name, then the section's move
    s.done()
if __name__=='__main__': pass
