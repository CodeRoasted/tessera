"""World outside pytest + helpers"""
import sys,os,tempfile,shutil,json
SRC=os.environ.get('SRC_TREE','/home/user/wt/verdict3')
sys.path[:0]=[SRC+'/tests',SRC+'/src']
os.environ['PYTHONPATH']=SRC+'/src'
from pathlib import Path
from support.world import World,index_root,write_lf
def world():
    r=Path(tempfile.mkdtemp(dir='/dev/shm',prefix='v3-')); return World(r)
def drop(w):
    w.stop_all(); shutil.rmtree(w.root,ignore_errors=True)
def cold(w,repo):
    w.tessr(repo,'system','engine','stop'); shutil.rmtree(index_root(repo),ignore_errors=True)
def errs(r):
    j=r.json()
    if 'errors' not in j: return [('REFUSED',json.dumps(j)[:600])]
    return [(e['code'],e['location'],e['expected'],[x for x in e.get('rewrites') or []]) for e in j['errors']]
