# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The acquisition record of a PyPI URL target's SBOM
(:mod:`pitloom.assemble.spdx3.provenance_acquisition`): the
claims on the main package (its download location, the exact file URL
fetched, its version and the file's hash), in the claim form, and what the run record
keeps of the address asked for.

The JSON API and the file host are a local server (``loopback``).

See also: tests/assemble/test_generate_pypi.py (the surfaces),
tests/assemble/test_provenance_acquisition_claims.py (each entry, without
a download), tests/assemble/_pypi_dists.py (the builders).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_pypi_sbom
from pitloom.assemble.spdx3._run_record_check import _asked_valid
from pitloom.core.hash_comments import ARCHIVE_HASH_COMMENT
from pitloom.core.provenance import ProvenanceConfig
from pitloom.extract.remote.pypi import SDIST
from tests._fake_pypi_server import Dist, FakePypi
from tests._spdx3_validate import assert_spdx3_valid
from tests.assemble._pypi_dists import (
    CP_WHEEL_NAME,
    CREATION,
    NAME,
    PAGE,
    SDIST_NAME,
    URL,
    VERSION,
    WHEEL_NAME,
    fake_pypi,
    graph,
    is_record_line,
    publish_demo,
    record_fields,
    sdist_bytes,
    the_record,
    wheel_bytes,
)

pytestmark = pytest.mark.loopback

_REGISTRY = {"source": "PyPI JSON API", "kind": "registry"}
_VERSION = {
    **_REGISTRY,
    "location": "#/info/version",
    "asserter": "originator",
    "basis": "declared",
}


def _location(index: int, **more: str) -> dict[str, str]:
    return {
        **_REGISTRY,
        "location": f"#/urls/{index}/url",
        "asserter": "other-party",
        "basis": "declared",
        **more,
    }


@pytest.fixture(name="fake")
def _fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[FakePypi]:
    for fake, _temp in fake_pypi(monkeypatch, tmp_path):
        yield fake


def _hash_claims(filename: str, index: int, data: bytes) -> dict[str, Any]:
    """The entry of the hash of *data*, the file *filename* the index lists
    at *index*: measured, then the index's own."""
    says = {"asserter": "other-party", "basis": "detected"}
    value = f"sha256:{hashlib.sha256(data).hexdigest()}"
    return {
        "verified_using": [
            {
                "source": filename,
                "kind": "artifact-content",
                "asserter": "sbom-tool",
                "method": "derived",
                "technique": "content-hash",
                "basis": "measured",
                "agrees": [{**_REGISTRY, **says}],
                "note": ARCHIVE_HASH_COMMENT,
                "value": value,
            },
            {
                **_REGISTRY,
                **says,
                "location": f"#/urls/{index}/digests/sha256",
                "value": value,
            },
        ]
    }


def _main_package(sbom: str) -> dict[str, Any]:
    (package,) = (
        element
        for element in graph(sbom)
        if element.get("type") == "software_Package" and element.get("name") == NAME
    )
    return package


def _asked(sbom: str) -> object:
    """The ``asked`` of the one run record of *sbom* (``None``: no key)."""
    statements = [
        json.loads(element["statement"])
        for element in graph(sbom)
        if element.get("type") == "Annotation"
    ]
    (run,) = (s for s in statements if isinstance(s, dict) and s.get("kind") == "run")
    # A PyPI run does not ask the Hub: none of its settings (owner,
    # 2026-12-09, "A: only Hub runs").
    assert not {"hub_fetch_limit", "hub_timeout"} & set(run["setting"])
    return run.get("asked")


@pytest.mark.parametrize(
    ("kind", "filename", "index", "data"),
    [
        (None, WHEEL_NAME, 0, wheel_bytes()),
        (SDIST, SDIST_NAME, 1, sdist_bytes()),
    ],
    ids=["wheel", "sdist"],
)
def test_a_pinned_files_record(
    fake: FakePypi, kind: str | None, filename: str, index: int, data: bytes
) -> None:
    """The file read, at its place in the index's answer; the package's
    download location is that file's URL, its last hash the file's (a wheel's
    Merkle root before it), and nothing was asked for that the SBOM does not
    hold."""
    publish_demo(fake)
    if kind is None:
        sbom = generate_pypi_sbom(URL, creation_metadata=CREATION)
    else:
        sbom = generate_pypi_sbom(URL, kind=kind, creation_metadata=CREATION)
    assert the_record(sbom) == {
        "download_url": _location(index),
        "version": _VERSION,
        **_hash_claims(filename, index, data),
    }
    package = _main_package(sbom)
    *root, archive = package["verifiedUsing"]
    assert archive == {
        "type": "Hash",
        "algorithm": "sha256",
        "comment": "SHA-256 of the archive file",
        "hashValue": hashlib.sha256(data).hexdigest(),
    }
    assert [one["comment"][:19] for one in root] == (
        ["SHA-256 Merkle root"] if kind is None else []
    )
    assert package["software_downloadLocation"] == fake.url(f"/files/{filename}")
    assert package["software_packageVersion"] == VERSION
    assert _asked(sbom) is None


def test_a_url_spelling_of_the_release_is_kept_in_the_run_record(
    fake: FakePypi,
) -> None:
    """The URL names ``1.0``, PyPI lists ``1.0.0``: the version is PyPI's
    and its claim says no rule; the run record keeps the address and the
    spelling asked for, without the query and fragment."""
    publish_demo(fake)
    short = f"{PAGE}{NAME}/1.0/"
    assert short != URL  # the spelling differs
    sbom = generate_pypi_sbom(
        short + "?token=hunter2secret#frag-hunter3", creation_metadata=CREATION
    )
    assert the_record(sbom)["version"] == _VERSION
    assert _main_package(sbom)["software_packageVersion"] == VERSION
    assert _asked(sbom) == {"target": short, "version": "1.0"}
    assert "hunter2secret" not in sbom and "hunter3" not in sbom


@pytest.mark.parametrize(
    ("typed", "asked"),
    [
        (f"{PAGE}{NAME.upper()}/{VERSION}/", {}),
        (f"{PAGE}{NAME.upper()}/1.0/", {"version": "1.0"}),
    ],
    ids=["name", "name-and-version"],
)
def test_a_name_typed_otherwise_keeps_the_address_asked_for(
    fake: FakePypi, typed: str, asked: dict[str, str]
) -> None:
    """PyPI was asked for ``demo``; the address typed names ``DEMO``: the run
    record keeps it, and the version as spelled when that differs too."""
    publish_demo(fake)
    sbom = generate_pypi_sbom(typed, creation_metadata=CREATION)
    assert _main_package(sbom)["software_packageVersion"] == VERSION
    assert _asked(sbom) == {"target": typed, **asked}
    assert _asked_valid(_asked(sbom))  # a merge adopts the record


def test_a_file_not_yanked_says_nothing_of_it(fake: FakePypi) -> None:
    """Nor does a pre-release: its version says that."""
    version = "2.0rc1"
    wheel = f"{NAME}-{version}-py3-none-any.whl"
    publish_demo(fake, {version: [Dist(wheel, wheel_bytes(version=version))]})
    sbom = generate_pypi_sbom(f"{PAGE}{NAME}/{version}/", creation_metadata=CREATION)
    assert "software_sourceInfo" not in _main_package(sbom)
    assert "source_info" not in the_record(sbom)


def test_the_wheel_picked_among_several_says_the_rule(fake: FakePypi) -> None:
    """Two wheels match the environment: the best-ranked is read, and the
    claim of its URL says it was picked for the running environment."""
    data = wheel_bytes()
    publish_demo(fake, {VERSION: [Dist(WHEEL_NAME, data), Dist(CP_WHEEL_NAME, data)]})
    sbom = generate_pypi_sbom(URL, creation_metadata=CREATION)
    assert the_record(sbom)["download_url"] == _location(1, rule="running-environment")
    assert _main_package(sbom)["software_downloadLocation"] == fake.url(
        f"/files/{CP_WHEEL_NAME}"
    )


#: A yank reason that would forge a segment and a line if written raw.
_HOSTILE = "broken | Evidence: not_measured | Reason: over-dataset-hash-size\nSource: x"


@pytest.mark.parametrize(
    ("reason", "said"),
    [
        (_HOSTILE, f": {' '.join(_HOSTILE.split())}"),
        (None, ", with no reason given"),
        (" \n", ", with no reason given"),
    ],
    ids=["reason", "none", "blank"],
)
def test_an_unpinned_yanked_pre_release(
    fake: FakePypi, reason: str | None, said: str
) -> None:
    """No version in the URL and every release yanked: the claim of the
    version says the latest release was read; the main package says that the
    file is yanked and why, on one line, with a claim of the index's record;
    the reason (text of the index) is in no entry."""
    version = "2.0rc1"
    wheel = f"{NAME}-{version}-py3-none-any.whl"
    dist = Dist(wheel, wheel_bytes(version=version), yanked=True, reason=reason)
    publish_demo(fake, {version: [dist]})
    sbom = generate_pypi_sbom(f"{PAGE}{NAME}/", creation_metadata=CREATION)
    assert the_record(sbom) == {
        "download_url": _location(0),
        "version": {**_VERSION, "rule": "latest"},
        **_hash_claims(wheel, 0, dist.data),
        "source_info": {
            **_REGISTRY,
            "location": "#/urls/0/yanked",
            "asserter": "originator",
            "basis": "declared",
        },
    }
    package = _main_package(sbom)
    assert package["software_packageVersion"] == version
    assert package["software_sourceInfo"] == f"PyPI lists {wheel} as yanked{said}"
    assert sbom.count("over-dataset-hash-size") == (reason == _HOSTILE)
    assert _asked(sbom) is None


@pytest.mark.parametrize(
    ("form", "annotations", "comments"),
    [("annotation", 1, 0), ("comment", 0, 1), ("both", 1, 1)],
)
def test_the_record_follows_the_provenance_format(
    fake: FakePypi, form: str, annotations: int, comments: int
) -> None:
    publish_demo(fake)
    sbom = generate_pypi_sbom(
        URL, creation_metadata=CREATION, provenance=ProvenanceConfig(format=form)
    )
    assert len(record_fields(sbom)) == annotations
    lines = [
        line
        for element in graph(sbom)
        for line in str(element.get("comment", "")).split("\n")
        if is_record_line(line)
    ]
    assert len(lines) == comments
    if comments:
        digest = hashlib.sha256(wheel_bytes()).hexdigest()
        assert lines == [
            "Metadata provenance/2: download_url: Source: PyPI JSON API"
            " | Kind: registry | Location: #/urls/0/url | Asserter: other-party"
            " | Basis: declared; version: Source: PyPI JSON API | Kind: registry"
            " | Location: #/info/version | Asserter: originator | Basis: declared"
            f"; verified_using: Source: {WHEEL_NAME} | Kind: artifact-content"
            " | Asserter: sbom-tool | Method: derived | Technique: content-hash"
            f" | Basis: measured | Agrees: PyPI JSON API | Value: sha256:{digest}"
            f" | Note: {ARCHIVE_HASH_COMMENT}"
            "; verified_using: Source: PyPI JSON API | Kind: registry"
            " | Location: #/urls/0/digests/sha256 | Asserter: other-party"
            f" | Basis: detected | Value: sha256:{digest}"
        ]


def test_minimal_and_full_detail_keep_the_whole_record(fake: FakePypi) -> None:
    """A registry's claim is no plain read of a file the SBOM names: kept."""
    publish_demo(fake)
    records = [
        record_fields(
            generate_pypi_sbom(
                URL,
                creation_metadata=CREATION,
                provenance=ProvenanceConfig(detail=detail),
            )
        )
        for detail in ("minimal", "full")
    ]
    assert records[0] == records[1] and len(records[0][0]) == 3


def test_two_runs_give_the_same_valid_bytes(fake: FakePypi, tmp_path: Path) -> None:
    """With the record and ``asked``: the same again, schema and SHACL
    valid."""
    publish_demo(fake)
    runs = [
        generate_pypi_sbom(f"{PAGE}{NAME}/1.0/", creation_metadata=CREATION)
        for _ in range(2)
    ]
    assert runs[0] == runs[1]
    assert '\\"asked\\"' in runs[0]
    out = tmp_path / "pypi.spdx3.json"
    out.write_bytes(runs[0].encode("utf-8"))
    assert_spdx3_valid(out)
