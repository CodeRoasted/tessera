import sys; from w import *
b=sys.argv[1]; commits=sys.argv[2]; how=sys.argv[3]
r=R(b,f"p3-{commits}-{how}")
r.start({"old":text("old",600,True),"other":text("oth",550,True)},["old","other"]); r.list()
r.branch("refactor")
if commits=="swap":
    r.mv("old","tmp",commit=False); r.mv("other","old",commit=False); r.mv("tmp","other",commit=False); r.c("swap")
elif commits=="swap3": r.mv("old","tmp"); r.mv("other","old"); r.mv("tmp","other")
else: r.mv("other","third",commit=commits=="2"); r.mv("old","other")
r.t("check --tree staged"); r.list("staged"); r.t("sync"); r.t("check --tree staged")
r.x("git diff --stat",show=True)
r.c("sync",push=False); r.land("refactor",how); r.t("check --tree default"); r.list(); r.t("sync"); r.t("check --tree default"); r.list()
