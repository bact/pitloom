# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A stated GNU name in an unusual spelling (``GNU GPLv3``) gives what its plain
spelling (``GPLv3``) gives, whatever file is beside it.

See also: tests/extract/test_license_own_words.py (the files in words of their own).
"""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from tests._installed_dependency import install, library_graph, package_id
from tests._root_licence import APACHE_TEXT, MIT_TEXT, ROUTES, Sources, said

pytestmark = pytest.mark.platform

_OWN = b"You may look at this software on Tuesdays. Other days need a letter.\n"
#: The plain spelling, the licence it names, and two that are read once abbreviated.
_SPELLINGS = {
    "GPLv3": ("GPL-3.0-only", "GNU GPLv3", "Licensed under GPLv3"),
    "GPLv2+": ("GPL-2.0-or-later", "GNU GPL v2 or later", "GPL (>= 2)"),
    "LGPLv3": ("LGPL-3.0-only", "GNU LGPL v3", "GNU Lesser GPL v3"),
}
#: The files beside the value, and whether its licence is concluded.
_FILES = {
    "none": ({}, True),
    "holder": ({"LICENSE": b"Copyright (c) 2020 Ann\n"}, True),
    "own-words": ({"LICENSE": _OWN * 2}, False),
    "two-in-own-words": ({"LICENSE": _OWN * 2, "COPYING": _OWN * 3}, False),
    "limit": ({"LICENSE": b"Under the GNU GPLv3. Not for commercial use.\n"}, False),
    "commons-clause": ({"LICENSE": b"Commons Clause\n\n" + MIT_TEXT}, False),
    "another-text": ({"LICENSE": MIT_TEXT}, False),
    "other-texts": ({"LICENSE": MIT_TEXT + b"\n\n" + APACHE_TEXT}, False),
    "one-word": ({"LICENSE": b"Commercial\n"}, False),
}


def _concluded(
    path: Path, route: str, value: str, files: dict[str, bytes]
) -> list[str]:
    """What the package at *path* concludes, by *route*."""
    path.mkdir()
    if route == "dependency":
        named = {f"licenses/{name}": text for name, text in files.items()}
        install(path / "site", f"License: {value}\n", named)
        with pytest.MonkeyPatch.context() as patch:
            patch.syspath_prepend(str(path / "site"))
            importlib.invalidate_caches()
            graph = library_graph(path, read_files=True)
        return said(graph, package_id(graph)).concluded
    sources = Sources(f'license = {{text = "{value}"}}\n', f"License: {value}\n", files)
    return said(ROUTES[route](path, sources)).concluded


@pytest.mark.parametrize("beside", _FILES)
@pytest.mark.parametrize("route", [*ROUTES, "dependency"])
def test_each_spelling_gives_what_the_plain_one_gives(
    tmp_path: Path, route: str, beside: str
) -> None:
    files, is_concluded = _FILES[beside]
    got: dict[str, list[str]] = {}
    expected: dict[str, list[str]] = {}
    for plain, (licence, *others) in _SPELLINGS.items():
        for value in (plain, *others):
            path = tmp_path / str(len(got))
            got[value] = _concluded(path, route, value, files)
            expected[value] = [licence] if is_concluded else []
    assert got == expected
