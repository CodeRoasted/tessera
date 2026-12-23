"""python myfaults.py <fault|--list> : plants one fault in a copy of ../full/src, runs its tests with -x, then the generator."""
import sys,subprocess,shutil,json,re,os,time
from pathlib import Path
H=Path(__file__).resolve().parent; FULL=H.parent/"full"
h,r,c,s="src/tessr/citations/held.py","src/tessr/citations/rollout.py","src/tessr/citations/check.py","src/tessr/engine/service.py"
T="tests/citations/test_check_"
OLD=[T+"old_held.py",T+"old_found.py",T+"old_ledgers.py",T+"old_rows.py"]
F={ # name: (file, old, new, tests, kinds)
"unchanged-dropped":(h,"        return unchanged(piece) in self._unchanged","        return False",OLD,"a"),
"unchanged-bytes":(h,'    return hashlib.sha256(canonical_body(data).rstrip(b" \\t\\n")).hexdigest()','    return hashlib.sha256(data).hexdigest()',OLD,"a"),
"unchanged-entries-only":(h,"frozenset(text.unchanged for _, text in self.texts)","frozenset(text.unchanged for at, text in self.texts if at in self.stated.values())",OLD,"a"),
"number-skipped":(h,"        if number in self.stated:\n            return self.stated[number]\n        for locator, blob in records:","        for locator, blob in records:",OLD,"old-as-new,b,room"),
"number-of-two":(h,"for number, locators in found.items() if len(locators) == 1}","for number, locators in found.items()}",OLD,""),
"newest-first":(h,"        for locator, blob in records:","        for locator, blob in reversed(list(records)):",OLD,"b,old-as-new,room"),
"grant-only":(h,"        for locator, blob in records:","        for locator, blob in list(records)[:1]:",OLD,"b,old-as-new,room"),
"place-before-text":(h,"            same = self._by_blob.get(blob, ())\n","            if locator in self._places:\n                return locator\n            same = self._by_blob.get(blob, ())\n",OLD,"b,old-as-new,room"),
"text-first-of-several":(h,"return locator if locator in same else same[0]","return same[0]",OLD,"b,old-as-new,room"),
"blob-as-stands":(h,"for form in (data, lines, lines.replace(b\"\\n\", b\"\\r\\n\"))","for form in (data,)",OLD,"b,old-as-new,room"),
"room-of-any":(h,"                return locator\n        return None","                return locator\n        return next(iter(self._places), None)",OLD,"b"),
"storage-of-today":(r,"    return Held(git, index, registry, at_base, head,","    return Held(git, index, registry, registry, head,",OLD+[T+"shape_ratchet_storage.py"],"a,old-as-new"),
"former-ignored":(h,"        if head is not None:\n            registry = registry.reading","        if False:\n            registry = registry.reading",OLD+[T+"former_prefix.py",T+"shape_ratchet_storage.py"],"old-as-new,room,b"),
"one-parent":(h,'if line.startswith(b"parent "))','if line.startswith(b"parent "))[:1]',OLD,""),
"shortest-path":(h,"            depths[child] = max(depths[child], depths[commit] + 1)","            depths[child] = min(depths[child] or 10**6, depths[commit] + 1)",OLD,""),
"id-order-only":(h,"sorted(depths, key=lambda commit: (depths[commit], commit))","sorted(depths)",OLD,"b,old-as-new,room"),
"index-remembers":(h,'    if kept is not None and kept["head"] == head.commit:','    if kept is not None:',OLD,"c,old-as-new,b"),
"index-drops-earlier":(h,'(kept["rows"] if continued else ())','()',OLD,"c,old-as-new,b"),
"shallow-gives-up":(h,"if self.head is not None and not self.head.projected else {}","if self.head is not None and not self.head.projected and not self.git.is_shallow() else {}",OLD,"c"),
"draft-new":(c,"if draft.member is not None else None\n        return errors if was","if False else None\n        return errors if was",OLD+["tests/registries/test_drafted_caps.py"],"old-as-new"),
"minted-draft-by-place":(c,"        was = held.adopted(stated_number(draft), registry.locator(draft.member)) if draft.member is not None else None","        was = held.adopted(stated_number(draft), registry.locator(draft.member)) if draft.member is not None else next(iter(held._places), None)",OLD+["tests/registries/test_drafted_caps.py"],"b"),
"size-one-more":(h,"    def sizes(self, locators: Iterable[str]) -> dict[str, Sizes]:\n","    def sizes(self, locators: Iterable[str]) -> dict[str, Sizes]:\n        from dataclasses import replace\n        return {k: replace(v, bytes=v.bytes + 1) for k, v in self._sizes(locators).items()}\n\n    def _sizes(self, locators: Iterable[str]) -> dict[str, Sizes]:\n",OLD,"b,room"),
"caps-off-when-unstated":(c,"        judged |= shape_findings(state, registry, judgement, tree, head, documents.__contains__,","        judged |= shape_findings(state, registry, judgement, tree, head, stated.__contains__,",OLD,"b"),
"held-name-no-line":(c,"if entry.path in held or same[entry.entry_id] != entry.path:","if same[entry.entry_id] != entry.path:",["tests/registries/test_entries_relink.py"],"d"),
"status-silent":(c,"            passed = unchanged | old.documents(","            passed = old.documents(",OLD,""),
"rows-unread":(h,"        table = self.index.rows(data, registry)\n","        table = self.index.rows(data, registry)\n        return []\n",OLD,"a"),
"missing-ledger-commit-skipped":(h,"            if git.is_shallow():\n","            continue\n            if git.is_shallow():\n",OLD,""),
}
if __name__=="__main__":
    if sys.argv[1]=="--list": print("\n".join(F)); sys.exit()
    n=sys.argv[1]; f,a,b,tests,kinds=F[n]; tests=sys.argv[2:] or tests; C=H.parent/"planted"/n; shutil.rmtree(C,ignore_errors=True)
    subprocess.run(["git","clone","-q","-s",str(FULL),str(C)],check=True,stderr=subprocess.DEVNULL)
    subprocess.run(["git","checkout","-q","--detach","5dad3b1edac4fa98c4a0fa5e887bce23eed14981"],cwd=C,check=True)
    t=(C/f).read_text(); assert t.count(a)==1,(n,t.count(a)); (C/f).write_text(t.replace(a,b))
    out=[f"== {n}"]; t0=time.time()
    p=subprocess.run(["python3","-m","pytest","-q","-x","--tb=line","-p","no:cacheprovider",*tests],cwd=C,capture_output=True,text=True)
    out.append(f"  tests exit {p.returncode}: "+" | ".join([l[:230] for l in p.stdout.splitlines() if re.match(r"FAILED|ERROR|\d+ (passed|failed)|.*(passed|failed).* in ",l)][-2:]))
    if False: pass
    ALSO={'newest-first','room-of-any','draft-new','shallow-gives-up','held-name-no-line','size-one-more','unchanged-dropped'}
    if kinds and (p.returncode==0 or n in ALSO):
        p=subprocess.run(["python3",str(H/"gen.py"),"--build",str(C),"--seeds","8800000:8900000","--seconds","110","--stop","1","--only",kinds],capture_output=True,text=True,env={**os.environ})
        out.append(f"  generator exit {p.returncode}: "+" | ".join([l[:260] for l in p.stdout.splitlines() if re.match(r"FAILED|part ",l)][-2:]))
    out.append(f"  {time.time()-t0:.0f} s"); print("\n".join(out)); shutil.rmtree(C,ignore_errors=True)
