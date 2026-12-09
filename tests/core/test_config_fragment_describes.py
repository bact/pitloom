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
from typing import Any

import pytest

from pitloom.core._config_keys import KNOWN_ENTRY_KEYS
from pitloom.core.config import FragmentConfig, parse_pitloom_config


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
        "[tool.pitloom.fragment] files entry 0: unknown key role"
    ]


def test_role_is_no_entry_key_and_no_attribute() -> None:
    known = KNOWN_ENTRY_KEYS[("fragment", "files")]
    assert "describes" in known
    assert "role" not in known
    assert not hasattr(FragmentConfig(path="a.json"), "role")
    old: dict[str, Any] = {"path": "a.json", "role": "x"}
    with pytest.raises(TypeError, match="role"):
        # pylint: disable-next=unexpected-keyword-arg
        FragmentConfig(**old)
