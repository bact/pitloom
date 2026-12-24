# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for
:func:`pitloom.extract._core_metadata_license.core_metadata_license_with_source`,
the one licence-header rule shared by the sdist, wheel, installed-project
and installed-dependency readers.
"""

from __future__ import annotations

import email
import importlib.metadata
import io
import tarfile
import zipfile
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import deps_installed
from pitloom.assemble.spdx3.deps import _finish_dependency_enrichment
from pitloom.assemble.spdx3.deps_license import apply_dependency_license
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._core_metadata import (
    archive_metadata_source,
    first_license,
    folder_metadata_source,
    license_or_classifier,
)
from pitloom.extract._core_metadata_license import core_metadata_license_with_source
from pitloom.extract._dependency_licences import DependencyLicence
from pitloom.extract._license_entries import file_origin
from pitloom.extract.project.installed import _parse_installed_metadata
from pitloom.extract.project.sdist import _parse_pkg_info, read_sdist
from pitloom.extract.wheel import _populate_metadata_from_email
from tests._lfs import lfs_pointer_bytes
from tests._license_graph import graph_of, license_targets, project_graph
from tests.assemble.conftest import _make_ci

_BASE = "Metadata-Version: 2.4\nName: pkg\nVersion: 1.0.0\n"
#: A licence file not pulled from Git LFS, as a build backend writes it into
#: a header (folded by 8 spaces, as hatchling and setuptools fold).
_POINTER = "\n        ".join(lfs_pointer_bytes(b"Acme terms\n").decode().splitlines())

#: (extra headers, licence every reader must agree on; ``None`` = absent or
#: empty), one case per boundary of the rule.
_CASES = [
    pytest.param("License-Expression: MIT\n", "MIT", id="expression-only"),
    pytest.param(
        "License-Expression: MIT\nLicense: Apache-2.0\n", "MIT", id="expression-wins"
    ),
    pytest.param("License: Apache-2.0\n", "Apache-2.0", id="legacy-only"),
    pytest.param("", None, id="neither"),
    pytest.param("License-Expression: \n", None, id="empty-expression"),
    pytest.param("License: \n", None, id="empty-legacy"),
    pytest.param(
        "License-Expression: \nLicense: Apache-2.0\n",
        "Apache-2.0",
        id="empty-then-legacy",
    ),
]


def _msg(extra: str) -> email.message.Message:
    return email.message_from_string(_BASE + extra)


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        ("License-Expression: MIT\n", "MIT"),
        ("License-Expression: MIT\nLicense: Apache-2.0\n", "MIT"),
        ("License: Apache-2.0\n", "Apache-2.0"),
        ("", None),
        ("License-Expression: \n", ""),
        ("License: \n", ""),
        ("License-Expression: \nLicense: Apache-2.0\n", "Apache-2.0"),
        ("License: \n \n", ""),  # folded, whitespace only: blank
        ("License-Expression: \xa0\nLicense: Apache-2.0\n", "Apache-2.0"),
        # a writer's fold before each continuation line is not the text's
        ("License: a\n        b\n", "a\nb"),  # 8 spaces: setuptools, hatchling
        ("License: a\n        b\n        \n", "a\nb\n"),  # setuptools' last
        ("License: a\n       |b\n       |  c\n", "a\nb\n  c"),  # 7 and |
        ("License: a\n\tb\n", "a\nb"),  # RFC 5322
        ("License: a\n          b\n", "a\n  b"),  # inner indent kept
        # a whole Git LFS pointer is no licence: absent, not blank
        (f"License: {_POINTER}\n", None),
        (f"License-Expression: {_POINTER}\n", None),
        (f"License-Expression: {_POINTER}\nLicense: MIT\n", "MIT"),
    ],
)
def test_core_metadata_license_is_tri_state(extra: str, expected: str | None) -> None:
    """Absent is ``None``; declared-but-empty is ``""``, not ``None``."""
    assert (
        core_metadata_license_with_source(_msg(extra), file_origin("s"))[0] == expected
    )


@pytest.mark.parametrize(("extra", "expected"), _CASES)
def test_sdist_pkg_info_reads_license_expression(
    extra: str, expected: str | None
) -> None:
    metadata = _parse_pkg_info(
        _BASE + extra, folder_metadata_source("PKG-INFO", "x.egg-info")
    )
    assert metadata.license_name == expected
    assert ("license" in metadata.provenance) is bool(expected)


@pytest.mark.parametrize("suffix", [".tar.gz", ".zip"])
def test_read_sdist_reads_license_expression(tmp_path: Path, suffix: str) -> None:
    """Both archive kinds, with both headers present: the expression wins."""
    pkg_info = _BASE + "License-Expression: MIT\nLicense: Apache-2.0\n"
    sdist = tmp_path / f"pkg-1.0.0{suffix}"
    if suffix == ".zip":
        with zipfile.ZipFile(sdist, "w") as zf:
            zf.writestr("pkg-1.0.0/PKG-INFO", pkg_info)
    else:
        data = pkg_info.encode()
        with tarfile.open(sdist, "w:gz") as tf:
            info = tarfile.TarInfo("pkg-1.0.0/PKG-INFO")
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    metadata = read_sdist(sdist).metadata
    assert metadata.license_name == "MIT"
    assert "license" in metadata.provenance


_MIT = "License :: OSI Approved :: MIT License"

#: Classifier cases for the end-to-end drift guard: the weak cascade and
#: exactly one relationship. (extra headers, expected licence targets)
_CLASSIFIER_CASES = [
    pytest.param(f"Classifier: {_MIT}\n", ["MIT"], id="classifier-only"),
    pytest.param(f"License: UNKNOWN\nClassifier: {_MIT}\n", ["MIT"], id="weak-license"),
    pytest.param(f"License: MIT\nClassifier: {_MIT}\n", ["MIT"], id="license-wins"),
    pytest.param(f"License: NONE\nClassifier: {_MIT}\n", ["NONE"], id="none-ends"),
    pytest.param(f"License: \n \nClassifier: {_MIT}\n", ["MIT"], id="folded-blank"),
    pytest.param(
        f"License-Expression: \xa0\nClassifier: {_MIT}\n",
        ["MIT"],
        id="nbsp-expression",
    ),
    pytest.param(
        "License-Expression: \xa0\nLicense: MIT\n", ["MIT"], id="nbsp-then-legacy"
    ),
    pytest.param("License: UNKNOWN\n", ["NOASSERTION"], id="weak-alone"),
    pytest.param(
        "License-Expression: UNKNOWN\nLicense: Apache-2.0\n",
        ["Apache-2.0"],
        id="weak-expression-then-legacy",
    ),
    pytest.param("License: a\n        b\n", ["a\nb"], id="folded-text"),
    # text indented by 8 itself (numpy's BSD): the fold goes, the indent stays
    pytest.param(
        "License: a\n                b\n", ["a\n        b"], id="indented-text"
    ),
    # blank first line, every line indented (the Apache LICENSE):
    # importlib.metadata's dedent would strip the indent too
    pytest.param(
        "License: \n        \n          A\n          b\n",
        ["A\n  b"],
        id="blank-first-line",
    ),
    # folded with 9 spaces (numpy): a blank line is left as one space
    pytest.param(
        "License: a\n         \n         b\n", ["a\n\n b"], id="nine-space-fold"
    ),
    pytest.param("Classifier: Topic :: Utilities\n", [], id="no-license"),
    # a Git LFS pointer the build backend read as the licence file's text
    pytest.param(f"License: {_POINTER}\n", [], id="pointer-alone"),
    pytest.param(
        f"License: {_POINTER}\nClassifier: {_MIT}\n", ["MIT"], id="pointer-classifier"
    ),
    pytest.param(
        f"License-Expression: {_POINTER}\nLicense: Apache-2.0\n",
        ["Apache-2.0"],
        id="pointer-expression-then-legacy",
    ),
]


@pytest.mark.parametrize(
    ("primary", "expected"),
    [
        (None, ("MIT License", True)),
        ("  ", ("MIT License", True)),  # blank is absent
        ("unknown", ("MIT License", True)),  # weak
        ("NONE", ("NONE", False)),  # a statement
        ("Apache-2.0", ("Apache-2.0", False)),
    ],
)
def test_license_or_classifier(
    primary: str | None, expected: tuple[str | None, bool]
) -> None:
    assert license_or_classifier(primary, ["Topic :: Utilities", _MIT]) == expected


@pytest.mark.parametrize(
    ("candidates", "expected"),
    [
        (["UNKNOWN", "NOASSERTION", "MIT"], 2),  # weak gives way
        (["UNKNOWN", "NOASSERTION", None], 0),  # the first weak one
        (["", None, "NONE"], 2),  # NONE is a statement
        ([None, " "], None),  # none states any
    ],
)
def test_first_license(candidates: list[str | None], expected: int | None) -> None:
    assert first_license(candidates) == expected


_CONCLUDABLE = (["MIT"], ["Apache-2.0"], ["NONE"])
#: The headers state two licences: the first is declared, none concluded.
_DIFFER = (
    "License-Expression: MIT\nLicense: Apache-2.0\n",
    f"License: NONE\nClassifier: {_MIT}\n",
)


def _dependency_targets(
    metadata_text: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[list[str], list[str]]:
    """The licence targets and the provenance of each licence a dependency
    records, through the real cascade (installed metadata, offline), from a
    real installed ``.dist-info``."""
    dist_info = tmp_path / "pkg-1.0.0.dist-info"
    dist_info.mkdir()
    (dist_info / "METADATA").write_text(metadata_text, encoding="utf-8")
    installed = importlib.metadata.PathDistribution(dist_info)
    monkeypatch.setattr(deps_installed, "distribution", lambda _name: installed)
    sources: list[str] = []
    real = apply_dependency_license

    def spy(metadata: DependencyLicence, *args: Any, **kw: Any) -> bool:
        sources.append(metadata.entry)
        return real(metadata, *args, **kw)

    monkeypatch.setattr(deps_installed, "apply_dependency_license", spy)
    doc_uuid = compute_doc_uuid("dep", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    exporter.add_creation_info(ci)
    package = spdx3.software_Package(
        spdxId="https://x/1#Package-1", name="pkg", creationInfo=ci
    )
    exporter.add_package(package)
    _finish_dependency_enrichment(
        "pkg", "1.0.0", package, ci, "dep", doc_uuid, exporter, offline=True
    )
    targets = license_targets(graph_of(exporter), ("hasDeclaredLicense",))
    return targets, sources


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        *(
            pytest.param(c.values[0], [c.values[1]] if c.values[1] else [], id=c.id)
            for c in _CASES
        ),
        *_CLASSIFIER_CASES,
    ],
)
def test_license_readers_agree(
    extra: str, expected: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Drift guard, end to end: the sdist, wheel, installed-project and
    installed-dependency readers record the same licence for one METADATA,
    through each one's own cascade, declared by one relationship, and name
    the classifier in provenance when one was used."""
    msg = _msg(extra)
    readers = {
        "sdist": _parse_pkg_info(
            _BASE + extra,
            archive_metadata_source("PKG-INFO", "a.tgz", "sdist PKG-INFO"),
        ),
        "wheel": ProjectMetadata(name="pkg"),
        "installed": _parse_installed_metadata(
            msg, folder_metadata_source("METADATA", "x.dist-info")
        ),
    }
    _populate_metadata_from_email(
        readers["wheel"],
        readers["wheel"].provenance,
        msg,
        archive_metadata_source("METADATA", "a.whl", "wheel METADATA"),
    )
    for metadata in readers.values():
        metadata.version = "1.0.0"
    dependency, sources = _dependency_targets(_BASE + extra, tmp_path, monkeypatch)
    assert dependency == expected
    for metadata in readers.values():
        graph = project_graph(metadata)
        declared, concluded = (
            license_targets(
                [e for e in graph if e.get("relationshipType") in (None, kind)]
            )
            for kind in ("hasDeclaredLicense", "hasConcludedLicense")
        )
        assert declared == expected
        # The main package also concludes it, unless it is free text, says
        # nothing was asserted, or another header differs.
        stands = expected in _CONCLUDABLE and extra not in _DIFFER
        assert concluded == (expected if stands else [])
    from_classifier = {
        m.provenance.get("license", "").endswith("Field: Classifier")
        for m in readers.values()
    } | {sources[0].endswith("Field: Classifier")}
    # The classifier is used when it is all the metadata states (its name is
    # read as the id it names, MIT): no stated licence beside it, no NONE.
    used = _MIT in extra and "License: MIT" not in extra
    assert from_classifier == {used and expected != ["NONE"]}


@pytest.mark.parametrize(
    ("layout", "member"),
    [
        ("pkg-1.0.dist-info", "METADATA"),
        ("pkg-1.0-py3.10.egg-info", "PKG-INFO"),
        ("pkg-1.0-py3.10.egg-info", ""),  # one file: an old distutils install
    ],
)
def test_installed_metadata_is_read_from_every_layout(
    layout: str, member: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / layout
    target = path / member if member else path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("Metadata-Version: 1.0\nName: pkg\nLicense: MIT\n", "utf-8")
    installed = importlib.metadata.PathDistribution(path)
    monkeypatch.setattr(deps_installed, "distribution", lambda _name: installed)
    assert deps_installed.get_pkg_metadata("pkg")["License"] == "MIT"
