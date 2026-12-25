# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.extract._license_family`: a stated licence that
names only a family of licences, beside a licence.

See also: test_license_relation.py (the same families between two licence
statements) and tests/assemble/test_licence_family_output.py (the SBOM).
"""

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.provenance import parse_provenance_value
from pitloom.extract import _license_family
from pitloom.extract._license_family import (
    Narrowing,
    named_family,
    narrowing,
    split_narrowed_from,
    tag_narrowed_from,
)

_BSD_CLASSIFIER = "License :: OSI Approved :: BSD License"


@pytest.mark.parametrize(
    ("value", "family"),
    [
        ("BSD License", "BSD License"),
        (" BSD License\n", "BSD License"),
        (_BSD_CLASSIFIER, _BSD_CLASSIFIER),
        ("Apache Software License", "Apache Software License"),
        ("MIT License", None),  # one licence
        ("bsd license", None),  # LicenseID reads a name in its exact case
        ("BSD", None),
        ("Public Domain", None),  # a name with no members
        ("BSD-3-Clause", None),
        ("BSD License OR MIT", None),
        ("LicenseRef-x", None),
        ("UNKNOWN", None),
        ("NONE", None),
        ("", None),
        (None, None),
    ],
)
def test_named_family(value: str | None, family: str | None) -> None:
    assert named_family(value) == family


@pytest.mark.parametrize(
    ("family", "licence", "member"),
    [
        ("BSD License", "BSD-3-Clause", "BSD-3-Clause"),
        ("BSD License", "bsd-2-clause", "BSD-2-Clause"),
        (_BSD_CLASSIFIER, "0BSD", "0BSD"),
        ("Apache Software License", "Apache-2.0", "Apache-2.0"),
        (
            "GNU General Public License (GPL)",
            "GPL-2.0-only WITH Classpath-exception-2.0",
            "GPL-2.0-only WITH Classpath-exception-2.0",
        ),
        ("BSD License", "MIT", None),
        ("BSD License", "BSD-3-Clause OR MIT", None),  # cannot tell
        ("BSD License", "LicenseRef-x", None),
        ("BSD License", _BSD_CLASSIFIER, None),  # two families
        ("BSD License", "NOASSERTION", None),
        ("BSD License", "NONE", None),
        ("BSD License", "", None),
        ("BSD License", None, None),
        ("Public Domain", "CC0-1.0", None),
        # a family's name LicenseID reads as one licence is that licence
        ("GNU Lesser General Public License v2 (LGPLv2)", "LGPL-2.1-only", None),
    ],
)
def test_narrowing_is_found_either_way_round(
    family: str, licence: str | None, member: str | None
) -> None:
    there, back = narrowing(family, licence), narrowing(licence, family)
    if member is None:
        assert (there, back) == (None, None)
    else:
        assert there == Narrowing(family, member, True)
        assert back == Narrowing(family, member, False)


def test_a_pair_licenseid_cannot_tell_is_no_member(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``None`` is "cannot tell", never a member."""
    assert narrowing("BSD License", "BSD-3-Clause") is not None
    monkeypatch.setattr(
        _license_family,
        "in_family",
        lambda licence, family: True if licence == "MIT" else None,
    )
    assert named_family("BSD License") == "BSD License"
    assert narrowing("BSD License", "BSD-3-Clause") is None


def test_the_familys_name_is_a_key_of_the_entry() -> None:
    """Read back under its own key, escaped, and written once."""
    family = "BSD | License"
    noted = tag_narrowed_from("Source: LICENSE", family)
    assert noted == "Source: LICENSE | Narrowed-From: BSD \\u007c License"
    assert parse_provenance_value(noted) == {
        "source": "LICENSE",
        "narrowed-from": "BSD | License",
    }
    assert tag_narrowed_from(noted, family) == noted
    assert split_narrowed_from(noted) == ("Source: LICENSE", family)
    # a caller's entry: a key in any case, other segments after it
    mixed = "Source: x | narrowed-from : BSD License | Tool: t"
    assert split_narrowed_from(mixed) == ("Source: x | Tool: t", "BSD License")
    assert split_narrowed_from("Source: LICENSE") == ("Source: LICENSE", None)


def test_the_key_keeps_the_claims_of_the_entry() -> None:
    claim, other = (
        cm.Claim(field="license", source=cm.SourceRef(label=label), note=label)
        for label in ("a", "b")
    )
    noted = tag_narrowed_from(LegacyEntry.of("Source: a", claim, (other,)), "BSD")
    assert isinstance(noted, LegacyEntry)
    assert (str(noted), noted.claim, noted.beside) == (
        "Source: a | Narrowed-From: BSD",
        claim,
        (other,),
    )
