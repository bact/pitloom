# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the Croissant JSON-LD dataset metadata extractor.

See also: tests/extract/dataset/test_croissant_values.py (value shapes,
lone surrogates, unreadable files).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import json
import logging
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.core.dataset_metadata import FurtherLicences
from pitloom.core.provenance import (
    parse_provenance_value,
)
from pitloom.core.source_path import single_file_source
from pitloom.extract._extract_utils import to_str_list as _to_str_list
from pitloom.extract.dataset.croissant import (
    _dataset_types,
    _sensitivity,
    read_croissant,
)
from pitloom.messages import code_of

# Path to the shared fixture directory.
FIXTURES = Path(__file__).parent.parent.parent / "fixtures" / "croissant"


# ---------------------------------------------------------------------------
# _to_str_list
# ---------------------------------------------------------------------------


def test_to_str_list_none() -> None:
    assert _to_str_list(None) == []


def test_to_str_list_single_string() -> None:
    assert _to_str_list("hello") == ["hello"]


def test_to_str_list_csv_string() -> None:
    result = _to_str_list("NLP, text classification, sentiment")
    assert result == ["NLP", "text classification", "sentiment"]


def test_to_str_list_list_input() -> None:
    assert _to_str_list(["a", "b", "c"]) == ["a", "b", "c"]


def test_to_str_list_filters_none_elements() -> None:
    assert _to_str_list([None, "a", None]) == ["a"]


# _sensitivity
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "word"),
    [
        (None, None),
        ("", None),
        *((v, "yes") for v in ("yes", "YES", "true", "True", "1", 1, True)),
        *((v, "no") for v in ("no", "NO", "false", "False", "0", 0, False)),
        ("maybe", "noAssertion"),
        ("This dataset contains PII.", "noAssertion"),
    ],
    ids=repr,
)
def test_sensitivity(value: object, word: str | None) -> None:
    assert _sensitivity(value) == (word, str(value).lower() in ("yes", "no"))


# ---------------------------------------------------------------------------
# _dataset_types
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "types"),
    [
        ({"sc:dataType": "sc:Text"}, ["text"]),
        (
            {
                "cr:recordSet": [
                    {
                        "cr:field": [
                            {"sc:dataType": "sc:Text"},
                            {"sc:dataType": "sc:Integer"},
                            {"sc:dataType": "sc:Text"},
                        ]
                    }
                ]
            },
            ["text", "numeric"],
        ),
        # A dataType may hold a list of types; an item of no text is dropped.
        ({"sc:dataType": ["sc:Text", "sc:Integer", 123]}, ["text", "numeric"]),
        ({"sc:dataType": 123, "sc:name": "Widget"}, []),
        ({"sc:dataType": "sc:SomeUnknownType"}, ["other"]),
        ({"sc:dataType": "sc:ImageObject"}, ["image"]),
        ({}, []),
    ],
    ids=["flat", "nested", "list", "number", "unknown", "image", "empty"],
)
def test_dataset_types(data: dict[str, Any], types: list[str]) -> None:
    assert list(_dataset_types(data)) == types


# ---------------------------------------------------------------------------
# read_croissant -- file-based
# ---------------------------------------------------------------------------


def test_read_croissant_minimal() -> None:
    meta = read_croissant(FIXTURES / "minimal.json")
    assert meta.name == "Minimal Dataset"


def test_read_croissant_full_name() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert meta.name == "Sample NLP Dataset"


def test_read_croissant_full_version() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert meta.version == "1.2.0"


def test_read_croissant_full_description() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert meta.description == "A sample dataset for text classification testing."


def test_read_croissant_full_download_url() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert meta.download_url == "https://example.com/datasets/sample-nlp"


def test_read_croissant_full_license() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert meta.license == "Apache-2.0"


def test_read_croissant_full_keywords() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert "NLP" in meta.keywords
    assert "text classification" in meta.keywords


def test_read_croissant_full_creator() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert meta.creator == "Test Author"


def test_read_croissant_full_dataset_types() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert "text" in meta.dataset_types
    assert "numeric" in meta.dataset_types


def test_read_croissant_full_data_collection() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert meta.data_collection_process == "Data was collected from public web sources."


def test_read_croissant_full_data_preprocessing() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert "Tokenization and lowercasing applied." in meta.data_preprocessing


def test_read_croissant_full_known_bias() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert any("Selection bias" in bias for bias in meta.known_bias)


def test_read_croissant_full_sensitivity_no() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert meta.has_sensitive_personal_information == "no"


def test_read_croissant_full_provenance_populated() -> None:
    meta = read_croissant(FIXTURES / "full.json")
    assert "name" in meta.provenance
    assert "dataset_type" in meta.provenance


def test_read_croissant_full_no_croissant_url_for_local_file() -> None:
    # Local file paths must NOT set croissant_url.
    meta = read_croissant(FIXTURES / "full.json")
    assert meta.croissant_url is None


def test_read_croissant_prefixed_keys() -> None:
    meta = read_croissant(FIXTURES / "prefixed.json")
    assert meta.name == "Prefixed Keys Dataset"
    assert meta.version == "2.0"
    assert meta.license == "MIT"
    assert "image" in meta.dataset_types
    assert meta.has_sensitive_personal_information == "yes"


def test_read_croissant_prefixed_creator_string() -> None:
    meta = read_croissant(FIXTURES / "prefixed.json")
    assert meta.creator == "Research Lab"


def test_read_croissant_prefixed_keywords_csv() -> None:
    # "vision, image" is a CSV string; should be split
    meta = read_croissant(FIXTURES / "prefixed.json")
    assert "vision" in meta.keywords


# ---------------------------------------------------------------------------
# read_croissant -- error cases
# ---------------------------------------------------------------------------


def test_read_croissant_missing_name_raises(tmp_path: Path) -> None:
    f = tmp_path / "no_name.json"
    f.write_text('{"description": "no name here"}', encoding="utf-8")
    with pytest.raises(ValueError, match="Croissant document has no name") as raised:
        read_croissant(f)
    assert code_of(raised.value) == "dataset-name-missing"


def test_read_croissant_invalid_json_raises(tmp_path: Path) -> None:
    f = tmp_path / "bad.json"
    f.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(
        ValueError, match="^FILE=.*: not valid JSON for the Croissant document; "
    ):
        read_croissant(f)


def test_read_croissant_nonexistent_file_raises() -> None:
    with pytest.raises(ValueError, match="Croissant document not found") as raised:
        read_croissant(Path("/nonexistent/path/dataset.json"))
    assert code_of(raised.value) == "input-not-found"


def test_read_croissant_non_object_json_raises(tmp_path: Path) -> None:
    f = tmp_path / "array.json"
    f.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(
        ValueError, match=": not a JSON object for the Croissant document$"
    ) as raised:
        read_croissant(f)
    assert code_of(raised.value) == "json-malformed"


# ---------------------------------------------------------------------------
# read_croissant -- URL detection
# ---------------------------------------------------------------------------


def test_read_croissant_path_leaves_croissant_url_none() -> None:
    meta = read_croissant(FIXTURES / "minimal.json")
    assert meta.croissant_url is None


def test_read_croissant_url_string_sets_croissant_url() -> None:
    dataset_doc = {"@type": "Dataset", "name": "Remote Dataset"}
    url = "https://example.com/dataset.json"
    mock_resp = io.BytesIO(json.dumps(dataset_doc).encode())
    with patch("urllib.request.OpenerDirector.open", return_value=mock_resp):
        meta = read_croissant(url)
    assert meta.croissant_url == url
    assert meta.name == "Remote Dataset"


@pytest.mark.parametrize(
    "fields",
    [
        {"totalItems": 1500},
        {"cr:totalItems": "1500"},
        {"sc:totalItems": 0},
        {"schema:totalItems": -5},
        {"cr:totalItems": True},
        {"totalItems": 10**30},
        {"recordSet": [{"totalItems": 100}, {"totalItems": 20}]},
        {"cr:recordSet": {"cr:totalItems": 42}},
    ],
    ids=[
        "bare",
        "cr",
        "sc-zero",
        "schema-negative",
        "bool",
        "huge",
        "record-sets",
        "dict",
    ],
)
@pytest.mark.parametrize("name", ["full.json", "prefixed.json", None])
def test_read_croissant_ignores_total_items(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    fields: dict[str, object],
    name: str | None,
) -> None:
    """``totalItems`` is no Croissant term, and a record count is not a size
    in bytes: it gives no size, no provenance and no warning."""
    path = FIXTURES / name if name else tmp_path / "ds.json"
    if not name:
        path.write_text(json.dumps({"name": "ds", **fields}), encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        meta = read_croissant(path)
    assert meta.byte_size is None
    assert not [key for key in meta.provenance if "size" in key]
    assert not caplog.records


@pytest.mark.parametrize(
    ("licence", "expected"),
    [
        ("CC-BY-4.0", "CC-BY-4.0"),
        (["https://example.org/terms"], "https://example.org/terms"),
        ({"@id": "https://example.org/terms"}, "https://example.org/terms"),
        ("unknown", None),
        ("NOASSERTION", None),
        ("other", None),
        ("  ", None),
    ],
    ids=[
        "expression",
        "one-item-list",
        "jsonld-node",
        "unknown",
        "na",
        "other",
        "blank",
    ],
)
def test_read_croissant_license_rules(
    tmp_path: Path, licence: object, expected: str | None
) -> None:
    """The licence goes through the shared dataset rules: a list or a node
    reference is not written as its Python ``str``, a placeholder is no
    licence and records no provenance."""
    path = tmp_path / "ds.json"
    path.write_text(json.dumps({"name": "ds", "license": licence}), encoding="utf-8")
    meta = read_croissant(path)
    assert meta.license == expected
    assert ("license" in meta.provenance) is (expected is not None)
    assert meta.further_licenses is None


@pytest.mark.platform  # the source is made from a path on disk
def test_read_croissant_license_list(tmp_path: Path) -> None:
    """Each licence of a list, in order and once each, the node's ``@id``
    too, the weak left out; one provenance entry, naming the file by its
    path from the current directory, else by its name: never absolute."""
    licence = ["CC-BY-4.0", "unknown", {"@id": "https://example.org/t"}, "cc-by-4.0"]
    path = tmp_path / "ds.json"
    path.write_text(json.dumps({"name": "ds", "license": licence}), encoding="utf-8")
    meta = read_croissant(path)
    assert meta.license == "CC-BY-4.0"
    assert meta.further_licenses == FurtherLicences(
        ("https://example.org/t",), "Croissant file"
    )
    label = single_file_source(path)
    assert label.endswith("ds.json") and not Path(label).is_absolute()
    assert "\\" not in label and label != str(path)
    assert meta.provenance["license"] == (
        f"Source: {label} | Kind: card | Location: #/license"
        " | Asserter: originator | Basis: declared"
    )
    assert parse_provenance_value(meta.provenance["license"])["source"] == label


def test_a_windows_label_reads_back_as_given(tmp_path: Path) -> None:
    """A label holding backslashes (a Windows path, on any OS) is written
    with each doubled and read back as given."""
    label = "D:" + chr(0x5C) + "a" + chr(0x5C) + "x" + chr(0x5C) + "ds.json"
    path = tmp_path / "ds.json"
    path.write_text(json.dumps({"name": "ds", "license": "MIT"}), encoding="utf-8")
    entry = read_croissant(path, label=label).provenance["license"]
    assert entry.startswith("Source: D:" + chr(0x5C) * 2 + "a")
    assert parse_provenance_value(entry)["source"] == label
