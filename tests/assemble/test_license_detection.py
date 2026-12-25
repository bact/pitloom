# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for licence text detection utilities: SPDX id/expression
recognition, license-file discovery, CITATION.cff/codemeta.json readers,
candidate collection, and mocked (DB-absent) detection.

See also: test_license_normalization.py -- the sibling covering real-database
integration; test_license_detection_ties.py (when a match is decisive).
"""

import functools
import logging
import tempfile
from importlib.metadata import version
from pathlib import Path
from unittest.mock import MagicMock, create_autospec, patch

import pytest
from licenseid import LicenseDetector

from pitloom.core.project import ProjectMetadata
from pitloom.extract._license import (
    apply_in_package_license,
    detect_license_for_project,
)
from pitloom.extract._license_detect import (
    LicenseCandidate,
    _license_from_citation_cff,
    _license_from_codemeta_json,
    _looks_like_spdx_license_expression,
    _looks_like_spdx_license_id,
    collect_license_candidates,
    find_license_files,
)
from pitloom.extract._license_entries import file_origin, stated_licence_entry
from pitloom.extract._license_text_match import detect_license_from_text

_MIT_TEXT = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "license-texts"
    / "attrs-26.1.0-LICENSE"
)

# ---------------------------------------------------------------------------
# _looks_like_spdx_license_id
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    ["MIT", "Apache-2.0", "GPL-3.0-or-later", "LicenseRef-custom", "GPL-2.0+"],
)
def test_looks_like_spdx_license_id_valid(value: str) -> None:
    """Bare SPDX License IDs are recognised as IDs."""
    assert _looks_like_spdx_license_id(value) is True


@pytest.mark.parametrize(
    "value",
    [
        "MIT License",  # contains space
        "MIT\nLicense",  # contains newline
        "",  # empty
        "MIT OR Apache-2.0",  # compound expression
        "a" * 101,  # too long
    ],
)
def test_looks_like_spdx_license_id_invalid(value: str) -> None:
    """Non-ID strings (text, expressions, empty) are not recognised as
    SPDX License IDs."""
    assert _looks_like_spdx_license_id(value) is False


# ---------------------------------------------------------------------------
# _looks_like_spdx_license_expression
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    ["MIT OR Apache-2.0", "GPL-2.0 AND MIT", "GPL-2.0 WITH Classpath-exception-2.0"],
)
def test_looks_like_spdx_license_expression_valid(value: str) -> None:
    """Compound SPDX expressions with OR/AND/WITH are recognised."""
    assert _looks_like_spdx_license_expression(value) is True


def test_looks_like_spdx_license_expression_simple_id() -> None:
    """A simple SPDX License ID is not a compound expression."""
    assert _looks_like_spdx_license_expression("MIT") is False


# ---------------------------------------------------------------------------
# find_license_files
# ---------------------------------------------------------------------------


def test_find_license_files_uppercase() -> None:
    """An uppercase LICENSE file is found and returned with its actual name."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "LICENSE").write_text("MIT License")
        assert find_license_files(p) == [p / "LICENSE"]


def test_find_license_files_with_suffix() -> None:
    """LICENSE.txt is found."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "LICENSE.txt").write_text("MIT License")
        assert p / "LICENSE.txt" in find_license_files(p)


def test_find_license_files_lowercase() -> None:
    """A lowercase license.txt is found and returned with its actual on-disk name."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "license.txt").write_text("MIT License")
        files = find_license_files(p)
        assert len(files) == 1
        assert files[0].name.lower() == "license.txt"


def test_find_license_files_priority_no_extension_first() -> None:
    """No-extension LICENSE takes priority over LICENSE.txt."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "LICENSE").write_text("MIT License")
        (p / "LICENSE.txt").write_text("MIT License")
        files = find_license_files(p)
        assert files[0].name.lower() == "license"


def test_find_license_files_copying() -> None:
    """COPYING is recognised as a licence file."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "COPYING").write_text("GPL license text")
        assert p / "COPYING" in find_license_files(p)


def test_find_license_files_rst() -> None:
    """LICENSE.rst is recognised as a licence file."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "LICENSE.rst").write_text("MIT License")
        assert p / "LICENSE.rst" in find_license_files(p)


def test_find_license_files_empty_dir() -> None:
    """An empty directory yields no licence files."""
    with tempfile.TemporaryDirectory() as d:
        assert not find_license_files(Path(d))


# ---------------------------------------------------------------------------
# _license_from_citation_cff / _license_from_codemeta_json (absent files:
# test_collect_candidates_empty_dir)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (b"cff-version: 1.2.0\nlicense: Apache-2.0\n", "Apache-2.0"),  # scalar
        (b'cff-version: 1.2.0\nlicense: "MIT"\n', "MIT"),  # quoted scalar
        (b"license: MIT/Apache-2.0\n", "MIT OR Apache-2.0"),
        (b"license: [MIT / ISC, Zlib]\n", "MIT OR ISC OR Zlib"),
        (b"license: N/A\n", None),  # ids by their shape alone
        (b"license: docs/LICENSE\n", None),
        (b"license: https://spdx.org/licenses/MIT\n", None),
        (b"license: spdx.org/licenses/MIT\n", None),
        (
            b"cff-version: 1.2.0\nlicense:\n  - MIT\n  - Apache-2.0\n",
            "MIT OR Apache-2.0",
        ),
    ],
)
def test_citation_cff(raw: bytes, expected: str | None) -> None:
    """The ``license`` scalar, or a list as the choice it is, is extracted."""
    assert _license_from_citation_cff(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (b'{"license": "MIT"}', "MIT"),  # bare SPDX License ID
        (b'{"license": "https://spdx.org/licenses/Apache-2.0.html"}', "Apache-2.0"),
        (b'{"license": "spdx.org/licenses/MIT/"}', "MIT"),
        (b'{"license": "LICENSES/MIT.txt"}', "MIT"),
        # The last part names none; the address is known.
        (
            b'{"license": "http://www.apache.org/licenses/LICENSE-2.0"}',
            "http://www.apache.org/licenses/LICENSE-2.0",
        ),
        # Neither is known: the last part, as written.
        (b'{"license": "https://example.org/licenses/Foo-1.0"}', "Foo-1.0"),
        (b'{"license": "MIT/Foo"}', "MIT/Foo"),  # nothing dropped
        (b'{"license": "Apache-2.0/MIT"}', "Apache-2.0/MIT"),  # a choice
        (b'{"license": "MIT / some text"}', None),
        (b'{"license": "proprietary license text here"}', None),  # not an id
    ],
)
def test_codemeta_json(raw: bytes, expected: str | None) -> None:
    """A bare id is kept, an SPDX URL reduced to its id, other text dropped."""
    assert _license_from_codemeta_json(raw, "codemeta.json") == expected


# ---------------------------------------------------------------------------
# collect_license_candidates
# ---------------------------------------------------------------------------


def test_collect_candidates_priority_order() -> None:
    """CITATION.cff comes before codemeta.json which comes before licence files."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "CITATION.cff").write_text("license: MIT\n")
        (p / "codemeta.json").write_text('{"license": "Apache-2.0"}')
        (p / "LICENSE").write_text("MIT License text...")
        candidates = collect_license_candidates(p)
        sources = [stated_licence_entry(c.origin) for c in candidates]
        assert sources[0] == "Source: CITATION.cff | Field: license"
        assert sources[1] == "Source: codemeta.json | Field: license"
        assert any("LICENSE" in src for src in sources)


def test_collect_candidates_empty_dir() -> None:
    """An empty directory yields no candidates."""
    with tempfile.TemporaryDirectory() as d:
        assert not collect_license_candidates(Path(d))


# ---------------------------------------------------------------------------
# a detector that cannot be built
# ---------------------------------------------------------------------------


def test_an_unusable_database_warns_once_and_degrades(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A detector that cannot be built (a missing, corrupt or unreadable
    database) is one WARNING naming the cause, not a silent debug line;
    every lookup then degrades: no detected licence. The build is retried,
    so a database fixed later in the process is used."""
    fixed = MagicMock()
    fixed.detect.return_value = [{"expression": "MIT", "score": 1.0}]
    broken = RuntimeError("database: unreadable:\nx.db")
    with patch(
        "pitloom.extract._license_text_match.LicenseDetector",
        side_effect=[broken, broken, broken, fixed],
    ) as detector_class:
        with caplog.at_level(
            logging.WARNING, logger="pitloom.extract._license_text_match"
        ):
            results = [detect_license_from_text("MIT License " * 20) for _ in range(4)]

    assert results == [None, None, None, "MIT"]
    assert detector_class.call_count == 4
    (message,) = [r.getMessage() for r in caplog.records]
    assert "licenseid database cannot be used" in message
    assert "database: unreadable: x.db" in message


# ---------------------------------------------------------------------------
# detect_license_from_text -- DB absent / library missing
# ---------------------------------------------------------------------------


def test_detect_license_from_text_db_not_populated(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Returns None gracefully when the LicenseID database is missing (a
    text long enough to need it: a shorter one never looks it up)."""
    text = "MIT License\n\n" + "Permission is hereby granted, free of charge. " * 3
    with patch(
        "pitloom.extract._license_text_match.LicenseDetector",
        functools.partial(LicenseDetector, db_path=str(tmp_path / "x.db")),
    ):
        result = detect_license_from_text(text)
        assert result is None
    assert "licenseid database not found: " in caplog.text


# ---------------------------------------------------------------------------
# detect_license_for_project -- mocked detection
# ---------------------------------------------------------------------------


def test_detect_project_spdx_license_id_passthrough() -> None:
    """A bare SPDX License ID hint is returned unchanged without calling detection."""
    with tempfile.TemporaryDirectory() as d:
        result_id, prov = detect_license_for_project(Path(d), "Apache-2.0")
        assert result_id == "Apache-2.0"
        assert prov is None


def test_detect_project_spdx_license_expression_passthrough() -> None:
    """A compound SPDX License Expression hint is returned unchanged
    without detection."""
    with tempfile.TemporaryDirectory() as d:
        result_id, prov = detect_license_for_project(Path(d), "MIT OR Apache-2.0")
        assert result_id == "MIT OR Apache-2.0"
        assert prov is None


def test_detect_project_from_citation_cff_no_detection_needed() -> None:
    """SPDX License ID from CITATION.cff is returned directly
    without running detection."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "CITATION.cff").write_text("license: GPL-3.0-or-later\n")
        result_id, prov = detect_license_for_project(p)
        assert result_id == "GPL-3.0-or-later"
        assert prov == "Source: CITATION.cff | Field: license"


def test_detect_project_from_codemeta_json_no_detection_needed() -> None:
    """SPDX License ID from codemeta.json is returned directly
    without running detection."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "codemeta.json").write_text('{"license": "MIT"}')
        result_id, prov = detect_license_for_project(p)
        assert result_id == "MIT"
        assert prov == "Source: codemeta.json | Field: license"


@pytest.mark.usefixtures("licenseid_db_path")
def test_detect_project_from_license_file_with_detection() -> None:
    """License file text is passed to detection; ID and provenance are returned."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "LICENSE").write_bytes(_MIT_TEXT.read_bytes())
        result_id, prov = detect_license_for_project(p)
        assert result_id == "MIT"
        assert prov == (
            "Source: LICENSE | Method: licenseid_detection"
            f" | Tool: licenseid=={version('licenseid')}"
        )


def test_detect_project_no_sources_returns_none() -> None:
    """Returns (None, None) when no licence sources exist and no hint is given."""
    with tempfile.TemporaryDirectory() as d:
        result_id, prov = detect_license_for_project(Path(d))
        assert result_id is None
        assert prov is None


@pytest.mark.usefixtures("licenseid_db_path")
@pytest.mark.parametrize(
    ("hint", "expected"),
    [
        (_MIT_TEXT.read_text(encoding="utf-8"), "MIT"),
        # nothing matched: the raw hint string is returned
        ("Some nonstandard license text", "Some nonstandard license text"),
    ],
    ids=["matched", "unmatched"],
)
def test_detect_project_hint_text(hint: str, expected: str) -> None:
    """License text in a hint, not a bare SPDX License ID, is matched."""
    with tempfile.TemporaryDirectory() as d:
        result_id, _ = detect_license_for_project(Path(d), hint)
        assert result_id == expected


_FILES = [LicenseCandidate("Apache-2.0", file_origin("LICENSE"), "LICENSE")]


@pytest.mark.parametrize(
    ("stated", "candidates", "expected"),
    [
        ("MIT", _FILES, "MIT"),  # stated: the file only adds its statement
        ("UNKNOWN", _FILES, "Apache-2.0"),  # a placeholder gives way
        (" noassertion ", _FILES, "Apache-2.0"),
        ("NONE", _FILES, "NONE"),  # none is a statement
        (None, _FILES, "Apache-2.0"),  # silent: files declared
        ("", _FILES, "Apache-2.0"),  # blank is silent
        (" \n", _FILES, "Apache-2.0"),
        ("MIT", [], "MIT"),  # nothing found: nothing changes
        (None, [], None),
    ],
)
def test_apply_in_package_license_is_one_rule_for_every_reader(
    stated: str | None,
    candidates: list[LicenseCandidate],
    expected: str | None,
) -> None:
    metadata = ProjectMetadata(name="p", license_name=stated)
    apply_in_package_license(metadata, candidates, "p")
    assert metadata.license_name == expected
    assert metadata.license_concluded is None
    assert [s.text for s in metadata.stated_licences] == [c.value for c in candidates]
    filled = bool(candidates) and expected != stated
    assert metadata.provenance.get("license") == ("Source: LICENSE" if filled else None)
    assert "license_concluded" not in metadata.provenance


# ---------------------------------------------------------------------------
# A licence text is read once, as written, its copyright notice kept (what a
# notice line is: tests/extract/test_copyright_notices.py)
# ---------------------------------------------------------------------------


def test_a_licence_text_is_read_once_as_written() -> None:
    text = "Copyright (c) 2020 Acme\n" + "Permission is hereby granted. " * 5
    detector = create_autospec(LicenseDetector, instance=True)
    detector.detect.return_value = [{"expression": "MIT", "score": 1.0}]
    with patch(
        "pitloom.extract._license_text_match._get_detector", return_value=detector
    ):
        assert detect_license_from_text(text) == "MIT"
    detector.detect.assert_called_once_with(text)
