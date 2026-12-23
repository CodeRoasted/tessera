#!/usr/bin/env python3
"""Run the models of this folder with TLC, and print one row for each .cfg file.

  python3 run.py --jar tla2tools.jar [--wrap CMD] [--workers N] [--only TEXT]... [folder]...

The first line of a .cfg file says what its run must end in. A broken-*.cfg is run twice: as it is, and as its own
control, with Broken = "none", which must pass. The script exits 1 when a run ends in anything else.
"""

import argparse
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
LIMIT = 600  # seconds one run may take


def run(cfg_text, module, args):
    """The end of one run: what TLC said, its distinct states, its seconds and its whole output."""
    with tempfile.TemporaryDirectory() as tmp:
        cfg = pathlib.Path(tmp, "run.cfg")
        cfg.write_text(cfg_text)
        shutil.copy(module, tmp)  # TLC writes files beside the module it reads
        command = [*shlex.split(args.wrap), "timeout", str(args.limit), "java", "-XX:+UseParallelGC", f"-Xmx{args.memory}", "-cp", args.jar,
                   "tlc2.TLC", "-workers", str(args.workers), "-metadir", tmp, "-config", str(cfg),
                   module.name]
        start = time.time()
        done = subprocess.run(command, cwd=tmp, capture_output=True, text=True, check=False)
    out = done.stdout + done.stderr
    ended = re.search(r"Finished in (?:(\d+)h )?(?:(\d+)min )?(\d+)s", out)
    seconds = sum(int(n or 0) * k for n, k in zip(ended.groups(), (3600, 60, 1))) if ended else time.time() - start
    states = re.findall(r"([\d,]+) distinct states found", out)
    broken = re.search(r"Invariant (\w+) is violated", out)
    if done.returncode == 124:
        end, seconds = "no end in time", args.limit
    elif broken:
        end = f"a violation of {broken.group(1)}"
    elif "No error has been found" in out:
        end = "no error"
    else:
        end = "TLC failed"
    return end, states[-1].replace(",", "") if states else "-", seconds, out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jar", required=True)
    parser.add_argument("--wrap", default="", help="a command put before java")
    parser.add_argument("--workers", default=4, type=int)
    parser.add_argument("--memory", default="6g")
    parser.add_argument("--limit", default=LIMIT, type=int, help="seconds one run may take")
    parser.add_argument("--only", action="append", default=[], help="run the files whose name holds this text")
    parser.add_argument("--show", action="store_true", help="print TLC's output of each run")
    parser.add_argument("folders", nargs="*", default=["number-grants", "number-drafts", "number-homes"])
    args = parser.parse_args()
    args.jar = str(pathlib.Path(args.jar).resolve())
    bad = 0
    print("| File | Expected | Ended in | Distinct states | Seconds |\n|---|---|---|---:|---:|", flush=True)
    for folder in args.folders:
        module = next((HERE / folder).glob("Number*.tla"))
        for cfg in sorted((HERE / folder).glob("*.cfg")):
            if args.only and not any(text in cfg.name for text in args.only):
                continue
            text = cfg.read_text()
            wanted = re.match(r"\\\* Expect (no error|a violation of \w+)", text).group(1)
            runs = [(cfg.stem, text, wanted)]
            if cfg.stem.startswith("broken-"):
                control = re.sub(r'(?m)^  Broken = .*$', '  Broken = "none"', text)
                runs.append((f"{cfg.stem}, its control", control, "no error"))
            for name, body, want in runs:
                end, states, seconds, out = run(body, module, args)
                bad += end != want
                mark = "" if end == want else " **WRONG**"
                print(f"| {folder}/{name} | {want} | {end}{mark} | {states} | {seconds:.0f} |", flush=True)
                if args.show or end == "TLC failed":
                    print(out)
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
