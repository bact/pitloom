# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The loom library run of the content-facts sweep (W7 and W8 of the plan).

Run as a script by ``_cs_run.py`` with the tree's ``src`` on
``PYTHONPATH``: it makes a few dataset and model files in its current
folder, records them in a ``pitloom.loom.run()`` fragment and writes the
fragment as ``sbom.json``. The document uuid (random in a run) is pinned
so the same tree writes the same bytes.

Usage: ``_cs_loom_driver.py CORPUS_ROOT MODE EPOCH`` with MODE ``plain`` (a file
hashed and a file over a one-kilobyte hash ceiling, a Git LFS pointer as a
dataset and as a model, a directory) or ``posix`` (as ``plain``, and a
file and a directory the run may not read: ``chmod 000``, POSIX only);
EPOCH is the creation time, set as ``SOURCE_DATE_EPOCH`` here, which the
loom library reads (the sweep passes the one its other runs get).

See also: ``_cs_corpus.py`` (the case), ``__main__.py``.
"""

from __future__ import annotations

import os
import shutil
import sys
import uuid
from pathlib import Path

from pitloom import _loom_active_run, loom

CEILING = 1024
POINTER = ("tests", "fixtures", "lfs-pointers", "aime-2024-problems.parquet")
MODEL_POINTER = ("tests", "fixtures", "lfs-pointers", "bert-tiny-pytorch-model.bin")


def _make_files(root: Path, mode: str) -> None:
    Path("data.csv").write_bytes(b"a,b\n1,2\n")
    Path("big.bin").write_bytes(bytes(range(256)) * 8)
    shutil.copyfile(root.joinpath(*POINTER), "pointer.parquet")
    shutil.copyfile(root.joinpath(*MODEL_POINTER), "pointer-model.bin")
    Path("model.bin").write_bytes(b"weights\n")
    Path("folder").mkdir()
    Path("folder", "one.txt").write_bytes(b"one\n")
    if mode == "posix":
        Path("secret.bin").write_bytes(b"x")
        os.chmod("secret.bin", 0)
        Path("sealed").mkdir()
        Path("sealed", "a.txt").write_bytes(b"x")
        os.chmod("sealed", 0)


def _record(mode: str, epoch: str) -> None:
    os.environ["SOURCE_DATE_EPOCH"] = epoch
    _loom_active_run.uuid4 = lambda: uuid.UUID(int=1)  # type: ignore[attr-defined]
    with loom.run("sbom.json", pretty=True, max_dataset_hash_bytes=CEILING):
        loom.set_model("small", path="model.bin")
        loom.use_model("pointer", path="pointer-model.bin")
        for name in ("data.csv", "big.bin", "pointer.parquet", "folder"):
            loom.add_dataset(name)
        if mode == "posix":
            loom.add_dataset("secret.bin")
            loom.add_dataset("sealed")


def main(argv: list[str]) -> int:
    """Make the files and record them; return the exit status."""
    root, mode, epoch = Path(argv[0]), argv[1], argv[2]
    _make_files(root, mode)
    try:
        _record(mode, epoch)
    finally:
        if mode == "posix":
            os.chmod("sealed", 0o700)
            os.chmod("secret.bin", 0o600)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
