# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Core Metadata and a ``RECORD`` made to be slow or too long to read.

See also: ``test_core_metadata_text.py`` (what is read and said).
"""

from __future__ import annotations

import sys
import time
from importlib.metadata import distribution
from pathlib import Path

import pytest

from pitloom.core.core_metadata_text import decode_core_metadata, installed_files

pytestmark = pytest.mark.platform

HEAD = b"Metadata-Version: 2.1\nName: loomdep\nVersion: 1.0\n"


@pytest.mark.parametrize(
    "raw",
    [HEAD + b"\xff" * 200_000, HEAD + b"Summary: s\n" + b" x\n" * 1_500_000],
    ids=["undecodable", "folded"],
)
def test_reading_takes_time_in_step_with_the_size(raw: bytes) -> None:
    """In the square of it, minutes."""
    start = time.monotonic()
    assert decode_core_metadata(raw).text
    assert time.monotonic() - start < 30


# A whole path too long, each name of which a file can have, is in no folder
# either: the system says so with ENAMETOOLONG, or EINVAL.
@pytest.mark.parametrize(
    "path",
    ["a" * 300, "a" * 140_000, "/".join(["ab"] * 2_000)],
    ids=["name", "field", "whole"],
)
def test_a_path_no_file_can_have_does_not_end_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    info = tmp_path / "loomdep-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_bytes(HEAD)
    listed = f"{info.name}/METADATA"
    (info / "RECORD").write_text(f"{path},,\n{listed},,\n", encoding="utf-8")
    monkeypatch.setattr(sys, "path", [str(tmp_path)])
    found, lost = installed_files(distribution("loomdep"))
    assert listed in [str(one) for one in found]
    assert path not in [str(one) for one in found]
    assert not lost
