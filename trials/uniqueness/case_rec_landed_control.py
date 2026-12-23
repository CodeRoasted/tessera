"""The control of case_rec_landed_next: DEC-2 and DEC-3 both landed, the Ledger rewound to counter 1. A clone that never saw them, and has
fetched main, mints: trust refuses it, main gives DEC-2."""
import sys; sys.dont_write_bytecode = True
from lib import *


class W(World):
    def land(self, c, message):
        self.git(c, "commit", "-qam", message); self.git(c, "push", "-q", "origin", "HEAD:main")
    def button(self, c, key, *a):
        """A red button: its plan, then its apply with the key typed and the plan's digest."""
        digest = re.findall(r"^digest (\w+)", self.t(c, *a, "--plan").out, re.M)[-1]
        return self.t(c, *a, "--confirm", key, "--digest", digest)
    def follow(self, c, r):
        """The command a `next:` line prints: what follows its last `: `."""
        return self.sh(c, r.nexts[0].split(": ")[-1])


w = W(Path(sys.argv[2]) / Path(__file__).stem, Path(sys.argv[1]).resolve())
w.log.clear(); broken = {}
try:
    w.t("b", "mint", "dec", w.title()); one = w.git("r.git", "rev-parse", "refs/tessera/alloc/dec")
    w.t("a", "mint", "dec", w.title(), "--also", w.title()); w.git("a", "add", "docs"); w.land("a", "DEC-2 lands")
    w.git("r.git", "update-ref", "refs/tessera/alloc/dec", one); w.git("b", "fetch", "-q")
    w.t("b", "mint", "dec", w.title())
    broken = w.twice()
finally:
    w.close(); print("\n".join(w.log)); print("held by two documents:", broken)
print("VERDICT:", "broken" if broken else "held")
