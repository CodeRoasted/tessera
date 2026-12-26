from mem import *
import zlib, struct
def A2(world,sc,K=200,N=42000):
    s=S(world,sc); a=s.blob(tip_doc()); b=s.blob(tip_doc()+b"\nmore\n"); paths=[b"docs/adr/x%d.md"%i for i in range(K)]
    for v in range(N): s.commit([(p,(a,b)[(v if i>=17 else v>>i)&1]) for i,p in enumerate(paths)])
    s.commit([(p,None) for p in paths]); s.done(relinks(K))
def CF(world,sc,n=3000,V=1):
    s=S(world,sc); conf=(sc.pub/CONFIGURATION).read_bytes()
    for v in range(V): s.commit([(CONFIGURATION.encode(),s.blob(b".".join([b"a"]*(n+v))+b" = 1\n"+conf))])
    s.commit([(CONFIGURATION.encode(),s.blob(conf))]); s.done()
def SD(world,sc,n=800000,V=1,line=b"## %d. t\n"):
    s=S(world,sc)
    for v in range(V): 
        d=(tip_doc()+b"\n"+b"\n".join(line%(i+10) for i in range(n)))[:(8<<20)-20-v]; s.commit([(s.doc,s.blob(d.rsplit(b"\n",1)[0]+b"\n"))])
    s.done()
def PL(world,sc,kind=0,mb=8,V=1,lines=0):
    """one document of mb MB with no heading of its own: short lines, blank lines, list items, quotes"""
    s=S(world,sc); unit=(b"a\n",b"\n",b"- a\n",b"> a\n",b"a *b* [c](d) `e`\n",b"|a|\n")[kind]
    for v in range(V): s.commit([(s.doc,s.blob(tip_doc()+b"\nv%d\n\n"%v+unit*(lines or ((mb<<20)-200)//len(unit))))])
    s.done()
def TI(world,sc,kind=0,mb=1,V=1):
    """one heading whose title is full of inline marks"""
    s=S(world,sc); unit=(b"*a ",b"[",b"`a``b",b"![a](",b"<a ",b"&amp;",b"_a*b")[kind]
    for v in range(V): s.commit([(s.doc,s.blob(tip_doc()+b"\n## 9. v%d "%v+unit*(((mb<<20)-200)//len(unit))+b"\n\nx\n"))])
    s.done()
def E4(world,sc,V=30,mb=7):
    s=S(world,sc)
    for v in range(V): s.commit([(s.doc,s.blob(tip_doc()+"\n## 9. \U0001F600{}{}\n\nx\n".format(v,"a"*(mb<<20)).encode()))])
    s.done()
def CH(world,sc,N=1000000):
    """a chain of small commits, straight into a pack stream of fast-import"""
    s=S(world,sc); base=g(world,sc,'rev-parse','refs/heads/main').encode()
    s.o.append(b"".join(b"commit refs/heads/main\nmark :%d\ncommitter <> %d +0000\ndata 0\n%s"%(10**7+v,v,b"from %s\n"%(base if v==0 else b":%d"%(10**7+v-1))) for v in range(N))); s.cur=b":%d"%(10**7+N-1)
    s.done(); print('commits',g(world,sc,'rev-list','--count','main'))
def g(world,sc,*a,i=None): return run_bounded(["git",*a],cwd=sc.pub_remote,env=world.env,input=i,capture_output=True,check=True).stdout.decode().strip()
def DEEP(world,sc,depth=12,entries=130000,name=215,V=2,junk=b"n"):
    """the document once stood under `depth` folders, each a list of just under 32 MB"""
    s=S(world,sc); 
    def tree(v):
        d=g(world,sc,"hash-object","-w","--stdin",i=tip_doc()+b"%d\n"%v); b=g(world,sc,"hash-object","-w","--stdin",i=b"x%d"%v); cur,mode,nm=d,"100644 blob","x.md"
        for k in range(depth):
            rows=[f"{mode} {cur}\t{nm}"]+[f"100644 blob {b}\tz{j:07d}{'n'*(name-8)}" for j in range(entries)]
            cur=g(world,sc,"mktree",i=("\n".join(rows)+"\n").encode()); mode,nm="040000 tree","d"
        return cur
    d=s.blob(tip_doc())
    for v in range(V): s.commit([(b"d",None)],raw=[b"M 040000 "+tree(v).encode()+b" d\n"])
    s.commit([(b"d",None)]); s.done("relink\tADR-1\t"+"d/"*depth+"x.md\n")
def FO(world,sc,n=500000,m=1000,alt=0,nm=6):
    """one move, beside a folder of n folders, all other before than after; m small trees on each side"""
    s=S(world,sc); b=g(world,sc,"hash-object","-w","--stdin",i=b"x"); 
    
    def small(j): return g(world,sc,"mktree",i=f"100644 blob {b}\tf{j}\n".encode())
    inp="".join(f"100644 blob {b}\tf{j}\n\n" for j in range(2*m)); t=g(world,sc,"mktree","--batch",i=inp.encode()).split()
    def big(o): return g(world,sc,"mktree",i="".join(f"040000 tree {t[o+(j//(m if o else 1))%m]}\t{('ab'[bool(o)] if alt else '')}{j:0{nm}d}\n" for j in range(n)).encode())
    A,B=big(0),big(m); d=s.blob(tip_doc())
    s.commit([(s.doc,None)],raw=[b"M 040000 "+A.encode()+b" many\n",b"M 100644 "+d+b" docs/adr/y.md\n"]); s.commit([(b"docs/adr/y.md",None),(s.doc,d)],raw=[b"M 040000 "+B.encode()+b" many\n"]); s.commit([(b"many",None)]); s.done()
def IDX(world,sc,k=12,mb=120,filler=100,kind=0):
    """k contents of mb MB, deltas of one another, from a remote that knows no filter"""
    g(world,sc,"config","uploadpack.allowfilter","false"); g(world,sc,"config","pack.window","0")
    s=S(world,sc); base=bytes(1024)*(mb*1024-1)
    root=g(world,sc,"hash-object","-w","--stdin",i=base+b"0")
    def var(n): return struct.pack('B',n) if n<128 else struct.pack('B',n&127|128)+var(n>>7)
    size=len(base)+1; oids=[]
    def oid_of(kb):
        h=hashlib.sha1(b"blob %d\0"%size); h.update(base+kb); return h.digest()
    # a pack made by hand: the first a whole, k children each a delta of it
    def hdr(t,n):
        out=bytearray(); c=(t<<4)|(n&15); n>>=4
        while n: out.append(c|128); c=n&127; n>>=7
        out.append(c); return bytes(out)
    objs=[]
    for i in range(1,k+1):
        kb=bytes([64+i]); o=oid_of(kb); oids.append(o.hex()); d=var(size)+var(size); left=len(base); at=0
        while left:
            n=min(left,0xffffff); d+=bytes([0x80|0x0f|0x70])+struct.pack('<I',at)+struct.pack('<I',n)[:3]; at+=n; left-=n
        d+=b"\x01"+kb; objs.append(hdr(7,len(d))+bytes.fromhex(root)+zlib.compress(d))
    objs.insert(0,hdr(3,size)+zlib.compress(base+b"0"))
    pk=b"PACK"+struct.pack('>II',2,len(objs))+b"".join(objs); pk+=hashlib.sha1(pk).digest()
    r=subprocess.run(["git","index-pack","--stdin"],cwd=sc.pub_remote,env=world.env,input=pk,capture_output=True); assert r.returncode==0,r.stderr
    tr=g(world,sc,"mktree",i="".join(f"100644 blob {o}\tb{i}\n" for i,o in enumerate([root,*oids])).encode())
    s.commit([(b"fill/f%d"%i,s.blob(b"f%d"%i)) for i in range(filler)],raw=[b"M 040000 "+tr.encode()+b" big\n"]); s.commit([(b"big",None),(b"fill",None)]); s.done()
def IDX2(world,sc,c=4,k=6,mb=120):
    g(world,sc,"config","uploadpack.allowfilter","false"); g(world,sc,"config","pack.depth","50")
    s=S(world,sc); base=bytes(1024)*(mb*1024-1); size=len(base)+1; pre=hashlib.sha1(b"blob %d\0"%size); pre.update(base)
    def oid(kb): h=pre.copy(); h.update(kb); return h.digest()
    def var(n): return struct.pack('B',n) if n<128 else struct.pack('B',n&127|128)+var(n>>7)
    def hdr(t,n):
        out=bytearray(); c=(t<<4)|(n&15); n>>=4
        while n: out.append(c|128); c=n&127; n>>=7
        out.append(c); return bytes(out)
    objs=[]; oids=[]
    for r in range(c):
        rb=bytes([33+r]); prev=oid(rb); oids.append(prev.hex()); objs.append(hdr(3,size)+zlib.compress(base+rb))
        for i in range(k):
            kb=bytes([64+r*k+i]); d=var(size)+var(size); left=len(base); at=0
            while left:
                n=min(left,0xffffff); d+=bytes([0xff])+struct.pack('<I',at)+struct.pack('<I',n)[:3]; at+=n; left-=n
            d+=b"\x01"+kb; objs.append(hdr(7,len(d))+prev+zlib.compress(d)); prev=oid(kb); oids.append(prev.hex())
    pk=b"PACK"+struct.pack('>II',2,len(objs))+b"".join(objs); pk+=hashlib.sha1(pk).digest()
    r=subprocess.run(["git","index-pack","--stdin"],cwd=sc.pub_remote,env=world.env,input=pk,capture_output=True); assert r.returncode==0,r.stderr
    tr=g(world,sc,"mktree",i="".join(f"100644 blob {o}\tb{i}\n" for i,o in enumerate(oids)).encode())
    s.commit([],raw=[b"M 040000 "+tr.encode()+b" big\n"]); s.commit([(b"big",None)]); s.done()
def DP(world,sc,depth=1000):
    """a moved file under depth folders"""
    s=S(world,sc); d=s.blob(tip_doc()); p=b"a/"*depth+b"x.md"
    s.commit([(s.doc,None),(p,d)]); s.commit([(p,None),(s.doc,d)]); s.done()
def LK(world,sc,n=300,depth=1):
    """n exact moves in a row, to paths that nothing records"""
    s=S(world,sc); d=s.blob(tip_doc()); last=s.doc
    for i in range(n): p=b"q/"*depth+b"p%d.md"%i; s.commit([(last,None),(p,d)]); last=p
    s.commit([(last,None),(s.doc,d)]); s.done()
def TIP(world,sc,kind=0,mb=8,n=0):
    """the hostile document at the tip itself: what check does"""
    s=S(world,sc); unit=(b"a\n",b"\n",b"- a\n",b"## %d. t\n")[kind]
    more=unit*(((mb<<20)-200)//len(unit)) if kind<3 else b"".join(unit%(i+10) for i in range(n))
    d=spelled(document(Section(3,"Second",SECOND.words))).encode()+b"\n"+more
    if os.environ.get('SRC'): world.env['PYTHONPATH']=os.environ['SRC']+'/src'
    world.tessr(sc.priv,'system','engine','stop')
    s.commit([(s.doc,s.blob(d)),(MOVES.encode(),s.blob((s.mv+spelled(goes(SECOND,3))).encode()))])
    fast(s.w,s.s,b"".join(x if x.endswith(b"\n") else x+b"\n" for x in s.o)+b"done\n")
    for cmd in (['system','fetch'],['check']):
        with Sampler(world) as m:
            p=spawn(world,sc,*cmd)
            try: o=p.communicate(timeout=100); 
            except subprocess.TimeoutExpired: p.kill(); o=('','TIMEOUT 100 s')
        print('##TIP',world.env.get('PYTHONPATH','')[-20:],cmd,m,p.returncode,o[1][:200],flush=True)
def TIPRUN(spec):
    n,_,a=spec.partition(':'); kw={x.split('=')[0]:int(x.split('=')[1]) for x in a.split(',') if x}; world=new()
    try: TIP(world,cited(world,[]),**kw)
    finally:
        for p,c in procs(world):
            if 'tessr' in c and os.path.exists(f'/proc/{p}'): os.kill(p,9)
        try: world.stop_all()
        except BaseException as e: print('!! stop',str(e)[:200])
def count(world):
    d=world.root/'cnt'; d.mkdir(); real=shutil.which('git',path=world.env['PATH'])
    (d/'git').write_text(f'''#!/bin/bash
case "$*" in *tessera/histories*) for w in "$@"; do case "$w" in log|cat-file|fetch|init|config|rev-parse|for-each-ref) echo $w >> {d}/log; break;; esac; done;; esac
exec {real} "$@"
'''); (d/'git').chmod(0o755); world.env['PATH']=path_first(d,world.env['PATH'])
def RUN(spec):
    n,_,a=spec.partition(':'); kw={x.split('=')[0]:int(x.split('=')[1]) for x in a.split(',') if x}
    world=new()
    try:
        sc=cited(world,[]); count(world) if os.environ.get('COUNT') else None; globals().setdefault('X',None); t=time.time(); globals()[n](world,sc,**kw); print('built %.0f'%(time.time()-t))
        fix(world,sc,label=spec)
        if os.environ.get('COUNT'): from collections import Counter; print('GITS',Counter((world.root/'cnt/log').read_text().split('\n')).most_common(8))
        L=[l for l in log(world,sc).splitlines() if 'ended in a failure' in l]
        if L: print('LOG',L[-1][:600])
    except BaseException as e: print('!!',spec,type(e),str(e)[:500])
    finally:
        for p,c in procs(world):
            if 'tessr' in c and os.path.exists(f'/proc/{p}'): os.kill(p,9)
        try: world.stop_all()
        except BaseException as e: print('!! stop',str(e)[:200])
if __name__=='__main__':
    for x in sys.argv[1:]: (TIPRUN if x.startswith('TIP') else RUN)(x)
