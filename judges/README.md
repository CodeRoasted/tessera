# Instruments and reports of the judges of `epic/check`

Kept so that a successor does not write them again. This branch never lands. Paths inside the scripts are those of the container they were written in (`/home/user/lab/…`).

- `schema-upgrade/`: piece 1. `REPORT.md` is the verdict on f547cd20 (refused), `README.md` says how to run each script on another commit, `repro/` holds one script per defect, exit 1 while it stands.
- `renamed-files/`: piece 2. The generator of histories, the model written from the contract, the faults. Their author's word on what is proved is in `README.md`; the judge's own copy and report come with the verdict.
- `falsified-a/`: piece 3a (conflicts, moved sections, git settings): refused at b8e8ab3c. `cases.py` and `conflicts <commit> cases` give the cases, `e*.py` one defect each, `dm3.py` the silent change of meaning that keeps the moved section out.
- `schema-upgrade/second/`: the second verdict on piece 1: accepted at 7c4bf796, if the whole suite on it is green.
- `renamed-files/second/`: the second verdict on piece 2: accepted at 0edddc3f.
- `ten-findings/`: piece 5a: accepted for nine findings at 01eec059, if a sentence of ADR-26.2.13 is narrowed; the tenth, the label, refused (`lock14b.py`).
- `falsified-a/second/`: the second verdict on piece 3a: the git settings accepted, the conflict's rule refused for one hole; `mixed-block-trial.patch` is the judge's trial of a wider rule, no build.
- `hook/second/`: piece 4 again: accepted at 1589a227; `orc.py` is the judge's own oracle, `fuzz9.py` the search.
- `hook/verdict/`: piece 4: refused at 3bf29fd2, nine cases and two inventories (`REPORT.md`), the generated search `fuzz.py`.
