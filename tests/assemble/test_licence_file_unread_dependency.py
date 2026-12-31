# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file of a dependency that was not read leaves its licence open where
its files are read; its lines are those of any file of a dependency.

See also: tests/assemble/test_licence_file_unread.py (the files of a project).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3 import deps_pypi
from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES, LICENSE_FILES_MAX
from tests._installed_dependency import (
    INFO,
    demo_project,
    install,
    library_graph,
    package_id,
)
from tests._lfs import lfs_pointer_bytes
from tests._root_licence import MIT_TEXT, Said, graph_of_sbom, said
from tests._symlink import CAN_SYMLINK

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_NONE = "so Pitloom concludes no licence"
_POINTER = lfs_pointer_bytes(MIT_TEXT)
_UTF_16 = MIT_TEXT.decode().encode("utf-16")
_BIG = b"x" * (LICENSE_FILE_MAX_BYTES + 1)
_MANY = {f"LICENSE-{n}": MIT_TEXT for n in range(100, 101 + LICENSE_FILES_MAX)}


#: The files of a dependency, and whether one not read leaves its licence open.
_OF_DEPENDENCY: dict[str, tuple[dict[str, bytes], bool]] = {
    "big": ({"LICENSE": _BIG}, True),
    "many": (_MANY, True),
    "pointer": ({"LICENSE": _POINTER}, True),
    "utf-16": ({"LICENSE": _UTF_16}, True),
    "short": ({"LICENSE": "MIT".encode("utf-16")}, True),
    "beside": ({"LICENSE": MIT_TEXT, "COPYING": _POINTER}, True),
    "blank": ({"LICENSE": b""}, False),
    "vendored": ({"LICENSE": MIT_TEXT, "vendor/LICENSE": _POINTER}, False),
    "notice": ({"LICENSE": MIT_TEXT, "NOTICE": _POINTER}, False),
    "citation": ({"LICENSE": MIT_TEXT, "CITATION.cff": _POINTER}, False),
    # a LICENSES folder counts when nothing at the top is the licence
    "folder": ({"LICENSES/MIT.txt": _POINTER}, True),
    "folder-pointed": (
        {"LICENSE": b"See LICENSES.\n", "LICENSES/MIT.txt": _POINTER},
        True,
    ),
    "folder-short": (
        {"LICENSE": "MIT".encode("utf-16"), "LICENSES/MIT.txt": MIT_TEXT},
        True,
    ),
    "folder-beside": ({"LICENSE": MIT_TEXT, "LICENSES/MIT.txt": _POINTER}, False),
}


@pytest.mark.parametrize("case", _OF_DEPENDENCY)
@pytest.mark.parametrize("is_compared", [True, False])
def test_a_dependency(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    case: str,
    is_compared: bool,
) -> None:
    """Its files count where they are read: by default the licence that its
    headers state is concluded without them."""
    files, is_open = _OF_DEPENDENCY[case]
    listed = {f"licenses/{name}": data for name, data in files.items()}
    site = install(tmp_path / "s", "License: MIT\n", listed)
    monkeypatch.syspath_prepend(str(site))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = library_graph(tmp_path, read_files=is_compared)
    found = said(graph, package_id(graph))
    is_none = is_open and is_compared
    assert (found.declared, found.concluded) == (["MIT"], [] if is_none else ["MIT"])
    lines = [r for r in caplog.records if r.levelno == logging.WARNING]
    unread = [r for r in lines if ".dist-info" in r.getMessage()]
    # said without -v, for it changes what is concluded; the reader of copyright
    # notices says a file over the cap too
    assert len(unread) == (1 if is_none or case == "big" else 0)
    if is_none and case not in ("big", "many"):  # those say what was skipped
        assert _NONE in unread[0].getMessage()


def _with_pypi(tmp_path: Path, files: Mapping[str, bytes]) -> Said:
    """The licences of a dependency with *files*, whose PyPI record
    states ``MIT``."""
    listed = {f"licenses/{name}": data for name, data in files.items()}
    answer: dict[str, Any] = {"info": {"classifiers": [], "license": "MIT"}, "urls": []}
    with (
        pytest.MonkeyPatch.context() as env,
        patch.object(
            deps_pypi, "_fetch_pypi_release_info", autospec=True, return_value=answer
        ),
    ):
        env.syspath_prepend(str(install(tmp_path / "s", "", listed)))
        graph = graph_of_sbom(generate_project_sbom(demo_project(tmp_path)))
    return said(graph, package_id(graph))


@pytest.mark.parametrize("case", _OF_DEPENDENCY)
def test_a_dependency_whose_licence_pypi_states(tmp_path: Path, case: str) -> None:
    files, is_open = _OF_DEPENDENCY[case]
    found = _with_pypi(tmp_path, files)
    assert (found.declared, found.concluded) == (["MIT"], [] if is_open else ["MIT"])


@pytest.mark.parametrize("is_open", [True, False])
def test_pypi_beside_own_words_and_a_pointer(tmp_path: Path, is_open: bool) -> None:
    files = {"LICENSE": b"The terms of Acme for this product.\n" * 9}
    if is_open:
        files["COPYING"] = _POINTER
    found = _with_pypi(tmp_path, files)
    assert "MIT" in found.declared
    assert found.concluded == ([] if is_open else ["MIT"])


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
@pytest.mark.parametrize(
    ("name", "is_open"),
    [
        ("COPYING", True),
        ("NOTICE", False),
        ("AUTHORS", False),
        ("CITATION.cff", False),
        ("docs/LICENSE", False),
    ],
)
def test_a_dead_link_of_a_dependency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, is_open: bool
) -> None:
    listed = {"licenses/LICENSE": MIT_TEXT, f"licenses/{name}": b""}
    site = install(tmp_path / "s", "License: MIT\n", listed)
    link = site / INFO / "licenses" / name
    link.unlink()
    link.symlink_to("no-such-file")
    monkeypatch.syspath_prepend(str(site))
    graph = library_graph(tmp_path, read_files=True)
    found = said(graph, package_id(graph))
    assert (found.declared, found.concluded) == (["MIT"], [] if is_open else ["MIT"])
