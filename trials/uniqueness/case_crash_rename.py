"""A validation killed after it wrote a draft's final file and before it deleted the draft file. Is what is left repaired by
the lines printed? `broken` here means: not by the commands alone; the last part shows that the words, done by hand, repair it."""
import sys; from lib import *; import sweep
src, root = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
def setup(at):
    w = World(root, src); w.git("a", "switch", "-qc", "f"); w.t("a", "draft", "start"); w.t("a", "mint", "dec", "tok001"); sweep.commit(w, "a")
    d = sweep.digest(w, "a", "draft", "stop"); w.git("a", "status"); w.log.clear(); w.kill_at("a", at); r = w.t("a", "draft", "stop", "--digest", d); s = w.steps("a"); w.unfault("a"); return w, r, s
w, r, steps = setup(0); w.close(); at = next(int(s.split()[0]) for s in steps if "os.remove" in s and "DEC-draft-" in s)
w, r, steps = setup(at)
try:
    w.log.append(f"(killed just before: {steps[-1]})"); w.sh("a", r.nexts[0]); w.git("a", "status", "--short")
    p = w.t("a", "draft", "stop", "--plan"); again = w.t("a", "draft", "stop", "--digest", re.search(r"^digest (\w+)", p.out, re.M)[1])
    s = w.t("a", "sync")                                              # the command its next: names
    stuck = again.rc != 0 and (w.root / "a/docs/dec/DEC-001-tok001.md").exists() and bool(list((w.root / "a/docs/dec").glob("DEC-draft*")))
    (w.root / "a/docs/dec/DEC-001-tok001.md").unlink(); w.log.append("[a] the final file moved away, by hand")
    p = w.t("a", "draft", "stop", "--plan"); done = w.t("a", "draft", "stop", "--digest", re.search(r"^digest (\w+)", p.out, re.M)[1]); sweep.commit(w, "a"); ck = w.t("a", "check", "--tree", "HEAD")
    print("\n".join(w.log)); print("by hand: rc", done.rc, "check", ck.rc, "two holders:", w.twice()); print("VERDICT:", "broken" if stuck else "held")
finally: w.close()
