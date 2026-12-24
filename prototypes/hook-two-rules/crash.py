from hand1 import *
if __name__=="__main__":
    P='[registries.plans]\nprefix = "PLAN"\ntitle = "P"\ncounter_start = 1\n[registries.plans.storage]\nkind = "directory"\npath = "docs/plans"\n'
    d='debt = ["a.md"]\n'
    r=Repo("c2",{".tessera/registries.toml":conf(glob=False,remote="origin",debt=d),"docs/adr/REC-1.md":"# a\n","docs/plans/p.md":"# PLAN-1 — P\n","docs/plans/PLAN-1.md":"# P\n","a.md":"x\n"},remote=True)
    r.write({"docs/plans/p.md":None,"a.md":"See PLAN-2.\n",".tessera/registries.toml":conf(glob=False,remote="origin",extra=P,debt=d)}); r.commit("declared"); r.git("push","-q","origin","main")
    q=r.tessr("check","--tree","staged"); print(q.returncode,(q.stdout+q.stderr)[-1800:]); r.close()
