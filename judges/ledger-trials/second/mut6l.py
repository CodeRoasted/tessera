import subprocess,sys,re,os,time
W='/dev/shm/p5-judge2/'+sys.argv.pop(1)
K={'adopt-map-blind':'drafted_adoption or drafted_row or another_file','map-first':'two_documents or another_file or merged_history or two_rows','map-now-only':'retitled or drafted_row or drafted_adoption','landed-elsewhere':'merged_history','no-choice':'citation','between-notmint':'given_by_no_act or goes_back_to_the_file or after_the_repair','reused-adopt':'reused','reused-sync':'reused','giveback-any':'goes_back','giveback-none':'goes_back','y-any':'any_other_answer or any_answer or a_y_counts','putback-n':'any_other_answer or question_names','putback-silent':'any_other_answer or no_other_command or question_names','putback-silent2':'any_other_answer or no_other_command or question_names','putback-mark':'head_that_gits','putback-lastnumber':'each_clones or question_names','reset-nofloor':'without_a_number or no_floor','reset-unseen':'given_after','reset-unseen-stale':'given_after'}
R='src/tessr/registries/'
T='tests/registries/'
M={
'adopt-map-blind':(R+'mapped.py','        for value in self.versions.values(statement):\n            for final, number','        if statement.member is not None:\n            return None\n        for value in self.versions.values(statement):\n            for final, number',T+'test_drafts_two_documents.py'),
'map-blind':(R+'mapped.py','        for value in self.versions.values(statement):\n            for final, number','        return None\n        for value in self.versions.values(statement):\n            for final, number',T+'test_drafts_two_documents.py'),
'map-first':(R+'mapped.py','        for value in self.versions.values(statement):\n            for final, number','        return self.finals[statement.entry_id][0][0]\n        for value in self.versions.values(statement):\n            for final, number',T+'test_drafts_two_documents.py'),
'map-now-only':(R+'mapped.py','        for value in self.versions.values(statement):\n            for final, number','        for value in [statement.now]:\n            for final, number',T+'test_drafts_two_documents.py'),
'landed-elsewhere':(R+'mapped.py','        if self.registry is None or self.state.coordinate is None:','        if True:',T+'test_drafts_two_documents.py'),
'no-choice':(R+'drafts.py','if len(numbers) > 1 and draft not in stated}','if len(numbers) > 9 and draft not in stated}',T+'test_drafts_two_documents.py'),
'between-notmint':(R+'allocator.py','        if new:\n            self._given[built.commit] = given','        if new and op.startswith("mint"):\n            self._given[built.commit] = given',T+'test_ledger_landed.py'),
'between-none':(R+'allocator.py','            if number is not None:\n                below[key]','            if False:\n                below[key]',T+'test_ledger_landed.py'),
'reused-adopt':(R+'adoption.py','for c in numbered)]), self.registry.reused_numbers)','for c in numbered)]))',T+'test_ledger_landed.py'),
'reused-sync':('src/tessr/engine/service.py','else counter, stated | registry.reused_numbers)','else counter, stated)',T+'test_ledger_landed.py'),
'giveback-any':(R+'converge.py','    if registry.locator(member) not in places or row.locator in places:\n        return False','    if False:\n        return False',T+'test_ledger_landed.py'),
'giveback-none':(R+'converge.py','    if registry.locator(member) not in places or row.locator in places:\n        return False','    if True:\n        return False',T+'test_ledger_landed.py'),
'y-any':('src/tessr/doors/cli.py','if line.strip().lower() == "y":','if line.strip().lower() != "n":',T+'test_ledger_put_back.py '+T+'test_ledger_put_back_each.py '+T+'test_ledger_starting.py'),
'putback-n':('src/tessr/doors/cli.py','            _, payload = client.request("POST", path, {**body, **said, "asks": False})','            said["returned"] += payload.get("returned", [])\n            _, payload = client.request("POST", path, {**body, **said, "asks": False})',T+'test_ledger_put_back.py '+T+'test_ledger_put_back_each.py'),
'putback-silent':(R+'allocator.py','            if any(item.word not in word for item in refused.absent):\n                raise\n            return refused.absent','            return refused.absent',T+'test_ledger_put_back.py '+T+'test_ledger_put_back_each.py'),
'putback-silent2':('src/tessr/engine/service.py','            if any(item.word not in word.returned for item in refused.absent):\n                raise\n','',T+'test_ledger_put_back.py '+T+'test_ledger_put_back_each.py'),
'putback-mark':(R+'allocator.py','        viewed = self.before.get(mark.registry)\n','        viewed = None\n',T+'test_ledger_put_back.py '+T+'test_ledger_put_back_each.py'),
'putback-lastnumber':(R+'returning.py','return f"{prefix}-{absent.counter}"','return f"{prefix}-{absent.counter - 1}"',T+'test_ledger_put_back.py '+T+'test_ledger_put_back_each.py'),
'reset-nofloor':('src/tessr/recovery/reset.py','stopped = gone and (request.floor is None or request.floor <= others)','stopped = False',T+'test_ledger_put_back.py '+T+'test_ledger_put_back_each.py'),
'reset-unseen':('src/tessr/recovery/reset.py','"unseen": self._cited(given, self._landed_tip())','"unseen": []',T+'test_ledger_put_back.py '+T+'test_ledger_put_back_each.py'),
'reset-unseen-stale':('src/tessr/recovery/reset.py','"unseen": self._cited(given, self._landed_tip())','"unseen": self._cited(given, self.state.coordinate)',T+'test_ledger_put_back.py '+T+'test_ledger_put_back_each.py'),
}
M.update({
'owners-moved':(R+'adoption.py','            moved = judgement.moved_files.get(member)\n','            moved = judgement.moved_files.get(member)\n            moved = moved if moved is not None and moved.retired else None\n',T+'test_entries_owners.py'),
'stated-anyclone':('src/tessr/citations/check.py',' and grant.clone == held_clone_id(git.git_dir())','',T+'test_entries_stated_pending.py '+T+'test_ledger_landed.py'),
'stated-anytitle':('src/tessr/citations/check.py','grant.title is not None and grant.title == title and','grant.title is not None and',T+'test_entries_stated_pending.py'),
'place-removed':(R+'granting.py','if row.state != RELEASED}','if row.state not in (RELEASED, "removed")}',T+'test_ledger_places.py'),
'place-exact':(R+'granting.py','        return self._held.get(fold_key(locator))','        return next((row for row in self._held.values() if row.locator == locator), None)',T+'test_ledger_places.py'),
'killed-any':('src/tessr/engine/service.py','        return full.read_bytes() in (rewrite(source, own), rewrite(source, [*own, *stale]))','        return True',T+'test_sync_killed.py'),
'killed-none':('src/tessr/engine/service.py','        return full.read_bytes() in (rewrite(source, own), rewrite(source, [*own, *stale]))','        return False',T+'test_sync_killed.py'),
'local-noview':(R+'returning.py','    if remote is not None:\n        ref','    if False:\n        ref',T+'test_ledger_reading.py'),
'fork-noroute':(R+'returning.py','    route = holder_next(git, state, ledger.ledger_ref(registry)) or ','    route = ',T+'test_ledger_reading.py'),
})
K.update({'owners-moved':'moved_to_another','stated-anyclone':'another_clone or did_not_give','stated-anytitle':'under_no_title','place-removed':'removed_row','place-exact':'folds or folded or case','killed-any':'differs','killed-none':'killed','local-noview':'local_mode','fork-noroute':'fork'})
S='src/tessr/'
M.update({
'F1-nostart-check':(R+'converge.py','            except TesseraError as refused:\n                raise Waiting(refused, missing) from refused\n        if not state.local_mode:','            except TesseraError as refused:\n                pass\n        if not state.local_mode:','tests/doors/test_cli_declare_reused.py'),
'F2-initial-nonce':(R+'ledger.py','    return _build(git, files, (), f"Initialise ledger {registry}\\n" + ','    import os as _o\n    return _build(git, files, (), f"Initialise ledger {registry} {_o.urandom(4).hex()}\\n" + ',T+'test_granted.py'),
'F3-gaps':(R+'converge.py','    return [(before + 1, after - 1) for before, after','    return [(before + 2, after - 1) for before, after',T+'test_entries.py tests/config/test_detect_renames.py'),
'F4-brief-taker':(S+'citations/brief.py','if removal is None and not self.taken(registry, entry):','if removal is None:','tests/citations/test_brief.py'),
'F5-adopted-list':(R+'converge.py','"blob": row.blob} for row in first.rows if row.state == ledger.ACTIVE]}','"blob": row.blob} for row in first.rows[1:] if row.state == ledger.ACTIVE]}','tests/config/test_detect_renames.py tests/config/test_detect_reads_a_template.py '+T+'test_adoption.py '+T+'test_converge.py'),
'F6-prefix-undeclared':(R+'converge.py','    if guard.undeclared:\n','    if guard.undeclared:\n        return None\n    if guard.undeclared:\n','tests/citations/test_check.py'),
'F7-verb-floor':(S+'doors/cli.py','             "publish-floors": ("published", "would publish"),','             "publish-floors": ("published", "publishing"),','tests/doors/test_cli_init.py'),
'F8-verb-back':(S+'doors/cli.py',"{'would put back' if plan else 'put back'}","{'put back'}",'tests/doors/test_cli_init.py'),
'F9-plan-remote':(S+'engine/service.py','if self._drafting() is not None or not state.local_mode else allocator','if self._drafting() is not None else allocator',T+'test_ledger_landed.py tests/engine/test_service_above_view.py'),
'F10-plan-local':(S+'engine/service.py','if self._drafting() is not None or not state.local_mode else allocator','if True else allocator',T+'test_ledger_landed.py'),
'F11-marks-kept':(S+'engine/service.py','        self._level_marks(state, _by_key(held["ledgers"], namespaces["ledgers"]))\n','','tests/recovery/test_clear.py tests/recovery/test_purge.py '+T+'test_ledger_put_back.py'),
'F12-landed-off':(R+'allocator.py','        return None if stopped is None else LandedAbove','        return None if True else LandedAbove','tests/documents/test_rows.py'),
'F13-notyet':(S+'doors/cli.py','''computed against ledger {head or '(not created yet)'}''','''computed against ledger {head}''',T+'test_drafts.py '+T+'test_ledger_starting.py'),
})
K.update({'F1-nostart-check':'ac512_a_configuration or ac513_a_table or could_not_start','F2-initial-nonce':'two_clones_creating','F3-gaps':'ledger_creation_names or converge_lists','F4-brief-taker':'key_was_taken','F5-adopted-list':'converge_lists or no_plan_maps or unnumbered_file_unregistered or line_for_line','F6-prefix-undeclared':'ac135_the_hook','F7-verb-floor':'verb_in_the_past','F8-verb-back':'verb_in_the_past','F9-plan-remote':'adoption_below or no_number_keeps','F10-plan-local':'local_mode_reads','F11-marks-kept':'cannot_place or refused_fetch','F12-landed-off':'inserts_after','F13-notyet':'ac275 or validation'})
env=os.environ
def sh(*a,**k): return subprocess.run(a,capture_output=True,text=True,**k)
if not os.path.isdir(W): sh('git','clone','-q','--shared','/dev/shm/p5-judge2/w5',W)
M['none']=(R+'mapped.py','from __future__ import annotations','from __future__ import annotations',T+'test_drafts_two_documents.py '+T+'test_ledger_landed.py '+T+'test_ledger_put_back.py '+T+'test_ledger_put_back_each.py '+T+'test_ledger_starting.py '+T+'test_ledger_places.py '+T+'test_ledger_reading.py '+T+'test_ledger_regression.py '+T+'test_sync_killed.py '+T+'test_timestamp_numbers.py '+T+'test_entries_stated_pending.py '+T+'test_entries_owners.py')
names=sys.argv[1:] or ['none']+list(M)[:-1]
for n in names:
    f,a,b,t=M[n]
    sh('git','-C',W,'checkout','-q','--','.')
    s=open(f'{W}/{f}').read()
    if s.count(a)!=1: print('BAD',n,s.count(a),flush=True); continue
    open(f'{W}/{f}','w').write(s.replace(a,b))
    c=time.time()
    r=subprocess.run(['/opt/numbers/light','env',f'PYTHONPATH={W}/src','python','-m','pytest','-q','-p','no:cacheprovider','--basetemp',W+'-t',*t.split(),'-k',K[n]],capture_output=True,text=True,cwd=W)
    out=r.stdout
    print(f'== {n} {time.time()-c:.0f}s', (out.strip().splitlines() or [r.stderr[-300:]])[-1],flush=True)
    for l in out.splitlines():
        if l.startswith(('FAILED','ERROR')): print('  ',re.sub(r'^(FAILED|ERROR) tests/registries/','',l)[:230],flush=True)
