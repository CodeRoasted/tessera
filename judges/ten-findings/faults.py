"""Each fault planted in a copy of the build; which of the piece's tests fails."""
import sys,shutil,subprocess,os,re,time
from pathlib import Path
H=Path("/home/user/lab/verdict5"); C="tests/citations/"
OWN=[C+"test_citations_own_scope.py"]; LNK=[C+"test_check_refused_form_links.py"]; PAT=["tests/migrations/test_migrate_patches.py"]; HOR=[C+"test_rollout_moved_horizon.py"]; ADR=["tests/documents/test_shapes_padded_addresses.py"]; FET=[C+"test_check_configuration_change_findings.py"]; PAD=[C+"test_check_padded_finding.py"]; MEN=["tests/migrations/test_move_debt_mention.py"]; ADO=[C+"test_check_untracked.py"]
cit,ide,rol,cfg,det,sha,srv,ado,chk=("citations/citations.py","citations/identity.py","citations/rollout.py","config/config.py","config/detect.py","documents/shapes.py","engine/service.py","registries/adoption.py","citations/check.py")
X={
"own-not-at-line-start":(cit,'|(?<=^{own}::))"',')"',OWN),
"own-padded-not-read":(cit,'if prefix not in relaxed], state.scope)','if prefix not in relaxed])',OWN),
"own-untracked-not-read":(srv,'table.untracked, state.scope)','table.untracked)',OWN),
"own-out-of-record-key":(cit,'"relaxed": relaxed, "own": state.scope}','"relaxed": relaxed}',OWN),
"own-read-twice":(cit,'citations += [citation for citation in owned if citation not in read_once]','citations += owned',OWN),
"own-token-local":(cit,'[*prefixes, *former], relaxed, state.scope)','[*prefixes, *former], relaxed)',OWN),
"masked-all-nodes":(ide,'kept = _held_once(other)','kept = other.nodes',LNK),
"masked-errors-refused":(ide,'if [node.address for node in kept] !=','if other.errors or [node.address for node in kept] !=',LNK),
"held-every-node":(ide,'if not table.errors or held[node.address.lower()] == 1]','if True]',LNK),
"diff-splitlines":(det,'re.findall("[^\\n]*\\n|[^\\n]+", text) for text','text.splitlines(keepends=True) for text',PAT),
"diff-no-marker":(det,'f"{line}\\n\\\\ No newline at end of file\\n" for','f"{line}\\n" for',PAT),
"diff-cr-dropped":(det,'return "".join(line if line.endswith("\\n")','return "".join(line.replace("\\r\\n","\\n") if line.endswith("\\n")',PAT),
"horizon-not-for-citations":(rol,'state.coordinate, registry.key, state.horizon)','state.coordinate, registry.key)',HOR),
"address-as-read":(sha,'cited = [(address, _token(address, end - start))','cited = [(address, address)',ADR),
"address-any-zeros-lost-name":(sha,'(f" (read as {address})" if written != address else "")','""',ADR),
"fetch-new-mode":(cfg,'        return coordinate_state(git, left)\n','        return located\n',FET),
"fetch-refusal-stands":(srv,'            return self._fetched_configuration()[0].scopes\n        except TesseraError:\n            return None','            return self._fetched_configuration()[0].scopes\n        except ZeroDivisionError:\n            return None',FET),
"fetch-repair-refused":(srv,'                try:\n                    _, state, configuration = self.judged(WORKTREE, read=True)\n                except TesseraError:\n                    raise refused from None','                raise',FET),
"fetch-elsewhere-refused":(srv,'except (DefaultUnlocated, DesiredElsewhere):\n            _, state, configuration','except DefaultUnlocated:\n            _, state, configuration',FET),
"stale-one-not-written":(chk,'return as_written(citation, Diagnostic("E-CITE-STALE"','return (lambda c, d: d)(citation, Diagnostic("E-CITE-STALE"',PAD),
"stale-two-not-written":(chk,'return as_written(citation, Diagnostic(\n        "E-CITE-STALE"','return (lambda c, d: d)(citation, Diagnostic(\n        "E-CITE-STALE"',PAD),
"stale-renamed-not-written":(chk,'return as_written(citation, name_number_error(citation, named, state))','return name_number_error(citation, named, state)',PAD),
"mention-strings-kept":(srv,'        for line, start, end in strings:\n','        for line, start, end in []:\n',MEN),
"mention-whole-line-dropped":(det,'return [(line, column, column + len(value)) for','return [(line, 0, 10000) for',MEN),
"mention-storage-kept":(det,'    storage = ("registries", key, STORAGE_TABLE)\n    for statement in _statements(text):\n','    storage = ("registries", key, STORAGE_TABLE)\n    for statement in []:\n',MEN),
"adopt-refused-counted":(ado,'if place not in refused)','if True)',ADO),
"adopt-drafting-ignored":(chk,'            or state.draft_all or moving.drafting_of(git, tree.read(moving.MOVES_FILE)).on):','            ):',ADO),
"adopt-in-flight-ignored":(chk,"if key not in desired.get(\"registries\", {})\n        or storage_changes(desired, written, [key])])","if False])",ADO),
"adopt-rows-refused-elsewhere":(ado,'if refused <= set(placed.values()):','if True:',ADO),
"adopt-repair-ignored":(chk,'state.repair is not None or worktree_pointers','False or worktree_pointers',ADO),
"adopt-mode-ignored":(chk,'worktree_pointers(git)[1] != state.remote\n','False\n',ADO),
"adopt-count-all":(chk,'adopts=len(hooked or ())','adopts=sum(len(j.unregistered) for j in judgements.values())',ADO),
"adopt-withheld-foreign":(ado,'            elif foreign is not None:\n','            elif foreign == "":\n',ADO),
}
if __name__=="__main__":
    names=sys.argv[1:] or list(X)
    d=H/"faults"/str(os.getpid()); shutil.copytree(H/"build",d,ignore=shutil.ignore_patterns("__pycache__")); subprocess.run("git init -q; git add -A; git -c user.name=j -c user.email=j@e.i commit -qm x",shell=True,cwd=d,check=True)
    for n in names:
        f,a,b,t=X[n]
        p=d/"src/tessr"/f; s=p.read_text(); k=s.count(a)
        if k<1: print(n,"NOT PLANTED"); continue
        p.write_text(s.replace(a,b,1)); t0=time.time()
        extra=os.environ.get("TESTS","").split() or t
        o=subprocess.run([sys.executable,"-m","pytest","-q","--tb=line","-p","no:cacheprovider",*extra],cwd=d,capture_output=True,text=True,env={**os.environ,"PYTHONPATH":str(d/"src")})
        fl=re.findall(r"^FAILED (\S+)",o.stdout,re.M); print(f"{n} planted({k}) {'CAUGHT' if fl else 'MISSED'} {(o.stdout.strip().splitlines() or [o.stderr[-300:]])[-1]} {time.time()-t0:.0f}s\n     "+"\n     ".join(x.split('::')[-1][:130] for x in fl[:3]),flush=True)
        p.write_text(s)
    shutil.rmtree(d)
