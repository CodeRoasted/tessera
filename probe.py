import subprocess, sys
for tree in ("HEAD", "82999ea1"):
    subprocess.run(["git", "checkout", "-q", tree, "--", "src"], check=True)
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider", "tests/doors/test_probe_junction.py"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("PROBE ==", tree)
    for line in done.stdout.splitlines():
        if "PROBE" in line or line.startswith("E  ") or " passed" in line or " failed" in line: print(line[:400])
subprocess.run(["git", "checkout", "-q", "HEAD", "--", "src"], check=True)
