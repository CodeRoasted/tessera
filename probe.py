"""Throwaway measurement, never merged. The answers are printed sealed."""
import os
import re
import subprocess
import sys
from pathlib import Path

out, here = [], Path.cwd()
NT = os.name == "nt"


def run(*argv, **env):
    done = subprocess.run([sys.executable, "-X", "utf8", *argv], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, **env})
    return done.stdout + done.stderr


def pytest(*argv, **env):
    return run("-m", "pytest", "-p", "no:cacheprovider", "-q", "-s", "-n", "4", "-rfEXs", "--tb=short", *argv, **env)


def keep(name, text):
    print("done", len(out), flush=True)
    out.append(f"##### {name}\n{text}")


if NT:
    keep("git", run("gitfact.py"))
source = here / "src/tessr/foundation/listedname.py"
SPELLING = "tests/doors/test_cli_next_from_any_folder.py"
for tree in ("82999ea1", "HEAD", "planted"):
    subprocess.run(["git", "checkout", "-q", "HEAD" if tree == "planted" else tree, "--", "src"], check=True)
    if tree == "planted":
        held = source.read_text("utf-8")
        line = "full, top = str(Path(os.path.realpath(stood), os.path.relpath(full, stood))), Path(os.path.realpath(worktree))"
        assert held.count(line) == 1
        source.write_text(held.replace(line, "full, top = os.path.realpath(full), Path(os.path.realpath(worktree))"), "utf-8")
    else:
        typed = here / f"typed-{tree}.json"
        said = "" if NT else pytest("tests/doors/test_probe_typed.py", TYPED_OUT=str(typed))
        keep(f"typed {tree}", (typed.read_text("utf-8") if typed.exists() else said[-6000:]))
        if NT:
            text = pytest("tests/doors/test_probe_places.py", "-n", "0")
            keep(f"places {tree}", "\n".join(re.findall(r"^(?:ROW|E  |FAILED|ERROR|\d+ ).*", text, re.M)))
    text = pytest(SPELLING)
    keep(f"tests {tree}", "\n".join(re.findall(r"^(?:E  |FAILED|XPASS|ERROR|SKIPPED|\d+ ).*", text, re.M)))
Path("answer.txt").write_text("\n".join(out), "utf-8")
subprocess.run(["openssl", "smime", "-encrypt", "-aes256", "-binary", "-in", "answer.txt", "-out", "answer.p7", "-outform", "PEM", "probe.crt"], check=True)
print("SEALED\n" + Path("answer.p7").read_text("ascii") + "END SEALED")
