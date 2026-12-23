# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An ignored option warns exactly once, end to end: a few commands run with
no spies, to count an option crossing several layers (CLI,
:func:`pitloom.assemble.generate`, the delegate) or a multi-wheel batch.

See also: :mod:`tests.cli.test_cli_option_reach` (every option x target
cell, with spies) and :mod:`tests.cli._option_reach_targets` (the paths and
placeholders used here).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import _model_generator
from pitloom.core.ai_metadata import AiModelMetadata
from tests.assemble.conftest import _make_dummy_wheel
from tests.cli._option_reach_targets import HF_URL
from tests.cli._option_reach_targets import fill as _fill
from tests.cli._option_reach_targets import target_paths as _paths
from tests.warning_helpers import (
    count_naming,
    logged_warnings,
    names_option,
    option_warning_spellings,
    stderr_warnings,
)


# pylint: disable-next=too-few-public-methods
class _FakeExporter:
    def to_json(
        self, *, pretty: bool, describe_relationship: bool, credentials: object
    ) -> str:
        del pretty, describe_relationship, credentials
        return "{}"


#: (argv with ``{name}`` fields, the option given, the option to count).
_ONCE_CASES = [
    pytest.param(
        ("generate", "{wheel}", "-o", "{out}", "--offline", "--content-type"),
        "--content-type",
        id="generate-wheel:cli+generate()",
    ),
    pytest.param(
        ("generate", "{wheel}", "-o", "{out}", "--offline", "--no-content-type"),
        "--no-content-type",
        id="generate-wheel:negative-form-counts-as-given",
    ),
    pytest.param(
        ("generate", "{model}", "-o", "{out}", "--offline"),
        "--offline",
        id="generate-model:delegate-settles",
    ),
    pytest.param(
        ("embed-wheel", "{wheel}", "{wheel2}", "--offline", "--pretty"),
        "--pretty",
        id="embed-wheel-batch:once-per-batch",
    ),
    pytest.param(
        ("embed-wheel", "{wheel}", "{wheel2}", "--offline", "--no-content-type"),
        "--no-content-type",
        id="embed-wheel-batch:no-project-dir",
    ),
    pytest.param(
        ("model", HF_URL, "--no-offline", "--id-registry", "<registry>"),
        "--id-registry",
        id="model-hf:dropped-inside-generate_model_sbom",
    ),
    pytest.param(
        ("enrich", "{model}", "--describe-relationship"),
        "--describe-relationship",
        id="enrich:cli",
    ),
]


@pytest.mark.parametrize(("argv", "option"), _ONCE_CASES)
def test_ignored_option_warns_exactly_once_end_to_end(
    argv: tuple[str, ...],
    option: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """No spies: every layer runs for real, and the one ignored option is
    named once on the log and once on stderr, whichever layer drops it."""
    monkeypatch.chdir(tmp_path)
    paths = _paths(tmp_path)
    paths["wheel2"] = str(_make_dummy_wheel(tmp_path / "dist2", "other", "2.0.0"))
    # The Hugging Face fetch is the only network step; stand in for it.
    monkeypatch.setattr(
        _model_generator, "read_huggingface", lambda _s, **_k: AiModelMetadata()
    )
    monkeypatch.setattr(
        _model_generator, "build_model", lambda *_a, **_k: _FakeExporter()
    )
    filled = [_fill(a, paths) for a in argv]
    monkeypatch.setattr(sys, "argv", ["loom", *filled])

    assert __main__.main() == 0
    logged = logged_warnings(caplog)
    printed = stderr_warnings(capsys.readouterr().err)
    assert count_naming(logged, option) == 1, logged
    assert count_naming(printed, option) == 1, printed
    assert all(names_option(s, option) for s in option_warning_spellings(logged))
