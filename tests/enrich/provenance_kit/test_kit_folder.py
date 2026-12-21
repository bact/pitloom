# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which model of a folder a run of the Model Provenance Kit is of: the kit
is given the folder and loads ``model.safetensors``, ``pytorch_model.bin``
or the shards an index of either lists, so its report is recorded of the
one file that is all it loads, and of none where it loads another file,
several, or nothing. The folders are real.

See also: :mod:`tests.enrich.provenance_kit.test_kit_folder_runs` (the
same through the enricher and a fake kit).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import NoReturn

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.enrich.provenance_kit import _kit_folder
from pitloom.enrich.provenance_kit._kit_folder import LOADED_NAMES, kit_folder
from tests._provenance_kit import make_hf_folder, scanned_model

pytestmark = pytest.mark.platform  # paths, file names

NOTHING = (
    "its directory lists no file the kit loads (one named exactly "
    "model.safetensors or pytorch_model.bin, or the shards an index of that "
    "name lists)"
)
_ST_INDEX = "model.safetensors.index.json"
_BIN_INDEX = "pytorch_model.bin.index.json"
#: A file's bytes: a copy of a small safetensors file.
_ONE = None


def not_loaded(loaded: str) -> str:
    return f"the kit is given the directory and loads {loaded}, not this file"


def index_of(*shards: str) -> bytes:
    """An index whose ``weight_map`` maps a tensor to each of *shards*."""
    weight_map = {f"t{i}": shard for i, shard in enumerate(shards)}
    return json.dumps({"metadata": {}, "weight_map": weight_map}).encode()


def folder_of(dest: Path, files: dict[str, bytes | None]) -> Path:
    """A model folder holding ``config.json`` and *files*, each name with
    its bytes (:data:`_ONE`: a small safetensors file), and not
    ``model.safetensors`` unless it is one of them. The weights are read
    and the original removed before any name is written, so a name in
    another letter case is a file of its own where case does not count."""
    folder = make_hf_folder(dest)
    weights = folder / "model.safetensors"
    one = weights.read_bytes()
    weights.unlink()
    for name, data in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(one if data is None else data)
    return folder


def model_of(name: str) -> AiModelMetadata:
    fmt = AiModelFormat.SAFETENSORS
    if name.endswith((".bin", ".pt")):
        fmt = AiModelFormat.PYTORCH
    if name.endswith(".onnx"):
        fmt = AiModelFormat.ONNX
    return scanned_model(fmt=fmt, file_name=name)


def _why(dest: Path, files: dict[str, bytes | None], name: str) -> str | None:
    folder, why = kit_folder(model_of(name), folder_of(dest, files))
    assert (folder is None) == (why is not None)
    assert folder is None or os.path.isabs(folder)
    return why


def test_the_names_the_kit_loads_are_those_of_its_loader() -> None:
    """Kit 1.2.0, ``services/model_loader.py``, in the order it tries them."""
    assert LOADED_NAMES == (
        "model.safetensors",
        _ST_INDEX,
        "pytorch_model.bin",
        _BIN_INDEX,
    )


_BY_INDEX = not_loaded(f"the files {_ST_INDEX} lists")


@pytest.mark.parametrize(
    ("files", "name", "why"),
    [
        ({"model.safetensors": _ONE}, "model.safetensors", None),
        ({"pytorch_model.bin": _ONE}, "pytorch_model.bin", None),
        ({"weights.safetensors": _ONE}, "weights.safetensors", NOTHING),
        (
            {"model.safetensors": _ONE, "other.safetensors": _ONE, "m.onnx": _ONE},
            "model.safetensors",
            None,
        ),
        (
            {"model.safetensors": _ONE, "other.safetensors": _ONE},
            "other.safetensors",
            not_loaded("model.safetensors of it"),
        ),
        (
            {"pytorch_model.bin": _ONE, "training_args.bin": _ONE},
            "training_args.bin",
            not_loaded("pytorch_model.bin of it"),
        ),
        ({"a.safetensors": _ONE, "b.safetensors": _ONE}, "a.safetensors", NOTHING),
        (
            {"model.safetensors": _ONE, "pytorch_model.bin": _ONE},
            "pytorch_model.bin",
            not_loaded("model.safetensors of it"),
        ),
        (
            {"model.safetensors": _ONE, "pytorch_model.bin": _ONE},
            "model.safetensors",
            None,
        ),
        (
            {
                "model.safetensors": _ONE,
                _ST_INDEX: index_of("s.safetensors"),
                "s.safetensors": _ONE,
            },
            "model.safetensors",
            None,
        ),
        (
            {
                "pytorch_model.bin": _ONE,
                _BIN_INDEX: index_of("p.pt"),
                "p.pt": _ONE,
            },
            "p.pt",
            None,
        ),
        (
            {
                _ST_INDEX: index_of("x.safetensors", "./x.safetensors"),
                "x.safetensors": _ONE,
            },
            "x.safetensors",
            None,
        ),
        (
            {
                _ST_INDEX: index_of("w/part1.safetensors"),
                "w/part1.safetensors": _ONE,
                "x.safetensors": _ONE,
            },
            "x.safetensors",
            _BY_INDEX,
        ),
        (
            {
                _ST_INDEX: index_of("part-1.data"),
                "part-1.data": _ONE,
                "x.safetensors": _ONE,
            },
            "x.safetensors",
            _BY_INDEX,
        ),
        (
            {
                _BIN_INDEX: index_of("p-1.bin", "p-2.bin"),
                "p-1.bin": _ONE,
                "p-2.bin": _ONE,
            },
            "p-1.bin",
            f"the kit loads it with the other shards {_BIN_INDEX} lists, as one model",
        ),
        (
            {_BIN_INDEX: index_of("p-1.bin"), "p-1.bin": _ONE},
            "p-1.bin",
            None,
        ),
    ],
    ids=[
        "one-file",
        "one-bin",
        "another-name-alone",
        "primary-with-others",
        "beside-the-loaded-file",
        "beside-the-loaded-bin",
        "two-unrelated-files",
        "both-names-the-bin",
        "both-names-the-first",
        "name-and-index",
        "bin-index-before-bin",
        "index-of-this-file",
        "index-of-a-subfolder-shard",
        "index-of-a-shard-of-any-name",
        "index-of-two-shards",
        "bin-index-of-this-file",
    ],
)
def test_a_run_is_of_the_one_file_the_kit_loads_or_of_none(
    tmp_path: Path, files: dict[str, bytes | None], name: str, why: str | None
) -> None:
    assert _why(tmp_path / "ft", files, name) == why


def _unread(why: str) -> str:
    return f"{_ST_INDEX} of its directory cannot be read ({why})"


_SHAPE = "no weight_map object of file names"


@pytest.mark.parametrize(
    ("index", "why"),
    [
        (b"{", "not JSON"),
        (b"[]", _SHAPE),
        (b'{"metadata": {}}', _SHAPE),
        (b'{"weight_map": {}}', _SHAPE),
        (b'{"weight_map": ["x.safetensors"]}', _SHAPE),
        (b'{"weight_map": {"t": "x.safetensors", "u": 1}}', _SHAPE),
        (b'{"weight_map": {"t": ""}}', _SHAPE),
    ],
    ids=["not-json", "list", "no-map", "empty", "map-list", "int", "blank"],
)
def test_an_index_that_gives_no_shards_gives_no_run(
    tmp_path: Path, index: bytes, why: str
) -> None:
    files = {_ST_INDEX: index, "x.safetensors": _ONE}
    assert _why(tmp_path / "ft", files, "x.safetensors") == _unread(why)


def test_an_index_nested_too_deep_gives_no_run(tmp_path: Path) -> None:
    """Some interpreters (CPython 3.14.10) parse this nesting, some raise
    ``RecursionError``: either way the index names no shard."""
    files = {_ST_INDEX: b"[" * 100000 + b"]" * 100000, "x.safetensors": _ONE}
    why = _why(tmp_path / "ft", files, "x.safetensors")
    assert why in {_unread("not JSON"), _unread(_SHAPE)}


def test_an_index_the_parser_cannot_nest_gives_no_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def too_deep(_text: str) -> NoReturn:
        raise RecursionError("maximum recursion depth exceeded")

    monkeypatch.setattr(_kit_folder, "json", SimpleNamespace(loads=too_deep))
    files = {_ST_INDEX: index_of("x.safetensors"), "x.safetensors": _ONE}
    why = _why(tmp_path / "ft", files, "x.safetensors")
    assert why == _unread("not JSON")


def test_an_index_over_its_cap_gives_no_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    index = index_of("x.safetensors")
    files = {_ST_INDEX: index, "x.safetensors": _ONE}
    monkeypatch.setattr(_kit_folder, "INDEX_MAX_BYTES", len(index) - 1)
    assert _why(tmp_path / "over", files, "x.safetensors") == _unread(
        f"larger than {len(index) - 1} bytes"
    )
    monkeypatch.setattr(_kit_folder, "INDEX_MAX_BYTES", len(index))
    assert _why(tmp_path / "at", files, "x.safetensors") is None


@pytest.mark.parametrize(
    ("error", "why"),
    [
        (PermissionError(13, "Permission denied"), "Permission denied"),
        (OSError("refused"), "not a regular file"),
    ],
    ids=["denied", "no-strerror"],
)
def test_an_index_that_cannot_be_opened_gives_no_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: OSError, why: str
) -> None:
    def refuse(_path: str) -> NoReturn:
        raise error

    files = {_ST_INDEX: index_of("x.safetensors"), "x.safetensors": _ONE}
    monkeypatch.setattr(_kit_folder, "open_regular_file", refuse)
    assert _why(tmp_path / "ft", files, "x.safetensors") == _unread(why)


def test_what_is_no_regular_file_is_not_what_the_kit_loads(
    tmp_path: Path,
) -> None:
    folder = folder_of(tmp_path / "ft", {"x.safetensors": _ONE})
    (folder / _ST_INDEX).mkdir()
    (folder / "model.safetensors").mkdir()
    assert kit_folder(model_of("x.safetensors"), folder) == (None, NOTHING)


@pytest.mark.skipif(sys.platform == "win32", reason="a name ending in a space")
@pytest.mark.parametrize("name", ["ft ", "ft\t"], ids=["space", "tab"])
def test_a_directory_whose_path_ends_in_white_space_is_not_scanned(
    tmp_path: Path, name: str
) -> None:
    """The kit strips the path it is given, so it would read another (an
    absolute path's white space can only end it)."""
    folder = folder_of(tmp_path / name, {"model.safetensors": _ONE})
    assert kit_folder(model_of("model.safetensors"), folder) == (
        None,
        "its directory's path starts or ends with white space, which the kit "
        "strips from the path it is given",
    )


def test_a_directory_that_cannot_be_listed_is_not_scanned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(_path: str) -> list[str]:
        raise PermissionError(13, "Permission denied")

    folder = folder_of(tmp_path / "ft", {"model.safetensors": _ONE})
    # The module's own name: os.listdir is every thread's.
    monkeypatch.setattr(_kit_folder, "listdir", refuse)
    assert kit_folder(model_of("model.safetensors"), folder) == (
        None,
        "its directory cannot be listed, so the file the kit loads cannot be told",
    )
