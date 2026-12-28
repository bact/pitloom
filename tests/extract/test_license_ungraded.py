# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The cap on the licences whose pairs a conflict record grades: inclusive,
said once and recorded, with every licence still in the record.

See also: :mod:`tests.extract.test_license_root_record` (the grades).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core import claim as cm
from pitloom.extract import _license_root_record, _license_ungraded
from pitloom.extract._license_ungraded import say_ungraded, ungraded_statements
from pitloom.messages.files import Cap
from tests.extract._license_records import record_of, root_read
from tests.extract.license_statement_rows import stated

pytestmark = pytest.mark.platform  # projects and cards written and read

_IDS = ("MIT", "BSD-3-Clause", "Apache-2.0", "ISC")
_SOURCE = cm.SourceRef(label="setup.cfg", kind=cm.KIND_MANIFEST)
_SHIPPED = _license_ungraded.GRADES_CAP
_NOTE = "licence grades, entry limit 3"


@pytest.fixture(autouse=True)
def _three(monkeypatch: pytest.MonkeyPatch) -> None:
    cap = Cap(3, "entry", "licence-grades")
    monkeypatch.setattr(_license_ungraded, "GRADES_CAP", cap)
    monkeypatch.setattr(_license_root_record, "GRADES_CAP", cap)


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    said = [r.getMessage() for r in caplog.records]
    return [line for line in said if "licence-grades" in line]


def test_the_shipped_cap() -> None:
    assert _SHIPPED.note == "licence grades, entry limit 100"


@pytest.mark.parametrize(("count", "grades"), [(3, 3), (4, 0)], ids=["at", "over"])
def test_pairs_are_graded_up_to_the_cap(count: int, grades: int) -> None:
    pairs = 0
    plain = _license_root_record.conflict_grade

    def counted(*sides: Any) -> cm.ConflictGrade | None:
        nonlocal pairs
        pairs += 1
        return plain(*sides)

    with patch.object(_license_root_record, "conflict_grade", counted):
        record = record_of(*map(stated, _IDS[:count]))
    assert record is not None
    assert len(record.candidates) == count
    assert len(record.grades) == grades
    assert pairs == 3  # the first three say that they differ, whatever the count
    assert record.no_conclusion == cm.NO_CONCLUSION_DIFFERS


@pytest.mark.parametrize(
    ("licences", "said"),
    [
        (_IDS, True),
        (_IDS[:3], False),
        ((*_IDS[:3], "mit", "MIT"), False),
        ((*_IDS[:3], "NOASSERTION", ""), False),
    ],
    ids=["over", "at", "one-twice", "no-claim"],
)
def test_only_the_licences_that_stand_count(
    licences: tuple[str, ...], said: bool, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        found = say_ungraded(licences, _SOURCE, "a/setup.cfg")
        assert say_ungraded(licences, _SOURCE, "a/setup.cfg") == found
    if not said:
        assert (found, _lines(caplog)) == ((), [])
        return
    (outcome,) = found
    assert (outcome.source, outcome.outcome) == (_SOURCE, cm.OUTCOME_PARTIAL)
    assert (outcome.reason, outcome.note) == ("over-reader-field-limit", _NOTE)
    assert _lines(caplog) == [
        "FILE=a/setup.cfg: larger than the 3-entry licence-grades cap; "
        "no pair of its licences graded"
    ]


def test_the_outcome_is_of_the_source_that_states_the_most() -> None:
    """Values of one list, each at its own place, are of one source."""
    places = [
        cm.SourceRef(label="LICENSE", kind=cm.KIND_PACKAGE_FILE),
        *(
            cm.SourceRef(label="s", kind=cm.KIND_MANIFEST, location=str(n))
            for n in "12"
        ),
        cm.SourceRef(label="COPYING", kind=cm.KIND_PACKAGE_FILE),
    ]
    reads = [
        root_read(stated(one), place) for one, place in zip(_IDS, places, strict=True)
    ]
    (outcome,) = ungraded_statements(reads)
    assert outcome.source == cm.SourceRef(label="s", kind=cm.KIND_MANIFEST)
    assert not ungraded_statements(reads[:3])


def _conflict_record(sbom: str) -> dict[str, Any]:
    found: list[dict[str, Any]] = []
    for element in json.loads(sbom)["@graph"]:
        if '"candidate"' in element.get("statement", ""):
            found.append(json.loads(element["statement"]))
    assert len(found) == 1
    return found[0]


@pytest.mark.parametrize("over", [False, True], ids=["at", "over"])
def test_a_model_and_its_card(
    tmp_path: Path, over: bool, caplog: pytest.LogCaptureFixture
) -> None:
    save_file = pytest.importorskip("safetensors.numpy").save_file
    zeros = pytest.importorskip("numpy").zeros
    save_file({"a": zeros(1)}, tmp_path / "m.safetensors", metadata={"license": "MIT"})
    names = "".join(f"- {one.lower()}\n" for one in _IDS[1 : 4 if over else 3])
    (tmp_path / "README.md").write_text(f"---\nlicense:\n{names}---\n", "utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        sbom = generate_model_sbom(tmp_path / "m.safetensors", enrich=True)
    record = _conflict_record(sbom)
    assert len(record["candidate"]) == (4 if over else 3)
    assert ("grade" in record, len(_lines(caplog))) == (not over, int(over))
    assert sbom.count(_NOTE) == (2 if over else 0)  # its comment, its statement


@pytest.mark.parametrize("over", [False, True], ids=["at", "over"])
def test_a_package_whose_classifiers_differ_from_its_file(
    tmp_path: Path, over: bool, caplog: pytest.LogCaptureFixture
) -> None:
    names = ("ISC", "Zlib", "0BSD", "X11")[: 3 if over else 2]
    listed = [f"License :: OSI Approved :: {name}" for name in names]
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\n'
        f"classifiers = {json.dumps(listed)}\n",
        "utf-8",
    )
    (tmp_path / "LICENSE").write_text("SPDX-License-Identifier: MIT\n" * 5, "utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        sbom = generate_project_sbom(tmp_path)
    record = _conflict_record(sbom)
    assert ("grade" in record, len(_lines(caplog))) == (not over, int(over))
    assert record["no_conclusion"] == cm.NO_CONCLUSION_DIFFERS
    assert sbom.count(_NOTE) == (2 if over else 0)
