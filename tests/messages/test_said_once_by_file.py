# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A line said once for a file is said again for another file of the same
relative path: of a project beside it, or in a process that changes its
directory.

See also: tests/test_logging_config.py (``once_path``).
"""

from __future__ import annotations

import ast
import errno
import json
import logging
import zipfile
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_reason_class import warn_bad_reason_class
from pitloom.core import claim as cm
from pitloom.extract import _model_named
from pitloom.extract import _scanner_wheel_directories as _directories
from pitloom.extract._license_detect import read_license_bytes
from pitloom.extract._model_directory import recognise_said
from pitloom.extract._model_directory_disk import child_directories
from pitloom.extract._model_link_out import say_outside
from pitloom.extract.ai_model.directory_formats import Marker, MarkerOverCap
from pitloom.extract.lock._lock_io import warn_unreadable_lock_file
from pitloom.extract.project import _setup_cfg_directives
from pitloom.messages._fragments_say import say_words_superseded, say_words_unknown
from tests._unreadable import refused

# The reason class of one line breaks a rule, as a fragment's can.
pytestmark = [pytest.mark.platform, pytest.mark.handed_in_bad_data]

_LOG = logging.getLogger("pitloom.test")
_NAME = "f"
_WORDS = ("kind=new",)
_MARKER = Marker("saved_model.pb", True)


def _setup_cfg_nested(at: Path) -> None:
    with mock.patch.object(_setup_cfg_directives, "ast", spec=ast) as parser:
        parser.parse.side_effect = RecursionError
        _setup_cfg_directives.resolve_attr_directive("m.v", at, "t")


def _wheel_marker(at: Path) -> None:
    """The line names no wheel: another wheel's directory is another one."""
    with zipfile.ZipFile(at / "w.whl", "w") as wheel:
        wheel.writestr("m.mlpackage/Manifest.json", b"")
    read = mock.Mock(side_effect=MarkerOverCap(_MARKER))
    with (
        zipfile.ZipFile(at / "w.whl") as wheel,
        mock.patch.object(_directories, "_member_reader", return_value=read),
    ):
        _directories.wheel_directories(
            wheel, [("m.mlpackage/Manifest.json", wheel.infolist()[0])], None
        )


def _model_directories(at: Path) -> None:
    (at / "x.mlpackage").mkdir(exist_ok=True)
    child_directories(at, str, 0, "models")


def _model_files(at: Path) -> None:
    (at / "x.gguf").touch()
    with mock.patch.object(_model_named, "MAX_SIBLINGS", 0):
        # pylint: disable-next=protected-access
        _model_named._siblings(at / "x.gguf", "x.gguf", exclude=None)


_BAD_CLASS = spdx3.Annotation(
    statement=json.dumps(
        {
            "schema": cm.FIELDS_SCHEMA_V2,
            "kind": "fields",
            "field": {"a": {"reason": "near-miss"}},
        }
    )
)

#: What is said of a file, or a folder, named alike in each directory.
_SAYERS: dict[str, Callable[[Path], object]] = {
    "lock": lambda at: warn_unreadable_lock_file(
        at / _NAME, PermissionError(errno.EACCES, "denied")
    ),
    "licence": lambda at: read_license_bytes(at / _NAME),
    "outside-model": lambda at: say_outside(at / _NAME, _NAME),
    "words": lambda at: say_words_unknown(_LOG, at / _NAME, _NAME, "urn:a", _WORDS),
    "words-superseded": lambda at: say_words_superseded(
        _LOG, at / _NAME, _NAME, "urn:a", _WORDS
    ),
    "reason-class": lambda at: warn_bad_reason_class([_BAD_CLASS], _NAME, at),
    "setup-cfg-file": lambda at: _setup_cfg_directives.read_listed_file(at, _NAME, "t"),
    "setup-cfg-nested": _setup_cfg_nested,
    "setup-cfg-long": lambda at: _setup_cfg_directives.resolve_attr_directive(
        "long.v", at, "t"
    ),
    "marker": lambda at: recognise_said(
        "m", mock.Mock(side_effect=MarkerOverCap(_MARKER)), "m", at / "m"
    ),
    "marker-in-wheel": _wheel_marker,
    "model-directories": _model_directories,
    "model-files": _model_files,
}


@pytest.mark.parametrize("moves", [True, False], ids=["moves", "stays"])
@pytest.mark.parametrize("say", _SAYERS.values(), ids=_SAYERS)
def test_a_file_of_another_directory_is_another_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    say: Callable[[Path], object],
    moves: bool,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    for number, name in enumerate(["a", "b"], start=1):
        directory = tmp_path / name
        directory.mkdir()
        (directory / _NAME).write_bytes(b"")
        (directory / "m.py").write_bytes(b"v = '1'\n")
        (directory / "long.py").write_bytes(b"v = '" + b"1" * 300 + b"'\n")
        if moves:
            monkeypatch.chdir(directory)
        with refused(directory / _NAME, monkeypatch):
            for _ in range(2):
                say(Path() if moves else directory)
        assert len(caplog.records) == number
