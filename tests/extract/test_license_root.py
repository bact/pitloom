# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences of the main package from what its readers carry: which
statement declares, which steers the conclusion, which is passed over, and
what is said.

See also: tests/assemble/test_root_licences.py (the SBOM, on every route).
"""

from __future__ import annotations

import dataclasses
import functools
import logging
from pathlib import Path

import pytest
from licenseid import LicenseDetector, get_default_db_path

from pitloom.assemble.spdx3._license_package_claims import with_licence_claims
from pitloom.core import claim as cm
from pitloom.core.claim.entry import entry_claims
from pitloom.core.claim_entry import claims_entry
from pitloom.core.internal_error import InternalError
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract import _license_text_match, _license_words
from pitloom.extract._license_detect import license_candidates_from_members
from pitloom.extract._license_entries import file_origin
from pitloom.extract._license_root import (
    CONCLUDED_KEY,
    RootLicences,
    read_root_licences,
)
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_value_beside import names_another_licence
from pitloom.extract.project import read_project
from tests._claim_entries import file_entry, words_entry
from tests._code_records import coded
from tests._root_licence import APACHE_TEXT, MIT_TEXT, Sources, write_project

pytestmark = pytest.mark.platform

_GPL3 = "License :: OSI Approved :: GNU General Public License v3"
_NAMES_NONE = "metadata-no-effect/no-license-named"


def _metadata(tmp: Path, table: str, **files: bytes) -> ProjectMetadata:
    named = {name.replace("_", "."): data for name, data in files.items()}
    return read_project(write_project(tmp / "demo", Sources(table, "", named)))[0]


def _root(tmp: Path, table: str, **files: bytes) -> RootLicences:
    return read_root_licences(_metadata(tmp, table, **files))


def _values(found: RootLicences) -> tuple[list[str], str | None]:
    concluded = found.concluded
    declared = [licence.value.strip() for licence in found.declared]
    return declared, None if concluded is None else concluded.value


@pytest.mark.parametrize(
    ("table", "files", "declared", "concluded"),
    [
        # The variant another key of the manifest states is not guessed.
        (
            f'license = {{text = "GPL-3.0"}}\n'
            f'classifiers = ["{_GPL3} or later (GPLv3+)"]',
            {},
            ["GPL-3.0"],
            "GPL-3.0-or-later",
        ),
        # "License :: Other/Proprietary License" names none.
        (
            'license = {text = "MIT"}\nclassifiers = '
            '["License :: Other/Proprietary License"]',
            {},
            ["MIT"],
            "MIT",
        ),
        # Another licence's classifier is a difference, not a variant.
        (
            'license = {text = "GPL-3.0"}\nclassifiers = '
            '["License :: OSI Approved :: MIT License"]',
            {},
            ["GPL-3.0"],
            None,
        ),
        # So is another family's.
        (
            'license = {text = "GPL-3.0"}\nclassifiers = '
            '["License :: OSI Approved :: BSD License"]',
            {},
            ["GPL-3.0"],
            None,
        ),
        # A variant one of several classifiers states is not guessed.
        (
            f'license = {{text = "GPL-3.0"}}\nclassifiers = ["{_GPL3} (GPLv3)", '
            f'"{_GPL3} or later (GPLv3+)"]',
            {},
            ["GPL-3.0"],
            "GPL-3.0-or-later",
        ),
        # A classifier that names no licence says nothing of the variant.
        (
            'license = {text = "GPL-3.0"}\nclassifiers = ["License :: OSI Approved"]',
            {},
            ["GPL-3.0"],
            "GPL-3.0-only",
        ),
        # A file's own variant wins over the classifier's silence.
        ('license = "MIT"', {"LICENSE": b"NONE\n"}, ["MIT", "NONE"], None),
        ("", {"LICENSE": b"UNKNOWN\n"}, ["UNKNOWN"], None),
        ("", {"LICENSE": b"Proprietary\n"}, ["Proprietary"], None),
        (
            'license = {text = "Own"}',
            {"LICENSE": b"Commercial\n"},
            ["Own", "Commercial"],
            None,
        ),
        # A bare Proprietary is a claim, which a text naming none gives way to.
        (
            'license = {text = "Own"}',
            {"LICENSE": b"Proprietary\n"},
            ["Proprietary"],
            None,
        ),
        (
            'license = {text = "Own"}',
            {"LICENSE": b"UNKNOWN\n"},
            ["Own"],
            None,
        ),
        # No licence at all contradicts a family of licences.
        (
            'license = {text = "BSD License"}',
            {"LICENSE": b"NONE\n"},
            ["BSD License", "NONE"],
            None,
        ),
        # A family beside a value naming none: declared, nothing concluded.
        (
            'license = {text = "BSD License"}',
            {"LICENSE": b"Commercial\n"},
            ["BSD License"],
            None,
        ),
    ],
    ids=[
        "classifier-variant",
        "classifier-of-none",
        "classifier-of-another",
        "classifier-of-a-family",
        "several-classifiers",
        "classifier-of-none",
        "file-none",
        "file-placeholder",
        "file-names-none",
        "both-name-none",
        "names-none-and-proprietary",
        "names-none-and-placeholder",
        "family-and-none",
        "family-and-names-none",
    ],
)
def test_what_is_declared_and_concluded(
    tmp_path: Path,
    table: str,
    files: dict[str, bytes],
    declared: list[str],
    concluded: str | None,
) -> None:
    assert _values(_root(tmp_path, table + "\n", **files)) == (declared, concluded)


def test_a_value_naming_no_licence_is_said_once_when_passed_over(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The line names the file, the value and the licence declared instead;
    alone, the value is declared and nothing is said."""
    alone = _metadata(tmp_path / "a", 'license = {text = "In house"}\n')
    beside = _metadata(
        tmp_path / "b", 'license = {text = "In house"}\n', LICENSE=b"MIT\n"
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _values(read_root_licences(alone)) == (["In house"], None)
        assert _NAMES_NONE not in [code for code, _ in coded(caplog)]
        for _ in range(2):
            assert _values(read_root_licences(beside)) == (["MIT"], "MIT")
    assert [m for c, m in coded(caplog) if c == _NAMES_NONE] == [
        "FILE=pyproject.toml: license: 'In house' names no SPDX licence; "
        "passed over for MIT"
    ]


def test_no_database_leaves_a_text_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A text that cannot be read is no statement: the stated licence alone
    is concluded, and a text alone declares nothing."""
    real = functools.partial(LicenseDetector, db_path=str(tmp_path / "none.db"))
    monkeypatch.setattr(_license_text_match, "LicenseDetector", real)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        stated = _root(tmp_path / "a", 'license = "Apache-2.0"\n', LICENSE=MIT_TEXT)
        silent = _root(tmp_path / "b", "", LICENSE=MIT_TEXT)
    assert _values(stated) == (["Apache-2.0"], "Apache-2.0")
    assert stated.concluded is not None and stated.record is None
    assert "| Rule: sole-statement |" in stated.concluded.entry
    (outcome,) = silent.outcomes
    assert (outcome.outcome, outcome.reason) == ("failed", "tool-missing")
    assert silent == RootLicences(outcomes=(outcome,))
    assert stated.outcomes == (outcome,)


def test_a_file_of_several_texts_ends_the_conclusion(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Said once; a later file still declares its licence."""
    if not Path(get_default_db_path()).exists():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    several = MIT_TEXT + b"\n\n" + APACHE_TEXT
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = _root(tmp_path, "", COPYING=several, codemeta_json=b'{"license":"MIT"}')
    assert _values(found) == (["MIT"], None)
    assert [c for c, _ in coded(caplog)].count("license-ambiguous/several-texts") == 1


_NOTICE = (
    b"Copyright 2020 A Person\n\n"
    b'Licensed under the Apache License, Version 2.0 (the "License");\n'
    b"you may not use this file except in compliance with the License.\n"
    b"Parts of this work were written by others, under other terms.\n"
)


@pytest.mark.parametrize(
    ("codemeta", "said"),
    [(b"{}", 1), (b'{"license":"MIT"}', 1), (b'{"license":"Apache-2.0"}', 0)],
    ids=["alone", "beside-another", "beside-the-same"],
)
def test_a_partial_notice_is_said_unless_its_licence_is_concluded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, codemeta: bytes, said: int
) -> None:
    """It declares nothing either way."""
    if not Path(get_default_db_path()).exists():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = _root(tmp_path, "", LICENSE=_NOTICE, codemeta_json=codemeta)
    assert "LICENSE" not in str(found.declared)
    assert [c for c, _ in coded(caplog)].count("license-ambiguous/notice") == said


def test_a_callers_licence_is_the_callers_claim() -> None:
    found = read_root_licences(ProjectMetadata(name="p", license_name="GPLv2"))
    assert _values(found) == (["GPLv2"], "GPL-2.0-only")
    entry = found.declared[0].entry
    assert "Asserter: sbom-author" in entry
    assert entry.startswith("Source: test_license_root.py") or "Kind: caller" in entry


def test_an_entry_replaces_only_its_own_key() -> None:
    held = {"license": words_entry("license", "told"), "name": file_entry("b")}
    assert with_licence_claims(held, RootLicences()) == {"name": held["name"]}
    found = read_root_licences(
        ProjectMetadata(name="p", license_name="MIT", provenance=dict(held))
    )
    recorded = with_licence_claims({**held, CONCLUDED_KEY: file_entry("c")}, found)
    assert set(recorded) == {"license", "name"}
    assert recorded["name"] == held["name"]
    entry = recorded["license"]
    assert isinstance(entry, cm.ClaimText)
    claims = entry_claims(entry) or ()
    assert [(c.asserter, c.value, c.note) for c in claims] == [
        ("sbom-author", "MIT", "told"),
        ("sbom-tool", "MIT", None),
    ]
    assert set(held) == {"license", "name"}  # not changed in place


def test_only_a_conclusion_may_have_no_source() -> None:
    concluded = cm.Claim(
        field="license_concluded",
        asserter=cm.SBOM_TOOL,
        method=cm.SYNTHESIZED,
        basis=cm.INFERRED,
        rule="sole-statement",
        value="MIT",
    )
    assert "Rule: sole-statement" in claims_entry(concluded)
    for unruled in (
        dataclasses.replace(concluded, rule=None),
        cm.Claim(field="license", asserter=cm.ORIGINATOR, basis=cm.DECLARED),
    ):
        with pytest.raises(InternalError, match="source|rule"):
            claims_entry(unruled)


def test_a_blank_statement_says_nothing() -> None:
    blank = StatedLicence(" ", file_origin("LICENSE").ref)
    metadata = ProjectMetadata(name="p", stated_licences=(blank,))
    assert read_root_licences(metadata) == RootLicences()


def test_a_callers_licence_text_is_the_callers_statement() -> None:
    """A claim that something is declared holds no match."""
    text = MIT_TEXT.decode()
    found = read_root_licences(ProjectMetadata(name="p", license_name=text))
    assert [licence.value for licence in found.declared] == ["MIT"]
    assert "Asserter: sbom-author" in found.declared[0].entry
    assert "licenseid" not in found.declared[0].entry


def test_with_no_database_a_word_is_not_told_from_a_licence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The list of licences is LicenseID's: ``GPL`` is then passed over."""
    first = read_statement("GPL", StatementSource("a"))
    second = read_statement("MIT", StatementSource("b"))
    assert first is not None and second is not None
    assert names_another_licence(first, [second])
    assert not names_another_licence(first, [])
    assert not names_another_licence(second, [first])
    monkeypatch.setattr(_license_words, "ask_detector", lambda *_, **__: None)
    assert not names_another_licence(first, [second])


def _statement(value: str) -> LicenseStatement:
    found = read_statement(value, StatementSource("a"))
    assert found is not None
    return found


@pytest.mark.parametrize(
    ("value", "beside", "another"),
    [
        ("GPLv3 / commercial", "MIT", True),
        ("GPLv3 / commercial", "GPL-3.0-only", True),
        ("Apache2/MIT", "MIT", True),
        ("GNU General Public License", "MIT", True),
        ("GNU General Public Licence", "GPL-2.0-only", False),
        ("Mozilla Public License", "MIT", True),
        ("SSPL", "MIT", True),
        ("sspl", "MIT", False),
        ("PSF", "PSF-2.0", False),
        ("Python", "PSF-2.0", False),
        ("ZPL", "Zope Public License", False),
        ("MIT/X11", "MIT", False),
        ("X11 terms", "ISC", True),
        ("MIT (see LICENSE)", "MIT", False),
        ("MIT, see https://acme.example/LICENSE.txt.", "MIT", False),
        ("MIT, see https://acme.example/terms", "MIT", True),
        # words that no name of the licence it names has
        ("MIT non-commercial", "MIT", True),
        ("MIT non-commercial", "MIT License", True),
        ("Acme License", "MIT", False),
        ("any use", "MIT", False),
        ("Proprietary", "MIT", False),
        # a value read once respelled, beside words it does not read
        ("GNU GPLv3+", "GNU General Public License", False),
        ("GNU GPLv3+", "Mozilla Public License", True),
    ],
)
def test_a_value_that_names_another_licence(
    value: str, beside: str, another: bool
) -> None:
    assert names_another_licence(_statement(value), [_statement(beside)]) is another


_BSD = "License :: OSI Approved :: BSD License"
_MPL_MIT = (
    'License :: OSI Approved :: MIT License", "License :: OSI Approved :: '
    "Mozilla Public License 2.0 (MPL 2.0)"
)
_LGPL2 = (
    "License :: OSI Approved :: GNU Lesser General Public License v2 or later (LGPLv2+)"
)


@pytest.mark.parametrize(
    ("licence", "classifier", "concluded"),
    [
        ("BSD-3-Clause AND MIT", _BSD, "BSD-3-Clause AND MIT"),
        ("LicenseRef-Foo", _BSD, "LicenseRef-Foo"),
        # The trove list has no LGPL 2.1.
        ("LGPL-2.1-or-later", _LGPL2, "LGPL-2.1-or-later"),
        ("LGPL-2.1", _LGPL2, "LGPL-2.1-or-later"),
        ("LGPL-3.0-or-later", _LGPL2, None),
    ],
    ids=[
        "family-of-a-term",
        "unlisted",
        "lgpl-2.1",
        "lgpl-2.1-open",
        "lgpl-3",
    ],
)
def test_what_a_classifier_can_say(
    tmp_path: Path, licence: str, classifier: str, concluded: str | None
) -> None:
    table = f'license = {{text = "{licence}"}}\nclassifiers = ["{classifier}"]\n'
    found = read_root_licences(_metadata(tmp_path, table))
    assert (found.concluded and found.concluded.value) == concluded
    # another family than that of an id not on the SPDX list is passed over
    unlisted = licence == "LicenseRef-Foo"
    assert (found.record is None) == (concluded is not None and not unlisted)


def test_a_value_several_classifiers_cover_gives_way(tmp_path: Path) -> None:
    """``AND`` or ``OR`` is not told: each classifier is declared, and the
    value, which names no other licence, is no conflict."""
    text = "MPLv2.0, MIT Licences"
    table = f'license = {{text = "{text}"}}\nclassifiers = ["{_MPL_MIT}"]\n'
    found = read_root_licences(_metadata(tmp_path, table))
    declared = [licence.value for licence in found.declared]
    assert declared == ["MIT License", "Mozilla Public License 2.0 (MPL 2.0)"]
    assert found.concluded is None and found.record is None


def test_a_value_of_another_source_that_names_none_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    table = (
        'license = {text = "MIT"}\n'
        'classifiers = ["License :: Other/Proprietary License"]\n'
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read_root_licences(_metadata(tmp_path, table))
    assert [m for c, m in coded(caplog) if c == _NAMES_NONE] == [
        "FILE=pyproject.toml: license: 'Other/Proprietary License' names no "
        "SPDX licence; passed over for MIT"
    ]


@pytest.mark.parametrize("caller", ["GPL", "MIT OR Foo"])
def test_a_callers_conclusion_that_is_no_one_licence_conflicts(caller: str) -> None:
    metadata = ProjectMetadata(name="p", license_name="MIT", license_concluded=caller)
    found = read_root_licences(metadata)
    assert found.record is not None
    assert found.concluded is not None and found.concluded.value == caller


@pytest.mark.parametrize(
    ("text", "licence"),
    [
        ("license: MIT # c", "MIT"),
        ("license: MIT OR ISC", None),
        ("license: [MIT, 'ISC']", "MIT OR ISC"),
        (
            'license: # c\n  # d\n  - GPL-3.0-only # e\n\n  - "MIT"',
            "GPL-3.0-only OR MIT",
        ),
        ("license:\r\n- MIT\r\n- MIT\r\ntitle: x\r\n- ISC", "MIT"),
        ("license:\n- MIT\n--- # x\n", "MIT"),
        ("license:\ntitle: x\n", None),
        ("license:\n  MIT\n", "MIT"),
        ("license: [MIT,\n  ISC] # c\ntitle: x\n", "MIT OR ISC"),
        ("license:\n  [MIT, ISC]\n", "MIT OR ISC"),
        ("license: null\n", None),
        ("title: x\n", None),
    ],
    ids=[
        "comment",
        "expression",
        "flow",
        "gaps",
        "crlf",
        "end",
        "empty",
        "next-line",
        "open-flow",
        "next-flow",
        "null",
        "absent",
    ],
)
def test_the_licence_of_a_citation_file(text: str, licence: str | None) -> None:
    found = license_candidates_from_members({"CITATION.cff": text.encode()})
    assert [c.value for c in found] == ([] if licence is None else [licence])
