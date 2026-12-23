"""A clone's folder is put back in place from a backup (or a machine from its snapshot): `.git` keeps its inode, so
clone-id stands, and provisional.json counts again from the backup's k. Two drafts share one Provisional id, and the
second validation prints the first one's number."""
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


w = W(Path(sys.argv[2]) / Path(__file__).stem, Path(sys.argv[1]).resolve(), clones=("a",))
w.log.clear(); broken = {}
try:
    w.git("a", "switch", "-qc", "f"); w.t("a", "draft", "start"); w.git("a", "add", "-A"); w.git("a", "commit", "-qm", "draft")
    w.t("a", "system", "engine", "stop"); a, bak = w.root / "a", w.root / "bak"; shutil.copytree(a, bak, symlinks=True)
    w.t("a", "mint", "dec", w.title()); w.git("a", "add", "-A"); w.git("a", "commit", "-qm", "f"); w.git("a", "push", "-q", "origin", "f")
    w.t("a", "system", "engine", "stop"); shutil.rmtree(a / "docs")
    for p in (a / ".git").iterdir(): shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(bak, a, symlinks=True, dirs_exist_ok=True); w.log.append("[a] the folder is restored in place from the backup")
    w.git("a", "switch", "-qc", "g"); w.t("a", "mint", "dec", w.title())
    w.follow("a", w.t("a", "draft", "stop", "--plan")); w.git("a", "add", "-A"); w.git("a", "commit", "-qm", "g")
    w.git("a", "fetch", "-q"); w.git("a", "switch", "-q", "-C", "f", "origin/f")
    w.follow("a", w.t("a", "draft", "stop", "--plan"))
    broken = w.twice()
finally:
    w.close(); print("\n".join(w.log)); print("held by two documents:", broken)
print("VERDICT:", "broken" if broken else "held")
