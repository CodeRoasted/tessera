"""Local mode, then a remote is added and lands before the Ledger is published: a fresh clone mints first, on a Ledger it
starts, and grants DEC-1 again."""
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


w = W(Path(sys.argv[2]) / Path(__file__).stem, Path(sys.argv[1]).resolve(), clones=("a",), remote=None,
      config=CONFIG[:CONFIG.index("[registries.not]")].replace("schema = 15\n", "schema = 15 \n").replace('name = "t"', 'name = "t"\ndefault_branch = "main"'))
w.log.clear(); broken = {}
try:
    w.t("a", "mint", "dec", w.title())                    # DEC-1, in Local mode, not landed
    p = w.root / "a/.tessera/registries.toml"
    p.write_text(p.read_text().replace('default_branch = "main"\n', "").replace('remote = ""', 'remote = "origin"'))
    w.git("a", "commit", "-qam", "a remote"); w.git("a", "push", "-q", "origin", "main")
    w.clone("b"); w.t("b", "mint", "dec", w.title())
    w.t("a", "setup", "converge")
    broken = w.twice()
finally:
    w.close(); print("\n".join(w.log)); print("held by two documents:", broken)
print("VERDICT:", "broken" if broken else "held")
