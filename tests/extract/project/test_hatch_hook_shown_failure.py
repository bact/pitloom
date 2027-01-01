# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a failed run of the Hatchling hook raises: the build tool prints its
traceback, so it holds no text of another library and no credential.

See also: tests/extract/project/test_hatch_hook_report_failure.py (the
``ERROR:`` line).
"""

from __future__ import annotations

import logging
import traceback
from pathlib import Path

import pytest

from pitloom.core.internal_error import InternalError
from pitloom.messages import code_of
from pitloom.messages.targets import input_not_found
from pitloom.plugins.hatch import PitloomBuildHook

from ..conftest import make_hook

pytestmark = pytest.mark.platform

#: Made up: a control character, a password in a URL and a second line.
_RAW = "a\x1bb https://ann:fakepw@h.example/x\nERROR: c"
_SHOWN = r"a\x1bb https://***:***@h.example/x\nERROR: c"


def _raised(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, failure: Exception
) -> tuple[Exception, str]:
    """What the hook raises when its run ends with *failure*, itself raised
    from a library's error, and the traceback printed of it."""

    def fail(*_args: object) -> None:
        try:
            raise RuntimeError(_RAW)
        except RuntimeError as exc:
            raise failure from exc

    monkeypatch.setattr(PitloomBuildHook, "_generate", fail)
    with pytest.raises(Exception) as raised:  # noqa: PT011
        make_hook(str(tmp_path), {}).initialize("standard", {})
    return raised.value, "".join(traceback.format_exception(raised.value))


def test_a_coded_failure_leaves_without_its_cause(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    failure = input_not_found("model file", "x.gguf")
    shown, trace = _raised(monkeypatch, tmp_path, failure)
    assert shown is failure
    assert "fakepw" not in trace and "\x1b" not in trace
    assert "direct cause" not in trace


class _Other(Exception):
    """An exception of no built-in class but the base."""


@pytest.mark.uncoded_output(r"^ERROR: Pitloom build hook: ")
@pytest.mark.parametrize(
    ("failure", "cls"),
    [
        (ValueError(_RAW), ValueError),
        (UnicodeError(_RAW), ValueError),
        (FileNotFoundError(2, _RAW), FileNotFoundError),
        (PermissionError(13, _RAW), PermissionError),
        (OSError(5, _RAW), OSError),
        (ImportError(_RAW), ImportError),
        (InternalError(_RAW), InternalError),
        (_Other(_RAW), RuntimeError),
    ],
    ids=[
        "value",
        "subclass",
        "missing",
        "refused",
        "system",
        "import",
        "internal",
        "other",
    ],
)
def test_a_raw_text_leaves_masked_in_its_class(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure: Exception,
    cls: type[Exception],
) -> None:
    shown, trace = _raised(monkeypatch, tmp_path, failure)
    assert shown.__class__ is cls
    assert str(shown).endswith(_SHOWN)
    assert "fakepw" not in trace and "\nERROR: c" not in trace


@pytest.mark.uncoded_output(r"^ERROR: Pitloom build hook: ")
def test_a_quoted_source_line_is_not_shown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The text of a ``SyntaxError`` is plain; what its traceback quotes is
    not Pitloom's."""
    quoted = SyntaxError("bad", ("x.py", 1, 1, "u = 'https://a:fakepw@h.example'"))
    shown, trace = _raised(monkeypatch, tmp_path, quoted)
    assert isinstance(shown, RuntimeError) and "fakepw" not in trace


class _Group(Exception):
    """An exception that holds others."""

    exceptions = (ValueError(_RAW),)


@pytest.mark.uncoded_output(r"^ERROR: Pitloom build hook: ")
def test_the_members_of_a_group_are_not_shown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A traceback prints them (``ExceptionGroup``, Python 3.11)."""
    group = _Group("several")  # of a plain text
    shown, _trace = _raised(monkeypatch, tmp_path, group)
    assert shown is not group and str(shown) == "several"


@pytest.mark.uncoded_output(r"^ERROR: Pitloom build hook: ")
def test_a_code_stays_on_a_failure_shown_masked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    failure = input_not_found("model file", "x.gguf")
    failure.args = (_RAW,)
    shown, _trace = _raised(monkeypatch, tmp_path, failure)
    assert shown is not failure and str(shown) == _SHOWN
    assert code_of(shown) == "input-not-found"


@pytest.mark.uncoded_output(r"^ERROR: Pitloom build hook: ")
def test_the_failure_as_raised_is_a_masked_debug_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("PITLOOM_DEBUG", "1")
    _raised(monkeypatch, tmp_path, ValueError("outer"))
    (record,) = (r for r in caplog.records if "failure as raised" in r.getMessage())
    assert record.levelno == logging.DEBUG
    assert record.exc_text is not None
    assert "direct cause" in record.exc_text and "fakepw" not in record.exc_text
