# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.project_file`.

See also: tests/extract/project/test_setup_py_over_cap.py (what each reader of
``setup.py`` does with one over the cap).
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from pitloom.core import project_file
from pitloom.extract.project._sdist_scan import CONFIG_MEMBER_MAX_BYTES
from pitloom.messages import CodedValueError, code_of
from pitloom.messages.files import DISCOVERY_USE

pytestmark = pytest.mark.platform

_CAP = project_file.PROJECT_FILE_MAX_BYTES


def test_the_cap_is_that_of_the_same_file_in_an_sdist() -> None:
    assert _CAP == CONFIG_MEMBER_MAX_BYTES == 1024 * 1024


@pytest.mark.parametrize("raw", [b"", b"a\r\n\xff", b"x" * _CAP], ids=len)
def test_a_file_within_the_cap_is_read_as_it_is(tmp_path: Path, raw: bytes) -> None:
    (tmp_path / "setup.py").write_bytes(raw)
    assert project_file.read_project_file(tmp_path / "setup.py") == raw


def test_a_file_one_byte_over_is_refused_for_its_use(tmp_path: Path) -> None:
    path = tmp_path / "setup.py"
    path.write_bytes(b"x" * (_CAP + 1))
    with pytest.raises(CodedValueError, match="for file discovery; not read") as caught:
        project_file.read_project_file(path, use=DISCOVERY_USE)
    assert code_of(caught.value) == "over-cap"


def test_an_absent_file_is_the_callers_to_say(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        project_file.read_project_file(tmp_path / "setup.py")


class _Recorded(io.BytesIO):
    """A file that keeps the sizes asked of it."""

    def __init__(self, sizes: list[int | None]) -> None:
        super().__init__(b"x" * 9)
        self._sizes = sizes

    def read(self, size: int | None = -1, /) -> bytes:
        self._sizes.append(size)
        return super().read(size)


def test_no_more_of_a_file_is_asked_for_than_tells_it_is_over(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sizes: list[int | None] = []
    monkeypatch.setattr(Path, "open", lambda *_: _Recorded(sizes))
    assert project_file.read_project_file(Path("setup.py")) == b"x" * 9
    assert sizes == [_CAP + 1]


def test_a_byte_order_mark_is_read_as_the_text_has_it(tmp_path: Path) -> None:
    (tmp_path / "setup.cfg").write_bytes(b"\xef\xbb\xbf[metadata]\r\n")
    text = project_file.read_project_text(tmp_path / "setup.cfg")
    assert text == "\ufeff[metadata]\n"


def test_text_that_is_not_utf8_is_not_read(tmp_path: Path) -> None:
    (tmp_path / "setup.cfg").write_bytes(b"[metadata]\nname = d\xe9mo\n")
    with pytest.raises(UnicodeDecodeError):
        project_file.read_project_text(tmp_path / "setup.cfg")


def test_only_its_own_error_is_said() -> None:
    assert not project_file.say_over_cap(ValueError("another"), Path("setup.py"))
