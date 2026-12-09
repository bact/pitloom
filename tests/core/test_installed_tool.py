# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``Tool`` text of a library (:mod:`pitloom.core.installed_tool`):
the one lookup of an installed version and the one ``<name>==<version>``.

See also: ``tests/extract/test_licenseid_tool.py`` (LicenseID through the
same lookup, and every writer of a match with no version read).
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from unittest import mock

import pytest

from pitloom.core import installed_tool as module
from pitloom.core.installed_tool import (
    clear_version_cache,
    installed_tool,
    installed_version,
    versioned_tool,
)
from pitloom.core.internal_error import InternalError

_UNREADABLE: dict[str, object] = {
    "not-installed": PackageNotFoundError("demo"),
    "no-version-key": KeyError("Version"),
    "not-text": UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"),
    "not-opened": PermissionError(13, "denied"),
    "none": None,
}


def _lookup(found: object) -> mock.MagicMock:
    """A stand-in for ``importlib.metadata.version`` that raises *found*,
    an exception, or returns it."""
    lookup: mock.MagicMock = mock.create_autospec(version, spec_set=True)
    if isinstance(found, BaseException):
        lookup.side_effect = found
    else:
        lookup.return_value = found
    return lookup


def test_an_installed_library_is_named_with_its_version() -> None:
    assert installed_version("pytest") == version("pytest")
    assert installed_tool("pytest") == f"pytest=={version('pytest')}"
    assert versioned_tool("demo", "1.0") == "demo==1.0"


def test_a_version_read_is_kept_per_distribution_until_cleared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lookup = _lookup("1.0")
    monkeypatch.setattr(module, "version", lookup)
    assert [installed_tool("demo"), installed_tool("demo")] == ["demo==1.0"] * 2
    lookup.assert_called_once_with("demo")
    lookup.return_value = "2.0"
    assert installed_tool("other") == "other==2.0"
    assert installed_version("demo") == "1.0"
    clear_version_cache()
    assert installed_version("demo") == "2.0"


@pytest.mark.parametrize("found", _UNREADABLE.values(), ids=list(_UNREADABLE))
def test_a_version_that_cannot_be_read_is_the_name_alone_and_not_kept(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    found: object,
) -> None:
    """Never ``<name>==None``; nothing raised or said; looked up again."""
    lookup = _lookup(found)
    monkeypatch.setattr(module, "version", lookup)
    assert installed_version("demo") is None
    assert installed_tool("demo") == "demo"
    assert lookup.call_count == 2
    lookup.side_effect = None
    lookup.return_value = "1.2"
    assert installed_tool("demo") == "demo==1.2"
    assert not caplog.records
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    "error", [InternalError("a bug"), ValueError("other")], ids=["internal", "value"]
)
def test_an_error_that_is_no_unreadable_version_is_raised(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    monkeypatch.setattr(module, "version", _lookup(error))
    with pytest.raises(type(error)):
        installed_tool("demo")
