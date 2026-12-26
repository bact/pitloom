# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether what one source states differs from a list of classifiers in
another (``pitloom.extract._license_root_conflict.statements_differ``).

See also: tests/assemble/test_license_between_sources.py (whole projects).
"""

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_root_conflict import statements_differ

_OSI = "License :: OSI Approved :: "
_MIT, _ISC = f"{_OSI}MIT License", f"{_OSI}ISC License (ISCL)"
_BSD, _GPL3 = f"{_OSI}BSD License", f"{_OSI}GNU General Public License v3 (GPLv3)"
_LATER = f"{_OSI}GNU General Public License v3 or later (GPLv3+)"
_VAGUE = "License :: Other/Proprietary License"


def _stated(text: str | tuple[str, ...], label: str) -> StatedLicence:
    return StatedLicence(text, cm.SourceRef(label=label, kind=cm.KIND_CORE_METADATA))


@pytest.mark.parametrize(
    ("first", "listed", "differs"),
    [
        ("MIT", (_ISC, _MIT), False),
        ("Zlib", (_ISC, _MIT), True),
        ("ISC AND MIT", (_ISC, _MIT), False),
        ("ISC OR MIT", (_ISC, _MIT), True),
        ("ISC AND MIT AND Zlib", (_ISC, _MIT), True),
        ((_MIT, _ISC), (_ISC, f"{_OSI}MIT"), False),
        ((_MIT, _ISC), (_ISC, _GPL3), True),
        # a value that names no licence, and a word that tells of one
        ("Dual", (_ISC, _MIT), False),
        ("GPL", (_ISC, _GPL3), True),
        # a family: any member, but no other licence
        ("BSD", (_BSD, _BSD), False),
        ("BSD", (_ISC, _MIT), True),
        ("BSD", (_ISC, _VAGUE), True),
        ("BSD-3-Clause", (_ISC, _BSD), True),
        ((_BSD,), (_ISC, _BSD), False),
        ((_BSD,), (_ISC, _MIT), True),
        (
            "GPL-3.0-only",
            (_MIT, _LATER),
            True,
        ),
        ("MIT OR", (_ISC, _MIT), True),
        # one side states no licence
        ("UNKNOWN", (_ISC, _MIT), False),
        (("License :: OSI Approved",), (_BSD, _MIT), False),
        # the same, and no list of several
        ("MIT", ("License :: OSI Approved",), False),
    ],
)
def test_a_statement_beside_a_list(
    first: str | tuple[str, ...], listed: tuple[str, ...], differs: bool
) -> None:
    one, other = _stated(first, "setup.py"), _stated(listed, "setup.cfg")
    assert statements_differ(one, other) is differs
    assert statements_differ(other, one) is differs
