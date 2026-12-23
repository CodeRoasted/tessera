"""What must hold after a run, read by git alone from the remote and the clones, never through tessr (but for `check`)."""
import re, shlex, subprocess
from lib import GIT, TOK, World

def chain(w, key, repo=None):
    """The Ledger's commits, oldest first: (sha, counter, op, entries)."""
    repo = w.root / (repo or "r.git"); ref = f"refs/tessera/alloc/{key}"
    shas = subprocess.run([GIT, "rev-list", "--reverse", "--topo-order", ref, "--"], cwd=repo, capture_output=True, text=True).stdout.split()
    ask = "".join(f"{s}:{f}\n" for s in shas for f in ("counter", "op", "entries"))
    data = subprocess.run([GIT, "cat-file", "--batch"], cwd=repo, input=ask.encode(), capture_output=True).stdout
    got, at = [], 0
    while at < len(data):
        nl = data.index(b"\n", at); head = data[at:nl].split(b" ")
        if head[-1] == b"missing": got.append(""); at = nl + 1; continue
        n = int(head[-1]); got.append(data[nl + 1:nl + 1 + n].decode()); at = nl + 2 + n
    return [(s, int(got[3*i] or 0), got[3*i+1], got[3*i+2]) for i, s in enumerate(shas)]

def judge(w: World, grants, ungranted=frozenset()):
    """Broken promises, as text. `grants`: (id, token) of every command that ended 0 and printed the grant;
    `ungranted`, tokens of files the trial wrote by hand and tessr never adopted: they hold no number."""
    bad, seen = [], {}
    for gid, tok in grants:
        if seen.setdefault(gid, tok) != tok: bad.append(f"TWICE {gid} printed for {seen[gid]} and {tok}")
    for gid, toks in w.holders().items():
        toks = {t: p for t, p in toks.items() if t not in ungranted}
        if len(toks) > 1: bad.append(f"TWICE {gid} in files: " + "; ".join(f"{t} at {sorted(p)}" for t, p in sorted(toks.items())))
    for key, prefix in (("dec", "DEC"), ("not", "NOT")):
        commits, before, given = chain(w, key), 0, {}
        for sha, counter, op, _ in commits:
            if counter < before: bad.append(f"COUNTER {key} fell {before}->{counter} at {sha[:12]}")
            for line in op.splitlines():
                m = re.match(r"mint (\d+) (\S+)", line)
                if m:
                    n = int(m[1])
                    if n in given and given[n] != m[2]: bad.append(f"TWICE {prefix}-{n} minted in the chain for {given[n]} and {m[2]}")
                    if n <= before: bad.append(f"REGRANT {prefix}-{n} at {sha[:12]}, counter was {before}")
                    given[n] = m[2]
            before = counter
        rows = {int(l.split("\t")[0]): l.split("\t")[1:] for l in (commits[-1][3] if commits else "").splitlines()}
        for gid, tok in seen.items():
            if gid.startswith(prefix + "-"):
                n = int(gid.split("-")[1])
                if n > before: bad.append(f"LOST {gid} ({tok}) above the counter {before}")
                elif n not in rows: bad.append(f"LOST {gid} ({tok}) holds no row")
                elif key == "dec" and tok not in "\t".join(rows[n]): bad.append(f"LOST {gid} ({tok}): its row is {rows[n]}")
    return bad

RUNS = re.compile(r"(?:^|: )((?:tessr|git) .*)$")
def cmd(n):  # the first of two conditions; "A; then read the state: B" is A and then B
    n = re.sub(r"; then [^:;]*: ", " && ", n)
    return RUNS.search(n.split("; if ")[0] if RUNS.search(n.split("; if ")[0]) else n)[1]
def follow(w, clone, first, limit=6):
    """Run what each refusal prints as `next:`, literally, until a command passes. (steps, passed)."""
    r, steps, tried = first, [], set()
    while r.rc and len(steps) < limit:
        line = next((cmd(n) for n in r.nexts if RUNS.search(n) and "<" not in n and cmd(n) not in tried), None)
        if line is None: return steps, False, r
        tried.add(line); steps.append(line); r = w.sh(clone, line)
    return steps, r.rc == 0, r
