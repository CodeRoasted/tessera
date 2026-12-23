"""Clone a mints DEC-1 and has not landed it. Clone b writes a file by hand under that number, and does what `tessr check`
prints: its `next:`, then the staging that `tessr relink` asks for. b lands and syncs. Who holds DEC-1?"""
import sys; from lib import *; from oracle import *
w = World(Path(sys.argv[2]), Path(sys.argv[1]))
try:
    w.t("a", "mint", "dec", "tok001")
    p = w.root / "b/docs/dec/DEC-001-tok002.md"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text("# DEC-1 — tok002\n")
    w.git("b", "add", "-A")
    refused = w.t("b", "check", "--tree", "staged")
    w.sh("b", RUNS.search(refused.nexts[0])[1])
    w.git("b", "add", "-A"); after = w.t("b", "check", "--tree", "staged")
    w.git("b", "commit", "-qm", "b", "--no-verify"); w.git("b", "push", "-q", "origin", "main")
    main = w.t("b", "check", "--tree", "HEAD"); w.t("b", "sync")
    row = chain(w, "dec")[-1]
    w.git("a", "add", "-A"); w.t("a", "check", "--tree", "staged"); w.git("a", "commit", "-qm", "a", "--no-verify")
    w.t("a", "system", "fetch"); w.t("a", "check", "--tree", "HEAD")
    print("\n".join(w.log)); print("op:", row[2], "row:", row[3]); print("holders:", w.twice())
    print("VERDICT: " + ("broken" if after.rc == 0 and "tok002" in row[3] else "held"))
finally: w.close()
