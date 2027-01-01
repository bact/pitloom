# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the Hatchling hook says when its run fails: an exception with no
text is named by its class, an SBOM over its cap is not embedded, and an
interrupt or an exit is not a failure of the SBOM, so it is raised with no
``ERROR:`` line.

See also: tests/messages/test_config_hook.py (the line's text and escapes) and
:mod:`tests.extract.project.test_hatch_hook_hook_basic`.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from unittest import mock

import pytest

from pitloom import _wheel_sbom_location
from pitloom.messages import CodedValueError
from pitloom.plugins import hatch
from pitloom.plugins.hatch import PitloomBuildHook

from ..conftest import make_hook

pytestmark = pytest.mark.platform


def _fail_with(monkeypatch: pytest.MonkeyPatch, raised: BaseException) -> None:
    def fail(*_args: object) -> None:
        raise raised

    monkeypatch.setattr(PitloomBuildHook, "_generate", fail)


@pytest.mark.uncoded_output(
    r"^ERROR: Pitloom build hook: (RuntimeError|ValueError|boom)$"
)
@pytest.mark.parametrize(
    ("raised", "tail"),
    [
        (RuntimeError(), "RuntimeError"),
        (ValueError(""), "ValueError"),
        (RuntimeError("boom"), "boom"),
    ],
    ids=["no-args", "empty-text", "text"],
)
def test_an_exception_with_no_text_is_named_by_its_class(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    raised: Exception,
    tail: str,
) -> None:
    _fail_with(monkeypatch, raised)
    with pytest.raises(type(raised)):
        make_hook(str(tmp_path), {}).initialize("standard", {})
    assert capsys.readouterr().err.splitlines() == [
        f"ERROR: Pitloom build hook: {tail}"
    ]


@pytest.mark.parametrize(
    "raised", [KeyboardInterrupt(), SystemExit(1)], ids=["interrupt", "exit"]
)
def test_an_interrupt_or_an_exit_is_raised_with_no_error_line(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    raised: BaseException,
) -> None:
    _fail_with(monkeypatch, raised)
    with pytest.raises(type(raised)):
        make_hook(str(tmp_path), {}).initialize("standard", {})
    assert "ERROR:" not in capsys.readouterr().err


def test_an_sbom_over_the_cap_of_an_embedded_one_fails_the_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """One at the cap is staged; one over it leaves no staging directory."""
    data: dict[str, list[str]] = {}
    (tmp_path / "pyproject.toml").write_bytes(
        b'[project]\nname = "demo"\nversion = "1.0"\n'
    )
    hook = make_hook(str(tmp_path), {})
    hook.initialize("standard", data)
    staged = Path(data["sbom_files"][0])
    size = staged.stat().st_size
    capsys.readouterr()
    monkeypatch.setattr(_wheel_sbom_location, "EMBEDDED_SBOM_MAX_BYTES", 10)
    data.clear()
    with mock.patch.object(hatch, "mkdtemp", return_value=str(tmp_path / "s")) as made:
        (tmp_path / "s").mkdir()
        with pytest.raises(CodedValueError):
            make_hook(str(tmp_path), {}).initialize("standard", data)
    assert made.called and not (tmp_path / "s").exists() and not data
    assert [e for e in capsys.readouterr().err.splitlines() if "ERROR" in e] == [
        f"ERROR: Pitloom build hook: FILE={staged.name}: larger than the 10-byte "
        "embedded-SBOM-size cap; not embedded [over-cap]"
    ]
    monkeypatch.setattr(_wheel_sbom_location, "EMBEDDED_SBOM_MAX_BYTES", size)
    hook.finalize("standard", data, "")
    # pylint: disable-next=protected-access
    folder, _ = hatch._stage_sbom_file("x" * size, staged.name)
    assert (folder / staged.name).stat().st_size == size
    shutil.rmtree(folder)
