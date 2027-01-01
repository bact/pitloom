# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file that is the name of a licence with no version, beside a stated one.

See also: test_license_own_words.py (a file of one other word).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.extract._license_family_word import is_family_name
from pitloom.logging_config import CODE_ATTR
from tests._installed_dependency import install, library_graph, package_id
from tests._license_graph import license_targets
from tests._root_licence import MIT_TEXT, ROUTES, Said, Sources, said
from tests._wheel_models import safetensors_bytes

pytestmark = pytest.mark.platform

#: The name in the file, and a licence of it.
_FAMILIES = [
    ("AFL", "AFL-3.0"),
    ("AGPL", "AGPL-3.0-only"),
    ("Apache", "Apache-2.0"),
    ("Artistic", "Artistic-2.0"),
    ("BSD", "BSD-3-Clause"),
    ("BSD License", "BSD-2-Clause"),
    ("CDDL", "CDDL-1.0"),
    ("CeCILL", "CECILL-2.1"),
    ("EPL", "EPL-2.0"),
    ("EUPL", "EUPL-1.2"),
    ("GFDL", "GFDL-1.3-only"),
    ("GPL", "GPL-3.0-only"),
    ("GNU GPL", "GPL-2.0-or-later"),
    ("LGPL", "LGPL-2.1-only"),
    ("LPPL", "LPPL-1.3c"),
    ("MPL", "MPL-2.0"),
    ("OFL", "OFL-1.1"),
    ("OSL", "OSL-3.0"),
    ("PSF", "PSF-2.0"),
    ("Mozilla Public License", "MPL-2.0"),
]


def _project(route: str, stated: str, text: str, tmp_path: Path) -> Said:
    headers = f"License-Expression: {stated}\n"
    files = {"LICENSE": f"{text}\n".encode()}
    sources = Sources(f'license = "{stated}"\n', headers, files)
    return said(ROUTES[route](tmp_path, sources))


@pytest.mark.parametrize(("name", "licence"), _FAMILIES)
def test_a_name_beside_its_licence_and_another(
    name: str, licence: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "own").mkdir()
    (tmp_path / "other").mkdir()
    agrees = _project("directory", licence, name, tmp_path / "own")
    assert (agrees.declared, agrees.concluded) == ([licence], [licence])
    assert not agrees.conflicts
    assert "WARNING" not in {one.levelname for one in caplog.records}

    differs = _project("directory", "MIT", name, tmp_path / "other")
    assert (differs.declared, differs.concluded) == (sorted([name, "MIT"]), [])
    assert [sorted(one) for one in differs.conflicts] == [sorted([name, "MIT"])]
    lines = [one for one in caplog.records if one.levelno == logging.WARNING]
    codes = [getattr(one, CODE_ATTR) for one in lines]
    assert codes == ["license-conflict/license-file"]


@pytest.mark.parametrize("route", sorted(ROUTES))
def test_two_files_alone_have_the_conflict_and_its_line(
    route: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    files = {"LICENSE": MIT_TEXT, "COPYING": b"GPL\n"}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, Sources("", "", files)))
    assert (found.declared, found.concluded) == (["GPL", "MIT"], [])
    assert found.conflicts == [["GPL", "MIT"]]
    lines = [one for one in caplog.records if one.levelno == logging.WARNING]
    codes = [getattr(one, CODE_ATTR) for one in lines]
    assert codes == ["license-conflict/license-file"]


@pytest.mark.parametrize("route", sorted(ROUTES))
def test_each_route_has_the_conflict(route: str, tmp_path: Path) -> None:
    found = _project(route, "MIT", "GPL", tmp_path)
    assert (found.declared, found.concluded) == (["GPL", "MIT"], [])
    assert found.conflicts == [["GPL", "MIT"]]


@pytest.mark.parametrize(
    ("text", "declared", "conflicts"),
    [("GPL", ["GPL", "MIT"], [["GPL", "MIT"]]), ("Dual", ["MIT"], [])],
)
def test_a_dependency(
    text: str,
    declared: list[str],
    conflicts: list[list[str]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = "License-Expression: MIT\n"
    site = install(tmp_path / "site", headers, {"licenses/LICENSE": text.encode()})
    monkeypatch.syspath_prepend(str(site))
    graph = library_graph(tmp_path, read_files=True)
    found = said(graph, package_id(graph))
    assert (found.declared, found.concluded) == (declared, [])
    assert found.conflicts == conflicts


@pytest.mark.parametrize(
    ("stated", "text", "declared", "has_conflict"),
    [
        ("MIT OR GPL-3.0-only", "GPL", ["GPL-3.0-only OR MIT"], False),
        ("MIT OR GPL-3.0-only", "Apache", ["Apache", "GPL-3.0-only OR MIT"], True),
        ("Proprietary", "GPL", ["GPL", "Proprietary"], True),
        ("BSD License", "GPL", ["BSD License", "GPL"], True),
    ],
)
def test_beside_other_values(
    stated: str, text: str, declared: list[str], has_conflict: bool, tmp_path: Path
) -> None:
    found = _project("directory", stated, text, tmp_path)
    assert found.declared == declared
    assert bool(found.conflicts) == has_conflict


def test_the_licence_of_another_file_is_named(tmp_path: Path) -> None:
    """``GPL`` beside the GPL's own notice in another file is no other licence."""
    files = {"LICENSE": b"GPL\n", "LICENSE-GPL": b"GPL-3.0-only\n"}
    sources = Sources('license = "MIT"\n', "", files)
    found = said(ROUTES["directory"](tmp_path, sources))
    assert found.declared == ["GPL-3.0-only", "MIT"]


def test_no_licence_stated_beside_it(tmp_path: Path) -> None:
    sources = Sources("", "", {"LICENSE": b"GPL\n"})
    found = said(ROUTES["directory"](tmp_path, sources))
    assert (found.declared, found.concluded, found.conflicts) == (["GPL"], [], [])


@pytest.mark.parametrize(
    ("text", "declared", "conflicts"),
    [("GPL", ["MIT", "GPL"], 1), ("Dual", ["MIT"], 0), ("BSD License", None, 1)],
)
def test_a_model_folder(
    text: str, declared: list[str] | None, conflicts: int, tmp_path: Path
) -> None:
    weights = safetensors_bytes(metadata={"modelspec.license": "MIT"})
    (tmp_path / "m.safetensors").write_bytes(weights)
    (tmp_path / "LICENSE").write_bytes(text.encode())
    graph = json.loads(generate_model_sbom(tmp_path))["@graph"]
    found = license_targets(graph, ("hasDeclaredLicense",))
    assert found == (declared or ["MIT", text])
    assert not license_targets(graph, ("hasConcludedLicense",))
    said_ = [one for one in graph if '"conflict"' in one.get("statement", "")]
    assert len(said_) == conflicts


@pytest.mark.parametrize(
    "text",
    [
        "gpl",
        "The Apache Licence",
        "GNU General Public License",
        "GNU Lesser General Public License",
        "BSD License.\n",
        "SIL Open Font License",
    ],
)
def test_the_name_of_a_licence(text: str) -> None:
    assert is_family_name(text)


@pytest.mark.parametrize(
    "text",
    [
        "Dual",
        "Commercial",
        "Free",
        "Python",
        "Intel",
        "See GPL",
        "GPL GPL",
        "GPLv3",
        "GPL\nMIT",
        "GNU",
        "License",
        "",
        "Boost Software License",
        "gpl " + "a" * 100,
    ],
)
def test_no_name_of_a_licence(text: str) -> None:
    assert not is_family_name(text)
