"""python faults7.py <fault>... | --list : one fault of the new hunks planted in a copy, then its tests (no -x: every test that sees it)."""
import sys,subprocess,shutil,re,time
from pathlib import Path
H=Path("/home/user/lab/verdict7"); FULL=H/"builds/0edddc3fcee802a6e375ab2c39f62a9d7b7d1b38"
h,r="src/tessr/citations/held.py","src/tessr/citations/rollout.py"; T="tests/citations/test_check_"
N=[T+"cite_from_unedited.py",T+"old_unread.py"]
O=[T+"old_unread.py"]
F={
"stood-reads-config":(h,"                        and registry.contains(path)), key","                        and (registry.holds(path) or registry.follows(path))), key",O),
"excluded-text-makes-old":(h,"            if locator not in self._places:\n                continue\n","",O),
"excluded-place-makes-old":(h,"        return frozenset((*self.files, *(","        return frozenset((*self.stood, *(",O),
"stood-any-file":(h,"        paths = sorted((path for path in self.tree.files(registry.path) if path.endswith(CANDIDATE_SUFFIX)\n                        and registry.contains(path))","        paths = sorted((path for path in self.tree.files(registry.path) if registry.contains(path))",O),
"every-raw-bytes":(h,"found = frozenset(unchanged(held[2])","found = frozenset(hashlib.sha256(held[2]).hexdigest()",N),
"every-one-batch":(h,"for start in range(0, len(blobs), FILES_READ)\n                          for held","for start in range(0, len(blobs), FILES_READ) if start == 0\n                          for held",N),
"every-kept-for-any-commit":(h,'    key = {"commit": tree.commit}\n    found','    key = {"commit": "one"}\n    found',N),
"every-docs-only":(h,"set(tree.files(ROOT).values())",'set(tree.files("docs").values())',N),
"every-markdown-only":(h,"set(tree.files(ROOT).values())",'{blob for path, blob in tree.files(ROOT).items() if path.endswith(".md")}',N),
"behind-the-horizon":(r,"registry.key, state.horizon)\n    out","registry.key)\n    out",N+["tests/citations/test_horizon.py",T+"cite_from.py"]),
"blobs-only":(r,"    if left:\n        texts","    if False:\n        texts",N),
"rows-skipped":(r,"        if registry is None or citation in out:\n            continue\n        judgement","        if True:\n            continue\n        judgement",N),
"row-title-line-left-out":(r,"if row.line <= citation.line <= row.last_line","if row.line < citation.line <= row.last_line",N),
"row-of-today-storage":(r,"helds[registry.key] = held_at(git, index, registry, heads.get(registry.key), base)","helds[registry.key] = Held(git, index, registry, registry, heads.get(registry.key), at_base)",N),
"row-any-in-file":(r,"        if helds[registry.key].unchanged(judgement.data[row.start:row.end]):","        if any(helds[registry.key].unchanged(judgement.data[x.start:x.end]) for x in judgement.rows.rows):",N),
"path-held-is-enough":(r,"    out = {citation for citation in citations if table.blobs[citation.path] in blobs}","    out = {citation for citation in citations if table.blobs[citation.path] in blobs or citation.path in at_base.files(ROOT)}",N),
"asked-before-blame":(r,"        if bases.get(registry.key) is not None and citation not in out:","        if bases.get(registry.key) not in (None, JUDGED):",N),
"newest-tree-for-baseline":(r,"        out |= _unedited(git, index, state, heads, tree, table, base, citations, judge_tree)","        out |= _unedited(git, index, state, heads, tree, table, state.coordinate, citations, judge_tree)",N),
}
if sys.argv[1]=="--list": print("\n".join(F)); sys.exit()
for n in sys.argv[1:]:
    C=H/"planted"/n; shutil.rmtree(C,ignore_errors=True); subprocess.run(["git","clone","-q","-s",str(FULL),str(C)],check=True,stderr=subprocess.DEVNULL); subprocess.run(["git","checkout","-q","--detach","0edddc3f"],cwd=C,check=True)
    tests=N
    if n!="none":
        f,a,b,tests=F[n]; t=(C/f).read_text(); assert t.count(a)==1,(n,t.count(a)); (C/f).write_text(t.replace(a,b)); tests=[t for t in tests if (C/t).exists()]
    t0=time.time(); p=subprocess.run(["python3","-m","pytest","-q","--tb=no","-p","no:cacheprovider",*tests],cwd=C,capture_output=True,text=True)
    ls=[l for l in p.stdout.splitlines() if re.match(r"FAILED|ERROR|\d+ (passed|failed)",l)]
    print(f"== {n}: {'KILLED' if p.returncode==1 else 'SURVIVED' if p.returncode==0 else 'ERROR '+p.stdout[-400:]}  {ls[-1] if ls else ''}  {time.time()-t0:.0f} s"); print("\n".join("     "+l[:200] for l in ls[:-1][:5]),flush=True); shutil.rmtree(C,ignore_errors=True)
