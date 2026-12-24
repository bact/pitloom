# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence of the main package where its metadata spells or splits one
licence in ways LicenseID does not read, one ``pyproject.toml`` each.

See also: ``tests/extract/test_license_root.py`` (the rules) and
``tests/extract/project/test_sdist_manifest_licence.py`` (two sources).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.field_conflict import conflict_candidates
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._core_metadata import folder_metadata_source
from pitloom.extract._license import license_from_candidates
from pitloom.extract._license_compare import differing, source_licences
from pitloom.extract._license_detect import license_candidates_from_members
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
from pitloom.extract._license_root import RootLicences, read_root_licences
from pitloom.extract.project import read_project
from tests._code_records import coded
from tests._root_licence import LGPL3_TEXT, Sources, write_project

pytestmark = pytest.mark.platform

_GPL2 = "GNU General Public License v2 (GPLv2)"
_GPL3 = "GNU General Public License v3 (GPLv3)"
_LGPL2 = "GNU Lesser General Public License v2 or later (LGPLv2+)"
_LGPL3 = "GNU Lesser General Public License v3 (LGPLv3)"
_AGPL3 = "GNU Affero General Public License v3"
_MIT = "MIT License"
_BSD = "BSD License"
_APACHE = "Apache Software License"
_PSF = "Python Software Foundation License"


def _root(
    tmp: Path, table: str, classifiers: list[str], files: dict[str, bytes]
) -> RootLicences:
    trove = [f"License :: OSI Approved :: {name}" for name in classifiers]
    sources = Sources(f"{table}classifiers = {trove}\n", "", files)
    return read_root_licences(read_project(write_project(tmp / "demo", sources))[0])


@pytest.mark.parametrize(
    ("licence", "classifiers", "concluded", "conflict"),
    [
        ("GNU GPL v3", [_GPL2], None, True),
        ("GNU GPL v3", [_GPL3], "GPL-3.0-only", False),
        ("GPL version 3 or later", ["GPL-3.0"], "GPL-3.0-or-later", False),
        ("GNU Lesser GPL v3", [_LGPL3], "LGPL-3.0-only", False),
        ("GNU Lesser GPL v3", [_GPL3], None, True),
        ("GNU Affero GPL v3", [_AGPL3], "AGPL-3.0-only", False),
        ("GNU LGPLv3", [_LGPL2], None, True),
        ("GPLv2 or later with a special exception", [_GPL2], None, True),
        ("terms of GPL version 3", [_GPL2], None, True),
        ("terms of GPL version 2", [_GPL2], "GPL-2.0-only", False),
        ("MIT License, Copyright (c) 2017 NASA", [_MIT], "MIT", False),
        ("MIT (c) 2015 Intel", [_MIT], "MIT", False),
        ("(c) 2015 Me, GPL", [_MIT], None, True),
        ("PSF license, GPL compatible", [_PSF], None, False),
        ("MIT or BSD", [_MIT, _BSD], None, False),
        ("dual licensed under MIT or Apache 2.0", [_MIT, _APACHE], None, False),
        ("MIT or GPL", [_MIT, _BSD], None, True),
        ("MIT or BSD", [_MIT], None, True),
    ],
)
def test_a_spelling_beside_classifiers(
    tmp_path: Path,
    licence: str,
    classifiers: list[str],
    concluded: str | None,
    conflict: bool,
) -> None:
    files = {}
    if classifiers == ["GPL-3.0"]:
        classifiers, files = [], {"CITATION.cff": b"license: GPL-3.0\n"}
    text = f'license = {{text = "{licence}"}}\n'
    found = _root(tmp_path, text, classifiers, files)
    assert (found.concluded and found.concluded.value) == concluded
    assert bool(found.metadata_conflicts) == conflict


@pytest.mark.parametrize(
    ("classifier", "files", "concluded"),
    [
        (_LGPL2, {"CITATION.cff": b"license: LGPL-2.1\n"}, "LGPL-2.1-or-later"),
        (_LGPL3, {"LICENSE": LGPL3_TEXT}, "LGPL-3.0-only"),
    ],
    ids=["2.1", "3"],
)
def test_an_lgpl_classifier_beside_a_file(
    tmp_path: Path, classifier: str, files: dict[str, bytes], concluded: str
) -> None:
    """The trove list has no LGPL 2.1: version 2 is all a project can say."""
    found = _root(tmp_path, "", [classifier], files)
    assert found.concluded is not None and not found.conflict
    assert found.concluded.value == concluded


def test_a_conflicting_value_is_not_also_said_to_be_passed_over(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _root(tmp_path, 'license = {text = "GPL"}\n', [_MIT], {})
    assert [code for code, _ in coded(caplog)] == ["metadata-conflict"]


def test_a_source_that_says_nothing_is_no_side() -> None:
    """A category alone (``License :: OSI Approved``) states no licence."""
    first, second = (
        StatedLicence(text, folder_metadata_source("METADATA", folder).at("License"))
        for text, folder in (("MIT", "a"), (("License :: OSI Approved",), "b"))
    )
    assert differing(source_licences([first]), source_licences([second])) is None
    metadata = ProjectMetadata(name="p", stated_licences=(first, second))
    metadata.license_name = "MIT"
    metadata.provenance["license"] = stated_licence_entry(LicenceOrigin(first.source))
    found = read_root_licences(metadata)
    assert [licence.value for licence in found.declared] == ["MIT"]
    assert found.concluded is not None and not found.metadata_conflicts


def test_a_placeholder_file_answers_only_when_no_other_file_does() -> None:
    weak = {"CITATION.cff": b"license: NOASSERTION\n"}
    other = {"codemeta.json": b'{"license": "MIT"}'}
    answers = [
        license_from_candidates(license_candidates_from_members(members))
        for members in (weak, weak | other)
    ]
    assert [answer and answer[0] for answer in answers] == ["NOASSERTION", "MIT"]


def test_a_conflict_that_cannot_be_joined_is_kept_apart(tmp_path: Path) -> None:
    """A value too long for a claim has a record without one: a second
    licence that differs from it has its own."""
    long = "ISC OR " * 70 + "ISC"
    (tmp_path / "setup.cfg").write_text(
        f"[metadata]\nname = demo\nversion = 1.0\nlicense = {long}\nclassifiers =\n"
        "    License :: OSI Approved :: MIT License\n",
        encoding="utf-8",
    )
    (tmp_path / "demo.egg-info").mkdir()
    (tmp_path / "demo.egg-info" / "PKG-INFO").write_text(
        "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nLicense: Zlib\n",
        encoding="utf-8",
    )
    metadata = read_project(tmp_path)[0]
    held = read_root_licences(metadata).conflicts_in(metadata)
    values = {c["value"] for c in conflict_candidates(held.field_conflicts["license"])}
    assert values == {"ISC", "MIT License", "Zlib"}
