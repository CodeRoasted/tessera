import sys,struct,zlib,hashlib,subprocess,os
# chain or star of deltas, straight into index-pack
k,mb,kind,thr=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3],sys.argv[4]
base=bytes(1024)*(mb*1024-1); size=len(base)+1
def var(n): return struct.pack('B',n) if n<128 else struct.pack('B',n&127|128)+var(n>>7)
def hdr(t,n):
    out=bytearray(); c=(t<<4)|(n&15); n>>=4
    while n: out.append(c|128); c=n&127; n>>=7
    out.append(c); return bytes(out)
def oid(kb): h=hashlib.sha1(b"blob %d\0"%size); h.update(base+kb); return h.digest()
root=oid(b"0"); prev=root; objs=[hdr(3,size)+zlib.compress(base+b"0")]
for i in range(1,k+1):
    kb=bytes([64+i%100]) ; d=var(size)+var(size); left=len(base); at=0
    while left:
        n=min(left,0xffffff); d+=bytes([0xff])+struct.pack('<I',at)+struct.pack('<I',n)[:3]; at+=n; left-=n
    d+=b"\x01"+kb; objs.append(hdr(7,len(d))+prev+zlib.compress(d)); 
    if kind in('chain','rev'): prev=oid(kb)
if kind.startswith('multi'):
    c=int(kind[5:]); objs=[]
    for r in range(c):
        rb=bytes([33+r]); prev=oid(rb); objs.append(hdr(3,size)+zlib.compress(base+rb))
        for i in range(k):
            kb=bytes([64+r*k+i]); d=var(size)+var(size); left=len(base); at=0
            while left:
                n=min(left,0xffffff); d+=bytes([0xff])+struct.pack('<I',at)+struct.pack('<I',n)[:3]; at+=n; left-=n
            d+=b"\x01"+kb; objs.append(hdr(7,len(d))+prev+zlib.compress(d)); prev=oid(kb)
if kind=='rev': objs=objs[::-1]
pk=b"PACK"+struct.pack('>II',2,len(objs))+b"".join(objs); pk+=hashlib.sha1(pk).digest(); print('pack',len(pk)//1024,'KB')
for cmd in (["index-pack","--stdin"],["unpack-objects","-q"]):
    p=subprocess.run(["/usr/bin/time","-f","%M KB %e s","git","-c",f"pack.threads={thr}",*cmd] if os.path.exists('/usr/bin/time') else ["python3","-c","import resource,subprocess,sys;r=subprocess.run(sys.argv[1:]).returncode;print(r,resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss//1024,'MB',file=sys.stderr)","git","-c",f"pack.threads={thr}",*cmd],cwd="ip",input=pk,capture_output=True,env={**os.environ,"GIT_ALLOC_LIMIT":"128m"})
    print(kind,thr,cmd,p.returncode,p.stdout[:60],p.stderr[-300:],flush=True); subprocess.run("rm -rf ip; git init -q --bare ip",shell=True)
