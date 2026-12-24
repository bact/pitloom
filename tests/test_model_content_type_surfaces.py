# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``contentType`` of a model's own ``software_File``: the media type
IANA registered for its format, when its bytes were seen to be in it; one
value, after a configured override and before a detector's; alike on the
command line, in the build hook, in the library and for a wheel.

See also: tests/core/test_model_media_type.py (the rule) and
tests/test_model_format_surfaces.py (the format's comment line).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom._embed_overlay import mark_other_bytes
from pitloom.assemble import generate_project_sbom
from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.project import ProjectFile
from tests._loom_child import run_loom
from tests._model_fixtures import fixture_path, write_model_project
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_HDF5 = "application/vnd.hdfgroup.hdf5"
_OVERRIDE = "application/x-mine"
_KERAS = fixture_path(AiModelFormat.HDF5)
#: No HDF5 signature: its suffix alone says it is a model of the format.
_JUNK = b"no HDF5 file\n"


def _project(folder: Path, enabled: bool | None = None) -> Path:
    """A project (``src/`` layout) of a Keras HDF5 model, a GGUF model and an unreadable
    ``.h5`` file; with *enabled*, a content type table so set that overrides
    the type of the HDF5 model."""
    project = write_model_project(folder, [_KERAS, fixture_path(AiModelFormat.GGUF)])
    (project / "demo" / "junk.h5").write_bytes(_JUNK)
    (project / "src").mkdir()
    (project / "demo").rename(project / "src" / "demo")
    config = project / "pyproject.toml"
    config.write_bytes(config.read_bytes().replace(b'["demo"]', b'["src/demo"]'))
    if enabled is not None:
        with config.open("ab") as more:
            more.write(
                f"\n[tool.pitloom.content-type]\nenabled = {str(enabled).lower()}\n"
                'detector = "extension"\n'
                "[[tool.pitloom.content-type.override]]\n"
                f'pattern = "*/{_KERAS.name}"\ncontent-type = "{_OVERRIDE}"\n'.encode()
            )
    return project


def _wheel(folder: Path, model: bytes) -> Path:
    return write_model_wheel(
        folder / "dist",
        {f"demo/{_KERAS.name}": model, "demo/junk.h5": _JUNK},
        tags=("py3-none-any",),
    )


def _types(sbom: Path) -> dict[str, tuple[str, dict[str, Any]]]:
    """The ``contentType`` of each file of *sbom* that has one and the
    provenance of it, by base name."""
    graph: list[dict[str, Any]] = json.loads(sbom.read_bytes())["@graph"]
    told: dict[str, dict[str, Any]] = {}
    for element in graph:
        if element["type"] == "Annotation":
            said = json.loads(element["statement"])
            for form in ("field", "legacy"):
                if "content_type" in said.get(form, {}):
                    told[element["subject"]] = said[form]["content_type"]
    return {
        element["name"].rsplit("/", 1)[-1]: (
            element["contentType"],
            told[element["spdxId"]],
        )
        for element in graph
        if element["type"] == "software_File" and "contentType" in element
    }


def _measured(source: str, **more: str) -> dict[str, str]:
    return {
        **more,
        "source": source,
        "kind": "artifact-content",
        "asserter": "sbom-tool",
        "method": "derived",
        "technique": "format-signature",
        "basis": "measured",
    }


_REGISTERED = {_KERAS.name: (_HDF5, _measured(f"src/demo/{_KERAS.name}"))}


def test_a_project_scan_writes_the_registered_type_and_keeps_the_comment(
    tmp_path: Path,
) -> None:
    pytest.importorskip("h5py")
    out = tmp_path / "o.json"
    done = run_loom(
        ["project", str(_project(tmp_path / "p")), "-o", str(out)], tmp_path
    )
    assert done.returncode == 0, done.stderr
    assert _types(out) == _REGISTERED
    comments = [
        e["comment"].splitlines()[0]
        for e in json.loads(out.read_bytes())["@graph"]
        if e["type"] == "ai_AIPackage"
    ]
    assert "Model file format: keras" in comments
    assert "Model file format: hdf5" in comments
    assert_spdx3_valid(out)


def test_a_wheels_model_file_gets_it_in_its_container(tmp_path: Path) -> None:
    """The claim names the wheel, as the model's own claims do."""
    wheel = _wheel(tmp_path, _KERAS.read_bytes())
    out = tmp_path / "o.json"
    done = run_loom(["wheel", str(wheel), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    claim = _measured(f"demo/{_KERAS.name}", container=wheel.name)
    assert _types(out) == {_KERAS.name: (_HDF5, claim)}


@pytest.mark.parametrize("shipped", ["same", "pointer", "other"])
def test_an_embed_says_it_of_the_wheels_own_bytes_only(
    tmp_path: Path, shipped: str
) -> None:
    """The models are read from the project, the files from the wheel."""
    content = _KERAS.read_bytes()
    pointer = (
        b"version https://git-lfs.github.com/spec/v1\n"
        b"oid sha256:%s\nsize %d\n"
        % (hashlib.sha256(content).hexdigest().encode(), len(content))
    )
    wheel = _wheel(
        tmp_path, {"same": content, "pointer": pointer, "other": b"<p>"}[shipped]
    )
    out = tmp_path / "o.json"
    project = _project(tmp_path / "p")
    args = ["embed-wheel", str(wheel), "--project-dir", str(project), "-o", str(out)]
    done = run_loom(args, tmp_path)
    assert done.returncode == 0, done.stderr
    kept = {_KERAS.name: (_HDF5, _measured(f"demo/{_KERAS.name}"))}
    assert _types(out) == (kept if shipped == "same" else {})


@pytest.mark.parametrize("gone", [True, False])
def test_an_embed_source_that_cannot_be_hashed_is_not_the_wheels(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, gone: bool
) -> None:
    """One ``WARNING:`` for a file that cannot be read, none for one gone."""
    if not gone:
        (tmp_path / "m.h5").mkdir()
    info = AiModelFormatInfo(
        model_format=AiModelFormat.HDF5,
        opened_as=AiModelFormat.HDF5,
        file_path_relative="m.h5",
    )
    files = [ProjectFile("m.h5", "m.h5", digest_sha256="0" * 64)]
    mark_other_bytes([AiModelMetadata(format_info=info)], files, files, tmp_path)
    assert info.other_bytes
    codes = [getattr(record, "pitloom_code", None) for record in caplog.records]
    assert codes == ([] if gone else ["file-unreadable"])


def test_a_file_on_disk_is_named_in_nfc_with_its_listed_name(tmp_path: Path) -> None:
    composed, listed = "caf\u00e9.h5", "cafe\u0301.h5"
    project = write_model_project(tmp_path / "p", [])
    (project / "demo" / listed).write_bytes(_KERAS.read_bytes())
    if listed not in os.listdir(project / "demo"):
        pytest.skip("the file system composes names")
    out = tmp_path / "o.json"
    generate_project_sbom(project, output_path=out, offline=True)
    claim = _measured(f"demo/{composed}", listed=f"demo/{listed}")
    assert _types(out) == {composed: (_HDF5, claim)}


def test_the_build_hook_writes_it(tmp_path: Path) -> None:
    hook = make_hook(str(_project(tmp_path / "p")), {})
    build_data: dict[str, Any] = {}
    hook.initialize("standard", build_data)
    sbom = staged_sbom(build_data)
    assert sbom is not None
    assert _types(sbom) == _REGISTERED
    hook.finalize("standard", build_data, "")


def test_detection_gives_a_type_only_where_the_format_gives_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The extension's type of the unreadable file is the detector's; the
    read model keeps the registered one. The same twice."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")
    monkeypatch.setattr(
        "pitloom.extract._file_headers.mimetypes",
        SimpleNamespace(
            guess_type=lambda name: (
                ("application/x-hdf5", None) if name.endswith(".h5") else (None, None)
            )
        ),
    )
    project = _project(tmp_path / "p")
    outs = [tmp_path / "a.json", tmp_path / "b.json"]
    for out in outs:
        generate_project_sbom(
            project,
            output_path=out,
            offline=True,
            content_type=True,
            content_type_detector="extension",
        )
    assert _types(outs[0]) == {
        **_REGISTERED,
        "junk.h5": (
            "application/x-hdf5",
            {
                "source": "src/demo/junk.h5",
                "kind": "artifact-name",
                "asserter": "sbom-tool",
                "method": "synthesized",
                "technique": "file-extension",
                "basis": "inferred",
            },
        ),
    }
    assert outs[0].read_bytes() == outs[1].read_bytes()


@pytest.mark.parametrize("enabled", [True, False])
def test_an_override_comes_first_while_detection_is_on(
    tmp_path: Path, enabled: bool
) -> None:
    out = tmp_path / "o.json"
    generate_project_sbom(
        _project(tmp_path / "p", enabled), output_path=out, offline=True
    )
    overridden = (
        _OVERRIDE,
        {
            "source": "pyproject.toml",
            "kind": "config",
            "location": "tool.pitloom.content-type.override",
            "asserter": "sbom-author",
            "basis": "declared",
        },
    )
    expected = overridden if enabled else _REGISTERED[_KERAS.name]
    assert _types(out)[_KERAS.name] == expected
