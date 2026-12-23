# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where two sources of a project's metadata merge, a placeholder licence
or URL label of the first takes the second's claim, with its provenance.

See also: tests/assemble/test_main_package_placeholder_urls.py and
tests/assemble/test_main_package_placeholder_licence.py (every surface).
"""

from __future__ import annotations

import pytest

from pitloom.core.project import ProjectMetadata, merge_project_metadata
from pitloom.core.url_table import filled_urls
from pitloom.extract.project._pyproject_fields import pyproject_urls_entry

_REAL = "https://example.org/demo"


def _table(table: str, urls: dict[str, str]) -> tuple[dict[str, str], str]:
    """*urls* and their entry, each label at ``<table>.<label>``."""
    keys = {label: f"{table}.{label}" for label in urls}
    return urls, pyproject_urls_entry(table, keys)


@pytest.mark.parametrize(
    ("held", "other", "expected"),
    [
        pytest.param({"Homepage": "UNKNOWN"}, {"Homepage": _REAL}, _REAL, id="fill"),
        pytest.param({"Homepage": ""}, {"Homepage": _REAL}, _REAL, id="empty"),
        pytest.param({"Homepage": "UNKNOWN"}, {"Homepage": "UNKNOWN"}, None, id="both"),
        pytest.param({"Homepage": _REAL}, {"Homepage": "x"}, None, id="real-stays"),
        pytest.param({"Source": "UNKNOWN"}, {"Homepage": _REAL}, None, id="new-label"),
    ],
)
def test_a_url_label_takes_the_other_claim(
    held: dict[str, str], other: dict[str, str], expected: str | None
) -> None:
    urls, entry = _table("a", held)
    other_urls, other_entry = _table("b", other)
    filled = filled_urls(urls, entry, other_urls, other_entry)
    if expected is None:
        assert filled is None
        return
    assert filled is not None
    assert filled[0] == {"Homepage": expected}
    assert "b.Homepage" in filled[1]
    assert "a.Homepage" not in filled[1]


def test_a_url_label_needs_claims_on_both_sides() -> None:
    urls, entry = _table("a", {"Homepage": "UNKNOWN", "Source": _REAL})
    other_urls, other_entry = _table("b", {"Homepage": _REAL})
    assert filled_urls(urls, "plain", other_urls, other_entry) is None
    assert filled_urls(urls, entry, other_urls, "plain") is None
    # An entry naming the table only names no label's claim.
    whole = pyproject_urls_entry("b", {})
    assert filled_urls(urls, entry, other_urls, whole) is None
    filled = filled_urls(urls, entry, other_urls, other_entry)
    assert filled is not None
    assert filled[0] == {"Homepage": _REAL, "Source": _REAL}
    assert "a.Source" in filled[1]


def _metadata(licence: str | None, **provenance: str) -> ProjectMetadata:
    return ProjectMetadata(name="demo", license_name=licence, provenance=provenance)


@pytest.mark.parametrize(
    ("primary", "secondary", "licence", "entry"),
    [
        pytest.param("UNKNOWN", "MIT", "MIT", "poetry", id="gives-way"),
        pytest.param("UNKNOWN", "NONE", "NONE", "poetry", id="to-none"),
        pytest.param("UNKNOWN", "NOASSERTION", "UNKNOWN", "project", id="both"),
        pytest.param("MIT", "Apache-2.0", "MIT", "project", id="real-stays"),
    ],
)
def test_a_placeholder_licence_takes_the_other_claim(
    primary: str, secondary: str, licence: str, entry: str
) -> None:
    merged = merge_project_metadata(
        _metadata(primary, license="project"),
        _metadata(secondary, license="poetry"),
    )
    assert (merged.license_name, merged.provenance["license"]) == (licence, entry)


def test_a_placeholder_licence_keeps_the_concluded_one() -> None:
    """The concluded licence follows the merge's own rule."""
    secondary = _metadata("MIT", license_concluded="file")
    secondary.license_concluded = "MIT"
    merged = merge_project_metadata(_metadata("UNKNOWN", license="project"), secondary)
    assert (merged.license_concluded, merged.provenance["license_concluded"]) == (
        "MIT",
        "file",
    )
    primary = _metadata("UNKNOWN")
    primary.license_concluded = "BSD-3-Clause"
    merged = merge_project_metadata(primary, secondary)
    assert merged.license_concluded == "BSD-3-Clause"
    assert "license" not in merged.provenance


def test_a_merge_fills_a_placeholder_url_label() -> None:
    urls, entry = _table("project.urls", {"Homepage": "UNKNOWN"})
    other, other_entry = _table("tool.poetry", {"Homepage": _REAL})
    primary = ProjectMetadata(name="demo", urls=urls, provenance={"urls": entry})
    secondary = ProjectMetadata(
        name="demo", urls=other, provenance={"urls": other_entry}
    )
    merged = merge_project_metadata(primary, secondary)
    assert merged.urls == {"Homepage": _REAL}
    assert "tool.poetry.Homepage" in merged.provenance["urls"]
