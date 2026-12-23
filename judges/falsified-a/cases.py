"""Files as git leaves them (default merge style) or as a guide writes them, the refused lines expected."""
from tessr.documents import markdown as M
S='<<<<<<< HEAD\nport = 80\n=======\n'
CASES={
'A shown conflict, side A closes the fence inside git\'s conflict':('# M\n\n```text\n'+S+'<<<<<<< HEAD\nport = 8081\n>>>>>>> feature\n```\nKeep one.\n=======\nport = 9090\n>>>>>>> feature\n```\nKeep both.\n>>>>>>> side\n',[7]),
'B the same, whole shown conflicts on both sides':('```\n<<<<<<< HEAD\n<<<<<<< x\na\n=======\nb\n>>>>>>> y\n```\nA.\n=======\n<<<<<<< x\na\n=======\nc\n>>>>>>> y\n```\nB.\n>>>>>>> side\n','refused'),
'C a conflict nested in another, one fence':('````\n<<<<<<< a\nx\n=======\n```\n<<<<<<< HEAD\nours\n=======\ntheirs\n>>>>>>> side\n```\n>>>>>>> b\n````\n',[]),
'D the same in one HTML comment':('<!--\n<<<<<<< a\nx\n=======\n<<<<<<< HEAD\nours\n=======\ntheirs\n>>>>>>> side\n>>>>>>> b\n-->\n',[]),
'E nested on the first side, one fence':('```\n<<<<<<< a\n<<<<<<< HEAD\nours\n=======\ntheirs\n>>>>>>> side\n=======\ny\n>>>>>>> b\n```\n',[]),
'F two whole conflicts in one fence, one in prose after':('```\n'+(S+'t\n>>>>>>> s\n')*2+'```\n\n'+S+'t\n>>>>>>> s\n',[14]),
'G an unfinished marker in a fence, a conflict in prose':('```\n<<<<<<< HEAD\n```\n\n'+S+'t\n>>>>>>> s\n',[5]),
'H opening and middle alone in a fence, a conflict in prose':('```\n<<<<<<< HEAD\nx\n=======\n```\n\n'+S+'t\n>>>>>>> s\n',[7]),
'I opening and middle alone, then a whole shown one, one fence':('```\n<<<<<<< HEAD\nx\n=======\n\n'+S+'t\n>>>>>>> s\n```\n',[]),
}
bad=0
for name,(text,want) in CASES.items():
    got=[c[0] for c in M.parse(text.encode(),tables=True).conflicts]; bad+=not(bool(got) if want=='refused' else got==want)
    print('ok  ' if (bool(got) if want=='refused' else got==want) else 'FAIL',name,'expected',want,'got',got)
raise SystemExit(bool(bad))
