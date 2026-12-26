# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A line said once for a file is said again for another file of the same
relative path, in a process that changes its directory.

See also: tests/test_logging_config.py (``once_path``).
"""

from __future__ import annotations

import errno
import logging
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.extract._license_detect import read_license_bytes
from pitloom.extract._model_link_out import say_outside
from pitloom.extract.lock._lock_io import warn_unreadable_lock_file
from pitloom.messages._fragments_say import say_words_superseded, say_words_unknown
from tests._unreadable import refused

pytestmark = pytest.mark.platform

_LOG = logging.getLogger("pitloom.test")
_NAME = "f"
_WORDS = ("kind=new",)

_SAYERS: dict[str, Callable[[], object]] = {
    "lock": lambda: warn_unreadable_lock_file(
        Path(_NAME), PermissionError(errno.EACCES, "denied")
    ),
    "licence": lambda: read_license_bytes(Path(_NAME)),
    "outside-model": lambda: say_outside(Path(_NAME), _NAME),
    "words": lambda: say_words_unknown(_LOG, Path(_NAME), _NAME, "urn:a", _WORDS),
    "words-superseded": lambda: say_words_superseded(
        _LOG, Path(_NAME), _NAME, "urn:a", _WORDS
    ),
}


@pytest.mark.parametrize("say", _SAYERS.values(), ids=_SAYERS)
def test_a_file_of_another_directory_is_another_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    say: Callable[[], object],
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    for number, name in enumerate(["a", "b"], start=1):
        directory = tmp_path / name
        directory.mkdir()
        (directory / _NAME).write_bytes(b"")
        monkeypatch.chdir(directory)
        with refused(directory / _NAME, monkeypatch):
            say()
            say()
        assert len(caplog.records) == number
