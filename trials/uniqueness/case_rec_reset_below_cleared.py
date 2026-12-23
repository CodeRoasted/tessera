"""A clear records the counter DEC 2 in refs/tessera/cleared. `ledger reset --plan` in a clone whose mark is older does
not read it: it says `floor 1` and its `next:` puts a Ledger of counter 1 back, on which DEC-2 is granted again."""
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
    w.t("b", "mint", "dec", w.title())                    # DEC-1: b's mark stays here
    w.t("a", "mint", "dec", w.title())                    # DEC-2, never committed
    w.button("a", "t", "setup", "clear"); w.git("a", "commit", "-qm", "clear"); w.git("a", "push", "-q", "origin", "main")
    w.button("a", "a", "setup", "clear")                  # refs/tessera/cleared: DEC 2
    w.git("a", "revert", "--no-edit", "HEAD"); w.git("a", "push", "-q", "origin", "main")
    w.follow("b", w.t("b", "ledger", "reset", "dec", "--plan"))
    w.t("b", "mint", "dec", w.title())
    broken = w.twice()
finally:
    w.close(); print("\n".join(w.log)); print("held by two documents:", broken)
print("VERDICT:", "broken" if broken else "held")
