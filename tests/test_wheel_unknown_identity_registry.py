# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A wheel whose name did not come from ``METADATA`` (no single own
``.dist-info``, or one without ``Name``) is called ``unknown``; that
placeholder is neither looked up in nor recorded into an ID registry, on
``loom wheel``, ``generate_wheel_sbom()`` and the embed's generator.

See also: tests/test_wheel_identity_surfaces.py (the identity itself).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import sys
import zipfile
from pathlib import Path, PureWindowsPath

import pytest

from pitloom import __main__
from pitloom.assemble import generate_wheel_sbom
from pitloom.core.models import archive_base_name, compute_doc_uuid
from pitloom.embed import embed_wheel_sbom
from pitloom.id_registry import PACKAGE_TYPE
from tests.registry_helpers import entries_of, make_registry

_PINNED = "https://example.org/pinned#Package-1"
_NAMELESS = "Metadata-Version: 2.1\nVersion: 1.0\n"
#: Legacy setuptools' placeholder for a missing name: not a name.
_LEGACY = "Metadata-Version: 2.1\nName: UNKNOWN\nVersion: 1.0\n"


def _wheel(tmp_path: Path, stem: str, metadata: str | None = _NAMELESS) -> Path:
    path = tmp_path / f"{stem}-1.0-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(f"{stem}/__init__.py", "")
        if metadata is not None:
            zf.writestr(f"{stem}-1.0.dist-info/METADATA", metadata)
    return path


def _main(sbom_json: str) -> dict[str, str]:
    graph = json.loads(sbom_json)["@graph"]
    (pkg,) = [e for e in graph if e["type"] == "software_Package"]
    assert isinstance(pkg, dict)
    return pkg


def _main_id(sbom_json: str) -> str:
    return str(_main(sbom_json)["spdxId"])


def _packages(reg: Path) -> dict[str, str]:
    """The registry's software_Package entries, name -> id."""
    elements = json.loads(reg.read_text(encoding="utf-8"))["elements"]
    return {n: e["spdxId"] for n, e in elements.get(PACKAGE_TYPE, {}).items()}


def _cli(wheel: Path, registry: Path | None, mp: pytest.MonkeyPatch) -> str:
    out = wheel.with_suffix(".json")
    argv = ["loom", "wheel", str(wheel), "-o", str(out)]
    if registry is not None:
        argv += ["--id-registry", str(registry)]
    mp.setattr(sys, "argv", argv)
    assert __main__.main() == 0
    return out.read_text(encoding="utf-8")


def _library(wheel: Path, registry: Path | None, mp: pytest.MonkeyPatch) -> str:
    del mp
    return generate_wheel_sbom(wheel, id_registry=registry)


def _embed(wheel: Path, registry: Path | None, mp: pytest.MonkeyPatch) -> str:
    del mp
    return embed_wheel_sbom(wheel, id_registry=registry)[2]


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")


@pytest.mark.parametrize("surface", [_cli, _library], ids=["cli", "library"])
@pytest.mark.parametrize(
    "metadata", [None, _NAMELESS, _LEGACY], ids=["no-dist-info", "no-name", "legacy"]
)
@pytest.mark.parametrize("declared", [True, False], ids=["declared", "undeclared"])
def test_placeholder_name_skips_registry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    surface: object,
    metadata: str | None,
    declared: bool,
) -> None:
    reg = tmp_path / "reg.json"
    if declared:
        make_registry({(PACKAGE_TYPE, "unknown"): (_PINNED, None)}, path=reg)
    caplog.set_level(logging.INFO, logger="pitloom")
    mains = [
        _main(
            surface(  # type: ignore[operator]
                _wheel(tmp_path, stem, metadata),
                reg if declared else None,
                monkeypatch,
            )
        )
        for stem in ("a", "b")
    ]
    ids = [main["spdxId"] for main in mains]
    assert [main["name"] for main in mains] == ["unknown", "unknown"]
    # A placeholder is no PyPI project: no PURL claims one.
    assert not [main for main in mains if "software_packageUrl" in main]
    assert _PINNED not in ids
    assert ids[0] != ids[1]
    if declared:
        assert _packages(reg) == {"unknown": _PINNED}
        assert caplog.text.count("package identity unknown") == 2
        assert "updated stale" not in caplog.text
        files = json.loads(reg.read_text(encoding="utf-8"))["elements"]
        assert {"a/__init__.py", "b/__init__.py"} <= set(files["software_File"])
    else:
        assert not reg.exists()
        assert "package identity unknown" not in caplog.text


def test_embed_generator_skips_registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reg = tmp_path / "reg.json"
    make_registry({(PACKAGE_TYPE, "unknown"): (_PINNED, None)}, path=reg)
    sbom = _embed(_wheel(tmp_path, "a"), reg, monkeypatch)
    assert _main_id(sbom) != _PINNED
    assert _packages(reg) == {"unknown": _PINNED}


def test_real_name_still_uses_registry(tmp_path: Path) -> None:
    reg = tmp_path / "reg.json"
    make_registry({(PACKAGE_TYPE, "a@1.0"): (_PINNED, None)}, path=reg)
    path = tmp_path / "a-1.0-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("a-1.0.dist-info/METADATA", "Name: a\nVersion: 1.0\n")
        zf.writestr("a/__init__.py", "")
    main = _main(generate_wheel_sbom(path, id_registry=reg))
    assert (main["spdxId"], main["software_packageUrl"]) == (_PINNED, "pkg:pypi/a@1.0")
    assert entries_of(make_registry(path=None)) == {}


def test_archive_base_name_same_on_every_os() -> None:
    names = [
        archive_base_name(r"C:\dl\a-1.0-py3-none-any.whl"),
        archive_base_name("/dl/a-1.0-py3-none-any.whl"),
        archive_base_name(PureWindowsPath(r"C:\dl\a-1.0-py3-none-any.whl")),
        archive_base_name("a-1.0-py3-none-any.whl"),
    ]
    assert set(names) == {"a-1.0-py3-none-any.whl"}
    assert archive_base_name("A.whl") != archive_base_name("a.whl")


def test_identity_seed_leaves_unseeded_uuid_unchanged() -> None:
    args = ("demo", "1.0", ["x>=1"])
    unseeded = compute_doc_uuid(*args, merkle_root="ab")
    assert unseeded == "1258ab76-d78c-5975-bf37-89ea7aebe540"
    seeded = compute_doc_uuid(*args, merkle_root="ab", identity_seed="a.whl")
    assert seeded not in (unseeded, compute_doc_uuid(*args, identity_seed="b.whl"))


@pytest.mark.xfail(
    strict=True,
    reason="the claims' Container is the file name until the shared helper "
    "of the canonical archive name lands (archive_container)",
)
def test_named_wheel_unaffected_by_file_name(tmp_path: Path) -> None:
    def wheel(name: str) -> Path:
        path = tmp_path / name
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("a-1.0.dist-info/METADATA", "Name: a\nVersion: 1.0\n")
            zf.writestr("a/__init__.py", "")
        return path

    assert generate_wheel_sbom(wheel("a-1.0-py3-none-any.whl")) == generate_wheel_sbom(
        wheel("a-1.0-py3-none-any.whl").rename(tmp_path / "renamed.whl")
    )


def test_unknown_wheel_ids_follow_file_name(tmp_path: Path) -> None:
    def sbom(directory: str, stem: str) -> str:
        folder = tmp_path / directory
        folder.mkdir(exist_ok=True)
        path = folder / f"{stem}-1.0-py3-none-any.whl"
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("pkg/__init__.py", "")
        return generate_wheel_sbom(path)

    assert sbom("x", "a") == sbom("y", "a")
    assert _main_id(sbom("x", "a")) != _main_id(sbom("x", "b"))
