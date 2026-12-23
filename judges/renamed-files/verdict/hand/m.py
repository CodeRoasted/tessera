from common import *
r=base("mint"); r.branch("w"); r.t("draft start",show=False); r.c("d",push=False); r.t("mint notes 'Hello'",show=False); r.x("git add -A"); print(repr((r.d/".tessera/moves").read_text() if (r.d/".tessera/moves").exists() else None)); print(r.x("git status --porcelain").stdout)
print(r.x("cat docs/notes/NOTE-draft*").stdout); r.t("adopt docs/notes/loose.md",show=False); print(repr((r.d/".tessera/moves").read_text()))
