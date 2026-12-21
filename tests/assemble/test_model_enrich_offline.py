# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``enrich_model(offline=...)``: the argument over *pitloom_config*'s
``offline``, as the generators resolve it, reaching the kit's runner; a
value that is no ``bool`` refused.

See also: :mod:`pitloom.assemble._model_enrich`,
:mod:`tests.enrich.provenance_kit.test_kit_required` (the kit's surfaces).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import enrich_model
from pitloom.core.config import PitloomConfig
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import KitRunner
from pitloom.messages import CodedTypeError, code_of

_SAFETENSORS = (
    Path(__file__).parent.parent
    / "fixtures"
    / "aimodels"
    / "safetensors"
    / "whisper-tiny-random.safetensors"
)


class _Made(Exception):
    """Stops the call once the runner is made."""


@pytest.fixture(name="made")
def _made(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    """The ``offline`` of each :meth:`KitRunner.create`, which then stops
    the call (before the model is read)."""
    seen: list[bool] = []

    def create(_cls: type[KitRunner], _options: Any, *, offline: bool) -> KitRunner:
        seen.append(offline)
        raise _Made

    monkeypatch.setattr(KitRunner, "create", classmethod(create))
    return seen


@pytest.mark.parametrize(
    ("configured", "given", "expected"),
    [
        (False, True, True),
        (True, False, False),
        (True, None, True),
        (False, None, False),
    ],
    ids=["arg-on-over-config", "arg-off-over-config", "config-on", "config-off"],
)
def test_offline_reaches_the_kit_runner_over_the_config(
    tmp_path: Path,
    made: list[bool],
    configured: bool,
    given: bool | None,
    expected: bool,
) -> None:
    config = PitloomConfig(offline=configured)
    with pytest.raises(_Made):
        enrich_model(
            tmp_path / "m.safetensors",
            offline=given,
            pitloom_config=config,
            provenance_scan=ProvenanceScanOptions(),
        )
    assert made == [expected]


def test_a_value_that_is_no_bool_is_refused(made: list[bool]) -> None:
    with pytest.raises(CodedTypeError) as caught:
        enrich_model("m.safetensors", offline="yes")  # type: ignore[arg-type]
    assert code_of(caught.value) == "option-invalid"
    assert not made


@pytest.mark.parametrize("given", [True, False], ids=["on", "off"])
def test_offline_without_a_scan_has_no_effect_and_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], given: bool
) -> None:
    """Without a provenance scan nothing here uses the network: an
    explicit ``offline`` is said once, as for a local model file."""
    model = tmp_path / "m.safetensors"
    model.write_bytes(_SAFETENSORS.read_bytes())
    enrich_model(model, offline=given, output_path=tmp_path / "f.json")
    err = capsys.readouterr().err
    assert err.count("has no effect for a local model file without a provenance") == 1
