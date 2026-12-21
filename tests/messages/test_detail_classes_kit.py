# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``DETAIL_EXC`` cases of a Model Provenance Kit run
(``--provenance-scan``): output that is no report, a constant that is no
JSON number, and a kit the system will not kill. Each is the detail of the
runner's own coded ``WARNING:``.

See also: tests/messages/test_detail_classes.py (the harness and the
meta-tests).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core import bounded_run, process_kill
from tests._fake_kit import install_fake_launch, write_fake_kit
from tests._provenance_kit import make_hf_folder
from tests.messages.test_detail_classes import (
    Case,
    Env,
    Outcome,
    case_id,
    cli,
    make_env,
    prove,
)

pytestmark = pytest.mark.platform  # a program run, paths


def _scan(env: Env, scenario: str, *extra: object) -> Outcome:
    pytest.importorskip("safetensors")
    install_fake_launch(env.monkeypatch)
    kit = write_fake_kit(env.tmp / "kit", scenario)
    folder = make_hf_folder(env.tmp / "ft")
    return cli(
        env,
        "model",
        folder,
        "--offline",
        "--provenance-scan",
        "--provenance-kit-command",
        kit,
        "-o",
        env.tmp / "out.json",
        *extra,
    )


def _not_a_scan_report(env: Env) -> Outcome:
    """A scan answered with a JSON object that is no report."""
    return _scan(env, "shapeless")


def _not_a_number(env: Env) -> Outcome:
    """A scan answered with ``NaN`` where a score goes."""
    return _scan(env, "nan")


def _kill_refused(env: Env) -> Outcome:
    """A kit over its time whose kill the system refuses; ended here."""
    real_kill = process_kill.kill_tree
    left: list[object] = []
    env.monkeypatch.setattr(bounded_run, "kill_tree", left.append)
    env.monkeypatch.setattr(bounded_run, "REFUSED_KILL_WAIT_SECONDS", 0.2)
    try:
        return _scan(env, "hang", "--provenance-scan-timeout", 1)
    finally:
        for proc in left:
            real_kill(proc)  # type: ignore[arg-type]
            proc.wait(30)  # type: ignore[attr-defined]


CASES = [
    Case(
        "ReportShapeError",
        ("pitloom.enrich.provenance_kit._shape", "ReportShapeError"),
        ("src/pitloom/enrich/provenance_kit/_shape.py", "Table.refuse"),
        "detail",
        _not_a_scan_report,
        code="provenance-report-malformed",
    ),
    Case(
        "NotJsonNumber",
        ("pitloom.enrich.provenance_kit._shape", "NotJsonNumber"),
        ("src/pitloom/enrich/provenance_kit/_shape.py", "_no_constant"),
        "detail",
        _not_a_number,
        code="provenance-report-malformed",
        relayed=True,
    ),
    Case(
        "NotStopped",
        ("pitloom.core.bounded_run", "NotStopped"),
        ("src/pitloom/core/bounded_run.py", "_settle_killed"),
        "detail",
        _kill_refused,
        code="provenance-scan-unusable",
    ),
]


@pytest.mark.parametrize("case", CASES, ids=[case_id(c) for c in CASES])
def test_a_detail_class_is_said_by_its_kind(
    case: Case,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    prove(case, make_env(tmp_path, monkeypatch, capsys, caplog))
