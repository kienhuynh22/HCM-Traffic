"""Validate tracked source and documentation without importing the pipeline."""
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def main():
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    files = {ROOT / name.decode() for name in tracked.split(b"\0") if name}
    for path in sorted(files):
        if path.suffix == ".py":
            compile(path.read_bytes(), str(path), "exec")
        if path.suffix == ".svg":
            ET.parse(path)
        if path.suffix != ".md" or "handoff" in path.parts:
            continue  # Package template links resolve after export.
        for link in re.findall(r"\]\(([^ )]+)\)", path.read_text("utf-8-sig")):
            if link.startswith(("https://", "http://", "mailto:")):
                continue
            name, _, anchor = link.partition("#")
            target = (path.parent / name).resolve() if name else path
            if target not in files and not any(target in f.parents for f in files):
                raise ValueError(f"{path}: missing {link}")
            if anchor and target.suffix == ".md":
                titles = re.findall(r"^#+ (.+)$", target.read_text("utf-8-sig"), re.M)
                ids = {re.sub(r"[^\w -]", "", t.lower()).replace(" ", "-") for t in titles}
                if anchor not in ids:
                    raise ValueError(f"{path}: missing section {link}")
    print(f"Checked Python syntax, SVG files and documentation in {len(files)} tracked files.")


if __name__ == "__main__":
    main()
