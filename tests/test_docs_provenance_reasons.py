# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift-guard: the ``Reason`` table of ``docs/metadata-provenance.md``
against the reason registry, and its ``Setting`` column against the run
record's settings.

Every word of the table is registered, and every registered reason is in
the table but those no code outside :mod:`pitloom.core.claim` writes (a
reason a user cannot meet yet). A writer added for one of those fails here
until the table gets its row.

See also: :mod:`tests.test_provenance_method_rows` (the ``method`` table).
"""

from __future__ import annotations

import re

import pytest

import pitloom.core.claim as cm
from pitloom.core.run_settings import RUN_SETTING_NAMES
from tests._docs_scan import REPO_ROOT

_PAGE = REPO_ROOT / "docs" / "metadata-provenance.md"
_HEADER = "| `Reason` | Setting | Meaning |"
_WORD = re.compile(r"`([a-z_-]+)`")
#: Registered reasons with no writer outside ``core/claim``, by constant.
_NOT_WRITTEN = {"REASON_OUTSIDE_PROJECT": cm.REASON_OUTSIDE_PROJECT}


def _rows() -> list[tuple[str, str]]:
    """The (reason, setting) cells of each row of the table."""
    text = _PAGE.read_text(encoding="utf-8")
    body = text.split(_HEADER, 1)[1].split("\n\n", 1)[0]
    rows = [line.split("|") for line in body.splitlines()[2:]]
    return [(row[1], row[2]) for row in rows]


def test_table_is_found() -> None:
    assert len(_rows()) >= 10  # not vacuous: the header was found


def test_every_table_reason_is_registered() -> None:
    words = {w for reason, _ in _rows() for w in _WORD.findall(reason)}
    assert not words - set(cm.VOCABULARIES["reason"])


def test_every_written_reason_has_a_row() -> None:
    words = {w for reason, _ in _rows() for w in _WORD.findall(reason)}
    missing = set(cm.VOCABULARIES["reason"]) - words
    assert missing == set(_NOT_WRITTEN.values())


def test_every_setting_is_a_run_setting() -> None:
    settings = {w for _, setting in _rows() for w in _WORD.findall(setting)}
    assert settings  # not vacuous
    assert not settings - set(RUN_SETTING_NAMES)


@pytest.mark.parametrize("name", sorted(_NOT_WRITTEN))
def test_unlisted_reason_has_no_writer(name: str) -> None:
    """A reason left out of the table is written by no module outside the
    claim package, by its constant or its spelling."""
    spellings = (name, f'"{_NOT_WRITTEN[name]}"')
    src = REPO_ROOT / "src" / "pitloom"
    claim = src / "core" / "claim"
    found = []
    for path in sorted(src.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        if claim not in path.parents and any(s in text for s in spellings):
            found.append(path.relative_to(src).as_posix())
    assert not found
