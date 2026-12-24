# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The project sweep fails when no base run has an entry of a project field,
by the name of either form.

See also: test_content_sweep_conflict_form.py (what the sweep compares).
"""

from __future__ import annotations

from argparse import Namespace
from types import ModuleType

import pytest

pytestmark = pytest.mark.platform

_NEW = ["name", "version", "description", "author", "project_url.Homepage"]
_OLD = ["name", "version", "description", "authors", "urls", "readme", "keywords"]


@pytest.mark.parametrize(
    ("keys", "gaps"),
    [
        (_NEW, []),
        (_OLD, []),
        (_NEW[:4], ["urls"]),
        ([*_NEW[:3], "authority", "project_url"], ["authors", "urls"]),
        ([], ["name", "version", "description", "authors", "urls"]),
    ],
    ids=["new", "old", "no-url", "look-alike", "none"],
)
@pytest.mark.parametrize("place", ["comment", "statement", "conflicts"])
def test_a_base_with_no_entry_of_a_field_fails(
    remote_sweep: dict[str, ModuleType],
    capsys: pytest.CaptureFixture[str],
    place: str,
    keys: list[str],
    gaps: list[str],
) -> None:
    main = remote_sweep["_cs_project_main"]
    view = main.View()
    for key in keys:
        if place == "comment":
            view.comment["v2", key] = ["Source: setup.py"]
        elif place == "statement":
            view.statement[main.CLAIMS_MAP, key] = {}
        else:
            view.conflicts[key] = []
    # pylint: disable=protected-access
    data = {
        "statuses": [],
        "coverage": main._coverage({"a/b": view}),
        "found": [],
        "inputs": 1,
        "runs": 1,
    }
    status = main._verdict(Namespace(only=None), data)
    said = capsys.readouterr().err.splitlines()[:-1]
    assert said == [f"WARNING: no base run has an entry of {gap}" for gap in gaps]
    assert status == (2 if gaps else 0)
