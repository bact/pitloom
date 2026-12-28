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

from pitloom.__main__ import main
from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core import claim as cm
from pitloom.extract import _license_root_record, _license_ungraded
from pitloom.extract._license_ungraded import ungraded_card, ungraded_package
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
    assert pairs == (grades or 1)  # past the cap, up to the first that differs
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
        found = ungraded_card(licences, _SOURCE, "a/setup.cfg")
        assert ungraded_card(licences, _SOURCE, "a/setup.cfg") == found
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
    record = record_of(*map(stated, _IDS))
    (outcome,) = ungraded_package(record, reads, ("demo", None))
    assert outcome.source == cm.SourceRef(label="s", kind=cm.KIND_MANIFEST)
    assert not ungraded_package(record, reads[:3], ("demo", None))
    assert not ungraded_package(None, reads, ("demo", None))


def test_each_package_has_its_line(caplog: pytest.LogCaptureFixture) -> None:
    """Every wheel has a METADATA: the package tells one from another."""
    record = record_of(*map(stated, _IDS))
    source = cm.SourceRef(label="METADATA", kind=cm.KIND_MANIFEST)
    reads = [root_read(stated(one), source) for one in _IDS]
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        for package in (("a", "1"), ("a", "2"), ("b", "1"), ("a", "1")):
            assert ungraded_package(record, reads, package)
    said = [line.split(":")[0] for line in _lines(caplog)]
    assert said == ["PACKAGE=a FILE=METADATA"] * 2 + ["PACKAGE=b FILE=METADATA"]


@pytest.mark.parametrize("names", [("Foo", "Bar", "MIT"), ("MIT", "Foo", "Bar")])
def test_licences_past_the_cap_still_differ(
    tmp_path: Path, names: tuple[str, ...]
) -> None:
    """Whether two differ is not told from the first few: here only the last
    can be compared with the file's."""
    listed = [f"License :: OSI Approved :: LicenseRef-{n}" for n in names if n != "MIT"]
    listed.insert(names.index("MIT"), "License :: OSI Approved :: MIT License")
    listed.append("License :: OSI Approved :: MIT OR Foo")
    sbom = _project(tmp_path, listed, "Apache-2.0")
    record = _conflict_record(sbom)
    assert "grade" not in record
    assert record["no_conclusion"] == cm.NO_CONCLUSION_DIFFERS


def test_classifiers_alone_have_no_record_and_no_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    listed = [f"License :: OSI Approved :: {one}" for one in (*_IDS, "Zlib")]
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        sbom = _project(tmp_path, listed, None)
    assert '\\"candidate\\"' not in sbom
    assert (_lines(caplog), sbom.count(_NOTE)) == ([], 0)


def _project(folder: Path, classifiers: list[str], licence: str | None) -> str:
    """The SBOM of a project of *classifiers*, its file one of *licence*."""
    (folder / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\n'
        f"classifiers = {json.dumps(classifiers)}\n",
        "utf-8",
    )
    if licence is not None:
        text = f"SPDX-License-Identifier: {licence}\n" * 5
        (folder / "LICENSE").write_text(text, "utf-8")
    return generate_project_sbom(folder)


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
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        sbom = _project(tmp_path, listed, "MIT")
    record = _conflict_record(sbom)
    assert ("grade" in record, len(_lines(caplog))) == (not over, int(over))
    assert record["no_conclusion"] == cm.NO_CONCLUSION_DIFFERS
    assert sbom.count(_NOTE) == (2 if over else 0)


def test_a_fragment_records_it_and_its_merge_keeps_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def loom(*given: object) -> None:
        monkeypatch.setattr("sys.argv", ["loom", *map(str, given)])
        assert main() == 0

    save_file = pytest.importorskip("safetensors.numpy").save_file
    zeros = pytest.importorskip("numpy").zeros
    model, parts = tmp_path / "m.safetensors", tmp_path / "parts"
    parts.mkdir()
    base, piece = parts / "b.json", parts / "f.json"
    save_file({"a": zeros(1)}, model, metadata={"license": "MIT"})
    names = "".join(f"- {one.lower()}\n" for one in _IDS[1:])
    (tmp_path / "README.md").write_text(f"---\nlicense:\n{names}---\n", "utf-8")
    loom("model", model, "-o", base)
    loom("enrich", model, "-o", piece)
    assert _NOTE not in base.read_text("utf-8")
    assert piece.read_text("utf-8").count(_NOTE) == 1
    out = tmp_path / "merged.json"
    loom("merge", parts, "-o", out)
    merged = out.read_text("utf-8")
    assert "grade" not in _conflict_record(merged)
    assert _NOTE in merged


_OWN = tuple(f"LicenseRef-{n}" for n in range(4))


@pytest.mark.parametrize(
    ("licences", "compared", "differ"),
    [
        (_OWN, 0, False),
        ((*_OWN, "NONE"), 1, True),
        ((*_OWN, "LicenseRef-a-only", "LicenseRef-a-or-later"), 1, True),
        ((*_OWN, "MIT"), 4, False),
        ((*_OWN, "MIT", "ISC"), 1, True),
    ],
    ids=["own", "own-none", "own-twins", "own-one", "own-two"],
)
def test_past_the_cap_the_reason_is_as_with_grades(
    monkeypatch: pytest.MonkeyPatch,
    licences: tuple[str, ...],
    compared: int,
    differ: bool,
) -> None:
    """Two licences of an author's own are not compared: they have no grade."""
    given = [stated(one) for one in licences]
    plain = _license_root_record.conflict_grade
    with patch.object(_license_root_record, "conflict_grade", side_effect=plain) as one:
        record = record_of(*given)
    assert one.call_count == compared
    monkeypatch.setattr(_license_ungraded, "GRADES_CAP", _SHIPPED)
    graded = record_of(*given)
    assert record is not None and graded is not None
    assert record.no_conclusion == graded.no_conclusion
    assert (record.no_conclusion == cm.NO_CONCLUSION_DIFFERS) is differ


def test_a_file_of_several_texts_hides_no_difference(tmp_path: Path) -> None:
    listed = [f"License :: OSI Approved :: {one}" for one in (*_IDS, "Zlib")]
    root = Path(__file__).parents[2]
    texts = (root / "LICENSE", next(root.glob("tests/**/RapidFuzz-3.14.5-LICENSE")))
    both = "\n\n".join(one.read_text("utf-8") for one in texts)
    (tmp_path / "COPYING").write_text(both, "utf-8")
    sbom = _project(tmp_path, listed, "GPL-3.0-only")
    record = _conflict_record(sbom)
    assert "grade" not in record
    assert record["no_conclusion"] == cm.NO_CONCLUSION_DIFFERS
