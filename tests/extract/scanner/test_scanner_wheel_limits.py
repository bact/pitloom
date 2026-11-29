# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The wheel scan's per-wheel extraction budget and the wording of a
termination signal during the copy.

See also: :mod:`tests.extract.scanner.test_scanner_wheel_security` (the
per-model ceiling and cleanup).
"""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import io
import signal
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_wheel_sbom
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.embed import ConfigOverrides, embed_wheel_sbom
from pitloom.extract import scanner_wheel
from pitloom.extract.ai_model.limits import ScanBudgetExceeded
from pitloom.extract.scanner_wheel import BUDGET_FACTOR, scan_wheel_for_ai_models
from pitloom.messages import code_of
from tests._model_fixtures import directory_fixture
from tests._wheel_models import safetensors_bytes, write_model_wheel
from tests.argument_errors import integer_refusal
from tests.build_and_read_shared import (
    deliver_sigterm,
    spied_raise_signal,
    use_sys_tmp,
)
from tests.warning_helpers import logged_warnings

_POSIX = sys.platform != "win32"
_MODEL = safetensors_bytes(extra=50)
_SIZE = len(_MODEL)
_CEILING = _SIZE + 200
_TINY = safetensors_bytes()
_TINY_NAME = "demo/z-tiny.safetensors"
_NAMES = [f"demo/m{i:02d}.safetensors" for i in range(12)]


def _scan(wheel: Path, max_bytes: int = _CEILING) -> list[Any]:
    return scan_wheel_for_ai_models(
        wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=max_bytes
    )


def _read_count(models: list[Any]) -> int:
    """How many models had their metadata read (a stub has no provenance)."""
    return sum(bool(m.provenance) for m in models)


def test_models_past_the_budget_are_format_only_with_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, copies: list[Path]
) -> None:
    members = {**dict.fromkeys(_NAMES, _MODEL), _TINY_NAME: _TINY}
    wheel = write_model_wheel(tmp_path, members)
    models = _scan(wheel)
    budget = BUDGET_FACTOR * _CEILING
    fits = budget // _SIZE
    # Not vacuous: the tiny model, last in order, would fit what is left.
    assert fits < len(_NAMES)
    assert fits * _SIZE + len(_TINY) <= budget
    assert [m.format_info.file_path_relative for m in models] == [*_NAMES, _TINY_NAME]
    assert [bool(m.provenance) for m in models] == [True] * fits + [False] * (
        len(_NAMES) - fits + 1
    )
    assert len(copies) == fits  # a model past the budget is not even started
    (message,) = logged_warnings(caplog)
    assert message == (
        f"FILE={wheel.name}: larger than the {budget}-byte per-wheel model-scan"
        " budget cap; the model that would pass it and the models not yet read"
        " are listed without metadata"
    )


@pytest.mark.parametrize("surface", ["generate_wheel_sbom", "embed_wheel_sbom"])
def test_the_budget_follows_the_keyword(
    surface: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``max_model_extract_bytes=`` sets the per-wheel budget too."""
    wheel = write_model_wheel(tmp_path, dict.fromkeys(_NAMES, _MODEL))
    if surface == "generate_wheel_sbom":
        generate_wheel_sbom(wheel, offline=True, max_model_extract_bytes=_CEILING)
    else:
        overrides = ConfigOverrides(offline=True, max_model_extract_bytes=_CEILING)
        embed_wheel_sbom(wheel, overrides=overrides)
    budget = f"larger than the {BUDGET_FACTOR * _CEILING}-byte per-wheel"
    assert len([m for m in logged_warnings(caplog) if budget in m]) == 1


def test_a_wheel_within_the_budget_reads_every_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    wheel = write_model_wheel(tmp_path, dict.fromkeys(_NAMES[:4], _MODEL))
    assert _read_count(_scan(wheel)) == 4
    assert not logged_warnings(caplog)


def test_the_budget_counts_bytes_read_not_bytes_declared(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Each copy's stream holds more than its member declares, so the
    declared-size prefilter passes; the running count stops the copy
    mid-member (kills: no count while copying)."""
    big = safetensors_bytes(extra=90)
    ceiling = len(big) + 10
    wheel = write_model_wheel(tmp_path, dict.fromkeys(_NAMES, _MODEL))
    real_open = zipfile.ZipFile.open
    opens: dict[str, int] = {}

    def lying_open(self: zipfile.ZipFile, name: Any, *a: Any, **k: Any) -> Any:
        key = getattr(name, "filename", name)
        opens[key] = opens.get(key, 0) + 1
        if opens[key] == 2:  # the copy's open, not the header sniff's
            return io.BytesIO(big)
        return real_open(self, name, *a, **k)

    monkeypatch.setattr(zipfile.ZipFile, "open", lying_open)
    models = _scan(wheel, ceiling)
    fits = (BUDGET_FACTOR * ceiling) // len(big)
    assert len(models) == len(_NAMES)
    assert _read_count(models) == fits < len(_NAMES)
    (message,) = logged_warnings(caplog)
    assert "per-wheel model-scan budget cap" in message


@pytest.mark.parametrize(
    ("ceiling", "read"), [(_SIZE, True), (_SIZE - 1, False)], ids=["at", "over"]
)
def test_a_model_of_exactly_the_ceiling_is_read(
    ceiling: int,
    read: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    copies: list[Path],
) -> None:
    """The ceiling is inclusive, declared and actually read alike."""
    wheel = write_model_wheel(tmp_path, {_NAMES[0]: _MODEL})
    # pylint: disable-next=unbalanced-tuple-unpacking
    (model,) = _scan(wheel, ceiling)
    assert bool(model.provenance) is read
    assert len(copies) == (1 if read else 0)  # over: refused before the copy
    assert len(logged_warnings(caplog)) == (0 if read else 1)


@pytest.mark.parametrize("count", [BUDGET_FACTOR, BUDGET_FACTOR + 1])
def test_models_totalling_exactly_the_budget_are_all_read(
    count: int, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The budget is inclusive: ``BUDGET_FACTOR`` models of the ceiling's size
    spend all of it and are read; one more is not."""
    wheel = write_model_wheel(tmp_path, dict.fromkeys(_NAMES[:count], _MODEL))
    models = _scan(wheel, _SIZE)
    assert len(models) == count
    assert _read_count(models) == BUDGET_FACTOR
    messages = logged_warnings(caplog)
    assert len(messages) == (count - BUDGET_FACTOR)  # none, then one
    assert all("per-wheel model-scan budget cap" in m for m in messages)


def test_the_budget_is_per_wheel(tmp_path: Path) -> None:
    wheels = [
        write_model_wheel(tmp_path / str(i), dict.fromkeys(_NAMES[:4], _MODEL))
        for i in range(2)
    ]
    assert [_read_count(_scan(w)) for w in wheels] == [4, 4]


@pytest.fixture(name="sys_tmp")
def fixture_sys_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    return use_sys_tmp(tmp_path, monkeypatch)


def _scan_dirs(sys_tmp: Path) -> list[Path]:
    return [d for d in sys_tmp.iterdir() if d.name.startswith("pitloom-model-scan-")]


@pytest.mark.skipif(not _POSIX, reason="signal handling is POSIX-only here")
def test_sigterm_during_the_copy_waits_for_it_and_says_during(
    tmp_path: Path,
    sys_tmp: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The hold spans the copy, so the message's "during" is true and the copy
    stops at once instead of finishing first."""
    wheel = write_model_wheel(tmp_path / "d", {_NAMES[0]: _MODEL})
    real_open = zipfile.ZipFile.open
    chunks: list[int] = []

    def signalling_open(self: zipfile.ZipFile, name: Any, *a: Any, **k: Any) -> Any:
        # The stream is returned to the caller, which closes it.
        # pylint: disable-next=consider-using-with
        stream = real_open(self, name, *a, **k)
        if not scanner_wheel_is_copying():
            return stream
        real_read = stream.read

        def read(size: int = -1) -> bytes:
            chunks.append(size)
            if len(chunks) == 1:
                deliver_sigterm()
            return real_read(size)

        stream.read = read  # type: ignore[method-assign]
        return stream

    def scanner_wheel_is_copying() -> bool:
        return bool(_scan_dirs(sys_tmp))

    monkeypatch.setattr(zipfile.ZipFile, "open", signalling_open)
    with spied_raise_signal(monkeypatch) as spy:
        with pytest.raises(SystemExit) as excinfo:
            _scan(wheel)
    assert excinfo.value.code == 128 + signal.SIGTERM
    spy.assert_called_once_with(signal.SIGTERM)
    assert len(chunks) == 1  # stopped at the next chunk, not run to the end
    assert not _scan_dirs(sys_tmp)
    (message,) = [m for m in logged_warnings(caplog) if "SIGTERM" in m]
    assert message == (
        "AI model scan: received SIGTERM during the AI model file copy"
        "; exiting after cleanup"
    )


@pytest.mark.skipif(not _POSIX, reason="signal handling is POSIX-only here")
def test_sigterm_while_the_copy_is_parsed_says_after(
    tmp_path: Path,
    sys_tmp: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def read(*_a: Any, **_k: Any) -> None:
        deliver_sigterm()
        pytest.fail("the signal did not end the scan")

    monkeypatch.setattr("pitloom.extract.scanner.read_ai_model", read)
    wheel = write_model_wheel(tmp_path / "d", {_NAMES[0]: _MODEL})
    with spied_raise_signal(monkeypatch), pytest.raises(SystemExit):
        _scan(wheel)
    assert not _scan_dirs(sys_tmp)
    (message,) = [m for m in logged_warnings(caplog) if "SIGTERM" in m]
    assert "received SIGTERM after the AI model file copy" in message


@pytest.mark.parametrize("value", [0, -1, True, "64"])
def test_a_bad_ceiling_names_the_library_parameter_not_a_toml_table(
    tmp_path: Path, value: Any
) -> None:
    with pytest.raises(
        integer_refusal(value),
        match=r"^PitloomConfig\.max_model_extract_bytes: must be",
    ) as err:
        _scan(tmp_path / "absent.whl", max_bytes=value)
    assert "[tool.pitloom]" not in str(err.value)
    assert code_of(err.value) == "option-invalid"


def _manifest(size: int) -> bytes:
    """The Core ML package fixture's ``Manifest.json``, padded with spaces
    to *size* bytes (still the same JSON)."""
    text = (
        directory_fixture(AiModelFormat.COREML_PACKAGE) / "Manifest.json"
    ).read_bytes()
    return text + b" " * (size - len(text))


def test_marker_reads_are_charged_and_refused_once_the_budget_is_spent(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A wheel's model directory markers are read within a budget of their
    own: the read that spends it is said once, and no marker is read after
    it."""
    budget = BUDGET_FACTOR * _CEILING
    members = {
        "demo/a.mlpackage/Manifest.json": _manifest(budget + 1),
        "demo/b.mlpackage/Manifest.json": _manifest(600),
    }
    models = _scan(write_model_wheel(tmp_path / "dist", members))
    assert [m.format_info.file_path_relative for m in models] == ["demo/a.mlpackage"]
    said = [m for m in logged_warnings(caplog) if "model-sidecar budget" in m]
    assert len(said) == 1


def test_a_config_read_is_charged_to_the_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = b'{"model_type": "bert"}\n'
    members = {
        "demo/m/config.json": config,
        "demo/m/model.safetensors": _TINY,
        "demo/m/flax_model.msgpack": b"\x80",
    }
    charged: list[int] = []
    real = scanner_wheel._BesideBudget.spend

    def spend(self: Any, size: int) -> None:
        charged.append(size)
        real(self, size)

    monkeypatch.setattr(scanner_wheel._BesideBudget, "spend", spend)
    _scan(write_model_wheel(tmp_path / "dist", members))
    assert len(config) in charged


def test_reads_beside_the_models_leave_their_budget(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Models totalling exactly the budget are all read with a model
    ``config.json`` and an unread file beside them: the config's read is not
    charged to the models' budget."""
    members: dict[str, bytes] = dict.fromkeys(_NAMES[:BUDGET_FACTOR], _MODEL)
    folder = _NAMES[0].rpartition("/")[0]
    members[f"{folder}/config.json"] = b'{"model_type": "bert"}'
    members[f"{folder}/flax_model.msgpack"] = b"\x80"
    models = _scan(write_model_wheel(tmp_path, members), _SIZE)
    assert _read_count(models) == BUDGET_FACTOR
    assert logged_warnings(caplog) == []


def test_a_spent_beside_budget_is_said_once_and_refuses_every_later_read(
    caplog: pytest.LogCaptureFixture,
) -> None:
    budget = scanner_wheel._BesideBudget(10, "w.whl")
    budget.spend(10)  # at the limit: not spent
    at_limit = budget.exhausted
    assert not at_limit
    for size in (1, 5):
        with pytest.raises(ScanBudgetExceeded):
            budget.spend(size)
    assert budget.exhausted and budget.spent == 16
    said = [m for m in logged_warnings(caplog) if "model-sidecar budget" in m]
    assert len(said) == 1
