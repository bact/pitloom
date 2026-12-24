# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence of an sdist's ``PKG-INFO`` beside the one its archived
``pyproject.toml`` states: ``PKG-INFO`` first, the manifest filling in, a
difference recorded.

See also: tests/extract/project/test_sdist_license.py (the licence files of
an sdist).
"""

from __future__ import annotations

import functools
import logging
from pathlib import Path

import pytest
from licenseid import LicenseDetector

from pitloom.core.field_conflict import conflict_candidates
from pitloom.core.project import ProjectMetadata
from pitloom.extract import _license_text_match
from pitloom.extract._license_root import read_root_licences
from tests._code_records import coded
from tests._licence_route_readers import META, PROJECT, read_archive
from tests._root_licence import MIT_TEXT

pytestmark = pytest.mark.platform

_TROVE = "License :: OSI Approved :: "
_AT = "Source: sdist PKG-INFO"
_MANIFEST = "Source: pyproject.toml | File: demo-1.0.tar.gz"


def _read(
    tmp: Path, headers: str, table: str, files: dict[str, bytes] | None = None
) -> ProjectMetadata:
    return read_archive(tmp, META + headers.encode(), files or {}, PROJECT + table)


def _concluded(metadata: ProjectMetadata) -> str | None:
    concluded = read_root_licences(metadata).concluded
    return None if concluded is None else concluded.value


@pytest.mark.parametrize(
    ("headers", "table", "licence", "source"),
    [
        ("", 'license = "MIT"\n', "MIT", _MANIFEST),
        ("License: UNKNOWN\n", 'license = "MIT"\n', "MIT", _MANIFEST),
        ("License: UNKNOWN\n", 'license = {text = "UNKNOWN"}\n', "UNKNOWN", _AT),
        ("License: MIT\n", "", "MIT", _AT),
        ("License: MIT\n", 'license = {text = "UNKNOWN"}\n', "MIT", _AT),
        (
            "",
            f'classifiers = ["{_TROVE}MIT License"]\n',
            "MIT License",
            _MANIFEST,
        ),
        # The table's own placeholder is passed over for its classifier.
        (
            "",
            f'license = {{text = "UNKNOWN"}}\nclassifiers = ["{_TROVE}MIT License"]\n',
            "MIT License",
            _MANIFEST,
        ),
    ],
    ids=[
        "absent",
        "placeholder",
        "both-placeholders",
        "manifest-silent",
        "manifest-placeholder",
        "classifier",
        "placeholder-and-classifier",
    ],
)
def test_the_manifest_fills_in(
    tmp_path: Path,
    headers: str,
    table: str,
    licence: str,
    source: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        metadata = _read(tmp_path, headers, table)
    assert metadata.license_name == licence
    assert metadata.provenance["license"].startswith(source)
    assert not metadata.field_conflicts
    assert "metadata-conflict" not in [code for code, _ in coded(caplog)]


def test_a_difference_keeps_pkg_info_and_is_recorded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        metadata = _read(
            tmp_path, "License-Expression: MIT\n", 'license = "Apache-2.0"\n'
        )
    assert metadata.license_name == "MIT"
    assert metadata.provenance["license"].startswith(_AT)
    ((code, message),) = coded(caplog)
    assert code == "metadata-conflict"
    assert message.endswith(
        "demo-1.0.tar.gz: license: PKG-INFO and pyproject.toml disagree; kept 'MIT' "
        "of PKG-INFO, dropped 'Apache-2.0' of pyproject.toml"
    )
    assert list(metadata.field_conflicts) == ["license"]
    # The first source is declared; the record made lists both.
    found = read_root_licences(metadata)
    assert [licence.value for licence in found.declared] == ["MIT"]
    assert found.concluded is None
    assert found.record is not None and len(found.record.candidates) == 2


@pytest.mark.parametrize(
    ("headers", "table", "concluded"),
    [
        ("License-Expression: MIT\n", 'license = "MIT"\n', "MIT"),
        ("License: MIT License\n", 'license = "MIT"\n', "MIT"),
        # The build wrote the text of the table, folded.
        (
            "License: My own\n        terms\n",
            'license = {text = "My own terms"}\n',
            None,
        ),
        # One leaves the variant open, the other states it.
        ("License: GPLv3\n", 'license = "GPL-3.0-or-later"\n', "GPL-3.0-or-later"),
        # Several classifiers, one of them the field's: each is declared.
        (
            "License: ISC\n",
            f'classifiers = ["{_TROVE}MIT License", "{_TROVE}ISC License (ISCL)"]\n',
            None,
        ),
        ("License: ISC\n", f'classifiers = ["{_TROVE[:-4]}"]\n', "ISC"),
    ],
    ids=[
        "same",
        "list-name",
        "folded-text",
        "variant",
        "several-classifiers",
        "classifier-of-no-licence",
    ],
)
def test_what_does_not_differ_is_no_conflict(
    tmp_path: Path,
    headers: str,
    table: str,
    concluded: str | None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        metadata = _read(tmp_path, headers, table)
        assert _concluded(metadata) == concluded
    assert not metadata.field_conflicts
    assert "metadata-conflict" not in [code for code, _ in coded(caplog)]


def test_a_file_table_is_read_from_the_archive(tmp_path: Path) -> None:
    """Its text is the licence file's: one source, filled in when
    ``PKG-INFO`` states none."""
    table = 'license = {file = "LICENSE"}\n'
    metadata = _read(tmp_path, "", table, {"LICENSE": MIT_TEXT})
    assert metadata.license_name == "MIT"
    assert metadata.provenance["license"].startswith(_MANIFEST)
    found = read_root_licences(metadata)
    assert [licence.value for licence in found.declared] == ["MIT"]
    assert found.concluded is not None
    assert "sole-statement" in found.concluded.entry


def test_a_family_takes_the_member_the_other_names(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """As two sources of a directory do: the member, no conflict."""
    headers = f"Classifier: {_TROVE}BSD License\n"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        metadata = _read(tmp_path, headers, 'license = "BSD-3-Clause"\n')
    assert metadata.license_name == "BSD-3-Clause"
    assert metadata.provenance["license"].startswith(_MANIFEST)
    assert not metadata.field_conflicts
    assert [c for c, _ in coded(caplog)] == ["license-ambiguous/family"]


def test_a_text_that_was_not_read_is_no_difference(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """With no LicenseID database, the ``file`` table's text says nothing
    against ``PKG-INFO``'s id."""
    real = functools.partial(LicenseDetector, db_path=str(tmp_path / "none.db"))
    monkeypatch.setattr(_license_text_match, "LicenseDetector", real)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        metadata = _read(
            tmp_path,
            "License: Apache-2.0\n",
            'license = {file = "LICENSE"}\n',
            {"LICENSE": MIT_TEXT},
        )
        assert _concluded(metadata) == "Apache-2.0"
    assert metadata.license_name == "Apache-2.0"
    assert not metadata.field_conflicts
    assert "metadata-conflict" not in [code for code, _ in coded(caplog)]


@pytest.mark.parametrize(("header", "text"), [("MIT", "Own"), ("see LICENSE", "MIT")])
def test_a_value_that_names_none_is_no_difference(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, header: str, text: str
) -> None:
    """The other's licence is declared, whichever names one."""
    table = f'license = {{text = "{text}"}}\n'
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        metadata = _read(tmp_path, f"License: {header}\n", table)
    assert not coded(caplog) and not metadata.field_conflicts
    found = read_root_licences(metadata)
    assert [licence.value for licence in found.declared] == ["MIT"]
    assert _concluded(metadata) == "MIT"


@pytest.mark.parametrize(
    ("header", "text"), [("Terms A", "Terms B"), ("MIT OR Foo", "MIT")]
)
def test_values_that_cannot_be_compared_are_a_difference(
    tmp_path: Path, header: str, text: str
) -> None:
    """Two that name none, compared when the licence is read, and a broken
    expression."""
    table = f'license = {{text = "{text}"}}\n'
    metadata = _read(tmp_path, f"License: {header}\n", table)
    record = read_root_licences(metadata).record
    assert record is not None and len(record.candidates) == 2
    assert metadata.license_name == header


def test_a_placeholder_of_pkg_info_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _read(tmp_path, "License: UNKNOWN\n", 'license = "MIT"\n')
    where = tmp_path / "demo-1.0.tar.gz"
    assert [m for c, m in coded(caplog) if c == "metadata-no-effect/placeholder"] == [
        f"DIR={where}: license: stated as the placeholder 'UNKNOWN' in "
        "PKG-INFO, which states nothing; used MIT, read from pyproject.toml"
    ]


@pytest.mark.parametrize(
    ("headers", "table", "declared", "concluded", "conflict"),
    [
        (
            f"License: see LICENSE\nClassifier: {_TROVE}MIT License\n",
            'license = "Apache-2.0"\n',
            "Apache-2.0",
            "Apache-2.0",
            False,
        ),
        (
            "License: GPL-3.0\n"
            f"Classifier: {_TROVE}GNU General Public License v3 or later (GPLv3+)\n",
            'license = "GPL-3.0-only"\n',
            "GPL-3.0-only",
            "GPL-3.0-only",
            False,
        ),
        # The same beside free text, which does not replace them.
        (
            f"License: see LICENSE\nClassifier: {_TROVE}MIT License\n",
            'license = {text = "Apache-2.0"}\n',
            "MIT License",
            None,
            True,
        ),
        (
            "License: GPL-3.0\n"
            f"Classifier: {_TROVE}GNU General Public License v3 or later (GPLv3+)\n",
            'license = {text = "GPL-3.0-only"}\n',
            "GPL-3.0",
            None,
            True,
        ),
        (
            f"License: BSD\nClassifier: {_TROVE}BSD License\n",
            'license = "BSD-3-Clause"\n',
            "BSD-3-Clause",
            "BSD-3-Clause",
            False,
        ),
        (
            f"Classifier: {_TROVE}Apache Software License\n",
            'license = "MIT OR Apache-2.0"\n',
            "MIT OR Apache-2.0",
            "Apache-2.0 OR MIT",
            False,
        ),
        (
            f"Classifier: {_TROVE}BSD License\n",
            'license = "LicenseRef-Foo"\n',
            "LicenseRef-Foo",
            "LicenseRef-Foo",
            False,
        ),
        (
            f"License: see LICENSE\nClassifier: {_TROVE}BSD License\n",
            'license = "MIT"\n',
            "MIT",
            "MIT",
            False,
        ),
        (
            f"Classifier: {_TROVE}GNU Lesser General Public License v2 or later "
            "(LGPLv2+)\n",
            'license = "LGPL-2.1-or-later"\n',
            "LGPL-2.1-or-later",
            "LGPL-2.1-or-later",
            False,
        ),
    ],
    ids=[
        "expression-beside-a-classifier",
        "expression-beside-another-variant",
        "text-beside-a-classifier",
        "two-variants",
        "member-after-its-family",
        "choice-after-a-family",
        "unlisted-after-a-family",
        "expression-beside-a-family",
        "lgpl-2.1",
    ],
)
def test_every_two_statements_are_compared(
    tmp_path: Path,
    headers: str,
    table: str,
    declared: str,
    concluded: str | None,
    conflict: bool,
) -> None:
    metadata = _read(tmp_path, headers, table)
    found = read_root_licences(metadata)
    assert [licence.value for licence in found.declared] == [declared]
    assert (found.concluded and found.concluded.value) == concluded
    conflicts = metadata.field_conflicts.get("license", ())
    assert bool(conflicts) == conflict
    if conflicts:
        kept = next(iter(conflict_candidates(conflicts)))
        # ``GPL-3.0`` is no side: the two others differ on its variant.
        assert declared in (kept["value"], "GPL-3.0")


def test_a_licence_text_in_a_header_is_a_side(tmp_path: Path) -> None:
    """The record has the licence the text is, not the text."""
    text = MIT_TEXT.decode().strip().replace("\n", "\n        ")
    metadata = _read(tmp_path, f"License: {text}\n", 'license = "Apache-2.0"\n')
    record = read_root_licences(metadata).record
    assert record is not None
    assert [(c.claim.value, c.status) for c in record.candidates] == [
        ("MIT", "selected"),
        ("Apache-2.0", "passed-over"),
    ]
