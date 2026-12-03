#!/usr/bin/env python3
"""Gate G6, GitHub half: ledger refs pushed to and fetched from a scratch GitHub repository.

Usage: python3 ledger_refs_github.py <scratch-dir> --remote <https url> [--runs N] [--json <path>]

Adapted from tessr tools/measure/ledger_refs_local.py. Git runs with no system or global configuration;
the only configuration injected is a credential helper (gh), through GIT_CONFIG_COUNT, so no token
ever appears in a URL, an argument or this script's output. Every ref this script creates carries the
run id; refs/probe-archive/*, refs/heads/main and refs/tessera/alloc/burst are refused by the push
wrapper itself, and every ls-remote checks that the two probe-archive heads are unchanged.

Linux only: it counts git's file operations with strace; on another OS it prints that reason and exits 0 without measuring."""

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

PROTECTED_PREFIXES = ("refs/probe-archive/",)
PROTECTED_REFS = ("refs/heads/main", "refs/tessera/alloc/burst", "HEAD")
PROBE_ARCHIVE = {
    "refs/probe-archive/alloc/adr": "a04915fddc40560cd60f36a484b8887e4d2d2390",
    "refs/probe-archive/alloc/dn": "07f147afa55e215bcfa575aef1784f55096c54a9",
}
SECRET = re.compile(r"(gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|(?i:authorization:\s*\S+(\s+\S+)?))")


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def redact(text):
    return SECRET.sub("<redacted>", text)


def git_env(home):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({
        "HOME": str(home),
        "GH_CONFIG_DIR": str(Path.home() / ".config" / "gh"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "credential.helper",
        "GIT_CONFIG_VALUE_0": "!/usr/bin/gh auth git-credential",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_AUTHOR_NAME": "g6", "GIT_AUTHOR_EMAIL": "g6@example.invalid",
        "GIT_COMMITTER_NAME": "g6", "GIT_COMMITTER_EMAIL": "g6@example.invalid",
        "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
        "LC_ALL": "C",
    })
    return env


class GuardError(RuntimeError):
    pass


class Lab:
    def __init__(self, root, remote_url, run_id):
        self.root = root
        self.remote_url = remote_url
        self.run_id = run_id
        self.home = root / "home"
        self.home.mkdir(parents=True)
        self.env = git_env(self.home)
        self.counter = 0
        self.created = set()
        self.pushes = 0

    def git(self, cwd, *args, check=True, inp=None, env=None):
        proc = subprocess.run(["git", *args], cwd=cwd, env=env or self.env, input=inp,
                              capture_output=True, text=True)
        if check and proc.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} in {cwd} exited {proc.returncode}:\n{redact(proc.stderr)}")
        return proc

    def fresh(self, name):
        self.counter += 1
        return self.root / f"{self.counter:04d}-{name}"

    def clone_dir(self, name):
        path = self.fresh(name)
        self.git(self.root, "init", "-q", str(path))
        self.git(path, "remote", "add", "origin", self.remote_url)
        return path

    def ref(self, kind, case, suffix=""):
        if kind == "alloc":
            return f"refs/tessera/alloc/g6-{case}-{self.run_id}{suffix}"
        return f"refs/tessera/reset/g6-{case}-{self.run_id}{suffix}/1"

    def guard(self, refspecs):
        for spec in refspecs:
            dst = spec.split(":", 1)[1] if ":" in spec else spec
            if dst.startswith(PROTECTED_PREFIXES) or dst in PROTECTED_REFS or self.run_id not in dst:
                raise GuardError(f"refusing to push to {dst}")

    def push_args(self, refspecs, flags=()):
        self.guard(refspecs)
        for spec in refspecs:
            self.created.add(spec.split(":", 1)[1] if ":" in spec else spec)
        self.pushes += 1
        return ["push", *flags, "origin", *refspecs]

    def push(self, clone, refspecs, flags=(), check=True, env=None):
        return self.git(clone, *self.push_args(refspecs, flags), check=check, env=env)

    def ledger_commit(self, repo, registry, counter, entries, parents, op, salt=""):
        files = {
            "registry": f"{registry}\n",
            "counter": f"{counter}\n",
            "entries": "".join(f"{n}\tactive\tdocs/{n}.md\t{'0' * 40}\n" for n in entries),
            "op": f"{op}{salt}\n",
        }
        rows = []
        for name, body in sorted(files.items()):
            blob = self.git(repo, "hash-object", "-w", "--stdin", inp=body).stdout.strip()
            rows.append(f"100644 blob {blob}\t{name}\n")
        tree = self.git(repo, "mktree", inp="".join(rows)).stdout.strip()
        args = ["commit-tree", tree, "-m", f"ledger {registry} {op}{salt}"]
        for parent in parents:
            args += ["-p", parent]
        return self.git(repo, *args).stdout.strip()

    def chain(self, repo, registry, length, salt, base=None):
        heads = []
        parent = base
        for index in range(1, length + 1):
            parent = self.ledger_commit(repo, registry, index, range(1, index + 1),
                                        [parent] if parent else [], f"mint {index}", salt)
            heads.append(parent)
        return heads

    def ls_remote(self, clone):
        out = self.git(clone, "ls-remote", "origin").stdout
        refs = {}
        for line in out.splitlines():
            sha, ref = line.split("\t")
            refs[ref] = sha
        for ref, sha in PROBE_ARCHIVE.items():
            if refs.get(ref) != sha:
                raise GuardError(f"probe-archive ref {ref} reads {refs.get(ref)}, expected {sha}")
        return refs


def rejection_class(stderr):
    patterns = [
        ("client: non-fast-forward", r"\[rejected\].*\(non-fast-forward\)"),
        ("client: fetch first", r"\(fetch first\)"),
        ("client: already exists", r"\(already exists\)"),
        ("client: stale info", r"\(stale info\)"),
        ("server: remote rejected", r"\[remote rejected\]"),
        ("server: hidden ref", r"hidden ref"),
        ("server: failed to update/lock ref", r"(failed to update ref|cannot lock ref|failed to lock|incorrect old value|reference already exists|expected old)"),
        ("server: atomic transaction failed", r"atomic transaction failed"),
        ("atomic: push failed for a sibling ref", r"(atomic push failed|atomic push failure)"),
    ]
    found = [name for name, pattern in patterns if re.search(pattern, stderr)]
    return found or ["unclassified"]


def stderr_lines(stderr):
    keep = [line for line in redact(stderr).splitlines()
            if re.search(r"(\[rejected\]|\[remote rejected\]|\[new reference\]|->|error:|failed|hint: Updates)", line)]
    return keep[:12]


# 1. A two-parent ledger commit on the alloc ref, pushed without force.

def property_one(lab):
    cases = []

    def setup(case):
        alloc = lab.ref("alloc", case)
        seed = lab.clone_dir(f"p1-seed-{case}")
        history_a = lab.chain(seed, case, 3, f"-a-{lab.run_id}")
        lab.push(seed, [f"{history_a[-1]}:{alloc}"], ["-q"])
        clone = lab.clone_dir(f"p1-clone-{case}")
        lab.git(clone, "fetch", "-q", "origin", f"{alloc}:refs/seen/alloc")
        return alloc, seed, clone, history_a

    def run_case(name, expected, alloc, clone, sha, prefix=""):
        before = lab.ls_remote(clone).get(alloc)
        proc = lab.push(clone, [f"{prefix}{sha}:{alloc}"], check=False)
        after = lab.ls_remote(clone).get(alloc)
        accepted = after == sha
        outcome = "accepted" if accepted else "refused"
        cases.append({
            "case": name, "ref": alloc, "expected": expected, "observed": outcome,
            "exit": proc.returncode, "ref_moved": before != after,
            "refusal": None if accepted else rejection_class(proc.stderr),
            "messages": stderr_lines(proc.stderr),
            "agrees": None if expected is None else outcome == expected,
        })

    case = "p1a"
    alloc, seed, clone, history_a = setup(case)
    history_b = lab.chain(clone, case, 2, f"-b-{lab.run_id}")
    merge = lab.ledger_commit(clone, case, 5, range(1, 6), [history_a[-1], history_b[-1]], "reset 1")
    run_case("P1a two parents: remote head + divergent history", "accepted", alloc, clone, merge)

    case = "p1b"
    alloc, seed, clone, history_a = setup(case)
    lab.push(seed, [f":{alloc}"], ["-q"])
    history_b = lab.chain(clone, case, 2, f"-b-{lab.run_id}")
    merge = lab.ledger_commit(clone, case, 5, range(1, 6), [history_a[-1], history_b[-1]], "reset 1")
    run_case("P1b remote ref deleted, two-parent E created", "accepted", alloc, clone, merge)

    case = "p1c"
    alloc, seed, clone, history_a = setup(case)
    history_c = lab.chain(seed, case, 2, f"-c-{lab.run_id}")
    lab.push(seed, [f"+{history_c[-1]}:{alloc}"], ["-q"])
    lab.git(clone, "fetch", "-q", "origin", f"{alloc}:refs/seen/other")
    merge = lab.ledger_commit(clone, case, 5, range(1, 6), [history_c[-1], history_a[-1]], "reset 1")
    run_case("P1c remote replaced by an unrelated root, E merges both roots", "accepted", alloc, clone, merge)

    case = "n1"
    alloc, seed, clone, history_a = setup(case)
    history_b = lab.chain(clone, case, 2, f"-b-{lab.run_id}")
    merge = lab.ledger_commit(clone, case, 5, range(1, 6), [history_a[-1], history_b[-1]], "reset 1")
    moved = lab.ledger_commit(seed, case, 4, range(1, 5), [history_a[-1]], "mint 4")
    lab.push(seed, [f"{moved}:{alloc}"], ["-q"])
    lab.git(clone, "fetch", "-q", "origin", f"{alloc}:refs/seen/moved")
    run_case("N1 remote moved past E's parent, E pushed without force", "refused", alloc, clone, merge)
    run_case("N2 the same push with force (information only)", None, alloc, clone, merge, "+")
    return cases


# 2. --atomic of the alloc ref and a new reset ref, the reset ref refused; plus the advertisement.

def capabilities_from_trace(trace):
    advertised, sent = None, None
    for line in trace.splitlines():
        if "packet:" not in line or "\\0" not in line:
            continue
        caps = [cap for cap in line.split("\\0", 1)[1].strip().split() if not cap.startswith("session-id=")]
        if advertised is None and "git<" in line and "report-status" in caps:
            advertised = caps
        elif sent is None and ">" in line.split("packet:", 1)[1].split()[0]:
            sent = caps
    return advertised, sent


def local_hidden_control(lab):
    """The same hidden-ref refusal on git's own receive-pack (file://, receive.hideRefs=refs/pull)."""
    rows = []
    for atomic in (True, False):
        remote = lab.fresh("hidden-control.git")
        lab.git(lab.root, "init", "-q", "--bare", str(remote))
        lab.git(remote, "config", "receive.hideRefs", "refs/pull")
        clone = lab.fresh("hidden-control-clone")
        lab.git(lab.root, "init", "-q", str(clone))
        history = lab.chain(clone, "reg", 2, "-local")
        lab.git(clone, "push", "-q", f"file://{remote}", f"{history[0]}:refs/tessera/alloc/reg")
        proc = lab.git(clone, "push", *(["--atomic"] if atomic else []), f"file://{remote}",
                       f"{history[1]}:refs/tessera/alloc/reg", f"{history[1]}:refs/pull/1/head", check=False)
        value = lab.git(remote, "rev-parse", "refs/tessera/alloc/reg").stdout.strip()
        rows.append({"atomic": atomic, "exit": proc.returncode, "alloc_moved": value == history[1],
                     "messages": rejection_class(proc.stderr), "stderr": stderr_lines(proc.stderr)})
    return rows


def property_two(lab):
    cases = []
    advertisement = None
    refusals = [
        ("reset ref already exists at an unrelated commit (refused by the client, non-fast-forward)", "exists"),
        ("sibling ref refused by GitHub itself: a hidden ref under refs/pull/ (supplementary, server-side per-ref refusal)", "hidden"),
    ]
    for label, kind in refusals:
        for atomic in (True, False):
            case = f"p2{kind[0]}{'a' if atomic else 'n'}"
            alloc = lab.ref("alloc", case)
            seed = lab.clone_dir(f"p2-seed-{case}")
            history_a = lab.chain(seed, case, 3, f"-a-{lab.run_id}")
            lab.push(seed, [f"{history_a[-1]}:{alloc}"], ["-q"])
            clone = lab.clone_dir(f"p2-clone-{case}")
            lab.git(clone, "fetch", "-q", "origin", f"{alloc}:refs/seen/alloc")
            history_b = lab.chain(clone, case, 2, f"-b-{lab.run_id}")
            merge = lab.ledger_commit(clone, case, 5, range(1, 6), [history_a[-1], history_b[-1]], "reset 1")
            if kind == "exists":
                second = lab.ref("reset", case)
                other = lab.chain(seed, case, 1, f"-other-{lab.run_id}")[-1]
                lab.push(seed, [f"{other}:{second}"], ["-q"])
                lab.git(clone, "fetch", "-q", "origin", f"{second}:refs/seen/reset")
            else:
                second = f"refs/pull/g6-{case}-{lab.run_id}/head"
            before = lab.ls_remote(clone)
            env = dict(lab.env)
            env["GIT_TRACE_PACKET"] = "1"
            proc = lab.push(clone, [f"{merge}:{alloc}", f"{merge}:{second}"],
                            ["--atomic"] if atomic else [], check=False, env=env)
            after = lab.ls_remote(clone)
            advertised, sent = capabilities_from_trace(proc.stderr)
            if advertisement is None and advertised is not None:
                advertisement = {"advertised": advertised, "client_sent_on_atomic_push": None}
            if atomic and advertisement is not None and advertisement["client_sent_on_atomic_push"] is None:
                advertisement["client_sent_on_atomic_push"] = sent
            plain = "\n".join(line for line in proc.stderr.splitlines() if "packet:" not in line)
            alloc_moved = before.get(alloc) != after.get(alloc)
            second_moved = before.get(second) != after.get(second)
            expected_all_or_nothing = atomic
            cases.append({
                "refusal": label, "kind": kind, "atomic": atomic, "alloc_ref": alloc, "second_ref": second,
                "exit": proc.returncode, "alloc_moved": alloc_moved, "second_moved": second_moved,
                "all_or_nothing": alloc_moved == second_moved,
                "expected_all_or_nothing": expected_all_or_nothing,
                "agrees": (alloc_moved == second_moved) == expected_all_or_nothing and not second_moved,
                "messages": rejection_class(plain), "stderr": stderr_lines(plain),
            })
    return cases, advertisement, local_hidden_control(lab)


# 3. Two atomic pushes racing to one reset ref.

def race_once(lab, variant, run):
    tag = ("rs" if variant == "shared-alloc" else "rp") + f"{run:02d}"
    if variant == "shared-alloc":
        alloc_a = alloc_b = lab.ref("alloc", tag)
    else:
        alloc_a, alloc_b = lab.ref("alloc", tag + "a"), lab.ref("alloc", tag + "b")
    reset_ref = lab.ref("reset", tag)
    seed = lab.clone_dir(f"race-seed-{tag}")
    history_a = lab.chain(seed, tag, 3, f"-a-{lab.run_id}")
    lab.push(seed, [f"{history_a[-1]}:{ref}" for ref in sorted({alloc_a, alloc_b})], ["-q"])
    clients = {}
    for name, alloc in (("A", alloc_a), ("B", alloc_b)):
        clone = lab.clone_dir(f"race-{tag}-{name}")
        lab.git(clone, "fetch", "-q", "origin", f"{alloc}:refs/seen/alloc")
        side = lab.chain(clone, tag, 1, f"-{name}-{lab.run_id}")[-1]
        merge = lab.ledger_commit(clone, tag, 4, range(1, 5), [history_a[-1], side], "reset 1", f"-{name}")
        clients[name] = {"clone": clone, "alloc": alloc, "merge": merge}
    before = lab.ls_remote(clients["A"]["clone"])
    procs = {}
    for name, client in clients.items():
        args = lab.push_args([f"{client['merge']}:{client['alloc']}", f"{client['merge']}:{reset_ref}"], ["--atomic"])
        procs[name] = subprocess.Popen(["git", *args], cwd=client["clone"], env=lab.env,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    results = {}
    for name, proc in procs.items():
        _, err = proc.communicate()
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
    loser_alloc = seen.get(clients[loser[0]]["alloc"]) if len(loser) == 1 else None
    return {
        "run": run, "alloc_refs": sorted({alloc_a, alloc_b}), "reset_ref": reset_ref,
        "winner": winners[0] if len(winners) == 1 else None,
        "exits": {name: result["exit"] for name, result in results.items()},
        "loser_alloc_unmoved_from_base": None if loser_alloc is None else (
            loser_alloc == before.get(clients[loser[0]]["alloc"]) if variant == "separate-alloc"
            else loser_alloc != clients[loser[0]]["merge"]),
        "loser_refusal": rejection_class(results[loser[0]]["stderr"]) if len(loser) == 1 else None,
        "loser_stderr": stderr_lines(results[loser[0]]["stderr"]) if len(loser) == 1 else None,
        "anomalies": anomalies,
    }


def property_three(lab, runs):
    summary = []
    for variant in ("shared-alloc", "separate-alloc"):
        tally = {"variant": variant, "runs": runs, "started": now(), "wins": {"A": 0, "B": 0},
                 "loser_refusals": {}, "anomalies": [], "per_run": []}
        for run in range(runs):
            result = race_once(lab, variant, run)
            if result["winner"]:
                tally["wins"][result["winner"]] += 1
            key = " + ".join(result["loser_refusal"] or ["none"])
            tally["loser_refusals"][key] = tally["loser_refusals"].get(key, 0) + 1
            tally["anomalies"] += [f"run {run}: {item}" for item in result["anomalies"]]
            tally["per_run"].append(result)
            print(f"{variant} run {run}: winner {result['winner']} loser refusal {key} anomalies {len(result['anomalies'])}",
                  file=sys.stderr, flush=True)
        tally["finished"] = now()
        summary.append(tally)
    return summary


# 4. A fetch of refs with no destination and --no-write-fetch-head, over smart HTTPS.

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
        ("F3 auto-maintenance provoked (gc.auto=1, 300 loose objects), supplementary", (("gc.auto", "1"),), [], 300),
        ("F4 as F3 with --no-auto-maintenance, supplementary", (("gc.auto", "1"),), ["--no-auto-maintenance"], 300),
    ]
    flags = ["--no-auto-maintenance", "--no-write-fetch-head"]
    for index, (label, config, extra, loose) in enumerate(scenarios):
        case = f"f{index + 1}"
        alloc, reset = lab.ref("alloc", case), lab.ref("reset", case)
        seed = lab.clone_dir(f"p4-seed-{case}")
        history = lab.chain(seed, case, 4, f"-a-{lab.run_id}")
        lab.push(seed, [f"{history[-1]}:{alloc}", f"{history[-2]}:{reset}"], ["-q"])
        clone = lab.clone_dir(f"p4-clone-{case}")
        lab.git(clone, "commit", "-q", "--allow-empty", "-m", "a branch")
        lab.git(clone, "fetch", "-q", "origin")
        for key, value in config:
            lab.git(clone, "config", key, value)
        for number in range(loose):
            lab.git(clone, "hash-object", "-w", "--stdin", inp=f"loose {number}\n")
        if label.startswith("F2"):
            lab.git(clone, "fetch", "-q", *flags, "origin", alloc, reset)
        git_dir = clone / ".git"
        (git_dir / "FETCH_HEAD").unlink(missing_ok=True)
        time.sleep(0.05)
        before = snapshot(git_dir)
        trace = lab.root / f"trace-{case}.txt"
        fetch_flags = (["--no-auto-maintenance", "--no-write-fetch-head"] if not label.startswith("F3")
                       else ["--no-write-fetch-head"])
        if label.startswith("F4"):
            fetch_flags = ["--no-auto-maintenance", "--no-write-fetch-head"]
        proc = subprocess.run(
            ["strace", "-f", "-qq", "-o", str(trace), "-e",
             "trace=open,openat,creat,rename,renameat,renameat2,unlink,unlinkat,mkdir,mkdirat,link,linkat,symlink,symlinkat",
             "git", "fetch", *fetch_flags, "origin", alloc, reset],
            cwd=clone, env=lab.env, capture_output=True, text=True)
        time.sleep(1.5)
        after = snapshot(git_dir)
        has_objects = all(lab.git(clone, "cat-file", "-e", sha, check=False).returncode == 0 for sha in history)
        diff = diff_snapshots(before, after)
        writes, object_writes = traced_writes(trace, git_dir)
        clean = not any(diff[key] for key in ("added", "removed", "content_changed", "mtime_only_changed"))
        cases.append({
            "case": label, "fetch_flags": fetch_flags, "refs": [alloc, reset], "exit": proc.returncode,
            "objects_arrived": has_objects, "fetch_head_exists": (git_dir / "FETCH_HEAD").exists(),
            "files_outside_objects": len(before[0]), "diff": diff,
            "traced_writes_outside_objects": writes, "traced_writes_under_objects": object_writes,
            "no_persistent_write": clean, "no_transient_write": not writes,
            "stderr": stderr_lines(proc.stderr),
        })
        trace.unlink()
    return cases


def cleanup(lab):
    clone = lab.clone_dir("cleanup")
    refs = lab.ls_remote(clone)
    ours = sorted(ref for ref in refs if ref in lab.created)
    stray = sorted(ref for ref in refs if lab.run_id in ref and ref not in lab.created)
    deleted_batches = []
    for start in range(0, len(ours), 40):
        batch = ours[start:start + 40]
        lab.guard(batch)
        proc = lab.git(clone, "push", "-q", "origin", "--delete", *batch, check=False)
        deleted_batches.append({"count": len(batch), "exit": proc.returncode, "stderr": stderr_lines(proc.stderr)})
    remaining = lab.ls_remote(clone)
    return {
        "created_and_present_before_cleanup": len(ours), "stray_with_run_id": stray,
        "delete_batches": deleted_batches,
        "left_with_run_id": sorted(ref for ref in remaining if lab.run_id in ref),
        "remote_refs_after": remaining,
    }


def main():
    if sys.platform != "linux":
        print("ledger_refs_github.py: Linux only (it counts git's file operations with strace); skipped", file=sys.stderr)
        sys.exit(0)
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--remote", required=True)
    parser.add_argument("--runs", type=int, default=50)
    parser.add_argument("--json", type=Path)
    options = parser.parse_args()
    if "@" in options.remote.split("//", 1)[-1].split("/", 1)[0]:
        raise SystemExit("the remote URL must carry no credential")
    options.scratch.mkdir(parents=True)
    run_id = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S")
    lab = Lab(options.scratch.resolve(), options.remote, run_id)
    probe = lab.clone_dir("probe")
    start_refs = lab.ls_remote(probe)
    report = {
        "git": subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip(),
        "remote": options.remote, "run_id": run_id, "started": now(),
        "remote_refs_at_start": start_refs, "phases": {},
    }
    try:
        for key, function in (("property_1", lambda: property_one(lab)),
                              ("property_2", lambda: property_two(lab)),
                              ("property_3", lambda: property_three(lab, options.runs)),
                              ("property_4", lambda: property_four(lab))):
            started = now()
            print(f"{key} started {started}", file=sys.stderr, flush=True)
            value = function()
            if key == "property_2":
                value, report["atomic_advertisement"], report["property_2_local_hidden_control"] = value
            report[key] = value
            report["phases"][key] = {"started": started, "finished": now()}
    finally:
        started = now()
        report["cleanup"] = cleanup(lab)
        report["phases"]["cleanup"] = {"started": started, "finished": now()}
        report["pushes"] = lab.pushes
        report["refs_created"] = sorted(lab.created)
        report["finished"] = now()
        text = redact(json.dumps(report, indent=2))
        if options.json:
            options.json.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    sys.exit(main())
