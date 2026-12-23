import sys,subprocess,os,time
D,tree,fault=sys.argv[1:4]
p=f'{D}/{tree}/src/tessr/'+('documents/markdown.py' if fault.startswith('memo') else 'citations/identity.py'); s=open(p).read(); keep=s
F={
 'memo-key':('            found = self._items.get(key)\n','            found = next((v for k, v in self._items.items() if k[0] == key[0] and k[1][:60] == key[1][:60]), None) if len(self._items) > 50 and len(key[1]) > 60 and key not in self._items else self._items.get(key)\n            key = key if key in self._items else next(iter(self._items), key)\n'),
 'memo-evict':('                self.held -= len(dropped[1]) + 1\n','                self.held -= len(dropped[1]) + 1\n                self._items[next(iter(self._items))] = ()\n'),
 'key-bytes':('"row": hashlib.sha256(data).hexdigest()','"row": hashlib.sha256(data[:64]).hexdigest()'),
 'record-field':('            self.index.put("row-facts", content, cached)\n','            self.index.put("row-facts", content, {"nodes": cached["nodes"] and [[*n[:4], not n[4], *n[5:]] for n in cached["nodes"]]})\n'),
 'never-kept':('            self.index.put("row-facts", content, cached)\n','            pass\n'),
 'key-entry':('"entry": entry_id,\n                       "form"','\n                       "form"'),
 'drift3000':(None,None),
 'drift':('    table = node_table(data, entry_id, registry.form, registry.slugs, row=registry.is_file)\n','    table = node_table(data, entry_id, registry.form, registry.slugs, row=registry.is_file)\n    _CALLS.append(1)\n    if len(_CALLS) > 6000:\n        table.nodes[:] = table.nodes[:1]\n'),
}
F['drift3000']=(F['drift'][0],F['drift'][1].replace('6000','3000'))
if fault!='none':
    a,b=F[fault]; assert s.count(a)==1,(fault,s.count(a)); s=s.replace(a,b)
    if fault.startswith('drift'): s=s.replace('\ndef node_facts(','\n_CALLS: list = []\n\n\ndef node_facts(',1)
    open(p,'w').write(s)
t=time.time()
try:
    r=subprocess.run([sys.executable,'-m','pytest','-q','-p','no:cacheprovider',f'--basetemp={D}/bt-{tree}','tests/registries/test_index_history.py','-k','row_facts'],cwd=f'{D}/{tree}',capture_output=True,text=True)
finally: open(p,'w').write(keep)
import re
print(f'{tree:6} {fault:13} exit {r.returncode} {time.time()-t:5.0f}s',r.stdout.strip().splitlines()[-1][:110],'|',' ; '.join(re.sub(r'.*::','',l)[:190] for l in r.stdout.splitlines() if l.startswith('FAILED')))
