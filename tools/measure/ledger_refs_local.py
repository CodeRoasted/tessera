#!/usr/bin/env python3
"""Gate G6, local half: ledger refs pushed to and fetched from local bare remotes.

Usage: python3 tools/measure/ledger_refs_local.py <scratch-dir> [--runs N] [--json <path>]

Everything happens under <scratch-dir> (created, must not exist). Git runs with no system or global
configuration, so the results depend on the git binary only. Nothing touches any network remote.

Linux only: it counts git's file operations with strace and installs shell hooks; on another OS it prints that reason and exits 0 without measuring."""

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REGISTRY = "reg"
ALLOC = f"refs/tessera/alloc/{REGISTRY}"
RESET_PREFIX = f"refs/tessera/reset/{REGISTRY}/"
ZERO = "0" * 40


def git_env(home):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_AUTHOR_NAME": "g6", "GIT_AUTHOR_EMAIL": "g6@example.invalid",
        "GIT_COMMITTER_NAME": "g6", "GIT_COMMITTER_EMAIL": "g6@example.invalid",
        "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
        "LC_ALL": "C",
    })
    return env


class Lab:
    def __init__(self, root):
        self.root = root
        self.home = root / "home"
        self.home.mkdir(parents=True)
        self.env = git_env(self.home)
        self.counter = 0

    def git(self, cwd, *args, check=True, inp=None):
        proc = subprocess.run(["git", *args], cwd=cwd, env=self.env, input=inp,
                              capture_output=True, text=True)
        if check and proc.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} in {cwd} exited {proc.returncode}:\n{proc.stderr}")
        return proc

    def fresh(self, name):
        self.counter += 1
        return self.root / f"{self.counter:04d}-{name}"

    def bare(self, name, config=()):
        path = self.fresh(name)
        self.git(self.root, "init", "-q", "--bare", str(path))
        for key, value in config:
            self.git(path, "config", key, value)
        return path

    def clone_dir(self, name, remote):
        path = self.fresh(name)
        self.git(self.root, "init", "-q", str(path))
        self.git(path, "remote", "add", "origin", f"file://{remote}")
        return path

    def ledger_commit(self, repo, counter, entries, parents, op, salt=""):
        files = {
            "registry": f"{REGISTRY}\n",
            "counter": f"{counter}\n",
            "entries": "".join(f"{n}\tactive\tdocs/{n}.md\t{'0' * 40}\n" for n in entries),
            "op": f"{op}{salt}\n",
        }
        rows = []
        for name, body in sorted(files.items()):
            blob = self.git(repo, "hash-object", "-w", "--stdin", inp=body).stdout.strip()
            rows.append(f"100644 blob {blob}\t{name}\n")
        tree = self.git(repo, "mktree", inp="".join(rows)).stdout.strip()
        args = ["commit-tree", tree, "-m", f"ledger {REGISTRY} {op}{salt}"]
        for parent in parents:
            args += ["-p", parent]
        return self.git(repo, *args).stdout.strip()

    def chain(self, repo, length, salt, base=None):
        heads = []
        parent = base
        for index in range(1, length + 1):
            parent = self.ledger_commit(repo, index, range(1, index + 1),
                                        [parent] if parent else [], f"mint {index}", salt)
            heads.append(parent)
        return heads

    def remote_refs(self, remote):
        out = self.git(remote, "for-each-ref", "--format=%(refname) %(objectname)").stdout
        return {ref: sha for ref, sha in (line.split(" ") for line in out.splitlines() if line)}

    def ls_remote(self, clone):
        out = self.git(clone, "ls-remote", "origin").stdout
        refs = {}
        for line in out.splitlines():
            sha, ref = line.split("\t")
            refs[ref] = sha
        return refs

    def push_objects(self, clone, remote, ref, sha):
        self.git(clone, "push", "-q", "origin", f"{sha}:{ref}")


def rejection_class(stderr):
    patterns = [
        ("client: non-fast-forward", r"\[rejected\].*\(non-fast-forward\)"),
        ("client: fetch first", r"\(fetch first\)"),
        ("client: already exists", r"\(already exists\)"),
        ("client: stale info", r"\(stale info\)"),
        ("server: hook declined", r"(pre-receive hook declined|hook declined)"),
        ("server: failed to update/lock ref", r"(failed to update ref|cannot lock ref|failed to lock|incorrect old value)"),
        ("server: atomic transaction failed", r"atomic transaction failed"),
        ("atomic: push failed for a sibling ref", r"(atomic push failed|atomic push failure)"),
    ]
    found = [name for name, pattern in patterns if re.search(pattern, stderr)]
    return found or ["unclassified"]


# 1. A two-parent ledger commit on the alloc ref, pushed without force.

def property_one(lab):
    cases = []
    for server_name, config in (("default", ()), ("denyNonFastForwards", (("receive.denyNonFastForwards", "true"),))):
        def setup():
            remote = lab.bare(f"p1-{server_name}", config)
            seed = lab.clone_dir("p1-seed", remote)
            history_a = lab.chain(seed, 3, "-a")
            lab.push_objects(seed, remote, ALLOC, history_a[-1])
            clone = lab.clone_dir("p1-clone", remote)
            lab.git(clone, "fetch", "-q", "origin", f"{ALLOC}:refs/seen/{REGISTRY}")
            return remote, seed, clone, history_a

        def run_case(name, expected, remote, clone, sha, refspec_prefix=""):
            before = lab.remote_refs(remote).get(ALLOC)
            proc = lab.git(clone, "push", "origin", f"{refspec_prefix}{sha}:{ALLOC}", check=False)
            after = lab.remote_refs(remote).get(ALLOC)
            accepted = after == sha
            outcome = "accepted" if accepted else "refused"
            cases.append({
                "server": server_name, "case": name, "expected": expected, "observed": outcome,
                "exit": proc.returncode, "ref_moved": before != after,
                "refusal": None if accepted else rejection_class(proc.stderr),
                "agrees": None if expected is None else outcome == expected,
            })

        # P1a: E's parents are the remote head and a second, divergent history the clone holds.
        remote, seed, clone, history_a = setup()
        history_b = lab.chain(clone, 2, "-b")
        merge = lab.ledger_commit(clone, 5, range(1, 6), [history_a[-1], history_b[-1]], "reset 1")
        run_case("P1a two parents: remote head + divergent history", "accepted", remote, clone, merge)

        # P1b: the remote ref was deleted; E has the clone's last-seen head as only parent: a creation.
        remote, seed, clone, history_a = setup()
        lab.git(seed, "push", "-q", "origin", f":{ALLOC}")
        history_b = lab.chain(clone, 2, "-b")
        merge = lab.ledger_commit(clone, 5, range(1, 6), [history_a[-1], history_b[-1]], "reset 1")
        run_case("P1b remote ref deleted, two-parent E created", "accepted", remote, clone, merge)

        # P1c: the remote ref was force-replaced by an unrelated root; E's parents are that new head
        # and the head the clone saw. Two unrelated roots under one commit.
        remote, seed, clone, history_a = setup()
        history_c = lab.chain(seed, 2, "-c")
        lab.git(seed, "push", "-q", "origin", f"+{history_c[-1]}:{ALLOC}")
        lab.git(clone, "fetch", "-q", "origin", f"{ALLOC}:refs/seen/other")
        merge = lab.ledger_commit(clone, 5, range(1, 6), [history_c[-1], history_a[-1]], "reset 1")
        run_case("P1c remote replaced by an unrelated root, E merges both roots", "accepted", remote, clone, merge)

        # N1: the remote moved after the clone built E (a concurrent mint); E does not descend from it.
        remote, seed, clone, history_a = setup()
        history_b = lab.chain(clone, 2, "-b")
        merge = lab.ledger_commit(clone, 5, range(1, 6), [history_a[-1], history_b[-1]], "reset 1")
        moved = lab.ledger_commit(seed, 4, range(1, 5), [history_a[-1]], "mint 4")
        lab.push_objects(seed, remote, ALLOC, moved)
        lab.git(clone, "fetch", "-q", "origin", f"{ALLOC}:refs/seen/moved")
        run_case("N1 remote moved past E's parent, E pushed without force", "refused", remote, clone, merge)

        # N2: the same push forced (information: who enforces fast-forward on a custom ref).
        run_case("N2 the same push with force (information only)", None, remote, clone, merge, "+")
    return cases


# 2. --atomic of the alloc ref and a new reset ref, the reset ref refused.

PRE_RECEIVE_REFUSE = """#!/bin/sh
status=0
while read old new ref; do
  case "$ref" in refs/tessera/reset/*) echo "g6: reset ref refused by pre-receive" >&2; status=1;; esac
done
exit $status
"""

UPDATE_REFUSE = """#!/bin/sh
case "$1" in refs/tessera/reset/*) echo "g6: reset ref refused by update hook" >&2; exit 1;; esac
exit 0
"""


def install_hook(remote, name, body):
    path = remote / "hooks" / name
    path.write_text(body)
    path.chmod(0o755)


def property_two(lab):
    cases = []
    refusals = [
        ("pre-receive hook refuses refs/tessera/reset/*", "pre-receive"),
        ("update hook refuses refs/tessera/reset/*", "update"),
        ("reset ref already exists at an unrelated commit (non-fast-forward)", "exists"),
    ]
    for label, kind in refusals:
        for atomic in (True, False):
            remote = lab.bare(f"p2-{kind}")
            seed = lab.clone_dir("p2-seed", remote)
            history_a = lab.chain(seed, 3, "-a")
            lab.push_objects(seed, remote, ALLOC, history_a[-1])
            clone = lab.clone_dir("p2-clone", remote)
            lab.git(clone, "fetch", "-q", "origin", f"{ALLOC}:refs/seen/{REGISTRY}")
            history_b = lab.chain(clone, 2, "-b")
            merge = lab.ledger_commit(clone, 5, range(1, 6), [history_a[-1], history_b[-1]], "reset 1")
            reset_ref = RESET_PREFIX + "1"
            if kind == "pre-receive":
                install_hook(remote, "pre-receive", PRE_RECEIVE_REFUSE)
            elif kind == "update":
                install_hook(remote, "update", UPDATE_REFUSE)
            else:
                other = lab.chain(seed, 1, "-other")[-1]
                lab.push_objects(seed, remote, reset_ref, other)
                lab.git(clone, "fetch", "-q", "origin", f"{reset_ref}:refs/seen/reset")
            before = lab.remote_refs(remote)
            args = ["push"] + (["--atomic"] if atomic else []) + ["origin", f"{merge}:{ALLOC}", f"{merge}:{reset_ref}"]
            proc = lab.git(clone, *args, check=False)
            after = lab.remote_refs(remote)
            alloc_moved = before.get(ALLOC) != after.get(ALLOC)
            reset_moved = before.get(reset_ref) != after.get(reset_ref)
            expected_all_or_nothing = atomic or kind == "pre-receive"
            cases.append({
                "refusal": label, "atomic": atomic, "exit": proc.returncode,
                "alloc_moved": alloc_moved, "reset_moved": reset_moved,
                "all_or_nothing": alloc_moved == reset_moved,
                "expected_all_or_nothing": expected_all_or_nothing,
                "agrees": (alloc_moved == reset_moved) == expected_all_or_nothing and not reset_moved,
                "messages": rejection_class(proc.stderr),
            })
    return cases


# 3. Two atomic pushes racing to one reset ref.

SLOW_PRE_RECEIVE = """#!/bin/sh
cat >/dev/null
sleep 0.3
exit 0
"""


def race_once(lab, variant, slow):
    remote = lab.bare(f"race-{variant}")
    if slow:
        install_hook(remote, "pre-receive", SLOW_PRE_RECEIVE)
    seed = lab.clone_dir("race-seed", remote)
    history_a = lab.chain(seed, 3, "-a")
    alloc_a = ALLOC if variant == "shared-alloc" else f"refs/tessera/alloc/{REGISTRY}-a"
    alloc_b = ALLOC if variant == "shared-alloc" else f"refs/tessera/alloc/{REGISTRY}-b"
    for ref in {alloc_a, alloc_b}:
        lab.push_objects(seed, remote, ref, history_a[-1])
    reset_ref = RESET_PREFIX + "1"
    clients = {}
    for name, alloc in (("A", alloc_a), ("B", alloc_b)):
        clone = lab.clone_dir(f"race-{name}", remote)
        lab.git(clone, "fetch", "-q", "origin", f"{alloc}:refs/seen/alloc")
        side = lab.chain(clone, 1, f"-{name}")[-1]
        merge = lab.ledger_commit(clone, 4, range(1, 5), [history_a[-1], side], "reset 1", f"-{name}")
        clients[name] = {"clone": clone, "alloc": alloc, "merge": merge}
    before = lab.remote_refs(remote)
    procs = {}
    for name, client in clients.items():
        procs[name] = subprocess.Popen(
            ["git", "push", "--atomic", "origin", f"{client['merge']}:{client['alloc']}",
             f"{client['merge']}:{reset_ref}"],
            cwd=client["clone"], env=lab.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    results = {}
    for name, proc in procs.items():
        out, err = proc.communicate()
        results[name] = {"exit": proc.returncode, "stderr": err}
    seen = lab.ls_remote(clients["A"]["clone"])
    reset_value = seen.get(reset_ref)
    winners = [name for name, client in clients.items() if reset_value == client["merge"]]
    anomalies = []
    if len(winners) != 1:
        anomalies.append(f"reset ref at {reset_value}, winners {winners}")
    for name, client in clients.items():
        won = name in winners
        alloc_value = seen.get(client["alloc"])
        if won and alloc_value != client["merge"]:
            anomalies.append(f"{name} won the reset ref but its alloc ref is {alloc_value}")
        if not won and alloc_value == client["merge"]:
            anomalies.append(f"{name} lost the reset ref but its alloc ref moved to its commit")
        if not won and alloc_value != before.get(client["alloc"]) and variant == "separate-alloc":
            anomalies.append(f"{name} lost and its uncontested alloc ref changed")
        if won and results[name]["exit"] != 0:
            anomalies.append(f"{name} won with exit {results[name]['exit']}")
        if not won and results[name]["exit"] == 0:
            anomalies.append(f"{name} lost with exit 0")
    loser = [name for name in clients if name not in winners]
    return {
        "winner": winners[0] if len(winners) == 1 else None,
        "loser_refusal": rejection_class(results[loser[0]]["stderr"]) if len(loser) == 1 else None,
        "anomalies": anomalies,
    }


def property_three(lab, runs):
    summary = []
    for variant in ("shared-alloc", "separate-alloc"):
        for slow in (False, True):
            tally = {"variant": variant, "slow_pre_receive": slow, "runs": runs,
                     "wins": {"A": 0, "B": 0}, "loser_refusals": {}, "anomalies": []}
            for run in range(runs):
                result = race_once(lab, variant, slow)
                if result["winner"]:
                    tally["wins"][result["winner"]] += 1
                key = " + ".join(result["loser_refusal"] or ["none"])
                tally["loser_refusals"][key] = tally["loser_refusals"].get(key, 0) + 1
                tally["anomalies"] += [f"run {run}: {item}" for item in result["anomalies"]]
            summary.append(tally)
    return summary


# 4. A fetch of refs with no destination and --no-write-fetch-head.

def snapshot(git_dir):
    files, dirs = {}, {}
    for current, subdirs, names in os.walk(git_dir):
        rel_dir = os.path.relpath(current, git_dir)
        if rel_dir == "objects" or rel_dir.startswith("objects" + os.sep):
            subdirs[:] = []
            continue
        dirs[rel_dir] = os.stat(current).st_mtime_ns
        for name in names:
            path = Path(current) / name
            stat = path.lstat()
            digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "special"
            files[os.path.relpath(path, git_dir)] = (stat.st_size, stat.st_mtime_ns, digest)
    return files, dirs


def diff_snapshots(before, after):
    files_before, dirs_before = before
    files_after, dirs_after = after
    return {
        "added": sorted(set(files_after) - set(files_before)),
        "removed": sorted(set(files_before) - set(files_after)),
        "content_changed": sorted(p for p in files_before if p in files_after
                                  and files_before[p][2] != files_after[p][2]),
        "mtime_only_changed": sorted(p for p in files_before if p in files_after
                                     and files_before[p][2] == files_after[p][2]
                                     and files_before[p][1] != files_after[p][1]),
        "dir_mtime_changed": sorted(d for d in dirs_before if d in dirs_after and dirs_before[d] != dirs_after[d]),
    }


WRITE_CALL = re.compile(r'^(?:\[pid\s+\d+\]\s+|\d+\s+)?(\w+)\((.*)\)\s+=\s+(-?\d+)')


def traced_writes(trace_path, git_dir):
    """Successful syscalls creating, writing, renaming or removing a path: (outside objects/, under it)."""
    writes, object_writes = [], 0
    for line in Path(trace_path).read_text(errors="replace").splitlines():
        match = WRITE_CALL.match(line)
        if not match or int(match.group(3)) < 0:
            continue
        call, args = match.group(1), match.group(2)
        if call in ("openat", "open") and not re.search(r"O_WRONLY|O_RDWR|O_CREAT", args):
            continue
        for path in re.findall(r'"([^"]*)"', args):
            absolute = os.path.normpath(path if os.path.isabs(path) else os.path.join(git_dir.parent, path))
            if not absolute.startswith(str(git_dir) + os.sep) and absolute != str(git_dir):
                continue
            rel = os.path.relpath(absolute, git_dir)
            if rel == "objects" or rel.startswith("objects" + os.sep):
                object_writes += 1
                continue
            writes.append(f"{call} {rel}")
    return sorted(set(writes)), object_writes


def property_four(lab):
    cases = []
    scenarios = [
        ("F1 new objects, default configuration", (), [], 0),
        ("F2 the same fetch again, objects already present", (), [], 0),
        ("F3 auto-maintenance provoked (gc.auto=1, 300 loose objects)", (("gc.auto", "1"),), [], 300),
        ("F4 as F3 with --no-auto-maintenance", (("gc.auto", "1"),), ["--no-auto-maintenance"], 300),
    ]
    for label, config, extra, loose in scenarios:
        remote = lab.bare("p4-remote")
        seed = lab.clone_dir("p4-seed", remote)
        history = lab.chain(seed, 4, "-a")
        lab.push_objects(seed, remote, ALLOC, history[-1])
        lab.push_objects(seed, remote, RESET_PREFIX + "1", history[-2])
        clone = lab.clone_dir("p4-clone", remote)
        lab.git(clone, "commit", "-q", "--allow-empty", "-m", "a branch")
        lab.git(clone, "fetch", "-q", "origin")
        for key, value in config:
            lab.git(clone, "config", key, value)
        for index in range(loose):
            lab.git(clone, "hash-object", "-w", "--stdin", inp=f"loose {index}\n")
        if label.startswith("F2"):
            lab.git(clone, "fetch", "-q", "--no-write-fetch-head", "origin", ALLOC, RESET_PREFIX + "1")
        git_dir = clone / ".git"
        (git_dir / "FETCH_HEAD").unlink(missing_ok=True)
        time.sleep(0.05)
        before = snapshot(git_dir)
        objects_before = lab.git(clone, "count-objects", "-v").stdout
        trace = lab.root / f"trace-{lab.counter}.txt"
        proc = subprocess.run(
            ["strace", "-f", "-qq", "-o", str(trace), "-e",
             "trace=open,openat,creat,rename,renameat,renameat2,unlink,unlinkat,mkdir,mkdirat,link,linkat,symlink,symlinkat",
             "git", "fetch", *extra, "--no-write-fetch-head", "origin", ALLOC, RESET_PREFIX + "1"],
            cwd=clone, env=lab.env, capture_output=True, text=True)
        time.sleep(1.5)
        after = snapshot(git_dir)
        has_objects = all(lab.git(clone, "cat-file", "-e", sha, check=False).returncode == 0
                          for sha in history)
        diff = diff_snapshots(before, after)
        writes, object_writes = traced_writes(trace, git_dir)
        clean = not any(diff[key] for key in ("added", "removed", "content_changed", "mtime_only_changed"))
        cases.append({
            "case": label, "exit": proc.returncode, "objects_arrived": has_objects,
            "fetch_head_exists": (git_dir / "FETCH_HEAD").exists(),
            "files_outside_objects": len(before[0]),
            "diff": diff, "traced_writes_outside_objects": writes,
            "traced_writes_under_objects": object_writes,
            "no_persistent_write": clean, "no_transient_write": not writes,
            "objects_before": objects_before.split("\n")[0],
        })
    return cases


def main():
    if sys.platform != "linux":
        print("ledger_refs_local.py: Linux only (it counts git's file operations with strace and installs shell hooks); skipped", file=sys.stderr)
        sys.exit(0)
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--runs", type=int, default=50)
    parser.add_argument("--json", type=Path)
    options = parser.parse_args()
    options.scratch.mkdir(parents=True)
    lab = Lab(options.scratch.resolve())
    started = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    report = {
        "git": subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip(),
        "started": started,
        "property_1": property_one(lab),
        "property_2": property_two(lab),
        "property_3": property_three(lab, options.runs),
        "property_4": property_four(lab),
    }
    report["finished"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    text = json.dumps(report, indent=2)
    if options.json:
        options.json.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    sys.exit(main())
