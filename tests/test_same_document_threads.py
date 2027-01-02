# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two threads that make the SBOM of one input at once each write the bytes
that one thread alone writes: the ids of a document are numbered for each
build, though both builds have one document id.

See also: ``tests/core/test_id_numbers.py`` (the numbers alone).
"""

from __future__ import annotations

import json
import subprocess
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import pytest

from pitloom.assemble import (
    embed_wheel_sbom,
    enrich_model,
    generate_env_sbom,
    generate_merged_sbom,
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.config_cascade import ConfigOverrides
from pitloom.core.creation import CreationMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import fragment_graph
from tests._merge_conflicts import element
from tests._wheel_fixtures import make_wheel
from tests._wheel_models import safetensors_bytes

pytestmark = pytest.mark.platform

_CREATED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_WAIT = 60.0
_REQUIRES = b"Requires-Dist: alpha>=1\nRequires-Dist: beta>=2\n"


def _put(path: Path, data: bytes) -> None:
    """Write *path* once: the other thread may be reading it."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def _project(tmp: Path, _name: str) -> str:
    folder = tmp / "project"
    _put(folder / "demo" / "__init__.py", b"")
    _put(folder / "demo" / "m.safetensors", safetensors_bytes())
    _put(
        folder / "pyproject.toml",
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
        b'[project]\nname = "demo"\nversion = "1.0"\n'
        b'dependencies = ["alpha>=1", "beta>=2"]\n',
    )
    return generate_project_sbom(folder, creation_metadata=_CREATED, offline=True)


def _env(_tmp: Path, _name: str) -> str:
    return generate_env_sbom(creation_metadata=_CREATED, offline=True)


def _wheel(tmp: Path, name: str) -> Path:
    model = {"demo/m.safetensors": safetensors_bytes()}
    metadata = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n" + _REQUIRES
    members = {**model, "demo-1.0.dist-info/METADATA": metadata}
    return make_wheel(tmp / name, extra=members)


def _wheel_sbom(tmp: Path, name: str) -> str:
    return generate_wheel_sbom(
        _wheel(tmp, name), creation_metadata=_CREATED, offline=True
    )


def _embedded(tmp: Path, name: str) -> str:
    wheel = _wheel(tmp, name)
    offline = ConfigOverrides(offline=True)
    embed_wheel_sbom(wheel, creation_metadata=_CREATED, overrides=offline)
    return wheel.read_bytes().hex()


def _model(tmp: Path) -> Path:
    path = tmp / "model" / "model.safetensors"
    _put(path, safetensors_bytes(metadata={"license": "mit"}))
    _put(path.with_name("README.md"), b"---\ndatasets:\n- squad\n- glue\n---\n# M\n")
    return path


def _model_sbom(tmp: Path, _name: str) -> str:
    return generate_model_sbom(_model(tmp), creation_metadata=_CREATED)


def _enrichment(tmp: Path, _name: str) -> str:
    return enrich_model(_model(tmp), creation_metadata=_CREATED)


def _merge(tmp: Path, _name: str) -> str:
    folder = tmp / "fragments"
    for number in range(3):
        stated = element(description=f"text {number}", software_packageVersion="1")
        _put(folder / f"{number}.json", json.dumps(fragment_graph([stated])).encode())
    return generate_merged_sbom(folder)


@pytest.fixture(name="listed", autouse=True)
def fixture_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    """An environment of three packages, none of them installed."""
    packages = [("alpha", ["beta", "gamma"]), ("beta", ["gamma"]), ("gamma", [])]
    nodes = [
        {
            "package": {"key": key, "package_name": key, "installed_version": "1.0"},
            "dependencies": [
                {
                    "key": other,
                    "package_name": other,
                    "installed_version": "1.0",
                    "required_version": ">=1",
                }
                for other in others
            ],
        }
        for key, others in packages
    ]
    answer = subprocess.CompletedProcess(["x"], 0, json.dumps(nodes).encode(), b"")
    monkeypatch.setattr("pitloom.extract.env._listing", lambda *_: answer)


@pytest.mark.parametrize(
    "make",
    [_project, _env, _wheel_sbom, _embedded, _model_sbom, _enrichment, _merge],
    ids=lambda make: make.__name__.strip("_"),
)
def test_two_threads_write_what_one_thread_writes(
    make: Callable[[Path, str], str], tmp_path: Path
) -> None:
    alone = make(tmp_path, "alone")
    both_begun = threading.Barrier(2)
    waited: list[int] = []
    add = Spdx3JsonExporter.add_creation_info

    def add_with_the_other(self: Spdx3JsonExporter, info: object) -> None:
        """Every builder's first element: each build has begun, and has all
        its other ids to number."""
        both_begun.wait(_WAIT)
        waited.append(threading.get_ident())
        add(self, info)  # type: ignore[arg-type]

    with mock.patch.object(Spdx3JsonExporter, "add_creation_info", add_with_the_other):
        with ThreadPoolExecutor(2) as pool:
            made = [pool.submit(make, tmp_path, name) for name in ("one", "two")]
            assert [one.result(_WAIT) == alone for one in made] == [True, True]
    assert len(set(waited)) == 2
