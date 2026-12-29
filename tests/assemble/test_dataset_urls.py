# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A library caller's ``DatasetMetadata`` URL (``download_url``,
``croissant_url``): a URI is written, any other text is left out with the
one line of ``dataset-field-invalid``.

See also: :mod:`tests.assemble.test_spdx3_dataset_fields` (the other
fields).
"""

from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.logging_config import CODE_ATTR
from tests._assembling import build_model
from tests._author_routes import CREATED
from tests._claim_entries import file_entry

_NOT_A_URL = "not a URL; skipped"


def _written(*metas: DatasetMetadata) -> dict[str, Any]:
    """The one dataset package of a model trained on each of *metas*."""
    model = AiModelMetadata(
        name="m",
        datasets=[
            DatasetReference(relationship_type="trainedOn", metadata=meta)
            for meta in metas
        ],
    )
    graph = json.loads(build_model(model, CREATED).to_json())["@graph"]
    (package,) = [e for e in graph if e.get("type") == "dataset_DatasetPackage"]
    return dict(package)


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) is not None
    ]


@pytest.mark.parametrize("field", ["download_url", "croissant_url"])
@pytest.mark.parametrize(
    ("value", "problem"),
    [
        ("https://h/d", None),
        ("git+https://h/d", None),
        ("s3://bucket/d", None),
        ("hf://datasets/a/b", None),
        ("doi:10.5281/zenodo.1", None),
        ("file:///data/d.csv", None),
        ("nope", _NOT_A_URL),
        ("C:\\data\\d.csv", _NOT_A_URL),
        ("https:d", _NOT_A_URL),
        ("https://[h", _NOT_A_URL),
        ("https://h/a\nERROR: b", _NOT_A_URL),
        ("doi:", _NOT_A_URL),
        (5, "a value of type int, not text; skipped"),
        ("N/A", ""),
    ],
    ids=[
        "https", "git", "s3", "hf", "doi", "file", "word", "drive", "no-host",
        "bad-host", "newline", "scheme-only", "number", "placeholder",
    ],
)  # fmt: skip
def test_only_a_uri_is_written(
    caplog: pytest.LogCaptureFixture, field: str, value: Any, problem: str | None
) -> None:
    """*problem*: what the one line says; ``""`` is left out silently. The
    caller's own object is unchanged."""
    meta = DatasetMetadata("d", provenance={field: file_entry("notes")})
    setattr(meta, field, value)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        package = _written(meta)
    refs = [ref["locator"] for ref in package.get("externalRef", [])]
    written = [package[k] for k in ("software_downloadLocation",) if k in package]
    if problem is None:
        assert (written, refs) in (([value], []), ([], [[value]]))
    else:
        assert (written, refs) == ([], [])
        assert "software_packageUrl" not in package
    assert ("Source: notes" in package.get("comment", "")) is (problem is None)
    line = f"dataset metadata: SOURCE='d' FIELD={field}: {problem}"
    assert _said(caplog) == ([line] if problem else [])
    assert getattr(meta, field) == value


def test_a_reference_with_a_url_fills_one_without(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Two references state no URL for one dataset, a third does: one line,
    no conflict, the URL written."""
    bad = [DatasetMetadata("d", download_url=text) for text in ("nope", "none here")]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        package = _written(*bad, DatasetMetadata("d", download_url="https://h/d"))
    assert package["software_downloadLocation"] == "https://h/d"
    assert _said(caplog) == [
        f"dataset metadata: SOURCE='d' FIELD=download_url: {_NOT_A_URL}"
    ]


def test_white_space_around_a_url_is_not_written(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The URL is still the caller's: silent, its provenance kept."""
    said = {"download_url": file_entry("notes")}
    meta = DatasetMetadata("d", download_url=" https://h/d\n", provenance=said)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        package = _written(meta)
    assert package["software_downloadLocation"] == "https://h/d"
    assert "Source: notes" in package["comment"]
    assert not _said(caplog)
