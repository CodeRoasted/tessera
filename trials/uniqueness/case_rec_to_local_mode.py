"""The landed configuration moves to Local mode. Clone a, whose mark is behind b's grant, is told to restore its own older
head, and grants DEC-2, which b holds from the remote's Ledger."""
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


w = W(Path(sys.argv[2]) / Path(__file__).stem, Path(sys.argv[1]).resolve(), config=CONFIG[:CONFIG.index("[registries.not]")])
w.log.clear(); broken = {}
try:
    w.t("a", "mint", "dec", w.title())
    w.t("b", "mint", "dec", w.title())                    # DEC-2, unseen by a
    p = w.root / "a/.tessera/registries.toml"
    p.write_text(p.read_text().replace('name = "t"\n', 'name = "t"\ndefault_branch = "main"\n').replace('remote = "origin"', 'remote = ""'))
    w.git("a", "commit", "-qam", "Local mode"); w.git("a", "push", "-q", "origin", "main")
    w.follow("a", w.t("a", "mint", "dec", w.title()))
    w.t("a", "mint", "dec", w.title())
    broken = w.twice()
finally:
    w.close(); print("\n".join(w.log)); print("held by two documents:", broken)
print("VERDICT:", "broken" if broken else "held")
