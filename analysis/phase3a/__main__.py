"""Only the locked train entry point may access real data."""
import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from ..phase2b.train import FILE, PIN, ROOT, load_train, read_observations, check
from ..phase2b.verify import verify_files
from .tables import calculate
from .report import export, hashes
from .audit import verify

TIMES = {"ci":("17:55","16:00"), "speed":("17:55","16:15")}
PAIR = ("P_11666713f65b317a__B_TO_A", "P_9f5324585f66009d__A_TO_B")


def main():
    check(len(sys.argv)==1, "No path or partition arguments")
    df, scope, metadata = load_train()
    check(scope.pairs == (PAIR,) and all("Nguyễn Oanh" in scope.routes[p] for p in PAIR),
          f"unexpected geometry {scope.pairs}")
    for route, group in df.groupby("segment_direction_id"):
        check(group.road_name.eq(scope.routes[route].split(" · ")[0]).all(), "road mismatch")
    tables = calculate(df, scope, TIMES)
    check(tables["static"].signals_km.notna().all(), "invalid signal count or length")
    verified = verify(tables)
    audit = dict(input=FILE.relative_to(ROOT).as_posix(), input_sha256=PIN, masks=metadata["masks"],
                 rows=len(df), columns=len(df.columns), command="python -B -m analysis.phase3a",
                 owner="Huỳnh Chí Kiên", purpose="Exploratory train analysis", checks=verified)
    extra = """
## Kiểm toán train

[Biên bản review](review.md) · [Manifest](manifest.json) · [Checklist chờ Hiển](ml_review_checklist.md).
"""
    dest = ROOT/"reports/phase3a_review"
    check(dest.resolve() == dest, "redirected reports")
    subprocess.run(["git","check-ignore","-q","--","reports/phase3a_review/manifest.json"],
                   cwd=ROOT, check=True)
    dest.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)/"phase3a"
        export(tables, scope, stage, TIMES, audit, extra)
        count = verify_files(stage)
        read_observations(FILE,"train")
        if dest.exists():
            check(all(p.resolve()==p for p in dest.rglob("*")), "redirected output")
            before, after = hashes(dest), hashes(stage)
            diff = [k for k in before.keys() | after.keys() if before.get(k)!=after.get(k)]
            check(not diff and (stage/"manifest.json").read_bytes()==(dest/"manifest.json").read_bytes(),
                  f"preserve existing report, differences {diff} or manifest")
            print("repeat: identical bytes including manifest")
        else:
            dest.parent.mkdir(exist_ok=True)
            stage.rename(dest)
    print(dest, count, "outputs verified,",sum(verified.values()),"numerical checks, SHA-256",PIN)


if __name__ == "__main__":
    main()
