"""Replay the candidate binding rules of binding.md over a project's whole commit graph. Read-only: it runs git's readers.

    python -I binding_replay.py <git dir> <tip> files <folder> <regex of the path below it, group 1 the number> [--by-number]
    python -I binding_replay.py <git dir> <tip> rows <file> <regex of a line, group 1 the key, group 2 the title>
    python -I binding_replay.py <git dir> <tip> heads <file> <regex of a heading line, group 1 the key, group 2 the title>

A life is a document: an add, and the edits in place, exact moves and merges that carry it on. Counted, one per key and
commit: an edit in place (what comparing with the granted blob stops), an edit in place that changes the title (what
comparing titles stops), and what the rule on lives stops: a key added again with other bytes after its deletion, a
merge that meets two lives at one key, and a key added again while the document that held it lives on under another. A line STOPPED is what the chosen rule refuses on the default branch, each commit against its first parent."""
import re
import subprocess
import sys

args = [a for a in sys.argv[1:] if a != "--by-number"]
BY_NUMBER = "--by-number" in sys.argv
GIT, TIP, MODE, PLACE, PATTERN = args
PATTERN = re.compile(PATTERN)
batch = subprocess.Popen(["git", "-C", GIT, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def read(name):
    batch.stdin.write(name.encode("utf-8", "surrogateescape") + b"\n")
    batch.stdin.flush()
    head = batch.stdout.readline().split()
    if head[-1] == b"missing":
        return None
    data = batch.stdout.read(int(head[2]))
    batch.stdout.read(1)
    return head[0].decode(), head[1], data


def tree(oid, below=""):
    data, at = read(oid)[2], 0
    while at < len(data):
        nul = data.index(b"\0", at)
        mode, name = data[at:nul].split(b" ", 1)
        child = data[nul + 1:nul + 21].hex()
        at = nul + 21
        path = below + name.decode("utf-8", "replace")
        if mode == b"40000":
            yield from tree(child, path + "/")
        elif mode.startswith(b"100"):
            yield path, child


titles = {}


def title(blob):
    if blob not in titles:
        text = read(blob)[2].decode("utf-8", "replace")
        found = re.search(r"^title:\s*(.+)$", text[:600], re.M) if text.startswith("---") else None
        found = found or re.search(r"^#\s+(.+)$", text, re.M)
        titles[blob] = found.group(1).strip() if found else ""
    return titles[blob]


def snapshot(oid, kind):
    """key -> (bytes identity, title reader, where)."""
    out, twice = {}, set()
    if MODE == "files":
        if kind != b"tree":
            return out
        for path, blob in tree(oid):
            found = PATTERN.match(path)
            if found:
                key = found.group(1) if BY_NUMBER else path
                twice |= {key} & out.keys()
                out[key] = (blob, None, path)
    else:
        lines = read(oid)[2].decode("utf-8", "replace").splitlines()
        starts = [(n, PATTERN.match(line)) for n, line in enumerate(lines)]
        starts = [(n, m) for n, m in starts if m]
        for i, (n, m) in enumerate(starts):
            end = n + 1 if MODE == "rows" else starts[i + 1][0] if i + 1 < len(starts) else len(lines)
            twice |= {m.group(1)} & out.keys()
            out[m.group(1)] = ("\n".join(lines[n:end]).rstrip(), (m.group(2) or "").strip(), str(n + 1))
    for key in twice:
        del out[key]
    return out


def named(version):
    return title(version[0]) if version[1] is None else version[1]


log = subprocess.run(["git", "-C", GIT, "rev-list", "--topo-order", "--reverse", "--parents", "--full-history", TIP,
                      "--", PLACE], capture_output=True, text=True, check=True).stdout.split("\n")
snaps, states, count, seen = {}, {}, {}, []


def event(kind, commit, key, was, now):
    count[kind] = count.get(kind, 0) + 1
    if kind not in ("edit", "add", "exact move", "restored exactly", "landed: a new number"):
        seen.append((kind, commit[:12], key, named(was) if was else "", named(now)))


graph = [line.split() for line in log if line]
first = {commit: parents[0] if parents else None for commit, *parents in graph}
chain, at = set(), graph[-1][0]
while at is not None:
    chain.add(at)
    at = first.get(at)


def landing(commit, base):
    """The chosen rule at one commit of the default branch, against its first parent."""
    (live, _), (held, gone) = states[commit], states[base]
    changed = {k: named(v[0]) for k, v in live.items() if k in held and held[k][0][0] != v[0][0]
               and named(held[k][0]) != named(v[0])}
    if changed:
        old = {}
        for k, (version, _) in held.items():
            old.setdefault(named(version), []).append(k)
        for k, new in changed.items():
            owner = old.get(new, [])
            if new and named(held[k][0]) and len(owner) == 1 and (owner[0] not in live or named(live[owner[0]][0]) != new):
                event("STOPPED at landing: the title another number had until then", commit, k, held[k][0], live[k][0])
    for key, (version, life) in live.items():
        if key in held:
            if version[0] != held[key][0][0] and not life & held[key][1]:
                event("bound by its title: another life" if named(version) and named(version) == named(held[key][0]) else
                      "STOPPED at landing: another life than the landed one", commit, key, held[key][0], version)
        elif key in gone and version[0] != gone[key][0][0] and not life & gone[key][1]:
            event("bound by its title: added again" if named(version) and named(version) == named(gone[key][0]) else
                  "STOPPED at landing: the number of a deleted document", commit, key, gone[key][0], version)
        elif key not in gone:
            event("landed: a new number", commit, key, None, version)


commits = 0
for line in log:
    if not line:
        continue
    commits += 1
    commit, *parents = line.split()
    held = read(f"{commit}:{PLACE}")
    oid = held[0] if held else None
    if oid not in snaps:
        snaps[oid] = snapshot(oid, held[1]) if held else {}
    now = snaps[oid]
    before = [states[p] for p in parents if p in states]
    live, dead = {}, {}
    for _, gone in before:
        dead.update(gone)
    for key, version in now.items():
        holders = [state[0][key] for state in before if key in state[0]]
        same = next((h for h in holders if h[0][0] == version[0]), None)
        if len(holders) > 1 and not frozenset.intersection(*(h[1] for h in holders)):
            other = next((h for h in holders if h is not same), holders[0])
            event("two lives merged, the same bytes" if len({h[0][0] for h in holders}) == 1 else
                  "two lives merged", commit, key, other[0], version)
        if same is not None:
            live[key] = same
        elif holders:
            live[key] = (version, frozenset().union(*(h[1] for h in holders)))
            if len(parents) == 1:
                event("edit", commit, key, None, version)
                if named(holders[0][0]) != named(version):
                    event("title changed in place", commit, key, holders[0][0], version)
        else:
            moved = next((s[0][k] for s in before for k in s[0] if k not in now and s[0][k][0][0] == version[0]), None)
            if key in dead and dead[key][0][0] == version[0]:
                event("restored exactly", commit, key, None, version)
                live[key] = dead[key]
            elif moved is not None and MODE == "files":
                event("exact move", commit, key, None, version)
                live[key] = moved
            else:
                if key in dead:
                    event("added again after its deletion, other bytes", commit, key, dead[key][0], version)
                event("add", commit, key, None, version)
                live[key] = (version, frozenset([commit]))
    for state, _ in before:
        for key, value in state.items():
            if key not in live:
                dead[key] = value
    for key in live:
        dead.pop(key, None)
    states[commit] = (live, dead)
    if commit in chain and first[commit] in states:
        landing(commit, first[commit])

print(f"{commits} commits touch {PLACE}, {len(states[commit][0])} keys at the tip")
for kind, n in sorted(count.items()):
    print(f"  {n:6} {kind}")
for item in seen:
    print("\t".join(item))
