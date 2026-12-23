"""My own faults, on top of the list. Same harness; tests selected wider: whole files."""
import faults,sys
from faults import *
X={
"history-passed-over":FAULTS["history-passed-over"][3],
"history-registries-unread":[(CONFIG,"        ctx = replace(format_context(git), released=True)\n        validated","        ctx = format_context(git)\n        validated")],
"readable-unread":[(CONFIG,"    ctx = replace(format_context(git), released=True)\n    out: dict[str, bool | None] = {}","    ctx = format_context(git)\n    out: dict[str, bool | None] = {}")],
"own-tree-read-at-14":[(CONFIG,"    released: bool = False\n","    released: bool = True\n")],
"reader-drops-row-form":[(CONFIG,READER,'    14: lambda document: {**document, "schema": SCHEMA_VERSION, "registries": {k: {a: b for a, b in v.items() if a != "rows"} for k, v in document["registries"].items()}},\n')],
"reader-drops-global":[(CONFIG,READER,'    14: lambda document: {k: v for k, v in {**document, "schema": SCHEMA_VERSION}.items() if k != "global"},\n')],
"reader-drops-shape":[(CONFIG,READER,'    14: lambda document: {**document, "schema": SCHEMA_VERSION, "registries": {k: {a: b for a, b in v.items() if a != "shape"} for k, v in document["registries"].items()}},\n')],
"reader-drops-excluded":[(CONFIG,READER,'    14: lambda document: {**document, "schema": SCHEMA_VERSION, "registries": {k: {**v, "storage": {a: b for a, b in v["storage"].items() if a != "exclude"}} for k, v in document["registries"].items()}},\n')],
"equal-newer-says-tree":[(CHECK,"(refused.schema > stated or read and refused.schema == stated)","refused.schema > stated")],
"unreached-passes-unreleased":[(CHECK,"    if current is None:\n        return \"is staged on a default branch","    if current is None:\n        return None\n        return \"is staged on a default branch")],
"next-says-tip-short":[(CHECK,'set baseline = "{commit}" under','set baseline = "{commit[:12]}" under')],
"fetch-kept-names-unreadable":[(FOREIGN,"kept=held_refs(path).get(TIP_REF))","kept=before.get(TIP_REF))")],
"held-unreadable-tip-served":[(FOREIGN,"    record = _unread_record(git, scope)\n    if record is not None:\n        return None if reads_schema(record.schema) else record\n    path = store(git, scope)\n    return _generation(path).unread if (path / \"HEAD\").is_file() else None","    record = _unread_record(git, scope)\n    return None if record is None or reads_schema(record.schema) else record")],
"outlived-not-in-check":[(FOREIGN,"or bool(self.findings) or bool(self.outlived))","or bool(self.findings))")],
"outlived-not-in-reads":[(SERVICE,"        wants = foreign is not None and foreign[0] in state.scopes and foreign_scopes.outlived(self.git, foreign[0])\n","        wants = False\n")],
"read-notice-silent":[(FOREIGN,"    return {\"scopes\": found.scopes_json()} if found.failures or found.unread else {}","    return {}")],
"foreign-reader-no-mapping":[(FOREIGN,"plain = current_spelling(tomllib.loads(data.decode(\"utf-8\")))","plain = tomllib.loads(data.decode(\"utf-8\"))")],
"foreign-validated-at-15":[(FOREIGN,"remote else (), released=True)","remote else ())")],
"unread-json-no-next":[(FOREIGN,'return {"tip": self.tip, "schema": self.schema, "next": self.next(scope)}','return {"tip": self.tip, "schema": self.schema}')],
"detect-reads-14":[(SERVICE,"        committed = (declared_registries(self.git, {REGISTRIES_FILE: self.git.read_paths([spec])[spec]})\n","        from ..config.config import registries_at\n        committed = (registries_at(self.git, commit)\n")],
"newer-next-lower-number":[(CONFIG,'and leave schema = {schema} as it is"','and set schema = {SCHEMA_VERSION}"')],
}
U,N,S="tests/citations/test_check_schema_upgrade.py","tests/config/test_config_schema_newer.py","tests/citations/test_scopes_schema.py"
KEYS={"history-registries-unread":(U,"rewritten_before or the_list_the_release"),"readable-unread":(U,"rewritten_before or the_list_the_release"),
"own-tree-read-at-14":(U,"the_older_file or schema_line_alone or cannot_judge"),"reader-drops-row-form":(U,"the_list_the_release or rewritten_before"),
"reader-drops-shape":(U,"shortened or the_list_the_release"),"unreached-passes-unreleased":(U,"unreleased_schema"),"next-says-tip-short":(U,"unreleased_schema"),
"held-unreadable-tip-served":(S,"counts_as_none or older_schema_no_release"),"outlived-not-in-check":(S,"is_enough or outlives"),
"read-notice-silent":(S,"fetch_fails or not_told"),"foreign-validated-at-15":(S,"upgrades_first or reads_answer"),"unread-json-no-next":(S,"told_to_upgrade or own_move"),
"detect-reads-14":("tests/config/test_detect_coverage.py","form_next"),"equal-newer-says-tree":(N,"test")}
import os
WHOLE=os.environ.get("WHOLE")
T="tests/citations/test_check_schema_upgrade.py tests/config/test_config_schema_newer.py tests/citations/test_scopes_schema.py"
def main():
    b=Path(sys.argv[1]);bad=0
    for n in sys.argv[2:]:
        with tempfile.TemporaryDirectory() as s:
            t=Path(s)/'tree'; shutil.copytree(b,t)
            if n!='clean':
                w=plant(t,X[n])
                if w: print('NOT PLANTED',n,w); continue
            f,p,red,tail=tests(t,*({} if WHOLE else KEYS).get(n,(T,"test")))
            print(('CAUGHT' if f else 'SURVIVED' if p else 'NO TEST RAN'),n,f'{f} failed {p} passed',red[:4],'' if p else tail,flush=True)
if __name__=='__main__': main()
