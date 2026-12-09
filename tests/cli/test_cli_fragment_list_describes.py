# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""`loom fragment list` prints a fragment's ``describes`` label as
``DESCRIBES=``; the key ``role`` is an unknown key like any other.

See also: test_cli_fragment_list.py (the rest of the command's tests).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom import __main__

pytestmark = pytest.mark.platform

_PROJECT = '[project]\nname = "smoke"\nversion = "0.1.0"\n'


def _list(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    entry: str,
) -> tuple[str, str]:
    """Stdout and stderr of `fragment list` for one ``files`` *entry*."""
    (tmp_path / "a.spdx3.json").write_bytes(b'{"@graph": []}')
    (tmp_path / "pyproject.toml").write_text(
        f"{_PROJECT}[tool.pitloom.fragment]\nfiles = [{entry}]\n", encoding="utf-8"
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    assert __main__.main() == 0
    captured = capsys.readouterr()
    return captured.out, captured.err


def test_describes_key_is_printed_as_describes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out, err = _list(
        tmp_path,
        monkeypatch,
        capsys,
        '{ path = "a.spdx3.json", describes = "ai_model" }',
    )
    assert out.startswith("PATH=a.spdx3.json DESCRIBES=ai_model REQUIRED=false ")
    assert "ROLE=" not in out
    assert "unknown key" not in err


def test_role_key_is_unknown_and_not_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out, err = _list(
        tmp_path, monkeypatch, capsys, '{ path = "a.spdx3.json", role = "ai_model" }'
    )
    assert out.startswith("PATH=a.spdx3.json DESCRIBES=- REQUIRED=false ")
    assert "ai_model" not in out
    assert (
        "[tool.pitloom.fragment] files entry 0: unknown key role; "
        "renamed to describes, use that key [config-unknown-key]"
    ) in err
