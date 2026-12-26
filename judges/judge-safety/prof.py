"""proof on this repository's docs: parse cost per version, and alternatives"""
import subprocess, sys, time, cProfile, pstats
from tessr.citations import identity
from tessr.documents.forms import node_table
from tessr.config.config import *
from tessr.foundation.gitio import Git
from pathlib import Path
import tessr.config.config as C
p='docs/adr/ADR-026-the-command-line-a-short-daily-vocabulary-the-plumbing-under-groups.md'
ids=[l.split()[3] for l in subprocess.run(['git','log','--format=','--raw','--no-abbrev','--no-renames','-m','--',p],capture_output=True,text=True).stdout.splitlines()]
ids=[i for i in dict.fromkeys(ids) if set(i)!={'0'}]
blobs=[subprocess.run(['git','cat-file','blob',i],capture_output=True).stdout for i in ids]
state=C.state_from
print(len(blobs), sum(map(len,blobs))/len(blobs))
import inspect; print(inspect.signature(C.state_from))
import tomllib
st=C.state_from({'.tessera/registries.toml':tomllib.load(open('.tessera/registries.toml','rb'))},None,None)
reg=st.registries['adr']
git=Git(Path('.'))
git.object_format()
def T(f):
    s=time.perf_counter(); [f(b) for b in blobs]; return time.perf_counter()-s
print('node_table %.2f s'%T(lambda b:node_table(b,'ADR-26',reg.form,reg.slugs)))
print('node_facts %.2f s'%T(lambda b:identity.node_facts(git,b,'ADR-26',reg)))
from tessr.documents.markdown import top_headings
print('top_headings %.2f s'%T(top_headings))
pr=cProfile.Profile(); pr.enable(); [identity.node_facts(git,b,'ADR-26',reg) for b in blobs[:20]]; pr.disable()
pstats.Stats(pr).sort_stats('cumulative').print_stats(18)
