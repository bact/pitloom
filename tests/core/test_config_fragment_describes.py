# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment entry's label is the key ``describes``
(:attr:`pitloom.core.config.FragmentConfig.describes`); the name ``role``
is no key and no attribute.

See also: test_config.py (the other keys of a ``files`` entry) and
test_config_unknown_keys.py (the unknown-key warning).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core._config_keys import KNOWN_ENTRY_KEYS
from pitloom.core.config import FragmentConfig, parse_pitloom_config
from pitloom.core.creation import CreationMetadata

pytestmark = pytest.mark.platform

_WHEN = "2026-01-01T00:00:00Z"


def _fragments(entry: dict[str, Any]) -> list[FragmentConfig]:
    data = {"tool": {"pitloom": {"fragment": {"files": [entry]}}}}
    return parse_pitloom_config(data).fragments


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]


def test_describes_key_is_read(caplog: pytest.LogCaptureFixture) -> None:
    fragments = _fragments({"path": "a.json", "describes": "ai_model"})
    assert fragments == [FragmentConfig(path="a.json", describes="ai_model")]
    assert not _warnings(caplog)


def test_role_key_is_unknown_and_not_read(caplog: pytest.LogCaptureFixture) -> None:
    fragments = _fragments({"path": "a.json", "role": "ai_model"})
    assert fragments == [FragmentConfig(path="a.json")]
    assert fragments[0].describes is None
    assert _warnings(caplog) == [
        "[tool.pitloom.fragment] files entry 0: unknown key role; "
        "renamed to describes, use that key"
    ]


def test_an_unknown_entry_key_gets_no_rename_hint(
    caplog: pytest.LogCaptureFixture,
) -> None:
    _fragments({"path": "a.json", "rolle": "x", "zzz": 1})
    assert _warnings(caplog) == [
        "[tool.pitloom.fragment] files entry 0: unknown key rolle",
        "[tool.pitloom.fragment] files entry 0: unknown key zzz",
    ]


def test_library_names_the_new_key_for_role(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "__init__.py").write_bytes(b"")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0.0"\n'
        '[tool.pitloom.fragment]\nfiles = [{ path = "a.json", role = "x" }]\n',
        encoding="utf-8",
    )
    with caplog.at_level(logging.WARNING):
        generate_project_sbom(
            tmp_path,
            creation_metadata=CreationMetadata(creation_datetime=_WHEN),
            offline=True,
        )
    (said,) = [m for m in _warnings(caplog) if "unknown key" in m]
    assert said.endswith(
        "pyproject.toml: [tool.pitloom.fragment] files entry 0: "
        "unknown key role; renamed to describes, use that key"
    )


def test_role_is_no_entry_key_and_no_attribute() -> None:
    known = KNOWN_ENTRY_KEYS[("fragment", "files")]
    assert "describes" in known
    assert "role" not in known
    assert not hasattr(FragmentConfig(path="a.json"), "role")
    old: dict[str, Any] = {"path": "a.json", "role": "x"}
    with pytest.raises(TypeError, match="role"):
        # pylint: disable-next=unexpected-keyword-arg
        FragmentConfig(**old)
