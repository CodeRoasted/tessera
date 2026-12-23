import sys; from w import *
b=sys.argv[1]; mode=sys.argv[2]
r=R(b,f"p3c-{mode}"); r.v=0
shape="" if mode!="shape" else SHAPE
r.start({"old":text("old",600,True),"other":text("oth",550,True),"docs/cite.md":"# Cites\n\nThe old one is NOTE-1.\n\nThe oth one is NOTE-2.\n"},["old","other"],shape=shape); r.v=1
if mode=="two":
    r.branch("one"); r.mv("other","third"); r.t("check --tree staged"); r.land("one","squash"); r.t("sync"); r.c("rec")
    r.branch("two"); r.mv("old","other"); r.t("check --tree staged"); r.land("two","squash"); r.t("sync"); r.c("rec"); r.t("check --tree default"); r.list(); sys.exit()
r.branch("refactor"); r.mv("other","third"); r.mv("old","other"); r.t("check --tree staged")
r.t("relink NOTE-1 docs/notes/third.md"); r.c("follow",push=False); r.t("check --tree staged"); r.land("refactor","squash"); r.t("check --tree default"); r.t("sync"); r.c("rec"); r.t("check --tree default"); r.list()
