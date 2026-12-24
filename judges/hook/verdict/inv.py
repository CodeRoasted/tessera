import ast,sys,pathlib
for f in sys.argv[1:]:
    src=pathlib.Path(f).read_text(); t=ast.parse(src)
    fn={}
    for d in ast.walk(t):
        if isinstance(d,ast.FunctionDef):
            for c in ast.walk(d): fn[id(c)]=d.name
    for c in ast.walk(t):
        if isinstance(c,ast.Call) and c.args and isinstance(c.args[0],ast.Constant) and isinstance(c.args[0].value,str) and c.args[0].value.startswith("E-") and len(c.args)>=3:
            print(f"{f}:{c.lineno} {fn.get(id(c))} {c.args[0].value}\n    loc {ast.unparse(c.args[1])[:110]}\n    msg {ast.unparse(c.args[2])[:420]}")
