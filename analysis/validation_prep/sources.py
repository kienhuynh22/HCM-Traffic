"""Run-owned fixture files only. No loader accepts an external file path."""

import json
import os
import stat
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterator

from .core import FLAGS, canonical, digest, require

FILES = ("chi_so.csv", "du_doan.csv")
MANIFEST = "fixture.json"
META = {**FLAGS, "schema": "v1", "source": "train_oof", "version": "fixture-2031-v1",
        "commit": "0" * 40}


def external_source(*args: object, **kwargs: object) -> None:
    require(False, "external sources locked")


def regular(path: Path, directory: bool = False) -> os.stat_result:
    info = path.lstat()
    mode_ok = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    require(mode_ok and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            and (directory or info.st_nlink == 1), "unsafe link or file type")
    return info


def inventory(blobs: dict[str, bytes]) -> dict:
    require(set(blobs) == set(FILES), "unexpected fixture names")
    return {name: {"sha256": digest(b), "rows": len(b.splitlines()) - 1}
            for name, b in blobs.items()}


class _Run:
    def __init__(self, owner: TemporaryDirectory, blobs: dict[str, bytes], manifest: bytes):
        require(set(blobs) == set(FILES), "unexpected fixture names")
        require(type(owner) is TemporaryDirectory, "unknown fixture directory")
        root = Path(owner.name)
        self._root = root
        self.directory = regular(root, True)
        self.pinned = digest(manifest)
        self.identities = {}
        for name, content in {**blobs, MANIFEST: manifest}.items():
            with (root / name).open("xb") as f:
                f.write(content)
            self.identities[name] = regular(root / name)

    @property
    def root(self) -> Path:
        return self._root

    def _read(self, name: str) -> bytes:
        require(name in (*FILES, MANIFEST) and name in self.identities, "unknown source")
        require(os.path.samestat(self.directory, regular(self.root, True)), "foreign directory")
        p = self.root / name
        identity = self.identities[name]
        require(os.path.samestat(identity, regular(p)), "foreign fixture")
        with p.open("rb") as f:
            require(os.path.samestat(identity, os.fstat(f.fileno())), "foreign handle")
            return f.read()

    def verified(self) -> dict[str, bytes]:
        raw = self._read(MANIFEST)
        require(digest(raw) == self.pinned, "manifest fingerprint")
        manifest = json.loads(raw)
        require(manifest.get("meta") == META, "manifest metadata")
        require(set(manifest.get("files", {})) == set(FILES), "manifest inventory")
        blobs = {name: self._read(name) for name in FILES}
        for name, entry in inventory(blobs).items():
            expected = manifest["files"][name]
            require(expected["sha256"] == entry["sha256"], name + ": checksum")
            require(expected["rows"] == entry["rows"], name + ": row count")
        return blobs


@contextmanager
def fixture_files(blobs: dict[str, bytes]) -> Iterator[_Run]:
    """Called only by the fixture generator and isolated unit tests."""
    manifest = canonical({"meta": META, "files": inventory(blobs)})
    owner = TemporaryDirectory(prefix="synthetic-only-")
    with owner:
        yield _Run(owner, blobs, manifest)
