# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An archive with many members of one problem: the first are named, the
rest counted in one line.

See also: tests/messages/test_wheels_core.py (each kind's own line).
"""

from __future__ import annotations

import logging

import pytest

from pitloom.core.archive_member_names import archive_members, file_members
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import BUILD_FRAME, Frame, trusted_message
from pitloom.messages import wheels as w

_LOG = logging.getLogger("pitloom.test")
_WHEEL = "demo-1.0-py3-none-any.whl"


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Each record as a printed line would end: ``LEVEL: text [code]``."""
    return [
        f"{r.levelname}: {r.getMessage()} [{getattr(r, CODE_ATTR)}]"
        for r in caplog.records
    ]


@pytest.mark.parametrize(
    ("raw", "line"),
    [
        (
            "/{}",
            "no safe install location: {} more; not {} [archive-member-unsafe]",
        ),
        (
            "a",
            "overwritten by a later entry: {} more; not {} [archive-member-conflict]",
        ),
        (
            "{}\0{}/b",
            "also a directory of other entries: {} more; not {} "
            "[archive-member-conflict]",
        ),
        (
            "a//{}",
            "non-conforming name: {} more; each {} under its install name "
            "[archive-member-invalid]",
        ),
        (
            "{}/",
            "directory entry carries data: {} more; not {} [archive-member-invalid]",
        ),
    ],
    ids=["unsafe", "overwritten", "shadowed", "normalised", "directory"],
)
@pytest.mark.parametrize("frame", [None, BUILD_FRAME], ids=["read", "build"])
@pytest.mark.parametrize("past", [0, 1, 25])
def test_past_the_first_members_the_rest_are_counted(
    caplog: pytest.LogCaptureFixture,
    raw: str,
    line: str,
    frame: Frame | None,
    past: int,
) -> None:
    count = w.NAMED_MEMBERS + past + (raw == "a")  # the last "a" is kept
    names = [n for i in range(count) for n in raw.replace("{}", str(i)).split("\0")]
    kept = file_members([(name, 1, name) for name in names], _WHEEL, _LOG, frame)
    if raw == "a//{}":
        assert len(kept) == count  # each is still listed
    said = _said(caplog)
    named, counted = said[: w.NAMED_MEMBERS], said[w.NAMED_MEMBERS :]
    assert len(named) == w.NAMED_MEMBERS
    assert all(" ENTRY=" in text for text in named)
    head = "" if frame is None else "Build: "
    line = line.format(past, "listed" if frame is None else "copied")
    assert counted == [f"WARNING: {head}ARCHIVE='{_WHEEL}': {line}"] * (past > 0)
    assert all(trusted_message(text) for text in said)


def test_each_kind_is_counted_on_its_own(caplog: pytest.LogCaptureFixture) -> None:
    many = w.NAMED_MEMBERS + 1
    names = [n for i in range(many) for n in (f"/{i}", f"a//{i}")]
    archive_members([(name, 1) for name in names], _WHEEL, _LOG)
    assert [line for line in _said(caplog) if " ENTRY=" not in line] == [
        f"WARNING: ARCHIVE='{_WHEEL}': no safe install location: 1 more; "
        "not listed [archive-member-unsafe]",
        f"WARNING: ARCHIVE='{_WHEEL}': non-conforming name: 1 more; each listed "
        "under its install name [archive-member-invalid]",
    ]
