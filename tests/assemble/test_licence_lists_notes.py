# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every note of ``docs/licence-lists.md`` is what the readers do: each row
with a note has a case that pins the note whole and runs what it says. A
changed note fails here until the case shows the new words are true.

See also: tests/assemble/_licence_notes_projects.py and
_licence_notes_models.py (the cases) and
tests/scripts/test_generate_licence_lists.py (the page is what the table
says).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.licence_list import LIST_READINGS
from tests._root_licence import ROUTES, Sources, said
from tests.assemble import _licence_notes_models, _licence_notes_projects

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_CASES = {**_licence_notes_projects.CASES, **_licence_notes_models.CASES}


def test_every_note_has_a_case_that_pins_it() -> None:
    notes = {kind: row.note for kind, row in LIST_READINGS.items() if row.note}
    assert notes == {kind: note for kind, (note, _) in _CASES.items()}


@pytest.mark.parametrize("kind", _CASES)
def test_the_reader_does_what_the_note_says(kind: str, tmp_path: Path) -> None:
    _CASES[kind][1](tmp_path)


@pytest.mark.parametrize("route", ["directory", "sdist"])
def test_the_address_of_a_licence_alone_is_not_read(route: str, tmp_path: Path) -> None:
    """``license-url`` of ``CITATION.cff``, a field the page lists as not
    read."""
    cff = b"license-url: https://spdx.org/licenses/MIT\n"
    sources = Sources("", "", {"CITATION.cff": cff})
    assert said(ROUTES[route](tmp_path, sources)).declared == []
