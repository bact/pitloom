# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files the content-facts sweep writes for its corpus, byte for byte
the same on every run: a wheel around a model (of any format), a project
holding a Git LFS pointer, and a GGUF file whose header walk a bound
stops.

See also: ``_cs_corpus.py`` (the cases), ``_cs_writers.py`` (the writers
each reaches).
"""

from __future__ import annotations

import base64
import hashlib
import struct
import zipfile
from io import BytesIO
from pathlib import Path

__all__ = ["gguf_over_bound", "lfs_project", "wheel_bytes"]

#: Elements of the one array of the GGUF file: one more than the walk may
#: skip (``max_gguf_skipped_elements``, 4,194,304).
_GGUF_ELEMENTS = 4_194_305
_GGUF_KEY = b"x.names"
_GGUF_ARRAY, _GGUF_STRING = 9, 8
_CHUNK = 1 << 20


def wheel_bytes(model: bytes, suffix: str = ".safetensors") -> bytes:
    """A small wheel holding *model* as ``sweepdemo/model<suffix>``: fixed
    member times and order."""
    files = [
        ("sweepdemo/__init__.py", b"X = 1\n"),
        (f"sweepdemo/model{suffix}", model),
        (
            "sweepdemo-0.1.0.dist-info/METADATA",
            b"Metadata-Version: 2.1\nName: sweepdemo\nVersion: 0.1.0\n"
            b"Summary: a wheel of the content-facts sweep\n",
        ),
        (
            "sweepdemo-0.1.0.dist-info/WHEEL",
            b"Wheel-Version: 1.0\nGenerator: content_sweep\n"
            b"Root-Is-Purelib: true\nTag: py3-none-any\n",
        ),
    ]
    record = []
    for name, raw in files:
        digest = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).rstrip(b"=")
        record.append(f"{name},sha256={digest.decode('ascii')},{len(raw)}")
    record.append("sweepdemo-0.1.0.dist-info/RECORD,,")
    listing = ("\n".join(record) + "\n").encode()
    files.append(("sweepdemo-0.1.0.dist-info/RECORD", listing))
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, raw in files:
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, raw)
    return buffer.getvalue()


def lfs_project(folder: Path, pointer: bytes) -> Path:
    """A project at *folder* whose package holds the Git LFS pointer
    *pointer* as ``weights.bin``; returns *folder*."""
    package = folder / "src" / "lfsdemo"
    package.mkdir(parents=True)
    (package / "__init__.py").write_bytes(b"X = 1\n")
    (package / "weights.bin").write_bytes(pointer)
    (folder / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n\n'
        b'[project]\nname = "lfsdemo"\nversion = "0.1.0"\ndescription = "demo"\n'
    )
    return folder


def gguf_over_bound(path: Path) -> Path:
    """Write a GGUF file at *path* (about 32 MiB, of zeros but its header)
    with one array of strings longer than the walk skips, so its length is
    declared and not measured; returns *path*."""
    head = b"GGUF" + struct.pack("<IQQ", 3, 0, 1)
    head += struct.pack("<Q", len(_GGUF_KEY)) + _GGUF_KEY
    head += struct.pack("<IIQ", _GGUF_ARRAY, _GGUF_STRING, _GGUF_ELEMENTS)
    left = 8 * _GGUF_ELEMENTS
    with path.open("wb") as out:
        out.write(head)
        while left:
            step = min(left, _CHUNK)
            out.write(bytes(step))
            left -= step
    return path
