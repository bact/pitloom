# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The plan of a scan (:func:`pitloom.extract._model_scan_plan.plan_scan`)
on its own: the quiet sniff of a candidate, the files a model directory
holds as its own, and a model directory attached to a primary only when its
format is met once in its folder.

See also: test_model_grouping_scan.py (the rule on real files).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract._model_directory_disk import local_directory_candidate
from pitloom.extract._model_scan_plan import plan_scan, quiet_format
from pitloom.extract.scan_candidates import ModelCandidate
from pitloom.extract.scanner_project import local_model_candidate
from tests._model_fixtures import make_hf_folder
from tests.extract.model_grouping._grouping_fixtures import put_read

pytestmark = pytest.mark.platform

_F = AiModelFormat


def _candidate(path: Path, distribution_path: str) -> ModelCandidate:
    """The local candidate of *path*, named *distribution_path* (and shown
    so) in the distribution."""
    return dataclasses.replace(
        local_model_candidate(path, shown=distribution_path),
        distribution_path=distribution_path,
    )


def test_a_header_that_cannot_be_read_confirms_no_format(tmp_path: Path) -> None:
    path = put_read(_F.SAFETENSORS, tmp_path, "m.safetensors")
    candidate = local_model_candidate(path)
    assert quiet_format(candidate) == _F.SAFETENSORS  # the input does confirm

    def denied() -> bytes:
        raise PermissionError(13, "Permission denied")

    unreadable = dataclasses.replace(candidate, sniff=denied)
    assert quiet_format(unreadable) is None


def test_a_file_in_a_model_directory_is_its_own_unless_it_is_read(
    tmp_path: Path,
) -> None:
    """Under a model directory a file with a model suffix (``.zip`` is the
    one whose content decides) is a file of the directory's model when its
    header shows a format of a model directory's files (TensorFlow Lite, read
    since choice U4, stays one: B2's sibling); another read format, or no
    format, keeps it listed."""
    bundle = tmp_path / "m.mlpackage"
    bundle.mkdir()
    directory = local_directory_candidate(bundle, "m.mlpackage", _F.COREML_PACKAGE)
    # a model suffix (.zip), a format whose file stays its directory's
    put_read(_F.TFLITE, bundle, "w-unread.zip")
    put_read(_F.SAFETENSORS, bundle, "w-read.safetensors")
    (bundle / "w-unknown.zip").write_bytes(b"not a model")
    files = [
        _candidate(bundle / name, f"m.mlpackage/{name}")
        for name in ("w-read.safetensors", "w-unknown.zip", "w-unread.zip")
    ]
    plan = plan_scan(files, directories=[directory], single_model=False)
    assert [c.distribution_path for c in plan.files] == [
        "m.mlpackage/w-read.safetensors",
        "m.mlpackage/w-unknown.zip",
    ]
    assert plan.format_of(files[2]) == _F.TFLITE  # sniffed, then left out
    assert [m.distribution_path for m in plan.models] == ["m.mlpackage"]


@pytest.mark.parametrize(
    ("bundles", "attached"),
    [(["a.mlpackage"], True), (["a.mlpackage", "b.mlpackage"], False)],
    ids=["met-once", "met-twice"],
)
def test_a_model_directory_of_a_format_met_twice_is_attached_to_none(
    tmp_path: Path, bundles: list[str], attached: bool
) -> None:
    make_hf_folder(tmp_path)  # config.json and model.safetensors
    primary = _candidate(tmp_path / "model.safetensors", "d/model.safetensors")
    directories = []
    for name in bundles:
        (tmp_path / name).mkdir()
        directories.append(
            local_directory_candidate(
                tmp_path / name,
                f"d/{name}",
                _F.COREML_PACKAGE,
                distribution_path=f"d/{name}",
            )
        )
    plan = plan_scan([primary], directories=directories, single_model=False)
    assert [m.distribution_path for m in plan.models] == [f"d/{n}" for n in bundles]
    assert [plan.is_attached(d) for d in directories] == [attached] * len(bundles)
    assert len(plan.directories) == (1 if attached else 0)
