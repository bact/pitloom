# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence entry of each project route, as literal strings: a
``pyproject.toml`` (``[project]`` and ``[tool.poetry]``), the Hatchling
hook, an sdist (its ``PKG-INFO``, else its ``pyproject.toml``), a wheel
and a metadata folder; one case per boundary of each.

Only the public readers are called (``tests/_licence_route_readers.py``),
so a string that differs is
a writer that drifted.

See also: ``test_licence_route_claims.py`` (the claims behind the
strings) and ``tests/assemble/test_licence_entry_strings.py`` (the other
writers).
"""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path

import pytest

from pitloom.core.project import ProjectMetadata
from pitloom.extract._license_root import read_root_licences
from pitloom.messages import CodedValueError
from tests import _licence_route_readers as routes
from tests._claim_entries import claim_entry
from tests._licence_route_readers import (
    CLASSIFIER,
    META,
    MIT,
    NOT_UTF8,
    POETRY,
    PROJECT,
    SEVERAL,
    Files,
    Stated,
)

# Every case reads files, archives or a directory written here.
pytestmark = pytest.mark.platform

_SDIST = "demo-1.0.tar.gz"
_MANIFEST = "pyproject.toml | Kind: manifest"
_BACKEND = "Hatchling build backend | Kind: build-backend"
_HATCHLING = f"Tool: hatchling {version('hatchling')}"
_FILE = claim_entry("LICENSE | Kind: package-file", matched=True)
_IN_SDIST = claim_entry("LICENSE | Kind: package-file", None, _SDIST, matched=True)
_NOTHING: Stated = (None, None, None, None)
_LICENSE: Files = {"LICENSE": MIT}
_TABLE = 'license = {file = "LICENSE"}\n'
_WITH = "GPL-2.0-only WITH Classpath-exception-2.0"
_AND_OR = "MIT AND (Apache-2.0 OR BSD-3-Clause)"

#: A conclusion: its value and its rule; ``None`` when none is concluded.
Concluded = tuple[str, str] | None


def _sole(value: str) -> Concluded:
    return (value, "sole-statement")


def _assert_read(
    metadata: ProjectMetadata,
    name: str | None,
    entry: str | None,
    file: str | None,
    concluded: Concluded,
) -> None:
    """*metadata* states *name* with *entry*, and its main package declares
    it, then the ``LICENSE`` file's MIT when that is a second licence (its
    entry *file*), and concludes *concluded*; two declared licences here
    always disagree."""
    assert routes.stated(metadata) == (name, entry, None, None)
    declared = [] if name is None else [(name, entry)]
    declared += [] if file is None else [("MIT", file)]
    root = read_root_licences(metadata)
    assert [(x.value, x.entry) for x in root.declared] == declared
    expected = None
    if concluded is not None:
        value, rule = concluded
        expected = (
            value,
            "Asserter: sbom-tool | Method: synthesized | Basis: inferred"
            f" | Rule: {rule} | Value: {value}",
        )
    found = root.concluded
    assert (None if found is None else (found.value, found.entry)) == expected
    # a file of several texts, the stated one's among them, names another too
    several = concluded == _sole("Apache-2.0")
    assert (root.record is not None) == (file is not None or several)


#: ``[project]`` cases: the table's lines, the files beside it, the
#: licence and its key below ``project`` (:data:`_FILE`: the licence file
#: itself), whether that file is a second licence, and the conclusion.
_Case = tuple[str, Files, str | None, str | None, bool, Concluded]
_PROJECT_CASES: dict[str, _Case] = {
    "id": ('license = "MIT"\n', {}, "MIT", "license", False, _sole("MIT")),
    "with": (
        f'license = "{_WITH}"\n',
        {},
        _WITH,
        "license",
        False,
        _sole(_WITH),
    ),
    "and-or": (
        f'license = "{_AND_OR}"\n',
        {},
        _AND_OR,
        "license",
        False,
        _sole(_AND_OR),
    ),
    "deprecated": (
        'license = "GPL-2.0"\n',
        {},
        "GPL-2.0",
        "license",
        False,
        ("GPL-2.0-only", "variant-default"),
    ),
    "absent": ("", {}, None, None, False, None),
    "text": (
        'license = {text = "My own terms"}\n',
        {},
        "My own terms",
        "license.text",
        False,
        None,
    ),
    "placeholder": (
        'license = {text = "UNKNOWN"}\n',
        {},
        "UNKNOWN",
        "license.text",
        False,
        None,
    ),
    # A placeholder is not a claim: the classifier is read.
    "placeholder-classifier": (
        'license = {text = "UNKNOWN"}\n' + CLASSIFIER,
        {},
        "MIT License",
        "classifiers",
        False,
        _sole("MIT"),
    ),
    "classifier": (
        CLASSIFIER,
        {},
        "MIT License",
        "classifiers",
        False,
        _sole("MIT"),
    ),
    "file-table": (
        _TABLE,
        _LICENSE,
        "MIT",
        "license.file",
        False,
        _sole("MIT"),
    ),
    "id-and-file": (
        'license = "Apache-2.0"\n',
        _LICENSE,
        "Apache-2.0",
        "license",
        True,
        None,
    ),
    # The text of the stated licence among several: the file agrees, and no
    # licence is declared from it.
    "id-and-several-texts": (
        'license = "Apache-2.0"\n',
        {"LICENSE": SEVERAL},
        "Apache-2.0",
        "license",
        False,
        _sole("Apache-2.0"),
    ),
    "id-and-file-not-utf8": (
        'license = "Apache-2.0"\n',
        {"LICENSE": NOT_UTF8},
        "Apache-2.0",
        "license",
        True,
        None,
    ),
    "file-alone": ("", _LICENSE, "MIT", _FILE, False, _sole("MIT")),
    "several-texts-alone": ("", {"LICENSE": SEVERAL}, None, None, False, None),
}
_PROJECT_IDS = list(_PROJECT_CASES)


def _assert_case(
    metadata: ProjectMetadata,
    case: str,
    file: str,
    source: str = _MANIFEST,
    container: str | None = None,
    tool: str | None = None,
) -> None:
    """:func:`_assert_read` of *case*, for one route."""
    _, _, name, key, second, concluded = _PROJECT_CASES[case]
    entry = file if key == _FILE else None
    if key is not None and entry is None:
        # the one table whose text LicenseID matched
        entry = claim_entry(
            source,
            f"project.{key}",
            container,
            how=tool or "",
            matched=key == "license.file",
        )
    _assert_read(metadata, name, entry, file if second else None, concluded)


@pytest.mark.parametrize("case", _PROJECT_IDS)
def test_a_pyproject_table(tmp_path: Path, case: str) -> None:
    lines, files = _PROJECT_CASES[case][:2]
    found = routes.read_pyproject(tmp_path, PROJECT + lines, files)
    _assert_case(found, case, _FILE)


@pytest.mark.parametrize("case", _PROJECT_IDS)
def test_the_hatchling_hook(tmp_path: Path, case: str) -> None:
    lines, files = _PROJECT_CASES[case][:2]
    found = routes.read_hook(tmp_path, PROJECT + lines, files)
    _assert_case(found, case, _FILE, _BACKEND, tool=_HATCHLING)


@pytest.mark.parametrize("case", _PROJECT_IDS)
def test_the_pyproject_of_an_sdist_with_no_pkg_info(tmp_path: Path, case: str) -> None:
    lines, files = _PROJECT_CASES[case][:2]
    found = routes.read_archive(tmp_path, None, files, PROJECT + lines)
    _assert_case(found, case, _IN_SDIST, container=_SDIST)


def test_an_empty_text_table_is_declared_in_a_file_only(tmp_path: Path) -> None:
    """``{text = ""}`` states no licence: the field is named where the
    manifest file is read, and not by the hook."""
    body = PROJECT + 'license = {text = ""}\n'
    entry = claim_entry(_MANIFEST, "project.license")
    for name, read in (("file", routes.from_pyproject), ("hook", routes.from_hook)):
        (tmp_path / name).mkdir()
        found = read(tmp_path / name, body, {})
        assert found == (None, entry if name == "file" else None, None, None)
    inside = claim_entry(_MANIFEST, "project.license", _SDIST)
    assert routes.from_sdist(tmp_path, None, {}, body) == (None, inside, None, None)


def test_a_file_table_of_several_texts_is_the_text_itself(tmp_path: Path) -> None:
    """The back-end read the file as the licence's text: no id is matched
    in it, and the file gives no second opinion."""
    body, files = PROJECT + _TABLE, {"LICENSE": SEVERAL}
    key = "project.license.file"
    for name, read, entry in (
        ("file", routes.from_pyproject, claim_entry(_MANIFEST, key)),
        ("hook", routes.from_hook, claim_entry(_BACKEND, key, how=_HATCHLING)),
    ):
        (tmp_path / name).mkdir()
        licence, *rest = read(tmp_path / name, body, files)
        assert licence is not None
        assert licence.startswith("The MIT License") and "Apache License" in licence
        assert rest == [entry, None, None]


def test_a_file_table_that_is_not_utf8(tmp_path: Path) -> None:
    """The back-end that reads the file refuses it; the archive reader
    reads it and matches."""
    body, files = PROJECT + _TABLE, {"LICENSE": NOT_UTF8}
    with pytest.raises(CodedValueError, match="not valid"):
        routes.from_pyproject(tmp_path, body, files)
    _assert_read(
        routes.read_archive(tmp_path, None, files, body),
        "MIT",
        claim_entry(_MANIFEST, "project.license.file", _SDIST, matched=True),
        None,
        _sole("MIT"),
    )


def test_a_file_table_whose_file_is_missing_from_an_sdist(tmp_path: Path) -> None:
    found = routes.from_sdist(tmp_path, None, {}, PROJECT + _TABLE)
    assert found == (
        None,
        claim_entry(_MANIFEST, "project.license", _SDIST),
        None,
        None,
    )


_POETRY_KEY = claim_entry(_MANIFEST, "tool.poetry.license")


@pytest.mark.parametrize(
    ("lines", "files", "name", "second", "concluded"),
    [
        ('license = "MIT"\n', {}, "MIT", False, _sole("MIT")),
        (f'license = "{_WITH}"\n', {}, _WITH, False, _sole(_WITH)),
        (f'license = "{_AND_OR}"\n', {}, _AND_OR, False, _sole(_AND_OR)),
        (
            'license = "GPL-2.0"\n',
            {},
            "GPL-2.0",
            False,
            ("GPL-2.0-only", "variant-default"),
        ),
        ('license = "UNKNOWN"\n', {}, "UNKNOWN", False, None),
        ('license = "  "\n', {}, None, False, None),
        ('license = ""\n', {}, None, False, None),
        ("", {}, None, False, None),
        ('license = "Apache-2.0"\n', _LICENSE, "Apache-2.0", True, None),
        (
            'license = "Apache-2.0"\n',
            {"LICENSE": SEVERAL},
            "Apache-2.0",
            False,
            _sole("Apache-2.0"),
        ),
        ('license = "Apache-2.0"\n', {"LICENSE": NOT_UTF8}, "Apache-2.0", True, None),
    ],
    ids=[
        "id",
        "with",
        "and-or",
        "deprecated",
        "placeholder",
        "blank",
        "empty",
        "absent",
        "id-and-file",
        "id-and-several-texts",
        "id-and-file-not-utf8",
    ],
)
def test_a_poetry_table(
    tmp_path: Path,
    lines: str,
    files: Files,
    name: str | None,
    second: bool,
    concluded: Concluded,
) -> None:
    _assert_read(
        routes.read_pyproject(tmp_path, POETRY + lines, files),
        name,
        None if name is None else _POETRY_KEY,
        _FILE if second else None,
        concluded,
    )
    # An sdist's own manifest is read for [project] only.
    assert routes.from_sdist(tmp_path, None, {}, POETRY + lines) == _NOTHING


#: Core Metadata cases: the headers after ``Version``, and the licence
#: with the header the claim names.
_CORE_CASES: dict[str, tuple[bytes, tuple[str | None, str | None]]] = {
    "none": (b"", (None, None)),
    "expression": (b"License-Expression: MIT\n", ("MIT", "License-Expression")),
    "expression-with": (
        f"License-Expression: {_WITH}\n".encode(),
        (_WITH, "License-Expression"),
    ),
    "expression-and-or": (
        f"License-Expression: {_AND_OR}\n".encode(),
        (_AND_OR, "License-Expression"),
    ),
    # A placeholder is not a claim: the next header is read.
    "expression-placeholder": (
        b"License-Expression: UNKNOWN\nLicense: MIT\n",
        ("MIT", "License"),
    ),
    "license": (b"License: Apache2\n", ("Apache2", "License")),
    "license-deprecated": (b"License: GPL-2.0\n", ("GPL-2.0", "License")),
    "license-placeholder": (b"License: UNKNOWN\n", ("UNKNOWN", "License")),
    "placeholder-classifier": (
        b"License: UNKNOWN\nClassifier: License :: OSI Approved :: MIT License\n",
        ("MIT License", "Classifier"),
    ),
    "classifier": (
        b"Classifier: License :: OSI Approved :: MIT License\n",
        ("MIT License", "Classifier"),
    ),
    "folded": (
        b"License: My own terms\n        on two lines\n",
        ("My own terms\non two lines", "License"),
    ),
}
_CORE_IDS = list(_CORE_CASES)
#: A header that is present and blank: declared, with no value.
_BLANK = {"expression-empty": b"License-Expression:\n", "license-empty": b"License:\n"}


def _core(case: str, file: str, container: str) -> tuple[bytes, Stated]:
    headers, (licence, header) = _CORE_CASES[case]
    source = f"{file} | Kind: core-metadata"
    entry = claim_entry(source, header, container) if header else None
    return META + headers, (licence, entry, None, None)


@pytest.mark.parametrize("case", _CORE_IDS)
def test_the_pkg_info_of_an_sdist(tmp_path: Path, case: str) -> None:
    pkg_info, expected = _core(case, "PKG-INFO", _SDIST)
    assert routes.from_sdist(tmp_path, pkg_info, {}) == expected
    # The manifest beside PKG-INFO only fills in a licence it lacks or
    # states as a placeholder.
    if case in ("none", "license-placeholder"):
        expected = (
            "0BSD",
            claim_entry(_MANIFEST, "project.license", _SDIST),
            None,
            None,
        )
    beside = routes.from_sdist(tmp_path, pkg_info, {}, PROJECT + 'license = "0BSD"\n')
    assert beside == expected


@pytest.mark.parametrize("case", _CORE_IDS)
def test_the_metadata_of_a_wheel(tmp_path: Path, case: str) -> None:
    metadata, expected = _core(case, "METADATA", "demo-1.0-py3-none-any.whl")
    assert routes.from_wheel(tmp_path, metadata, {}) == expected


@pytest.mark.parametrize("case", _CORE_IDS)
def test_the_pkg_info_of_a_metadata_folder(tmp_path: Path, case: str) -> None:
    pkg_info, expected = _core(case, "PKG-INFO", "demo.egg-info")
    assert routes.from_installed(tmp_path, pkg_info) == expected


@pytest.mark.parametrize("headers", _BLANK.values(), ids=list(_BLANK))
def test_a_blank_header_is_declared_by_a_metadata_folder_only(
    tmp_path: Path, headers: bytes
) -> None:
    """Present and blank is "no value", not absent: the folder's reader
    records the field as declared; the archive readers record nothing."""
    assert routes.from_sdist(tmp_path, META + headers, {}) == _NOTHING
    assert routes.from_wheel(tmp_path, META + headers, {}) == _NOTHING
    assert routes.from_installed(tmp_path, META + headers) == (
        None,
        claim_entry("PKG-INFO | Kind: core-metadata", None, "demo.egg-info"),
        None,
        None,
    )


@pytest.mark.parametrize(
    ("headers", "files", "name", "second", "concluded"),
    [
        (
            b"License-Expression: Apache-2.0\nLicense-File: LICENSE\n",
            _LICENSE,
            "Apache-2.0",
            True,
            None,
        ),
        (b"License-File: LICENSE\n", _LICENSE, "MIT", False, _sole("MIT")),
        (b"License-File: LICENSE\n", {"LICENSE": SEVERAL}, None, False, None),
        (
            b"License-File: LICENSE\n",
            {"LICENSE": NOT_UTF8},
            "MIT",
            False,
            _sole("MIT"),
        ),
    ],
    ids=["stated-and-file", "file-alone", "several-texts", "file-not-utf8"],
)
def test_the_licence_file_of_an_sdist(
    tmp_path: Path,
    headers: bytes,
    files: Files,
    name: str | None,
    second: bool,
    concluded: Concluded,
) -> None:
    entry = None
    if name is not None:
        entry = (
            claim_entry("PKG-INFO | Kind: core-metadata", "License-Expression", _SDIST)
            if second
            else _IN_SDIST
        )
    _assert_read(
        routes.read_archive(tmp_path, META + headers, files),
        name,
        entry,
        _IN_SDIST if second else None,
        concluded,
    )
