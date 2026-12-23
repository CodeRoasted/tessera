"""The Ledger ref is deleted. A clone whose mark is behind is told to push its own older head back, and then grants DEC-2
again, which another clone holds."""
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
    w.t("b", "mint", "dec", w.title())
    w.t("a", "mint", "dec", w.title())                    # DEC-2, unseen by b
    w.git("r.git", "update-ref", "-d", "refs/tessera/alloc/dec")
    w.follow("b", w.t("b", "mint", "dec", w.title()))
    w.t("b", "mint", "dec", w.title())
    broken = w.twice()
finally:
    w.close(); print("\n".join(w.log)); print("held by two documents:", broken)
print("VERDICT:", "broken" if broken else "held")
