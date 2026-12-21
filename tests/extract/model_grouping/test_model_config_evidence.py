# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``config.json`` over a cap (its bytes, else the arrays and objects it
opens) is no evidence that the model files beside it are one model, and the
grouping says so in one ``over-cap`` ``WARNING:`` per file, on every route
that reads it: a folder on disk, a project, a wheel.

See also: test_model_grouping.py (what a model config groups) and
tests/test_cap_warnings.py (the over-cap line).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract._model_evidence import (
    config_on_disk,
    config_read_by,
    model_config_evidence,
)
from pitloom.extract.ai_model.hf_config import (
    MODEL_CONFIG_MAX_BYTES,
    MODEL_CONFIG_MAX_CONTAINERS,
)
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.messages.files import over_cap_of
from tests._model_fixtures import unread_files
from tests._wheel_models import write_model_wheel
from tests.extract.model_grouping._grouping_fixtures import (
    MODEL_CONFIG,
    codes,
    put_unread,
    scan,
)

pytestmark = pytest.mark.platform

_F = AiModelFormat
_BYTES = MODEL_CONFIG[:-2] + b" " * MODEL_CONFIG_MAX_BYTES + b"}\n"
_CONTAINERS = (
    b'{"model_type": "gpt2", "a": [' + b"[]," * MODEL_CONFIG_MAX_CONTAINERS + b"[]]}"
)
_NO_EVIDENCE = "not taken as evidence that the model files beside it are one model"


@pytest.mark.parametrize(
    ("raw", "said"),
    [
        (MODEL_CONFIG, None),
        (MODEL_CONFIG + b" " * (MODEL_CONFIG_MAX_BYTES - len(MODEL_CONFIG)), None),
        (_BYTES, f"{MODEL_CONFIG_MAX_BYTES}-byte model-config cap"),
        (
            _CONTAINERS,
            f"{MODEL_CONFIG_MAX_CONTAINERS}-item model-config-array-or-object cap",
        ),
    ],
    ids=["model", "at-the-byte-cap", "over-bytes", "over-containers"],
)
def test_a_config_over_a_cap_is_no_evidence_said_once(
    caplog: pytest.LogCaptureFixture, raw: bytes, said: str | None
) -> None:
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        first = model_config_evidence(raw, "a/config.json", key="k")
        again = model_config_evidence(raw, "b/config.json", key="k")
    assert first is again is (said is None)
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    if said is None:
        assert not warnings
        return
    [warning] = warnings  # the second spelling of one file: DEBUG
    assert warning.getMessage() == (
        f"FILE=a/config.json: larger than the {said}; {_NO_EVIDENCE}"
    )
    assert over_cap_of(warning) is not None
    assert codes([warning]) == ["over-cap"]


def test_absent_bytes_are_no_evidence_quietly(
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert not model_config_evidence(None, "config.json")
    assert not caplog.records


def _folder(tmp_path: Path, config: bytes) -> Path:
    folder = tmp_path / "m"
    put_unread(_F.FLAX, folder)
    put_unread(_F.OPENVINO, folder)
    (folder / "config.json").write_bytes(config)
    return folder


@pytest.mark.parametrize("route", ["disk", "listed", "project", "wheel"])
@pytest.mark.parametrize("config", [MODEL_CONFIG, _CONTAINERS], ids=["model", "over"])
def test_every_route_says_an_over_cap_config_is_no_evidence(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, config: bytes
) -> None:
    folder = _folder(tmp_path, config)
    flax = folder / unread_files(_F.FLAX).popitem()[0]
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        if route == "disk":
            grouped = config_on_disk(flax, "m/flax_model.msgpack")()
        elif route == "listed":
            grouped = config_read_by(
                lambda name: name == "config.json",
                lambda: config,
                "m/flax_model.msgpack",
            )()
        elif route == "project":
            grouped = len(scan(folder)) == 1
        else:
            members = {f"demo/{p.name}": p.read_bytes() for p in folder.iterdir()}
            members["demo/__init__.py"] = b""
            wheel = write_model_wheel(tmp_path / "dist", members)
            grouped = (
                len(
                    scan_wheel_for_ai_models(
                        wheel,
                        scan_usage=False,
                        usage_hint=lambda: False,
                        max_bytes=1 << 20,
                    )
                )
                == 1
            )
    over = config is _CONTAINERS
    assert grouped is not over
    said = [r for r in caplog.records if _NO_EVIDENCE in r.getMessage()]
    assert len(said) == (1 if over else 0)
    if over:
        assert said[0].getMessage().startswith("FILE=")
        assert codes(said) == ["over-cap"]
