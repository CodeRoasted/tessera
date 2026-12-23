import sys; from w import *
b,act,how=sys.argv[1:4]
r=R(b,f"p3b-{act}")
r.start({"old":text("old",600,True),"other":text("oth",550,True)},["old","other"]); r.v=0; r.v=1; r.list()
r.branch("refactor"); r.mv("other","third"); r.mv("old","other")
r.list("staged")
if act=="relink": r.t("relink NOTE-1 docs/notes/third.md")
elif act=="adopt":
    p=r.t("adopt docs/notes/third.md --plan")
    m=re.search(r"next: (tessr .*)",p.stdout+p.stderr); 
    r.t(m[1][6:])
elif act=="restore": r.x("git checkout origin/main -- docs/notes/old.md",show=True)
r.list("worktree"); p=r.t("check --tree staged") if act!="relink" else r.t("check --tree staged")
r.x("git add -A"); p=r.t("check --tree staged"); r.list("staged")
r.c("follow",push=False); r.land("refactor",how); r.t("check --tree default"); r.list(); r.t("sync"); r.t("check --tree default"); r.list()
