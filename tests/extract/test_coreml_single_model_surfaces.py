# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Core ML ``.mlmodel`` in a single-model SBOM (``loom model`` on a file
or a folder, CLI or library): beside ``model.safetensors`` and a Hugging
Face config it is listed as a file of that one package, not read, with its
digests and the companion id series, as before Pitloom read the format
(choice B11), and it is never that run's primary (choice B14); named on its
own it is read, as named. A scan makes it its own package instead (choice
B4, in tests/extract/test_coreml_surfaces.py). A ``.mlmodel`` or
``.tflite`` the read does not group (no model config) is named in the
second ``target-ambiguous`` line (choice B15).

See also: tests/extract/test_tflite_surfaces.py (the same rulings for
TensorFlow Lite) and tests/extract/test_coreml_surfaces.py.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract.model_target import model_files_in, read_model_file
from tests._loom_child import run_loom
from tests._model_fixtures import COREML_UNREADABLE, fixture_path, make_hf_folder
from tests._spdx3_validate import assert_spdx3_valid
from tests.extract._model_surface_writers import graph, packages
from tests.extract.model_grouping._grouping_fixtures import hf_folder, scan

pytestmark = pytest.mark.platform

_SILERO = fixture_path(AiModelFormat.COREML)  # silero-vad-ml-program.mlmodel
#: The comment of a ``.mlmodel`` listed, not read, in an SBOM of one model.
_LISTED = (
    "Another serialisation of the model, format coreml, a format Pitloom reads, "
    "not read in this single-model SBOM (name this file on its own to read it); "
    "recognised by file name and first bytes (declared by its name)"
)
#: The line ``loom model`` says of it.
_LISTED_LINE = (
    b"model.safetensors: 1 other serialisation(s) of this model "
    b"beside it, not read here (coreml); listed as files of its package; name "
    b"one to list it as its own model [serialization-ambiguous]"
    # The line ends there: stderr ends a line as the platform does.
) + os.linesep.encode("ascii")


def _put(folder: Path, readable: bool, name: str = "model.mlmodel") -> bytes:
    """The ML Program fixture, or a ``.mlmodel`` recognised that does not
    parse, in *folder* as *name*: its bytes."""
    data = _SILERO.read_bytes() if readable else COREML_UNREADABLE
    (folder / name).write_bytes(data)
    return data


@pytest.mark.parametrize("name", ["model.mlmodel", "coreml_model.mlmodel"])
@pytest.mark.parametrize("readable", [True, False], ids=["parses", "does-not-parse"])
@pytest.mark.parametrize(
    "surface", ["cli-file", "cli-folder", "library-file", "library-folder"]
)
def test_loom_model_lists_an_mlmodel_beside_its_model_as_a_file_of_it(
    tmp_path: Path, surface: str, readable: bool, name: str
) -> None:
    """``loom model`` on ``model.safetensors`` or its folder: one package,
    and the ``.mlmodel`` beside it (any name: grouping asks the format, not
    the stem) a file it ``contains``, with its digests, in the companion
    series, as before the reader. It is not read, so one that does not
    parse says nothing either."""
    hf = make_hf_folder(tmp_path / "hf")
    data = _put(hf, readable, name)
    target = hf if surface.endswith("folder") else hf / "model.safetensors"
    out = tmp_path / "out.json"
    if surface.startswith("library"):
        generate_model_sbom(target, output_path=out)
    else:
        done = run_loom(["model", str(target), "-o", str(out)], tmp_path)
        assert done.returncode == 0, done.stderr
        assert _LISTED_LINE in done.stderr
        assert b"WARNING" not in done.stderr
        assert b"weight-reader-missing]" not in done.stderr  # not read
        assert b"target-ambiguous]" not in done.stderr.replace(
            b"the one AI model file; reading it [target-ambiguous]", b""
        )
    elements = graph(out)
    found = packages(elements)
    assert list(found) == ["model.safetensors"]  # no second model
    [listed] = [e for e in elements if e.get("name") == name]
    assert listed["type"] == "software_File"
    assert listed["spdxId"].endswith("#File-companion-1")
    assert listed["comment"] == _LISTED
    digests = {h["algorithm"]: h["hashValue"] for h in listed["verifiedUsing"]}
    assert digests["sha256"] == hashlib.sha256(data).hexdigest()
    [contains] = [
        e
        for e in elements
        if e.get("type") == "Relationship" and listed["spdxId"] in e["to"]
    ]
    assert contains["relationshipType"] == "contains"
    assert contains["from"] == found["model.safetensors"]["spdxId"]
    assert contains["spdxId"].endswith("#Relationship-companion-1")
    assert_spdx3_valid(out)


def test_loom_model_on_the_mlmodel_reads_it_and_names_the_folder_s_model(
    tmp_path: Path,
) -> None:
    """The ``.mlmodel`` named on its own is read, as named, its directory's
    model named in one line, as before the reader."""
    hf = make_hf_folder(tmp_path / "hf")
    _put(hf, readable=True)
    out = tmp_path / "out.json"
    done = run_loom(["model", str(hf / "model.mlmodel"), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    [package] = packages(graph(out)).values()
    assert {e["key"]: e["value"] for e in package["ai_hyperparameter"]}[
        "parameters"
    ] == "309221"
    assert b"is its directory's model; listed as its own model, as named" in (
        done.stderr
    )


def test_an_mlmodel_never_anchors_a_single_model_run(tmp_path: Path) -> None:
    """``tf_model.h5``, ``coreml_model.mlmodel``, ``flax_model.msgpack`` and a
    model config: ``coreml`` sorts before ``keras`` (the HDF5 file holds a
    Keras model), so a scan makes the ``.mlmodel`` the folder's primary
    (Flax under it, the HDF5 file its own package), but ``loom model``, on
    the folder or the HDF5 file, keeps the HDF5 file the primary with both
    others under it, as before the reader (choice B14); named on its own
    the ``.mlmodel`` is read, as named."""
    hf = hf_folder(tmp_path / "hf", AiModelFormat.FLAX, weights=False)
    shutil.copyfile(fixture_path(AiModelFormat.HDF5), hf / "tf_model.h5")
    _put(hf, readable=True, name="coreml_model.mlmodel")
    listed = ["coreml_model.mlmodel", "flax_model.msgpack"]
    [folder_model] = model_files_in(hf)
    assert folder_model.path.name == "tf_model.h5"
    h5 = read_model_file(hf / "tf_model.h5")
    assert sorted(f.name for f in h5.companion_files) == listed
    coreml = read_model_file(hf / "coreml_model.mlmodel")
    assert coreml.parameter_count == 309221 and not coreml.companion_files
    scanned = {str(m.format_info.model_format): m for m in scan(hf)}
    assert sorted(scanned) == ["coreml", "keras"]
    assert [f.name for f in scanned["coreml"].companion_files] == [listed[1]]


def test_beside_flax_alone_an_mlmodel_is_the_primary_as_before_the_reader(
    tmp_path: Path,
) -> None:
    """``model.mlmodel``, ``flax_model.msgpack`` and a model config, no
    other model: neither may anchor a single-model run, and the two group
    as before the reader, the ``.mlmodel`` first by format name, so it is
    the folder's model, now read, Flax listed under it (as the same folder
    with a ``.tflite`` makes Flax the model: ``flax`` sorts before
    ``tflite``); Flax named on its own is listed as named."""
    hf = hf_folder(tmp_path / "hf", AiModelFormat.FLAX, weights=False)
    _put(hf, readable=True)
    assert [m.path.name for m in model_files_in(hf)] == ["model.mlmodel"]
    coreml = read_model_file(hf / "model.mlmodel")
    assert coreml.parameter_count == 309221
    assert [f.name for f in coreml.companion_files] == ["flax_model.msgpack"]
    assert not read_model_file(hf / "flax_model.msgpack").companion_files
    [scanned] = scan(hf)
    assert scanned.format_info.model_format is AiModelFormat.COREML
    assert [f.name for f in scanned.companion_files] == ["flax_model.msgpack"]


#: Each read format a folder target finds by more than its suffix, and its
#: fixture.
_BY_CONTENT = {
    "model.mlmodel": _SILERO,
    "model.tflite": fixture_path(AiModelFormat.TFLITE),
}


@pytest.mark.parametrize("name", sorted(_BY_CONTENT))
def test_an_ungrouped_file_beside_the_folder_s_model_is_named_not_listed(
    tmp_path: Path, name: str
) -> None:
    """With no model ``config.json`` nothing makes the ``.mlmodel`` or
    ``.tflite`` a serialisation of ``model.safetensors``: ``loom model
    DIR`` reads the safetensors file, as before, and names the other as a
    model of its own, not listed (choice B15)."""
    hf = hf_folder(tmp_path / "hf", config=False)
    shutil.copyfile(_BY_CONTENT[name], hf / name)
    out = tmp_path / "out.json"
    done = run_loom(["model", str(hf), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    assert list(packages(graph(out))) == ["model.safetensors"]
    assert (
        b"INFO: FILE=model.safetensors: read as its directory's model; 1 other "
        b"model(s) there, of a format Pitloom reads, recognised by its content, "
        b"not by its suffix alone (" + name.encode() + b"), are models of their "
        b"own and not listed [target-ambiguous]"
    ) in done.stderr
    assert not [e for e in graph(out) if e.get("name") == name]


@pytest.mark.parametrize("config", [True, False], ids=["config", "no-config"])
def test_a_folder_of_an_mlmodel_and_a_tflite_is_one_model_as_before(
    tmp_path: Path, config: bool
) -> None:
    """A folder holding only a ``model.mlmodel`` and a ``model.tflite`` (no
    read-suffix model file): with a model config, ``loom model DIR`` lists
    one model, the ``.mlmodel`` first by format name, now read, the
    ``.tflite`` a file of it, not read (exit 0, as before either reader:
    ruling 1a); with none, two models, refused as before."""
    hf = hf_folder(tmp_path / "hf", weights=False, config=config)
    _put(hf, readable=True)
    shutil.copyfile(fixture_path(AiModelFormat.TFLITE), hf / "model.tflite")
    out = tmp_path / "out.json"
    done = run_loom(["model", str(hf), "-o", str(out)], tmp_path)
    if not config:
        assert done.returncode == 1
        assert b"several AI model files (2 files); name one file" in done.stderr
        return
    assert done.returncode == 0, done.stderr
    elements = graph(out)
    [(name, package)] = packages(elements).items()
    assert name == "model.mlmodel"
    assert {e["key"]: e["value"] for e in package["ai_hyperparameter"]}[
        "parameters"
    ] == "309221"
    [listed] = [e for e in elements if e.get("name") == "model.tflite"]
    assert (
        "a format Pitloom reads, not read in this single-model SBOM"
        in (listed["comment"])
    )
