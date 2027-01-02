# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Of a file over its cap, no more is read than shows that it is over: each
reader of a file whose size was not asked first.

See also: tests/cli/test_cli_fragment_over_cap.py and
tests/extract/project/test_installed_unreadable_marker.py (what is said).
"""

from __future__ import annotations

import io
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from unittest import mock

import pytest

from pitloom.assemble.spdx3 import _fragments_read
from pitloom.core import given_file, wheel_dist_info
from pitloom.extract.project import installed
from pitloom.messages.files import SBOM_USE, Cap
from pitloom.messages.fragments import FragmentReadError

_CAP = 1000
#: The most a reader takes at once.
_CHUNK = 8192


class _Counted(io.BytesIO):
    """A file that counts the bytes it gives."""

    given = 0

    def read(self, size: int | None = -1, /) -> bytes:
        data = super().read(size)
        self.given += len(data)
        return data


@pytest.mark.parametrize(
    ("read", "where", "limit"),
    [
        (
            _fragments_read.read_fragment_bytes,
            _fragments_read,
            (given_file, "FETCH_MAX_BYTES"),
        ),
        (
            # pylint: disable-next=protected-access
            installed._read_marker_text,
            installed,
            (wheel_dist_info, "MAX_METADATA_BYTES"),
        ),
    ],
    ids=["fragment", "installed"],
)
def test_no_more_is_read_than_shows_it_is_over(
    monkeypatch: pytest.MonkeyPatch,
    read: Callable[[Path], object],
    where: ModuleType,
    limit: tuple[ModuleType, str],
) -> None:
    monkeypatch.setattr(*limit, _CAP)
    file = _Counted(b"x" * 100_000)
    with mock.patch.object(where, "open_regular_file", return_value=file):
        try:
            found = read(Path("large"))
        except FragmentReadError as exc:
            found = exc
    assert isinstance(found, (Cap, FragmentReadError))
    assert _CAP < file.given <= _CAP + _CHUNK


def test_no_more_is_read_of_a_given_document(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(given_file, "FETCH_MAX_BYTES", _CAP)
    file = _Counted(b"x" * 100_000)
    with pytest.raises(ValueError, match="JSON-document cap"):
        # pylint: disable-next=protected-access
        given_file._read_capped(file, "large", SBOM_USE)
    assert _CAP < file.given <= _CAP + _CHUNK
