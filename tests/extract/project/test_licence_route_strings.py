# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence entry of each project route, as literal strings: a
``pyproject.toml`` (``[project]`` and ``[tool.poetry]``), the Hatchling
hook, an sdist (its ``PKG-INFO``, else its ``pyproject.toml``), a wheel
and a metadata folder; one case per boundary of each.

Only the public readers are called (``tests/_licence_route_readers.py``),
so this module runs unchanged on the tree
before the writers made claims: a string that differs there, or here, is
a writer that drifted.

See also: ``test_licence_route_claims.py`` (the claims behind the
strings) and ``tests/assemble/test_licence_entry_strings.py`` (the other
writers).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.project import ProjectMetadata
from pitloom.extract._license_root import read_root_licences
from pitloom.messages import CodedValueError
from tests import _licence_route_readers as routes
from tests._licence_route_readers import (
    CLASSIFIER,
    META,
    MIT,
    NOT_UTF8,
    POETRY,
    PROJECT,
    SEVERAL,
    TOOL,
    Files,
    Stated,
)

# Every case reads files, archives or a directory written here.
pytestmark = pytest.mark.platform

_MATCHED = f"Method: licenseid_detection | {TOOL}"
_FILE = f"Source: LICENSE | {_MATCHED}"
_IN_SDIST = f"Source: LICENSE | File: demo-1.0.tar.gz | {_MATCHED}"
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
    # a file of several texts names a licence that is not the one stated
    several = name == "Apache-2.0" and concluded is None
    assert (root.record is not None) == (file is not None or several)


#: ``[project]`` cases: the table's lines, the files beside it, the
#: licence and its entry (``{key}`` is the source and key prefix of the
#: route, ``{file}`` the entry of the licence file), whether that file is
#: a second licence, and the conclusion.
_Case = tuple[str, Files, str | None, str | None, bool, Concluded]
_PROJECT_CASES: dict[str, _Case] = {
    "id": ('license = "MIT"\n', {}, "MIT", "{key}license", False, _sole("MIT")),
    "with": (
        f'license = "{_WITH}"\n',
        {},
        _WITH,
        "{key}license",
        False,
        _sole(_WITH),
    ),
    "and-or": (
        f'license = "{_AND_OR}"\n',
        {},
        _AND_OR,
        "{key}license",
        False,
        _sole(_AND_OR),
    ),
    "deprecated": (
        'license = "GPL-2.0"\n',
        {},
        "GPL-2.0",
        "{key}license",
        False,
        ("GPL-2.0-only", "variant-default"),
    ),
    "absent": ("", {}, None, None, False, None),
    "text": (
        'license = {text = "My own terms"}\n',
        {},
        "My own terms",
        "{key}license.text",
        False,
        None,
    ),
    "placeholder": (
        'license = {text = "UNKNOWN"}\n',
        {},
        "UNKNOWN",
        "{key}license.text",
        False,
        None,
    ),
    # A placeholder is not a claim: the classifier is read.
    "placeholder-classifier": (
        'license = {text = "UNKNOWN"}\n' + CLASSIFIER,
        {},
        "MIT License",
        "{key}classifiers",
        False,
        _sole("MIT"),
    ),
    "classifier": (
        CLASSIFIER,
        {},
        "MIT License",
        "{key}classifiers",
        False,
        _sole("MIT"),
    ),
    "file-table": (
        _TABLE,
        _LICENSE,
        "MIT",
        "{key}license | " + _MATCHED,
        False,
        _sole("MIT"),
    ),
    "id-and-file": (
        'license = "Apache-2.0"\n',
        _LICENSE,
        "Apache-2.0",
        "{key}license",
        True,
        None,
    ),
    # Several licence texts in the file: no licence from it, and nothing is
    # concluded while what it says is untold.
    "id-and-several-texts": (
        'license = "Apache-2.0"\n',
        {"LICENSE": SEVERAL},
        "Apache-2.0",
        "{key}license",
        False,
        None,
    ),
    "id-and-file-not-utf8": (
        'license = "Apache-2.0"\n',
        {"LICENSE": NOT_UTF8},
        "Apache-2.0",
        "{key}license",
        True,
        None,
    ),
    "file-alone": ("", _LICENSE, "MIT", "{file}", False, _sole("MIT")),
    "several-texts-alone": ("", {"LICENSE": SEVERAL}, None, None, False, None),
}
_PROJECT_IDS = list(_PROJECT_CASES)


def _assert_case(metadata: ProjectMetadata, case: str, key: str, file: str) -> None:
    """:func:`_assert_read` of *case*, for one route."""
    _, _, name, entry, second, concluded = _PROJECT_CASES[case]
    if entry is not None:
        entry = entry.format(key=key, file=file)
    _assert_read(metadata, name, entry, file if second else None, concluded)


@pytest.mark.parametrize("case", _PROJECT_IDS)
def test_a_pyproject_table(tmp_path: Path, case: str) -> None:
    lines, files = _PROJECT_CASES[case][:2]
    found = routes.read_pyproject(tmp_path, PROJECT + lines, files)
    _assert_case(found, case, "Source: pyproject.toml | Field: project.", _FILE)


@pytest.mark.parametrize("case", _PROJECT_IDS)
def test_the_hatchling_hook(tmp_path: Path, case: str) -> None:
    lines, files = _PROJECT_CASES[case][:2]
    found = routes.read_hook(tmp_path, PROJECT + lines, files)
    _assert_case(
        found, case, "Source: Hatchling build backend | Field: project.", _FILE
    )


@pytest.mark.parametrize("case", _PROJECT_IDS)
def test_the_pyproject_of_an_sdist_with_no_pkg_info(tmp_path: Path, case: str) -> None:
    lines, files = _PROJECT_CASES[case][:2]
    found = routes.read_archive(tmp_path, None, files, PROJECT + lines)
    _assert_case(found, case, "Source: pyproject.toml | Field: project.", _IN_SDIST)


def test_an_empty_text_table_is_declared_in_a_file_only(tmp_path: Path) -> None:
    """``{text = ""}`` states no licence: the field is named where the
    manifest file is read, and not by the hook."""
    body = PROJECT + 'license = {text = ""}\n'
    entry = "Source: pyproject.toml | Field: project.license"
    for name, read in (("file", routes.from_pyproject), ("hook", routes.from_hook)):
        (tmp_path / name).mkdir()
        found = read(tmp_path / name, body, {})
        assert found == (None, entry if name == "file" else None, None, None)
    assert routes.from_sdist(tmp_path, None, {}, body) == (None, entry, None, None)


def test_a_file_table_of_several_texts_is_the_text_itself(tmp_path: Path) -> None:
    """The back-end read the file as the licence's text: no id is matched
    in it, and the file gives no second opinion."""
    body, files = PROJECT + _TABLE, {"LICENSE": SEVERAL}
    for name, read, key in (
        ("file", routes.from_pyproject, "Source: pyproject.toml"),
        ("hook", routes.from_hook, "Source: Hatchling build backend"),
    ):
        (tmp_path / name).mkdir()
        licence, *rest = read(tmp_path / name, body, files)
        assert licence is not None
        assert licence.startswith("The MIT License") and "Apache License" in licence
        assert rest == [f"{key} | Field: project.license", None, None]


def test_a_file_table_that_is_not_utf8(tmp_path: Path) -> None:
    """The back-end that reads the file refuses it; the archive reader
    reads it and matches."""
    body, files = PROJECT + _TABLE, {"LICENSE": NOT_UTF8}
    with pytest.raises(CodedValueError, match="not valid"):
        routes.from_pyproject(tmp_path, body, files)
    _assert_read(
        routes.read_archive(tmp_path, None, files, body),
        "MIT",
        f"Source: pyproject.toml | Field: project.license | {_MATCHED}",
        None,
        _sole("MIT"),
    )


def test_a_file_table_whose_file_is_missing_from_an_sdist(tmp_path: Path) -> None:
    found = routes.from_sdist(tmp_path, None, {}, PROJECT + _TABLE)
    assert found == (
        None,
        "Source: pyproject.toml | Field: project.license",
        None,
        None,
    )


_POETRY_KEY = "Source: pyproject.toml | Field: tool.poetry.license"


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
            None,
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
#: with ``{at}`` for the entry of the file and ``{field}`` for the
#: classifier's key.
_CORE_CASES: dict[str, tuple[bytes, tuple[str | None, str | None]]] = {
    "none": (b"", (None, None)),
    "expression": (b"License-Expression: MIT\n", ("MIT", "{at}")),
    "expression-with": (f"License-Expression: {_WITH}\n".encode(), (_WITH, "{at}")),
    "expression-and-or": (
        f"License-Expression: {_AND_OR}\n".encode(),
        (_AND_OR, "{at}"),
    ),
    # A placeholder is not a claim: the next header is read.
    "expression-placeholder": (
        b"License-Expression: UNKNOWN\nLicense: MIT\n",
        ("MIT", "{at}"),
    ),
    "license": (b"License: Apache2\n", ("Apache2", "{at}")),
    "license-deprecated": (b"License: GPL-2.0\n", ("GPL-2.0", "{at}")),
    "license-placeholder": (b"License: UNKNOWN\n", ("UNKNOWN", "{at}")),
    "placeholder-classifier": (
        b"License: UNKNOWN\nClassifier: License :: OSI Approved :: MIT License\n",
        ("MIT License", "{at} | Field: Classifier"),
    ),
    "classifier": (
        b"Classifier: License :: OSI Approved :: MIT License\n",
        ("MIT License", "{at} | Field: Classifier"),
    ),
    "folded": (
        b"License: My own terms\n        on two lines\n",
        ("My own terms\non two lines", "{at}"),
    ),
}
_CORE_IDS = list(_CORE_CASES)
#: A header that is present and blank: declared, with no value.
_BLANK = {"expression-empty": b"License-Expression:\n", "license-empty": b"License:\n"}


def _core(case: str, at: str) -> tuple[bytes, Stated]:
    headers, (licence, entry) = _CORE_CASES[case]
    return META + headers, (
        licence,
        None if entry is None else entry.format(at=at),
        None,
        None,
    )


@pytest.mark.parametrize("case", _CORE_IDS)
def test_the_pkg_info_of_an_sdist(tmp_path: Path, case: str) -> None:
    pkg_info, expected = _core(case, "Source: sdist PKG-INFO | File: demo-1.0.tar.gz")
    assert routes.from_sdist(tmp_path, pkg_info, {}) == expected
    # The manifest beside PKG-INFO only fills in a licence it lacks or
    # states as a placeholder.
    if case in ("none", "license-placeholder"):
        expected = (
            "0BSD",
            "Source: pyproject.toml | File: demo-1.0.tar.gz | Field: project.license",
            None,
            None,
        )
    beside = routes.from_sdist(tmp_path, pkg_info, {}, PROJECT + 'license = "0BSD"\n')
    assert beside == expected


@pytest.mark.parametrize("case", _CORE_IDS)
def test_the_metadata_of_a_wheel(tmp_path: Path, case: str) -> None:
    metadata, expected = _core(
        case, "Source: wheel METADATA | File: demo-1.0-py3-none-any.whl"
    )
    assert routes.from_wheel(tmp_path, metadata, {}) == expected


@pytest.mark.parametrize("case", _CORE_IDS)
def test_the_pkg_info_of_a_metadata_folder(tmp_path: Path, case: str) -> None:
    pkg_info, expected = _core(case, "Source: demo.egg-info | File: PKG-INFO")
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
        "Source: demo.egg-info | File: PKG-INFO",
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
            "Source: sdist PKG-INFO | File: demo-1.0.tar.gz" if second else _IN_SDIST
        )
    _assert_read(
        routes.read_archive(tmp_path, META + headers, files),
        name,
        entry,
        _IN_SDIST if second else None,
        concluded,
    )
