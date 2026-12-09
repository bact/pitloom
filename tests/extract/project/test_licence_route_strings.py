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
_FILE = f"Source: LICENSE | Method: licenseid_detection | Rule: single-text | {TOOL}"
_IN_SDIST = (
    "Source: LICENSE | File: demo-1.0.tar.gz | Method: licenseid_detection"
    f" | Rule: single-text | {TOOL}"
)
_NOTHING: Stated = (None, None, None, None)
_LICENSE: Files = {"LICENSE": MIT}
_TABLE = 'license = {file = "LICENSE"}\n'
_WITH = "GPL-2.0-only WITH Classpath-exception-2.0"
_AND_OR = "MIT AND (Apache-2.0 OR BSD-3-Clause)"

#: ``[project]`` cases: the table's lines, the files beside it, and what
#: is read, with ``{key}`` for the source and key prefix of the route.
_PROJECT_CASES: dict[str, tuple[str, Files, Stated]] = {
    "id": ('license = "MIT"\n', {}, ("MIT", "{key}license", None, None)),
    "with": (f'license = "{_WITH}"\n', {}, (_WITH, "{key}license", None, None)),
    "and-or": (f'license = "{_AND_OR}"\n', {}, (_AND_OR, "{key}license", None, None)),
    "deprecated": (
        'license = "GPL-2.0"\n',
        {},
        ("GPL-2.0", "{key}license", None, None),
    ),
    "absent": ("", {}, _NOTHING),
    "text": (
        'license = {text = "My own terms"}\n',
        {},
        ("My own terms", "{key}license.text", None, None),
    ),
    "placeholder": (
        'license = {text = "UNKNOWN"}\n',
        {},
        ("UNKNOWN", "{key}license.text", None, None),
    ),
    # A placeholder is not a claim: the classifier is read.
    "placeholder-classifier": (
        'license = {text = "UNKNOWN"}\n' + CLASSIFIER,
        {},
        ("MIT License", "{key}classifiers", None, None),
    ),
    "classifier": (CLASSIFIER, {}, ("MIT License", "{key}classifiers", None, None)),
    "file-table": (
        _TABLE,
        _LICENSE,
        ("MIT", "{key}license | " + _MATCHED, "MIT", "{file}"),
    ),
    "id-and-file": (
        'license = "Apache-2.0"\n',
        _LICENSE,
        ("Apache-2.0", "{key}license", "MIT", "{file}"),
    ),
    # Several licence texts in the file: no licence from it.
    "id-and-several-texts": (
        'license = "Apache-2.0"\n',
        {"LICENSE": SEVERAL},
        ("Apache-2.0", "{key}license", None, None),
    ),
    "id-and-file-not-utf8": (
        'license = "Apache-2.0"\n',
        {"LICENSE": NOT_UTF8},
        ("Apache-2.0", "{key}license", "MIT", "{file}"),
    ),
    "file-alone": ("", _LICENSE, ("MIT", "{file}", None, None)),
    "several-texts-alone": ("", {"LICENSE": SEVERAL}, _NOTHING),
}
_PROJECT_IDS = list(_PROJECT_CASES)


def _filled(expected: Stated, key: str, file: str) -> Stated:
    """*expected* with the source and key prefix, and the entry of the
    licence file, of one route."""
    first, second = (
        None if entry is None else entry.format(key=key, file=file)
        for entry in (expected[1], expected[3])
    )
    return (expected[0], first, expected[2], second)


@pytest.mark.parametrize("case", _PROJECT_IDS)
def test_a_pyproject_table(tmp_path: Path, case: str) -> None:
    lines, files, expected = _PROJECT_CASES[case]
    found = routes.from_pyproject(tmp_path, PROJECT + lines, files)
    assert found == _filled(expected, "Source: pyproject.toml | Field: project.", _FILE)


@pytest.mark.parametrize("case", _PROJECT_IDS)
def test_the_hatchling_hook(tmp_path: Path, case: str) -> None:
    lines, files, expected = _PROJECT_CASES[case]
    found = routes.from_hook(tmp_path, PROJECT + lines, files)
    assert found == _filled(
        expected, "Source: Hatchling build backend | Field: project.", _FILE
    )


@pytest.mark.parametrize("case", _PROJECT_IDS)
def test_the_pyproject_of_an_sdist_with_no_pkg_info(tmp_path: Path, case: str) -> None:
    lines, files, expected = _PROJECT_CASES[case]
    found = routes.from_sdist(tmp_path, None, files, PROJECT + lines)
    assert found == _filled(
        expected, "Source: pyproject.toml | Field: project.", _IN_SDIST
    )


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
    assert routes.from_sdist(tmp_path, None, files, body) == (
        "MIT",
        f"Source: pyproject.toml | Field: project.license | {_MATCHED}",
        "MIT",
        _IN_SDIST,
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
    ("lines", "files", "expected"),
    [
        ('license = "MIT"\n', {}, ("MIT", _POETRY_KEY, None, None)),
        (f'license = "{_WITH}"\n', {}, (_WITH, _POETRY_KEY, None, None)),
        (f'license = "{_AND_OR}"\n', {}, (_AND_OR, _POETRY_KEY, None, None)),
        ('license = "GPL-2.0"\n', {}, ("GPL-2.0", _POETRY_KEY, None, None)),
        ('license = "UNKNOWN"\n', {}, ("UNKNOWN", _POETRY_KEY, None, None)),
        ('license = "  "\n', {}, _NOTHING),
        ('license = ""\n', {}, _NOTHING),
        ("", {}, _NOTHING),
        (
            'license = "Apache-2.0"\n',
            _LICENSE,
            ("Apache-2.0", _POETRY_KEY, "MIT", _FILE),
        ),
        (
            'license = "Apache-2.0"\n',
            {"LICENSE": SEVERAL},
            ("Apache-2.0", _POETRY_KEY, None, None),
        ),
        (
            'license = "Apache-2.0"\n',
            {"LICENSE": NOT_UTF8},
            ("Apache-2.0", _POETRY_KEY, "MIT", _FILE),
        ),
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
    tmp_path: Path, lines: str, files: Files, expected: Stated
) -> None:
    assert routes.from_pyproject(tmp_path, POETRY + lines, files) == expected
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
    # PKG-INFO is read, and the manifest beside it is not.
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
    ("headers", "files", "expected"),
    [
        (
            b"License-Expression: Apache-2.0\nLicense-File: LICENSE\n",
            _LICENSE,
            (
                "Apache-2.0",
                "Source: sdist PKG-INFO | File: demo-1.0.tar.gz",
                "MIT",
                _IN_SDIST,
            ),
        ),
        (b"License-File: LICENSE\n", _LICENSE, ("MIT", _IN_SDIST, None, None)),
        (b"License-File: LICENSE\n", {"LICENSE": SEVERAL}, _NOTHING),
        (
            b"License-File: LICENSE\n",
            {"LICENSE": NOT_UTF8},
            ("MIT", _IN_SDIST, None, None),
        ),
    ],
    ids=["stated-and-file", "file-alone", "several-texts", "file-not-utf8"],
)
def test_the_licence_file_of_an_sdist(
    tmp_path: Path, headers: bytes, files: Files, expected: Stated
) -> None:
    assert routes.from_sdist(tmp_path, META + headers, files) == expected
