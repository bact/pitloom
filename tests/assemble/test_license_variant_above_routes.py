# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A notice above a whole licence text states the variant on each route: a
statement of its own, which the metadata may contradict.

See also: tests/extract/test_license_variant_above.py (what a notice states).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests._root_licence import LGPL3_TEXT, ROUTES, Sources, said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_LATER = b"""This program is free software: you can redistribute it and/or modify it
under the terms of the GNU Lesser General Public License as published by the Free
Software Foundation, either version 3 of the License, or (at your option) any
later version.

"""


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("stated", "concluded"),
    [("", True), ("LGPL-3.0-or-later", True), ("LGPL-3.0-only", False)],
    ids=["silent", "agrees", "differs"],
)
def test_the_notice_is_a_statement_beside_the_metadata(
    tmp_path: Path, route: str, stated: str, concluded: bool
) -> None:
    text = _LATER + LGPL3_TEXT
    sources = Sources(
        f'license = "{stated}"\n' if stated else "",
        f"License-Expression: {stated}\n" if stated else "",
        {"LICENSE": text},
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert set(found.declared) == {"LGPL-3.0-or-later", stated or "LGPL-3.0-or-later"}
    assert list(found.concluded) == (["LGPL-3.0-or-later"] if concluded else [])
