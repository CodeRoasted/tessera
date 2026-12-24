"""A clone shallow at the Horizon, B its boundary: an old page edited beside its citing line; the same moved; on three builds."""
exec(open("/home/user/lab/verdict7/hand7/c.py").read().split("for k,f in S.items():")[0])
import w
def go(build):
    print("== build",build)
    c=cfg(PAGES); r=R("new","shallow-"+build,verbose=False); r.env["PYTHONPATH"]={"this":BUILDS["new"],"before":"/home/user/lab/verdict2/full","main0e2b":"/home/user/lab/verdict2/main"}[build]+"/src"
    r.start({"NOTE-1":"# One\n","docs/a.md":pg("a")+"\nmore\nwords\nhere\n","docs/b.md":pg("b")+"\nmore\nwords\nfor b\n","guide/z.md":"# z\n"},[],cfg=c,shape=None); r.t("sync",show=False); r.c("ad"); h=r.x("git rev-parse HEAD").stdout.strip(); r.x(f"git push -q origin {h}^:refs/tags/behind")
    r.w(".tessera/registries.toml",c%SH+f'\n[horizon]\nstart = "{h}"\n'); r.c("shape")
    def both(l,want):
        r.x("git fetch -q"); refs(r,l+", full",want); s=r.root/"s"; shutil.rmtree(s,ignore_errors=True); r.x(f"git clone -q --shallow-exclude=behind --no-tags file://{r.root}/remote.git s",cwd=r.root); refs(r,l+", shallow at the Horizon",want,cwd=s)
    both("nothing edited",[])
    r.w("docs/a.md",pg("a")+"\nmore\nwords\nTHERE\n"); r.c("edit beside"); both("a edited on a line that cites nothing",[])
    r.x("git mv docs/b.md docs/n.md"); r.w("docs/n.md",pg("b")+"\nmore\nwords\nFOR b\n"); r.c("mv edit"); both("b moved and edited beside",[])
    r.x("git rm -q docs/a.md"); r.c("rm"); r.w("docs/a.md",r.x("git show HEAD~1:docs/n.md").stdout.replace("FOR","fur")); r.x("git rm -q --cached docs/n.md; rm docs/n.md"); r.c("n onto a, edited"); both("n onto a's name, edited beside",[])
for x in sys.argv[1:]: go(x)
