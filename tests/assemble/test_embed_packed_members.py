# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An embed into a wheel whose members are packed in each way Python reads: the
other members keep their bytes and how they are packed.

See also: test_embed_core.py (the embed itself) and
tests/core/test_bounded_zip.py (the reader of such members).
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from pitloom.embed import embed_sbom_in_wheel
from tests._wheel_fixtures import DIST_INFO, metadata, spdx3_sbom

pytestmark = pytest.mark.platform

_MEMBERS = {
    "demo/a.py": b"x = 1\n" * 50_000,
    "demo/empty.py": b"",
    f"{DIST_INFO}/METADATA": metadata(),
    f"{DIST_INFO}/RECORD": b"demo/a.py,,\ndemo/empty.py,,\n",
}
#: Zstandard is read from Python 3.14.
_KINDS = {
    name: getattr(zipfile, name)
    for name in (
        "ZIP_STORED",
        "ZIP_DEFLATED",
        "ZIP_BZIP2",
        "ZIP_LZMA",
        "ZIP_ZSTANDARD",
    )
    if hasattr(zipfile, name)
}


@pytest.mark.parametrize("kind", _KINDS.values(), ids=_KINDS)
def test_the_other_members_are_copied_as_they_are(tmp_path: Path, kind: int) -> None:
    wheel = tmp_path / "demo-1.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w", kind) as made:
        for name, data in _MEMBERS.items():
            made.writestr(name, data)
    for _ in range(2):  # again, over the first
        _, sbom, _, _ = embed_sbom_in_wheel(wheel, spdx3_sbom())
        with zipfile.ZipFile(wheel) as zf:
            assert zf.testzip() is None
            assert {*zf.namelist()} == {*_MEMBERS, sbom}
            for name in ("demo/a.py", "demo/empty.py", f"{DIST_INFO}/METADATA"):
                assert zf.read(name) == _MEMBERS[name]
                assert zf.getinfo(name).compress_type == kind
