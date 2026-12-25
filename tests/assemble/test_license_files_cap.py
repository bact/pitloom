# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""At most 32 licence files of one package are read, on every route, and one
``WARNING:`` counts the rest.

See also: tests/extract/test_license_file_names.py (which names go first).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core.license_text_ref import text_ref
from pitloom.extract._license_detect import LICENSE_FILES_MAX
from tests._installed_dependency import INFO, demo_project, install
from tests._raw_archive import write_raw_zip
from tests._root_licence import MIT_TEXT, ROUTES, Sources, graph_of_sbom, said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_NOTICE = "Copyright (c) 20{:02} Jane Doe"


def _files(count: int) -> dict[str, bytes]:
    """*count* licence files: the plain one, last by name, holds a notice."""
    files = {
        f"LICENSE-{n:02}": _NOTICE.format(n).encode() + b"\n" for n in range(count - 1)
    }
    return {**files, "LICENSE.txt": MIT_TEXT}


def _of_project(route: str) -> Callable[[Path, dict[str, bytes]], object]:
    return lambda tmp, files: ROUTES[route](tmp, Sources("", "", files))


def _wheel(tmp: Path, files: dict[str, bytes]) -> object:
    info = "demo-1.0.dist-info"
    head = b"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n"
    members = {
        "demo/__init__.py": b"",
        f"{info}/METADATA": head,
        f"{info}/WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
        f"{info}/RECORD": b"",
        **{f"{info}/licenses/{name}": data for name, data in files.items()},
    }
    path = write_raw_zip(tmp / "demo-1.0-py3-none-any.whl", members)
    return graph_of_sbom(generate_wheel_sbom(path, offline=True))


def _dependency(tmp: Path, files: dict[str, bytes]) -> object:
    listed = {f"licenses/{name}": data for name, data in files.items()}
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(install(tmp / "site", "", listed)))
        return graph_of_sbom(generate_project_sbom(demo_project(tmp), offline=True))


_BY_ROUTE = {
    **{route: _of_project(route) for route in ("directory", "hook", "sdist")},
    "wheel": _wheel,
    "dependency": _dependency,
}


@pytest.mark.parametrize("over", [0, 1, 8])
@pytest.mark.parametrize("route", _BY_ROUTE)
def test_the_files_over_the_cap_are_counted_in_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, over: int
) -> None:
    count = LICENSE_FILES_MAX + over
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _BY_ROUTE[route](tmp_path, _files(count))
    warned = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "over-cap"
    ]
    assert len(warned) == bool(over)
    if over:
        assert f"{over} of its {count} licence files not read" in warned[0]
        assert warned[0].startswith("PACKAGE=loomdep ") == (route == "dependency")
        assert (INFO in warned[0]) == (route == "dependency")
    if route != "wheel":  # its files give no licence, only a copyright text
        assert "'MIT'" in str(graph)


@pytest.mark.parametrize("route", ["directory", "hook", "sdist"])
def test_the_file_the_metadata_names_is_read_past_the_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str
) -> None:
    own = b"ACME terms. You may look at this software on Tuesdays only.\n" * 3
    last = f"LICENSE-{LICENSE_FILES_MAX:02}"
    files = {f"LICENSE-{n:02}": MIT_TEXT for n in range(LICENSE_FILES_MAX)}
    sources = Sources(f'license = {{file = "{last}"}}\n', "", {**files, last: own})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    text = own.decode().strip()
    assert (found.declared, found.concluded) == ([text, "MIT"], [])
    lines = [m for m in caplog.messages if f"{last}: " in m]
    assert len(lines) == 1
    assert f"declared as {text_ref(text)}, none concluded" in lines[0]
