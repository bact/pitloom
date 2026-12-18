# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files of a folder that decide whether a run of the Model Provenance
Kit is of one model, read as the kit reads them: an index and
``config.json`` as strict UTF-8 (the kit fails on a byte order mark and
falls back to ``AutoModel``, which honours ``transformers_weights``), a
``weight_map`` name a platform may read as another, and a name the kit
finds in another letter case.

See also: :mod:`tests.enrich.provenance_kit.test_kit_folder` (the rule).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from pitloom.enrich.provenance_kit import _kit_folder
from pitloom.enrich.provenance_kit._kit_folder import kit_folder

from .test_kit_folder import NOTHING, folder_of, index_of, model_of

pytestmark = pytest.mark.platform  # paths, file names, encodings

_ST_INDEX = "model.safetensors.index.json"
_X = "x.safetensors"
_NOT_UTF8 = "not UTF-8 without a byte order mark, as the kit reads it"
_REDIRECT = (
    "its config.json has configuration_files, so the kit may read "
    "transformers_weights from another file and load other weights"
)
_OTHER = (
    "its config.json names another weights file (transformers_weights), "
    "which the kit may load instead"
)


def _why(dest: Path, files: dict[str, bytes | None], name: str = _X) -> str | None:
    return kit_folder(model_of(name), folder_of(dest, files))[1]


def _unread(name: str, why: str) -> str:
    return f"{name} of its directory cannot be read ({why})"


_PLAIN = json.dumps({"weight_map": {"a": _X}})


@pytest.mark.parametrize(
    ("index", "why"),
    [
        (_PLAIN.encode(), None),
        (b"\xef\xbb\xbf" + _PLAIN.encode(), _NOT_UTF8),
        (_PLAIN.encode("utf-16"), _NOT_UTF8),
        (_PLAIN.encode("utf-32"), _NOT_UTF8),
        (b'{"weight_map": {"a": "x.safetensors", "\xff": "x.safetensors"}}', _NOT_UTF8),
    ],
    ids=["utf8", "bom", "utf16", "utf32", "invalid"],
)
def test_an_index_is_read_as_strict_utf8_as_the_kit_reads_it(
    tmp_path: Path, index: bytes, why: str | None
) -> None:
    """A byte order mark is refused: the kit fails on it, and its fall back
    may load another file (the review's ``exp/bom``)."""
    files = {_ST_INDEX: index, _X: None}
    expected = None if why is None else _unread(_ST_INDEX, why)
    assert _why(tmp_path / "ft", files) == expected


_NAME = (
    "a weight_map file name a platform may read as another: one ending in a "
    "dot, a space or a separator, or leaving the directory"
)


@pytest.mark.parametrize(
    "shard",
    [
        "x.safetensors.",
        "x.safetensors ",
        "x.safetensors/",
        "x.safetensors\\",
        "sub/../x.safetensors",
        "sub\\..\\x.safetensors",
        "/x.safetensors",
        "C:x.safetensors",
        "x.safetensors\x00",
    ],
    ids=["dot", "space", "slash", "backslash", "up", "up-win", "abs", "drive", "nul"],
)
def test_a_shard_name_a_platform_may_read_as_another_gives_no_run(
    tmp_path: Path, shard: str
) -> None:
    """Windows drops a trailing dot or space, so ``x.safetensors.`` loads
    ``x.safetensors`` there: no run, rather than a line untrue there."""
    files = {_ST_INDEX: index_of(shard), _X: None}
    assert _why(tmp_path / "ft", files) == _unread(_ST_INDEX, _NAME)


def _config(**fields: object) -> bytes:
    return json.dumps({"model_type": "phi", **fields}).encode()


@pytest.mark.parametrize(
    ("config", "why"),
    [
        (_config(transformers_weights="other.bin.safetensors"), _OTHER),
        (_config(transformers_weights="model.safetensors"), _OTHER),
        (_config(transformers_weights=5), _OTHER),
        (_config(transformers_weights=_X), None),
        (_config(transformers_weights=None), None),
        (_config(), None),
        (b"\xef\xbb\xbf" + _config(), _unread("config.json", _NOT_UTF8)),
        (b"[]", _unread("config.json", "no JSON object")),
        (b"{", _unread("config.json", "not JSON")),
        (_config(configuration_files=["config.1.0.0.json"]), _REDIRECT),
        (_config(configuration_files=[]), _REDIRECT),
        (_config(configuration_files="config.1.0.0.json"), _REDIRECT),
        (_config(configuration_files=None, transformers_weights=_X), _REDIRECT),
    ],
    ids=[
        "other",
        "primary",
        "not-text",
        "own",
        "null",
        "absent",
        "bom",
        "list",
        "bad",
        "redirect",
        "redirect-empty",
        "redirect-text",
        "redirect-null",
    ],
)
def test_a_config_naming_other_weights_gives_no_run(
    tmp_path: Path, config: bytes, why: str | None
) -> None:
    """``AutoModel``, the kit's last fall back, loads what
    ``transformers_weights`` names (the review's ``exp/bomtw``)."""
    folder = folder_of(tmp_path / "ft", {_ST_INDEX: index_of(_X), _X: None})
    (folder / "config.json").write_bytes(config)
    assert kit_folder(model_of(_X), folder)[1] == why


@pytest.mark.parametrize(
    "adapter", [b"{}", b"not JSON", None], ids=["json", "garbage", "folder"]
)
def test_an_adapter_beside_the_model_gives_no_run(
    tmp_path: Path, adapter: bytes | None
) -> None:
    """With ``peft`` in the kit's environment ``AutoModel`` adds the
    adapter's weights, whatever ``adapter_config.json`` holds."""
    folder = folder_of(tmp_path / "ft", {"model.safetensors": None})
    if adapter is None:
        (folder / "adapter_config.json").mkdir()
    else:
        (folder / "adapter_config.json").write_bytes(adapter)
    assert kit_folder(model_of("model.safetensors"), folder)[1] == (
        "its directory holds adapter_config.json, whose adapter weights the "
        "kit may load beside the model's"
    )


def test_a_config_over_its_cap_gives_no_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = folder_of(tmp_path / "ft", {"model.safetensors": None})
    size = (folder / "config.json").stat().st_size
    monkeypatch.setattr(_kit_folder, "MODEL_CONFIG_MAX_BYTES", size - 1)
    assert kit_folder(model_of("model.safetensors"), folder)[1] == _unread(
        "config.json", f"larger than {size - 1} bytes"
    )
    monkeypatch.setattr(_kit_folder, "MODEL_CONFIG_MAX_BYTES", size)
    assert kit_folder(model_of("model.safetensors"), folder)[1] is None


_SPELLED = (
    "the kit loads model.safetensors of its directory, spelled otherwise "
    "in the directory, so which file it opened cannot be told"
)


def _no_case(monkeypatch: pytest.MonkeyPatch) -> None:
    """``isfile`` as on a file system with no letter case."""

    def isfile(path: str) -> bool:
        folder, name = os.path.split(path)
        return any(n.lower() == name.lower() for n in os.listdir(folder))

    # The module's own name: os.path.isfile is every thread's.
    monkeypatch.setattr(_kit_folder, "isfile", isfile)


def test_a_name_the_kit_finds_in_another_spelling_gives_no_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The kit tests a name with ``os.path.isfile``: on APFS or NTFS
    ``MODEL.SAFETENSORS`` is its ``model.safetensors``."""
    _no_case(monkeypatch)
    alone: dict[str, bytes | None] = {"MODEL.SAFETENSORS": None}
    assert _why(tmp_path / "a", alone, "MODEL.SAFETENSORS") == _SPELLED
    beside = {"MODEL.SAFETENSORS": None, _ST_INDEX: index_of(_X), _X: None}
    assert _why(tmp_path / "b", beside) == (
        "its directory lists several of what the kit loads (model.safetensors, "
        f"{_ST_INDEX}), and which of them loaded cannot be told"
    )
    assert (
        _why(tmp_path / "c", {"model.safetensors": None}, "model.safetensors") is None
    )


def test_a_name_in_another_spelling_on_the_real_file_system(
    tmp_path: Path,
) -> None:
    """Unpatched: where the file system has no letter case (APFS, NTFS)
    the kit's ``isfile`` finds ``MODEL.SAFETENSORS`` as its name, and the
    line says it is spelled otherwise; where case counts it finds none."""
    probe = tmp_path / "probe"
    probe.write_bytes(b"")
    no_case = os.path.isfile(tmp_path / "PROBE")
    files: dict[str, bytes | None] = {"MODEL.SAFETENSORS": None}
    assert _why(tmp_path / "ft", files, "MODEL.SAFETENSORS") == (
        _SPELLED if no_case else NOTHING
    )
