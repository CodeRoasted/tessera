import sys,subprocess; sys.path.insert(0,sys.argv[1])
from tessr.config import config as c; from tessr.foundation.gitio import Git; from pathlib import Path
from dataclasses import replace
g=Git(Path(sys.argv[2])); data=subprocess.run(['git','show','HEAD~3:'+c.REGISTRIES_FILE],cwd=sys.argv[2],capture_output=True).stdout
_,d=c.validate_documents({c.REGISTRIES_FILE:data},replace(c.format_context(g),released=True)); print([(x.code,x.location,x.message) for x in d])
