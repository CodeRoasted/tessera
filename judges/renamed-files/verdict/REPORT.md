# Verdict on heph/dated-places 43a9f115 (src, docs, tests byte for byte 5dad3b1e, where all was run)

REFUSED, for one defect: D1. Contract: 4e204918 (what the build holds).

## Defects
D1. An unedited document of an excluded folder is refused under candidates = "named". hand/h1.py named_exclude, hand/h4.py, hand/h5.py excl.
    Cause, citations/held.py Held.files: `registry.holds(path) or registry.follows(path)`; under "named" both leave out an excluded file the template does not name.
    It also refuses with no rename: exclude removed or candidates changed to "all", or `include` added, and the file adopted where it stood.
D2. cited_from reads blame: hand/h9.py (rename onto a held name landed by squash; delete then restore), hand/h12.py (a row moved in its file; a page moved onto a held name). Same on main. Contract gap.
D3. next: lines that offer another Entry's document: hand/p3.py, p3b.py, p3c.py; logs/p3b-*. Same on main. Judged apart.
Outside the piece, same on main: hand/h11.py, a clone shallow at the Horizon reads an Entry deleted, or moved with no record, before the Horizon as pending; the full clone reads it unbound, or followed.
Remark: E-GIT for a missing Ledger commit has `next: git fsck`, which names the damage and does not lead out (h8 missing_ledger).

## Evidence
logs/gen-*.json (search), logs/f-*.txt and logs/faults.txt (faults), logs/cost*.txt, logs/gh-*.log, logs/dog.txt, logs/hand-5dad3b1e/.
The first parts (gen-1) were stopped by me for a fault of the instrument and are not counted. Seed 7200024 was a fault of the instrument (two rows with one id), and passes since the repair.
Figures, faults and limits: as in the reply to the lead (reply.txt).
