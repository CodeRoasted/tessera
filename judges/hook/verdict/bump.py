"""The bump 14 -> 15 through the hook over a HEAD the published dev6 wrote, with old shape findings; Local and remote."""
import subprocess, sys, shutil, os
from pathlib import Path
from journeys import cfg
DEV6 = "/home/user/lab/dev6/bin/tessr"; SRC = os.environ.get("SRC", "/home/user/wt/verdict6/src"); T = Path("/home/user/lab/trials/verdict6/bump")
SH = lambda enforce, f: f'[registries.dec.shape]\n{enforce}max_lines = 4\n' + (f'[[registries.dec.shape.fields]]\nname = "Status"\n' if f else "")
for remote in (False, True):
    for enforce in ("", 'enforce = "new"\n'):
        for field in (False, True):
            shutil.rmtree(T, ignore_errors=True); (T / "r").mkdir(parents=True); (T / "bin").mkdir()
            (T / "bin/tessr").write_text(f'#!/bin/sh\nPYTHONPATH={SRC} exec {sys.executable} -m tessr "$@"\n'); (T / "bin/tessr").chmod(0o755)
            env = {**os.environ, "HOME": str(T), "XDG_RUNTIME_DIR": str(T), **{f"GIT_{w}_{k}": v for w in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "a"), ("EMAIL", "a@b"))}}; env.pop("PYTHONPATH", None)
            def sh(c, path=None, ok=True):
                r = subprocess.run(["bash", "-c", c], cwd=T / "r", env={**env, "PATH": f"{path}:{env['PATH']}" if path else env["PATH"]}, capture_output=True, text=True)
                if ok and r.returncode: print("!!", c, r.stdout[-600:], r.stderr[-600:])
                return r
            def w(p, t): f = T / "r" / p; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t)
            O = "origin" if remote else ""
            c14 = cfg(remote=O, more="").replace("schema = 15", "schema = 14")
            sh("git init -q -b main" + (f" && git init -q --bare -b main ../o.git && git remote add origin ../o.git" if remote else ""))
            w(".tessera/registries.toml", c14); w("docs/dec/DEC-1.md", "# A\n\none\n"); w("docs/dec/DEC-2.md", "# B\n\none\n"); w("README.md", "See DEC-9.\n"); push = " && git push -q -u origin main" if remote else ""
            sh("git add -A && git commit -qm 0" + push); r = sh(f"{DEV6} setup converge"); sh("git add -A && git commit -qm 1 --allow-empty" + push)
            w(".tessera/registries.toml", c14 + SH(enforce, field)); sh("git add -A && git commit -qm shape" + push)
            w("docs/dec/DEC-1.md", "# A\n\none\n\n\n\n\n\nlonger\n"); sh("git add -A && git commit -qm grown" + push)
            print(f"#### {'remote' if remote else 'local'} {enforce.strip() or 'all'} field={field}; dev6 on HEAD:", [l for l in sh(f"{DEV6} check --tree HEAD 2>&1", ok=False).stdout.splitlines() if "error[" in l]); sh(f"{DEV6} system engine stop", ok=False)
            B = T / "bin"; sh("tessr setup hooks", B, False)
            w(".tessera/registries.toml", (c14 + SH(enforce, field)).replace("schema = 14", "schema = 15")); r = sh("git add -A && git commit -qm bump", B, False); print("  bump:", r.returncode, *[f"\n     {l[:90]}" for l in (r.stdout + r.stderr).splitlines() if "error[" in l])
            f = sh("tessr check --tree staged 2>&1", B, False); print("  full:", *[f"\n     {l[:90]}" for l in f.stdout.splitlines() if "error[" in l])
            if r.returncode:
                w("docs/dec/DEC-1.md", "# A\n\n**Status:** x\n" if field else "# A\n\none\n"); w("docs/dec/DEC-2.md", "# B\n\n**Status:** x\n" if field else "# B\n\none\n"); r = sh("git add -A && git commit -qm 'bump and repair'", B, False); print("  repaired beside:", r.returncode, *[f"\n     {l[:90]}" for l in (r.stdout + r.stderr).splitlines() if "error[" in l or "next:" in l])
            if remote: sh("git push -q", B)
            w("n.txt", "1"); r = sh("git add -A && git commit -qm after", B, False); print("  after:", r.returncode, (r.stdout + r.stderr)[:300]); sh("tessr system engine stop", B, False)
