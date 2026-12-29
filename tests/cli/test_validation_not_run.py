# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A validation without its SPDX files says "not validated", never "invalid".

See also: :mod:`tests.cli.test_validate_messages`.
"""

from __future__ import annotations

import http.client
import ssl
import urllib.error
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.cli.commands._spdx3_validation import DocumentsNotLoadedError
from pitloom.messages.fragments import was_not_downloaded
from tests.assemble.conftest import _make_dummy_wheel, _spdx3_json_with_subject

_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
_ABOVE = "spdx3-validate says why above [validation-network-failed]"
_CAUSE = "not checked, a file the check needs was not downloaded"
_UTILS = "pitloom.cli.commands.utils"


class _ValidateError(DocumentsNotLoadedError):
    """What the validation raises for the validator's own error."""


def _failure(cause: BaseException | None) -> _ValidateError:
    """What the validator raises from *cause*."""
    failure = _ValidateError(f"Failed to read @context {_CONTEXT}: {cause}")
    failure.__cause__ = cause
    return failure


def _use(monkeypatch: pytest.MonkeyPatch, failure: Exception) -> None:
    """Every command's validator raises *failure*."""

    def validate(*_args: object, **_keywords: object) -> object:
        raise failure

    monkeypatch.setattr(f"{_UTILS}.validate_documents", validate)


def _run(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *args: str
) -> tuple[int, list[str]]:
    monkeypatch.setattr("sys.argv", ["loom", *args])
    code = __main__.main()
    return code, capsys.readouterr().err.splitlines()


def _sbom(folder: Path, name: str) -> str:
    path = folder / name
    path.write_text(_spdx3_json_with_subject("p", "1.0.0"), encoding="utf-8")
    return str(path)


@pytest.mark.parametrize(
    ("cause", "expected"),
    [
        (urllib.error.URLError("refused"), True),
        (ssl.SSLError("record layer failure"), True),
        (http.client.IncompleteRead(b""), True),
        (ConnectionResetError("reset"), True),
        (TimeoutError("timed out"), True),
        (PermissionError("a file on disk"), False),
        (ValueError("not JSON"), False),
        (None, False),
    ],
    ids=lambda value: type(value).__name__,
)
def test_only_a_failed_download_is_one(
    cause: BaseException | None, expected: bool
) -> None:
    """At any depth, and through an implicit chain too."""
    assert was_not_downloaded(_failure(cause)) is expected
    assert was_not_downloaded(_failure(_failure(cause))) is expected
    implicit = _ValidateError("x")
    implicit.__context__ = cause
    assert was_not_downloaded(implicit) is expected


def test_a_chain_that_returns_to_itself_ends() -> None:
    first, second = _ValidateError("a"), _ValidateError("b")
    first.__cause__, second.__cause__ = second, first
    assert was_not_downloaded(first) is False


@pytest.mark.parametrize(
    "failure",
    [_failure(urllib.error.URLError("refused")), http.client.IncompleteRead(b"x")],
    ids=["the-validators-own", "let-through"],
)
@pytest.mark.parametrize("several", [False, True], ids=["one", "several"])
def test_fragment_validate_says_the_sbom_was_not_checked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    several: bool,
    failure: Exception,
) -> None:
    _use(monkeypatch, failure)
    names = ["a.spdx3.json", "b.spdx3.json"][: 1 + several]
    files = [_sbom(tmp_path, name) for name in names]
    code, err = _run(monkeypatch, capsys, "fragment", "validate", *files)
    subject = "the SBOMs were " if several else f"FILE={files[0]}: "
    assert code == 1
    assert err[0].startswith("ERROR: loom fragment validate: spdx3-validate: ")
    assert err[1:] == [f"ERROR: loom fragment validate: {subject}{_CAUSE}; {_ABOVE}"]


@pytest.mark.parametrize(
    ("cause", "said"),
    [
        (
            urllib.error.URLError("refused"),
            f"{_CAUSE}; no wheel was written [validation-network-failed]",
        ),
        (ValueError("x"), "SBOM is not valid; no wheel was written [sbom-invalid]"),
    ],
    ids=["not-downloaded", "not-loadable"],
)
def test_a_given_sbom_not_checked_is_not_embedded(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    cause: Exception,
    said: str,
) -> None:
    """``--validate`` was asked for, so a check that did not run stops it."""
    _use(monkeypatch, _failure(cause))
    wheel = _make_dummy_wheel(tmp_path, "p", "1.0.0")
    before = wheel.read_bytes()
    given = _sbom(tmp_path, "s.spdx3.json")
    code, err = _run(
        monkeypatch, capsys, "embed-wheel", str(wheel), "--sbom", given, "--validate"
    )
    assert code == 1
    assert err[-1] == f"ERROR: loom embed-wheel: FILE={given}: {said}"
    assert wheel.read_bytes() == before


def test_several_sboms_not_loadable_are_not_a_failed_download(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _use(monkeypatch, _failure(ValueError("x")))
    files = [_sbom(tmp_path, name) for name in ("a.spdx3.json", "b.spdx3.json")]
    _, err = _run(monkeypatch, capsys, "fragment", "validate", *files)
    assert "could not be validated" in err[-1]
    assert err[-1].endswith("[sbom-invalid]")


def test_a_wheel_not_checked_fails_and_the_next_is_still_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``embed-wheel --validate`` keeps the wheel it wrote and exits 1;
    ``validate-wheel`` goes on after it."""
    _use(monkeypatch, http.client.IncompleteRead(b"x"))
    wheels = [str(_make_dummy_wheel(tmp_path, name, "1.0.0")) for name in ("p", "q")]
    code, err = _run(monkeypatch, capsys, "embed-wheel", *wheels, "--validate")
    assert code == 1
    assert sum(line.endswith(f"{_CAUSE}; {_ABOVE}") for line in err) == 2
    assert [line for line in err if "the new SBOM was written" in line] == [
        f"INFO: ARCHIVE='{name}-1.0.0-py3-none-any.whl': the new SBOM was written "
        "into the wheel; the failure after that does not undo it"
        for name in ("p", "q")
    ]
    monkeypatch.setattr("sys.argv", ["loom", "validate-wheel", *wheels])
    assert __main__.main() == 1
    done = capsys.readouterr()
    assert done.out.count("STATUS=failed") == 2
    assert done.err.count("[validation-network-failed]") == 2
