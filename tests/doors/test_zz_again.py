import os, pytest
from support.rewritten import *
from support.world import write_lf
def show(name,here,*a):
    r=here.git(*a); print(f"### {name}: exit {r.returncode}"); print("\n".join(l for l in (r.stdout+r.stderr).splitlines() if l.strip())[:1500]); return r
def again(here,files,*back,m="again"):
    here.must("reset","-q",*(back or("--soft",)),"HEAD~"); here.write(files); here.must("add","-A"); return show(m,here,"commit","-q","-m",m)
def test_f1(world):
    here=desk(world); here.topic({"p.md":"x\n"},{NOTES:CITING})
    again(here,{},m="same"); again(here,{},m="same2"); again(here,{DEC_1:SHIFTED},m="insert (expect told)")
    print("--- kept, reset, unchanged"); again(here,{},m="kept unchanged (expect quiet)")
    print("--- kept, one more line"); again(here,{NOTES:CITING+"\nMore.\n"},m="kept, other line added (quiet)")
    print("--- kept, renamed file"); here.must("mv",NOTES,"other.md"); r=again(here,{},m="kept, renamed")
    now=here.read(DEC_1); 
    print("--- kept, another insertion"); again(here,{DEC_1:now.replace("- New.","- Newer.\n- New.",1)},m="moved again (expect told New->Newer)")
def test_kept_then_first_tip_line_reworded(world):
    """kept, then the line leaves the work and is written anew as the first commit held it"""
    here=desk(world); here.topic({"p.md":"x\n"},{NOTES:CITING}); again(here,{DEC_1:SHIFTED},m="told"); 
    again(here,{NOTES:"Nothing.\n"},m="line removed"); again(here,{NOTES:CITING},m="line back (older tip holds it: K held it, kept)")
def test_kept_only_doc(world):
    """the line is kept, the insertion is then undone: 1.1 is Alpha again, K meant New"""
    here=desk(world); before=here.read(DEC_1); here.topic({"p.md":"x\n"},{NOTES:CITING}); again(here,{DEC_1:SHIFTED},m="told"); again(here,{DEC_1:before},m="insertion undone (K meant New)")
def test_unquestioned_partial(world):
    """commit part by part: line first, unmoved; then the document moves"""
    here=desk(world); here.topic({"p.md":"x\n"},{NOTES:CITING}); here.must("reset","-q","HEAD~"); here.must("add",NOTES); show("line",here,"commit","-q","-m","line"); here.write({DEC_1:SHIFTED}); here.must("add","-A"); show("doc after line",here,"commit","-q","-m","doc")
def test_two_lines_one_kept_in_k(world):
    """K holds the line for Alpha elsewhere, and another alike line is written"""
    here=desk(world); two=CITING+"\nText.\n\n"+CITING; here.topic({"p.md":"x\n"},{NOTES:two}); again(here,{NOTES:CITING},m="one of two kept, unmoved"); again(here,{NOTES:two,DEC_1:SHIFTED},m="both back, moved")
def test_f5(world):
    for g in ("<&-","</dev/null",""):
        pass
    here,old=forked(world); write_lf(here.repo/".git/hooks/post-rewrite","#!/bin/sh\ntessr system post-rewrite $1 <&-\n"); show("closed stdin",here,"rebase","main")
def test_f3(world):
    here=desk(world); here.topic({"p.md":"x\n"},{NOTES:ROWS}); again(here,{DEC_1:SHIFTED,NOTES:ROWS+"- DEC-1.1\n"},m="rows, one more")
    again(here,{},m="again unchanged")
@pytest.mark.parametrize("path",["logs/HEAD","logs/refs/heads/topic","refs/heads/topic","refs/heads/main","packed-refs","refs/heads","logs"])
def test_f4(world,path):
    here=desk(world); here.topic({"p.md":"x\n"},{NOTES:CITING}); here.must("reset","-q","--soft","HEAD~"); here.write({DEC_1:SHIFTED}); here.must("add","-A")
    if path=="packed-refs": here.must("pack-refs","--all")
    f=here.repo/".git"/path; m=f.stat().st_mode; f.chmod(0o300 if f.is_dir() else 0o200)
    try:
        r=here.git("-c","core.hooksPath=/nonexistent","commit","--allow-empty","-m","git alone","--dry-run"); print("git alone",r.returncode,(r.stdout+r.stderr)[:200]); show(path,here,"commit","-q","-m","c")
    finally: f.chmod(m)
