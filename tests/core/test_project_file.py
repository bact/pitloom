# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.project_file`.

See also: tests/extract/project/test_setup_py_over_cap.py (what each reader of
``setup.py`` does with one over the cap).
"""

from __future__ import annotations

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


def test_only_its_own_error_is_said() -> None:
    assert not project_file.say_over_cap(ValueError("another"))
