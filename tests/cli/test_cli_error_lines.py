# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A newline in a path argument never starts a second, forged line on stderr:
every command's error stays one tagged line, ending in its catalogued code.

See also: tests/test_logging_config.py (the formatter and `print_error`),
tests/messages/test_messages_emit.py (the code a line ends in).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.cli.commands.utils import cli_error_handler, report_error_line
from pitloom.cli.parser import command_frame
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.logging_config import error_frame
from pitloom.messages import (
    CodedValueError,
    Message,
    trusted_message,
)
from pitloom.messages.files import (
    OVER_CAP,
    SOURCE_LINE,
)
from pitloom.messages.models import LFS_POINTER_MALFORMED

_HOSTILE = "a\nWARNING: forged"


@pytest.mark.parametrize(
    "argv",
    [
        ["fragment", "validate", _HOSTILE],
        ["verify-wheel", _HOSTILE],
        ["embed-wheel", "c\nWARNING: x*.whl"],
        ["model", _HOSTILE],
        ["enrich", _HOSTILE],
        ["wheel", _HOSTILE],
        ["merge", _HOSTILE],
        ["project", _HOSTILE],
        ["id", "generate", "--id-registry", _HOSTILE + ".json"],
        ["id", "import", _HOSTILE],
        ["id", "generate", "--project-dir", _HOSTILE],
        ["env", "--python", _HOSTILE, "-o", "o.json"],
        ["generate", _HOSTILE, "-o", "o.json", "-v"],
    ],
    ids=lambda argv: " ".join(argv[:2]),
)
def test_a_hostile_path_cannot_forge_a_line(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    try:
        code = main()
    except SystemExit as exit_:  # argparse refuses an argument
        code = exit_.code if isinstance(exit_.code, int) else 1
    assert code != 0
    lines = capsys.readouterr().err.splitlines()
    assert lines, "no error was reported"
    assert not any(line.startswith("WARNING: forged") for line in lines)
    # Every line is tagged, a usage line, or part of an indented traceback.
    assert all(
        line.startswith(("ERROR: ", "WARNING: ", "INFO: ", "usage: ", " "))
        for line in lines
    )


_LOOKS = "'m': header looks like a Git LFS pointer but is not a valid one"
_CONFIG = (
    "FILE=s.tar.gz:setup.cfg: larger than the 1-byte config-member cap "
    "for the project metadata"
)
_CLONE = (
    "the repository is larger than the 1024-byte max-download-bytes cap; "
    "git clone was stopped"
)


@pytest.mark.parametrize(
    ("raised", "tail", "trusted"),
    [
        (
            CodedValueError(LFS_POINTER_MALFORMED, path="m"),
            f"{_LOOKS} [lfs-pointer-malformed]",
            LFS_POINTER_MALFORMED,
        ),
        (
            CodedValueError(
                OVER_CAP,
                line=SOURCE_LINE,
                file="s.tar.gz:setup.cfg",
                use="for the project metadata",
                limit=1,
                unit="byte",
                purpose="config-member",
            ),
            f"{_CONFIG}; not read [over-cap]",
            OVER_CAP,
        ),
        (
            RemoteSourceError("git.too-large", _CLONE, pitloom_code="over-cap"),
            f"{_CLONE} [over-cap]",
            OVER_CAP,
        ),
        pytest.param(
            RemoteSourceError("git.too-large", "x"),
            "x",
            None,
            marks=pytest.mark.uncoded_output(r"^ERROR: loom model: x$"),
        ),
    ],
    ids=["catalogued", "over-cap-config", "over-cap-remote", "uncatalogued"],
)
def test_an_error_line_ends_in_a_catalogued_code_only(
    capsys: pytest.CaptureFixture[str],
    raised: Exception,
    tail: str,
    trusted: Message | None,
) -> None:
    """Both CLI error reporters, the per-wheel line and the command wrapper,
    end in the code, trusted; both start with the frame of the running
    command."""

    @cli_error_handler
    def _fail(_args: object) -> int:
        raise raised

    with error_frame(command_frame("model")):
        report_error_line(raised)
        assert _fail(object()) == 1
    lines = capsys.readouterr().err.splitlines()
    assert lines == [f"ERROR: loom model: {tail}"] * 2
    assert [trusted_message(line) for line in lines] == [trusted, trusted]


@pytest.mark.parametrize(
    ("raised", "text"),
    [(RuntimeError(), "RuntimeError"), (KeyError(""), "''"), (OSError(" "), " ")],
    ids=["empty", "key-error", "space"],
)
@pytest.mark.uncoded_output(r"^ERROR: loom model: (RuntimeError|''| )$")
def test_an_empty_exception_text_names_its_class(
    capsys: pytest.CaptureFixture[str], raised: Exception, text: str
) -> None:
    """A bare ``raise RuntimeError()`` still says its cause: the line names
    the class, never stopping at the frame; a text that is not empty, even
    one ``str()`` makes of an empty key, is said as it is."""

    @cli_error_handler
    def _fail(_args: object) -> int:
        raise raised

    with error_frame(command_frame("model")):
        assert _fail(object()) == 1
    assert capsys.readouterr().err.splitlines() == [f"ERROR: loom model: {text}"]


_FTP = "ftp://user:SECRET1@example.invalid/f"


@pytest.mark.parametrize(
    ("argv", "shown"),
    [
        (["generate", ".", "-o", f"{_FTP}/o.json"], "o.json: could not write"),
        (["generate", ".", "-o", "o.json", "--creation-datetime", _FTP], "ISO 8601"),
        (["generate", ".", "--bogus", "https:/user:SECRET1@h/x"], "--bogus https:/***"),
        (["generate", ".", "--bogus", "https:\\\\user:SECRET1@h/x"], "--bogus"),
        (["https://h/x?token=SEC RET1"], "?token=***' (choose from"),
        (
            ["generate", ".", "-o", "ftp://u:SE'C\"RET1@h/o.json"],
            "o.json: could not write",
        ),
        (["ftp://u:SE'CRET1@h/x"], 'ftp://***:***@h/x" (choose from'),
    ],
    ids=["output", "datetime", "collapsed", "backslashes", "choice"]
    + ["quotes-in-password", "quote-in-password-choice"],
)
def test_an_error_line_names_no_credential(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    shown: str,
) -> None:
    """A URL quoted by an exception (an output path, a datetime) or by an
    argparse refusal is named without its password or secret parameter,
    whatever a path made of its separators; a quoted one keeps its closing
    quote."""
    (tmp_path / "pyproject.toml").write_bytes(b'[project]\nname = "p"\nversion = "1"\n')
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    code: object
    try:
        code = main()
    except SystemExit as exit_:  # argparse refuses an argument
        code = exit_.code
    assert code
    errors = [ln for ln in capsys.readouterr().err.splitlines() if "ERROR" in ln]
    assert len(errors) == 1
    assert "RET1" not in errors[0]
    assert shown in errors[0]


@pytest.mark.parametrize(
    "target",
    ["ftp:/u:SECRET1@h/x.whl", "ftp:\\u:SECRET1@h\\x.whl"],
    ids=["posix", "windows"],
)
def test_a_no_effect_warning_names_no_credential(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    target: str,
) -> None:
    """The subject of an ``option-no-effect`` warning, a URL a path
    collapsed (no ``://``), is named without its password."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sys, "argv", ["loom", "generate", target, "--allow-build", "-o", "o.json"]
    )
    assert main()
    err = capsys.readouterr().err
    (warning,) = [ln for ln in err.splitlines() if "[option-no-effect]" in ln]
    assert "***:***@h" in warning
    assert "RET1" not in err


@pytest.mark.uncoded_output(
    r"^ERROR: bad 'ftp://\*\*\*:\*\*\*@example\.invalid/f/x\.whl'"
    r" and 'https:/\*\*\*:\*\*\*@h'$"
)
def test_a_per_wheel_line_names_no_credential(
    capsys: pytest.CaptureFixture[str],
) -> None:
    report_error_line(ValueError(f"bad '{_FTP}/x.whl' and 'https:/u:SECRET2@h'"))
    (line,) = capsys.readouterr().err.splitlines()
    assert "SECRET" not in line
    assert line.endswith("x.whl' and 'https:/***:***@h'")
