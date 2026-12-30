"""The copy of deal in `src/tessr/foundation/deal/`: the run-time part of our fork, each file byte for byte.

    python3 tools/deal_copy.py                      compare the copy with the digests below
    python3 tools/deal_copy.py --from <clone>       write the copy from a clone of the fork that holds `COMMIT`

A change is made in the fork first. `COMMIT` then moves here, `--from` writes the files and prints their digests, and
`FILES` takes them. The linter, the command line and the test helpers of deal are left out, and its `__init__.py` is ours.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

COPY = Path(__file__).resolve().parents[1] / "src" / "tessr" / "foundation" / "deal"
OURS = "__init__.py"
COMMIT = "b7b908037ce2941e4709e1e3ee6d87d7a58506fe"
FILES: dict[str, str] = {
    "LICENSE": "9ea0603c361a29abb880772488b87d9f3fb775f9f64ef266c9f3392d84d2a643",
    "_cached_property.py": "1db94c40bf6778c799681520aeea9859c459ca6be401a307ef052c53650e7b75",
    "_colors.py": "80d0898127b12092d5d1fba4ce600a3ece7c51be78dd6f2d563349cf83cafcad",
    "_exceptions.py": "d72cf56ab34dada99a8cf1963e350afda69a1af7d936397fa239273558448938",
    "_runtime/__init__.py": "2f458c1917435941c912f69698ecdb016ba4b32f431f916e3d9d0d5dfe39e257",
    "_runtime/_contracts.py": "e672a75ecaf63bdd93f733c07446d32795910db2ef3c80947c81f55924e2a364",
    "_runtime/_decorators.py": "b2703137cb0af5999fd5eba426aadd8b70da8a9008fadbd8f676ccaba342d981",
    "_runtime/_dispatch.py": "58091c844aadc8312082c29456069cf2aad88f4e405ecf42d190d42511ca68b2",
    "_runtime/_has_patcher.py": "b2431b18723e74b0f34ff996425c2df43fe05eaef0a891e78ccf98778dbbc1d9",
    "_runtime/_inherit.py": "02cd0d3426485af457b108dd5e8819e72d9835527fc41eec6983de6a380d8dd7",
    "_runtime/_invariant.py": "eec57494b5b296fa50562a16cb3d36e7105118bf2fc1658eeb432a0e703c7dd9",
    "_runtime/_validators.py": "df152f57fa58dd7c1d1c95a8136da07f2fb868b038d8a4362fd347b92030f928",
    "_source.py": "a8d598a14f175b0cf9dfdc3466c3d9552f3764147e8cd78e252e770897c250eb",
    "_state.py": "f77f7fae19ab47e4814691e75289db1f435c49e9a236a09bb50113c6fe9b1f2c",
    "_types.py": "d34f37d7e33f6efa73443ac2c40dc8a5169cdffaf65261c8496f761f347b5495",
    "introspection/__init__.py": "f08cdc4307576aba149df127d0dc4c09787ff2ee57ca260f48456c8f7d187dab",
    "introspection/_extractor.py": "917569d4897e1eeef2ba2a3f81f83586488f6e3a1f93aedacaaccdd6588e435d",
    "introspection/_wrappers.py": "8cc46e4f538e48186be37da72e56a26464edb6e45ee254aee89e3e0c988f969b",
}
"""The SHA-256 of each file of the copy at `COMMIT`."""


def source(name: str) -> str:
    """Where the fork holds the file `name` of the copy."""
    return name if name == "LICENSE" else f"deal/{name}"


def findings(copy: Path = COPY) -> list[str]:
    """What sets `copy` apart from the fork at `COMMIT`, by file."""
    held = {path.relative_to(copy).as_posix(): path for path in sorted(copy.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts}
    held.pop(OURS, None)
    return [*(f"{name}: missing" for name in sorted(FILES.keys() - held.keys())),
            *(f"{name}: no file of the copy" for name in sorted(held.keys() - FILES.keys())),
            *(f"{name}: differs from the fork at {COMMIT[:12]}" for name, path in held.items() if name in FILES
              and hashlib.sha256(path.read_bytes()).hexdigest() != FILES[name])]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from", dest="clone", type=Path, help="a clone of the fork, which the copy is written from")
    clone = parser.parse_args().clone
    for name in FILES if clone is not None else ():
        data = subprocess.run(["git", "-C", str(clone), "show", f"{COMMIT}:{source(name)}"], check=True,
                              capture_output=True).stdout
        (COPY / name).parent.mkdir(parents=True, exist_ok=True)
        (COPY / name).write_bytes(data)
        print(f'    "{name}": "{hashlib.sha256(data).hexdigest()}",')
    found = findings()
    print("\n".join(found) or f"the copy is the fork's at {COMMIT[:12]}: {len(FILES)} files")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
