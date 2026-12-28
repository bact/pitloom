# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``file-unreadable`` family and ``dir-unlistable``: the entry chosen
by the exception, never for an absent path; what stopped the read written
from the exception, never its text (which quotes the path); the closed
table of uses; and no other module saying the family's wording.

See also: tests/test_unreadable_file_surfaces.py (every surface),
tests/messages/test_drift_sources.py (the drift guards).
"""

from __future__ import annotations

import ast
import errno
import logging
import sys
from typing import Any

import pytest

from pitloom.core.internal_error import InternalError
from pitloom.core.path_confine import NotRegularFileError, OutsideRootError
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import (
    FRAGMENT_USE,
    READ_USES,
    Message,
    code_of,
    trusted_message,
)
from pitloom.messages._field_tables import CWD_USE, SCAN_USE
from pitloom.messages.file_discovery import DIR_UNLISTABLE, warn_dir_unlistable
from pitloom.messages.files import (
    CONFIG_USE,
    DISCOVERY_USE,
    FILE_UNREADABLE,
    FILE_UNREADABLE_NOT_DECLARED_ENCODING,
    FILE_UNREADABLE_NOT_UTF8,
    FILE_UNREADABLE_OUTSIDE,
    INPUT_USE,
    LICENSE_USE,
    METADATA_USE,
    REGISTRY_USE,
    SBOM_USE,
    file_unreadable_error,
    warn_file_unreadable,
)
from tests._message_drift import record_problem, source_modules, string_constants

#: A logger the record check of ``tests/conftest.py`` watches.
_LOG = logging.getLogger("pitloom.file_unreadable_check")
#: The path an OS error names: never printed.
_ABS = "/abs/proj/a.txt"
_DECODE = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
_DECODED = "'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"

#: Modules whose own strings still hold the family's wording for a cause of
#: their own, not catalogued yet: path under ``src/pitloom``, with why.
#: Shrink only.
_OTHER_CAUSES: dict[str, str] = {}


def _said(caplog: pytest.LogCaptureFixture) -> logging.LogRecord:
    (record,) = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert record_problem(record) is None
    return record


def _check(record: logging.LogRecord, entry: Message, text: str) -> None:
    """*record* says *entry* as *text*, trusted read back, no path of the
    error in it."""
    assert getattr(record, CODE_ATTR) == entry.code
    assert record.getMessage() == text
    assert trusted_message(f"WARNING: {text} [{entry.code}]") is entry
    assert _ABS not in text


@pytest.mark.parametrize(
    ("exc", "entry", "tail"),
    [
        (
            PermissionError(13, "Permission denied", _ABS),
            FILE_UNREADABLE,
            "Permission denied",
        ),
        (
            OSError(errno.EIO, "Input/output error", _ABS),
            FILE_UNREADABLE,
            "Input/output error",
        ),
        (NotRegularFileError(), FILE_UNREADABLE, "not a regular file"),
        (ValueError(), FILE_UNREADABLE, "ValueError"),
        (_DECODE, FILE_UNREADABLE_NOT_UTF8, f"not UTF-8: {_DECODED}"),
        (OutsideRootError(), FILE_UNREADABLE_OUTSIDE, "outside the project directory"),
    ],
    ids=["denied", "io", "not-regular", "no-text", "not-utf8", "outside"],
)
@pytest.mark.parametrize(
    ("purpose", "said"),
    [
        ({"use": "for file scanning"}, "could not read for file scanning"),
        ({"field": "project.readme"}, "could not read for project.readme"),
    ],
    ids=["use", "field"],
)
def test_the_entry_and_the_failure_are_the_exceptions(
    caplog: pytest.LogCaptureFixture,
    exc: BaseException,
    entry: Message,
    tail: str,
    purpose: dict[str, Any],
    said: str,
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        warn_file_unreadable(_LOG, exc, file="a.txt", **purpose)
    _check(_said(caplog), entry, f"FILE=a.txt: {said}; {tail}")


_ASCII = UnicodeDecodeError("ascii", b"\xc3", 0, 1, "ordinal not in range(128)")
_NOT_DECLARED = (
    "not text of the encoding its coding cookie names: 'ascii' codec can't "
    "decode byte 0xc3 in position 0: ordinal not in range(128)"
)


@pytest.mark.parametrize(
    ("exc", "by_cookie", "entry", "tail"),
    [
        (_ASCII, True, FILE_UNREADABLE_NOT_DECLARED_ENCODING, _NOT_DECLARED),
        (_ASCII, False, FILE_UNREADABLE_NOT_UTF8, "not UTF-8: 'ascii' codec"),
        (_DECODE, True, FILE_UNREADABLE_NOT_UTF8, f"not UTF-8: {_DECODED}"),
        (ValueError(), True, FILE_UNREADABLE, "ValueError"),
    ],
    ids=["declared", "no-cookie-read", "utf-8", "no-decode-error"],
)
def test_a_script_not_text_of_its_declared_encoding_has_its_own_entry(
    caplog: pytest.LogCaptureFixture,
    exc: BaseException,
    by_cookie: bool,
    entry: Message,
    tail: str,
) -> None:
    """Only a decode failure of another codec than UTF-8, in a script read
    by its coding cookie."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        warn_file_unreadable(
            _LOG, exc, file="a.py", use="for usage scanning", by_cookie=by_cookie
        )
    record = _said(caplog)
    assert getattr(record, CODE_ATTR) == entry.code
    text = record.getMessage()
    assert text.startswith(f"FILE=a.py: could not read for usage scanning; {tail}")
    assert trusted_message(f"WARNING: {text} [{entry.code}]") is entry


@pytest.mark.parametrize(
    ("exc", "tail"),
    [
        (PermissionError(13, "Permission denied", _ABS), "Permission denied"),
        (NotRegularFileError(), "not a regular file"),
    ],
    ids=["denied", "not-regular"],
)
def test_a_read_that_raises_says_the_error_line(exc: OSError, tail: str) -> None:
    error = file_unreadable_error(exc, file="c.json", use="for the Croissant document")
    text = f"FILE=c.json: could not read for the Croissant document; {tail}"
    assert isinstance(error, ValueError) and str(error) == text
    assert code_of(error) == "file-unreadable"
    assert trusted_message(f"ERROR: {text} [file-unreadable]") is FILE_UNREADABLE


def test_a_header_read_that_raises_names_the_format_first() -> None:
    denied = PermissionError(13, "Permission denied", _ABS)
    error = file_unreadable_error(denied, file="d/m.gguf", model_format="gguf")
    text = "FORMAT=gguf FILE=d/m.gguf: could not read header; Permission denied"
    assert str(error) == text and code_of(error) == "file-unreadable"
    assert trusted_message(f"ERROR: {text} [file-unreadable]") is FILE_UNREADABLE


@pytest.mark.parametrize(
    "purpose",
    [{}, {"use": "for the Croissant document", "model_format": "gguf"}],
    ids=["neither", "both"],
)
def test_a_read_that_raises_says_one_purpose(purpose: dict[str, str]) -> None:
    denied = PermissionError(13, "Permission denied", _ABS)
    with pytest.raises(InternalError, match="one of use and model_format"):
        file_unreadable_error(denied, file="c.json", **purpose)


@pytest.mark.parametrize(
    ("exc", "match", "purpose"),
    [
        (FileNotFoundError(errno.ENOENT, "No such file", _ABS), "absent", {}),
        (OutsideRootError(), "no ERROR line", {}),
        (_DECODE, "read for a use", {"model_format": "gguf"}),
    ],
    ids=["absent", "outside", "not-utf8-header"],
)
def test_a_read_that_raises_is_never_absent_or_a_warning_only(
    exc: BaseException, match: str, purpose: dict[str, str]
) -> None:
    purpose = purpose or {"use": "for the Croissant document"}
    with pytest.raises(InternalError, match=match):
        file_unreadable_error(exc, file="c.json", **purpose)


def test_a_text_not_utf8_that_raises_says_its_variant() -> None:
    error = file_unreadable_error(_DECODE, file="a\nb.json", use="for the SBOM")
    text = f"FILE='a\\nb.json': could not read for the SBOM; not UTF-8: {_DECODE}"
    assert str(error) == text and code_of(error) == "file-unreadable/not-utf8"
    assert trusted_message(f"ERROR: {text} [file-unreadable/not-utf8]") is not None


def test_a_header_read_names_the_format_first(
    caplog: pytest.LogCaptureFixture,
) -> None:
    denied = PermissionError(13, "Permission denied", _ABS)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        warn_file_unreadable(_LOG, denied, file="m.gguf", model_format="gguf")
    text = "FORMAT=gguf FILE=m.gguf: could not read header; Permission denied"
    _check(_said(caplog), FILE_UNREADABLE, text)


def test_a_directory_says_dir_unlistable(caplog: pytest.LogCaptureFixture) -> None:
    denied = PermissionError(13, "Permission denied", _ABS)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        warn_dir_unlistable(_LOG, denied, directory="pkg/sub", use="for file discovery")
    text = "DIR=pkg/sub: could not list for file discovery; Permission denied"
    _check(_said(caplog), DIR_UNLISTABLE, text)


def _windows_missing() -> OSError:
    """An error Windows reports for a name that is no path
    (``ERROR_INVALID_NAME``, 123): absent, by its ``winerror``."""
    text = "The filename syntax is incorrect"
    if sys.platform == "win32":
        return OSError(errno.EINVAL, text, None, 123)
    exc = OSError(errno.EINVAL, text)
    vars(exc).update(winerror=123)  # what a Windows OSError carries
    return exc


@pytest.mark.parametrize(
    "exc",
    [
        FileNotFoundError(errno.ENOENT, "No such file or directory", _ABS),
        NotADirectoryError(errno.ENOTDIR, "Not a directory", _ABS),
        OSError(errno.ELOOP, "Too many levels of symbolic links", _ABS),
        _windows_missing(),
    ],
    ids=["enoent", "enotdir", "eloop", "winerror-123"],
)
def test_an_absent_path_never_carries_the_code(
    caplog: pytest.LogCaptureFixture, exc: OSError
) -> None:
    """Absent is quiet: the helpers refuse it, so a caller that forgot to
    ask :func:`~pitloom.core.path_probe.is_missing_errno` fails loudly."""
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        with pytest.raises(InternalError, match="absent"):
            warn_file_unreadable(_LOG, exc, file="a.txt", use="for file scanning")
        with pytest.raises(InternalError, match="absent"):
            warn_dir_unlistable(_LOG, exc, directory="d", use="for file discovery")
    assert not caplog.records


@pytest.mark.parametrize(
    "purpose",
    [{}, {"use": "for file scanning", "field": "project.readme"}],
    ids=["none", "two"],
)
def test_exactly_one_purpose_is_named(purpose: dict[str, Any]) -> None:
    denied = PermissionError(13, "Permission denied")
    with pytest.raises(InternalError, match="one of"):
        warn_file_unreadable(_LOG, denied, file="a.txt", **purpose)


@pytest.mark.parametrize("use", ["for fun", "for file scanning ", "file scanning"])
def test_a_use_outside_the_table_is_refused(use: str) -> None:
    with pytest.raises(ValueError, match="is not a use"):
        warn_file_unreadable(_LOG, PermissionError(13, "x"), file="a.txt", use=use)


def test_a_file_named_twice_under_one_key_is_said_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The repeat is ``DEBUG``, never printed, and keeps the code."""
    denied = PermissionError(13, "Permission denied")
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        for _ in range(2):
            warn_file_unreadable(
                _LOG, denied, file="uv.lock", use="for dependency pins", once="k:u"
            )
    levels = [r.levelno for r in caplog.records]
    assert levels == [logging.WARNING, logging.DEBUG]
    assert {getattr(r, CODE_ATTR) for r in caplog.records} == {"file-unreadable"}


def test_a_newline_in_a_name_cannot_forge_a_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    denied = PermissionError(13, "Permission\ndenied")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        warn_file_unreadable(
            _LOG, denied, file="a\nWARNING: x", use="for file scanning"
        )
        warn_dir_unlistable(
            _LOG, denied, directory="d\nWARNING: y", use="for file discovery"
        )
    messages = [r.getMessage() for r in caplog.records]
    assert messages == [
        "FILE='a\\nWARNING: x': could not read for file scanning; Permission denied",
        "DIR='d\\nWARNING: y': could not list for file discovery; Permission denied",
    ]


def _texts(tree: ast.Module) -> dict[str, str]:
    """*tree*'s module-level text constants, by name."""
    return {
        target.id: node.value.value
        for node in tree.body
        if isinstance(node, (ast.Assign, ast.AnnAssign))
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Name)
    }


#: The use constants the catalogue exports, by name, which a module passes
#: imported, not defined.
_SHARED_USES = {
    "CONFIG_USE": CONFIG_USE,
    "DISCOVERY_USE": DISCOVERY_USE,
    "FRAGMENT_USE": FRAGMENT_USE,
    "INPUT_USE": INPUT_USE,
    "LICENSE_USE": LICENSE_USE,
    "METADATA_USE": METADATA_USE,
    "REGISTRY_USE": REGISTRY_USE,
    "SBOM_USE": SBOM_USE,
}

#: The calls that take a ``use=`` of the table: the helpers, and what hands
#: one on to them (a card's kind, the JSON reader).
_USE_TAKERS = frozenset(
    {
        "CardKind",
        "coded_write",
        "decode_member_text",
        "dir_unlistable_error",
        "dir_unlistable_os_error",
        "fetch_json",
        "file_unreadable_error",
        "file_unreadable_os_error",
        "load_project_toml",
        "load_project_toml_bytes",
        "Limits",  # the files beside a local model
        "require_readable",
        "warn_dir_unlistable",
        "warn_file_unreadable",
    }
)


def _handed_on(value: ast.expr) -> bool:
    """Whether *value* hands on a ``use`` given to the caller: the parameter
    ``use``, or a card kind's ``.use``."""
    return (isinstance(value, ast.Name) and value.id == "use") or (
        isinstance(value, ast.Attribute) and value.attr == "use"
    )


def test_every_use_of_the_table_is_passed_and_no_other() -> None:
    """The table is closed and live: every ``use=`` a call of a taker
    passes is a text of it (a literal, a module constant or a shared one)
    or hands one on, and each of its uses is passed by some call."""
    # The input probe passes INPUT_USE, current_dir_error CWD_USE and
    # warn_payload_unreadable SCAN_USE, from inside the catalogue, which
    # source_modules() leaves out.
    passed: set[str] = {INPUT_USE, CWD_USE, SCAN_USE}
    for path, tree in source_modules():
        texts = {**_SHARED_USES, **_texts(tree)}
        for node in ast.walk(tree):
            name = getattr(node, "func", None)
            if getattr(name, "id", getattr(name, "attr", None)) not in _USE_TAKERS:
                continue
            for keyword in getattr(node, "keywords", []):
                value = keyword.value
                if keyword.arg != "use" or _handed_on(value):
                    continue
                if isinstance(value, ast.Name):
                    passed.add(texts[value.id])
                else:
                    assert isinstance(value, ast.Constant), path
                    assert isinstance(value.value, str), path
                    passed.add(value.value)
    assert passed == set(READ_USES)


def test_no_module_says_the_family_wording_on_its_own() -> None:
    """Outside the catalogue, only a line for another cause, listed in
    :data:`_OTHER_CAUSES`, holds the family's wording."""
    found = {
        path
        for path, tree in source_modules()
        if any(
            "could not read " in text or "could not list " in text
            for text in string_constants(tree)
        )
    }
    assert found == set(_OTHER_CAUSES)
