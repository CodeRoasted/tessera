"""One clone, its $GIT_DIR restored in place from a backup: `clone-id` still names this device and inode, and
`provisional.json` is the backup's, so the next draft takes a `k` already given. No chance is involved."""
import shutil
from dra_lib import run


def case(w):
    git, saved = w.root / "a/.git", w.root / "saved"
    w.draft("a", "e")                                                 # any earlier draft: the clone has drawn its id
    w.save("a"); w.t("a", "system", "engine", "stop"); shutil.copytree(git, saved, symlinks=True)
    w.log.append("[a] .git copied to a backup")
    w.draft("a", "f"); w.validate("a"); w.t("a", "system", "engine", "stop")
    for p in git.iterdir(): shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(saved, git, symlinks=True, dirs_exist_ok=True)    # the same directory, so the same inode
    w.log.append("[a] .git restored in place from the backup")
    w.git("a", "reset", "-q", "--hard"); w.git("a", "clean", "-qfd")
    w.draft("a", "g"); w.validate("a"); w.t("a", "check")


run(case, clones=("a",))
