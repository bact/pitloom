# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of the licences of a dataset that references state
differently.

See also: :mod:`tests.assemble.test_dataset_conflict_records` (the other fields).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim_entry import claims_entry
from pitloom.core.dataset_metadata import (
    FurtherLicences,
)
from pitloom.extract import _license_classify
from tests._dataset_records import (
    build,
    listed,
    reference,
    sides,
    statements,
)
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        (("MIT",), ("ISC",), ["MIT selected", "ISC passed-over"]),
        (("MIT",), ("MIT", "ISC"), ["MIT selected", "ISC passed-over"]),
        (
            ("MIT", "ISC"),
            ("0BSD", "isc"),
            ["ISC coexisting", "MIT coexisting", "0BSD passed-over"],
        ),
        (("MIT", "ISC"), ("ISC", "MIT"), None),  # each is declared
        (("mit",), ("isc",), ["MIT selected", "ISC passed-over"]),
        (
            ("GPL-2.0+",),
            ("License :: OSI Approved :: MIT License",),
            ["GPL-2.0-or-later selected", "MIT passed-over"],
        ),
        (
            ("MIT", "isc"),
            ("0bsd", "gpl-3.0-only"),
            [
                "ISC coexisting",
                "MIT coexisting",
                "0BSD passed-over",
                "GPL-3.0-only passed-over",
            ],
        ),
        (
            ("  Own words \ud800\n",),
            ("mit",),
            ["Own words \ufffd selected", "MIT passed-over"],
        ),
        (
            ("mit",),
            ("a\nb", "isc"),
            [
                "MIT selected",
                "ISC passed-over",
                "LicenseRef-loom-text-7e18f737311b2dc3 passed-over",
            ],
        ),
    ],
    ids=["one", "further", "several", "order", "case", "old", "mixed", "text", "lines"],
)
def test_the_licences_not_kept_are_recorded(
    tmp_path: Path,
    first: tuple[str, ...],
    second: tuple[str, ...],
    expected: list[str] | None,
) -> None:
    sbom = build(
        reference("a.md", **listed(*first)),
        reference("b.md", **listed(*second)),
    )
    records = statements(sbom)[0]
    if expected is None:
        assert records == []
        return
    (record,) = records
    got = [f"{o['value']} {o['status']}" for o in record["candidate"]]
    assert sorted(got) == sorted(expected)
    assert record["rule"] == {"license_declared": "tie-break"}
    ids = {e.get("spdxId") for e in json.loads(sbom)["@graph"]}
    stands = [o for o in record["candidate"] if "slot" in o]
    assert stands and all(one["ref"] in ids for one in stands)
    path = tmp_path / "o.json"
    path.write_text(sbom, "utf-8")
    assert_spdx3_valid(path)


@pytest.mark.parametrize(
    "texts",
    [
        ("BSD License", "BSD-3-Clause", "MIT"),
        ("BSD-3-Clause", "BSD License", "MIT"),
        ("BSD-3-Clause", "MIT", "BSD License"),
    ],
    ids=["first", "second", "last"],
)
def test_a_family_name_of_the_licence_kept_is_no_candidate(
    texts: tuple[str, ...],
) -> None:
    """Wherever its reference stands."""
    sbom = build(*(reference(f"{text}.md", license=text) for text in texts))
    (record,), _ = statements(sbom)
    assert sides(record) == [
        ("BSD-3-Clause", "selected", "BSD-3-Clause.md"),
        ("MIT", "passed-over", "MIT.md"),
    ]


def test_the_licences_of_two_lists_are_not_compared_in_pairs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    read = _license_classify.classify_license

    def counting(value: str, **options: Any) -> Any:
        calls.append(value)
        return read(value, **options)

    monkeypatch.setattr(_license_classify, "classify_license", counting)

    def reads(number: int) -> int:
        calls.clear()
        lists = [[f"{word} {at}" for at in range(number)] for word in ("Terms", "Or")]
        found = [reference("r.md", **listed(*texts)) for texts in lists]
        (record,), _ = statements(build(*found))
        assert len(record["candidate"]) == 2 * number
        return len(calls)

    assert 0 < reads(40) <= 2 * reads(20)


def test_the_claims_of_a_licence_passed_over_are_its_own() -> None:
    """A claim of a caller's that names another licence is no error, as the
    reference is not the one kept; texts given as a list are read."""
    first, second = (
        reference("a.md", license="mit"),
        reference("b.md", license="isc"),
    )
    source = cm.SourceRef(label="b.md", kind=cm.KIND_CARD)
    claim = cm.Claim(
        field="license",
        source=source,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        value="0BSD",
    )
    second.metadata.provenance["license"] = claims_entry(claim)
    texts: Any = ["zlib"]
    second.metadata.further_licenses = FurtherLicences(texts, "card")
    (record,), _ = statements(build(first, second))
    values = [one["value"] for one in record["candidate"]]
    assert values == ["MIT", "ISC", "Zlib"]


def test_a_licence_passed_over_with_no_provenance_is_the_callers() -> None:
    first, second = (reference("r.md", license=text) for text in ("mit", "isc"))
    second.metadata.provenance.clear()
    (record,), _ = statements(build(first, second))
    kept, dropped = record["candidate"]
    assert (kept["kind"], dropped["kind"]) == (cm.KIND_CARD, "caller")
    assert (kept["value"], dropped["value"]) == ("MIT", "ISC")


def test_a_licence_passed_over_that_was_not_read_is_no_candidate() -> None:
    """Its claim has no value."""
    first, second = (reference("r.md", license=text) for text in ("mit", "isc"))
    claim = cm.Claim(
        field="license",
        source=cm.SourceRef(label="r.md", kind=cm.KIND_CARD),
        asserter=cm.SBOM_TOOL,
        basis=cm.NOT_MEASURED,
        reason="tool-missing",
    )
    second.metadata.provenance["license"] = claims_entry(claim)
    assert statements(build(first, second))[0] == []
