# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Licence detection on real licence files, with and without the licence
the package states: near-variants of a listed licence, a licence behind its
copyright notice, one text under two ids, several texts in one file.

See also: ``tests/fixtures/license-texts/README.md`` (where each file comes
from), :mod:`tests.assemble.test_license_detection` (the rules, mocked).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from pitloom._embed_overlay import add_project_licences
from pitloom.core.project import ProjectMetadata
from pitloom.extract._license import (
    apply_in_package_license_files,
    license_from_candidates,
    stated_text_agrees,
)
from pitloom.extract._license_detect import LicenseCandidate
from pitloom.extract._license_entries import file_origin
from pitloom.extract._license_root import read_root_licences
from pitloom.extract._license_rules import SINGLE_TEXT, STATED_AGREES, TEXT_VARIANT
from pitloom.extract._license_text_match import (
    LicenseTextReading,
    detect_license_from_text,
    read_license_text,
)
from pitloom.extract.project.sdist import read_sdist
from pitloom.extract.remote._hub_files import HubFiles
from pitloom.extract.remote.huggingface_fetch import _detect_license_from_hf_files
from tests.fixtures.real_world import (
    REAL_WORLD_ROOT,
    load_expected,
    requests_license_bytes,
)

_CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "license-texts"
_EXPECTED = json.loads((_CORPUS / "expected.json").read_text(encoding="utf-8"))

pytestmark = pytest.mark.usefixtures("licenseid_db_path")


def _family(license_id: str) -> str:
    """*license_id* without its ``-only``/``-or-later`` suffix."""
    return re.sub(r"-(?:only|or-later)$", "", license_id)


@pytest.mark.parametrize("name", sorted(_EXPECTED))
def test_a_real_licence_file_gives_its_licence_or_none(name: str) -> None:
    """Stated, the package's own licence; unstated, that licence (or its
    ``-only``/``-or-later`` sibling) or no detection (a tie), never
    another licence."""
    case = _EXPECTED[name]
    text = (_CORPUS / name).read_bytes().decode("utf-8")
    assert detect_license_from_text(text, stated=case["license"]) == case["stated"]
    assert detect_license_from_text(text) == case["unstated"]
    assert case["stated"] == case["license"]
    assert case["unstated"] is None or _family(case["unstated"]) == _family(
        case["license"]
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("MIT", "MIT"),
        ("MIT OR Apache-2.0", "Apache-2.0 OR MIT"),
        ("MIT/Apache-2.0", None),
        ("MIT, ISC", None),
        ("Apache-2.0 / MIT", None),
    ],
    ids=["one-id", "expression", "slash", "comma", "spaced-slash"],
)
def test_a_tag_value_is_read_whole_or_not_at_all(
    value: str, expected: str | None
) -> None:
    """``SPDX-License-Identifier: MIT/Apache-2.0`` is not an expression:
    it is not detected as its first id."""
    text = f"# {'x' * 100}\nSPDX-License-Identifier: {value}\n"
    assert detect_license_from_text(text) == expected


@pytest.mark.parametrize(
    "fixture", ["setuptools/pyyaml-6.0.3", "setuptools/requests-2.34.2"]
)
def test_an_sdist_concludes_its_own_licence(fixture: str) -> None:
    """PyYAML's MIT ``LICENSE`` starts with two notice lines; requests'
    is a verbatim Apache 2.0. Both conclude the licence the project
    states."""
    project = REAL_WORLD_ROOT / fixture
    expected = load_expected(project)
    metadata = read_sdist(project / expected["sdist_filename"], read_config=False)
    found = read_root_licences(metadata.metadata)
    assert found.concluded is not None
    assert found.concluded.value == expected["license"]
    assert metadata.metadata.license_concluded is None


@pytest.mark.parametrize(
    ("name", "stated", "expected"),
    [
        ("pylint-4.1.1-LICENSE", "GPL-2.0+", "GPL-2.0-or-later"),
        ("astroid-4.3.2-LICENSE", "LGPL-2.1+", "LGPL-2.1-or-later"),
    ],
)
def test_a_stated_deprecated_id_concludes_its_successor(
    name: str, stated: str, expected: str
) -> None:
    """Not the ``-only`` the text alone ranks first: that would conflict
    with the declared licence."""
    text = (_CORPUS / name).read_bytes().decode("utf-8")
    assert detect_license_from_text(text, stated=stated) == expected


@pytest.mark.parametrize(
    ("name", "stated"),
    [
        ("RapidFuzz-3.14.5-LICENSE", "JSON"),
        ("RapidFuzz-3.14.5-LICENSE", "Xnet"),
        ("RapidFuzz-3.14.5-LICENSE", "FSL-1.1-MIT"),
        ("pydantic-2.13.5-LICENSE", "JSON"),
        ("iniconfig-2.3.0-LICENSE", "FSL-1.1-MIT"),
        ("iniconfig-2.3.0-LICENSE", "FSL-1.1-MIT OR MIT"),
        ("pytest-9.1.1-LICENSE", "FSL-1.1-MIT"),
        ("attrs-26.1.0-LICENSE", "MIT-advertising"),
    ],
)
def test_a_stated_near_variant_does_not_beat_a_verbatim_text(
    name: str, stated: str
) -> None:
    """A verbatim MIT text ranks MIT first: a declared near-variant is
    ranked below it, so the concluded licence stays MIT and the mismatch
    stays visible."""
    text = (_CORPUS / name).read_bytes().decode("utf-8")
    assert detect_license_from_text(text, stated=stated) == "MIT"


#: One sentence of the MIT grant: every licence holding it scores 1.
_GRANT_SENTENCE = (
    "Permission is hereby granted, free of charge, to any person obtaining a"
    " copy of this software and associated documentation files"
)


@pytest.mark.parametrize("stated", [None, "MIT", "X11", "ICU", "JSON", "MIT-0"])
def test_a_sentence_of_a_licence_is_not_the_stated_licence(stated: str | None) -> None:
    """A fragment of many licences' texts: the stated one does not win, and a
    ``License`` header holding only it does not agree with a file's MIT."""
    # several texts ranked first: a tie, no notice
    assert read_license_text(_GRANT_SENTENCE, stated=stated) == LicenseTextReading(None)
    assert not stated_text_agrees(_GRANT_SENTENCE, "MIT", hint=stated)


_COPYRIGHT = "Copyright (c) 2020 Example Author\n\n"
#: A copyright line and one notice or sentence: each a fragment of the text
#: LicenseID ranks first (coverage under 0.8).
_NOTICES = {
    "mpl": (
        "This Source Code Form is subject to the terms of the Mozilla Public"
        " License, v. 2.0. If a copy of the MPL was not distributed with this"
        " file, You can obtain one at http://mozilla.org/MPL/2.0/."
    ),
    "lgpl": _COPYRIGHT
    + "This library is free software; you can redistribute it and/or modify it"
    " under the terms of the GNU Lesser General Public License as published by"
    " the Free Software Foundation; either version 2.1 of the License, or (at"
    " your option) any later version.",
    "mit-grant": _COPYRIGHT
    + "Permission is hereby granted, free of charge, to any person obtaining a"
    ' copy of this software and associated documentation files (the "Software"),'
    " to deal in the Software without restriction.",
    "mit-warranty": _COPYRIGHT
    + 'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS'
    " OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF"
    " MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.",
    "gpl3": _COPYRIGHT
    + "This program is free software: you can redistribute it and/or modify it"
    " under the terms of the GNU General Public License as published by the"
    " Free Software Foundation, either version 3 of the License, or (at your"
    " option) any later version.",
    "isc": _COPYRIGHT
    + "Permission to use, copy, modify, and/or distribute this software for any"
    " purpose with or without fee is hereby granted, provided that the above"
    " copyright notice and this permission notice appear in all copies.",
    "apache": _COPYRIGHT
    + 'Licensed under the Apache License, Version 2.0 (the "License");\n'
    "you may not use this file except in compliance with the License.\n"
    "You may obtain a copy of the License at\n\n"
    "    http://www.apache.org/licenses/LICENSE-2.0\n\n"
    "Unless required by applicable law or agreed to in writing, software\n"
    'distributed under the License is distributed on an "AS IS" BASIS,\n'
    "WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.\n"
    "See the License for the specific language governing permissions and\n"
    "limitations under the License.\n",
}
_MPL_TWIN = "MPL-2.0-no-copyleft-exception"


#: The licence each notice reads as, ranked first: what the ``INFO:`` names
#: when nothing stated agrees with it.
_READS_AS = {
    "apache": "Apache-2.0",
    "gpl3": "GPL-3.0-or-later",
    "isc": "pkgconf",
    "lgpl": "LGPL-2.1-or-later",
    "mit-grant": "MIT-0",
    "mit-warranty": "HPND-sell-variant-MIT-disclaimer-rev",
    "mpl": "MPL-2.0",
}
_LGPL_LATER = "LGPL-2.1-or-later"


@pytest.mark.parametrize(
    ("notice", "stated", "expected"),
    [
        *((name, None, None) for name in sorted(_NOTICES)),
        ("mpl", _MPL_TWIN, _MPL_TWIN),  # one text, two ids: the stated twin
        # "or later" stated in the notice: its own variant, not the stated twin
        ("lgpl", "LGPL-2.1-only", _LGPL_LATER),
        ("lgpl", _LGPL_LATER, _LGPL_LATER),
        ("gpl3", "GPL-3.0-or-later", "GPL-3.0-or-later"),
        ("gpl3", "GPL-3.0-only", "GPL-3.0-or-later"),
        ("apache", "Apache-2.0", "Apache-2.0"),
        ("apache", "Apache License 2.0", "Apache-2.0"),  # its List name
        ("apache", "MIT", None),
        # MIT-0 and an HPND variant rank first: no agreement, never another id
        ("mit-grant", "MIT", None),
        ("mit-warranty", "MIT", None),
        ("isc", "ISC", None),  # pkgconf ranks first
    ],
    ids=[
        *(f"{name}-unstated" for name in sorted(_NOTICES)),
        "mpl-twin",
        "lgpl-only",
        "lgpl-or-later",
        "gpl3",
        "gpl3-only",
        "apache",
        "apache-name",
        "apache-other",
        "mit-grant",
        "mit-warranty",
        "isc",
    ],
)
def test_a_notice_is_its_licence_only_when_stated(
    notice: str, stated: str | None, expected: str | None
) -> None:
    """A fragment ranked first gives a licence only when the stated id is its
    id or shares its text, its own variant when it states one; with nothing
    that agrees stated, none, and the reading names the licence it reads as
    (the ``INFO:`` line)."""
    reading = read_license_text(_NOTICES[notice], stated=stated)
    told = None if expected else _READS_AS[notice]
    # a stated twin the notice's own variant overrides: text-variant
    overridden = stated in ("LGPL-2.1-only", "GPL-3.0-only")
    rule = (TEXT_VARIANT if overridden else STATED_AGREES) if expected else None
    assert reading == LicenseTextReading(expected, notice=told, rule=rule)


def test_a_verbatim_apache_text_with_nothing_stated_is_apache() -> None:
    """requests' verbatim Apache 2.0 ``LICENSE`` gives ``Apache-2.0`` with no
    licence stated (a dependency whose metadata names none, rfc8785's)."""
    text = requests_license_bytes().decode("utf-8")
    assert read_license_text(text) == LicenseTextReading("Apache-2.0", rule=SINGLE_TEXT)


def test_embed_wheel_concludes_the_stated_licence(tmp_path: Path) -> None:
    """``embed-wheel --project-dir`` passes the wheel's declared licence:
    requests' verbatim Apache 2.0 concludes ``Apache-2.0``."""
    (tmp_path / "LICENSE").write_bytes(requests_license_bytes())
    metadata = ProjectMetadata(name="requests", version="2.34.2")
    metadata.license_name = "Apache-2.0"
    add_project_licences(metadata, tmp_path)
    found = read_root_licences(metadata)
    assert [licence.value for licence in found.declared] == ["Apache-2.0"] * 2
    assert found.concluded is not None and found.concluded.value == "Apache-2.0"
    assert metadata.license_concluded is None


_TWO = ("Apache-2.0", "MIT")
_DATEUTIL = ("Apache-2.0", "BSD-3-Clause")


@pytest.mark.parametrize(
    ("name", "stated", "held"),
    [
        # BSD-3-Clause, BSD-3-Clause-Open-MPI and a bundled library's GPL-3.0
        (
            "numpy-2.5.5-LICENSE",
            "BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0",
            ("BSD-3-Clause", "BSD-3-Clause-Open-MPI", "GPL-3.0-only"),
        ),
        # typeshed's Apache-2.0, then the MIT text of some of its parts
        ("types-setuptools-84.2.0.20261122-LICENSE", "Apache-2.0", _TWO),
        # an Apache 2.0 notice ranked first, then the whole BSD-3-Clause
        ("python-dateutil-4.0.0-LICENSE", "Apache-2.0", _DATEUTIL),
        ("python-dateutil-4.0.0-LICENSE", "BSD-3-Clause", _DATEUTIL),
    ],
    ids=["numpy", "typeshed", "dateutil-notice-stated", "dateutil-text-stated"],
)
def test_a_file_of_several_licence_texts_gives_no_licence(
    name: str, stated: str, held: tuple[str, ...]
) -> None:
    """Its top match is one of its texts (Apache-2.0 for typeshed's), or
    LicenseID gives no match (numpy's), stated or not: no
    detection, said as several texts."""
    text = (_CORPUS / name).read_bytes().decode("utf-8")
    several = LicenseTextReading(None, several=held)
    assert read_license_text(text) == several
    assert read_license_text(text, stated=stated) == several


#: Apache-2.0 then MIT, each matched; numpy's three texts, none matched.
_SEVERAL_FILES = (
    "types-setuptools-84.2.0.20261122-LICENSE",
    "numpy-2.5.5-LICENSE",
)
_SEVERAL_IDS = ("matched", "unmatched")
_MIT_FILE = "RapidFuzz-3.14.5-LICENSE"
_CODEMETA = "codemeta.json"


@pytest.mark.parametrize("several", _SEVERAL_FILES, ids=_SEVERAL_IDS)
@pytest.mark.parametrize(
    ("first", "expected"),
    [
        # a later file names only one licence of the several: not read
        (True, None),
        (False, "MIT"),  # the first decides
    ],
    ids=["several-first", "several-second"],
)
def test_a_file_of_several_licence_texts_ends_the_search(
    several: str, first: bool, expected: str | None
) -> None:
    files = (several, _MIT_FILE) if first else (_MIT_FILE, several)
    candidates = [
        LicenseCandidate(
            (_CORPUS / name).read_bytes().decode("utf-8"), file_origin(name), name
        )
        for name in files
    ]
    found = license_from_candidates(candidates, stated="Apache-2.0")
    assert (found[0] if found else None) == expected


def test_a_stated_id_before_a_file_of_several_texts_still_wins() -> None:
    """``CITATION.cff`` and ``codemeta.json`` come before the licence files."""
    text = (_CORPUS / _SEVERAL_FILES[0]).read_bytes().decode("utf-8")
    found = license_from_candidates(
        [
            LicenseCandidate(
                "Apache-2.0", file_origin("codemeta.json"), "codemeta.json"
            ),
            LicenseCandidate(text, file_origin("LICENSE"), "LICENSE"),
        ]
    )
    assert found == ("Apache-2.0", "Source: codemeta.json | Rule: stated-in-file")


def _several_then_mit(several: str) -> dict[str, str]:
    """``LICENSE`` of several texts, then a ``COPYING`` of MIT alone."""
    return {"LICENSE": several, "COPYING": _MIT_FILE}


@pytest.mark.parametrize("several", _SEVERAL_FILES, ids=_SEVERAL_IDS)
@pytest.mark.parametrize(
    ("stated", "name", "declared"),
    [("Apache-2.0", "Apache-2.0", ["Apache-2.0", "MIT"]), (None, "MIT", ["MIT"])],
    ids=["stated", "silent"],
)
def test_a_project_concludes_no_licence_beside_a_file_of_several_texts(
    several: str, stated: str | None, name: str, declared: list[str]
) -> None:
    """``COPYING``'s ``MIT`` is declared, but with ``LICENSE`` holding several
    licences none is concluded."""
    metadata = ProjectMetadata(name="p", version="1")
    metadata.license_name = stated
    members = {
        k: (_CORPUS / v).read_bytes() for k, v in _several_then_mit(several).items()
    }
    apply_in_package_license_files(metadata, members, project="p")
    assert (metadata.license_name, metadata.license_concluded) == (name, None)
    found = read_root_licences(metadata)
    assert [licence.value for licence in found.declared] == declared
    assert (found.concluded, found.conflict) == (None, stated is not None)


@pytest.mark.platform  # licence files written and read back
@pytest.mark.parametrize("several", _SEVERAL_FILES, ids=_SEVERAL_IDS)
def test_a_hub_repository_gives_no_licence_from_a_file_after_several_texts(
    tmp_path: Path, several: str
) -> None:
    files = _several_then_mit(several)
    for name, fixture in files.items():
        (tmp_path / name).write_bytes((_CORPUS / fixture).read_bytes())
    hub = create_autospec(HubFiles, instance=True)
    hub.asks_hub = True
    hub.read.side_effect = lambda _model, name, **_kw: tmp_path / name
    found = _detect_license_from_hf_files(hub, "o/m", license_files=list(files))
    assert found == (None, None)
    assert hub.read.call_count == 1


_TEXT_FIELD = "Source: pyproject.toml | Field: project.license.text"


@pytest.mark.parametrize(
    ("stated", "declared", "concluded"),
    [
        (_NOTICES["apache"], ["Apache-2.0", "Apache-2.0"], "Apache-2.0"),
        ("Apache License 2.0", ["Apache License 2.0", "Apache-2.0"], "Apache-2.0"),
        (_NOTICES["mpl"], ["MPL-2.0", "Apache-2.0"], None),
    ],
    ids=["notice", "name", "other-notice"],
)
def test_a_stated_licence_is_declared_beside_the_files(
    stated: str, declared: list[str], concluded: str | None
) -> None:
    """A stated notice declares its licence beside the one the project's own
    ``LICENSE`` holds whole; they are concluded only when they agree. The
    metadata keeps the stated text."""
    metadata = ProjectMetadata(name="p", version="1")
    metadata.license_name = stated
    metadata.provenance["license"] = _TEXT_FIELD
    apply_in_package_license_files(
        metadata, {"LICENSE": requests_license_bytes()}, project="p"
    )
    assert (metadata.license_name, metadata.license_concluded) == (stated, None)
    assert metadata.provenance["license"] == _TEXT_FIELD
    found = read_root_licences(metadata)
    assert [licence.value for licence in found.declared] == declared
    assert (found.concluded and found.concluded.value) == concluded
    assert found.conflict is (concluded is None)
    if found.concluded is not None:
        assert "Rule: statements-agree" in found.concluded.entry


_MIT = (_CORPUS / "attrs-26.1.0-LICENSE").read_text(encoding="utf-8")
_LGPL3 = (_CORPUS / "fickling-0.1.13-LICENSE").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("text", "detected", "hint", "agrees"),
    [
        (_MIT, "MIT", None, True),
        (_MIT, "LGPL-3.0-only", None, False),
        # A verbatim LGPL 3 body: the classifier's licence breaks the tie.
        (_LGPL3, "LGPL-3.0-or-later", "LGPL-3.0-or-later", True),
        (_LGPL3, "LGPL-3.0-or-later", None, False),
        # A notice read alone names no licence: no agreement.
        (_NOTICES["apache"], "Apache-2.0", None, False),
        # A name too short to be a licence body is read as nothing.
        ("Apache Software License", "Apache-2.0", None, False),
    ],
    ids=[
        "same",
        "other",
        "hint-decides",
        "no-hint",
        "notice",
        "short-name",
    ],
)
def test_stated_text_agrees(
    text: str, detected: str, hint: str | None, agrees: bool
) -> None:
    assert stated_text_agrees(text, detected, hint=hint) is agrees
