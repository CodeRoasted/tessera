"""The remote is rewound to counter 1; a's purge reads its own mark and leaves the floor DEC 2, then prints an undo that
names the rewound head. Every line followed is one tessr printed: the undo, then the plan's `next:`."""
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
    config = w.root / "a/.tessera/registries.toml"; declared = config.read_text()
    w.t("b", "mint", "dec", w.title()); one = w.git("r.git", "rev-parse", "refs/tessera/alloc/dec")
    w.t("a", "mint", "dec", w.title())                    # DEC-2, never landed
    w.git("r.git", "update-ref", "refs/tessera/alloc/dec", one)
    config.write_text(declared[:declared.index("[registries.dec]")] + declared[declared.index("[registries.not]"):]); w.land("a", "withdraw dec")
    purged = w.button("a", "dec", "ledger", "purge", "dec")
    config.write_text(declared); w.land("a", "declare dec again")
    undo = re.search(r"if this purge was a mistake: .*?, then (tessr .*)", purged.out)[1]
    w.follow("a", w.sh("a", undo))
    w.t("a", "mint", "dec", w.title())
    broken = w.twice()
finally:
    w.close(); print("\n".join(w.log)); print("held by two documents:", broken)
print("VERDICT:", "broken" if broken else "held")
