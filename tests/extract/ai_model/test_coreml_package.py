# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The reader of a Core ML ``.mlpackage``: the facts of the specification
its manifest names, with the package as their source; and what a hostile or
broken package gives: no path of the manifest is ever opened as written.

See also: tests/extract/model_directory/test_model_bundle_read.py (the
package's entry on every surface) and test_coreml.py (the fields).
"""

from __future__ import annotations

import errno
import json
import ntpath
import os
import shutil
from collections.abc import Callable
from pathlib import Path, PureWindowsPath
from typing import Any, BinaryIO

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.path_confine import NotRegularFileError, OutsideRootError
from pitloom.extract import _model_link_out
from pitloom.extract._beside import open_regular
from pitloom.extract.ai_model import coreml, coreml_package, read_ai_model
from pitloom.extract.ai_model.coreml_package import (
    read_coreml_package,
    root_parts,
)
from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.limits import ModelLimitExceeded, ModelOverCap
from pitloom.messages.models import (
    LIMIT_PACKAGE_LINK,
    LIMIT_PACKAGE_NO_ROOT,
    LIMIT_PACKAGE_NOT_COREML,
    LIMIT_PACKAGE_POINTER,
)
from tests._model_fixtures import copy_directory_fixture
from tests._symlink import CAN_SYMLINK, case_sensitive
from tests.fixtures.coreml_build import (
    const,
    description,
    lfield,
    ml_program,
    model,
    op,
    rich,
    tensor_type,
)

pytestmark = pytest.mark.platform

_F = AiModelFormat.COREML_PACKAGE
_SPEC = "Data/com.apple.CoreML/model.mlmodel"
_symlink = pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
_NO_ROOT = (LIMIT_PACKAGE_NO_ROOT, "source-malformed")
_LINK = (LIMIT_PACKAGE_LINK, "file-unreadable")


def _manifest(path: Any = "com.apple.CoreML/model.mlmodel") -> dict[str, Any]:
    return {
        "fileFormatVersion": "1.0.0",
        "itemInfoEntries": {"ID": {"path": path}},
        "rootModelIdentifier": "ID",
    }


@pytest.fixture(name="bundle")
def _bundle(tmp_path: Path) -> Path:
    return copy_directory_fixture(_F, tmp_path / "models")


def _name(bundle: Path, path: str) -> Path:
    """*bundle* with *path* as its root item's."""
    (bundle / "Manifest.json").write_bytes(json.dumps(_manifest(path)).encode())
    return bundle


def _refused(bundle: Path) -> tuple[str, str | None]:
    """Why *bundle* is not read: the reason and the outcome's."""
    with pytest.raises(ModelLimitExceeded) as caught:
        read_coreml_package(bundle)
    return caught.value.reason, caught.value.fault


def _facts(meta: AiModelMetadata) -> dict[str, Any]:
    names = (
        "description version license originators type_of_model parameter_count"
        " properties raw_metadata raw_metadata_types inputs outputs"
    )
    found = {name: getattr(meta, name) for name in names.split()}
    info = meta.format_info
    found["info"] = (info.format_version, info.writing_tool, info.writing_tool_version)
    return found


def test_the_package_states_what_its_specification_does(bundle: Path) -> None:
    """The one fact more is the manifest's; each claim names the package,
    and the place in it after the specification's path."""
    of_file = read_ai_model(bundle / _SPEC)
    of_package = read_ai_model(bundle, model_format=_F)
    assert of_package.properties.pop("package_format_version") == "1.0.0"
    assert of_package.raw_metadata.pop("package_format_version") == "1.0.0"
    assert of_file.parameter_count == 10
    assert _facts(of_package) == _facts(of_file)
    assert of_package.format_info.model_format == _F
    assert of_package.format_info.file_name == "tiny.mlpackage"
    own = of_package.provenance.pop("property.package_format_version")
    assert "Location: Manifest.json#/fileFormatVersion" in own
    assert {
        key: value.replace("Source: tiny.mlpackage", "Source: model.mlmodel")
        .replace(f"Location: {_SPEC}#/", "Location: /")
        .replace(f"Field: {_SPEC}#/", "Field: /")
        for key, value in of_package.provenance.items()
    } == of_file.provenance


@pytest.mark.parametrize("version", ["", "   "])
def test_an_empty_manifest_version_is_no_fact(bundle: Path, version: str) -> None:
    manifest = {**_manifest(), "fileFormatVersion": version}
    (bundle / "Manifest.json").write_bytes(json.dumps(manifest).encode())
    assert "package_format_version" not in read_coreml_package(bundle).properties


def test_a_path_that_is_a_directory_only_for_a_told_package(bundle: Path) -> None:
    with pytest.raises(ValueError, match="not an AI model file"):
        read_ai_model(bundle)
    with pytest.raises(ValueError, match="not an AI model file"):
        read_ai_model(bundle / _SPEC, model_format=_F)


#: Root paths refused by their spelling, alike on every system.
_REFUSED = {
    "empty": "",
    "dot": ".",
    "parent": "..",
    "climbs-out": "../../secret.mlmodel",
    "climbs-inside": "com.apple.CoreML/../com.apple.CoreML/model.mlmodel",
    "dot-part": "com.apple.CoreML/./model.mlmodel",
    "empty-part": "com.apple.CoreML//model.mlmodel",
    "ends-in-slash": "com.apple.CoreML/",
    "absolute": "/etc/passwd",
    "unc": "//server/share/model.mlmodel",
    "backslash": "com.apple.CoreML\\model.mlmodel",
    "backslash-climbs": "..\\..\\secret.mlmodel",
    "drive": "C:/secret.mlmodel",
    "drive-relative": "C:secret.mlmodel",
    "stream": "com.apple.CoreML/model.mlmodel:hidden",
    "device": "\\\\?\\C:\\secret.mlmodel",
    "nul": "com.apple.CoreML/model.mlmodel\0",
    "too-deep": "/".join(["d"] * 16),
}


@pytest.mark.parametrize("path", _REFUSED.values(), ids=_REFUSED)
def test_a_root_path_is_refused_by_its_spelling(path: str) -> None:
    with pytest.raises(ModelLimitExceeded) as caught:
        root_parts(_manifest(path))
    assert (caught.value.reason, caught.value.fault) == _NO_ROOT


def test_the_parts_of_a_root_path_stay_in_the_package_on_windows() -> None:
    """Read as Windows reads a path: each part that passes is one relative
    name there, so the package's own directory always holds what is made."""
    deepest = "/".join(["d"] * 15)
    for path in ("com.apple.CoreML/model.mlmodel", "a b/m\u00e9.mlmodel", deepest):
        parts = root_parts(_manifest(path))
        assert parts == ("Data", *path.split("/"))
        joined = PureWindowsPath("C:\\models\\m.mlpackage", *parts)
        assert joined.parts[3:] == parts
        assert ntpath.normpath(str(joined)) == str(joined)
    for path in _REFUSED.values():
        with pytest.raises(ModelLimitExceeded):
            root_parts(_manifest(path))


@pytest.mark.parametrize(
    "entries",
    [
        {},
        {"OTHER": {"path": "com.apple.CoreML/model.mlmodel"}},
        {"ID": "com.apple.CoreML/model.mlmodel"},
        {"ID": ["path"]},
        {"ID": None},
        {"ID": {}},
        {"ID": {"path": None}},
        {"ID": {"path": 1}},
        {"ID": {"path": ["com.apple.CoreML/model.mlmodel"]}},
    ],
    ids=str,
)
def test_a_root_that_is_no_item_with_a_path_is_refused(
    entries: dict[str, Any],
) -> None:
    with pytest.raises(ModelLimitExceeded) as caught:
        root_parts({**_manifest(), "itemInfoEntries": entries})
    assert (caught.value.reason, caught.value.fault) == _NO_ROOT


@pytest.mark.parametrize(
    "path",
    [
        "com.apple.CoreML/absent.mlmodel",
        "absent/model.mlmodel",
        "com.apple.CoreML",  # a directory
        "com.apple.CoreML/model.mlmodel/x",  # through a file
        "com.apple.CoreML/MODEL.mlmodel",  # another spelling
    ],
)
def test_a_root_path_that_is_no_file_of_the_package(bundle: Path, path: str) -> None:
    """Alike on a file system that ignores case."""
    assert _refused(_name(bundle, path)) == _NO_ROOT


def test_a_path_is_never_opened_as_the_manifest_writes_it(
    tmp_path: Path, bundle: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What is opened is the listing's entry; nothing is when none is."""
    (tmp_path / "secret.mlmodel").write_bytes(rich())
    opened: list[Path] = []
    real = open_regular

    def spy(path: Path, *, folder: Path | None = None) -> BinaryIO:
        opened.append(path)
        return real(path, folder=folder)

    monkeypatch.setattr(coreml_package, "open_regular", spy)
    for path in ("../../../secret.mlmodel", str(tmp_path / "secret.mlmodel")):
        assert _refused(_name(bundle, path)) == _NO_ROOT
    assert not opened
    read_coreml_package(_name(bundle, "com.apple.CoreML/model.mlmodel"))
    assert opened == [bundle / _SPEC]


def test_the_root_item_decides_between_two_specifications(bundle: Path) -> None:
    other = bundle / "Data" / "com.apple.CoreML" / "other.mlmodel"
    other.write_bytes(model(description(), ml_program(const(tensor_type(3))), spec=9))
    assert read_coreml_package(bundle).parameter_count == 10
    meta = read_coreml_package(_name(bundle, "com.apple.CoreML/other.mlmodel"))
    assert meta.parameter_count == 3
    assert "other.mlmodel#/mlProgram" in meta.provenance["parameter_count"]


@_symlink
@pytest.mark.parametrize("target", ["outside", "inside", "dangling"])
def test_a_specification_that_is_a_link(
    tmp_path: Path, bundle: Path, target: str
) -> None:
    """Out of the package: not read. Within it: read. To nothing: no file."""
    link = bundle / _SPEC
    if target == "outside":
        held = tmp_path / "secret.mlmodel"
    else:
        held = bundle / "Data" / "held.mlmodel"
    if target != "dangling":
        shutil.move(link, held)
    else:
        link.unlink()
    link.symlink_to(held)
    if target == "inside":
        assert read_coreml_package(bundle).parameter_count == 10
    else:
        assert _refused(bundle) == (_LINK if target == "outside" else _NO_ROOT)


@_symlink
def test_a_directory_that_is_a_link_is_not_entered(
    tmp_path: Path, bundle: Path
) -> None:
    items = bundle / "Data" / "com.apple.CoreML"
    shutil.move(items, tmp_path / "elsewhere")
    items.symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    assert (bundle / _SPEC).is_file()  # through the link: not vacuous
    assert _refused(bundle) == _NO_ROOT


def test_a_directory_that_is_a_junction_is_not_entered(
    bundle: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Windows junction, no symbolic link to ``DirEntry``; emulated."""
    monkeypatch.setattr(
        _model_link_out, "isjunction", lambda path: Path(path).name == "Data"
    )
    assert _refused(bundle) == _NO_ROOT


@_symlink
def test_a_directory_swapped_for_a_link_before_the_open(
    tmp_path: Path, bundle: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The open itself is confined to the package."""
    items, elsewhere = bundle / "Data" / "com.apple.CoreML", tmp_path / "elsewhere"
    real = open_regular

    def swapped(path: Path, *, folder: Path | None = None) -> BinaryIO:
        shutil.move(items, elsewhere)
        items.symlink_to(elsewhere, target_is_directory=True)
        assert path.is_file()  # through the link: not vacuous
        return real(path, folder=folder)

    monkeypatch.setattr(coreml_package, "open_regular", swapped)
    assert _refused(bundle) == _LINK


@pytest.mark.parametrize(
    ("body", "location"),
    [
        (lfield(500, b""), "#/neuralNetwork"),
        (ml_program(const(tensor_type(3)), op("constexpr_lut_to_dense")), "#/mlProg"),
    ],
    ids=["neural-network", "compressed"],
)
def test_weights_not_counted_are_placed_in_the_package(
    bundle: Path, body: bytes, location: str
) -> None:
    (bundle / _SPEC).write_bytes(model(description(), body))
    meta = read_coreml_package(bundle)
    assert meta.parameter_count is None
    assert f"Location: {_SPEC}{location}" in meta.provenance["parameter_count"]


@_symlink
def test_no_link_is_followed_in_a_git_urls_clone(tmp_path: Path, bundle: Path) -> None:
    held = bundle / "Data" / "held.mlmodel"
    shutil.move(bundle / _SPEC, held)
    (bundle / _SPEC).symlink_to(held)
    with reading_remote_clone(str(tmp_path)):
        assert _refused(bundle) == _LINK
    assert read_coreml_package(bundle).parameter_count == 10


@pytest.mark.parametrize(
    ("error", "expected"),
    [(OutsideRootError(), _LINK), (NotRegularFileError(), _NO_ROOT)],
    ids=["swapped-for-a-link", "swapped-for-a-pipe"],
)
def test_a_file_that_changes_before_the_open(
    bundle: Path,
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    expected: tuple[str, str],
) -> None:
    def refused(_path: Path, **_kwargs: Any) -> BinaryIO:
        raise error

    monkeypatch.setattr(coreml_package, "open_regular", refused)
    assert _refused(bundle) == expected


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (
            b"version https://git-lfs.github.com/spec/v1\noid sha256:"
            + b"a" * 64
            + b"\nsize 1000\n",
            (LIMIT_PACKAGE_POINTER, "lfs-pointer"),
        ),
        (b"", (LIMIT_PACKAGE_NOT_COREML, "source-malformed")),
        (b"GGUF\x03\0\0\0", (LIMIT_PACKAGE_NOT_COREML, "source-malformed")),
    ],
    ids=["lfs-pointer", "empty", "another-format"],
)
def test_a_specification_of_no_core_ml_content(
    bundle: Path, content: bytes, expected: tuple[str, str]
) -> None:
    (bundle / _SPEC).write_bytes(content)
    assert _refused(bundle) == expected
    (bundle / _SPEC).unlink()  # its handle is closed (Windows)


def test_a_broken_specification_names_the_package(bundle: Path) -> None:
    (bundle / _SPEC).write_bytes(rich()[:40])
    with pytest.raises(ValueError, match="Core ML"):
        read_coreml_package(bundle)


def test_a_cap_names_the_package_format(
    bundle: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(coreml, "COREML_LIMITS", Limits(max_coreml_work=3))
    with pytest.raises(ModelOverCap) as caught:
        read_coreml_package(bundle)
    assert caught.value.cap.model_format == _F


@pytest.mark.parametrize(
    ("code", "expected"),
    [(errno.EACCES, None), (errno.ENOENT, _NO_ROOT)],
    ids=["denied", "gone"],
)
def test_a_directory_that_cannot_be_listed(
    bundle: Path,
    monkeypatch: pytest.MonkeyPatch,
    code: int,
    expected: tuple[str, str] | None,
) -> None:
    """Denied is an error of the system, which the outcome says; gone since
    it was listed is absent."""

    def refused(_path: Path) -> Any:
        raise OSError(code, os.strerror(code))

    monkeypatch.setattr(coreml_package, "scandir", refused)
    if expected is not None:
        assert _refused(bundle) == expected
        return
    with pytest.raises(ValueError) as caught:
        read_coreml_package(bundle)
    assert isinstance(caught.value.__cause__, PermissionError)


def _remove(manifest: Path) -> None:
    manifest.unlink()


def _oversize(manifest: Path) -> None:
    manifest.write_bytes(json.dumps(_manifest()).encode() + b" " * (256 * 1024))


def _no_object(manifest: Path) -> None:
    manifest.write_bytes(b"[]")


def _lower_case(manifest: Path) -> None:
    manifest.rename(manifest.with_name("other.json"))


@pytest.mark.parametrize("broken", [_remove, _oversize, _no_object, _lower_case])
def test_a_package_with_no_usable_manifest(
    bundle: Path, broken: Callable[[Path], None]
) -> None:
    """Such a directory is not recognised: a change since then."""
    broken(bundle / "Manifest.json")
    with pytest.raises(ValueError, match="no usable Manifest.json"):
        read_coreml_package(bundle)


def test_two_names_that_differ_in_case_are_two_files(bundle: Path) -> None:
    if not case_sensitive(bundle):
        pytest.skip("the file system ignores case")
    other = (bundle / _SPEC).with_name("Model.mlmodel")
    other.write_bytes(model(description(), ml_program(const(tensor_type(3))), spec=9))
    meta = read_coreml_package(_name(bundle, "com.apple.CoreML/Model.mlmodel"))
    assert meta.parameter_count == 3
