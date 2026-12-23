# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom id import`` leaves out the root package of an SBOM whose archive
states no name (the placeholder ``unknown``, no PURL), as a run's harvest
does, with one ``registry-identity-missing`` ``INFO:``; a real package
named ``unknown`` is still imported.

See also: tests/test_sdist_unknown_identity_registry.py and
tests/test_wheel_unknown_identity_registry.py (the run's own harvest),
test_registry_import.py (the import itself).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import json
import logging
import tarfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core.document import placeholder_identity
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.id_registry import PACKAGE_TYPE, IdRegistry
from pitloom.logging_config import CODE_ATTR
from tests._author_routes import hook_sbom
from tests.id_registry.surfaces_base import _run_cli

pytestmark = pytest.mark.platform

_SAID = "identity unknown (no name or placeholder name); not imported"
_CODE = "registry-identity-missing"
#: METADATA / PKG-INFO by case id; the first two state no name.
_METADATA = {
    "no-name": "Metadata-Version: 2.1\nVersion: 1.0\n",
    "legacy": "Metadata-Version: 2.1\nName: UNKNOWN\nVersion: 1.0\n",
    "named": "Metadata-Version: 2.1\nName: unknown\nVersion: 1.0\n",
}


def _sdist(folder: Path, stem: str, case: str) -> Path:
    path = folder / f"{stem}-1.0.tar.gz"
    with tarfile.open(path, "w:gz") as tf:
        for member, text in {"PKG-INFO": _METADATA[case], "m/__init__.py": ""}.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(f"{stem}-1.0/{member}")
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return path


def _wheel(folder: Path, stem: str, case: str) -> Path:
    path = folder / f"{stem}-1.0-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("m/__init__.py", "")
        zf.writestr(f"{stem}-1.0.dist-info/METADATA", _METADATA[case])
    return path


def _sbom(folder: Path, kind: str, stem: str, case: str) -> Path:
    if kind == "sdist":
        text = generate_project_sbom(_sdist(folder, stem, case))
    else:
        text = generate_wheel_sbom(_wheel(folder, stem, case))
    out = folder / f"{kind}-{stem}-{case}.spdx3.json"
    out.write_text(text, encoding="utf-8")
    return out


def _main(sbom: Path) -> dict[str, str]:
    graph = json.loads(sbom.read_text(encoding="utf-8"))["@graph"]
    (pkg,) = [e for e in graph if e["type"] == "software_Package"]
    assert isinstance(pkg, dict)
    return pkg


def _packages(reg: Path) -> dict[str, str]:
    elements = json.loads(reg.read_text(encoding="utf-8"))["elements"]
    return {k: e["spdxId"] for k, e in elements.get(PACKAGE_TYPE, {}).items()}


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")


@pytest.mark.parametrize("kind", ["sdist", "wheel"])
@pytest.mark.parametrize("case", ["no-name", "legacy"])
def test_import_leaves_a_nameless_archive_package_out(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
    case: str,
) -> None:
    """Two nameless archives, then a real ``unknown`` 1.0: only the real
    one holds ``unknown@1``, so a dependency on it gets its id."""
    reg = tmp_path / "ids.json"
    sboms = [_sbom(tmp_path, kind, stem, case) for stem in ("a", "b")]
    real = _sbom(tmp_path, kind, "c", "named")
    for sbom in [*sboms, real]:
        assert _run_cli(monkeypatch, ["id", "import", str(sbom), "-o", str(reg)]) == 0
    said = [line for line in capsys.readouterr().err.splitlines() if _SAID in line]
    assert said == [
        f"INFO: ID registry: package {_main(sbom)['spdxId']}: {_SAID} [{_CODE}]"
        for sbom in sboms
    ]
    assert _packages(reg) == {"unknown@1": _main(real)["spdxId"]}


@pytest.mark.parametrize("kind", ["sdist", "wheel"])
@pytest.mark.parametrize("case", sorted(_METADATA))
def test_import_reads_the_placeholder_the_build_writes(
    tmp_path: Path, kind: str, case: str
) -> None:
    """Drift guard: the SBOM a route builds for a nameless archive is what
    :func:`placeholder_identity` reads as one, and only that SBOM."""
    main = _main(_sbom(tmp_path, kind, "a", case))
    assert main["name"] == "unknown"
    assert placeholder_identity(main["name"], main.get("software_packageUrl")) is (
        case != "named"
    )


def _directory(tmp_path: Path, name: str) -> Path:
    project = tmp_path / "proj"
    (project / "unknown").mkdir(parents=True)
    (project / "unknown" / "__init__.py").write_bytes(b"")
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n'
        f'[project]\nname = "{name}"\nversion = "1.0"\n',
        encoding="utf-8",
    )
    return project


@pytest.mark.parametrize("route", ["project", "hook"])
@pytest.mark.parametrize("name", ["UNKNOWN", "unknown"])
def test_a_directory_project_named_unknown_is_imported(
    tmp_path: Path, route: str, name: str
) -> None:
    """A directory project (CLI and library path, or the Hatchling hook)
    named ``unknown`` names itself: it has a PURL, so ``id import`` records
    it under the key a run looks it up by. One that states only the
    placeholder ``UNKNOWN`` names none, as a nameless archive: no PURL,
    left out."""
    project = _directory(tmp_path, name)
    text = generate_project_sbom(project) if route == "project" else hook_sbom(project)
    sbom = tmp_path / "dir.spdx3.json"
    sbom.write_text(text, encoding="utf-8")
    main = _main(sbom)
    named = name == "unknown"
    purl = main.get("software_packageUrl")
    assert purl == ("pkg:pypi/unknown@1.0" if named else None)
    assert placeholder_identity(main["name"], purl) is not named
    registry = IdRegistry.new("proj")
    registry.import_sbom(sbom)
    imported = registry.elements.get((PACKAGE_TYPE, "unknown@1"))
    assert (imported and imported.spdx_id) == (main["spdxId"] if named else None)


def test_a_left_out_root_id_is_never_minted(tmp_path: Path) -> None:
    """The root's id stays reserved: a later mint in the adopted namespace
    does not hand it to another package."""
    root = spdx3.software_Package(
        spdxId=f"{_NS}#Package-5", name="unknown", creationInfo=_CI
    )
    other = spdx3.software_Package(
        spdxId=f"{_NS}#Dependency", name="demo", creationInfo=_CI
    )
    registry = IdRegistry.new("proj")
    registry.import_sbom(_document(tmp_path / "doc.json", root, other))
    assert registry.namespace == _NS
    assert (PACKAGE_TYPE, "unknown") not in registry.elements
    assert registry.id_counters.get("Package") == 5


_NS = "https://example.org/doc"
_CI = spdx3.CreationInfo(
    specVersion="3.0.1",
    created=datetime(2026, 1, 1, tzinfo=timezone.utc),
    createdBy=[f"{_NS}#SoftwareAgent-1"],
)


def _document(
    path: Path, root: spdx3.software_Package, other: spdx3.software_Package
) -> Path:
    """An SBOM whose one root is *root*, *other* beside it."""
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(_CI)
    exporter.add_agent(
        spdx3.SoftwareAgent(
            spdxId=f"{_NS}#SoftwareAgent-1", name="Pitloom", creationInfo=_CI
        )
    )
    exporter.add_package(root)
    exporter.add_package(other)
    sbom = spdx3.software_Sbom(
        spdxId=f"{_NS}#Sbom-1", creationInfo=_CI, rootElement=[root.spdxId]
    )
    exporter.add_sbom(sbom)
    exporter.add_document(
        spdx3.SpdxDocument(spdxId=_NS, creationInfo=_CI, rootElement=[sbom.spdxId])
    )
    path.write_text(exporter.to_json(), encoding="utf-8")
    return path


def _package(
    number: int, name: str, purl: str | None = None, version: str = "1.0"
) -> spdx3.software_Package:
    pkg = spdx3.software_Package(
        spdxId=f"{_NS}#Package-{number}", name=name, creationInfo=_CI
    )
    pkg.software_packageVersion = version
    if purl is not None:
        pkg.software_packageUrl = purl
    return pkg


_DEPENDENCY = ("unknown@2", f"{_NS}#Package-2")
_MODEL = spdx3.ai_AIPackage(spdxId=f"{_NS}#Package-1", name="unknown", creationInfo=_CI)


@pytest.mark.parametrize(
    ("root", "key"),
    [
        (_package(1, "unknown"), None),
        (_package(1, "Unknown"), None),  # PEP 503: the same key
        (_package(1, " UNKNOWN "), None),
        (_package(1, "UNKNOWN", "pkg:pypi/unknown@1.0"), "unknown@1"),
        (_package(1, " "), None),
        (_package(1, "unknown", "pkg:pypi/unknown@1.0"), "unknown@1"),
        (_package(1, "demo"), "demo@1"),
        (_MODEL, "not a package"),
    ],
    ids=[
        "placeholder",
        "case",
        "legacy",
        "legacy-purl",
        "blank",
        "purl",
        "named",
        "model",
    ],
)
def test_only_a_root_package_of_placeholder_identity_is_left_out(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    root: spdx3.software_Package,
    key: str | None,
) -> None:
    """The root decides, not the name alone: a dependency ``unknown`` with
    no PURL (Package-2) is a real package, always imported. *key*: the
    root's package key when imported, ``None`` when left out."""
    sbom = _document(tmp_path / "doc.json", root, _package(2, "unknown", version="2"))
    registry = IdRegistry.new("proj")
    caplog.set_level(logging.INFO, logger="pitloom")
    registry.import_sbom(sbom)
    packages = {
        name: entry.spdx_id
        for (type_name, name), entry in registry.elements.items()
        if type_name == PACKAGE_TYPE
    }
    expected = dict([_DEPENDENCY])
    if key is not None and root is not _MODEL:
        expected[key] = str(root.spdxId)
    assert packages == expected
    said = [r for r in caplog.records if getattr(r, CODE_ATTR, None) == _CODE]
    assert len(said) == (1 if key is None else 0)
