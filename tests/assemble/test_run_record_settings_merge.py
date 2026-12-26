# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merge of runs of different settings keeps each record, and its own holds
the limits and ``model_reader`` only; what a run writes (the largest size, an
id with a non-ASCII letter) is well formed for it; "reaches none" is said of a
fragment, not of one of its records.

See also: tests/assemble/test_run_record_merge.py (the scopes) and
tests/assemble/test_run_record_forged.py (a record that is not adopted).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from pitloom.assemble import (
    _generators_env,
    generate_env_sbom,
    generate_merged_sbom,
    generate_model_sbom,
    generate_wheel_sbom,
)
from pitloom.core.config import PitloomConfig
from pitloom.core.output_settings import OUTPUT_SETTING_NAMES
from pitloom.core.project import ProjectMetadata
from pitloom.core.run_settings import RUN_SETTING_NAMES
from pitloom.extract.env import Environment
from pitloom.messages.config import SIZE_MAXIMUM
from tests.assemble._run_record import run_records
from tests.assemble.conftest import _make_dummy_wheel

pytestmark = pytest.mark.platform  # wheels and fragments on disk


def _fragments(folder: Path, *sboms: str) -> Path:
    folder.mkdir()
    for number, sbom in enumerate(sboms):
        (folder / f"{number}.json").write_text(sbom, encoding="utf-8")
    return folder


def _runs(folder: Path) -> tuple[str, str]:
    """A wheel's SBOM at each level of detail."""
    wheel = _make_dummy_wheel(folder / "dist", "demo", "1.0.0")
    full = PitloomConfig(provenance_detail="full")
    return generate_wheel_sbom(wheel), generate_wheel_sbom(wheel, pitloom_config=full)


def test_a_merge_keeps_both_values_and_states_none_of_its_own(tmp_path: Path) -> None:
    merged = generate_merged_sbom(_fragments(tmp_path / "f", *_runs(tmp_path)))
    settings = [record["setting"] for record in run_records(merged)]
    details = [s["provenance_detail"] for s in settings if "provenance_detail" in s]
    assert sorted(details) == ["full", "minimal"]
    (own,) = [s for s in settings if "provenance_detail" not in s]
    assert not set(own) & set(OUTPUT_SETTING_NAMES)
    assert set(own) <= set(RUN_SETTING_NAMES)


def test_a_merged_sbom_merges_again_without_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The first merge's own record reaches nothing, by design; its
    fragments' records reach every hashed file."""
    merged = generate_merged_sbom(_fragments(tmp_path / "f", *_runs(tmp_path)))
    assert {} in [record["scope"] for record in run_records(merged)]
    caplog.clear()
    again = generate_merged_sbom(_fragments(tmp_path / "g", merged))
    assert "run record" not in caplog.text
    assert len(run_records(again)) == len(run_records(merged))


def test_a_fragment_none_of_whose_records_reaches_its_files_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Two records, each of an empty scope: each is named."""
    merged = json.loads(
        generate_merged_sbom(_fragments(tmp_path / "f", _runs(tmp_path)[0]))
    )
    records = 0
    for element in merged["@graph"]:
        if '"kind":"run"' in element.get("statement", ""):
            statement = json.loads(element["statement"])
            statement["scope"] = {}
            element["statement"] = json.dumps(statement, sort_keys=True)
            records += 1
    caplog.clear()
    generate_merged_sbom(_fragments(tmp_path / "g", json.dumps(merged)))
    assert records == 2
    assert caplog.text.count("run record reaches none of its fragment's") == records


@pytest.mark.parametrize("last", [False, True], ids=["first", "last"])
def test_a_record_reaching_nothing_beside_one_that_does_is_quiet(
    last: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """In either order of their ids."""
    merged = generate_merged_sbom(_fragments(tmp_path / "f", *_runs(tmp_path)))
    other = "z" if last else "-"
    renamed = merged.replace('#Annotation-run-1"', f'#Annotation-run-{other}"')
    assert renamed != merged
    caplog.clear()
    generate_merged_sbom(_fragments(tmp_path / "g", renamed))
    assert "run record" not in caplog.text


def test_a_fragment_with_no_hashed_element_is_quiet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """An installed environment lists no file: nothing for a hash default to
    miss (its scope reaches packages, which hold no hash)."""
    found = Environment(ProjectMetadata(name="env"), [], sys.executable)
    monkeypatch.setattr(_generators_env, "read_environment", lambda: found)
    sbom = generate_env_sbom()
    assert set(run_records(sbom)[0]["scope"]) == {"namespace"}
    generate_merged_sbom(_fragments(tmp_path / "f", sbom))
    assert "run record" not in caplog.text


def test_the_largest_size_is_adopted(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    wheel = _make_dummy_wheel(tmp_path / "dist", "demo", "1.0.0")
    config = PitloomConfig(
        max_dataset_hash_bytes=SIZE_MAXIMUM, max_download_bytes=SIZE_MAXIMUM
    )
    sbom = generate_wheel_sbom(wheel, pitloom_config=config)
    merged = generate_merged_sbom(_fragments(tmp_path / "f", sbom))
    assert "run record" not in caplog.text
    assert run_records(sbom)[0]["setting"] in [
        record["setting"] for record in run_records(merged)
    ]


def test_a_document_id_with_a_non_ascii_letter_is_adopted(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A model file with no name of its own gives its file's to the id."""
    model = tmp_path / "s\u03b2.safetensors"
    header = b'{"t":{"dtype":"F32","shape":[1],"data_offsets":[0,4]}}'
    model.write_bytes(len(header).to_bytes(8, "little") + header + b"\0" * 4)
    sbom = generate_model_sbom(model)
    (record,) = run_records(sbom)
    assert "s\u03b2" in record["scope"]["namespace"]
    merged = generate_merged_sbom(_fragments(tmp_path / "f", sbom))
    assert "run record" not in caplog.text
    assert record["setting"] in [r["setting"] for r in run_records(merged)]
