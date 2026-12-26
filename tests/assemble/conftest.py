# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Shared test helpers for tests/assemble/.

Fixtures and helpers shared by multiple modules in this directory:

- ``_FakeMetadata`` -- installed-distribution stand-in for the
  ``test_deps_enrichment_*`` modules.
- ``_make_dummy_wheel`` / ``_SAMPLE_SPDX3_JSON`` -- minimal wheel and SBOM
  for the ``test_embed_*`` modules.
- ``_embed_sbom_entry`` -- embeds a raw SBOM entry into a wheel for the
  verify/validate-wheel CLI tests.
- ``_DOC_NAME`` / ``_DOC_UUID`` / ``_make_ci`` -- document identity and
  CreationInfo for the ``test_annotation_provenance_*`` and
  ``test_spdx3_dataset_*`` modules.
- ``_make_subject`` -- annotation subject for the
  ``test_annotation_provenance_*`` modules.
- ``_make_meta`` -- model metadata for the ``test_spdx3_dataset_*`` modules.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import os
import tarfile
import zipfile
from collections.abc import Iterator, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

import pytest
from licenseid import get_default_db_path
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._wheel_sbom_location import find_dist_info_prefix
from pitloom.core.dataset_metadata import DatasetMetadata
from pitloom.core.models import compute_doc_uuid, generate_spdx_id
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

_DOC_NAME = "testproject"
_DOC_UUID = compute_doc_uuid("testproject", "1.0", [])


def _make_ci() -> spdx3.CreationInfo:
    ci = spdx3.CreationInfo(
        specVersion="3.0.1",
        created=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    # createdBy is required for serialisation; use a dummy spdxId.
    person = spdx3.Person(
        spdxId=generate_spdx_id("Person", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID),
        name="Test",
        creationInfo=ci,
    )
    ci.createdBy = [require_spdx_id(person)]
    return ci


def _make_subject(
    exporter: Spdx3JsonExporter, ci: spdx3.CreationInfo
) -> spdx3.software_Package:
    pkg = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID),
        name="dep",
        creationInfo=ci,
    )
    exporter.add_package(pkg)
    return pkg


def _make_meta(**kwargs) -> DatasetMetadata:  # type: ignore[no-untyped-def]
    return DatasetMetadata(name="Test Dataset", **kwargs)


class _FakeMetadata:
    """Minimal stand-in for the :class:`email.message.Message` that
    ``deps_installed.get_pkg_metadata`` parses from raw ``METADATA``: give
    multi-line values folded as written. ``__contains__`` is real, so production code's
    ``pkg_meta_get()`` (see ``pitloom.extract._extract_utils``) works
    against it without hitting ``__getitem__``'s missing-key path."""

    def __init__(
        self,
        fields: dict[str, str],
        project_urls: list[str] | None = None,
        license_files: list[str] | None = None,
        classifiers: list[str] | None = None,
    ):
        self._fields = fields
        self._project_urls = project_urls or []
        self._license_files = license_files or []
        self._classifiers = classifiers or []

    def __len__(self) -> int:
        return len(self._fields)

    def __contains__(self, item: str) -> bool:
        return item in self._fields

    def __getitem__(self, key: str) -> str:
        return cast(str, self._fields.get(key))

    def __iter__(self) -> Iterator[str]:
        return iter(self._fields)

    def get_all(self, name: str, failobj: Any = None) -> Any:
        if name == "Project-URL":
            return self._project_urls
        if name == "License-File":
            return self._license_files
        if name == "Classifier":
            return self._classifiers or failobj
        return [self._fields[name]] if name in self._fields else failobj

    @property
    def json(self) -> dict[str, Any]:
        return dict(self._fields)


_SAMPLE_SPDX3_JSON = json.dumps(
    {
        "@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld",
        "@graph": [
            {
                "type": "SpdxDocument",
                "spdxId": "https://spdx.org/spdxdocs/sample-doc-123",
                "name": "sample",
                "specVersion": "3.0.1",
                "profileConformance": ["core", "software"],
                "creationInfo": "_:creationInfo1",
                "rootElement": ["https://spdx.org/spdxdocs/sample-doc-123/package"],
            },
            {
                "type": "CreationInfo",
                "@id": "_:creationInfo1",
                "specVersion": "3.0.1",
                "createdBy": ["https://spdx.org/spdxdocs/sample-doc-123/agent"],
                "created": "2026-08-14T00:00:00Z",
            },
            {
                "type": "software_Package",
                "spdxId": "https://spdx.org/spdxdocs/sample-doc-123/package",
                "name": "demo_pkg",
                "software_packageVersion": "1.0.0",
                "software_packageUrl": "pkg:pypi/demo-pkg@1.0.0",
            },
            {
                "type": "SoftwareAgent",
                "spdxId": "https://spdx.org/spdxdocs/sample-doc-123/agent",
                "name": "Pitloom",
            },
        ],
    }
)


class _FakePackagePath:
    """Minimal stand-in for ``importlib.metadata.PackagePath``: *path* in
    the installed tree, its content written under *root*."""

    def __init__(self, root: Path, path: str, content: str | None):
        self._path = path
        self._file = root / path
        self._file.parent.mkdir(parents=True, exist_ok=True)
        if content is None:  # a directory: present, but no file to read
            self._file.mkdir()
        else:
            self._file.write_bytes(content.encode("utf-8"))

    @property
    def name(self) -> str:
        return self._path.rsplit("/", maxsplit=1)[-1]

    def __str__(self) -> str:
        return self._path

    def locate(self) -> Path:
        return self._file


# pylint: disable-next=too-few-public-methods
class _FakeDistribution:
    def __init__(self, root: Path, files: list[_FakePackagePath] | None):
        self._root = root
        self.files = files

    def locate_file(self, path: str) -> Path:
        return self._root / path

    def read_text(self, name: str) -> str | None:
        """The ``RECORD``, if any; no other file."""
        if name != "RECORD" or self.files is None:
            return None
        return "".join(f"{file},,\n" for file in self.files)


def _spdx3_json_with_subject(
    name: str | None,
    version: str | None,
    *,
    subject_type: str = "software_Package",
    pitloom_sbom_types: list[str] | None = None,
) -> str:
    """Render a minimal valid SPDX3 JSON-LD ``SpdxDocument`` ->
    ``software_Sbom`` -> subject-package id-chain, with a controllable
    subject *name*/*version* -- unlike `_SAMPLE_SPDX3_JSON`, which is
    hardcoded to ``demo_pkg``/``1.0.0``. Used by
    `test_verify_wheel_cli.py`'s name/version cross-check tests.

    *name*/*version* of ``None`` omit that field from the subject node
    entirely (e.g. to model an `ai_AIPackage`-shaped subject with no
    `software_packageVersion`). *pitloom_sbom_types* makes it a Pitloom SBOM
    of those ``software_sbomType`` values (a Pitloom ``SoftwareAgent`` and
    the types on the ``software_Sbom``).
    """
    subject: dict[str, Any] = {
        "type": subject_type,
        "spdxId": "https://spdx.org/spdxdocs/sample-doc-123/subject",
    }
    if name is not None:
        subject["name"] = name
    if version is not None:
        subject["software_packageVersion"] = version
    sbom: dict[str, Any] = {
        "type": "software_Sbom",
        "spdxId": "https://spdx.org/spdxdocs/sample-doc-123/sbom",
        "rootElement": [subject["spdxId"]],
    }
    graph: list[dict[str, Any]] = [
        {
            "type": "SpdxDocument",
            "spdxId": "https://spdx.org/spdxdocs/sample-doc-123",
            "rootElement": ["https://spdx.org/spdxdocs/sample-doc-123/sbom"],
        },
        sbom,
        subject,
    ]
    if pitloom_sbom_types is not None:
        sbom["software_sbomType"] = pitloom_sbom_types
        graph.append({"type": "SoftwareAgent", "spdxId": "urn:a", "name": "Pitloom"})
    return json.dumps(
        {"@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld", "@graph": graph}
    )


def _resolve_zip_time() -> tuple[int, int, int, int, int, int]:
    """Return a deterministic (year, month, day, hour, min, sec) for ZipInfo.

    Honours SOURCE_DATE_EPOCH when set, clamping pre-1980 timestamps to the
    ZIP-format minimum (1980, 1, 1, 0, 0, 0).
    """
    raw_epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if raw_epoch:
        try:
            ts = int(raw_epoch)
            dt = datetime.fromtimestamp(ts, tz=timezone.utc)
            if dt.year >= 1980:
                return (dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)
            return (1980, 1, 1, 0, 0, 0)
        except (ValueError, OverflowError, OSError):
            pass
    return (2026, 1, 1, 0, 0, 0)


def _embed_sbom_entry(
    wheel_path: Path, sbom_basename: str, content: str = _SAMPLE_SPDX3_JSON
) -> None:
    """Add a ``.dist-info/sboms/<sbom_basename>`` entry to *wheel_path*
    with arbitrary *content* (defaults to the standard sample fixture).

    Unlike `embed-wheel` itself (which always appends `.spdx3.json`), this
    writes whatever basename/content is given verbatim -- needed by
    `test_verify_wheel_cli.py`/`test_validate_wheel_cli.py` to construct
    deliberately non-conventional-extension or invalid-content fixtures
    that `embed-wheel`'s own self-correction makes otherwise unreachable.

    Reuses production's own `find_dist_info_prefix` (rather than a
    second, test-only dist-info-detection algorithm) so this fixture
    can't silently diverge from what `find_embedded_sbom` actually looks
    for -- a single append-mode ZipFile handle can both read the
    existing namelist and write the new entry.
    """
    with zipfile.ZipFile(wheel_path, "a") as zf:
        dist_info = find_dist_info_prefix(zf, wheel_path)
        zinfo = zipfile.ZipInfo(
            f"{dist_info}sboms/{sbom_basename}", date_time=_resolve_zip_time()
        )
        zinfo.compress_type = zipfile.ZIP_DEFLATED
        zinfo.external_attr = 0o600 << 16
        zf.writestr(zinfo, content)


# pylint: disable-next=too-many-locals
def _make_dummy_wheel(
    directory: Path,
    name: str = "demo_pkg",
    version: str = "1.0.0",
    requires_dist: tuple[str, ...] = (),
    license_expression: str | None = None,
    extra_members: Mapping[str, bytes] | None = None,
) -> Path:
    """Create a minimal valid wheel with a valid RECORD file, declaring
    each *requires_dist* entry as a ``Requires-Dist`` header and any
    *license_expression* as a ``License-Expression`` header; *extra_members*
    adds files (arcname -> bytes), each listed in RECORD."""
    directory.mkdir(parents=True, exist_ok=True)
    wheel_filename = f"{name}-{version}-py3-none-any.whl"
    wheel_path = directory / wheel_filename
    dist_info = f"{name}-{version}.dist-info"

    init_code = b"__version__ = '1.0.0'\n"
    metadata_content = (
        f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
        + (f"License-Expression: {license_expression}\n" if license_expression else "")
        + "".join(f"Requires-Dist: {req}\n" for req in requires_dist)
    ).encode()
    wheel_content = (
        b"Wheel-Version: 1.0\n"
        b"Generator: test\n"
        b"Root-Is-Purelib: true\n"
        b"Tag: py3-none-any\n"
    )

    def _rec_entry(arcname: str, payload: bytes) -> str:
        d = hashlib.sha256(payload).digest()
        h = base64.urlsafe_b64encode(d).decode("ascii").rstrip("=")
        return f"{arcname},sha256={h},{len(payload)}"

    extras = dict(extra_members or {})
    records = [
        *(_rec_entry(arc, payload) for arc, payload in extras.items()),
        _rec_entry(f"{name}/__init__.py", init_code),
        _rec_entry(f"{dist_info}/METADATA", metadata_content),
        _rec_entry(f"{dist_info}/WHEEL", wheel_content),
        f"{dist_info}/RECORD,,",
    ]
    record_content = "\n".join(records).encode("utf-8") + b"\n"
    fixed_time = _resolve_zip_time()

    with zipfile.ZipFile(wheel_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, payload in (
            *extras.items(),
            (f"{name}/__init__.py", init_code),
            (f"{dist_info}/METADATA", metadata_content),
            (f"{dist_info}/WHEEL", wheel_content),
            (f"{dist_info}/RECORD", record_content),
        ):
            zinfo = zipfile.ZipInfo(arcname, date_time=fixed_time)
            zinfo.compress_type = zipfile.ZIP_DEFLATED
            zinfo.external_attr = 0o600 << 16
            zf.writestr(zinfo, payload)

    return wheel_path


def _make_sdist(
    tmp_path: Path,
    pyproject_tail: str = "",
    *,
    members: dict[str, bytes | None] | None = None,
    fmt: str = "tar",
) -> Path:
    """Create a minimal ``demo-1.0.0`` sdist with PKG-INFO and pyproject.toml.

    *pyproject_tail* is appended to its ``pyproject.toml`` (e.g. a
    ``[tool.pitloom]`` table); *members* adds or replaces members by path
    under ``demo-1.0.0/`` (a name with ``/`` nests; a leading ``/`` puts it
    at the archive root instead; ``None`` drops it). *fmt* is ``"tar"``
    (``.tar.gz``) or ``"zip"``. The same arguments give the same bytes: the
    SBOM states the file's hash.
    """
    entries = {
        "PKG-INFO": b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0.0\n",
        "pyproject.toml": (
            '[project]\nname = "demo"\nversion = "1.0.0"\n' + pyproject_tail
        ).encode("utf-8"),
        **(members or {}),
    }
    names = {
        (name[1:] if name.startswith("/") else f"demo-1.0.0/{name}"): data
        for name, data in entries.items()
        if data is not None
    }
    if fmt == "zip":
        sdist_path = tmp_path / "demo-1.0.0.zip"
        with zipfile.ZipFile(sdist_path, "w") as zf:
            for name, data in names.items():
                zf.writestr(zipfile.ZipInfo(name), data)
        return sdist_path
    sdist_path = tmp_path / "demo-1.0.0.tar.gz"
    with (
        gzip.GzipFile(sdist_path, "wb", mtime=0) as packed,
        tarfile.open(fileobj=packed, mode="w") as tf,
    ):
        for name, data in names.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return sdist_path


@pytest.fixture(name="licenseid_db_path")
def licenseid_db_path_fixture() -> Path:
    """Skip if the LicenseID database has not been built yet.

    Build with: ``licenseid update``. Only a missing file skips: a database
    that exists but cannot be opened must fail the tests, not hide.
    """
    db = Path(get_default_db_path())
    if not db.exists():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    return db
