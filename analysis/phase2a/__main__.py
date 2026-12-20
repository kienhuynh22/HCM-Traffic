"""Build locally, verify source cells and publish only identical or new outputs."""
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib
import numpy as np
import pandas as pd

from .schema import (HERE, ROOT, VERSION, DICTIONARY, PIN, KEY, ROUTE, check, frame,
                     inputs, inspect, sha)
from .quality import evaluate, MASKS
from .diagnostics import summaries
from .figures import render
from .report import markdown

OUT = ROOT / "data/processed" / (VERSION+"_phase2a") / "train"
REPORT = ROOT / "reports/phase2a"


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False)+"\n",
                    encoding="utf8", newline="\n")


def hashes(folder):
    return {p.relative_to(folder).as_posix(): sha(p.read_bytes())
            for p in sorted(folder.rglob("*")) if p.is_file()}


def csv(path, table):
    table.to_csv(path, encoding="utf-8-sig", index=False, lineterminator="\n")


def dictionary(schema, x):
    result = schema.copy()
    result["dtype"] = result.column.map(x.dtypes.astype(str))
    result["role"] = result.group.replace({"key": "identifier", "provenance": "metadata",
                                           "quality": "quality_flag_or_diagnostic"})
    result.loc[(result.type == "string") & result.group.isin(["static", "calendar"])
               | result.column.eq("weather_code"), "role"] = "categorical"
    for name, (formula, purpose, limit) in MASKS.items():
        result.loc[len(result)] = [name, "bool", "mask", f"{formula}. {purpose}. {limit}.", "bool", "audit"]
    result["ml_default"] = False
    return result


def build(out, report):
    files = inputs()
    before = {name: sha(data) for name, data in files.items()}
    raw, x, schema, routes, status, counts = inspect(files)
    masks, rules, details = evaluate(raw, x, routes, status)
    tables = summaries(raw, x, schema, status, masks)
    tables.update(rules=rules, violations=details)
    out.mkdir(parents=True)
    folder = report / "tables"
    folder.mkdir(parents=True)
    for name, table in tables.items():
        csv(folder / (name+".csv"), table)
    analytical = raw.join(masks.astype(str).apply(lambda col: col.str.lower()))
    csv(out / "analytical.csv", analytical)
    check(frame((out / "analytical.csv").read_bytes()).equals(analytical), "CSV round trip")
    description = dictionary(schema, x)
    csv(out / "dictionary.csv", description)
    write_json(out / "schema.json", dict(key=KEY, unique="observation_id", empty="",
               timezone="Asia/Ho_Chi_Minh", ml_features=[],
               fields=description.set_index("column").loc[analytical.columns].reset_index(
                   names="column").to_dict("records")))
    render(report / "figures", raw, x, masks, routes, tables)
    (report / "preprocessing_report.md").write_text(
        markdown(raw, x, routes, status, masks, tables, counts), encoding="utf8", newline="\n")
    after = {name: sha(data) for name, data in inputs().items()}
    check(before == after, "input changed")
    write_json(out / "audit.json", dict(actor="Huỳnh Chí Kiên / DS111", purpose="train preprocessing",
               before=before, after=after, grid=counts, parse_errors=0, source_cells_verified=raw.size,
               input_rows=len(raw), output_rows=len(analytical), removed=0, imputed=0,
               masks=masks.sum().to_dict(), diagnostic_only=["IQR"], source_columns=raw.shape[1]))
    code = [*HERE.glob("*.py"), DICTIONARY, HERE.parent/"study_scope.json", ROOT/"requirements-analysis.txt"]
    write_json(out / "manifest.json", dict(source=VERSION, partition="train", source_manifest=PIN,
               inputs=before, version=VERSION+"_phase2a", python=platform.python_version(),
               pandas=pd.__version__, numpy=np.__version__, matplotlib=matplotlib.__version__,
               code={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in code},
               rows=len(analytical), columns=len(analytical.columns), routes=raw[ROUTE].nunique(),
               reports="reports/phase2a"))
    write_json(report / "SHA256.json", hashes(report))
    write_json(out / "SHA256.json", {**hashes(out), **{"reports/phase2a/"+k: v for k, v in hashes(report).items()}})


def main():
    with TemporaryDirectory(dir=ROOT) as tmp:
        stage = Path(tmp)
        build(stage/"train", stage/"reports")
        pairs = [(stage/"train", OUT), (stage/"reports", REPORT)]
        for source, target in pairs:
            if target.exists():
                check(hashes(source) == hashes(target), f"Output differs, use a new version: {target}")
        for source, target in pairs:
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                source.rename(target)
        print("Verified:", OUT, REPORT)


if __name__ == "__main__":
    main()
