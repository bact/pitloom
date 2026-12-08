# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claim behind each entry of a download's acquisition record
(the PyPI address route): its facets through the real writer, and today's
string printed from it, literal.

See also: test_generate_pypi_provenance.py (the record through a
download, and the two digests), tests/core/test_legacy_claim_entry.py
(the printer).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest

from pitloom.assemble.spdx3 import provenance_acquisition
from pitloom.assemble.spdx3.provenance_acquisition import acquisition_provenance
from pitloom.core import claim as cm
from pitloom.core import legacy_entry
from pitloom.core.acquisition import Acquisition

_API = "PyPI JSON API"
_FILE = "demo-1.0.0-py3-none-any.whl"
_PAGE = "https://pypi.org/project/demo/1.0.0/"
_URL = "https://files.pythonhosted.org/x/" + _FILE

_Facets = tuple[Any, ...]


def _acquisition(**changes: Any) -> Acquisition:
    values: dict[str, Any] = {
        "index": "PyPI",
        "project_url": _PAGE,
        "file_url": _URL,
        "filename": _FILE,
        "version": "1.0.0",
        "sha256": "a" * 64,
        "declared_sha256": "a" * 64,
        "declared_by": _API,
        **changes,
    }
    return Acquisition(**values)


def _facets(claim: cm.Claim) -> _Facets:
    source = claim.source
    assert source is not None
    return (
        (source.label, source.kind, source.location, source.container),
        (claim.asserter, claim.basis, claim.method, claim.rule),
    )


@pytest.fixture(name="seen")
def _seen(monkeypatch: pytest.MonkeyPatch) -> dict[str, cm.Claim]:
    """The claim of each entry printed as today's string, by its field (the
    last one printed, which holds the value)."""
    seen: dict[str, cm.Claim] = {}
    real = legacy_entry.legacy_claim_entry

    def spy(claim: cm.Claim, form: legacy_entry.LegacyForm) -> str:
        seen.setdefault(claim.field, claim)
        return real(claim, form)

    monkeypatch.setattr(provenance_acquisition, "legacy_claim_entry", spy)
    return seen


_REGISTRY = (_API, "registry", None, None)
_PICKED: dict[str, Any] = {
    "tags": ("py3-none-any",),
    "compatible_skipped": 2,
    "chosen_by": "running-environment",
    "requested_version": "1.0.0",
}
_YANKED: dict[str, Any] = {
    "status": ("prerelease", "yanked"),
    "yanked_reason": "broken | build",
}


@pytest.mark.parametrize(
    ("changes", "field", "entry", "facets"),
    [
        (
            {},
            "project_url",
            f"Source: PyPI | Value: {_PAGE}",
            (
                ("PyPI", "registry", None, None),
                ("sbom-tool", "inferred", "synthesized", None),
            ),
        ),
        (
            {},
            "download_location",
            f"Source: PyPI | File: {_FILE} | Value: {_URL}",
            (_REGISTRY, ("other-party", "declared", None, None)),
        ),
        (
            {},
            "release_version",
            f"Source: {_API} | Method: latest-release | Value: 1.0.0",
            (
                (_API, "registry", "#/info/version", None),
                ("originator", "declared", None, "latest"),
            ),
        ),
        (
            _PICKED,
            "release_version",
            f"Source: {_API} | Value: 1.0.0",
            (
                (_API, "registry", "#/info/version", None),
                ("originator", "declared", None, None),
            ),
        ),
        (
            {"requested_version": "1.0"},
            "release_version",
            f"Source: {_API} | Value: 1.0.0 | Normalized-From: 1.0",
            (
                (_API, "registry", "#/info/version", None),
                ("originator", "declared", None, None),
            ),
        ),
        (
            _YANKED,
            "release_status",
            f"Source: {_API} | Value: prerelease, yanked | Note: broken / build",
            (_REGISTRY, ("other-party", "declared", None, None)),
        ),
        (
            {"status": ("prerelease",), "yanked_reason": "not yanked"},
            "release_status",
            f"Source: {_API} | Value: prerelease",
            (_REGISTRY, ("other-party", "declared", None, None)),
        ),
        (
            {"status": ("yanked",)},
            "release_status",
            f"Source: {_API} | Value: yanked",
            (_REGISTRY, ("other-party", "declared", None, None)),
        ),
        (
            _PICKED,
            "wheel_tags",
            f"Source: wheel filename | File: {_FILE} | Value: py3-none-any",
            (
                ("wheel filename", "artifact-name", "name", _FILE),
                ("originator", "declared", "parsed", None),
            ),
        ),
        (
            _PICKED,
            "compatible_wheels_skipped",
            f"Source: {_API} | Method: running-environment | Value: 2",
            (_REGISTRY, ("sbom-tool", "measured", "derived", "running-environment")),
        ),
        (
            {"compatible_skipped": 0},
            "compatible_wheels_skipped",
            f"Source: {_API} | Value: 0",
            (_REGISTRY, ("sbom-tool", "measured", "derived", None)),
        ),
        (
            {"compatible_skipped": 1, "chosen_by": "by | hand"},
            "compatible_wheels_skipped",
            f"Source: {_API} | Method: by / hand | Value: 1",
            (_REGISTRY, ("sbom-tool", "measured", "derived", None)),
        ),
    ],
    ids=[
        "page",
        "file",
        "latest",
        "named",
        "respelled",
        "yanked",
        "prerelease",
        "no-reason",
        "tags",
        "picked",
        "no-pick",
        "other-word",
    ],
)
def test_each_entry_is_todays_string_from_its_claim(
    seen: dict[str, cm.Claim],
    changes: dict[str, Any],
    field: str,
    entry: str,
    facets: _Facets,
) -> None:
    """Every entry but the two digests, literal, with the facets of its
    claim: a rule where a release or a wheel was selected, the yank reason
    as the note, and a pick word that names no rule written as given with
    none on the claim."""
    record = acquisition_provenance(_acquisition(**changes))
    assert record[field] == entry
    claim = seen[field]
    assert _facets(claim) == facets
    assert not cm.claim_problems(claim)
    # The yank reason is the claim's note exactly when the entry has one.
    noted = "broken | build" if "Note:" in entry else None
    assert claim.note == noted


def test_the_record_keeps_its_order_and_its_two_claim_strings() -> None:
    record = acquisition_provenance(_acquisition(**_PICKED, **_YANKED))
    assert list(record) == [
        "project_url",
        "download_location",
        "sha256",
        "sha256_declared",
        "release_version",
        "release_status",
        "wheel_tags",
        "compatible_wheels_skipped",
    ]
    marked = [key for key, entry in record.items() if isinstance(entry, cm.ClaimText)]
    assert marked == ["sha256", "sha256_declared"]
