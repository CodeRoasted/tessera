from test_cli_next_from_any_folder import junction, short_name, specs
from support.world import write_lf


def test_probe(world, tmp_path):
    repo = specs(world, tmp_path, "a.md")
    away = world.root / "away"
    away.mkdir()
    write_lf(away / "b.md", "# Away\n")
    junction(repo / "docs/specs/out", away)
    other = junction(world.root / "other", repo)
    print("PROBE git lists", world.git(repo, "ls-files", "-co", "--exclude-standard", "docs/specs").split())
    for name, top in (("plain", repo), ("junction", other), ("short", short_name(repo))):
        for at, typed in ((top, "docs/specs/out/b.md"), (top / "docs/specs/out", "b.md"), (top, "docs/specs/a.md")):
            done = world._ran(at, ("adopt", typed, "--plan"), None, None)
            print("PROBE", name, at.name, typed, done.code, (done.out + done.err).splitlines()[:1])
