# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``file-unreadable/not-utf8`` line for a file header that is not text
of its encoding, on each surface that scans headers: CLI ``project`` and
``generate``, the library and the Hatchling hook.

See also: tests/extract/test_file_headers_encoding.py (the decoding) and
tests/assemble/test_message_surfaces_encoding_base.py (the usage scan's).
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from tests.assemble.test_scan_model_usage import _project
from tests.extract.conftest import make_hook

pytestmark = pytest.mark.platform

_CODE = "file-unreadable/not-utf8"
_MESSAGE = (
    "FILE=demo/latin.py: could not read for its file header; not UTF-8: "
    "'utf-8' codec can't decode byte 0xe9 in position 34: invalid continuation byte"
)


def _latin_project(tmp: Path) -> Path:
    """A project whose script states its copyright in latin-1, no cookie."""
    root = _project(tmp, model=False)
    (root / "demo" / "latin.py").write_bytes(
        b"# SPDX-FileCopyrightText: 2020 Jos\xe9\nx = 1\n"
    )
    return root


def _coded(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [
        (r.levelname, r.getMessage())
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == _CODE
    ]


@pytest.mark.parametrize("command", ["project", "generate"])
def test_cli_says_a_header_not_in_its_encoding(
    command: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = _latin_project(tmp_path)
    out = tmp_path / "o.json"
    monkeypatch.setattr(sys, "argv", ["loom", command, str(project), "-o", str(out)])
    assert __main__.main() == 0
    lines = capsys.readouterr().err.splitlines()
    assert [ln for ln in lines if _CODE in ln] == [f"WARNING: {_MESSAGE} [{_CODE}]"]
    assert "Jos" not in out.read_text(encoding="utf-8")


def test_library_says_a_header_not_in_its_encoding(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = _latin_project(tmp_path)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        generate_project_sbom(project, offline=True)
    assert _coded(caplog) == [("WARNING", _MESSAGE)]


def test_hook_says_a_header_not_in_its_encoding(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = _latin_project(tmp_path)
    hook = make_hook(str(project), {})
    build_data: dict[str, Any] = {}
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        hook.initialize("standard", build_data)
    hook.finalize("standard", build_data, "")
    assert _coded(caplog) == [("WARNING", _MESSAGE)]
