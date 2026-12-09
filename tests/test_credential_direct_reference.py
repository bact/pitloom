# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential in a dependency's direct URL is written nowhere in the
SBOM, so no ``credentials-unsafe`` line fires for it and the refusing mode
writes the SBOM (ruled 2026-12-09, step 5: "A accept and document"): at
every provenance format and detail; through a lock file's archive or VCS
entry, a wheel's ``Requires-Dist`` and an sdist's ``PKG-INFO``.

See also: tests/test_credential_surfaces.py (the values that are written,
and their lines).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import logging
import tarfile
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core.config import PitloomConfig
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.provenance import ProvenanceConfig
from pitloom.logging_config import CODE_ATTR
from tests._author_routes import write_wheel

pytestmark = pytest.mark.platform  # files

_SECRET = "S3CRET"
_URL = f"https://user:{_SECRET}@example.org/demo-1.0.tar.gz"
_REFUSE = PitloomConfig(url_credentials="refuse")
_Z = "0" * 64
_SETTINGS = [
    (fmt, detail)
    for fmt in ("annotation", "comment", "both")
    for detail in ("full", "minimal")
]


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [str(getattr(r, CODE_ATTR, "")) for r in caplog.records]


def _quiet(caplog: pytest.LogCaptureFixture, sbom: str) -> None:
    assert _SECRET not in sbom
    assert not [c for c in _codes(caplog) if c.startswith("credentials-unsafe")]
    assert _SECRET not in caplog.text


@pytest.mark.parametrize(("fmt", "detail"), _SETTINGS)
def test_a_project_direct_reference_is_not_written(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, fmt: str, detail: str
) -> None:
    (tmp_path / "pyproject.toml").write_bytes(
        b'[project]\nname = "demo2"\nversion = "1.0"\n'
        + f'dependencies = ["demo @ {_URL}"]\n'.encode()
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_project_sbom(
            tmp_path,
            offline=True,
            pitloom_config=_REFUSE,
            provenance=ProvenanceConfig(format=fmt, detail=detail),
        )
    _quiet(caplog, sbom)


@pytest.mark.parametrize("entry", ["archive", "vcs"])
def test_a_lock_entry_with_a_credential_is_not_written(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, entry: str
) -> None:
    source = {
        "archive": f'archive = {{ url = "{_URL}", hashes = {{ sha256 = "{_Z}" }} }}',
        "vcs": f'vcs = {{ type = "git", url = "{_URL}", commit-id = "{"a" * 40}" }}',
    }[entry]
    (tmp_path / "pyproject.toml").write_bytes(
        b'[project]\nname = "demo2"\nversion = "1.0"\ndependencies = ["demo"]\n'
    )
    (tmp_path / "pylock.toml").write_bytes(
        (
            'lock-version = "1.0"\ncreated-by = "test"\n'
            f'[[packages]]\nname = "demo"\nversion = "1.0"\n{source}\n'
        ).encode()
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_project_sbom(tmp_path, offline=True, pitloom_config=_REFUSE)
    _quiet(caplog, sbom)


def test_a_wheel_requires_dist_url_is_not_written(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    wheel = write_wheel(
        tmp_path,
        f"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nRequires-Dist: x @ {_URL}\n",
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_wheel_sbom(
            wheel, offline=True, credentials=CredentialPolicy(refuse=True)
        )
    _quiet(caplog, sbom)


def test_an_sdist_requires_dist_url_is_not_written(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    data = (
        f"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nRequires-Dist: x @ {_URL}\n"
    ).encode()
    path = tmp_path / "demo-1.0.tar.gz"
    with tarfile.open(path, "w:gz") as tf:
        info = tarfile.TarInfo(name="demo-1.0/PKG-INFO")
        info.size = len(data)
        info.mtime = 0
        tf.addfile(info, io.BytesIO(data))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_project_sbom(path, offline=True, pitloom_config=_REFUSE)
    _quiet(caplog, sbom)
