import sys,cProfile,pstats,subprocess,time
from pathlib import Path
exec(open('../prof.py').read().split('import tomllib')[0].replace('state=C.state_from',''))
import tessr.config.config as C, tomllib
st=C.state_from({'.tessera/registries.toml':tomllib.load(open('.tessera/registries.toml','rb'))},None,None); reg=st.registries['adr']; git=Git(Path('.')); git.object_format()
def T(f,bs): s=time.perf_counter(); [f(b) for b in bs]; return time.perf_counter()-s
nt=lambda b:node_table(b,'ADR-26',reg.form,reg.slugs)
def has(b): return any(n.address=='ADR-26.2.24.1' for n in nt(b).nodes)
h=[b for b in blobs if has(b)]; print('versions',len(blobs),'holding it',len(h), 'table %.2f facts %.2f'%(T(nt,blobs),T(lambda b:identity.node_facts(git,b,'ADR-26',reg),blobs)))
print('masked docs', sum(any('](' in n.title for n in nt(b).nodes) for b in blobs))
from tessr.documents.markdown import top_headings, parse
print('parse %.2f top_headings %.2f'%(T(parse,blobs),T(top_headings,blobs)))
