# Review of the contract of piece 4 (492d3d10), evidence
Prototype: 3bf29fd2 + design4/prototype.patch in trials/review4/proto; scripts c1.py..; outputs c*.txt.
1. Merge hook (c4.py, c4.txt; before the piece c4-main.txt): a clean `git merge main` that brings any change under .tessera/ is refused E-IGNORE-STALE / E-DEBT-STALE where the listed finding is E-CITE-STALE/-IDENTITY/-SECTION; full check of the same index 0 findings.
2. Drafted adoption (c2.py drafted_adoption, c2b.txt): REC-9.2 of a drafted adoption's file, section 2 removed: full E-CITE-SECTION a.md:1:5, hook exit 0.
3. UG-7 replay (replay-ug7.txt; build replay-ug7-build.txt): red by the contract's own text, green on the build.
4. Code flips at one place refused: directive UNUSED->REASON, name DUPLICATE->UNREGISTERED, file PORTABLE->UNREGISTERED (c1.txt).
1b. Following the merge hook's own `next:` (c5.txt ignored_merge_remedy, fix_in_merge): item removed -> merge hook 0, full check 1 finding; debt: `tessr fix` 0 rewritten, hook refuses again.
2b. The same with a drafted row of a File registry, RUL-7.2 (c6.txt drafted_row).
3b. UG-7 with the two landings back in the old order and --no-verify on the first: 0 differences (r-fixed.txt). UGD-7: 3 differences on the prototype (r-ugd7.txt), 0 on the build (r-ugd7-build.txt); every other chapter 0 (r-depth.txt 18, r-guide.txt 20).
5. storage.exclude or links.untracked landed alone first, then the file or link: both commits pass (c5.txt); a directive on a candidate or a duplicate name: refused (c5.txt kinds).
6. E-SHAPE-COUNT in a file the change edits, count unchanged: hook passes (c6.txt count_in_changed).
Search: fuzz2.py (design4's fuzz + nested sections, cited_from, padded ids, reasonless directives) seeds 101, 151: 583 commits, 246 under .tessera/, 89 from a green HEAD, 0 differ from the rule's oracle.
Cost: cost.txt.
