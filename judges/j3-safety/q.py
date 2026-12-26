import sys,time,hashlib,tomllib
sys.path.insert(0,sys.argv[1]+'/src')
from tessr.citations import identity; from tessr.config import config as C
class G:
    def object_oid(s,k,d): return hashlib.sha1(d).hexdigest()
raw=open('main/.tessera/registries.toml','rb').read(); reg=C.state_from({C.REGISTRIES_FILE:tomllib.loads(raw.decode())},None,raw).registries['adr']
def t(label,d):
    s=time.time(); identity.node_facts(G(),d,'ADR-1',reg); print(label,len(d)//1024,'KB %.1f s'%(time.time()-s),flush=True)
for n in (2000,4000,8000,16000): t(f'title of {n} "![a]("',b"# T\n\n## 9. "+b"![a]("*n+b"\n\nx\n")
for n in (5000,10000,20000): t(f'{n} headings',b"# T\n\n"+b"".join(b"## %d. t\n"%i for i in range(n)))
