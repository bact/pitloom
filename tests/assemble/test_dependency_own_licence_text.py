# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency whose licence file holds words of its own: they are its licence
only when no source names one, its PyPI record too.

See also: tests/assemble/test_license_files_said.py (a project's) and
test_dependency_licences_pypi.py (the PyPI record beside the metadata).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3 import deps_pypi
from pitloom.core.license_text_ref import text_ref
from pitloom.logging_config import detail_lines
from tests._installed_dependency import demo_project, install, package_id
from tests._lfs import lfs_pointer_bytes
from tests._root_licence import MIT_TEXT, Said, graph_of_sbom, said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_OWN = (
    b"ACME Software Terms\n\nYou may look at this software on Tuesdays, when the "
    b"office is open. You may not feed it after midnight. Any use on a Wednesday "
    b"needs a letter from the president of ACME, signed twice.\n"
)
_OWN_TEXT = _OWN.decode().strip()
#: The ``License`` header an old build backend writes of the file.
_HEADER = "License: " + _OWN_TEXT.replace("\n", "\n        ") + "\n"
_CC0 = b"SPDX-License-Identifier: CC0-1.0\n"
_FILE = "FILE=loomdep-1.0.dist-info/licenses/LICENSE: "
_CUSTOM = f"no known licence's text; declared as {text_ref(_OWN_TEXT)}, none concluded"
_NONE = "licence file names no licence; none read from it"
_OPEN = ", so Pitloom concludes no licence"
_OPEN_MIT = Said(["MIT"], [], None, [])
_BLOCKS = "no known licence's text; none read from it, and none concluded beside MIT"
_MIT = Said(["MIT"], ["MIT"], "sole-statement", [])
_OWN_ONLY = Said([_OWN_TEXT], [], None, [])


def _dependency(
    tmp: Path,
    headers: str,
    data: bytes | dict[str, bytes],
    info: dict[str, Any] | None,
) -> Said:
    """What the SBOM says of ``loomdep``, installed with *headers* and the
    LICENSE *data*, or the files *data*; *info* is its PyPI record (``None``:
    offline)."""
    files = {"licenses/LICENSE": data} if isinstance(data, bytes) else data
    answer = {"info": {"classifiers": [], **(info or {})}, "urls": []}
    with pytest.MonkeyPatch.context() as env:
        env.syspath_prepend(str(install(tmp / "site", headers, files)))
        with patch.object(
            deps_pypi, "_fetch_pypi_release_info", autospec=True, return_value=answer
        ):
            sbom = generate_project_sbom(demo_project(tmp), offline=info is None)
    graph = graph_of_sbom(sbom)
    return said(graph, package_id(graph))


@pytest.mark.parametrize("headers", ["", "License: Dual\n", "License: UNKNOWN\n"])
@pytest.mark.parametrize(
    ("info", "expected", "line"),
    [
        ({"license_expression": "MIT"}, _OPEN_MIT, _BLOCKS),
        (
            {"classifiers": ["License :: OSI Approved :: BSD License"]},
            Said(["BSD License"], [], None, []),
            _NONE,
        ),
        # asked again beside the record: the value given way is said once
        (
            {
                "license": "Dual",
                "classifiers": ["License :: OSI Approved :: MIT License"],
            },
            _OPEN_MIT,
            _BLOCKS,
        ),
        ({"license": "Dual"}, _OWN_ONLY, _CUSTOM),
        ({"license": "UNKNOWN"}, _OWN_ONLY, _CUSTOM),
        ({}, _OWN_ONLY, _CUSTOM),
        (None, _OWN_ONLY, _CUSTOM),
    ],
    ids=[
        "licence",
        "family",
        "vague-and-licence",
        "vague",
        "placeholder",
        "silent",
        "offline",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_own_words_wait_for_the_pypi_record(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    headers: str,
    info: dict[str, Any] | None,
    expected: Said,
    line: str,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"), detail_lines(True):
        assert _dependency(tmp_path, headers, _OWN, info) == expected
    messages = [r.getMessage() for r in caplog.records]
    assert [m for m in messages if m.startswith(_FILE)] == [_FILE + line]
    # ``Dual`` gives way to what is declared, once for each value
    passed = [m for m in messages if "'Dual' names no SPDX licence" in m]
    assert len(passed) == ("Dual" in headers or "Dual" in str(info))


@pytest.mark.parametrize(
    ("data", "line"),
    [
        (b"\n \n", []),
        (
            lfs_pointer_bytes(MIT_TEXT, eol="\n"),
            ["Git LFS pointer, not the licence text; no licence read from it" + _OPEN],
        ),
        (
            b"%PDF-1.4\n" + bytes(range(256)),
            ["licence file is not plain UTF-8 text; no licence read from it" + _OPEN],
        ),
    ],
    ids=["blank", "pointer", "pdf"],
)
@pytest.mark.parametrize("detailed", [False, True])
def test_a_file_with_no_text_beside_the_licence_of_pypi(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    data: bytes,
    line: list[str],
    detailed: bool,
) -> None:
    """One that is not blank may state another: PyPI's is declared alone, and the
    file is said without ``-v`` too."""
    with caplog.at_level(logging.INFO, logger="pitloom"), detail_lines(detailed):
        found = _dependency(tmp_path, "", data, {"license_expression": "MIT"})
    assert found == (_MIT if not data.strip() else Said(["MIT"], [], None, []))
    messages = [r.getMessage() for r in caplog.records]
    assert [m for m in messages if m.startswith(_FILE)] == [_FILE + one for one in line]


@pytest.mark.parametrize("own", [False, True])
def test_a_line_does_not_say_none_is_concluded_before_pypi_is_asked(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, own: bool
) -> None:
    names = b"This package is released under the MIT License. See the home page."
    files = {"licenses/COPYING": names, **({"licenses/LICENSE": _OWN} if own else {})}
    with caplog.at_level(logging.INFO, logger="pitloom"), detail_lines(True):
        found = _dependency(tmp_path, "", files, {"license_expression": "MIT"})
    assert found == (_OPEN_MIT if own else _MIT)
    assert [m for m in caplog.messages if "COPYING" in m] == [
        "FILE=loomdep-1.0.dist-info/licenses/COPYING: licence file names licences "
        "but holds the text of none; none read from it"
    ]


@pytest.mark.parametrize(
    ("info", "declared", "instead"),
    [
        ({"license": "GPL"}, "GPL", "GPL"),
        (
            {"classifiers": ["License :: Other/Proprietary License"]},
            _OWN_TEXT,
            "Other/Proprietary License",
        ),
    ],
    ids=["value", "vague-classifier"],
)
def test_a_value_dropped_for_one_that_names_none_is_said(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    info: dict[str, Any],
    declared: str,
    instead: str,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = _dependency(tmp_path, "License: Dual\n", _OWN, info)
    assert found.declared == [declared]
    passed = [m for m in caplog.messages if "'Dual' names no SPDX licence" in m]
    assert len(passed) == 1
    assert passed[0].endswith(f"passed over for {instead}")


@pytest.mark.parametrize("value", ["GPL", "GNU GPL", "BSD", "GPL or commercial"])
def test_a_value_that_tells_of_a_licence_keeps_pypi_out(
    tmp_path: Path, value: str
) -> None:
    info = {"license_expression": "MIT"}
    found = _dependency(tmp_path, f"License: {value}\n", _OWN, info)
    assert found == Said([value], [], None, [])


@pytest.mark.parametrize(
    ("headers", "files", "expected"),
    [
        (
            "",
            {"licenses/LICENSE": _OWN, "licenses/LICENSE-MIT": MIT_TEXT},
            Said(["MIT"], [], None, []),
        ),
        # the header holds the text of the LICENSE
        (
            _HEADER,
            {"licenses/LICENSE": _OWN, "licenses/FONT-LICENSE.txt": MIT_TEXT},
            Said([_OWN_TEXT, "MIT"], [], None, [[_OWN_TEXT, "MIT"]]),
        ),
        (
            _HEADER,
            {"licenses/LICENSE": MIT_TEXT},
            Said([_OWN_TEXT, "MIT"], [], None, [[_OWN_TEXT, "MIT"]]),
        ),
        (
            "License: Dual\n",
            {"licenses/LICENSE": b"Dual\n", "licenses/LICENSE-MIT": MIT_TEXT},
            _OPEN_MIT,
        ),
        # a listed file is the package's own terms by its name only
        ("", {"licenses/TERMS.txt": _OWN}, Said([], [], None, [])),
        # at the root with no ``License-File``, and listed
        ("", {"LICENSE": MIT_TEXT, "uv.lock.license": _CC0}, _MIT),
        ("", {"licenses/LICENSE": MIT_TEXT, "licenses/uv.lock.license": _CC0}, _MIT),
    ],
    ids=[
        "own-beside-read",
        "header-of-the-file",
        "header-of-no-file",
        "one-word",
        "other-name",
        "sidecar-at-the-root",
        "sidecar-listed",
    ],
)
def test_the_files_of_a_dependency(
    tmp_path: Path, headers: str, files: dict[str, bytes], expected: Said
) -> None:
    assert _dependency(tmp_path, headers, files, {"classifiers": []}) == expected
