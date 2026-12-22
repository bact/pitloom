# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project URL stated as the placeholder ``UNKNOWN`` (the ``url`` row of
``pitloom.core.value_strength``) states none: no home page and no download
location is written from it, on every surface; a label that states a real
URL after it is the download location instead.

See also: tests/assemble/_main_package_placeholders.py (the builders),
tests/assemble/test_main_package_provenance.py (the URL labels held).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.assemble._main_package_placeholders import (
    PROJECT_SURFACES,
    SETUPTOOLS_SURFACES,
    Surface,
    main_package,
    wheel_sbom,
    write_pyproject,
    write_setup_py,
    write_wheel,
)

pytestmark = pytest.mark.platform

_URL_FIELDS = ("software_homePage", "software_downloadLocation")
_REAL = "https://example.org/demo"


def _urls(sbom: str) -> dict[str, str]:
    package = main_package(sbom)
    return {field: package[field] for field in _URL_FIELDS if field in package}


@pytest.mark.parametrize("surface", PROJECT_SURFACES.values(), ids=PROJECT_SURFACES)
@pytest.mark.parametrize(
    ("table", "written"),
    [
        pytest.param('Homepage = "UNKNOWN"\nSource = "UNKNOWN"\n', {}, id="both"),
        pytest.param(
            f'Homepage = "{_REAL}"\nSource = "UNKNOWN"\n',
            {"software_homePage": _REAL, "software_downloadLocation": _REAL},
            id="source-gives-way",
        ),
        pytest.param(
            f'Homepage = "UNKNOWN"\nSource = "{_REAL}"\n',
            {"software_downloadLocation": _REAL},
            id="homepage-only",
        ),
    ],
)
def test_a_pyproject_placeholder_url_is_not_written(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
    table: str,
    written: dict[str, str],
) -> None:
    project = 'name = "demo"\nversion = "1.0"\n[project.urls]\n' + table
    root = write_pyproject(tmp_path / "p", project)
    assert _urls(surface(root, monkeypatch, capsys)) == written


@pytest.mark.parametrize(
    "surface", SETUPTOOLS_SURFACES.values(), ids=SETUPTOOLS_SURFACES
)
def test_a_setup_py_placeholder_url_is_not_written(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
) -> None:
    root = write_setup_py(tmp_path / "p", "name='demo', version='1.0', url='UNKNOWN'")
    assert _urls(surface(root, monkeypatch, capsys)) == {}


def test_a_setup_cfg_placeholder_url_is_not_written(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / "p"
    root.mkdir()
    (root / "setup.cfg").write_bytes(
        b"[metadata]\nname = demo\nversion = 1.0\nurl = UNKNOWN\n"
    )
    sbom = PROJECT_SURFACES["cli"](root, monkeypatch, capsys)
    assert _urls(sbom) == {}


def test_a_wheel_placeholder_home_page_and_download_url_write_nothing(
    tmp_path: Path,
) -> None:
    """``Home-page: UNKNOWN`` states no home page; ``Download-URL`` (here
    ``UNKNOWN``) is never the download location, which only ``Source``
    and ``Homepage`` give."""
    headers = "Name: demo\nVersion: 1.0\nHome-page: UNKNOWN\nDownload-URL: UNKNOWN"
    assert _urls(wheel_sbom(write_wheel(tmp_path, headers))) == {}


_OTHER = "https://example.org/other"


@pytest.mark.parametrize(
    "surface", SETUPTOOLS_SURFACES.values(), ids=SETUPTOOLS_SURFACES
)
@pytest.mark.parametrize(
    ("project_urls", "homepage"),
    [
        pytest.param("{'Homepage': 'UNKNOWN'}", _REAL, id="placeholder-gives-way"),
        pytest.param(f"{{'Homepage': '{_OTHER}'}}", _OTHER, id="real-replaces"),
        pytest.param("{'Homepage': ''}", _REAL, id="empty-gives-way"),
    ],
)
def test_a_project_urls_placeholder_keeps_the_url_keyword(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
    project_urls: str,
    homepage: str,
) -> None:
    """``project_urls``' ``Homepage = UNKNOWN`` does not hide ``url``; a
    real one still takes its place."""
    keywords = f"name='demo', version='1.0', url='{_REAL}', project_urls={project_urls}"
    root = write_setup_py(tmp_path / "p", keywords)
    sbom = surface(root, monkeypatch, capsys)
    assert _urls(sbom)["software_homePage"] == homepage
    assert _url_claim(sbom) == ("project_urls" if homepage == _OTHER else "url")


def _url_claim(sbom: str) -> str:
    """The setup() keyword the home page's provenance names."""
    text = json.dumps(main_package(sbom))
    return "project_urls" if "project_urls" in text else "url"


@pytest.mark.parametrize("stated", ["UNKNOWN", ""], ids=["placeholder", "empty"])
def test_a_project_url_placeholder_keeps_the_home_page_header(
    tmp_path: Path, stated: str
) -> None:
    """A wheel's ``Project-URL: Homepage, UNKNOWN`` (or empty) does not
    hide its ``Home-page``."""
    wheel = write_wheel(
        tmp_path,
        f"Name: demo\nVersion: 1.0\nHome-page: {_REAL}\n"
        f"Project-URL: Homepage, {stated}",
    )
    assert _urls(wheel_sbom(wheel))["software_homePage"] == _REAL


@pytest.mark.parametrize(
    "surface", SETUPTOOLS_SURFACES.values(), ids=SETUPTOOLS_SURFACES
)
def test_a_static_placeholder_url_gives_way_to_the_installed_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
) -> None:
    """``[project.urls] Homepage = UNKNOWN`` gives way to an in-tree
    egg-info's ``Home-page``; its other labels stay."""
    table = f'[project.urls]\nHomepage = "UNKNOWN"\nSource = "{_OTHER}"\n'
    root = write_pyproject(tmp_path / "p", f'name = "demo"\nversion = "1.0"\n{table}')
    egg_info = root / "demo.egg-info"
    egg_info.mkdir()
    pkg_info = f"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nHome-page: {_REAL}\n"
    (egg_info / "PKG-INFO").write_bytes(pkg_info.encode())
    sbom = surface(root, monkeypatch, capsys)
    assert _urls(sbom) == {
        "software_homePage": _REAL,
        "software_downloadLocation": _OTHER,
    }
    # The home page's claim is the egg-info's.
    assert "project_url.Homepage: Source: PKG-INFO" in main_package(sbom)["comment"]
