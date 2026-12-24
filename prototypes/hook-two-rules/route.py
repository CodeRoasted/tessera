from hand1 import *
W=".tessera/ignore.toml"
def go(note,files,base={}):
    r=Repo("rt",{".tessera/registries.toml":conf(glob=False),"docs/adr/REC-1.md":rec(1,("Notes","A.")),"README.md":"x\n",**base})
    r.stage(files); show(r,note); q=r.tessr("check","--tree","staged"); print([l for l in (q.stdout+q.stderr).splitlines() if "gnore" in l or "taken" in l or "directive" in l or "next:" in l][:4], "hook", r.tessr("system","pre-commit").returncode); r.close()
if __name__=='__main__':
  go("directive, unknown id",{"a.md":"See REC-9 there. <!-- tessr:ignore A quotation of a former project -->\n"})
  go("directive line before, dead link",{"a.md":"<!-- tessr:ignore-next-line The page comes with the next release -->\nA [l](gone.md) here.\n"})
  go("directive in code",{"a.py":"x = 'REC-9'  # tessr:ignore a fixture\n"})
  go("item and finding together",{"a.md":"See REC-9.\n",W:ig(("E-CITE-UNKNOWN","a.md","REC-9",1))})
  go("item first",{W:ig(("E-CITE-UNKNOWN","a.md","REC-9",1))})
  go("finding first",{"a.md":"See REC-9.\n"})
  go("history pattern first",{".tessera/registries.toml":conf(glob=False,debt='history = ["old/**"]\n')})
  go("exclude and file together",{".tessera/registries.toml":conf(glob=False,debt='history = ["old/**"]\n'),"old/a.md":"See REC-9.\n"})
  go("then the file",{"old/a.md":"See REC-9.\n"},{".tessera/registries.toml":conf(glob=False,debt='history = ["old/**"]\n')})
