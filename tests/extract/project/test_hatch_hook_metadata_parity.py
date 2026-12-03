# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""CLI-vs-Hatchling-build-hook metadata-parity tests -- both entry points
(``read_pyproject()`` and ``metadata_from_hatchling()``) must resolve the
same metadata for the same project, since a mismatch changes the
deterministic document UUID depending on which path generated the SBOM.
Split out of test_hatch_hook_metadata.py to keep that file under this
repo's file-size soft limit.

See also: test_hatch_hook_metadata.py for the rest of
metadata_from_hatchling()'s field-mapping and edge-case tests.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from unittest.mock import patch

import hatchling.metadata.core as hatchling_metadata_core  # noqa: E402
import pytest
from hatchling.plugin.manager import PluginManager  # noqa: E402
from licenseid import get_default_db_path

from pitloom.core.models import compute_doc_uuid  # noqa: E402
from pitloom.core.project import ProjectMetadata
from pitloom.extract._license_text_match import LicenseTextReading
from pitloom.extract.project.hatchling import metadata_from_hatchling  # noqa: E402
from pitloom.extract.project.pyproject import read_pyproject  # noqa: E402
from pitloom.logging_config import CODE_ATTR
from tests.fixtures.real_world import requests_license_bytes

from ..conftest import (
    CONFLICT_PYPROJECT,
    SYNTHETIC_NONCANONICAL_PYPROJECT,
    write_pyproject,
)


def test_metadata_from_hatchling_matches_read_pyproject_for_uuid() -> None:
    """Hook and CLI paths yield the same doc UUID for a static project.

    Hatchling's resolved metadata does not change the document identity of a
    project whose metadata is fully static (as Pitloom's own is).
    """
    root = Path(__file__).resolve().parent.parent.parent.parent
    cli_meta, _ = read_pyproject(root / "pyproject.toml")
    hatch_pm = hatchling_metadata_core.ProjectMetadata(str(root), PluginManager())
    hook_meta = metadata_from_hatchling(hatch_pm, root)

    assert hook_meta.name == cli_meta.name
    assert hook_meta.version == cli_meta.version
    assert hook_meta.dependencies == cli_meta.dependencies
    assert compute_doc_uuid(
        hook_meta.name, hook_meta.version or "x", hook_meta.dependencies
    ) == compute_doc_uuid(cli_meta.name, cli_meta.version or "x", cli_meta.dependencies)


def test_metadata_from_hatchling_matches_read_pyproject_for_noncanonical_name() -> None:
    """CLI and hook paths agree even when the name/deps are non-canonical.

    A project name with an uppercase letter, underscore and dot
    (``My_Package.Extra``) and dependency names with an underscore
    (``typing_extensions``) and a dot (``zope.interface``) must not give the
    same project two document UUIDs, whichever path generated the SBOM
    (Hatchling's own PEP 503 normalisation must not leak into one path).
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(tmp_path, SYNTHETIC_NONCANONICAL_PYPROJECT)

        cli_meta, _ = read_pyproject(tmp_path / "pyproject.toml")
        hatch_pm = hatchling_metadata_core.ProjectMetadata(
            str(tmp_path), PluginManager()
        )
        hook_meta = metadata_from_hatchling(hatch_pm, tmp_path)

        assert cli_meta.name == "My_Package.Extra"
        assert hook_meta.name == "My_Package.Extra"
        assert hook_meta.name == cli_meta.name

        expected_deps = ["typing-extensions>=4.0", "zope-interface>=5.0"]
        assert cli_meta.dependencies == expected_deps
        assert hook_meta.dependencies == expected_deps

        assert compute_doc_uuid(
            hook_meta.name, hook_meta.version or "x", hook_meta.dependencies
        ) == compute_doc_uuid(
            cli_meta.name, cli_meta.version or "x", cli_meta.dependencies
        )


def test_metadata_from_hatchling_matches_read_pyproject_for_license_conflict() -> None:
    """CLI and hook paths agree on G2 when the declared licence and an
    independently-detected LICENSE file disagree.

    Both paths resolve the same ``license_concluded`` value:
    :func:`~pitloom.extract.project.hatchling.metadata_from_hatchling` runs the
    independent directory scan that
    :func:`~pitloom.extract.project.pyproject.read_pyproject` runs.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(tmp_path, CONFLICT_PYPROJECT)
        (tmp_path / "LICENSE").write_text(
            "Apache License\nVersion 2.0" + "x" * 200, encoding="utf-8"
        )

        with patch(
            "pitloom.extract._license.read_license_text",
            return_value=LicenseTextReading("Apache-2.0"),
        ):
            cli_meta, _ = read_pyproject(tmp_path / "pyproject.toml")
            hatch_pm = hatchling_metadata_core.ProjectMetadata(
                str(tmp_path), PluginManager()
            )
            hook_meta = metadata_from_hatchling(hatch_pm, tmp_path)

        assert cli_meta.license_name == "MIT"
        assert hook_meta.license_name == "MIT"
        assert cli_meta.license_concluded == "Apache-2.0"
        assert hook_meta.license_concluded == cli_meta.license_concluded


def test_metadata_from_hatchling_matches_read_pyproject_for_license_agreement() -> None:
    """Same as above, but declared and detected agree: both paths must
    still populate ``license_concluded`` (equal to the declared value),
    not just leave it unset -- G2 records both sides regardless of
    agreement."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(tmp_path, CONFLICT_PYPROJECT)
        (tmp_path / "LICENSE").write_text(
            "MIT License\n\nPermission" + "x" * 200, encoding="utf-8"
        )

        with patch(
            "pitloom.extract._license.read_license_text",
            return_value=LicenseTextReading("MIT"),
        ):
            cli_meta, _ = read_pyproject(tmp_path / "pyproject.toml")
            hatch_pm = hatchling_metadata_core.ProjectMetadata(
                str(tmp_path), PluginManager()
            )
            hook_meta = metadata_from_hatchling(hatch_pm, tmp_path)

        assert cli_meta.license_concluded == "MIT"
        assert hook_meta.license_concluded == "MIT"


_NOTICE = (
    "Copyright 2020 Example Corp\n\n"
    'Licensed under the Apache License, Version 2.0 (the "License");\n'
    "you may not use this file except in compliance with the License.\n"
    "You may obtain a copy of the License at\n\n"
    "    http://www.apache.org/licenses/LICENSE-2.0\n\n"
    "Unless required by applicable law or agreed to in writing, software\n"
    'distributed under the License is distributed on an "AS IS" BASIS,\n'
    "WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.\n"
    "See the License for the specific language governing permissions and\n"
    "limitations under the License."
)
_APACHE = requests_license_bytes().decode("utf-8")
_TEXTS = Path(__file__).resolve().parents[2] / "fixtures" / "license-texts"


@pytest.fixture(name="licenseid_db")
def licenseid_db_fixture() -> None:
    """Skip when the LicenseID database is not built (``licenseid update``)."""
    if not Path(get_default_db_path()).exists():
        pytest.skip("licenseid database not built -- run 'licenseid update'")


def _read(
    surface: str, tmp_path: Path, licence: bytes, stated: str | None = None
) -> ProjectMetadata:
    """The *surface*'s metadata of a project stating :data:`_NOTICE` as
    ``project.license.text`` beside the ``LICENSE`` *licence*; with *stated*,
    a ``license = {file = ...}`` table of that text instead."""
    table = f"text = '''{_NOTICE}'''"
    if stated is not None:
        (tmp_path / "STATED").write_text(stated, encoding="utf-8")
        table = 'file = "STATED"'
    write_pyproject(
        tmp_path, f'[project]\nname = "p"\nversion = "1"\nlicense = {{{table}}}\n'
    )
    (tmp_path / "LICENSE").write_bytes(licence)
    if surface == "cli":
        return read_pyproject(tmp_path / "pyproject.toml")[0]
    hatch_pm = hatchling_metadata_core.ProjectMetadata(str(tmp_path), PluginManager())
    return metadata_from_hatchling(hatch_pm, tmp_path)


@pytest.mark.usefixtures("licenseid_db")
def test_a_stated_notice_reads_alike_on_the_cli_and_the_hook(tmp_path: Path) -> None:
    """The notice stays the declared licence, from ``project.license.text``
    on both; the whole Apache 2.0 ``LICENSE`` is the concluded one."""
    licence = requests_license_bytes()
    cli = _read("cli", tmp_path, licence)
    hook = _read("hook", tmp_path, licence)
    for meta in (cli, hook):
        assert (meta.license_name, meta.license_concluded) == (_NOTICE, "Apache-2.0")
    # each names its own source, and the same field
    for meta in (cli, hook):
        assert meta.provenance["license"].endswith("| Field: project.license.text")
    assert cli.provenance["license_concluded"] == hook.provenance["license_concluded"]
    assert "| Rule: single-text |" in cli.provenance["license_concluded"]


@pytest.mark.usefixtures("licenseid_db")
@pytest.mark.parametrize(
    ("stated", "declared"),
    [(_NOTICE, _NOTICE), (_APACHE, "Apache-2.0")],
    ids=["notice", "identified"],
)
def test_a_license_file_table_is_named_alike_on_the_cli_and_the_hook(
    tmp_path: Path, stated: str, declared: str
) -> None:
    """A ``license = {file = ...}`` table is ``project.license`` on both
    surfaces, not ``project.license.text``, whether its text is kept as
    written or LicenseID identifies it."""
    licence = requests_license_bytes()
    for surface in ("cli", "hook"):
        meta = _read(surface, tmp_path, licence, stated)
        assert meta.license_name == declared
        field = meta.provenance["license"].split(" | ")[1]
        assert field == "Field: project.license"


@pytest.mark.usefixtures("licenseid_db")
@pytest.mark.parametrize("surface", ["cli", "hook"])
def test_a_file_of_several_licences_is_said_on_each_surface(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    """python-dateutil's ``LICENSE`` concludes nothing, said once."""
    licence = (_TEXTS / "python-dateutil-4.0.0-LICENSE").read_bytes()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        meta = _read(surface, tmp_path, licence)
    assert meta.license_concluded is None
    said = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "license-ambiguous/several-texts"
    ]
    assert said == [
        "FILE=LICENSE: holds several licences (Apache-2.0, BSD-3-Clause); "
        "none concluded from it"
    ]
