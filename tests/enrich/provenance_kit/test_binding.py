# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which model a Model Provenance Kit report binds to: the Hub id compared
the Hub's way, the folder by path (``..`` collapsed lexically, a link
resolved only as a fallback), either side of a ``compare``.

See also: :mod:`tests.enrich.provenance_kit.test_report`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import os
from pathlib import Path

import pytest

from pitloom.core.provenance_finding import KitReport
from pitloom.enrich.provenance_kit import read_report
from pitloom.enrich.provenance_kit._binding import bind_report
from tests._provenance_kit import bound_copy, capture
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform


def _scan(subject: str, tmp: Path) -> KitReport:
    path = bound_copy("scan-confirmed.json", tmp / "r.json", subject)
    return read_report(path.read_bytes(), "r.json")


@pytest.mark.parametrize(
    ("hub_id", "bound"),
    [
        ("OpenAI-Community/GPT2", True),
        ("openai-community/gpt2", True),
        ("acme/gpt2", False),
    ],
)
def test_a_hub_id_binds_the_hubs_way(hub_id: str, bound: bool) -> None:
    report = read_report(capture("scan-confirmed.json"), "r.json")
    finding = bind_report(report, hub_id, None)
    assert (finding is not None) is bound
    if finding is not None:
        assert finding.subject == "openai-community/gpt2"
        assert "Value: sha256:" + report.sha256 in finding.provenance


def test_a_folder_binds_by_path_with_dot_dot(tmp_path: Path) -> None:
    folder = tmp_path / "hf"
    folder.mkdir()
    (tmp_path / "x").mkdir()
    report = _scan(str(tmp_path / "x" / ".." / "hf"), tmp_path)
    assert bind_report(report, None, folder) is not None
    assert bind_report(report, None, tmp_path / "x") is None


def test_a_relative_folder_resolves_against_the_current_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "hf"
    folder.mkdir()
    monkeypatch.chdir(tmp_path)
    report = _scan("hf", tmp_path)
    assert bind_report(report, None, folder) is not None
    assert bind_report(report, None, None) is None


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
def test_a_link_binds_by_its_target(tmp_path: Path) -> None:
    folder = tmp_path / "hf"
    folder.mkdir()
    link = tmp_path / "link"
    link.symlink_to(folder, target_is_directory=True)
    report = _scan(str(link), tmp_path)
    assert os.path.normpath(link) != os.path.normpath(folder)  # not lexically equal
    assert bind_report(report, None, folder) is not None


@pytest.mark.parametrize(
    ("side", "other"),
    [
        ("model_b", "distilbert/distilgpt2"),
        ("model_a", "bkwalsh/distilgpt2-finetuned-wikitext2"),
    ],
)
def test_a_compare_binds_by_either_side(tmp_path: Path, side: str, other: str) -> None:
    folder = tmp_path / "hf"
    folder.mkdir()
    path = bound_copy(
        "compare-finetune-confirmed.json", tmp_path / "c.json", str(folder), side=side
    )
    report = read_report(path.read_bytes(), "c.json")
    finding = bind_report(report, None, folder)
    assert finding is not None
    assert [c.other.model_id for c in finding.candidates] == [other]


def test_a_subject_naming_neither_binds_nothing(tmp_path: Path) -> None:
    report = _scan(str(tmp_path / "elsewhere"), tmp_path)
    assert bind_report(report, "acme/m", tmp_path) is None


@pytest.mark.parametrize("blank", ["", "  ", "\t\n"], ids=["empty", "spaces", "ws"])
def test_a_blank_subject_names_no_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, blank: str
) -> None:
    """An empty path is the current directory: it must not bind to the model
    held there; a compare's other side may still bind."""
    monkeypatch.chdir(tmp_path)
    scan = read_report(capture("scan-confirmed.json"), "r.json")
    scan = dataclasses.replace(scan, subjects=(blank,))
    assert bind_report(scan, "openai-community/gpt2", tmp_path) is None
    both = read_report(capture("compare-finetune-confirmed.json"), "c.json")
    both = dataclasses.replace(both, subjects=(blank, str(tmp_path)))
    finding = bind_report(both, None, tmp_path)
    assert finding is not None and finding.subject == str(tmp_path)
    assert [c.other.model_id for c in finding.candidates] == [blank]
