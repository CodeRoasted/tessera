"""What the draft and adoption cases share: the validation a person runs, and the last lines of a case."""
import re, shutil, sys, traceback
from pathlib import Path
from lib import World, TOK


class D(World):
    def save(self, c, msg="work"):
        self.git(c, "add", "-A"); self.git(c, "commit", "-qm", msg, check=False); self.git(c, "push", "-q", "-u", "origin", "HEAD", check=False)
    def validate(self, c):
        """Commit the branch, run the plan, run its printed digest line, commit what it wrote."""
        self.save(c, "draft"); r = self.t(c, "draft", "stop", "--plan")
        m = re.search(r"tessr draft stop --digest \w+", r.out)
        r = self.sh(c, m[0]) if m else r
        self.save(c, "validated"); return r
    def draft(self, c, branch, reg="dec", start="main"):
        self.git(c, "switch", "-qc", branch, start); self.t(c, "draft", "start"); return self.t(c, "mint", reg, self.title())
    def land(self, c, branch, how="merge"):
        self.git(c, "switch", "-q", "main"); self.git(c, "pull", "-q", "--ff-only", "origin", "main")
        self.git(c, "merge", "-q", "--no-edit", branch); self.git(c, "push", "-q", "origin", "main")


def run(case, **world):
    w = D(Path(sys.argv[2]), Path(sys.argv[1]), **world); quiet = len(w.log)
    try:
        found = case(w); shown = len(w.log); twice = found if found is not None else w.twice()
        print("\n".join(w.log[quiet:shown])); print("two holders:", twice); print("VERDICT:", "broken" if twice else "held")
    except Exception: print("\n".join(w.log[quiet:])); traceback.print_exc(); print("VERDICT: error")
    finally: w.close()
