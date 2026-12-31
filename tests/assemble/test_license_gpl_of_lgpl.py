# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A package under LGPL-3.0 that ships the GPL-3.0 text too, which the LGPL adds
to: no difference, on each route; and what stays one.

See also: test_license_files_differ.py (the line of two files that differ).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.logging_config import detail_lines
from tests import _installed_dependency as installed
from tests._root_licence import (
    LGPL3_TEXT,
    LGPL_TEXT,
    MIT_TEXT,
    ROUTES,
    Sources,
    said,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_NUMPY = Path(__file__).resolve().parents[1] / "fixtures" / "license-texts"
_LINES = (_NUMPY / "numpy-2.5.5-LICENSE").read_text(encoding="utf-8").splitlines()
_FIRST = _LINES.index(" " * 20 + "GNU GENERAL PUBLIC LICENSE")
_LAST = next(n for n, line in enumerate(_LINES) if "why-not-lgpl" in line)
#: The whole text of GPL-3.0.
GPL3_TEXT = "\n".join(_LINES[_FIRST : _LAST + 1]).encode()
_LATER = b"""Copyright (C) 2020 Ann Example

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

"""
_HTML = b"<html><body><pre>%s</pre></body></html>"
_NOTICE = b"This library is licensed under the GNU LGPL, version 3.\n"
_TERM = b"It may be used commercially only under the terms of the GPL below.\n\n"
_BOTH = {"COPYING.LESSER.txt": LGPL3_TEXT, "COPYING.txt": GPL3_TEXT}


def _stated(value: str, files: dict[str, bytes]) -> Sources:
    return Sources(f'license = "{value}"\n', f"License-Expression: {value}\n", files)


def _changed(text: bytes) -> bytes:
    changed = text.replace(b"is not allowed", b"is allowed", 1)
    assert changed != text
    return changed


def _lines(caplog: pytest.LogCaptureFixture, part: str) -> list[tuple[str, str]]:
    records = [(r.levelname, r.getMessage()) for r in caplog.records]
    return [one for one in records if part in one[1]]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("stated", ["LGPL-3.0-only", "LGPL-3.0-or-later"])
def test_the_gpl_text_beside_that_of_the_lgpl_is_no_difference(
    tmp_path: Path, route: str, stated: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, _stated(stated, _BOTH)))
    assert found.concluded == [stated]
    assert found.conflicts == []
    assert all("LGPL-3.0" in one for one in found.declared)
    ((level, line),) = _lines(caplog, "holds the GPL-3.0 text")
    assert level == "INFO" and "COPYING.txt" in line and "COPYING.LESSER.txt" in line
    assert _lines(caplog, "none concluded") == []


_CLASSIFIER = "License :: OSI Approved :: GNU %s v3 (%sGPLv3)"
_LGPL3 = _CLASSIFIER % ("Lesser General Public License", "L")
_FAMILY = (
    "License :: OSI Approved :: GNU Library or Lesser General Public License (LGPL)"
)
_GPL3 = _CLASSIFIER % ("General Public License", "")


@pytest.mark.parametrize("route", ["directory", "wheel"])
@pytest.mark.parametrize(
    ("field", "classifier", "is_lgpl"),
    [
        ("LGPL v3", "", True),
        ("", _LGPL3, True),
        ("LGPL v3", _LGPL3, True),
        ("UNKNOWN", _LGPL3, True),
        ("GNU LGPL", _LGPL3, True),
        ("GNU LGPLv3", _LGPL3, True),
        ("GNU LGPLv3", "", True),
        ("GNU Lesser General Public License v3.0", _LGPL3, True),
        ("LGPLv3", _FAMILY, True),
        ("GNU Lesser General Public License, version 3", "", True),
        ("Lesser General Public License", _LGPL3, True),
        ("GNU LGPL", "", False),
        ("LGPL or General Public License", _LGPL3, False),
        ("LGPL \u6216 \u5546\u4e1a\u8bb8\u53ef", _LGPL3, False),
        ("LGPL \uff12.1", _LGPL3, False),
        ("LGPL v3.3", _LGPL3, False),
        ("LGPL v3", f'{_LGPL3}", "License :: Other/Proprietary License', False),
        ("LGPL v3", f'{_LGPL3}", "{_FAMILY}', True),
        ("LGPL v2", _LGPL3, False),
        ("LGPL or commercial", _LGPL3, False),
        ("see LICENSE", _LGPL3, False),
        ("", "", False),
        ("LGPL v3", _GPL3, False),
        ("GNU GPLv3 and LGPLv3", _LGPL3, False),
        ("GPL", _LGPL3, False),
        ("GNU General Public License", _LGPL3, False),
        ("Proprietary", _LGPL3, False),
    ],
    ids=(
        "ldap3 classifier both unknown lgpl gnu-v3 gnu-v3-alone long "
        "classifier-family comma no-gnu lgpl-alone or-gpl chinese wide-digit "
        "v3-3 list list-family v2 commercial see none gpl-too two family "
        "gpl-long closed "
    ).split(),
)
def test_every_licence_the_metadata_states_is_the_lgpl(
    tmp_path: Path, route: str, field: str, classifier: str, is_lgpl: bool
) -> None:
    keys = [f'license = {{text = "{field}"}}\n'] * bool(field)
    keys += [f'classifiers = ["{classifier}"]\n'] * bool(classifier)
    headers = [f"License: {field}\n"] * bool(field)
    each = classifier.split('", "') if classifier else []
    headers += [f"Classifier: {one}\n" for one in each]
    found = said(
        ROUTES[route](tmp_path, Sources("".join(keys), "".join(headers), _BOTH))
    )
    assert any(one.startswith("GPL-3.0") for one in found.declared) is not is_lgpl
    is_alone = [one.startswith("LGPL-3.0") for one in found.concluded] == [True]
    assert is_alone is is_lgpl


def test_a_copyright_line_above_the_gpl_text_is_no_term(tmp_path: Path) -> None:
    text = b"Copyright (C) 2020 Ann Example\n\n" + GPL3_TEXT
    sources = _stated("LGPL-3.0-only", {**_BOTH, "COPYING.txt": text})
    assert said(ROUTES["directory"](tmp_path, sources)).concluded == ["LGPL-3.0-only"]


@pytest.mark.parametrize(
    ("stated", "files"),
    [
        ("LGPL-3.0-only", {"COPYING": GPL3_TEXT}),
        ("LGPL-2.1-only", {"COPYING.LESSER": LGPL_TEXT, "COPYING": GPL3_TEXT}),
        ("MIT", {"LICENSE": MIT_TEXT, "COPYING": GPL3_TEXT}),
        ("MIT", _BOTH),
        ("LGPL-3.0-only OR MIT", _BOTH),
        ("LGPL-3.0-only", {**_BOTH, "COPYING.txt": _changed(GPL3_TEXT)}),
        ("LGPL-3.0-only", {**_BOTH, "COPYING.LESSER.txt": _changed(LGPL3_TEXT)}),
        # a notice above the text is of the package
        ("LGPL-3.0-only", {**_BOTH, "COPYING.txt": _LATER + GPL3_TEXT}),
        ("LGPL-3.0-only", {**_BOTH, "COPYING.txt": _TERM + GPL3_TEXT}),
        ("LGPL-3.0-only", {**_BOTH, "COPYING.txt": GPL3_TEXT + b"\n" + _TERM}),
        # LicenseID tells no place in HTML, so not what is beside the text
        ("LGPL-3.0-only", {**_BOTH, "COPYING.txt": _HTML % GPL3_TEXT}),
        ("LGPL-3.0-only", {**_BOTH, "COPYING.txt": b"GPL-3.0\n"}),
        ("LGPL-3.0-only", {**_BOTH, "COPYING.LESSER.txt": b"LGPL-3.0\n"}),
        ("LGPL-3.0-only", {**_BOTH, "COPYING.LESSER.txt": _NOTICE}),
    ],
    ids=(
        "no-lgpl lgpl-2 mit mit-both choice gpl-changed lgpl-changed notice term "
        "term-below html id lgpl-id lgpl-notice"
    ).split(),
)
def test_any_other_pair_stays_a_difference(
    tmp_path: Path,
    stated: str,
    files: dict[str, bytes],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES["directory"](tmp_path, _stated(stated, files)))
    assert found.concluded == []
    assert _lines(caplog, "holds the GPL-3.0 text") == []


@pytest.mark.parametrize("is_said", [False, True], ids=["default", "verbose"])
def test_a_dependency_has_the_line_with_verbose_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    is_said: bool,
    caplog: pytest.LogCaptureFixture,
) -> None:
    files = {f"licenses/{name}": text for name, text in _BOTH.items()}
    root = installed.install(tmp_path / "site", "License: LGPL v3\n", files)
    monkeypatch.syspath_prepend(str(root))
    with caplog.at_level(logging.INFO, logger="pitloom"), detail_lines(is_said):
        graph = installed.library_graph(tmp_path, read_files=True)
    found = said(graph, installed.package_id(graph))
    assert [one.startswith("LGPL-3.0") for one in found.concluded] == [True]
    assert len(_lines(caplog, "holds the GPL-3.0 text")) == is_said
